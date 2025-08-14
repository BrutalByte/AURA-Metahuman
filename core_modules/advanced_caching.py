"""
Advanced Multi-Level Caching System for Dependency Manager
Implements L1 (in-memory), L2 (Redis), and L3 (database) caching with intelligent invalidation
"""

import asyncio
import json
import time
import hashlib
import logging
from typing import Any, Dict, List, Optional, Union, Callable, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from abc import ABC, abstractmethod
from enum import Enum
import redis.asyncio as redis
import pickle
import zlib
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)

class CacheLevel(Enum):
    L1_MEMORY = "L1_MEMORY"
    L2_REDIS = "L2_REDIS"
    L3_DATABASE = "L3_DATABASE"

class CacheStrategy(Enum):
    WRITE_THROUGH = "write_through"
    WRITE_BACK = "write_back"
    WRITE_AROUND = "write_around"

@dataclass
class CacheEntry:
    """Represents a cache entry with metadata."""
    key: str
    value: Any
    created_at: datetime
    expires_at: Optional[datetime]
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    size_bytes: int = 0
    tags: List[str] = None
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []
        if self.last_accessed is None:
            self.last_accessed = self.created_at

@dataclass
class CacheStats:
    """Cache performance statistics."""
    hits: int = 0
    misses: int = 0
    evictions: int = 0
    size_bytes: int = 0
    entry_count: int = 0
    
    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0

class CacheBackend(ABC):
    """Abstract base class for cache backends."""
    
    @abstractmethod
    async def get(self, key: str) -> Optional[CacheEntry]:
        pass
    
    @abstractmethod
    async def set(self, key: str, entry: CacheEntry) -> bool:
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> bool:
        pass
    
    @abstractmethod
    async def clear(self) -> bool:
        pass
    
    @abstractmethod
    async def exists(self, key: str) -> bool:
        pass
    
    @abstractmethod
    async def get_stats(self) -> CacheStats:
        pass

class MemoryCacheBackend(CacheBackend):
    """In-memory cache backend (L1)."""
    
    def __init__(self, max_size_mb: int = 256, max_entries: int = 10000):
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.max_entries = max_entries
        self.cache: Dict[str, CacheEntry] = {}
        self.stats = CacheStats()
        self._lock = asyncio.Lock()
    
    async def get(self, key: str) -> Optional[CacheEntry]:
        async with self._lock:
            entry = self.cache.get(key)
            if entry:
                # Check expiration
                if entry.expires_at and datetime.now() > entry.expires_at:
                    await self._remove_entry(key)
                    self.stats.misses += 1
                    return None
                
                # Update access statistics
                entry.access_count += 1
                entry.last_accessed = datetime.now()
                self.stats.hits += 1
                return entry
            
            self.stats.misses += 1
            return None
    
    async def set(self, key: str, entry: CacheEntry) -> bool:
        async with self._lock:
            # Calculate entry size
            entry.size_bytes = self._calculate_size(entry.value)
            
            # Check if we need to evict entries
            await self._ensure_capacity(entry.size_bytes)
            
            # Store the entry
            self.cache[key] = entry
            self.stats.entry_count = len(self.cache)
            self.stats.size_bytes += entry.size_bytes
            
            return True
    
    async def delete(self, key: str) -> bool:
        async with self._lock:
            return await self._remove_entry(key)
    
    async def clear(self) -> bool:
        async with self._lock:
            self.cache.clear()
            self.stats = CacheStats()
            return True
    
    async def exists(self, key: str) -> bool:
        return key in self.cache
    
    async def get_stats(self) -> CacheStats:
        return self.stats
    
    async def _remove_entry(self, key: str) -> bool:
        if key in self.cache:
            entry = self.cache.pop(key)
            self.stats.size_bytes -= entry.size_bytes
            self.stats.entry_count = len(self.cache)
            return True
        return False
    
    async def _ensure_capacity(self, new_entry_size: int):
        """Ensure cache has capacity for new entry."""
        # Check size limit
        while (self.stats.size_bytes + new_entry_size > self.max_size_bytes or 
               len(self.cache) >= self.max_entries):
            await self._evict_lru()
    
    async def _evict_lru(self):
        """Evict least recently used entry."""
        if not self.cache:
            return
        
        # Find LRU entry
        lru_key = min(self.cache.keys(), 
                     key=lambda k: self.cache[k].last_accessed or datetime.min)
        
        await self._remove_entry(lru_key)
        self.stats.evictions += 1
        logger.debug(f"Evicted LRU entry: {lru_key}")
    
    def _calculate_size(self, value: Any) -> int:
        """Estimate memory size of a value."""
        try:
            return len(pickle.dumps(value))
        except:
            return len(str(value).encode('utf-8'))

