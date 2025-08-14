"""Tests for health monitoring system."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from ..models import (
    HealthStatus, 
    HealthCheckConfig, 
    HealthMonitorConfig,
    ServiceType,
    AlertConfig
)
from ..health_monitor import HealthMonitor
from ..health_checker import HealthChecker, CircuitBreaker


class TestCircuitBreaker:
    """Test circuit breaker functionality."""
    
    def test_circuit_breaker_initial_state(self):
        """Test circuit breaker initial state."""
        cb = CircuitBreaker(failure_threshold=3, timeout_seconds=60)
        
        assert cb.can_execute() is True
        assert cb.state == "CLOSED"
        assert cb.failure_count == 0
    
    def test_circuit_breaker_failure_tracking(self):
        """Test circuit breaker failure tracking."""
        cb = CircuitBreaker(failure_threshold=3, timeout_seconds=60)
        
        # Record failures
        cb.record_failure()
        assert cb.failure_count == 1
        assert cb.can_execute() is True
        
        cb.record_failure()
        cb.record_failure()
        assert cb.failure_count == 3
        assert cb.state == "OPEN"
        assert cb.can_execute() is False
    
    def test_circuit_breaker_recovery(self):
        """Test circuit breaker recovery."""
        cb = CircuitBreaker(failure_threshold=2, timeout_seconds=0.1)
        
        # Trigger circuit breaker
        cb.record_failure()
        cb.record_failure()
        assert cb.state == "OPEN"
        
        # Wait for timeout
        import time
        time.sleep(0.2)
        
        # Should allow execution in HALF_OPEN state
        assert cb.can_execute() is True
        
        # Record success should close circuit
        cb.record_success()
        assert cb.state == "CLOSED"
        assert cb.failure_count == 0


class TestHealthChecker:
    """Test health checker functionality."""
    
    @pytest.fixture
    def health_checker(self):
        """Create health checker instance."""
        return HealthChecker()
    
    @pytest.fixture
    def sample_config(self):
        """Create sample health check configuration."""
        return HealthCheckConfig(
            service_name="test_service",
            service_type=ServiceType.WEB_SERVER,
            url="http://localhost:8080",
            health_endpoint="/health",
            timeout_seconds=5.0
        )
    
    @pytest.mark.asyncio
    async def test_connectivity_check_success(self, health_checker, sample_config):
        """Test successful connectivity check."""
        with patch('aiohttp.ClientSession') as mock_session:
            # Mock successful response
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.__aenter__ = AsyncMock(return_value=mock_response)
            mock_response.__aexit__ = AsyncMock(return_value=None)
            
            mock_session.return_value.__aenter__ = AsyncMock()
            mock_session.return_value.__aexit__ = AsyncMock()
            mock_session.return_value.get.return_value = mock_response
            
            result = await health_checker._check_connectivity(sample_config)
            
            assert result.name == "connectivity"
            assert result.status == HealthStatus.HEALTHY
            assert result.message == "Service is reachable"
            assert result.response_time_ms is not None
    
    @pytest.mark.asyncio
    async def test_connectivity_check_timeout(self, health_checker, sample_config):
        """Test connectivity check timeout."""
        with patch('aiohttp.ClientSession') as mock_session:
            # Mock timeout
            mock_session.return_value.__aenter__ = AsyncMock()
            mock_session.return_value.__aexit__ = AsyncMock()
            mock_session.return_value.get.side_effect = asyncio.TimeoutError()
            
            result = await health_checker._check_connectivity(sample_config)
            
            assert result.name == "connectivity"
            assert result.status == HealthStatus.UNHEALTHY
            assert "timeout" in result.message.lower()
            assert result.error == "Request timed out"
    
    @pytest.mark.asyncio
    async def test_service_health_check_with_circuit_breaker(self, health_checker, sample_config):
        """Test service health check with circuit breaker."""
        # Set up circuit breaker in OPEN state
        cb = health_checker.get_circuit_breaker(sample_config.service_name)
        cb.state = "OPEN"
        cb.failure_count = 5
        
        result = await health_checker.check_service_health(sample_config)
        
        assert result.service_name == sample_config.service_name
        assert result.overall_status == HealthStatus.UNHEALTHY
        assert len(result.health_checks) == 1
        assert result.health_checks[0].name == "circuit_breaker"
    
    def test_parse_health_response(self, health_checker):
        """Test parsing health response from service."""
        response_data = {
            "version": "1.0.0",
            "uptime_seconds": 3600,
            "metrics": {"requests": 100, "errors": 5},
            "checks": {
                "database": {"healthy": True, "message": "Connected"},
                "cache": {"healthy": False, "message": "Disconnected", "error": "Connection refused"}
            },
            "dependencies": {
                "external_api": {"healthy": True, "message": "API responding"}
            }
        }
        
        parsed = health_checker._parse_health_response(response_data)
        
        assert parsed["version"] == "1.0.0"
        assert parsed["uptime"] == 3600
        assert parsed["metrics"] == {"requests": 100, "errors": 5}
        assert len(parsed["checks"]) == 3  # 2 checks + 1 dependency
        
        # Check individual checks
        db_check = next(c for c in parsed["checks"] if c.name == "database")
        assert db_check.status == HealthStatus.HEALTHY
        assert db_check.message == "Connected"
        
        cache_check = next(c for c in parsed["checks"] if c.name == "cache")
        assert cache_check.status == HealthStatus.UNHEALTHY
        assert cache_check.error == "Connection refused"


class TestHealthMonitor:
    """Test health monitor functionality."""
    
    @pytest.fixture
    def sample_config(self):
        """Create sample health monitor configuration."""
        return HealthMonitorConfig(
            enabled=True,
            check_interval_seconds=1.0,  # Fast interval for testing
            services=[
                HealthCheckConfig(
                    service_name="test_service_1",
                    service_type=ServiceType.WEB_SERVER,
                    url="http://localhost:8080",
                    timeout_seconds=1.0
                ),
                HealthCheckConfig(
                    service_name="test_service_2",
                    service_type=ServiceType.LLM_SERVICE,
                    url="http://localhost:8081",
                    timeout_seconds=1.0
                )
            ],
            alerts=AlertConfig(enabled=False)  # Disable alerts for testing
        )
    
    @pytest.fixture
    def health_monitor(self, sample_config):
        """Create health monitor instance."""
        return HealthMonitor(sample_config)
    
    @pytest.mark.asyncio
    async def test_health_monitor_lifecycle(self, health_monitor):
        """Test health monitor start/stop lifecycle."""
        assert health_monitor.is_running is False
        
        # Start monitor
        await health_monitor.start()
        assert health_monitor.is_running is True
        assert health_monitor.monitoring_task is not None
        
        # Wait a bit for initial check
        await asyncio.sleep(0.1)
        
        # Stop monitor
        await health_monitor.stop()
        assert health_monitor.is_running is False
    
    @pytest.mark.asyncio
    async def test_get_system_health(self, health_monitor):
        """Test getting system health."""
        # Mock health checker
        with patch.object(health_monitor.health_checker, 'check_system_health') as mock_check:
            from ..models import SystemHealth, ServiceHealth
            
            mock_system_health = SystemHealth(
                overall_status=HealthStatus.HEALTHY,
                services={
                    "test_service": ServiceHealth(
                        service_name="test_service",
                        service_type=ServiceType.WEB_SERVER,
                        overall_status=HealthStatus.HEALTHY
                    )
                },
                total_services=1,
                healthy_services=1,
                degraded_services=0,
                unhealthy_services=0
            )
            
            mock_check.return_value = mock_system_health
            
            await health_monitor._perform_health_check()
            
            system_health = await health_monitor.get_system_health()
            assert system_health is not None
            assert system_health.overall_status == HealthStatus.HEALTHY
            assert len(system_health.services) == 1
    
    @pytest.mark.asyncio
    async def test_status_change_callbacks(self, health_monitor):
        """Test status change callbacks."""
        callback_called = False
        callback_args = None
        
        async def test_callback(service_name, previous_status, current_status):
            nonlocal callback_called, callback_args
            callback_called = True
            callback_args = (service_name, previous_status, current_status)
        
        health_monitor.add_status_change_callback(test_callback)
        
        # Mock status change
        from ..models import SystemHealth, ServiceHealth
        
        # Set initial state
        health_monitor.last_system_health = SystemHealth(
            overall_status=HealthStatus.HEALTHY,
            services={
                "test_service": ServiceHealth(
                    service_name="test_service",
                    service_type=ServiceType.WEB_SERVER,
                    overall_status=HealthStatus.HEALTHY
                )
            },
            total_services=1,
            healthy_services=1,
            degraded_services=0,
            unhealthy_services=0
        )
        
        # Create new state with status change
        new_system_health = SystemHealth(
            overall_status=HealthStatus.DEGRADED,
            services={
                "test_service": ServiceHealth(
                    service_name="test_service",
                    service_type=ServiceType.WEB_SERVER,
                    overall_status=HealthStatus.DEGRADED
                )
            },
            total_services=1,
            healthy_services=0,
            degraded_services=1,
            unhealthy_services=0
        )
        
        await health_monitor._process_status_changes(new_system_health)
        
        assert callback_called is True
        assert callback_args == ("test_service", HealthStatus.HEALTHY, HealthStatus.DEGRADED)
    
    @pytest.mark.asyncio
    async def test_immediate_service_check(self, health_monitor):
        """Test immediate service health check."""
        with patch.object(health_monitor.health_checker, 'check_service_health') as mock_check:
            from ..models import ServiceHealth
            
            mock_service_health = ServiceHealth(
                service_name="test_service_1",
                service_type=ServiceType.WEB_SERVER,
                overall_status=HealthStatus.HEALTHY
            )
            
            mock_check.return_value = mock_service_health
            
            result = await health_monitor.check_service_now("test_service_1")
            
            assert result is not None
            assert result.service_name == "test_service_1"
            assert result.overall_status == HealthStatus.HEALTHY
    
    @pytest.mark.asyncio
    async def test_get_monitor_stats(self, health_monitor):
        """Test getting monitor statistics."""
        await health_monitor.start()
        
        # Wait a bit for some activity
        await asyncio.sleep(0.1)
        
        stats = await health_monitor.get_monitor_stats()
        
        assert "is_running" in stats
        assert "uptime_seconds" in stats
        assert "total_checks" in stats
        assert "configured_services" in stats
        assert stats["is_running"] is True
        assert stats["configured_services"] == 2
        
        await health_monitor.stop()
    
    def test_default_config_creation(self):
        """Test creation of default configuration."""
        config = HealthMonitor.create_default_config()
        
        assert config.enabled is True
        assert config.check_interval_seconds == 30.0
        assert len(config.services) >= 8  # Should have all AURA services
        
        # Check that all major services are included
        service_names = [s.service_name for s in config.services]
        expected_services = [
            "aura_web_server", "llm_service", "speech_service", 
            "memory_service", "knowledge_service", "search_service",
            "avatar_service", "docker_mcp_service"
        ]
        
        for expected in expected_services:
            assert expected in service_names