"""
Tests for AURA Service Monitor
"""

import pytest
import asyncio
import aiohttp
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime

from core_modules.service_monitor import (
    IndividualServiceMonitor as ServiceMonitor, ServiceStatus,
    get_enhanced_service_monitor as get_service_monitor
)

# Import additional classes from the main service monitor file
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '../core_modules'))
from service_monitor import ServiceHealth, CircuitBreaker, CircuitBreakerConfig, CircuitState, CircuitBreakerOpenError

class TestServiceMonitor:
    """Test ServiceMonitor class"""
    
    def test_service_monitor_initialization(self, service_monitor):
        """Test service monitor initialization"""
        assert isinstance(service_monitor.services, dict)
        assert isinstance(service_monitor.health_status, dict)
        assert isinstance(service_monitor.circuit_breakers, dict)
        assert not service_monitor.monitoring_active
        assert service_monitor.monitor_task is None
    
    def test_add_service(self, service_monitor):
        """Test adding a service to monitor"""
        service_monitor.add_service(
            name="test_service",
            url="http://localhost:8080",
            health_endpoint="/health",
            timeout=5,
            critical=True
        )
        
        assert "test_service" in service_monitor.services
        assert "test_service" in service_monitor.health_status
        assert "test_service" in service_monitor.circuit_breakers
        
        service_config = service_monitor.services["test_service"]
        assert service_config["url"] == "http://localhost:8080"
        assert service_config["health_endpoint"] == "/health"
        assert service_config["timeout"] == 5
        assert service_config["critical"] is True
    
    def test_remove_service(self, service_monitor):
        """Test removing a service from monitoring"""
        # Add service first
        service_monitor.add_service("test_service", "http://localhost:8080")
        assert "test_service" in service_monitor.services
        
        # Remove service
        service_monitor.remove_service("test_service")
        assert "test_service" not in service_monitor.services
        assert "test_service" not in service_monitor.health_status
        assert "test_service" not in service_monitor.circuit_breakers
    
    @pytest.mark.asyncio
    async def test_check_service_health_success(self, service_monitor, mock_http_server):
        """Test successful service health check"""
        # Add service pointing to mock server
        service_monitor.add_service(
            "test_service",
            mock_http_server["base_url"],
            health_endpoint="/health"
        )
        
        health = await service_monitor.check_service_health("test_service")
        
        assert isinstance(health, ServiceHealth)
        assert health.name == "test_service"
        assert health.status == ServiceStatus.HEALTHY
        assert health.response_time is not None
        assert health.response_time > 0
        assert health.success_count == 1
        assert health.error_count == 0
    
    @pytest.mark.asyncio
    async def test_check_service_health_error(self, service_monitor, mock_http_server):
        """Test service health check with error response"""
        # Add service pointing to error endpoint
        service_monitor.add_service(
            "test_service",
            mock_http_server["base_url"],
            health_endpoint="/error"
        )
        
        health = await service_monitor.check_service_health("test_service")
        
        assert health.status == ServiceStatus.UNHEALTHY
        assert health.last_error == "HTTP 500"
        assert health.error_count == 1
    
    @pytest.mark.asyncio
    async def test_check_service_health_timeout(self, service_monitor):
        """Test service health check timeout"""
        # Add service with very short timeout
        service_monitor.add_service(
            "test_service",
            "http://localhost:9999",  # Non-existent service
            timeout=0.1
        )
        
        health = await service_monitor.check_service_health("test_service")
        
        assert health.status == ServiceStatus.UNHEALTHY
        assert "Connection refused" in health.last_error or "Timeout" in health.last_error
        assert health.error_count == 1
    
    @pytest.mark.asyncio
    async def test_check_all_services(self, service_monitor, mock_http_server):
        """Test checking all services"""
        # Add multiple services
        service_monitor.add_service("service1", mock_http_server["base_url"], "/health")
        service_monitor.add_service("service2", mock_http_server["base_url"], "/health")
        service_monitor.add_service("service3", "http://localhost:9999", "/health")  # Will fail
        
        health_results = await service_monitor.check_all_services()
        
        assert len(health_results) == 3
        assert "service1" in health_results
        assert "service2" in health_results
        assert "service3" in health_results
        
        # First two should be healthy, third should be unhealthy
        assert health_results["service1"].status == ServiceStatus.HEALTHY
        assert health_results["service2"].status == ServiceStatus.HEALTHY
        assert health_results["service3"].status == ServiceStatus.UNHEALTHY
    
    @pytest.mark.asyncio
    async def test_start_stop_monitoring(self, service_monitor, mock_http_server):
        """Test starting and stopping monitoring"""
        # Add a service
        service_monitor.add_service("test_service", mock_http_server["base_url"])
        
        # Start monitoring
        await service_monitor.start_monitoring(interval=0.1)
        assert service_monitor.monitoring_active
        assert service_monitor.monitor_task is not None
        
        # Wait a bit for monitoring to run
        await asyncio.sleep(0.2)
        
        # Stop monitoring
        await service_monitor.stop_monitoring()
        assert not service_monitor.monitoring_active
    
    def test_get_service_status(self, service_monitor, sample_service_health):
        """Test getting service status"""
        service_monitor.health_status["test_service"] = sample_service_health
        
        status = service_monitor.get_service_status("test_service")
        assert status == sample_service_health
        
        # Test non-existent service
        status = service_monitor.get_service_status("non_existent")
        assert status is None
    
    def test_get_healthy_unhealthy_services(self, service_monitor):
        """Test getting healthy and unhealthy services"""
        from core_modules.service_monitor import ServiceHealth, ServiceStatus
        
        # Add healthy service
        service_monitor.health_status["healthy_service"] = ServiceHealth(
            name="healthy_service",
            status=ServiceStatus.HEALTHY,
            last_check=datetime.now()
        )
        
        # Add unhealthy service
        service_monitor.health_status["unhealthy_service"] = ServiceHealth(
            name="unhealthy_service",
            status=ServiceStatus.UNHEALTHY,
            last_check=datetime.now()
        )
        
        healthy = service_monitor.get_healthy_services()
        unhealthy = service_monitor.get_unhealthy_services()
        
        assert "healthy_service" in healthy
        assert "unhealthy_service" in unhealthy
        assert len(healthy) == 1
        assert len(unhealthy) == 1
    
    def test_critical_services_status(self, service_monitor):
        """Test critical services status checking"""
        from core_modules.service_monitor import ServiceHealth, ServiceStatus
        
        # Add critical service
        service_monitor.add_service("critical_service", "http://localhost:8080", critical=True)
        service_monitor.health_status["critical_service"] = ServiceHealth(
            name="critical_service",
            status=ServiceStatus.HEALTHY,
            last_check=datetime.now()
        )
        
        # Add non-critical service
        service_monitor.add_service("optional_service", "http://localhost:8081", critical=False)
        service_monitor.health_status["optional_service"] = ServiceHealth(
            name="optional_service",
            status=ServiceStatus.UNHEALTHY,
            last_check=datetime.now()
        )
        
        critical_status = service_monitor.get_critical_services_status()
        assert "critical_service" in critical_status
        assert critical_status["critical_service"] is True
        assert "optional_service" not in critical_status
        
        # System should be healthy if critical services are healthy
        assert service_monitor.is_system_healthy()
    
    def test_health_callbacks(self, service_monitor):
        """Test health status change callbacks"""
        callback_called = False
        callback_service = None
        callback_health = None
        
        def test_callback(service_name, health):
            nonlocal callback_called, callback_service, callback_health
            callback_called = True
            callback_service = service_name
            callback_health = health
        
        service_monitor.add_health_callback(test_callback)
        
        # Simulate health status change
        from core_modules.service_monitor import ServiceHealth, ServiceStatus
        health = ServiceHealth(
            name="test_service",
            status=ServiceStatus.HEALTHY,
            last_check=datetime.now()
        )
        
        service_monitor._notify_health_callbacks("test_service", health)
        
        assert callback_called
        assert callback_service == "test_service"
        assert callback_health == health
    
    def test_export_health_report(self, service_monitor):
        """Test exporting health report"""
        from core_modules.service_monitor import ServiceHealth, ServiceStatus
        
        # Add service and health status
        service_monitor.add_service("test_service", "http://localhost:8080", critical=True)
        service_monitor.health_status["test_service"] = ServiceHealth(
            name="test_service",
            status=ServiceStatus.HEALTHY,
            last_check=datetime.now(),
            response_time=0.1,
            error_count=0,
            success_count=5
        )
        
        report = service_monitor.export_health_report()
        
        assert "timestamp" in report
        assert "system_healthy" in report
        assert "services" in report
        assert "circuit_breakers" in report
        
        assert "test_service" in report["services"]
        service_data = report["services"]["test_service"]
        assert service_data["status"] == "healthy"
        assert service_data["response_time"] == 0.1
        assert service_data["critical"] is True

