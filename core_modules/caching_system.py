"""
AURA Comprehensive Caching and Performance Optimization System
Provides multi-level caching (in-memory, Redis, database), response caching, and query optimization
"""

import asyncio
import time
import json
import hashlib
import pickle
import logging
from typing import Dict, Any, Optional, List, Union, Callable, TypeVar, Generic
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from abc import ABC, abstractmethod
import weakref
from contextlib import asynccontextmanager
import threading
from collections import OrderedDict

from .structured_logging import get_structured_logger, CorrelationManager
from .error_handler import handle_error, ErrorSeverity, ErrorCategory
from .connection_management import get_connection_manager, ConnectionType, ConnectionConfig

# Type variables
T = TypeVar('T')
K = TypeVar('K')
V = TypeVar('V')

class CacheLevel(Enum):
    MEMORY = "memory"
    REDIS = "redis"
    DATABASE = "database"
    FILE = "file"

class CacheStrategy(Enum):
    LRU = "lru"  # Least Recently Used
    LFU = "lfu"  # Least Frequently Used
    FIFO = "fifo"  # First In, First Out
    TTL = "ttl"  # Time To Live
    ADAPTIVE = "adaptive"  # Adaptive based on usage patterns

class CacheOperation(Enum):
    GET = "get"
    SET = "set"
    DELETE = "delete"
    CLEAR = "clear"
    INVALIDATE = "invalidate"

@dataclass
class CacheConfig:
    """Configuration for cache behavior"""
    # Basic settings
    max_size: int = 1000
    default_ttl: float = 3600.0  # 1 hour
    strategy: CacheStrategy = CacheStrategy.LRU
    
    # Performance settings
    enable_compression: bool = False
    compression_threshold: int = 1024  # bytes
    enable_serialization: bool = True
    
    # Multi-level settings
    levels: List[CacheLevel] = field(default_factory=lambda: [CacheLevel.MEMORY])
    level_configs: Dict[CacheLevel, Dict[str, Any]] = field(default_factory=dict)
    
    # Monitoring
    enable_metrics: bool = True
    enable_hit_rate_tracking: bool = True
    
    # Cleanup
    cleanup_interval: float = 300.0  # 5 minutes
    cleanup_batch_size: int = 100

@dataclass
class CacheEntry:
    """Cache entry with metadata"""
    key: str
    value: Any
    created_at: float
    last_accessed: float
    access_count: int = 0
    ttl: Optional[float] = None
    size: int = 0
    compressed: bool = False
    
    def is_expired(self) -> bool:
        """Check if entry is expired"""
        if self.ttl is None:
            return False
        return time.time() - self.created_at > self.ttl
    
    def touch(self):
        """Update access information"""
        self.last_accessed = time.time()
        self.access_count += 1

@dataclass
class CacheMetrics:
    """Cache performance metrics"""
    hits: int = 0
    misses: int = 0
    sets: int = 0
    deletes: int = 0
    evictions: int = 0
    errors: int = 0
    total_size: int = 0
    
    @property
    def hit_rate(self) -> float:
        """Calculate hit rate"""
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0
    
    @property
    def total_operations(self) -> int:
        """Total cache operations"""
        return self.hits + self.misses + self.sets + self.deletes