class RedisCacheBackend(CacheBackend):
    """Redis cache backend (L2)."""
    
    def __init__(self, redis_url: str = "redis://localhost:6379/0", 
                 key_prefix: str = "aura:cache:", compression: bool = True):
        self.redis_url = redis_url
        self.key_prefix = key_prefix
        self.compression = compression
        self.redis_client: Optional[redis.Redis] = None
        self.stats = CacheStats()
    
    async def _get_client(self) -> redis.Redis:
        """Get Redis client, creating if necessary."""
        if self.redis_client is None:
            self.redis_client = redis.from_url(self.redis_url)
        return self.redis_client
    
    def _make_key(self, key: str) -> str:
        """Create prefixed Redis key."""
        return f"{self.key_prefix}{key}"
    
    async def get(self, key: str) -> Optional[CacheEntry]:
        try:
            client = await self._get_client()
            redis_key = self._make_key(key)
            
            data = await client.get(redis_key)
            if data is None:
                self.stats.misses += 1
                return None
            
            # Deserialize entry
            if self.compression:
                data = zlib.decompress(data)
            
            entry_dict = pickle.loads(data)
            entry = CacheEntry(**entry_dict)
            
            # Check expiration
            if entry.expires_at and datetime.now() > entry.expires_at:
                await self.delete(key)
                self.stats.misses += 1
                return None
            
            # Update access statistics
            entry.access_count += 1
            entry.last_accessed = datetime.now()
            
            # Update entry in Redis with new stats
            await self.set(key, entry)
            
            self.stats.hits += 1
            return entry
            
        except Exception as e:
            logger.error(f"Redis get error for key {key}: {e}")
            self.stats.misses += 1
            return None
    
    async def set(self, key: str, entry: CacheEntry) -> bool:
        try:
            client = await self._get_client()
            redis_key = self._make_key(key)
            
            # Serialize entry
            entry_dict = asdict(entry)
            data = pickle.dumps(entry_dict)
            
            if self.compression:
                data = zlib.compress(data)
            
            # Calculate TTL
            ttl = None
            if entry.expires_at:
                ttl = int((entry.expires_at - datetime.now()).total_seconds())
                if ttl <= 0:
                    return False
            
            # Store in Redis
            if ttl:
                await client.setex(redis_key, ttl, data)
            else:
                await client.set(redis_key, data)
            
            return True
            
        except Exception as e:
            logger.error(f"Redis set error for key {key}: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        try:
            client = await self._get_client()
            redis_key = self._make_key(key)
            result = await client.delete(redis_key)
            return result > 0
        except Exception as e:
            logger.error(f"Redis delete error for key {key}: {e}")
            return False
    
    async def clear(self) -> bool:
        try:
            client = await self._get_client()
            pattern = f"{self.key_prefix}*"
            
            # Use scan to avoid blocking
            cursor = 0
            while True:
                cursor, keys = await client.scan(cursor, match=pattern, count=1000)
                if keys:
                    await client.delete(*keys)
                if cursor == 0:
                    break
            
            return True
        except Exception as e:
            logger.error(f"Redis clear error: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        try:
            client = await self._get_client()
            redis_key = self._make_key(key)
            result = await client.exists(redis_key)
            return result > 0
        except Exception as e:
            logger.error(f"Redis exists error for key {key}: {e}")
            return False
    
    async def get_stats(self) -> CacheStats:
        return self.stats
    
    async def close(self):
        """Close Redis connection."""
        if self.redis_client:
            await self.redis_client.close()

class MultiLevelCache:
    """Multi-level cache with L1 (memory), L2 (Redis), and L3 (database) tiers."""
    
    def __init__(self, 
                 l1_backend: Optional[CacheBackend] = None,
                 l2_backend: Optional[CacheBackend] = None,
                 strategy: CacheStrategy = CacheStrategy.WRITE_THROUGH,
                 default_ttl: int = 3600):
        
        self.l1_backend = l1_backend or MemoryCacheBackend()
        self.l2_backend = l2_backend
        self.strategy = strategy
        self.default_ttl = default_ttl
        self.stats = {
            CacheLevel.L1_MEMORY: CacheStats(),
            CacheLevel.L2_REDIS: CacheStats(),
            CacheLevel.L3_DATABASE: CacheStats()
        }
        
        # Cache warming and invalidation
        self.warming_tasks: Dict[str, asyncio.Task] = {}
        self.invalidation_patterns: Dict[str, List[str]] = {}
    
    async def get(self, key: str, tags: List[str] = None) -> Optional[Any]:
        """Get value from cache, checking L1 -> L2 -> L3."""
        
        # Try L1 first
        entry = await self.l1_backend.get(key)
        if entry:
            logger.debug(f"Cache hit L1: {key}")
            self.stats[CacheLevel.L1_MEMORY].hits += 1
            return entry.value
        
        self.stats[CacheLevel.L1_MEMORY].misses += 1
        
        # Try L2 if available
        if self.l2_backend:
            entry = await self.l2_backend.get(key)
            if entry:
                logger.debug(f"Cache hit L2: {key}")
                self.stats[CacheLevel.L2_REDIS].hits += 1
                
                # Promote to L1
                await self.l1_backend.set(key, entry)
                return entry.value
            
            self.stats[CacheLevel.L2_REDIS].misses += 1
        
        # L3 (database) would be handled by the calling code
        self.stats[CacheLevel.L3_DATABASE].misses += 1
        return None
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None, 
                  tags: List[str] = None) -> bool:
        """Set value in cache according to strategy."""
        
        if ttl is None:
            ttl = self.default_ttl
        
        expires_at = datetime.now() + timedelta(seconds=ttl) if ttl > 0 else None
        entry = CacheEntry(
            key=key,
            value=value,
            created_at=datetime.now(),
            expires_at=expires_at,
            tags=tags or []
        )
        
        success = True
        
        if self.strategy == CacheStrategy.WRITE_THROUGH:
            # Write to all levels
            success &= await self.l1_backend.set(key, entry)
            if self.l2_backend:
                success &= await self.l2_backend.set(key, entry)
        
        elif self.strategy == CacheStrategy.WRITE_BACK:
            # Write to L1 only, L2 updated later
            success = await self.l1_backend.set(key, entry)
            # Schedule background write to L2
            if self.l2_backend:
                asyncio.create_task(self._background_write_l2(key, entry))
        
        elif self.strategy == CacheStrategy.WRITE_AROUND:
            # Write to L2 only, skip L1
            if self.l2_backend:
                success = await self.l2_backend.set(key, entry)
        
        # Register tags for invalidation
        if tags:
            for tag in tags:
                if tag not in self.invalidation_patterns:
                    self.invalidation_patterns[tag] = []
                self.invalidation_patterns[tag].append(key)
        
        return success
    
    async def delete(self, key: str) -> bool:
        """Delete key from all cache levels."""
        success = True
        success &= await self.l1_backend.delete(key)
        if self.l2_backend:
            success &= await self.l2_backend.delete(key)
        return success
    
    async def invalidate_by_tags(self, tags: List[str]) -> int:
        """Invalidate all cache entries with specified tags."""
        invalidated_count = 0
        
        for tag in tags:
            if tag in self.invalidation_patterns:
                keys_to_invalidate = self.invalidation_patterns[tag]
                for key in keys_to_invalidate:
                    if await self.delete(key):
                        invalidated_count += 1
                
                # Clear the pattern
                del self.invalidation_patterns[tag]
        
        logger.info(f"Invalidated {invalidated_count} cache entries for tags: {tags}")
        return invalidated_count
    
    async def warm_cache(self, key: str, value_factory: Callable[[], Any], 
                        ttl: Optional[int] = None, tags: List[str] = None) -> bool:
        """Warm cache with computed value."""
        
        # Cancel existing warming task
        if key in self.warming_tasks:
            self.warming_tasks[key].cancel()
        
        # Create warming task
        async def warm_task():
            try:
                value = await value_factory() if asyncio.iscoroutinefunction(value_factory) else value_factory()
                await self.set(key, value, ttl, tags)
                logger.debug(f"Cache warmed: {key}")
            except Exception as e:
                logger.error(f"Cache warming failed for {key}: {e}")
            finally:
                self.warming_tasks.pop(key, None)
        
        self.warming_tasks[key] = asyncio.create_task(warm_task())
        return True
    
    async def get_or_set(self, key: str, value_factory: Callable[[], Any], 
                        ttl: Optional[int] = None, tags: List[str] = None) -> Any:
        """Get value from cache or compute and cache it."""
        
        # Try to get from cache first
        value = await self.get(key, tags)
        if value is not None:
            return value
        
        # Compute value
        try:
            if asyncio.iscoroutinefunction(value_factory):
                value = await value_factory()
            else:
                value = value_factory()
            
            # Cache the computed value
            await self.set(key, value, ttl, tags)
            return value
            
        except Exception as e:
            logger.error(f"Value factory failed for key {key}: {e}")
            raise
    
    async def _background_write_l2(self, key: str, entry: CacheEntry):
        """Background task to write to L2 cache."""
        try:
            if self.l2_backend:
                await self.l2_backend.set(key, entry)
                logger.debug(f"Background write to L2: {key}")
        except Exception as e:
            logger.error(f"Background L2 write failed for {key}: {e}")
    
    async def get_combined_stats(self) -> Dict[str, CacheStats]:
        """Get statistics from all cache levels."""
        stats = {}
        
        stats["L1"] = await self.l1_backend.get_stats()
        if self.l2_backend:
            stats["L2"] = await self.l2_backend.get_stats()
        
        return stats
    
    async def clear_all(self) -> bool:
        """Clear all cache levels."""
        success = True
        success &= await self.l1_backend.clear()
        if self.l2_backend:
            success &= await self.l2_backend.clear()
        
        # Clear invalidation patterns
        self.invalidation_patterns.clear()
        
        # Cancel warming tasks
        for task in self.warming_tasks.values():
            task.cancel()
        self.warming_tasks.clear()
        
        return success
    
    async def close(self):
        """Close all backends."""
        if hasattr(self.l1_backend, 'close'):
            await self.l1_backend.close()
        if self.l2_backend and hasattr(self.l2_backend, 'close'):
            await self.l2_backend.close()

class CacheManager:
    """High-level cache manager for dependency management system."""
    
    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        # Initialize backends
        self.memory_backend = MemoryCacheBackend(max_size_mb=256, max_entries=10000)
        self.redis_backend = RedisCacheBackend(redis_url=redis_url, compression=True)
        
        # Create specialized caches
        self.dependency_graph_cache = MultiLevelCache(
            l1_backend=self.memory_backend,
            l2_backend=self.redis_backend,
            strategy=CacheStrategy.WRITE_THROUGH,
            default_ttl=300  # 5 minutes
        )
        
        self.prediction_cache = MultiLevelCache(
            l1_backend=MemoryCacheBackend(max_size_mb=128, max_entries=5000),
            l2_backend=self.redis_backend,
            strategy=CacheStrategy.WRITE_BACK,
            default_ttl=600  # 10 minutes
        )
        
        self.simulation_cache = MultiLevelCache(
            l1_backend=MemoryCacheBackend(max_size_mb=512, max_entries=1000),
            l2_backend=self.redis_backend,
            strategy=CacheStrategy.WRITE_THROUGH,
            default_ttl=1800  # 30 minutes
        )
        
        # Cache key generators
        self.key_generators = {
            'dependency_graph': self._generate_graph_key,
            'prediction': self._generate_prediction_key,
            'simulation': self._generate_simulation_key,
            'service_health': self._generate_health_key
        }
    
    def _generate_graph_key(self, **kwargs) -> str:
        """Generate cache key for dependency graph."""
        format_type = kwargs.get('format', 'json')
        filters = kwargs.get('filters', {})
        filter_hash = hashlib.md5(json.dumps(filters, sort_keys=True).encode()).hexdigest()[:8]
        return f"graph:{format_type}:{filter_hash}"
    
    def _generate_prediction_key(self, **kwargs) -> str:
        """Generate cache key for predictions."""
        service = kwargs.get('service', 'all')
        time_window = kwargs.get('time_window', 60)
        return f"prediction:{service}:{time_window}"
    
    def _generate_simulation_key(self, **kwargs) -> str:
        """Generate cache key for simulations."""
        scenario_hash = hashlib.md5(
            json.dumps(kwargs.get('scenario', {}), sort_keys=True).encode()
        ).hexdigest()[:12]
        return f"simulation:{scenario_hash}"
    
    def _generate_health_key(self, **kwargs) -> str:
        """Generate cache key for service health."""
        service = kwargs.get('service', 'all')
        return f"health:{service}"
    
    async def get_dependency_graph(self, format_type: str = 'json', 
                                  filters: Dict = None, **kwargs) -> Optional[Any]:
        """Get cached dependency graph."""
        key = self._generate_graph_key(format=format_type, filters=filters or {})
        return await self.dependency_graph_cache.get(key)
    
    async def cache_dependency_graph(self, data: Any, format_type: str = 'json', 
                                   filters: Dict = None, ttl: int = None) -> bool:
        """Cache dependency graph data."""
        key = self._generate_graph_key(format=format_type, filters=filters or {})
        tags = ['dependency_graph', f'format:{format_type}']
        return await self.dependency_graph_cache.set(key, data, ttl, tags)
    
    async def get_predictions(self, service: str = 'all', 
                            time_window: int = 60) -> Optional[Any]:
        """Get cached predictions."""
        key = self._generate_prediction_key(service=service, time_window=time_window)
        return await self.prediction_cache.get(key)
    
    async def cache_predictions(self, data: Any, service: str = 'all', 
                              time_window: int = 60, ttl: int = None) -> bool:
        """Cache prediction data."""
        key = self._generate_prediction_key(service=service, time_window=time_window)
        tags = ['predictions', f'service:{service}']
        return await self.prediction_cache.set(key, data, ttl, tags)
    
    async def get_simulation(self, scenario: Dict) -> Optional[Any]:
        """Get cached simulation result."""
        key = self._generate_simulation_key(scenario=scenario)
        return await self.simulation_cache.get(key)
    
    async def cache_simulation(self, data: Any, scenario: Dict, ttl: int = None) -> bool:
        """Cache simulation result."""
        key = self._generate_simulation_key(scenario=scenario)
        tags = ['simulations']
        return await self.simulation_cache.set(key, data, ttl, tags)
    
    async def invalidate_service_caches(self, service: str):
        """Invalidate all caches related to a service."""
        tags_to_invalidate = [
            f'service:{service}',
            'dependency_graph',  # Service changes affect the graph
            'predictions'  # Service changes affect predictions
        ]
        
        total_invalidated = 0
        total_invalidated += await self.dependency_graph_cache.invalidate_by_tags(tags_to_invalidate)
        total_invalidated += await self.prediction_cache.invalidate_by_tags(tags_to_invalidate)
        
        logger.info(f"Invalidated {total_invalidated} cache entries for service: {service}")
        return total_invalidated
    
    async def warm_dependency_graph(self, graph_generator: Callable, 
                                  format_type: str = 'json', filters: Dict = None):
        """Warm dependency graph cache."""
        key = self._generate_graph_key(format=format_type, filters=filters or {})
        tags = ['dependency_graph', f'format:{format_type}']
        await self.dependency_graph_cache.warm_cache(key, graph_generator, tags=tags)
    
    async def get_cache_stats(self) -> Dict[str, Any]:
        """Get comprehensive cache statistics."""
        stats = {
            'dependency_graph': await self.dependency_graph_cache.get_combined_stats(),
            'predictions': await self.prediction_cache.get_combined_stats(),
            'simulations': await self.simulation_cache.get_combined_stats()
        }
        
        # Calculate overall statistics
        total_hits = sum(
            cache_stats.get('L1', CacheStats()).hits + cache_stats.get('L2', CacheStats()).hits
            for cache_stats in stats.values()
        )
        total_misses = sum(
            cache_stats.get('L1', CacheStats()).misses + cache_stats.get('L2', CacheStats()).misses
            for cache_stats in stats.values()
        )
        
        stats['overall'] = {
            'total_hits': total_hits,
            'total_misses': total_misses,
            'overall_hit_rate': total_hits / (total_hits + total_misses) if (total_hits + total_misses) > 0 else 0.0
        }
        
        return stats
    
    async def close(self):
        """Close all cache backends."""
        await self.dependency_graph_cache.close()
        await self.prediction_cache.close()
        await self.simulation_cache.close()

# Context manager for cache operations
@asynccontextmanager
async def cache_context(redis_url: str = "redis://localhost:6379/0"):
    """Context manager for cache operations."""
    cache_manager = CacheManager(redis_url)
    try:
        yield cache_manager
    finally:
        await cache_manager.close()

# Decorator for caching function results
def cached(cache_manager: CacheManager, cache_type: str = 'dependency_graph', 
          ttl: int = None, tags: List[str] = None):
    """Decorator to cache function results."""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Generate cache key from function name and arguments
            key_data = {
                'func': func.__name__,
                'args': args,
                'kwargs': kwargs
            }
            key = hashlib.md5(json.dumps(key_data, sort_keys=True, default=str).encode()).hexdigest()
            
            # Try to get from cache
            if cache_type == 'dependency_graph':
                cache = cache_manager.dependency_graph_cache
            elif cache_type == 'predictions':
                cache = cache_manager.prediction_cache
            elif cache_type == 'simulations':
                cache = cache_manager.simulation_cache
            else:
                cache = cache_manager.dependency_graph_cache
            
            result = await cache.get(key)
            if result is not None:
                return result
            
            # Compute result
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
            
            # Cache result
            await cache.set(key, result, ttl, tags)
            return result
        
        return wrapper
    return decorator