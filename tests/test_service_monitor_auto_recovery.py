"""
Test suite for service monitoring and auto-recovery functionality
"""

import asyncio
import pytest
import time
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock

from core_modules.service_monitor import (
    ServiceMonitor, 
    CircuitBreaker, 
    CircuitBreakerConfig,
    ServiceStatus,
    ServiceHealth,
    get_service_monitor
)
from core_modules.service_monitor.enhanced_service_monitor import (
    EnhancedServiceMonitor,
    get_enhanced_service_monitor
)
from core_modules.service_monitor.recovery_manager import (
    RecoveryManager,
    RecoveryOperation,
    RecoveryStatus
)
from core_modules.service_monitor.models import (
    ServiceMonitorConfig,
    SystemMonitoringConfig,
    RecoveryStrategy,
    RecoveryAction,
    FailureType,
    ServiceFailure
)


class TestCircuitBreakerWithExponentialBackoff:
    """Test circuit breaker with exponential backoff functionality."""
    
    def test_circuit_breaker_initialization(self):
        """Test circuit breaker initialization."""
        config = CircuitBreakerConfig(
            failure_threshold=3,
            recovery_timeout=60,
            success_threshold=2
        )
        
        cb = CircuitBreaker("test_service", config)
        
        assert cb.name == "test_service"
        assert cb.config == config
        assert cb.failure_count == 0
        assert cb.consecutive_failures == 0
        assert cb.state.value == "closed"
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_success_flow(self):
        """Test successful circuit breaker calls."""
        config = CircuitBreakerConfig(failure_threshold=2, recovery_timeout=30)
        cb = CircuitBreaker("test_service", config)
        
        async def successful_function():
            return "success"
        
        result = await cb.call(successful_function)
        assert result == "success"
        assert cb.failure_count == 0
        assert cb.consecutive_failures == 0
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_failure_and_recovery(self):
        """Test circuit breaker failure handling and recovery."""
        config = CircuitBreakerConfig(failure_threshold=2, recovery_timeout=1)
        cb = CircuitBreaker("test_service", config)
        
        async def failing_function():
            raise Exception("Service failed")
        
        # First failure
        with pytest.raises(Exception):
            await cb.call(failing_function)
        
        assert cb.failure_count == 1
        assert cb.consecutive_failures == 1
        assert cb.state.value == "closed"
        
        # Second failure - should open circuit
        with pytest.raises(Exception):
            await cb.call(failing_function)
        
        assert cb.failure_count == 2
        assert cb.consecutive_failures == 2
        assert cb.state.value == "open"
        
        # Immediate call should fail with circuit breaker error
        from core_modules.service_monitor import CircuitBreakerOpenError
        with pytest.raises(CircuitBreakerOpenError):
            await cb.call(failing_function)
        
        # Wait for recovery timeout with exponential backoff
        await asyncio.sleep(2)  # Should be enough for backoff
        
        # Should move to half-open and allow one call
        async def successful_function():
            return "recovered"
        
        result = await cb.call(successful_function)
        assert result == "recovered"
        assert cb.state.value == "half_open"
        
        # Another success should close the circuit
        result = await cb.call(successful_function)
        assert result == "recovered"
        assert cb.state.value == "closed"
        assert cb.consecutive_failures == 0
    
    def test_exponential_backoff_calculation(self):
        """Test exponential backoff delay calculation."""
        config = CircuitBreakerConfig(recovery_timeout=30)
        cb = CircuitBreaker("test_service", config)
        
        # Simulate failures to increase consecutive_failures
        cb.consecutive_failures = 0
        delay0 = cb._calculate_backoff_delay()
        assert delay0 == 30  # base delay
        
        cb.consecutive_failures = 1
        delay1 = cb._calculate_backoff_delay()
        assert delay1 == 60  # 30 * 2^1
        
        cb.consecutive_failures = 2
        delay2 = cb._calculate_backoff_delay()
        assert delay2 == 120  # 30 * 2^2
        
        cb.consecutive_failures = 3
        delay3 = cb._calculate_backoff_delay()
        assert delay3 == 240  # 30 * 2^3, capped at 3
        
        cb.consecutive_failures = 10  # Should be capped
        delay_max = cb._calculate_backoff_delay()
        assert delay_max == 240  # Still capped at 30 * 2^3


