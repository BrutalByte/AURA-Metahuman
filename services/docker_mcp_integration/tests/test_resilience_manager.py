"""Tests for resilience manager functionality."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta

from ..core.resilience_manager import (
    CircuitBreaker, CircuitBreakerConfig, CircuitState, CircuitBreakerOpenError,
    RetryManager, RetryConfig, ResilienceManager, resilient
)


class TestCircuitBreaker:
    """Test circuit breaker functionality."""
    
    @pytest.fixture
    def circuit_config(self):
        """Create circuit breaker config for testing."""
        return CircuitBreakerConfig(
            failure_threshold=3,
            recovery_timeout=5.0,
            success_threshold=2,
            timeout=1.0
        )
    
    @pytest.fixture
    def circuit_breaker(self, circuit_config):
        """Create circuit breaker for testing."""
        return CircuitBreaker("test_circuit", circuit_config)
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_success(self, circuit_breaker):
        """Test successful execution through circuit breaker."""
        async def success_func():
            return "success"
        
        result = await circuit_breaker.call(success_func)
        
        assert result == "success"
        assert circuit_breaker.state == CircuitState.CLOSED
        assert circuit_breaker.metrics.successful_requests == 1
        assert circuit_breaker.metrics.consecutive_successes == 1
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_failure(self, circuit_breaker):
        """Test failed execution through circuit breaker."""
        async def failure_func():
            raise Exception("Test failure")
        
        with pytest.raises(Exception, match="Test failure"):
            await circuit_breaker.call(failure_func)
        
        assert circuit_breaker.state == CircuitState.CLOSED  # Still closed after 1 failure
        assert circuit_breaker.metrics.failed_requests == 1
        assert circuit_breaker.metrics.consecutive_failures == 1
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_opens_after_threshold(self, circuit_breaker):
        """Test circuit breaker opens after failure threshold."""
        async def failure_func():
            raise Exception("Test failure")
        
        # Fail 3 times to reach threshold
        for i in range(3):
            with pytest.raises(Exception):
                await circuit_breaker.call(failure_func)
        
        assert circuit_breaker.state == CircuitState.OPEN
        assert circuit_breaker.metrics.consecutive_failures == 3
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_blocks_when_open(self, circuit_breaker):
        """Test circuit breaker blocks requests when open."""
        # Force circuit to open state
        circuit_breaker.state = CircuitState.OPEN
        circuit_breaker.state_changed_at = datetime.utcnow()
        
        async def success_func():
            return "success"
        
        with pytest.raises(CircuitBreakerOpenError):
            await circuit_breaker.call(success_func)
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_half_open_transition(self, circuit_breaker):
        """Test circuit breaker transitions to half-open after timeout."""
        # Force circuit to open state with old timestamp
        circuit_breaker.state = CircuitState.OPEN
        circuit_breaker.state_changed_at = datetime.utcnow() - timedelta(seconds=10)
        
        async def success_func():
            return "success"
        
        # Should transition to half-open and execute
        result = await circuit_breaker.call(success_func)
        
        assert result == "success"
        assert circuit_breaker.state == CircuitState.HALF_OPEN
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_closes_from_half_open(self, circuit_breaker):
        """Test circuit breaker closes from half-open after success threshold."""
        # Set to half-open state
        circuit_breaker.state = CircuitState.HALF_OPEN
        
        async def success_func():
            return "success"
        
        # Execute successful calls to reach success threshold
        for i in range(2):  # success_threshold = 2
            await circuit_breaker.call(success_func)
        
        assert circuit_breaker.state == CircuitState.CLOSED
        assert circuit_breaker.metrics.consecutive_successes == 2
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_reopens_from_half_open_on_failure(self, circuit_breaker):
        """Test circuit breaker reopens from half-open on failure."""
        # Set to half-open state
        circuit_breaker.state = CircuitState.HALF_OPEN
        
        async def failure_func():
            raise Exception("Test failure")
        
        with pytest.raises(Exception):
            await circuit_breaker.call(failure_func)
        
        assert circuit_breaker.state == CircuitState.OPEN
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_timeout(self, circuit_breaker):
        """Test circuit breaker timeout functionality."""
        async def slow_func():
            await asyncio.sleep(2.0)  # Longer than timeout (1.0s)
            return "success"
        
        with pytest.raises(asyncio.TimeoutError):
            await circuit_breaker.call(slow_func)
        
        assert circuit_breaker.metrics.failed_requests == 1
    
    def test_circuit_breaker_status(self, circuit_breaker):
        """Test circuit breaker status reporting."""
        status = circuit_breaker.get_status()
        
        assert status["name"] == "test_circuit"
        assert status["state"] == "closed"
        assert "metrics" in status
        assert "config" in status
        assert "state_changed_at" in status


class TestRetryManager:
    """Test retry manager functionality."""
    
    @pytest.fixture
    def retry_config(self):
        """Create retry config for testing."""
        return RetryConfig(
            max_attempts=3,
            base_delay=0.1,
            max_delay=1.0,
            backoff_factor=2.0,
            jitter=False  # Disable jitter for predictable tests
        )
    
    @pytest.fixture
    def retry_manager(self, retry_config):
        """Create retry manager for testing."""
        return RetryManager(retry_config)
    
    @pytest.mark.asyncio
    async def test_retry_success_first_attempt(self, retry_manager):
        """Test successful execution on first attempt."""
        async def success_func():
            return "success"
        
        result = await retry_manager.execute_with_retry(success_func)
        
        assert result == "success"
    
    @pytest.mark.asyncio
    async def test_retry_success_after_failures(self, retry_manager):
        """Test successful execution after some failures."""
        call_count = 0
        
        async def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("Temporary failure")
            return "success"
        
        result = await retry_manager.execute_with_retry(flaky_func)
        
        assert result == "success"
        assert call_count == 3
    
    @pytest.mark.asyncio
    async def test_retry_exhausts_attempts(self, retry_manager):
        """Test retry exhausts all attempts."""
        call_count = 0
        
        async def failure_func():
            nonlocal call_count
            call_count += 1
            raise Exception("Persistent failure")
        
        with pytest.raises(Exception, match="Persistent failure"):
            await retry_manager.execute_with_retry(failure_func)
        
        assert call_count == 3  # max_attempts
    
    @pytest.mark.asyncio
    async def test_retry_non_retryable_exception(self, retry_manager):
        """Test non-retryable exception is not retried."""
        call_count = 0
        
        async def failure_func():
            nonlocal call_count
            call_count += 1
            raise ValueError("Non-retryable error")
        
        with pytest.raises(ValueError):
            await retry_manager.execute_with_retry(
                failure_func,
                retryable_exceptions=(ConnectionError,)
            )
        
        assert call_count == 1  # Should not retry
    
    def test_retry_delay_calculation(self, retry_manager):
        """Test retry delay calculation."""
        # Test exponential backoff
        delay_0 = retry_manager._calculate_delay(0)
        delay_1 = retry_manager._calculate_delay(1)
        delay_2 = retry_manager._calculate_delay(2)
        
        assert delay_0 == 0.1  # base_delay
        assert delay_1 == 0.2  # base_delay * backoff_factor^1
        assert delay_2 == 0.4  # base_delay * backoff_factor^2
    
    def test_retry_delay_max_cap(self, retry_manager):
        """Test retry delay is capped at max_delay."""
        # Large attempt number should be capped
        delay = retry_manager._calculate_delay(10)
        
        assert delay <= retry_manager.config.max_delay


class TestResilienceManager:
    """Test resilience manager functionality."""
    
    @pytest.fixture
    def resilience_manager(self):
        """Create resilience manager for testing."""
        return ResilienceManager()
    
    def test_create_circuit_breaker(self, resilience_manager):
        """Test circuit breaker creation."""
        cb = resilience_manager.create_circuit_breaker("test_cb")
        
        assert cb.name == "test_cb"
        assert "test_cb" in resilience_manager.circuit_breakers
    
    def test_create_retry_manager(self, resilience_manager):
        """Test retry manager creation."""
        rm = resilience_manager.create_retry_manager("test_rm")
        
        assert "test_rm" in resilience_manager.retry_managers
    
    def test_register_failover_strategy(self, resilience_manager):
        """Test failover strategy registration."""
        def failover_func():
            return "failover_result"
        
        resilience_manager.register_failover_strategy("test_failover", failover_func)
        
        assert "test_failover" in resilience_manager.failover_strategies
    
    @pytest.mark.asyncio
    async def test_execute_with_resilience_success(self, resilience_manager):
        """Test successful execution with resilience."""
        async def success_func():
            return "success"
        
        result = await resilience_manager.execute_with_resilience(success_func)
        
        assert result == "success"
        assert resilience_manager.successful_executions == 1
        assert resilience_manager.total_executions == 1
    
    @pytest.mark.asyncio
    async def test_execute_with_circuit_breaker(self, resilience_manager):
        """Test execution with circuit breaker."""
        async def success_func():
            return "success"
        
        result = await resilience_manager.execute_with_resilience(
            success_func,
            circuit_breaker_name="test_cb"
        )
        
        assert result == "success"
        assert "test_cb" in resilience_manager.circuit_breakers
    
    @pytest.mark.asyncio
    async def test_execute_with_retry(self, resilience_manager):
        """Test execution with retry."""
        call_count = 0
        
        async def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise Exception("Temporary failure")
            return "success"
        
        result = await resilience_manager.execute_with_resilience(
            flaky_func,
            retry_manager_name="test_rm"
        )
        
        assert result == "success"
        assert call_count == 2
        assert "test_rm" in resilience_manager.retry_managers
    
    @pytest.mark.asyncio
    async def test_execute_with_failover(self, resilience_manager):
        """Test execution with failover when circuit breaker is open."""
        # Register failover strategy
        async def failover_func():
            return "failover_success"
        
        resilience_manager.register_failover_strategy("test_failover", failover_func)
        
        # Create circuit breaker and force it open
        cb = resilience_manager.create_circuit_breaker("test_cb")
        cb.state = CircuitState.OPEN
        cb.state_changed_at = datetime.utcnow()
        
        async def main_func():
            return "main_success"
        
        result = await resilience_manager.execute_with_resilience(
            main_func,
            circuit_breaker_name="test_cb",
            failover_strategy_name="test_failover"
        )
        
        assert result == "failover_success"
        assert resilience_manager.failover_activations == 1
    
    @pytest.mark.asyncio
    async def test_reset_circuit_breaker(self, resilience_manager):
        """Test manual circuit breaker reset."""
        # Create and open circuit breaker
        cb = resilience_manager.create_circuit_breaker("test_cb")
        cb.state = CircuitState.OPEN
        cb.metrics.consecutive_failures = 5
        
        result = await resilience_manager.reset_circuit_breaker("test_cb")
        
        assert result is True
        assert cb.state == CircuitState.CLOSED
        assert cb.metrics.consecutive_failures == 0
    
    def test_get_resilience_status(self, resilience_manager):
        """Test resilience status reporting."""
        # Create some components
        resilience_manager.create_circuit_breaker("test_cb")
        resilience_manager.create_retry_manager("test_rm")
        resilience_manager.register_failover_strategy("test_failover", lambda: None)
        
        status = resilience_manager.get_resilience_status()
        
        assert "metrics" in status
        assert "circuit_breakers" in status
        assert "retry_managers" in status
        assert "failover_strategies" in status
        assert "test_cb" in status["circuit_breakers"]
        assert "test_rm" in status["retry_managers"]
        assert "test_failover" in status["failover_strategies"]


class TestResilientDecorator:
    """Test resilient decorator functionality."""
    
    @pytest.mark.asyncio
    async def test_resilient_decorator_success(self):
        """Test resilient decorator with successful function."""
        
        @resilient(circuit_breaker_name="test_cb", retry_manager_name="test_rm")
        async def success_func():
            return "success"
        
        result = await success_func()
        
        assert result == "success"
    
    @pytest.mark.asyncio
    async def test_resilient_decorator_with_retry(self):
        """Test resilient decorator with retry functionality."""
        call_count = 0
        
        @resilient(retry_manager_name="test_rm")
        async def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise Exception("Temporary failure")
            return "success"
        
        result = await flaky_func()
        
        assert result == "success"
        assert call_count == 2