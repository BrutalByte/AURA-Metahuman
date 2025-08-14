"""
Unit tests for enhanced metrics error handling and logging.

Tests comprehensive error handling, retry logic, circuit breaker patterns,
and structured logging for the metrics collection system.
"""

import pytest
import asyncio
import time
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch

from core.metrics_error_handler import (
    MetricsErrorHandler,
    MetricsErrorType,
    RetryConfig,
    CircuitBreakerConfig,
    CircuitBreaker,
    CircuitBreakerState,
    CircuitBreakerOpenError,
    with_error_handling,
    get_metrics_error_handler
)


class TestRetryConfig:
    """Test retry configuration validation."""
    
    def test_valid_config(self):
        """Test valid retry configuration."""
        config = RetryConfig(
            max_attempts=5,
            base_delay=2.0,
            max_delay=30.0,
            exponential_base=2.0
        )
        assert config.max_attempts == 5
        assert config.base_delay == 2.0
        assert config.max_delay == 30.0
        assert config.exponential_base == 2.0
    
    def test_invalid_max_attempts(self):
        """Test invalid max_attempts raises ValueError."""
        with pytest.raises(ValueError, match="max_attempts must be at least 1"):
            RetryConfig(max_attempts=0)
    
    def test_invalid_base_delay(self):
        """Test invalid base_delay raises ValueError."""
        with pytest.raises(ValueError, match="base_delay must be positive"):
            RetryConfig(base_delay=0)
    
    def test_invalid_exponential_base(self):
        """Test invalid exponential_base raises ValueError."""
        with pytest.raises(ValueError, match="exponential_base must be greater than 1"):
            RetryConfig(exponential_base=1.0)


class TestCircuitBreakerConfig:
    """Test circuit breaker configuration validation."""
    
    def test_valid_config(self):
        """Test valid circuit breaker configuration."""
        config = CircuitBreakerConfig(
            failure_threshold=3,
            recovery_timeout=30.0,
            success_threshold=2,
            timeout=10.0
        )
        assert config.failure_threshold == 3
        assert config.recovery_timeout == 30.0
        assert config.success_threshold == 2
        assert config.timeout == 10.0
    
    def test_invalid_failure_threshold(self):
        """Test invalid failure_threshold raises ValueError."""
        with pytest.raises(ValueError, match="failure_threshold must be at least 1"):
            CircuitBreakerConfig(failure_threshold=0)
    
    def test_invalid_recovery_timeout(self):
        """Test invalid recovery_timeout raises ValueError."""
        with pytest.raises(ValueError, match="recovery_timeout must be positive"):
            CircuitBreakerConfig(recovery_timeout=0)


class TestCircuitBreaker:
    """Test circuit breaker functionality."""
    
    @pytest.fixture
    def circuit_breaker(self):
        """Create a circuit breaker for testing."""
        config = CircuitBreakerConfig(
            failure_threshold=2,
            recovery_timeout=1.0,
            success_threshold=1,
            timeout=0.5
        )
        return CircuitBreaker(config, "test")
    
    @pytest.mark.asyncio
    async def test_successful_call(self, circuit_breaker):
        """Test successful function call through circuit breaker."""
        async def success_func():
            return "success"
        
        result = await circuit_breaker.call(success_func)
        assert result == "success"
        assert circuit_breaker.state == CircuitBreakerState.CLOSED
        assert circuit_breaker.failure_count == 0
    
    @pytest.mark.asyncio
    async def test_failure_opens_circuit(self, circuit_breaker):
        """Test that failures open the circuit breaker."""
        async def fail_func():
            raise ValueError("test error")
        
        # First failure
        with pytest.raises(ValueError):
            await circuit_breaker.call(fail_func)
        assert circuit_breaker.state == CircuitBreakerState.CLOSED
        assert circuit_breaker.failure_count == 1
        
        # Second failure should open circuit
        with pytest.raises(ValueError):
            await circuit_breaker.call(fail_func)
        assert circuit_breaker.state == CircuitBreakerState.OPEN
        assert circuit_breaker.failure_count == 2
    
    @pytest.mark.asyncio
    async def test_open_circuit_rejects_calls(self, circuit_breaker):
        """Test that open circuit breaker rejects calls."""
        # Force circuit to open
        circuit_breaker.state = CircuitBreakerState.OPEN
        circuit_breaker.last_failure_time = time.time()
        
        async def any_func():
            return "should not execute"
        
        with pytest.raises(CircuitBreakerOpenError):
            await circuit_breaker.call(any_func)
    
    @pytest.mark.asyncio
    async def test_half_open_recovery(self, circuit_breaker):
        """Test circuit breaker recovery through half-open state."""
        # Force circuit to open and wait for recovery timeout
        circuit_breaker.state = CircuitBreakerState.OPEN
        circuit_breaker.last_failure_time = time.time() - 2.0  # Past recovery timeout
        
        async def success_func():
            return "recovered"
        
        result = await circuit_breaker.call(success_func)
        assert result == "recovered"
        assert circuit_breaker.state == CircuitBreakerState.CLOSED
        assert circuit_breaker.failure_count == 0
    
    @pytest.mark.asyncio
    async def test_timeout_handling(self, circuit_breaker):
        """Test circuit breaker timeout handling."""
        async def slow_func():
            await asyncio.sleep(1.0)  # Longer than timeout
            return "too slow"
        
        with pytest.raises(TimeoutError):
            await circuit_breaker.call(slow_func)
        assert circuit_breaker.failure_count == 1
    
    def test_get_state(self, circuit_breaker):
        """Test getting circuit breaker state."""
        state = circuit_breaker.get_state()
        assert state["name"] == "test"
        assert state["state"] == CircuitBreakerState.CLOSED.value
        assert state["failure_count"] == 0
        assert state["success_count"] == 0


