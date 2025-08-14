#!/usr/bin/env python3
"""
Enhanced Error Handling Patterns for AURA
Standardized error handling with circuit breakers and fallbacks
"""

import asyncio
import time
from typing import Dict, Any, Optional, Callable, TypeVar, Generic
from dataclasses import dataclass
from enum import Enum
import functools
import logging

logger = logging.getLogger(__name__)

T = TypeVar('T')

class CircuitState(Enum):
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered

@dataclass
class CircuitBreakerConfig:
    """Circuit breaker configuration."""
    failure_threshold: int = 5
    recovery_timeout: int = 60
    success_threshold: int = 2
    timeout: float = 30.0

class CircuitBreaker:
    """Circuit breaker implementation."""
    
    def __init__(self, config: CircuitBreakerConfig):
        self.config = config
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = 0
        self.lock = asyncio.Lock()
    
    async def call(self, func: Callable[..., T], *args, **kwargs) -> T:
        """Execute function with circuit breaker protection."""
        async with self.lock:
            if self.state == CircuitState.OPEN:
                if time.time() - self.last_failure_time < self.config.recovery_timeout:
                    raise CircuitBreakerOpenError("Circuit breaker is open")
                else:
                    self.state = CircuitState.HALF_OPEN
                    self.success_count = 0
            
            try:
                if asyncio.iscoroutinefunction(func):
                    result = await asyncio.wait_for(func(*args, **kwargs), timeout=self.config.timeout)
                else:
                    result = func(*args, **kwargs)
                
                await self._on_success()
                return result
                
            except Exception as e:
                await self._on_failure()
                raise
    
    async def _on_success(self):
        """Handle successful execution."""
        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.config.success_threshold:
                self.state = CircuitState.CLOSED
                self.failure_count = 0
        elif self.state == CircuitState.CLOSED:
            self.failure_count = 0
    
    async def _on_failure(self):
        """Handle failed execution."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.config.failure_threshold:
            self.state = CircuitState.OPEN

class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is open."""
    pass

def with_circuit_breaker(name: str, config: CircuitBreakerConfig = None):
    """Decorator to add circuit breaker protection."""
    if config is None:
        config = CircuitBreakerConfig()
    
    # Global circuit breaker registry
    if not hasattr(with_circuit_breaker, 'breakers'):
        with_circuit_breaker.breakers = {}
    
    if name not in with_circuit_breaker.breakers:
        with_circuit_breaker.breakers[name] = CircuitBreaker(config)
    
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            breaker = with_circuit_breaker.breakers[name]
            return await breaker.call(func, *args, **kwargs)
        return wrapper
    return decorator

def with_fallback(fallback_func: Callable):
    """Decorator to add fallback functionality."""
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                if asyncio.iscoroutinefunction(func):
                    return await func(*args, **kwargs)
                else:
                    return func(*args, **kwargs)
            except Exception as e:
                logger.warning(f"Primary function {func.__name__} failed, using fallback: {e}")
                if asyncio.iscoroutinefunction(fallback_func):
                    return await fallback_func(*args, **kwargs)
                else:
                    return fallback_func(*args, **kwargs)
        return wrapper
    return decorator

def with_retry(max_attempts: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """Decorator to add retry functionality with exponential backoff."""
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_attempts):
                try:
                    if asyncio.iscoroutinefunction(func):
                        return await func(*args, **kwargs)
                    else:
                        return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        logger.warning(f"Attempt {attempt + 1} failed for {func.__name__}: {e}. Retrying in {current_delay}s")
                        await asyncio.sleep(current_delay)
                        current_delay *= backoff
                    else:
                        logger.error(f"All {max_attempts} attempts failed for {func.__name__}")
            
            raise last_exception
        return wrapper
    return decorator

# Example usage patterns for AURA services
class ServiceErrorHandler:
    """Standardized error handler for AURA services."""
    
    def __init__(self, service_name: str):
        self.service_name = service_name
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
    
    def get_circuit_breaker(self, operation: str) -> CircuitBreaker:
        """Get or create circuit breaker for operation."""
        if operation not in self.circuit_breakers:
            config = CircuitBreakerConfig(
                failure_threshold=5,
                recovery_timeout=60,
                success_threshold=2
            )
            self.circuit_breakers[operation] = CircuitBreaker(config)
        return self.circuit_breakers[operation]
    
    @with_circuit_breaker("database", CircuitBreakerConfig(failure_threshold=3))
    @with_retry(max_attempts=3, delay=0.5)
    async def safe_database_operation(self, operation: Callable, *args, **kwargs):
        """Execute database operation with protection."""
        return await operation(*args, **kwargs)
    
    @with_circuit_breaker("external_api", CircuitBreakerConfig(failure_threshold=5, timeout=10.0))
    @with_fallback(lambda *args, **kwargs: {"status": "unavailable", "data": None})
    async def safe_external_api_call(self, api_call: Callable, *args, **kwargs):
        """Execute external API call with fallback."""
        return await api_call(*args, **kwargs)
    
    @with_retry(max_attempts=2, delay=1.0)
    async def safe_model_inference(self, model_func: Callable, *args, **kwargs):
        """Execute model inference with retry."""
        return await model_func(*args, **kwargs)

# Usage example for services
"""
# In your service:
error_handler = ServiceErrorHandler("llm_service")

# Database operations
async def get_user_data(user_id: str):
    return await error_handler.safe_database_operation(
        db.get_user, user_id
    )

# External API calls
async def search_web(query: str):
    return await error_handler.safe_external_api_call(
        brave_search_api, query
    )

# Model inference
async def generate_response(prompt: str):
    return await error_handler.safe_model_inference(
        llm_model.generate, prompt
    )
"""