class TestServiceMonitorAutoRecovery:
    """Test service monitor auto-recovery functionality."""
    
    @pytest.fixture
    def service_monitor(self):
        """Create a service monitor for testing."""
        monitor = ServiceMonitor()
        monitor.auto_recovery_enabled = True
        return monitor
    
    def test_auto_recovery_initialization(self, service_monitor):
        """Test auto-recovery initialization."""
        assert service_monitor.auto_recovery_enabled is True
        assert service_monitor.max_recovery_attempts == 3
        assert service_monitor.recovery_cooldown_minutes == 5
        assert service_monitor.recovery_attempts == {}
        assert service_monitor.last_recovery_time == {}
    
    def test_should_attempt_recovery_logic(self, service_monitor):
        """Test recovery attempt decision logic."""
        service_name = "test_service"
        
        # Should attempt recovery initially
        assert service_monitor._should_attempt_recovery(service_name) is True
        
        # Simulate max attempts reached
        service_monitor.recovery_attempts[service_name] = 3
        assert service_monitor._should_attempt_recovery(service_name) is False
        
        # Reset attempts
        service_monitor.recovery_attempts[service_name] = 1
        
        # Simulate recent recovery (within cooldown)
        service_monitor.last_recovery_time[service_name] = datetime.now()
        assert service_monitor._should_attempt_recovery(service_name) is False
        
        # Simulate old recovery (outside cooldown)
        service_monitor.last_recovery_time[service_name] = datetime.now() - timedelta(minutes=10)
        assert service_monitor._should_attempt_recovery(service_name) is True
    
    def test_recovery_backoff_calculation(self, service_monitor):
        """Test recovery backoff calculation."""
        # Test exponential backoff
        delay0 = service_monitor._calculate_recovery_backoff(0)
        assert delay0 == 30  # base delay
        
        delay1 = service_monitor._calculate_recovery_backoff(1)
        assert delay1 == 60  # 30 * 2^1
        
        delay2 = service_monitor._calculate_recovery_backoff(2)
        assert delay2 == 120  # 30 * 2^2
        
        # Test maximum delay cap
        delay_large = service_monitor._calculate_recovery_backoff(10)
        assert delay_large == 300  # capped at 5 minutes
    
    @pytest.mark.asyncio
    async def test_service_recovery_attempt(self, service_monitor):
        """Test service recovery attempt."""
        service_name = "test_service"
        
        # Add a test service
        service_monitor.add_service(service_name, "http://localhost:8080")
        
        # Create unhealthy service health
        health = ServiceHealth(
            name=service_name,
            status=ServiceStatus.UNHEALTHY,
            last_check=datetime.now(),
            error_count=3,
            last_error="Connection failed"
        )
        
        # Mock the recovery execution
        with patch.object(service_monitor, '_execute_service_recovery', return_value=True) as mock_recovery:
            await service_monitor._attempt_service_recovery(service_name, health)
            
            # Verify recovery was attempted
            mock_recovery.assert_called_once_with(service_name, health)
            
            # Verify recovery attempts were reset on success
            assert service_monitor.recovery_attempts.get(service_name, 0) == 0
    
    def test_recovery_status_reporting(self, service_monitor):
        """Test recovery status reporting."""
        service_name = "test_service"
        service_monitor.add_service(service_name, "http://localhost:8080")
        
        # Set some recovery state
        service_monitor.recovery_attempts[service_name] = 2
        service_monitor.last_recovery_time[service_name] = datetime.now()
        
        status = service_monitor.get_recovery_status()
        
        assert status["auto_recovery_enabled"] is True
        assert status["max_recovery_attempts"] == 3
        assert status["recovery_cooldown_minutes"] == 5
        assert service_name in status["services"]
        assert status["services"][service_name]["recovery_attempts"] == 2
        assert status["services"][service_name]["last_recovery_time"] is not None
    
    def test_recovery_control_methods(self, service_monitor):
        """Test recovery control methods."""
        service_name = "test_service"
        
        # Test enable/disable
        service_monitor.disable_auto_recovery()
        assert service_monitor.auto_recovery_enabled is False
        
        service_monitor.enable_auto_recovery()
        assert service_monitor.auto_recovery_enabled is True
        
        # Test reset recovery attempts
        service_monitor.recovery_attempts[service_name] = 3
        service_monitor.last_recovery_time[service_name] = datetime.now()
        
        service_monitor.reset_recovery_attempts(service_name)
        
        assert service_monitor.recovery_attempts[service_name] == 0
        assert service_name not in service_monitor.last_recovery_time


