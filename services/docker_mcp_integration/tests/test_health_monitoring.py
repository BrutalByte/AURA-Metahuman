"""Tests for health monitoring system."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta

from core.health_monitor import (
    HealthMonitor, 
    HealthStatus, 
    AlertSeverity,
    ComponentHealth,
    HealthAlert
)
from core.performance_monitor import PerformanceMonitor
from core.mcp_discovery import MCPServerDiscovery


@pytest.fixture
def mock_performance_monitor():
    """Create a mock performance monitor."""
    monitor = Mock(spec=PerformanceMonitor)
    monitor.get_performance_summary.return_value = {
        'service_info': {
            'uptime_seconds': 3600,
            'startup_time': datetime.utcnow().isoformat(),
            'last_updated': datetime.utcnow().isoformat()
        },
        'request_metrics': {
            'total_requests': 100,
            'successful_requests': 95,
            'failed_requests': 5,
            'success_rate_percent': 95.0
        },
        'docker_metrics': {
            'total_operations': 50,
            'successful_operations': 48,
            'failed_operations': 2,
            'success_rate_percent': 96.0
        },
        'mcp_metrics': {
            'total_requests': 30,
            'successful_requests': 29,
            'failed_requests': 1,
            'success_rate_percent': 96.7,
            'average_latency_ms': 150.0
        },
        'cache_metrics': {
            'hits': 80,
            'misses': 20,
            'sets': 25,
            'deletes': 5,
            'hit_rate_percent': 80.0
        },
        'resource_metrics': {
            'memory_usage_mb': 256.0,
            'cpu_usage_percent': 45.0
        },
        'alerts': []
    }
    
    monitor.get_operation_breakdown.return_value = {
        'docker_operations': {'list_containers': 20, 'get_container': 15},
        'docker_success': {'list_containers': 19, 'get_container': 15},
        'docker_failed': {'list_containers': 1, 'get_container': 0},
        'mcp_operations': {'ping': 10, 'list': 5},
        'mcp_success': {'ping': 10, 'list': 5},
        'mcp_failed': {'ping': 0, 'list': 0}
    }
    
    monitor.get_recent_errors.return_value = []
    
    return monitor


@pytest.fixture
def mock_mcp_discovery():
    """Create a mock MCP discovery."""
    discovery = Mock(spec=MCPServerDiscovery)
    discovery.get_all_servers.return_value = {
        'docker_mcp_server': Mock(
            name='docker_mcp_server',
            endpoint_url='http://localhost:3000',
            capabilities=['containers', 'images']
        )
    }
    return discovery


@pytest.fixture
async def health_monitor(mock_performance_monitor, mock_mcp_discovery):
    """Create a health monitor instance."""
    monitor = HealthMonitor(
        performance_monitor=mock_performance_monitor,
        mcp_discovery=mock_mcp_discovery
    )
    yield monitor
    
    # Cleanup
    if monitor.is_monitoring:
        await monitor.stop_monitoring()


class TestHealthMonitor:
    """Test cases for HealthMonitor."""
    
    @pytest.mark.asyncio
    async def test_health_monitor_initialization(self, health_monitor):
        """Test health monitor initialization."""
        assert health_monitor is not None
        assert not health_monitor.is_monitoring
        assert health_monitor.performance_monitor is not None
        assert health_monitor.mcp_discovery is not None
        assert health_monitor.mcp_health_monitor is not None
        assert len(health_monitor.component_health) == 0
        assert len(health_monitor.active_alerts) == 0
    
    @pytest.mark.asyncio
    async def test_start_stop_monitoring(self, health_monitor):
        """Test starting and stopping health monitoring."""
        # Start monitoring
        await health_monitor.start_monitoring()
        assert health_monitor.is_monitoring
        assert health_monitor.monitoring_task is not None
        
        # Stop monitoring
        await health_monitor.stop_monitoring()
        assert not health_monitor.is_monitoring
    
    @pytest.mark.asyncio
    async def test_force_health_check(self, health_monitor):
        """Test forcing a health check."""
        with patch('psutil.cpu_percent', return_value=50.0), \
             patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.disk_usage') as mock_disk:
            
            # Mock system resource data
            mock_memory.return_value = Mock(
                percent=60.0,
                used=8 * 1024 * 1024 * 1024,  # 8GB
                total=16 * 1024 * 1024 * 1024  # 16GB
            )
            mock_disk.return_value = Mock(
                used=100 * 1024 * 1024 * 1024,  # 100GB
                total=500 * 1024 * 1024 * 1024  # 500GB
            )
            
            # Force health check
            system_health = await health_monitor.force_health_check()
            
            assert system_health is not None
            assert system_health.overall_status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED, HealthStatus.UNHEALTHY]
            assert len(system_health.components) > 0
            assert system_health.uptime_seconds >= 0
    
    @pytest.mark.asyncio
    async def test_component_health_checks(self, health_monitor):
        """Test individual component health checks."""
        with patch('psutil.cpu_percent', return_value=30.0), \
             patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.disk_usage') as mock_disk:
            
            mock_memory.return_value = Mock(
                percent=40.0,
                used=6 * 1024 * 1024 * 1024,
                total=16 * 1024 * 1024 * 1024
            )
            mock_disk.return_value = Mock(
                used=50 * 1024 * 1024 * 1024,
                total=500 * 1024 * 1024 * 1024
            )
            
            # Perform health checks
            await health_monitor._perform_health_checks()
            
            # Check that components were checked
            assert 'docker_client' in health_monitor.component_health
            assert 'mcp_connectivity' in health_monitor.component_health
            assert 'cache' in health_monitor.component_health
            assert 'integration_services' in health_monitor.component_health
            assert 'system_resources' in health_monitor.component_health
            
            # Check component health structure
            docker_health = health_monitor.component_health['docker_client']
            assert isinstance(docker_health, ComponentHealth)
            assert docker_health.name == 'docker_client'
            assert docker_health.status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED, HealthStatus.UNHEALTHY]
            assert docker_health.response_time_ms is not None
    
    @pytest.mark.asyncio
    async def test_alert_generation(self, health_monitor):
        """Test alert generation for unhealthy components."""
        # Create an unhealthy component
        health_monitor.component_health['test_component'] = ComponentHealth(
            name='test_component',
            status=HealthStatus.UNHEALTHY,
            message='Test component is unhealthy',
            error_count=1
        )
        
        # Check alerts
        await health_monitor._check_alerts()
        
        # Should have generated an alert
        assert len(health_monitor.active_alerts) > 0
        
        alert_id = 'component_test_component_health'
        assert alert_id in health_monitor.active_alerts
        
        alert = health_monitor.active_alerts[alert_id]
        assert alert.severity == AlertSeverity.CRITICAL
        assert alert.component == 'test_component'
        assert not alert.resolved
    
    @pytest.mark.asyncio
    async def test_alert_resolution(self, health_monitor):
        """Test alert resolution when component becomes healthy."""
        # Create an alert
        alert = HealthAlert(
            id='test_alert',
            severity=AlertSeverity.WARNING,
            title='Test Alert',
            message='Test alert message',
            component='test_component'
        )
        health_monitor.active_alerts['test_alert'] = alert
        
        # Resolve the alert
        await health_monitor._resolve_alert('test_alert')
        
        # Alert should be resolved and removed from active alerts
        assert 'test_alert' not in health_monitor.active_alerts
        assert alert.resolved
        assert alert.resolved_at is not None
    
    @pytest.mark.asyncio
    async def test_threshold_configuration(self, health_monitor):
        """Test setting custom thresholds."""
        # Set a custom threshold
        health_monitor.set_threshold('cpu_warning', 60.0)
        
        assert health_monitor.thresholds['cpu_warning'] == 60.0
        
        # Try to set invalid threshold
        health_monitor.set_threshold('invalid_threshold', 50.0)
        # Should not raise an error, just log a warning
    
    @pytest.mark.asyncio
    async def test_alert_callbacks(self, health_monitor):
        """Test alert callback functionality."""
        callback_called = False
        received_alert = None
        
        def alert_callback(alert):
            nonlocal callback_called, received_alert
            callback_called = True
            received_alert = alert
        
        # Add callback
        health_monitor.add_alert_callback(alert_callback)
        
        # Trigger an alert
        alert = HealthAlert(
            id='callback_test',
            severity=AlertSeverity.INFO,
            title='Callback Test',
            message='Test callback functionality',
            component='test'
        )
        
        await health_monitor._trigger_alert(alert)
        
        # Callback should have been called
        assert callback_called
        assert received_alert == alert
    
    @pytest.mark.asyncio
    async def test_system_health_aggregation(self, health_monitor):
        """Test system health status aggregation."""
        # Add healthy components
        health_monitor.component_health['healthy_component'] = ComponentHealth(
            name='healthy_component',
            status=HealthStatus.HEALTHY,
            message='Component is healthy'
        )
        
        # Add degraded component
        health_monitor.component_health['degraded_component'] = ComponentHealth(
            name='degraded_component',
            status=HealthStatus.DEGRADED,
            message='Component is degraded',
            warning_count=1
        )
        
        system_health = health_monitor.get_system_health()
        
        # Overall status should be degraded (worst of all components)
        assert system_health.overall_status == HealthStatus.DEGRADED
        assert len(system_health.components) == 2
        assert system_health.uptime_seconds >= 0
    
    @pytest.mark.asyncio
    async def test_performance_alert_thresholds(self, health_monitor):
        """Test performance-based alert generation."""
        # Mock performance monitor to return high error rate
        health_monitor.performance_monitor.get_performance_summary.return_value = {
            'request_metrics': {
                'success_rate_percent': 85.0  # Below 95% threshold
            },
            'mcp_metrics': {
                'average_latency_ms': 2000.0  # Above 1000ms threshold
            }
        }
        
        # Check performance alerts
        await health_monitor._check_performance_alerts()
        
        # Should have generated alerts for low success rate and high latency
        success_rate_alert = health_monitor.active_alerts.get('performance_success_rate')
        latency_alert = health_monitor.active_alerts.get('performance_mcp_latency')
        
        assert success_rate_alert is not None
        assert latency_alert is not None
        assert success_rate_alert.severity == AlertSeverity.WARNING
        assert latency_alert.severity == AlertSeverity.CRITICAL
    
    def test_health_monitor_to_dict(self, health_monitor):
        """Test converting health monitor to dictionary."""
        # Add some test data
        health_monitor.component_health['test_component'] = ComponentHealth(
            name='test_component',
            status=HealthStatus.HEALTHY,
            message='Test component'
        )
        
        health_dict = health_monitor.to_dict()
        
        assert 'overall_status' in health_dict
        assert 'uptime_seconds' in health_dict
        assert 'monitoring_enabled' in health_dict
        assert 'components' in health_dict
        assert 'active_alerts' in health_dict
        assert 'thresholds' in health_dict
        
        # Check component data
        assert 'test_component' in health_dict['components']
        component_data = health_dict['components']['test_component']
        assert component_data['status'] == 'healthy'
        assert component_data['message'] == 'Test component'
    
    @pytest.mark.asyncio
    async def test_mcp_health_integration(self, health_monitor):
        """Test integration with MCP health monitoring."""
        # Mock MCP health monitor
        mock_mcp_health = Mock()
        mock_mcp_health.get_all_server_health.return_value = {
            'test_server': Mock(
                overall_status=Mock(value='healthy'),
                availability_percentage=95.0,
                consecutive_failures=0
            )
        }
        health_monitor.mcp_health_monitor = mock_mcp_health
        
        # Check MCP connectivity
        await health_monitor._check_mcp_connectivity()
        
        # Should have updated MCP connectivity component
        mcp_health = health_monitor.component_health.get('mcp_connectivity')
        assert mcp_health is not None
        assert mcp_health.status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED, HealthStatus.UNHEALTHY]
    
    @pytest.mark.asyncio
    async def test_resource_monitoring_thresholds(self, health_monitor):
        """Test system resource monitoring with different threshold levels."""
        with patch('psutil.cpu_percent', return_value=85.0), \
             patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.disk_usage') as mock_disk:
            
            # High resource usage
            mock_memory.return_value = Mock(
                percent=90.0,  # Above critical threshold
                used=14 * 1024 * 1024 * 1024,
                total=16 * 1024 * 1024 * 1024
            )
            mock_disk.return_value = Mock(
                used=450 * 1024 * 1024 * 1024,  # 90% usage
                total=500 * 1024 * 1024 * 1024
            )
            
            # Check system resources
            await health_monitor._check_system_resources()
            
            # Should detect unhealthy system resources
            resource_health = health_monitor.component_health.get('system_resources')
            assert resource_health is not None
            assert resource_health.status == HealthStatus.UNHEALTHY
            assert resource_health.error_count > 0


@pytest.mark.asyncio
async def test_health_monitoring_integration():
    """Integration test for complete health monitoring system."""
    # Create real instances (with mocked dependencies)
    performance_monitor = PerformanceMonitor(history_size=100)
    mcp_discovery = Mock(spec=MCPServerDiscovery)
    mcp_discovery.get_all_servers.return_value = {}
    
    health_monitor = HealthMonitor(
        performance_monitor=performance_monitor,
        mcp_discovery=mcp_discovery
    )
    
    try:
        # Start monitoring
        await health_monitor.start_monitoring()
        
        # Wait a short time for monitoring to run
        await asyncio.sleep(0.1)
        
        # Force a health check
        with patch('psutil.cpu_percent', return_value=25.0), \
             patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.disk_usage') as mock_disk:
            
            mock_memory.return_value = Mock(
                percent=30.0,
                used=4 * 1024 * 1024 * 1024,
                total=16 * 1024 * 1024 * 1024
            )
            mock_disk.return_value = Mock(
                used=100 * 1024 * 1024 * 1024,
                total=500 * 1024 * 1024 * 1024
            )
            
            system_health = await health_monitor.force_health_check()
            
            # Verify system health
            assert system_health is not None
            assert len(system_health.components) > 0
            
            # Should have basic components
            expected_components = [
                'docker_client', 'mcp_connectivity', 'cache',
                'integration_services', 'system_resources'
            ]
            
            for component in expected_components:
                assert component in system_health.components
        
        # Test metrics export
        health_dict = health_monitor.to_dict()
        assert health_dict['monitoring_enabled']
        assert 'components' in health_dict
        
    finally:
        # Cleanup
        await health_monitor.stop_monitoring()


if __name__ == "__main__":
    pytest.main([__file__])