"""
Enhanced error handling and logging for the metrics collection system.

This module provides comprehensive error handling, retry logic, circuit breaker
patterns, and structured logging for all metrics collection components.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Callable, Union
from dataclasses import dataclass, field
from enum import Enum
from functools import wraps
import traceback
from contextlib import asynccontextmanager

# Import the core error handler
try:
    from core_modules.error_handler import (
        ErrorHandler, ErrorSeverity, ErrorCategory, ErrorContext, AuraError,
        handle_error as core_handle_error
    )
    CORE_ERROR_HANDLER_AVAILABLE = True
except ImportError:
    CORE_ERROR_HANDLER_AVAILABLE = False


class MetricsErrorType(Enum):
    """Specific error types for metrics collection system."""
    COLLECTION_ERROR = "collection_error"
    STORAGE_ERROR = "storage_error"
    BUFFER_ERROR = "buffer_error"
    VALIDATION_ERROR = "validation_error"
    QUERY_ERROR = "query_error"
    AGGREGATION_ERROR = "aggregation_error"
    NETWORK_ERROR = "network_error"
    TIMEOUT_ERROR = "timeout_error"
    RESOURCE_ERROR = "resource_error"
    CONFIGURATION_ERROR = "configuration_error"


class CircuitBreakerState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, rejecting requests
    HALF_OPEN = "half_open"  # Testing if service recovered


@dataclass
class RetryConfig:
    """Configuration for retry logic."""
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 60.0
    exponential_base: float = 2.0
    jitter: bool = True
    backoff_multiplier: float = 1.0
    
    def __post_init__(self):
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if self.base_delay <= 0:
            raise ValueError("base_delay must be positive")
        if self.max_delay <= 0:
            raise ValueError("max_delay must be positive")
        if self.exponential_base <= 1:
            raise ValueError("exponential_base must be greater than 1")


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker."""
    failure_threshold: int = 5
    recovery_timeout: float = 60.0
    success_threshold: int = 3
    timeout: float = 30.0
    
    def __post_init__(self):
        if self.failure_threshold < 1:
            raise ValueError("failure_threshold must be at least 1")
        if self.recovery_timeout <= 0:
            raise ValueError("recovery_timeout must be positive")
        if self.success_threshold < 1:
            raise ValueError("success_threshold must be at least 1")
        if self.timeout <= 0:
            raise ValueError("timeout must be positive")


@dataclass
class ErrorStats:
    """Statistics for error tracking."""
    total_errors: int = 0
    errors_by_type: Dict[str, int] = field(default_factory=dict)
    errors_by_component: Dict[str, int] = field(default_factory=dict)
    retry_attempts: int = 0
    successful_retries: int = 0
    circuit_breaker_trips: int = 0
    last_error_time: Optional[datetime] = None
    error_rate_per_minute: float = 0.0