class TestCircuitBreaker:
    """Test CircuitBreaker class"""
    
    def test_circuit_breaker_initialization(self):
        """Test circuit breaker initialization"""
        config = CircuitBreakerConfig(failure_threshold=3, recovery_timeout=30)
        cb = CircuitBreaker("test_service", config)
        
        assert cb.name == "test_service"
        assert cb.config.failure_threshold == 3
        assert cb.config.recovery_timeout == 30
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0
        assert cb.success_count == 0
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_success(self):
        """Test circuit breaker with successful calls"""
        config = CircuitBreakerConfig(failure_threshold=3)
        cb = CircuitBreaker("test_service", config)
        
        async def successful_func():
            return "success"
        
        result = await cb.call(successful_func)
        
        assert result == "success"
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_failure_threshold(self):
        """Test circuit breaker opening after failure threshold"""
        config = CircuitBreakerConfig(failure_threshold=2)
        cb = CircuitBreaker("test_service", config)
        
        async def failing_func():
            raise Exception("Service error")
        
        # First failure
        with pytest.raises(Exception):
            await cb.call(failing_func)
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 1
        
        # Second failure - should open circuit
        with pytest.raises(Exception):
            await cb.call(failing_func)
        assert cb.state == CircuitState.OPEN
        assert cb.failure_count == 2
        
        # Third call should raise CircuitBreakerOpenError
        with pytest.raises(CircuitBreakerOpenError):
            await cb.call(failing_func)
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_half_open_recovery(self):
        """Test circuit breaker half-open state and recovery"""
        config = CircuitBreakerConfig(
            failure_threshold=1, 
            recovery_timeout=0.1,  # Very short for testing
            success_threshold=2
        )
        cb = CircuitBreaker("test_service", config)
        
        # Cause failure to open circuit
        async def failing_func():
            raise Exception("Service error")
        
        with pytest.raises(Exception):
            await cb.call(failing_func)
        assert cb.state == CircuitState.OPEN
        
        # Wait for recovery timeout
        await asyncio.sleep(0.2)
        
        # Next call should move to half-open
        async def successful_func():
            return "success"
        
        result = await cb.call(successful_func)
        assert result == "success"
        assert cb.state == CircuitState.HALF_OPEN
        assert cb.success_count == 1
        
        # Another successful call should close the circuit
        result = await cb.call(successful_func)
        assert result == "success"
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_half_open_failure(self):
        """Test circuit breaker failure in half-open state"""
        config = CircuitBreakerConfig(failure_threshold=1, recovery_timeout=0.1)
        cb = CircuitBreaker("test_service", config)
        
        # Open circuit
        async def failing_func():
            raise Exception("Service error")
        
        with pytest.raises(Exception):
            await cb.call(failing_func)
        assert cb.state == CircuitState.OPEN
        
        # Wait for recovery timeout
        await asyncio.sleep(0.2)
        
        # Fail in half-open state - should go back to open
        with pytest.raises(Exception):
            await cb.call(failing_func)
        assert cb.state == CircuitState.OPEN