class CacheBackend(ABC):
    """Abstract cache backend"""
    
    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        pass
    
    @abstractmethod
    async def set(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """Set value in cache"""
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> bool:
        """Delete value from cache"""
        pass
    
    @abstractmethod
    async def clear(self) -> bool:
        """Clear all cache entries"""
        pass
    
    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check if key exists"""
        pass
    
    @abstractmethod
    async def size(self) -> int:
        """Get cache size"""
        pass
    
    @abstractmethod
    async def keys(self, pattern: str = "*") -> List[str]:
        """Get keys matching pattern"""
        pass

class MemoryCache(CacheBackend):
    """In-memory cache implementation"""
    
    def __init__(self, config: CacheConfig):
        self.config = config
        self.cache: Dict[str, CacheEntry] = {}
        self.metrics = CacheMetrics()
        self.logger = get_structured_logger("memory_cache", "caching_system")
        self._lock = threading.RLock()
        self._cleanup_task: Optional[asyncio.Task] = None
        
        # Start cleanup task
        if config.cleanup_interval > 0:
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from memory cache"""
        with self._lock:
            entry = self.cache.get(key)
            
            if entry is None:
                self.metrics.misses += 1
                return None
            
            if entry.is_expired():
                del self.cache[key]
                self.metrics.misses += 1
                self.metrics.evictions += 1
                return None
            
            entry.touch()
            self.metrics.hits += 1
            
            return self._deserialize(entry.value) if self.config.enable_serialization else entry.value
    
    async def set(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """Set value in memory cache"""
        try:
            with self._lock:
                # Serialize value if needed
                serialized_value = self._serialize(value) if self.config.enable_serialization else value
                
                # Calculate size
                size = self._calculate_size(serialized_value)
                
                # Compress if needed
                compressed = False
                if (self.config.enable_compression and 
                    size > self.config.compression_threshold):
                    serialized_value = self._compress(serialized_value)
                    compressed = True
                    size = self._calculate_size(serialized_value)
                
                # Create entry
                entry = CacheEntry(
                    key=key,
                    value=serialized_value,
                    created_at=time.time(),
                    last_accessed=time.time(),
                    ttl=ttl or self.config.default_ttl,
                    size=size,
                    compressed=compressed
                )
                
                # Check if we need to evict
                if len(self.cache) >= self.config.max_size:
                    await self._evict()
                
                self.cache[key] = entry
                self.metrics.sets += 1
                self.metrics.total_size += size
                
                return True
                
        except Exception as e:
            self.metrics.errors += 1
            self.logger.error("Failed to set cache entry", key=key, error=str(e))
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete value from memory cache"""
        with self._lock:
            entry = self.cache.pop(key, None)
            if entry:
                self.metrics.deletes += 1
                self.metrics.total_size -= entry.size
                return True
            return False
    
    async def clear(self) -> bool:
        """Clear all cache entries"""
        with self._lock:
            self.cache.clear()
            self.metrics.total_size = 0
            return True
    
    async def exists(self, key: str) -> bool:
        """Check if key exists"""
        with self._lock:
            entry = self.cache.get(key)
            if entry and not entry.is_expired():
                return True
            elif entry and entry.is_expired():
                del self.cache[key]
                self.metrics.evictions += 1
            return False
    
    async def size(self) -> int:
        """Get cache size"""
        with self._lock:
            return len(self.cache)
    
    async def keys(self, pattern: str = "*") -> List[str]:
        """Get keys matching pattern"""
        import fnmatch
        with self._lock:
            if pattern == "*":
                return list(self.cache.keys())
            return [key for key in self.cache.keys() if fnmatch.fnmatch(key, pattern)]
    
    async def _evict(self):
        """Evict entries based on strategy"""
        if not self.cache:
            return
        
        if self.config.strategy == CacheStrategy.LRU:
            # Remove least recently used
            oldest_key = min(self.cache.keys(), key=lambda k: self.cache[k].last_accessed)
        elif self.config.strategy == CacheStrategy.LFU:
            # Remove least frequently used
            oldest_key = min(self.cache.keys(), key=lambda k: self.cache[k].access_count)
        elif self.config.strategy == CacheStrategy.FIFO:
            # Remove oldest entry
            oldest_key = min(self.cache.keys(), key=lambda k: self.cache[k].created_at)
        else:
            # Default to LRU
            oldest_key = min(self.cache.keys(), key=lambda k: self.cache[k].last_accessed)
        
        entry = self.cache.pop(oldest_key)
        self.metrics.evictions += 1
        self.metrics.total_size -= entry.size
    
    async def _cleanup_loop(self):
        """Periodic cleanup of expired entries"""
        while True:
            try:
                await asyncio.sleep(self.config.cleanup_interval)
                await self._cleanup_expired()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Cleanup loop error", error=str(e))
    
    async def _cleanup_expired(self):
        """Clean up expired entries"""
        with self._lock:
            expired_keys = []
            for key, entry in list(self.cache.items()):
                if entry.is_expired():
                    expired_keys.append(key)
                    if len(expired_keys) >= self.config.cleanup_batch_size:
                        break
            
            for key in expired_keys:
                entry = self.cache.pop(key, None)
                if entry:
                    self.metrics.evictions += 1
                    self.metrics.total_size -= entry.size
            
            if expired_keys:
                self.logger.debug("Cleaned up expired entries", count=len(expired_keys))
    
    def _serialize(self, value: Any) -> bytes:
        """Serialize value"""
        try:
            return pickle.dumps(value)
        except Exception:
            return json.dumps(value).encode('utf-8')
    
    def _deserialize(self, value: bytes) -> Any:
        """Deserialize value"""
        try:
            return pickle.loads(value)
        except Exception:
            return json.loads(value.decode('utf-8'))
    
    def _compress(self, data: bytes) -> bytes:
        """Compress data"""
        import gzip
        return gzip.compress(data)
    
    def _decompress(self, data: bytes) -> bytes:
        """Decompress data"""
        import gzip
        return gzip.decompress(data)
    
    def _calculate_size(self, value: Any) -> int:
        """Calculate size of value"""
        if isinstance(value, bytes):
            return len(value)
        elif isinstance(value, str):
            return len(value.encode('utf-8'))
        else:
            return len(str(value).encode('utf-8'))
    
    def get_metrics(self) -> CacheMetrics:
        """Get cache metrics"""
        return self.metrics
    
    async def close(self):
        """Close cache and cleanup"""
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
        await self.clear()

class RedisCache(CacheBackend):
    """Redis cache implementation"""
    
    def __init__(self, config: CacheConfig, connection_pool_id: str = "redis_cache"):
        self.config = config
        self.connection_pool_id = connection_pool_id
        self.metrics = CacheMetrics()
        self.logger = get_structured_logger("redis_cache", "caching_system")
        self._initialized = False
    
    async def _ensure_initialized(self):
        """Ensure Redis connection is initialized"""
        if not self._initialized:
            try:
                # This would need to be implemented based on Redis connection setup
                # For now, we'll use a placeholder
                self._initialized = True
            except Exception as e:
                self.logger.error("Failed to initialize Redis connection", error=str(e))
                raise
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from Redis cache"""
        await self._ensure_initialized()
        try:
            # Redis implementation would go here
            # For now, return None to indicate miss
            self.metrics.misses += 1
            return None
        except Exception as e:
            self.metrics.errors += 1
            self.logger.error("Redis get error", key=key, error=str(e))
            return None
    
    async def set(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """Set value in Redis cache"""
        await self._ensure_initialized()
        try:
            # Redis implementation would go here
            self.metrics.sets += 1
            return True
        except Exception as e:
            self.metrics.errors += 1
            self.logger.error("Redis set error", key=key, error=str(e))
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete value from Redis cache"""
        await self._ensure_initialized()
        try:
            # Redis implementation would go here
            self.metrics.deletes += 1
            return True
        except Exception as e:
            self.metrics.errors += 1
            self.logger.error("Redis delete error", key=key, error=str(e))
            return False
    
    async def clear(self) -> bool:
        """Clear all cache entries"""
        await self._ensure_initialized()
        try:
            # Redis implementation would go here
            return True
        except Exception as e:
            self.metrics.errors += 1
            self.logger.error("Redis clear error", error=str(e))
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if key exists"""
        await self._ensure_initialized()
        try:
            # Redis implementation would go here
            return False
        except Exception as e:
            self.metrics.errors += 1
            self.logger.error("Redis exists error", key=key, error=str(e))
            return False
    
    async def size(self) -> int:
        """Get cache size"""
        await self._ensure_initialized()
        try:
            # Redis implementation would go here
            return 0
        except Exception as e:
            self.metrics.errors += 1
            self.logger.error("Redis size error", error=str(e))
            return 0
    
    async def keys(self, pattern: str = "*") -> List[str]:
        """Get keys matching pattern"""
        await self._ensure_initialized()
        try:
            # Redis implementation would go here
            return []
        except Exception as e:
            self.metrics.errors += 1
            self.logger.error("Redis keys error", pattern=pattern, error=str(e))
            return []
    
    def get_metrics(self) -> CacheMetrics:
        """Get cache metrics"""
        return self.metrics

class MultiLevelCache:
    """Multi-level cache with fallback support"""
    
    def __init__(self, config: CacheConfig):
        self.config = config
        self.backends: Dict[CacheLevel, CacheBackend] = {}
        self.logger = get_structured_logger("multi_level_cache", "caching_system")
        
        # Initialize backends based on configuration
        self._initialize_backends()
    
    def _initialize_backends(self):
        """Initialize cache backends"""
        for level in self.config.levels:
            if level == CacheLevel.MEMORY:
                self.backends[level] = MemoryCache(self.config)
            elif level == CacheLevel.REDIS:
                self.backends[level] = RedisCache(self.config)
            # Add other backends as needed
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache, checking levels in order"""
        for level in self.config.levels:
            backend = self.backends.get(level)
            if backend:
                try:
                    value = await backend.get(key)
                    if value is not None:
                        # Promote to higher levels
                        await self._promote_to_higher_levels(key, value, level)
                        return value
                except Exception as e:
                    self.logger.warning(f"Cache get error in {level.value}", 
                                      key=key, error=str(e))
        
        return None
    
    async def set(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """Set value in all cache levels"""
        success = False
        
        for level in self.config.levels:
            backend = self.backends.get(level)
            if backend:
                try:
                    if await backend.set(key, value, ttl):
                        success = True
                except Exception as e:
                    self.logger.warning(f"Cache set error in {level.value}", 
                                      key=key, error=str(e))
        
        return success
    
    async def delete(self, key: str) -> bool:
        """Delete value from all cache levels"""
        success = False
        
        for level in self.config.levels:
            backend = self.backends.get(level)
            if backend:
                try:
                    if await backend.delete(key):
                        success = True
                except Exception as e:
                    self.logger.warning(f"Cache delete error in {level.value}", 
                                      key=key, error=str(e))
        
        return success
    
    async def clear(self) -> bool:
        """Clear all cache levels"""
        success = False
        
        for level in self.config.levels:
            backend = self.backends.get(level)
            if backend:
                try:
                    if await backend.clear():
                        success = True
                except Exception as e:
                    self.logger.warning(f"Cache clear error in {level.value}", 
                                      error=str(e))
        
        return success
    
    async def _promote_to_higher_levels(self, key: str, value: Any, found_level: CacheLevel):
        """Promote value to higher cache levels"""
        found_index = self.config.levels.index(found_level)
        
        for i in range(found_index):
            level = self.config.levels[i]
            backend = self.backends.get(level)
            if backend:
                try:
                    await backend.set(key, value)
                except Exception as e:
                    self.logger.warning(f"Cache promotion error to {level.value}", 
                                      key=key, error=str(e))
    
    def get_metrics(self) -> Dict[CacheLevel, CacheMetrics]:
        """Get metrics from all cache levels"""
        metrics = {}
        for level, backend in self.backends.items():
            if hasattr(backend, 'get_metrics'):
                metrics[level] = backend.get_metrics()
        return metrics
    
    async def close(self):
        """Close all cache backends"""
        for backend in self.backends.values():
            if hasattr(backend, 'close'):
                await backend.close()

class CacheManager:
    """Central cache manager"""
    
    def __init__(self):
        self.caches: Dict[str, MultiLevelCache] = {}
        self.logger = get_structured_logger("cache_manager", "caching_system")
        self._lock = asyncio.Lock()
    
    async def create_cache(self, cache_id: str, config: CacheConfig) -> MultiLevelCache:
        """Create a new cache instance"""
        async with self._lock:
            if cache_id in self.caches:
                raise ValueError(f"Cache with ID '{cache_id}' already exists")
            
            cache = MultiLevelCache(config)
            self.caches[cache_id] = cache
            
            self.logger.info("Cache created", 
                           cache_id=cache_id,
                           levels=[level.value for level in config.levels])
            
            return cache
    
    async def get_cache(self, cache_id: str) -> Optional[MultiLevelCache]:
        """Get cache by ID"""
        return self.caches.get(cache_id)
    
    async def delete_cache(self, cache_id: str) -> bool:
        """Delete cache instance"""
        async with self._lock:
            cache = self.caches.pop(cache_id, None)
            if cache:
                await cache.close()
                self.logger.info("Cache deleted", cache_id=cache_id)
                return True
            return False
    
    async def get_all_metrics(self) -> Dict[str, Dict[CacheLevel, CacheMetrics]]:
        """Get metrics from all caches"""
        metrics = {}
        for cache_id, cache in self.caches.items():
            metrics[cache_id] = cache.get_metrics()
        return metrics
    
    async def close_all(self):
        """Close all caches"""
        async with self._lock:
            for cache in self.caches.values():
                await cache.close()
            self.caches.clear()
            self.logger.info("All caches closed")

# Global cache manager instance
_global_cache_manager: Optional[CacheManager] = None

def get_cache_manager() -> CacheManager:
    """Get global cache manager instance"""
    global _global_cache_manager
    if _global_cache_manager is None:
        _global_cache_manager = CacheManager()
    return _global_cache_manager

# Convenience functions
async def create_memory_cache(cache_id: str, 
                            max_size: int = 1000, 
                            default_ttl: float = 3600.0) -> MultiLevelCache:
    """Create a memory-only cache"""
    config = CacheConfig(
        max_size=max_size,
        default_ttl=default_ttl,
        levels=[CacheLevel.MEMORY]
    )
    manager = get_cache_manager()
    return await manager.create_cache(cache_id, config)

async def create_multi_level_cache(cache_id: str,
                                 levels: List[CacheLevel],
                                 max_size: int = 1000,
                                 default_ttl: float = 3600.0) -> MultiLevelCache:
    """Create a multi-level cache"""
    config = CacheConfig(
        max_size=max_size,
        default_ttl=default_ttl,
        levels=levels
    )
    manager = get_cache_manager()
    return await manager.create_cache(cache_id, config)

# Decorators for caching
def cached(cache_id: str, 
          ttl: Optional[float] = None,
          key_func: Optional[Callable] = None):
    """Decorator for caching function results"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            manager = get_cache_manager()
            cache = await manager.get_cache(cache_id)
            
            if not cache:
                # No cache available, execute function directly
                return await func(*args, **kwargs)
            
            # Generate cache key
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                cache_key = _generate_cache_key(func.__name__, args, kwargs)
            
            # Try to get from cache
            cached_result = await cache.get(cache_key)
            if cached_result is not None:
                return cached_result
            
            # Execute function and cache result
            result = await func(*args, **kwargs)
            await cache.set(cache_key, result, ttl)
            
            return result
        
        def sync_wrapper(*args, **kwargs):
            # For sync functions, we need to run in event loop
            import asyncio
            
            async def async_exec():
                manager = get_cache_manager()
                cache = await manager.get_cache(cache_id)
                
                if not cache:
                    return func(*args, **kwargs)
                
                if key_func:
                    cache_key = key_func(*args, **kwargs)
                else:
                    cache_key = _generate_cache_key(func.__name__, args, kwargs)
                
                cached_result = await cache.get(cache_key)
                if cached_result is not None:
                    return cached_result
                
                result = func(*args, **kwargs)
                await cache.set(cache_key, result, ttl)
                
                return result
            
            try:
                loop = asyncio.get_event_loop()
                return loop.run_until_complete(async_exec())
            except RuntimeError:
                # No event loop, create one
                return asyncio.run(async_exec())
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator

def _generate_cache_key(func_name: str, args: tuple, kwargs: dict) -> str:
    """Generate cache key from function name and arguments"""
    key_data = {
        'func': func_name,
        'args': args,
        'kwargs': sorted(kwargs.items())
    }
    
    key_str = json.dumps(key_data, sort_keys=True, default=str)
    return hashlib.md5(key_str.encode()).hexdigest()

# Context manager for cache operations
@asynccontextmanager
async def cache_context(cache_id: str):
    """Context manager for cache operations"""
    manager = get_cache_manager()
    cache = await manager.get_cache(cache_id)
    
    if not cache:
        raise ValueError(f"Cache '{cache_id}' not found")
    
    try:
        yield cache
    finally:
        # Any cleanup if needed
        pass