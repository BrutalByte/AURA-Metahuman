#!/usr/bin/env python3
"""
Database Query Optimization for Authentication
Implements batching, caching, and query optimization patterns
"""

import asyncio
import time
from typing import Dict, List, Any, Optional, Set, Callable, TypeVar
from dataclasses import dataclass, field
from collections import defaultdict
import hashlib
import json

T = TypeVar('T')

@dataclass
class QueryBatch:
    """Batch of similar queries to execute together."""
    query_type: str
    parameters: List[Dict[str, Any]]
    callbacks: List[Callable]
    created_at: float = field(default_factory=time.time)

@dataclass
class CacheEntry:
    """Cache entry with TTL."""
    data: Any
    created_at: float
    ttl: float
    
    @property
    def is_expired(self) -> bool:
        return time.time() - self.created_at > self.ttl

class QueryBatcher:
    """Batches similar queries to reduce database round trips."""
    
    def __init__(self, batch_size: int = 10, batch_timeout: float = 0.1):
        self.batch_size = batch_size
        self.batch_timeout = batch_timeout
        self.pending_batches: Dict[str, QueryBatch] = {}
        self.batch_handlers: Dict[str, Callable] = {}
        self.lock = asyncio.Lock()
    
    def register_batch_handler(self, query_type: str, handler: Callable):
        """Register handler for batched queries."""
        self.batch_handlers[query_type] = handler
    
    async def execute_query(self, query_type: str, parameters: Dict[str, Any]) -> Any:
        """Execute query with batching."""
        if query_type not in self.batch_handlers:
            raise ValueError(f"No batch handler registered for {query_type}")
        
        # Create future for result
        future = asyncio.Future()
        
        async with self.lock:
            # Add to batch
            if query_type not in self.pending_batches:
                self.pending_batches[query_type] = QueryBatch(
                    query_type=query_type,
                    parameters=[],
                    callbacks=[]
                )
                # Schedule batch execution
                asyncio.create_task(self._execute_batch_after_timeout(query_type))
            
            batch = self.pending_batches[query_type]
            batch.parameters.append(parameters)
            batch.callbacks.append(future.set_result)
            
            # Execute immediately if batch is full
            if len(batch.parameters) >= self.batch_size:
                await self._execute_batch(query_type)
        
        return await future
    
    async def _execute_batch_after_timeout(self, query_type: str):
        """Execute batch after timeout."""
        await asyncio.sleep(self.batch_timeout)
        async with self.lock:
            if query_type in self.pending_batches:
                await self._execute_batch(query_type)
    
    async def _execute_batch(self, query_type: str):
        """Execute batched queries."""
        if query_type not in self.pending_batches:
            return
        
        batch = self.pending_batches.pop(query_type)
        handler = self.batch_handlers[query_type]
        
        try:
            # Execute batch
            results = await handler(batch.parameters)
            
            # Return results to callbacks
            for callback, result in zip(batch.callbacks, results):
                callback(result)
                
        except Exception as e:
            # Notify all callbacks of error
            for callback in batch.callbacks:
                callback(e)

class QueryCache:
    """Simple in-memory cache with TTL."""
    
    def __init__(self, default_ttl: float = 300):  # 5 minutes
        self.default_ttl = default_ttl
        self.cache: Dict[str, CacheEntry] = {}
        self.lock = asyncio.Lock()
    
    def _make_key(self, query_type: str, parameters: Dict[str, Any]) -> str:
        """Create cache key from query type and parameters."""
        param_str = json.dumps(parameters, sort_keys=True)
        return hashlib.md5(f"{query_type}:{param_str}".encode()).hexdigest()
    
    async def get(self, query_type: str, parameters: Dict[str, Any]) -> Optional[Any]:
        """Get cached result."""
        key = self._make_key(query_type, parameters)
        
        async with self.lock:
            entry = self.cache.get(key)
            if entry and not entry.is_expired:
                return entry.data
            elif entry:
                # Remove expired entry
                del self.cache[key]
        
        return None
    
    async def set(self, query_type: str, parameters: Dict[str, Any], 
                 data: Any, ttl: Optional[float] = None):
        """Set cached result."""
        key = self._make_key(query_type, parameters)
        ttl = ttl or self.default_ttl
        
        async with self.lock:
            self.cache[key] = CacheEntry(
                data=data,
                created_at=time.time(),
                ttl=ttl
            )
    
    async def invalidate(self, query_type: str, parameters: Dict[str, Any] = None):
        """Invalidate cache entries."""
        async with self.lock:
            if parameters:
                # Invalidate specific entry
                key = self._make_key(query_type, parameters)
                self.cache.pop(key, None)
            else:
                # Invalidate all entries of this type
                keys_to_remove = [
                    key for key, entry in self.cache.items()
                    if key.startswith(query_type)
                ]
                for key in keys_to_remove:
                    del self.cache[key]
    
    async def cleanup_expired(self):
        """Remove expired entries."""
        async with self.lock:
            expired_keys = [
                key for key, entry in self.cache.items()
                if entry.is_expired
            ]
            for key in expired_keys:
                del self.cache[key]