class TestServiceMonitorIntegration:
    """Integration tests for service monitor"""
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_integration(self, service_monitor):
        """Test circuit breaker integration with service monitor"""
        # Add service
        service_monitor.add_service("test_service", "http://localhost:9999")  # Will fail
        
        # Get circuit breaker
        cb = service_monitor.circuit_breakers["test_service"]
        
        async def test_service_call():
            # Simulate service call that will fail
            async with aiohttp.ClientSession() as session:
                async with session.get("http://localhost:9999/test") as response:
                    return await response.text()
        
        # Should fail and increment failure count
        with pytest.raises(Exception):
            await service_monitor.call_service_with_circuit_breaker(
                "test_service", test_service_call
            )
        
        assert cb.failure_count > 0
    
    @pytest.mark.asyncio
    async def test_monitoring_with_callbacks(self, service_monitor, mock_http_server):
        """Test monitoring with health callbacks"""
        health_changes = []
        
        def health_callback(service_name, health):
            health_changes.append((service_name, health.status))
        
        service_monitor.add_health_callback(health_callback)
        
        # Add service
        service_monitor.add_service("test_service", mock_http_server["base_url"])
        
        # Check health (should trigger callback)
        await service_monitor.check_service_health("test_service")
        
        assert len(health_changes) == 1
        assert health_changes[0][0] == "test_service"
        assert health_changes[0][1] == ServiceStatus.HEALTHY
    
    def test_get_circuit_breaker_status(self, service_monitor):
        """Test getting circuit breaker status"""
        # Add service
        service_monitor.add_service("test_service", "http://localhost:8080")
        
        # Get circuit breaker status
        cb_status = service_monitor.get_circuit_breaker_status()
        
        assert "test_service" in cb_status
        service_cb = cb_status["test_service"]
        assert "state" in service_cb
        assert "failure_count" in service_cb
        assert "success_count" in service_cb
        assert service_cb["state"] == "closed"