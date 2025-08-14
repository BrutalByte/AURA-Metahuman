"""Resilience management with circuit breakers, retry logic, and failover."""

import asyncio
import time
import random
from typing import Dict, List, Optional, Any, Callable, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import structlog

logger = structlog.get_logger(__name__)


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, requests blocked
    HALF_OPEN = "half_open"  # Testing if service recovered


@dataclass
class CircuitBreakerConfig:
    """Circuit breaker configuration."""
    failure_threshold: int = 5  # Failures before opening
    recovery_timeout: float = 60.0  # Seconds before trying half-open
    success_threshold: int = 3  # Successes needed to close from half-open
    timeout: float = 30.0  # Request timeout
    
    
@dataclass
class RetryConfig:
    """Retry configuration."""
    max_attempts: int = 3
    base_delay: float = 1.0  # Base delay in seconds
    max_delay: float = 60.0  # Maximum delay
    backoff_factor: float = 2.0  # Exponential backoff multiplier
    jitter: bool = True  # Add random jitter to delays


@dataclass
class CircuitBreakerMetrics:
    """Circuit breaker metrics."""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    consecutive_failures: int = 0
    consecutive_successes: int = 0
    last_failure_time: Optional[datetime] = None
    last_success_time: Optional[datetime] = None
    state_changes: int = 0
    time_in_open_state: float = 0.0
    
    def record_success(self):
        """Record a successful request."""
        self.total_requests += 1
        self.successful_requests += 1
        self.consecutive_successes += 1
        self.consecutive_failures = 0
        self.last_success_time = datetime.utcnow()
    
    def record_failure(self):
        """Record a failed request."""
        self.total_requests += 1
        self.failed_requests += 1
        self.consecutive_failures += 1
        self.consecutive_successes = 0
        self.last_failure_time = datetime.utcnow()
    
    def get_failure_rate(self) -> float:
        """Get failure rate percentage."""
        if self.total_requests == 0:
            return 0.0
        return (self.failed_requests / self.total_requests) * 100.0