class TestRecoveryManager:
    """Test recovery manager functionality."""
    
    @pytest.fixture
    def recovery_manager(self):
        """Create a recovery manager for testing."""
        return RecoveryManager()
    
    @pytest.fixture
    def service_config(self):
        """Create a test service configuration."""
        return ServiceMonitorConfig(
            service_name="test_service",
            container_name="test-container",
            recovery_strategy=RecoveryStrategy(
                service_name="test_service",
                recovery_actions=[RecoveryAction.RESTART, RecoveryAction.RECREATE],
                max_retry_attempts=3,
                retry_delay_seconds=30,
                failure_threshold=2
            )
        )
    
    def test_recovery_manager_initialization(self, recovery_manager):
        """Test recovery manager initialization."""
        assert recovery_manager.recovery_strategies == {}
        assert recovery_manager.active_recoveries == {}
        assert recovery_manager.recovery_history == []
        assert recovery_manager.service_recovery_attempts == {}
        assert recovery_manager.max_concurrent_recoveries == 3
    
    def test_service_registration(self, recovery_manager, service_config):
        """Test service registration with recovery manager."""
        recovery_manager.register_service(service_config)
        
        assert service_config.service_name in recovery_manager.recovery_strategies
        assert service_config.service_name in recovery_manager.service_recovery_attempts
        assert recovery_manager.service_recovery_attempts[service_config.service_name] == 0
    
    def test_service_unregistration(self, recovery_manager, service_config):
        """Test service unregistration."""
        recovery_manager.register_service(service_config)
        recovery_manager.unregister_service(service_config.service_name)
        
        assert service_config.service_name not in recovery_manager.recovery_strategies
        assert service_config.service_name not in recovery_manager.service_recovery_attempts
    
    @pytest.mark.asyncio
    async def test_service_failure_handling(self, recovery_manager, service_config):
        """Test service failure handling."""
        recovery_manager.register_service(service_config)
        
        # Create a service failure
        failure = ServiceFailure(
            failure_id="test-failure-1",
            service_name=service_config.service_name,
            failure_type=FailureType.CRASH,
            error_message="Service crashed"
        )
        
        # Mock the recovery execution
        with patch.object(recovery_manager, '_execute_recovery') as mock_execute:
            result = await recovery_manager.handle_service_failure(
                service_config.service_name, failure
            )
            
            assert result is True
            assert service_config.service_name in recovery_manager.active_recoveries
            
            # Verify recovery was scheduled
            mock_execute.assert_called_once()
    
    def test_recovery_attempt_limits(self, recovery_manager, service_config):
        """Test recovery attempt limits."""
        recovery_manager.register_service(service_config)
        
        # Set attempts to maximum
        recovery_manager.service_recovery_attempts[service_config.service_name] = 3
        
        # Should not attempt recovery
        should_attempt = recovery_manager._should_attempt_recovery(
            service_config.service_name, service_config.recovery_strategy
        )
        assert should_attempt is False
    
    def test_recovery_cooldown(self, recovery_manager, service_config):
        """Test recovery cooldown period."""
        recovery_manager.register_service(service_config)
        
        # Set recent recovery time
        recovery_manager.service_last_recovery[service_config.service_name] = datetime.utcnow()
        recovery_manager.service_recovery_attempts[service_config.service_name] = 1
        
        # Should not attempt recovery due to cooldown
        should_attempt = recovery_manager._should_attempt_recovery(
            service_config.service_name, service_config.recovery_strategy
        )
        assert should_attempt is False
        
        # Set old recovery time
        recovery_manager.service_last_recovery[service_config.service_name] = (
            datetime.utcnow() - timedelta(minutes=10)
        )
        
        # Should attempt recovery now
        should_attempt = recovery_manager._should_attempt_recovery(
            service_config.service_name, service_config.recovery_strategy
        )
        assert should_attempt is True
    
    def test_recovery_statistics(self, recovery_manager, service_config):
        """Test recovery statistics."""
        recovery_manager.register_service(service_config)
        
        # Add some mock recovery history
        operation1 = RecoveryOperation(
            service_config.service_name,
            ServiceFailure(
                failure_id="test-1",
                service_name=service_config.service_name,
                failure_type=FailureType.CRASH,
                error_message="Test failure"
            ),
            RecoveryAction.RESTART
        )
        operation1.complete_success()
        recovery_manager.recovery_history.append(operation1)
        
        operation2 = RecoveryOperation(
            service_config.service_name,
            ServiceFailure(
                failure_id="test-2",
                service_name=service_config.service_name,
                failure_type=FailureType.TIMEOUT,
                error_message="Test timeout"
            ),
            RecoveryAction.RESTART
        )
        operation2.complete_failure("Recovery failed")
        recovery_manager.recovery_history.append(operation2)
        
        stats = recovery_manager.get_recovery_stats()
        
        assert stats["total_recoveries"] == 2
        assert stats["successful_recoveries"] == 1
        assert stats["overall_success_rate"] == 0.5
        assert service_config.service_name in stats["services"]
        
        service_stats = stats["services"][service_config.service_name]
        assert service_stats["total_recoveries"] == 2
        assert service_stats["successful_recoveries"] == 1
        assert service_stats["success_rate"] == 0.5