class OptimizedAuthDatabase:
    """Optimized database operations for authentication."""
    
    def __init__(self, db_connection):
        self.db = db_connection
        self.batcher = QueryBatcher(batch_size=20, batch_timeout=0.05)
        self.cache = QueryCache(default_ttl=300)
        
        # Register batch handlers
        self._register_batch_handlers()
        
        # Start cleanup task
        asyncio.create_task(self._cleanup_loop())
    
    def _register_batch_handlers(self):
        """Register handlers for different query types."""
        self.batcher.register_batch_handler("get_users", self._batch_get_users)
        self.batcher.register_batch_handler("get_sessions", self._batch_get_sessions)
        self.batcher.register_batch_handler("get_api_keys", self._batch_get_api_keys)
        self.batcher.register_batch_handler("update_login_attempts", self._batch_update_login_attempts)
    
    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user by ID with caching and batching."""
        # Try cache first
        cached = await self.cache.get("get_user", {"user_id": user_id})
        if cached:
            return cached
        
        # Use batcher
        result = await self.batcher.execute_query("get_users", {"user_id": user_id})
        
        # Cache result
        if result:
            await self.cache.set("get_user", {"user_id": user_id}, result, ttl=300)
        
        return result
    
    async def get_multiple_users(self, user_ids: List[str]) -> List[Dict[str, Any]]:
        """Get multiple users efficiently."""
        # Check cache for each user
        cached_users = {}
        uncached_ids = []
        
        for user_id in user_ids:
            cached = await self.cache.get("get_user", {"user_id": user_id})
            if cached:
                cached_users[user_id] = cached
            else:
                uncached_ids.append(user_id)
        
        # Batch fetch uncached users
        if uncached_ids:
            uncached_results = await self._batch_get_users([
                {"user_id": uid} for uid in uncached_ids
            ])
            
            # Cache results
            for user_id, result in zip(uncached_ids, uncached_results):
                if result:
                    await self.cache.set("get_user", {"user_id": user_id}, result)
                    cached_users[user_id] = result
        
        # Return in original order
        return [cached_users.get(uid) for uid in user_ids]
    
    async def _batch_get_users(self, parameters: List[Dict[str, Any]]) -> List[Optional[Dict[str, Any]]]:
        """Batch handler for getting users."""
        user_ids = [p["user_id"] for p in parameters]
        
        # Single query for all users
        placeholders = ",".join("?" * len(user_ids))
        query = f"SELECT * FROM users WHERE id IN ({placeholders})"
        
        async with self.db.execute(query, user_ids) as cursor:
            rows = await cursor.fetchall()
        
        # Create lookup dict
        user_lookup = {row[0]: dict(row) for row in rows}  # Assuming id is first column
        
        # Return results in order
        return [user_lookup.get(uid) for uid in user_ids]
    
    async def _batch_get_sessions(self, parameters: List[Dict[str, Any]]) -> List[Optional[Dict[str, Any]]]:
        """Batch handler for getting sessions."""
        session_ids = [p["session_id"] for p in parameters]
        
        placeholders = ",".join("?" * len(session_ids))
        query = f"SELECT * FROM sessions WHERE session_id IN ({placeholders})"
        
        async with self.db.execute(query, session_ids) as cursor:
            rows = await cursor.fetchall()
        
        session_lookup = {row[0]: dict(row) for row in rows}
        return [session_lookup.get(sid) for sid in session_ids]
    
    async def _batch_get_api_keys(self, parameters: List[Dict[str, Any]]) -> List[Optional[Dict[str, Any]]]:
        """Batch handler for getting API keys."""
        key_ids = [p["key_id"] for p in parameters]
        
        placeholders = ",".join("?" * len(key_ids))
        query = f"SELECT * FROM api_keys WHERE key_id IN ({placeholders})"
        
        async with self.db.execute(query, key_ids) as cursor:
            rows = await cursor.fetchall()
        
        key_lookup = {row[0]: dict(row) for row in rows}
        return [key_lookup.get(kid) for kid in key_ids]
    
    async def _batch_update_login_attempts(self, parameters: List[Dict[str, Any]]) -> List[bool]:
        """Batch handler for updating login attempts."""
        # Group updates by user_id
        updates = []
        for p in parameters:
            updates.append((
                p["failed_attempts"],
                p["is_locked"],
                p.get("last_login"),
                p["user_id"]
            ))
        
        # Execute batch update
        query = """
            UPDATE users 
            SET failed_login_attempts = ?, is_locked = ?, last_login = ?
            WHERE id = ?
        """
        
        await self.db.executemany(query, updates)
        await self.db.commit()
        
        # Invalidate cache for updated users
        for p in parameters:
            await self.cache.invalidate("get_user", {"user_id": p["user_id"]})
        
        return [True] * len(parameters)
    
    async def _cleanup_loop(self):
        """Background cleanup task."""
        while True:
            try:
                await asyncio.sleep(300)  # 5 minutes
                await self.cache.cleanup_expired()
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Cache cleanup error: {e}")

# Usage example:
"""
# In AuthenticationManager:
class AdvancedAuthenticationManager:
    def __init__(self, config):
        # ... existing init code ...
        self.optimized_db = OptimizedAuthDatabase(self.db_connection)
    
    async def get_user(self, user_id: str):
        return await self.optimized_db.get_user_by_id(user_id)
    
    async def validate_multiple_sessions(self, session_ids: List[str]):
        # This will be batched automatically
        results = []
        for session_id in session_ids:
            result = await self.batcher.execute_query("get_sessions", {"session_id": session_id})
            results.append(result)
        return results
"""