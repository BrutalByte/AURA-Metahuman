#!/usr/bin/env python3
"""
Distributed Rate Limiter for Security Middleware
Supports both in-memory and Redis-based rate limiting
"""

import asyncio
import logging
import time
from typing import Dict, List, Any, Optional, Protocol
from dataclasses import dataclass
from collections import defaultdict
import json

logger = logging.getLogger(__name__)

class RateLimitStorage(Protocol):
    """Protocol for rate limit storage backends."""
    
    async def get_requests(self, key: str) -> List[float]:
        """Get request timestamps for a key."""
        ...
    
    async def add_request(self, key: str, timestamp: float, window_seconds: int) -> None:
        """Add a request timestamp."""
        ...
    
    async def cleanup_expired(self, key: str, window_start: float) -> None:
        """Remove expired timestamps."""
        ...

class InMemoryRateLimitStorage:
    """In-memory rate limit storage."""
    
    def __init__(self):
        self.storage: Dict[str, List[float]] = defaultdict(list)
        self.lock = asyncio.Lock()
    
    async def get_requests(self, key: str) -> List[float]:
        async with self.lock:
            return self.storage[key].copy()
    
    async def add_request(self, key: str, timestamp: float, window_seconds: int) -> None:
        async with self.lock:
            self.storage[key].append(timestamp)
    
    async def cleanup_expired(self, key: str, window_start: float) -> None:
        async with self.lock:
            self.storage[key] = [
                ts for ts in self.storage[key] if ts > window_start
            ]

class RedisRateLimitStorage:
    """Redis-based rate limit storage for distributed systems."""
    
    def __init__(self, redis_client):
        self.redis = redis_client
    
    async def get_requests(self, key: str) -> List[float]:
        try:
            data = await self.redis.get(key)
            if data:
                return json.loads(data)
            return []
        except Exception as e:
            logger.error(f"Redis get error: {e}")
            return []
    
    async def add_request(self, key: str, timestamp: float, window_seconds: int) -> None:
        try:
            # Get current requests
            requests = await self.get_requests(key)
            requests.append(timestamp)
            
            # Store with expiration
            await self.redis.setex(
                key, 
                window_seconds + 60,  # Add buffer for cleanup
                json.dumps(requests)
            )
        except Exception as e:
            logger.error(f"Redis add error: {e}")
    
    async def cleanup_expired(self, key: str, window_start: float) -> None:
        try:
            requests = await self.get_requests(key)
            cleaned_requests = [ts for ts in requests if ts > window_start]
            
            if cleaned_requests != requests:
                await self.redis.setex(
                    key,
                    3600,  # 1 hour expiration
                    json.dumps(cleaned_requests)
                )
        except Exception as e:
            logger.error(f"Redis cleanup error: {e}")

@dataclass
class RateLimitResult:
    """Result of rate limit check."""
    allowed: bool
    retry_after: Optional[int] = None
    requests_remaining: Optional[int] = None
    reset_time: Optional[float] = None

class DistributedRateLimiter:
    """Distributed rate limiter with pluggable storage."""
    
    def __init__(self, storage: RateLimitStorage):
        self.storage = storage
    
    async def check_rate_limit(self, key: str, requests_per_window: int, 
                              window_seconds: int) -> RateLimitResult:
        """Check if request is within rate limits."""
        current_time = time.time()
        window_start = current_time - window_seconds
        
        # Clean up expired requests
        await self.storage.cleanup_expired(key, window_start)
        
        # Get current requests
        requests = await self.storage.get_requests(key)
        
        # Check if limit exceeded
        if len(requests) >= requests_per_window:
            oldest_request = min(requests) if requests else current_time
            retry_after = int(oldest_request + window_seconds - current_time)
            
            return RateLimitResult(
                allowed=False,
                retry_after=max(retry_after, 1),
                requests_remaining=0,
                reset_time=oldest_request + window_seconds
            )
        
        # Add current request
        await self.storage.add_request(key, current_time, window_seconds)
        
        return RateLimitResult(
            allowed=True,
            requests_remaining=requests_per_window - len(requests) - 1,
            reset_time=current_time + window_seconds
        )