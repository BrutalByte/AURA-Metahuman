
import asyncio
import json
import os
import pickle
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, TypeVar, Generic
import structlog

from .interfaces import CacheInterface

logger = structlog.get_logger(__name__)

T = TypeVar('T')

class CacheEntry(Generic[T]):
    """Represents an item stored in the cache with its expiration time."""
    def __init__(self, value: T, ttl: int, created_at: Optional[float] = None):
        self.value = value
        self.created_at = created_at or time.time()
        self.expiration_time = self.created_at + ttl
        self.access_count = 0
        self.last_accessed = self.created_at

    def is_expired(self) -> bool:
        return time.time() > self.expiration_time
    
    def access(self):
        """Mark this entry as accessed."""
        self.access_count += 1
        self.last_accessed = time.time()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert cache entry to dictionary for persistence."""
        return {
            'value': self.value,
            'created_at': self.created_at,
            'expiration_time': self.expiration_time,
            'access_count': self.access_count,
            'last_accessed': self.last_accessed
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CacheEntry':
        """Create cache entry from dictionary."""
        entry = cls.__new__(cls)
        entry.value = data['value']
        entry.created_at = data['created_at']
        entry.expiration_time = data['expiration_time']
        entry.access_count = data.get('access_count', 0)
        entry.last_accessed = data.get('last_accessed', entry.created_at)
        return entry

class CacheManager(CacheInterface):
    """Intelligent cache manager with persistence, recovery, and performance optimization."""

    def __init__(
        self, 
        default_ttl: int = 300,
        max_size: int = 1000,
        persistence_enabled: bool = True,
        persistence_path: Optional[str] = None
    ):
        self._cache: Dict[str, CacheEntry[Any]] = {}
        self.default_ttl = default_ttl
        self.max_size = max_size
        self.persistence_enabled = persistence_enabled
        self.persistence_path = Path(persistence_path or "/tmp/docker_mcp_cache.pkl")
        
        # Performance metrics
        self.cache_hits = 0
        self.cache_misses = 0
        self.cache_sets = 0
        self.cache_deletes = 0
        self.persistence_saves = 0
        self.persistence_loads = 0
        
        # Background tasks
        self._cleanup_task: Optional[asyncio.Task] = None
        self._persistence_task: Optional[asyncio.Task] = None
        
        # Persistence settings
        self.persistence_interval = 300  # Save every 5 minutes
        self.auto_save_threshold = 100   # Auto-save after 100 operations
        self._operations_since_save = 0
        
        logger.info("CacheManager initialized", 
                   default_ttl=default_ttl,
                   max_size=max_size,
                   persistence_enabled=persistence_enabled,
                   persistence_path=str(self.persistence_path))

    async def initialize(self):
        """Initialize the cache manager and load persisted data."""
        if self.persistence_enabled:
            await self.load_from_persistence()
        
        logger.info("Cache manager initialized successfully")
    
    async def start_cleanup_loop(self, interval: int = 60):
        """Starts a background task to periodically clean up expired cache entries."""
        if self._cleanup_task is None or self._cleanup_task.done():
            self._cleanup_task = asyncio.create_task(self._cleanup_loop(interval))
            logger.info("Cache cleanup loop started", interval=interval)
        
        # Start persistence loop if enabled
        if self.persistence_enabled and (self._persistence_task is None or self._persistence_task.done()):
            self._persistence_task = asyncio.create_task(self._persistence_loop())
            logger.info("Cache persistence loop started", interval=self.persistence_interval)

    async def stop_cleanup_loop(self):
        """Stops the background cache cleanup and persistence tasks."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            logger.info("Cache cleanup loop stopped")
        
        if self._persistence_task:
            self._persistence_task.cancel()
            try:
                await self._persistence_task
            except asyncio.CancelledError:
                pass
            logger.info("Cache persistence loop stopped")
        
        # Final save before shutdown
        if self.persistence_enabled:
            await self.save_to_persistence()

    async def _cleanup_loop(self, interval: int):
        """Periodically removes expired entries from the cache."""
        while True:
            await asyncio.sleep(interval)
            self.cleanup_expired_entries()
    
    async def _persistence_loop(self):
        """Periodically saves cache to persistent storage."""
        while True:
            await asyncio.sleep(self.persistence_interval)
            if self.persistence_enabled:
                await self.save_to_persistence()

    def cleanup_expired_entries(self):
        """Removes expired entries from the cache."""
        keys_to_remove = [key for key, entry in self._cache.items() if entry.is_expired()]
        for key in keys_to_remove:
            del self._cache[key]
            logger.debug("Removed expired cache entry", key=key)
        
        if keys_to_remove:
            logger.info("Cleaned up expired cache entries", count=len(keys_to_remove))
            self._operations_since_save += len(keys_to_remove)
            self._check_auto_save()
    
    def _evict_lru_entries(self):
        """Evict least recently used entries when cache is full."""
        if len(self._cache) <= self.max_size:
            return
        
        # Sort by last accessed time and remove oldest entries
        sorted_entries = sorted(
            self._cache.items(),
            key=lambda x: x[1].last_accessed
        )
        
        entries_to_remove = len(self._cache) - self.max_size + 1
        for key, _ in sorted_entries[:entries_to_remove]:
            del self._cache[key]
            logger.debug("Evicted LRU cache entry", key=key)
        
        logger.info("Evicted LRU entries", count=entries_to_remove)

    async def get(self, key: str) -> Optional[Any]:
        """Retrieves an item from the cache. Returns None if expired or not found."""
        entry = self._cache.get(key)
        if entry and not entry.is_expired():
            entry.access()  # Update access statistics
            self.cache_hits += 1
            logger.debug("Cache hit", key=key)
            return entry.value
        
        if entry and entry.is_expired():
            del self._cache[key]  # Clean up expired entry
        
        self.cache_misses += 1
        logger.debug("Cache miss or expired", key=key)
        return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Stores an item in the cache with an optional time-to-live (TTL)."""
        try:
            # Check if we need to evict entries
            if len(self._cache) >= self.max_size and key not in self._cache:
                self._evict_lru_entries()
            
            effective_ttl = ttl if ttl is not None else self.default_ttl
            self._cache[key] = CacheEntry(value, effective_ttl)
            self.cache_sets += 1
            self._operations_since_save += 1
            
            logger.debug("Cache set", key=key, ttl=effective_ttl)
            self._check_auto_save()
            return True
        except Exception as e:
            logger.error("Failed to set cache entry", key=key, error=str(e))
            return False

    async def delete(self, key: str) -> bool:
        """Removes an item from the cache."""
        try:
            if key in self._cache:
                del self._cache[key]
                self.cache_deletes += 1
                self._operations_since_save += 1
                logger.debug("Cache deleted", key=key)
                self._check_auto_save()
                return True
            return False
        except Exception as e:
            logger.error("Failed to delete cache entry", key=key, error=str(e))
            return False

    async def clear(self) -> bool:
        """Clears all items from the cache."""
        try:
            count = len(self._cache)
            self._cache.clear()
            self._operations_since_save += count
            logger.info("Cache cleared", entries_removed=count)
            self._check_auto_save()
            return True
        except Exception as e:
            logger.error("Failed to clear cache", error=str(e))
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in cache and is not expired."""
        entry = self._cache.get(key)
        if entry and not entry.is_expired():
            return True
        elif entry and entry.is_expired():
            # Clean up expired entry
            del self._cache[key]
        return False
    
    # Synchronous versions for backward compatibility
    def get_sync(self, key: str) -> Optional[Any]:
        """Synchronous version of get for backward compatibility."""
        return asyncio.run(self.get(key)) if asyncio.get_event_loop().is_running() else asyncio.run(self.get(key))
    
    def set_sync(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Synchronous version of set for backward compatibility."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If we're in an async context, create a task
                task = asyncio.create_task(self.set(key, value, ttl))
                return True  # Return immediately, actual result will be available later
            else:
                return asyncio.run(self.set(key, value, ttl))
        except:
            return asyncio.run(self.set(key, value, ttl))

    def size(self) -> int:
        """Returns the number of items currently in the cache."""
        return len(self._cache)
    
    def _check_auto_save(self):
        """Check if auto-save threshold is reached."""
        if (self.persistence_enabled and 
            self._operations_since_save >= self.auto_save_threshold):
            # Schedule async save
            asyncio.create_task(self.save_to_persistence())
    
    async def save_to_persistence(self):
        """Save cache to persistent storage."""
        if not self.persistence_enabled:
            return
        
        try:
            # Create directory if it doesn't exist
            self.persistence_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Prepare data for persistence
            cache_data = {
                'metadata': {
                    'saved_at': time.time(),
                    'version': '1.0',
                    'total_entries': len(self._cache)
                },
                'entries': {}
            }
            
            # Only save non-expired entries
            for key, entry in self._cache.items():
                if not entry.is_expired():
                    try:
                        cache_data['entries'][key] = entry.to_dict()
                    except Exception as e:
                        logger.warning("Failed to serialize cache entry", 
                                     key=key, error=str(e))
            
            # Save to file
            with open(self.persistence_path, 'wb') as f:
                pickle.dump(cache_data, f)
            
            self.persistence_saves += 1
            self._operations_since_save = 0
            
            logger.info("Cache saved to persistence", 
                       path=str(self.persistence_path),
                       entries_saved=len(cache_data['entries']))
        
        except Exception as e:
            logger.error("Failed to save cache to persistence", 
                        path=str(self.persistence_path), 
                        error=str(e))
    
    async def load_from_persistence(self):
        """Load cache from persistent storage."""
        if not self.persistence_enabled or not self.persistence_path.exists():
            logger.info("No cache persistence file found, starting with empty cache")
            return
        
        try:
            with open(self.persistence_path, 'rb') as f:
                cache_data = pickle.load(f)
            
            metadata = cache_data.get('metadata', {})
            entries = cache_data.get('entries', {})
            
            # Load entries, filtering out expired ones
            loaded_count = 0
            expired_count = 0
            
            for key, entry_data in entries.items():
                try:
                    entry = CacheEntry.from_dict(entry_data)
                    if not entry.is_expired():
                        self._cache[key] = entry
                        loaded_count += 1
                    else:
                        expired_count += 1
                except Exception as e:
                    logger.warning("Failed to deserialize cache entry", 
                                 key=key, error=str(e))
            
            self.persistence_loads += 1
            
            logger.info("Cache loaded from persistence",
                       path=str(self.persistence_path),
                       entries_loaded=loaded_count,
                       entries_expired=expired_count,
                       saved_at=datetime.fromtimestamp(metadata.get('saved_at', 0)))
        
        except Exception as e:
            logger.error("Failed to load cache from persistence", 
                        path=str(self.persistence_path), 
                        error=str(e))
            # Continue with empty cache on load failure
    
    def get_cache_statistics(self) -> Dict[str, Any]:
        """Get comprehensive cache statistics."""
        total_requests = self.cache_hits + self.cache_misses
        hit_rate = (self.cache_hits / total_requests * 100) if total_requests > 0 else 0
        
        return {
            'size': len(self._cache),
            'max_size': self.max_size,
            'utilization_percent': (len(self._cache) / self.max_size * 100),
            'cache_hits': self.cache_hits,
            'cache_misses': self.cache_misses,
            'hit_rate_percent': hit_rate,
            'cache_sets': self.cache_sets,
            'cache_deletes': self.cache_deletes,
            'persistence_saves': self.persistence_saves,
            'persistence_loads': self.persistence_loads,
            'operations_since_save': self._operations_since_save,
            'persistence_enabled': self.persistence_enabled,
            'persistence_path': str(self.persistence_path)
        }
    
    def get_cache_health(self) -> Dict[str, Any]:
        """Get cache health metrics."""
        stats = self.get_cache_statistics()
        
        # Determine health status
        health_issues = []
        
        if stats['utilization_percent'] > 90:
            health_issues.append("Cache utilization high (>90%)")
        
        if stats['hit_rate_percent'] < 50 and stats['cache_hits'] + stats['cache_misses'] > 100:
            health_issues.append("Low cache hit rate (<50%)")
        
        if self.persistence_enabled and stats['operations_since_save'] > self.auto_save_threshold * 2:
            health_issues.append("High number of unsaved operations")
        
        return {
            'healthy': len(health_issues) == 0,
            'issues': health_issues,
            'statistics': stats
        }