class TestMetricsErrorHandler:
    """Test metrics error handler functionality."""
    
    @pytest.fixture
    def error_handler(self):
        """Create an error handler for testing."""
        return MetricsErrorHandler("test_service")
    
    def test_initialization(self, error_handler):
        """Test error handler initialization."""
        assert error_handler.service_name == "test_service"
        assert error_handler.stats.total_errors == 0
        assert len(error_handler.circuit_breakers) == 0
        assert len(error_handler.error_history) == 0
    
    def test_create_circuit_breaker(self, error_handler):
        """Test creating a circuit breaker."""
        config = CircuitBreakerConfig(failure_threshold=3)
        cb = error_handler.create_circuit_breaker("test_component", config)
        
        assert isinstance(cb, CircuitBreaker)
        assert cb.name == "test_component"
        assert cb.config.failure_threshold == 3
        assert "test_component" in error_handler.circuit_breakers
    
    def test_get_circuit_breaker(self, error_handler):
        """Test getting a circuit breaker by name."""
        error_handler.create_circuit_breaker("test")
        cb = error_handler.get_circuit_breaker("test")
        assert cb is not None
        assert cb.name == "test"
        
        # Test non-existent circuit breaker
        assert error_handler.get_circuit_breaker("nonexistent") is None
    
    @pytest.mark.asyncio
    async def test_handle_error(self, error_handler):
        """Test error handling functionality."""
        test_error = ValueError("test error")
        context = {"key": "value"}
        
        result = await error_handler.handle_error(
            error=test_error,
            error_type=MetricsErrorType.COLLECTION_ERROR,
            component="test_component",
            operation="test_operation",
            context=context,
            severity="high"
        )
        
        assert result["error_type"] == MetricsErrorType.COLLECTION_ERROR.value
        assert result["component"] == "test_component"
        assert result["operation"] == "test_operation"
        assert result["message"] == "test error"
        assert result["exception_type"] == "ValueError"
        assert result["context"] == context
        assert result["severity"] == "high"
        assert "timestamp" in result
        assert "stack_trace" in result
        
        # Check statistics were updated
        assert error_handler.stats.total_errors == 1
        assert error_handler.stats.errors_by_type[MetricsErrorType.COLLECTION_ERROR.value] == 1
        assert error_handler.stats.errors_by_component["test_component"] == 1
        
        # Check error was added to history
        assert len(error_handler.error_history) == 1
        assert error_handler.error_history[0] == result
    
    @pytest.mark.asyncio
    async def test_retry_with_backoff_success(self, error_handler):
        """Test successful retry with backoff."""
        call_count = 0
        
        async def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("temporary error")
            return "success"
        
        config = RetryConfig(max_attempts=5, base_delay=0.01)
        result = await error_handler.retry_with_backoff(
            flaky_func, config, MetricsErrorType.STORAGE_ERROR, "storage", "write"
        )
        
        assert result == "success"
        assert call_count == 3
        assert error_handler.stats.retry_attempts == 3
        assert error_handler.stats.successful_retries == 1
    
    @pytest.mark.asyncio
    async def test_retry_with_backoff_failure(self, error_handler):
        """Test retry with backoff that ultimately fails."""
        call_count = 0
        
        async def always_fail():
            nonlocal call_count
            call_count += 1
            raise ValueError("persistent error")
        
        config = RetryConfig(max_attempts=3, base_delay=0.01)
        
        with pytest.raises(ValueError, match="persistent error"):
            await error_handler.retry_with_backoff(
                always_fail, config, MetricsErrorType.STORAGE_ERROR, "storage", "write"
            )
        
        assert call_count == 3
        assert error_handler.stats.retry_attempts == 3
        assert error_handler.stats.successful_retries == 0
        assert error_handler.stats.total_errors == 1  # Final error logged
    
    @pytest.mark.asyncio
    async def test_error_context_manager(self, error_handler):
        """Test error context manager."""
        test_error = RuntimeError("context error")
        
        with pytest.raises(RuntimeError, match="context error"):
            async with error_handler.error_context(
                "test_component", "test_operation", MetricsErrorType.QUERY_ERROR
            ):
                raise test_error
        
        # Check error was handled
        assert error_handler.stats.total_errors == 1
        assert len(error_handler.error_history) == 1
        
        error_info = error_handler.error_history[0]
        assert error_info["component"] == "test_component"
        assert error_info["operation"] == "test_operation"
        assert error_info["error_type"] == MetricsErrorType.QUERY_ERROR.value
    
    def test_get_error_stats(self, error_handler):
        """Test getting error statistics."""
        # Add some test data
        error_handler.stats.total_errors = 5
        error_handler.stats.errors_by_type["test_type"] = 3
        error_handler.stats.errors_by_component["test_component"] = 2
        error_handler.stats.retry_attempts = 10
        error_handler.stats.successful_retries = 7
        
        stats = error_handler.get_error_stats()
        
        assert stats["total_errors"] == 5
        assert stats["errors_by_type"]["test_type"] == 3
        assert stats["errors_by_component"]["test_component"] == 2
        assert stats["retry_attempts"] == 10
        assert stats["successful_retries"] == 7
        assert "circuit_breakers" in stats
    
    def test_get_recent_errors(self, error_handler):
        """Test getting recent errors."""
        # Add test errors
        for i in range(15):
            error_handler.error_history.append({
                "timestamp": datetime.utcnow().isoformat(),
                "component": f"component_{i}",
                "message": f"error_{i}"
            })
        
        # Test default limit
        recent = error_handler.get_recent_errors()
        assert len(recent) == 10
        assert recent[-1]["message"] == "error_14"  # Most recent
        
        # Test custom limit
        recent = error_handler.get_recent_errors(limit=5)
        assert len(recent) == 5
        
        # Test component filter
        recent = error_handler.get_recent_errors(component="component_5")
        assert len(recent) == 1
        assert recent[0]["component"] == "component_5"
    
    def test_clear_error_history(self, error_handler):
        """Test clearing error history."""
        # Add test errors
        error_handler.error_history = [{"test": "error"}] * 5
        error_handler.stats.total_errors = 5
        
        error_handler.clear_error_history()
        
        assert len(error_handler.error_history) == 0
        assert error_handler.stats.total_errors == 5  # Stats preserved
    
    def test_reset_circuit_breaker(self, error_handler):
        """Test resetting circuit breaker."""
        # Create and trip circuit breaker
        cb = error_handler.create_circuit_breaker("test")
        cb.state = CircuitBreakerState.OPEN
        cb.failure_count = 5
        cb.last_failure_time = time.time()
        
        # Reset circuit breaker
        result = error_handler.reset_circuit_breaker("test")
        assert result is True
        assert cb.state == CircuitBreakerState.CLOSED
        assert cb.failure_count == 0
        assert cb.last_failure_time is None
        
        # Test non-existent circuit breaker
        result = error_handler.reset_circuit_breaker("nonexistent")
        assert result is False