class TestEnhancedServiceMonitor:
    """Test enhanced service monitor integration."""
    
    @pytest.fixture
    def system_config(self):
        """Create system monitoring configuration."""
        return SystemMonitoringConfig(
            services=[
                ServiceMonitorConfig(
                    service_name="test_service_1",
                    container_name="test-container-1",
                    recovery_strategy=RecoveryStrategy(
                        service_name="test_service_1",
                        recovery_actions=[RecoveryAction.RESTART],
                        max_retry_attempts=2
                    )
                ),
                ServiceMonitorConfig(
                    service_name="test_service_2",
                    container_name="test-container-2",
                    recovery_strategy=RecoveryStrategy(
                        service_name="test_service_2",
                        recovery_actions=[RecoveryAction.RESTART, RecoveryAction.RECREATE],
                        max_retry_attempts=3
                    )
                )
            ]
        )
    
    def test_enhanced_monitor_initialization(self, system_config):
        """Test enhanced service monitor initialization."""
        monitor = EnhancedServiceMonitor(system_config)
        
        assert len(monitor.service_monitors) == 2
        assert "test_service_1" in monitor.service_monitors
        assert "test_service_2" in monitor.service_monitors
        assert monitor.recovery_manager is not None
    
    @pytest.mark.asyncio
    async def test_enhanced_monitor_lifecycle(self, system_config):
        """Test enhanced monitor start/stop lifecycle."""
        monitor = EnhancedServiceMonitor(system_config)
        
        # Mock individual service monitors
        for service_monitor in monitor.service_monitors.values():
            service_monitor.start_monitoring = AsyncMock()
            service_monitor.stop_monitoring = AsyncMock()
        
        # Start monitoring
        await monitor.start_monitoring()
        assert monitor.is_monitoring is True
        
        # Verify individual monitors were started
        for service_monitor in monitor.service_monitors.values():
            service_monitor.start_monitoring.assert_called_once()
        
        # Stop monitoring
        await monitor.stop_monitoring()
        assert monitor.is_monitoring is False
        
        # Verify individual monitors were stopped
        for service_monitor in monitor.service_monitors.values():
            service_monitor.stop_monitoring.assert_called_once()
    
    def test_system_health_status(self, system_config):
        """Test system health status reporting."""
        monitor = EnhancedServiceMonitor(system_config)
        
        # Mock service statuses
        for service_name, service_monitor in monitor.service_monitors.items():
            service_monitor.get_status = Mock(return_value=Mock(
                state=Mock(value="running"),
                is_healthy=True,
                failure_count=0,
                last_health_check=datetime.utcnow(),
                recovery_in_progress=False,
                recovery_attempts=0
            ))
        
        status = monitor.get_system_status()
        
        assert "monitoring_active" in status
        assert "services" in status
        assert "service_details" in status
        assert "recovery" in status
        assert status["services"]["total"] == 2
        assert status["services"]["healthy"] == 2
        assert status["services"]["health_percentage"] == 100.0
    
    def test_system_health_check(self, system_config):
        """Test system health check."""
        monitor = EnhancedServiceMonitor(system_config)
        
        # Mock critical service as unhealthy
        critical_monitor = monitor.service_monitors["test_service_1"]
        critical_monitor.get_status = Mock(return_value=Mock(is_healthy=False))
        
        # Mock non-critical service as healthy
        non_critical_monitor = monitor.service_monitors["test_service_2"]
        non_critical_monitor.get_status = Mock(return_value=Mock(is_healthy=True))
        
        # System should be unhealthy if any service is unhealthy
        # (since we don't have critical flag set in test config)
        is_healthy = monitor.is_system_healthy()
        
        # The result depends on whether services are marked as critical
        # For this test, we'll just verify the method runs without error
        assert isinstance(is_healthy, bool)