class CircuitBreaker:
    """Circuit breaker implementation for fault tolerance."""
    
    def __init__(self, config: CircuitBreakerConfig, name: str = "default"):
        self.config = config
        self.name = name
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[float] = None
        self.logger = logging.getLogger(f"{__name__}.CircuitBreaker.{name}")
    
    async def call(self, func: Callable, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        if self.state == CircuitBreakerState.OPEN:
            if self._should_attempt_reset():
                self.state = CircuitBreakerState.HALF_OPEN
                self.logger.info(f"Circuit breaker {self.name} transitioning to HALF_OPEN")
            else:
                raise CircuitBreakerOpenError(f"Circuit breaker {self.name} is OPEN")
        
        try:
            # Execute with timeout
            result = await asyncio.wait_for(func(*args, **kwargs), timeout=self.config.timeout)
            self._on_success()
            return result
            
        except asyncio.TimeoutError:
            self._on_failure()
            raise TimeoutError(f"Operation timed out after {self.config.timeout}s")
        except Exception as e:
            self._on_failure()
            raise
    
    def _should_attempt_reset(self) -> bool:
        """Check if circuit breaker should attempt to reset."""
        if self.last_failure_time is None:
            return True
        return time.time() - self.last_failure_time >= self.config.recovery_timeout
    
    def _on_success(self):
        """Handle successful operation."""
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.config.success_threshold:
                self.state = CircuitBreakerState.CLOSED
                self.failure_count = 0
                self.success_count = 0
                self.logger.info(f"Circuit breaker {self.name} reset to CLOSED")
        else:
            self.failure_count = 0
    
    def _on_failure(self):
        """Handle failed operation."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.state = CircuitBreakerState.OPEN
            self.success_count = 0
            self.logger.warning(f"Circuit breaker {self.name} failed in HALF_OPEN, returning to OPEN")
        elif self.failure_count >= self.config.failure_threshold:
            self.state = CircuitBreakerState.OPEN
            self.logger.error(f"Circuit breaker {self.name} tripped to OPEN after {self.failure_count} failures")
    
    def get_state(self) -> Dict[str, Any]:
        """Get current circuit breaker state."""
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "last_failure_time": self.last_failure_time
        }


class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is open."""
    pass


class MetricsErrorHandler:
    """Enhanced error handler for metrics collection system."""
    
    def __init__(self, service_name: str = "health_monitoring_service"):
        self.service_name = service_name
        self.logger = logging.getLogger(f"{__name__}.{service_name}")
        
        # Error statistics
        self.stats = ErrorStats()
        
        # Circuit breakers for different components
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        
        # Error history for analysis
        self.error_history: List[Dict[str, Any]] = []
        self.max_history_size = 1000
        
        # Setup structured logging
        self._setup_structured_logging()
        
        # Initialize core error handler if available
        self.core_handler = None
        if CORE_ERROR_HANDLER_AVAILABLE:
            try:
                from core_modules.error_handler import get_error_handler
                self.core_handler = get_error_handler()
                self.logger.info("Integrated with core error handler")
            except Exception as e:
                self.logger.warning(f"Could not integrate with core error handler: {e}")
    
    def _setup_structured_logging(self):
        """Setup structured logging for metrics errors."""
        # Create metrics-specific log formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - [%(component)s] %(message)s',
            defaults={'component': 'unknown'}
        )
        
        # Ensure logger has appropriate handlers
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)
    
    def create_circuit_breaker(self, name: str, config: Optional[CircuitBreakerConfig] = None) -> CircuitBreaker:
        """Create a circuit breaker for a component."""
        config = config or CircuitBreakerConfig()
        circuit_breaker = CircuitBreaker(config, name)
        self.circuit_breakers[name] = circuit_breaker
        self.logger.info(f"Created circuit breaker for {name}")
        return circuit_breaker
    
    def get_circuit_breaker(self, name: str) -> Optional[CircuitBreaker]:
        """Get circuit breaker by name."""
        return self.circuit_breakers.get(name)
    
    async def handle_error(self,
                          error: Exception,
                          error_type: MetricsErrorType,
                          component: str,
                          operation: str,
                          context: Optional[Dict[str, Any]] = None,
                          severity: str = "medium",
                          auto_recover: bool = False) -> Dict[str, Any]:
        """
        Handle an error with comprehensive logging and recovery.
        
        Args:
            error: The exception that occurred
            error_type: Type of metrics error
            component: Component where error occurred
            operation: Operation that failed
            context: Additional context information
            severity: Error severity level
            auto_recover: Whether to attempt automatic recovery
            
        Returns:
            Dictionary with error handling results
        """
        error_info = {
            "timestamp": datetime.utcnow().isoformat(),
            "error_type": error_type.value,
            "component": component,
            "operation": operation,
            "message": str(error),
            "exception_type": type(error).__name__,
            "context": context or {},
            "severity": severity,
            "stack_trace": traceback.format_exc()
        }
        
        # Update statistics
        self._update_error_stats(error_type, component)
        
        # Add to error history
        self._add_to_history(error_info)
        
        # Log the error with structured information
        self._log_structured_error(error_info)
        
        # Use core error handler if available
        if self.core_handler:
            try:
                severity_map = {
                    "low": ErrorSeverity.LOW,
                    "medium": ErrorSeverity.MEDIUM,
                    "high": ErrorSeverity.HIGH,
                    "critical": ErrorSeverity.CRITICAL
                }
                
                category_map = {
                    MetricsErrorType.STORAGE_ERROR: ErrorCategory.SYSTEM,
                    MetricsErrorType.NETWORK_ERROR: ErrorCategory.NETWORK,
                    MetricsErrorType.CONFIGURATION_ERROR: ErrorCategory.CONFIGURATION,
                    MetricsErrorType.VALIDATION_ERROR: ErrorCategory.USER_INPUT,
                }
                
                core_severity = severity_map.get(severity, ErrorSeverity.MEDIUM)
                core_category = category_map.get(error_type, ErrorCategory.SERVICE)
                
                aura_error = core_handle_error(
                    exception=error,
                    severity=core_severity,
                    category=core_category,
                    service=self.service_name,
                    auto_recover=auto_recover
                )
                
                error_info["core_error_id"] = aura_error.error_id
                
            except Exception as e:
                self.logger.warning(f"Failed to use core error handler: {e}")
        
        return error_info
    
    def _update_error_stats(self, error_type: MetricsErrorType, component: str):
        """Update error statistics."""
        self.stats.total_errors += 1
        self.stats.last_error_time = datetime.utcnow()
        
        # Update by type
        type_key = error_type.value
        self.stats.errors_by_type[type_key] = self.stats.errors_by_type.get(type_key, 0) + 1
        
        # Update by component
        self.stats.errors_by_component[component] = self.stats.errors_by_component.get(component, 0) + 1
        
        # Calculate error rate (errors per minute over last hour)
        self._calculate_error_rate()
    
    def _calculate_error_rate(self):
        """Calculate current error rate per minute."""
        now = datetime.utcnow()
        one_hour_ago = now - timedelta(hours=1)
        
        recent_errors = [
            error for error in self.error_history
            if datetime.fromisoformat(error["timestamp"]) > one_hour_ago
        ]
        
        self.stats.error_rate_per_minute = len(recent_errors) / 60.0
    
    def _add_to_history(self, error_info: Dict[str, Any]):
        """Add error to history with size management."""
        self.error_history.append(error_info)
        
        # Maintain history size limit
        if len(self.error_history) > self.max_history_size:
            self.error_history = self.error_history[-self.max_history_size:]
    
    def _log_structured_error(self, error_info: Dict[str, Any]):
        """Log error with structured information."""
        component = error_info["component"]
        severity = error_info["severity"]
        
        # Create log message
        message = (f"[{error_info['error_type']}] {error_info['operation']} failed: "
                  f"{error_info['message']}")
        
        # Log with appropriate level
        extra = {"component": component}
        
        if severity == "critical":
            self.logger.critical(message, extra=extra)
        elif severity == "high":
            self.logger.error(message, extra=extra)
        elif severity == "medium":
            self.logger.warning(message, extra=extra)
        else:
            self.logger.info(message, extra=extra)
        
        # Log context if available
        if error_info["context"]:
            self.logger.debug(f"Error context: {error_info['context']}", extra=extra)
    
    async def retry_with_backoff(self,
                               func: Callable,
                               config: Optional[RetryConfig] = None,
                               error_type: MetricsErrorType = MetricsErrorType.COLLECTION_ERROR,
                               component: str = "unknown",
                               operation: str = "unknown",
                               *args, **kwargs) -> Any:
        """
        Execute function with retry logic and exponential backoff.
        
        Args:
            func: Function to execute
            config: Retry configuration
            error_type: Type of error for logging
            component: Component name for logging
            operation: Operation name for logging
            *args, **kwargs: Arguments for the function
            
        Returns:
            Function result
            
        Raises:
            Exception: Last exception if all retries failed
        """
        config = config or RetryConfig()
        last_exception = None
        
        for attempt in range(config.max_attempts):
            try:
                self.stats.retry_attempts += 1
                
                if asyncio.iscoroutinefunction(func):
                    result = await func(*args, **kwargs)
                else:
                    result = func(*args, **kwargs)
                
                if attempt > 0:
                    self.stats.successful_retries += 1
                    self.logger.info(f"Retry successful for {component}.{operation} on attempt {attempt + 1}")
                
                return result
                
            except Exception as e:
                last_exception = e
                
                if attempt == config.max_attempts - 1:
                    # Last attempt failed
                    await self.handle_error(
                        error=e,
                        error_type=error_type,
                        component=component,
                        operation=operation,
                        context={"attempt": attempt + 1, "max_attempts": config.max_attempts},
                        severity="high"
                    )
                    break
                
                # Calculate delay for next attempt
                delay = min(
                    config.base_delay * (config.exponential_base ** attempt) * config.backoff_multiplier,
                    config.max_delay
                )
                
                # Add jitter if enabled
                if config.jitter:
                    import random
                    delay *= (0.5 + random.random() * 0.5)
                
                self.logger.warning(
                    f"Attempt {attempt + 1} failed for {component}.{operation}, "
                    f"retrying in {delay:.2f}s: {str(e)}"
                )
                
                await asyncio.sleep(delay)
        
        # All retries failed
        raise last_exception
    
    @asynccontextmanager
    async def error_context(self,
                           component: str,
                           operation: str,
                           error_type: MetricsErrorType = MetricsErrorType.COLLECTION_ERROR,
                           auto_recover: bool = False):
        """
        Context manager for automatic error handling.
        
        Usage:
            async with error_handler.error_context("collector", "collect_metrics"):
                # Your code here
                pass
        """
        try:
            yield
        except Exception as e:
            await self.handle_error(
                error=e,
                error_type=error_type,
                component=component,
                operation=operation,
                auto_recover=auto_recover
            )
            raise
    
    def get_error_stats(self) -> Dict[str, Any]:
        """Get comprehensive error statistics."""
        return {
            "total_errors": self.stats.total_errors,
            "errors_by_type": dict(self.stats.errors_by_type),
            "errors_by_component": dict(self.stats.errors_by_component),
            "retry_attempts": self.stats.retry_attempts,
            "successful_retries": self.stats.successful_retries,
            "circuit_breaker_trips": self.stats.circuit_breaker_trips,
            "last_error_time": self.stats.last_error_time.isoformat() if self.stats.last_error_time else None,
            "error_rate_per_minute": self.stats.error_rate_per_minute,
            "circuit_breakers": {
                name: cb.get_state() for name, cb in self.circuit_breakers.items()
            }
        }
    
    def get_recent_errors(self, limit: int = 10, component: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get recent errors, optionally filtered by component."""
        errors = self.error_history
        
        if component:
            errors = [e for e in errors if e.get("component") == component]
        
        return errors[-limit:]
    
    def clear_error_history(self):
        """Clear error history but keep statistics."""
        self.error_history.clear()
        self.logger.info("Error history cleared")
    
    def reset_circuit_breaker(self, name: str) -> bool:
        """Manually reset a circuit breaker."""
        if name in self.circuit_breakers:
            cb = self.circuit_breakers[name]
            cb.state = CircuitBreakerState.CLOSED
            cb.failure_count = 0
            cb.success_count = 0
            cb.last_failure_time = None
            self.logger.info(f"Circuit breaker {name} manually reset")
            return True
        return False


def with_error_handling(error_type: MetricsErrorType,
                       component: str,
                       operation: Optional[str] = None,
                       severity: str = "medium",
                       auto_recover: bool = False,
                       retry_config: Optional[RetryConfig] = None):
    """
    Decorator for automatic error handling and retry logic.
    
    Args:
        error_type: Type of metrics error
        component: Component name
        operation: Operation name (defaults to function name)
        severity: Error severity level
        auto_recover: Whether to attempt automatic recovery
        retry_config: Retry configuration
    """
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Get error handler from first argument if it's a class instance
            error_handler = None
            if args and hasattr(args[0], '_error_handler'):
                error_handler = args[0]._error_handler
            else:
                # Create a default error handler
                error_handler = MetricsErrorHandler()
            
            op_name = operation or func.__name__
            
            if retry_config:
                return await error_handler.retry_with_backoff(
                    func, retry_config, error_type, component, op_name, *args, **kwargs
                )
            else:
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    await error_handler.handle_error(
                        error=e,
                        error_type=error_type,
                        component=component,
                        operation=op_name,
                        severity=severity,
                        auto_recover=auto_recover
                    )
                    raise
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            # For sync functions, create async wrapper
            return asyncio.run(async_wrapper(*args, **kwargs))
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator


# Global error handler instance for metrics
_metrics_error_handler: Optional[MetricsErrorHandler] = None

def get_metrics_error_handler() -> MetricsErrorHandler:
    """Get global metrics error handler instance."""
    global _metrics_error_handler
    if _metrics_error_handler is None:
        _metrics_error_handler = MetricsErrorHandler()
    return _metrics_error_handler