class TestErrorHandlingDecorator:
    """Test error handling decorator."""
    
    @pytest.mark.asyncio
    async def test_decorator_with_async_function(self):
        """Test decorator with async function."""
        error_handler = MetricsErrorHandler("test")
        
        @with_error_handling(
            MetricsErrorType.VALIDATION_ERROR,
            "validator",
            "validate_data",
            severity="medium"
        )
        async def async_func_with_error():
            raise ValueError("validation failed")
        
        # Mock the error handler on the function
        async_func_with_error.__globals__['_metrics_error_handler'] = error_handler
        
        with pytest.raises(ValueError):
            await async_func_with_error()
    
    @pytest.mark.asyncio
    async def test_decorator_with_retry(self):
        """Test decorator with retry configuration."""
        call_count = 0
        
        @with_error_handling(
            MetricsErrorType.NETWORK_ERROR,
            "network",
            "send_request",
            retry_config=RetryConfig(max_attempts=3, base_delay=0.01)
        )
        async def flaky_network_call():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("network error")
            return "success"
        
        result = await flaky_network_call()
        assert result == "success"
        assert call_count == 3


class TestGlobalErrorHandler:
    """Test global error handler functionality."""
    
    def test_get_metrics_error_handler(self):
        """Test getting global metrics error handler."""
        handler1 = get_metrics_error_handler()
        handler2 = get_metrics_error_handler()
        
        # Should return the same instance
        assert handler1 is handler2
        assert isinstance(handler1, MetricsErrorHandler)