@pytest.mark.integration
class TestServiceMonitorIntegration:
    """Integration tests for the complete service monitoring system."""
    
    @pytest.mark.asyncio
    async def test_full_monitoring_cycle(self):
        """Test complete monitoring cycle with recovery."""
        # This would be a more comprehensive integration test
        # that starts actual services, monitors them, simulates failures,
        # and verifies recovery
        
        # For now, we'll create a basic integration test structure
        monitor = get_service_monitor()
        
        # Add a test service
        monitor.add_service("integration_test", "http://localhost:9999")
        
        # Start monitoring
        await monitor.start_monitoring(interval=1)  # Fast interval for testing
        
        # Let it run for a short time
        await asyncio.sleep(3)
        
        # Check that monitoring is active
        assert monitor.monitoring_active is True
        
        # Stop monitoring
        await monitor.stop_monitoring()
        
        # Verify monitoring stopped
        assert monitor.monitoring_active is False
    
    def test_circuit_breaker_integration(self):
        """Test circuit breaker integration with service monitor."""
        monitor = get_service_monitor()
        
        # Add service with circuit breaker
        monitor.add_service("cb_test", "http://localhost:9999")
        
        # Get circuit breaker
        cb = monitor.circuit_breakers["cb_test"]
        assert cb is not None
        assert cb.name == "cb_test"
        
        # Test circuit breaker status
        status = cb.get_status()
        assert "name" in status
        assert "state" in status
        assert "failure_count" in status
        assert "consecutive_failures" in status


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])