class CircuitBreaker:
    """Circuit breaker implementation for resilience."""
    
    def __init__(self, name: str, config: CircuitBreakerConfig):
        self.name = name
        self.config = config
        self.state = CircuitState.CLOSED
        self.metrics = CircuitBreakerMetrics()
        self.state_changed_at = datetime.utcnow()
        self.lock = asyncio.Lock()
        
        # Callbacks
        self.state_change_callbacks: List[Callable[[str, CircuitState, CircuitState], None]] = []
    
    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function through circuit breaker."""
        async with self.lock:
            # Check if circuit is open
            if self.state == CircuitState.OPEN:
                if self._should_attempt_reset():
                    await self._transition_to_half_open()
                else:
                    raise CircuitBreakerOpenError(f"Circuit breaker {self.name} is open")
            
            # Execute the function
            try:
                start_time = time.time()
                
                # Apply timeout
                result = await asyncio.wait_for(
                    func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs),
                    timeout=self.config.timeout
                )
                
                # Record success
                await self._record_success()
                
                return result
            
            except Exception as e:
                # Record failure
                await self._record_failure()
                raise
    
    def _should_attempt_reset(self) -> bool:
        """Check if circuit should attempt to reset from open to half-open."""
        if self.state != CircuitState.OPEN:
            return False
        
        time_since_open = (datetime.utcnow() - self.state_changed_at).total_seconds()
        return time_since_open >= self.config.recovery_timeout
    
    async def _record_success(self):
        """Record successful execution."""
        self.metrics.record_success()
        
        if self.state == CircuitState.HALF_OPEN:
            if self.metrics.consecutive_successes >= self.config.success_threshold:
                await self._transition_to_closed()
    
    async def _record_failure(self):
        """Record failed execution."""
        self.metrics.record_failure()
        
        if self.state == CircuitState.CLOSED:
            if self.metrics.consecutive_failures >= self.config.failure_threshold:
                await self._transition_to_open()
        elif self.state == CircuitState.HALF_OPEN:
            await self._transition_to_open()
    
    async def _transition_to_open(self):
        """Transition circuit to open state."""
        old_state = self.state
        self.state = CircuitState.OPEN
        self.state_changed_at = datetime.utcnow()
        self.metrics.state_changes += 1
        
        logger.warning("Circuit breaker opened", 
                      name=self.name,
                      consecutive_failures=self.metrics.consecutive_failures)
        
        await self._notify_state_change(old_state, self.state)
    
    async def _transition_to_half_open(self):
        """Transition circuit to half-open state."""
        old_state = self.state
        self.state = CircuitState.HALF_OPEN
        self.state_changed_at = datetime.utcnow()
        self.metrics.state_changes += 1
        
        logger.info("Circuit breaker half-opened", name=self.name)
        
        await self._notify_state_change(old_state, self.state)
    
    async def _transition_to_closed(self):
        """Transition circuit to closed state."""
        old_state = self.state
        self.state = CircuitState.CLOSED
        self.state_changed_at = datetime.utcnow()
        self.metrics.state_changes += 1
        
        # Update time in open state
        if old_state == CircuitState.OPEN:
            self.metrics.time_in_open_state += (
                datetime.utcnow() - self.state_changed_at
            ).total_seconds()
        
        logger.info("Circuit breaker closed", name=self.name)
        
        await self._notify_state_change(old_state, self.state)
    
    async def _notify_state_change(self, old_state: CircuitState, new_state: CircuitState):
        """Notify state change callbacks."""
        for callback in self.state_change_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(self.name, old_state, new_state)
                else:
                    callback(self.name, old_state, new_state)
            except Exception as e:
                logger.error("Error in circuit breaker callback", error=str(e))
    
    def add_state_change_callback(self, callback: Callable[[str, CircuitState, CircuitState], None]):
        """Add state change callback."""
        self.state_change_callbacks.append(callback)
    
    def get_status(self) -> Dict[str, Any]:
        """Get circuit breaker status."""
        return {
            "name": self.name,
            "state": self.state.value,
            "metrics": {
                "total_requests": self.metrics.total_requests,
                "successful_requests": self.metrics.successful_requests,
                "failed_requests": self.metrics.failed_requests,
                "consecutive_failures": self.metrics.consecutive_failures,
                "consecutive_successes": self.metrics.consecutive_successes,
                "failure_rate": self.metrics.get_failure_rate(),
                "state_changes": self.metrics.state_changes,
                "time_in_open_state": self.metrics.time_in_open_state
            },
            "config": {
                "failure_threshold": self.config.failure_threshold,
                "recovery_timeout": self.config.recovery_timeout,
                "success_threshold": self.config.success_threshold,
                "timeout": self.config.timeout
            },
            "state_changed_at": self.state_changed_at.isoformat(),
            "time_in_current_state": (datetime.utcnow() - self.state_changed_at).total_seconds()
        }


class CircuitBreakerOpenError(Exception):
    """Exception raised when circuit breaker is open."""
    pass


class RetryManager:
    """Retry manager with exponential backoff and jitter."""
    
    def __init__(self, config: RetryConfig):
        self.config = config
    
    async def execute_with_retry(
        self, 
        func: Callable, 
        *args, 
        retryable_exceptions: tuple = (Exception,),
        **kwargs
    ) -> Any:
        """Execute function with retry logic."""
        last_exception = None
        
        for attempt in range(self.config.max_attempts):
            try:
                if asyncio.iscoroutinefunction(func):
                    return await func(*args, **kwargs)
                else:
                    return func(*args, **kwargs)
            
            except retryable_exceptions as e:
                last_exception = e
                
                if attempt == self.config.max_attempts - 1:
                    # Last attempt failed
                    logger.error("All retry attempts failed", 
                               attempts=self.config.max_attempts,
                               error=str(e))
                    raise
                
                # Calculate delay for next attempt
                delay = self._calculate_delay(attempt)
                
                logger.warning("Retry attempt failed, retrying", 
                             attempt=attempt + 1,
                             max_attempts=self.config.max_attempts,
                             delay=delay,
                             error=str(e))
                
                await asyncio.sleep(delay)
            
            except Exception as e:
                # Non-retryable exception
                logger.error("Non-retryable exception occurred", error=str(e))
                raise
        
        # Should not reach here
        raise last_exception
    
    def _calculate_delay(self, attempt: int) -> float:
        """Calculate delay for retry attempt."""
        # Exponential backoff
        delay = self.config.base_delay * (self.config.backoff_factor ** attempt)
        
        # Cap at max delay
        delay = min(delay, self.config.max_delay)
        
        # Add jitter if enabled
        if self.config.jitter:
            jitter_range = delay * 0.1  # 10% jitter
            delay += random.uniform(-jitter_range, jitter_range)
        
        return max(0, delay)  # Ensure non-negativeclass Res
ilienceManager:
    """Comprehensive resilience manager combining circuit breakers, retries, and failover."""
    
    def __init__(self):
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.retry_managers: Dict[str, RetryManager] = {}
        self.failover_strategies: Dict[str, Callable] = {}
        
        # Default configurations
        self.default_circuit_config = CircuitBreakerConfig()
        self.default_retry_config = RetryConfig()
        
        # Metrics
        self.total_executions = 0
        self.successful_executions = 0
        self.failed_executions = 0
        self.circuit_breaker_trips = 0
        self.retry_attempts = 0
        self.failover_activations = 0
    
    def create_circuit_breaker(
        self, 
        name: str, 
        config: Optional[CircuitBreakerConfig] = None
    ) -> CircuitBreaker:
        """Create a circuit breaker."""
        config = config or self.default_circuit_config
        circuit_breaker = CircuitBreaker(name, config)
        
        # Add callback to track trips
        circuit_breaker.add_state_change_callback(self._on_circuit_state_change)
        
        self.circuit_breakers[name] = circuit_breaker
        
        logger.info("Created circuit breaker", name=name)
        
        return circuit_breaker
    
    def create_retry_manager(
        self, 
        name: str, 
        config: Optional[RetryConfig] = None
    ) -> RetryManager:
        """Create a retry manager."""
        config = config or self.default_retry_config
        retry_manager = RetryManager(config)
        
        self.retry_managers[name] = retry_manager
        
        logger.info("Created retry manager", name=name)
        
        return retry_manager
    
    def register_failover_strategy(self, name: str, strategy: Callable):
        """Register a failover strategy."""
        self.failover_strategies[name] = strategy
        
        logger.info("Registered failover strategy", name=name)
    
    async def execute_with_resilience(
        self,
        func: Callable,
        *args,
        circuit_breaker_name: Optional[str] = None,
        retry_manager_name: Optional[str] = None,
        failover_strategy_name: Optional[str] = None,
        retryable_exceptions: tuple = (Exception,),
        **kwargs
    ) -> Any:
        """Execute function with full resilience (circuit breaker + retry + failover)."""
        
        self.total_executions += 1
        
        try:
            # Get circuit breaker if specified
            circuit_breaker = None
            if circuit_breaker_name:
                circuit_breaker = self.circuit_breakers.get(circuit_breaker_name)
                if not circuit_breaker:
                    circuit_breaker = self.create_circuit_breaker(circuit_breaker_name)
            
            # Get retry manager if specified
            retry_manager = None
            if retry_manager_name:
                retry_manager = self.retry_managers.get(retry_manager_name)
                if not retry_manager:
                    retry_manager = self.create_retry_manager(retry_manager_name)
            
            # Execute with circuit breaker and retry
            if circuit_breaker and retry_manager:
                result = await retry_manager.execute_with_retry(
                    circuit_breaker.call,
                    func, *args,
                    retryable_exceptions=retryable_exceptions,
                    **kwargs
                )
            elif circuit_breaker:
                result = await circuit_breaker.call(func, *args, **kwargs)
            elif retry_manager:
                result = await retry_manager.execute_with_retry(
                    func, *args,
                    retryable_exceptions=retryable_exceptions,
                    **kwargs
                )
            else:
                # No resilience mechanisms
                if asyncio.iscoroutinefunction(func):
                    result = await func(*args, **kwargs)
                else:
                    result = func(*args, **kwargs)
            
            self.successful_executions += 1
            return result
        
        except CircuitBreakerOpenError:
            # Circuit breaker is open, try failover
            if failover_strategy_name and failover_strategy_name in self.failover_strategies:
                logger.info("Circuit breaker open, attempting failover", 
                           strategy=failover_strategy_name)
                
                try:
                    failover_func = self.failover_strategies[failover_strategy_name]
                    result = await failover_func(*args, **kwargs)
                    self.failover_activations += 1
                    self.successful_executions += 1
                    return result
                except Exception as e:
                    logger.error("Failover strategy failed", 
                               strategy=failover_strategy_name, error=str(e))
                    self.failed_executions += 1
                    raise
            else:
                self.failed_executions += 1
                raise
        
        except Exception as e:
            self.failed_executions += 1
            raise
    
    async def _on_circuit_state_change(
        self, 
        name: str, 
        old_state: CircuitState, 
        new_state: CircuitState
    ):
        """Handle circuit breaker state changes."""
        if new_state == CircuitState.OPEN:
            self.circuit_breaker_trips += 1
            
            logger.warning("Circuit breaker tripped", 
                          name=name, 
                          total_trips=self.circuit_breaker_trips)
    
    def get_circuit_breaker(self, name: str) -> Optional[CircuitBreaker]:
        """Get circuit breaker by name."""
        return self.circuit_breakers.get(name)
    
    def get_retry_manager(self, name: str) -> Optional[RetryManager]:
        """Get retry manager by name."""
        return self.retry_managers.get(name)
    
    def get_resilience_status(self) -> Dict[str, Any]:
        """Get comprehensive resilience status."""
        circuit_breaker_status = {}
        for name, cb in self.circuit_breakers.items():
            circuit_breaker_status[name] = cb.get_status()
        
        return {
            "metrics": {
                "total_executions": self.total_executions,
                "successful_executions": self.successful_executions,
                "failed_executions": self.failed_executions,
                "success_rate": (self.successful_executions / self.total_executions * 100) if self.total_executions > 0 else 100.0,
                "circuit_breaker_trips": self.circuit_breaker_trips,
                "retry_attempts": self.retry_attempts,
                "failover_activations": self.failover_activations
            },
            "circuit_breakers": circuit_breaker_status,
            "retry_managers": list(self.retry_managers.keys()),
            "failover_strategies": list(self.failover_strategies.keys())
        }
    
    async def reset_circuit_breaker(self, name: str) -> bool:
        """Manually reset a circuit breaker to closed state."""
        if name not in self.circuit_breakers:
            return False
        
        circuit_breaker = self.circuit_breakers[name]
        
        async with circuit_breaker.lock:
            old_state = circuit_breaker.state
            circuit_breaker.state = CircuitState.CLOSED
            circuit_breaker.state_changed_at = datetime.utcnow()
            circuit_breaker.metrics.consecutive_failures = 0
            circuit_breaker.metrics.consecutive_successes = 0
            
            logger.info("Circuit breaker manually reset", name=name)
            
            await circuit_breaker._notify_state_change(old_state, CircuitState.CLOSED)
        
        return True
    
    def remove_circuit_breaker(self, name: str) -> bool:
        """Remove a circuit breaker."""
        if name in self.circuit_breakers:
            del self.circuit_breakers[name]
            logger.info("Circuit breaker removed", name=name)
            return True
        return False
    
    def remove_retry_manager(self, name: str) -> bool:
        """Remove a retry manager."""
        if name in self.retry_managers:
            del self.retry_managers[name]
            logger.info("Retry manager removed", name=name)
            return True
        return False
    
    def unregister_failover_strategy(self, name: str) -> bool:
        """Unregister a failover strategy."""
        if name in self.failover_strategies:
            del self.failover_strategies[name]
            logger.info("Failover strategy unregistered", name=name)
            return True
        return False


# Utility functions for common resilience patterns

async def with_circuit_breaker(
    func: Callable,
    circuit_breaker: CircuitBreaker,
    *args,
    **kwargs
) -> Any:
    """Execute function with circuit breaker protection."""
    return await circuit_breaker.call(func, *args, **kwargs)


async def with_retry(
    func: Callable,
    retry_manager: RetryManager,
    *args,
    retryable_exceptions: tuple = (Exception,),
    **kwargs
) -> Any:
    """Execute function with retry logic."""
    return await retry_manager.execute_with_retry(
        func, *args,
        retryable_exceptions=retryable_exceptions,
        **kwargs
    )


async def with_timeout(
    func: Callable,
    timeout: float,
    *args,
    **kwargs
) -> Any:
    """Execute function with timeout."""
    if asyncio.iscoroutinefunction(func):
        return await asyncio.wait_for(func(*args, **kwargs), timeout=timeout)
    else:
        return await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(None, func, *args, **kwargs),
            timeout=timeout
        )


# Decorator for easy resilience application

def resilient(
    circuit_breaker_name: Optional[str] = None,
    retry_manager_name: Optional[str] = None,
    failover_strategy_name: Optional[str] = None,
    circuit_config: Optional[CircuitBreakerConfig] = None,
    retry_config: Optional[RetryConfig] = None,
    retryable_exceptions: tuple = (Exception,)
):
    """Decorator to add resilience to functions."""
    
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Get or create resilience manager
            if not hasattr(wrapper, '_resilience_manager'):
                wrapper._resilience_manager = ResilienceManager()
            
            resilience_manager = wrapper._resilience_manager
            
            # Create circuit breaker if needed
            if circuit_breaker_name and circuit_breaker_name not in resilience_manager.circuit_breakers:
                resilience_manager.create_circuit_breaker(circuit_breaker_name, circuit_config)
            
            # Create retry manager if needed
            if retry_manager_name and retry_manager_name not in resilience_manager.retry_managers:
                resilience_manager.create_retry_manager(retry_manager_name, retry_config)
            
            # Execute with resilience
            return await resilience_manager.execute_with_resilience(
                func, *args,
                circuit_breaker_name=circuit_breaker_name,
                retry_manager_name=retry_manager_name,
                failover_strategy_name=failover_strategy_name,
                retryable_exceptions=retryable_exceptions,
                **kwargs
            )
        
        return wrapper
    
    return decorator