class TestErrorRateCalculation:
    """Test error rate calculation functionality."""
    
    @pytest.mark.asyncio
    async def test_error_rate_calculation(self):
        """Test error rate calculation over time."""
        error_handler = MetricsErrorHandler("test")
        
        # Add errors at different times
        now = datetime.utcnow()
        
        # Add recent errors (within last hour)
        for i in range(5):
            error_handler.error_history.append({
                "timestamp": (now - timedelta(minutes=i * 10)).isoformat(),
                "component": "test",
                "message": f"error_{i}"
            })
        
        # Add old errors (more than 1 hour ago)
        for i in range(3):
            error_handler.error_history.append({
                "timestamp": (now - timedelta(hours=2, minutes=i * 10)).isoformat(),
                "component": "test",
                "message": f"old_error_{i}"
            })
        
        # Calculate error rate
        error_handler._calculate_error_rate()
        
        # Should only count recent errors (5 errors / 60 minutes)
        expected_rate = 5 / 60.0
        assert abs(error_handler.stats.error_rate_per_minute - expected_rate) < 0.01


@pytest.mark.integration
class TestErrorHandlerIntegration:
    """Integration tests for error handler with other components."""
    
    @pytest.mark.asyncio
    async def test_integration_with_core_error_handler(self):
        """Test integration with core AURA error handler."""
        with patch('services.health_monitoring_service.core.metrics_error_handler.CORE_ERROR_HANDLER_AVAILABLE', True):
            with patch('services.health_monitoring_service.core.metrics_error_handler.core_handle_error') as mock_core:
                mock_core.return_value = Mock(error_id="AURA_123")
                
                error_handler = MetricsErrorHandler("test")
                
                result = await error_handler.handle_error(
                    error=ValueError("test"),
                    error_type=MetricsErrorType.STORAGE_ERROR,
                    component="storage",
                    operation="write",
                    severity="high"
                )
                
                # Should have called core error handler
                mock_core.assert_called_once()
                assert result["core_error_id"] == "AURA_123"
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_with_retry(self):
        """Test circuit breaker working with retry logic."""
        error_handler = MetricsErrorHandler("test")
        cb = error_handler.create_circuit_breaker(
            "test", CircuitBreakerConfig(failure_threshold=2, recovery_timeout=0.1)
        )
        
        call_count = 0
        
        async def failing_func():
            nonlocal call_count
            call_count += 1
            raise ConnectionError("connection failed")
        
        # First retry attempt should trip circuit breaker
        with pytest.raises(ConnectionError):
            await error_handler.retry_with_backoff(
                lambda: cb.call(failing_func),
                RetryConfig(max_attempts=5, base_delay=0.01),
                MetricsErrorType.NETWORK_ERROR,
                "network",
                "connect"
            )
        
        # Circuit should be open after failures
        assert cb.state == CircuitBreakerState.OPEN
        
        # Subsequent calls should be rejected immediately
        with pytest.raises(CircuitBreakerOpenError):
            await cb.call(failing_func)
        
        # Should not have called function again
        assert call_count == 2  # Only from retry attempts