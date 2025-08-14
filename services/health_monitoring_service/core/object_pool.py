"""
Object pool implementation for performance optimization.

This module provides object pooling to reduce garbage collection
pressure for frequently created objects.
"""

import threading
from collections import deque
from typing import TypeVar, Generic, Callable, Optional

T = TypeVar('T')


class ObjectPool(Generic[T]):
    """Generic object pool implementation."""
    
    def __init__(
        self,
        factory: Callable[[], T],
        reset_func: Optional[Callable[[T], None]] = None,
        max_size: int = 100
    ):
        """
        Initialize object pool.
        
        Args:
            factory: Function to create new objects
            reset_func: Function to reset objects before reuse
            max_size: Maximum number of objects to pool
        """
        self._factory = factory
        self._reset_func = reset_func
        self._max_size = max_size
        self._pool: deque = deque()
        self._lock = threading.Lock()
    
    def acquire(self) -> T:
        """Acquire an object from the pool."""
        with self._lock:
            if self._pool:
                obj = self._pool.popleft()
                if self._reset_func:
                    self._reset_func(obj)
                return obj
        
        # Create new object if pool is empty
        return self._factory()
    
    def release(self, obj: T) -> None:
        """Release an object back to the pool."""
        with self._lock:
            if len(self._pool) < self._max_size:
                self._pool.append(obj)
    
    def size(self) -> int:
        """Get current pool size."""
        with self._lock:
            return len(self._pool)
    
    def clear(self) -> None:
        """Clear all objects from the pool."""
        with self._lock:
            self._pool.clear()


class PooledObjectContext:
    """Context manager for pooled objects."""
    
    def __init__(self, pool: ObjectPool[T]):
        self._pool = pool
        self._obj: Optional[T] = None
    
    def __enter__(self) -> T:
        self._obj = self._pool.acquire()
        return self._obj
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._obj is not None:
            self._pool.release(self._obj)
            self._obj = None