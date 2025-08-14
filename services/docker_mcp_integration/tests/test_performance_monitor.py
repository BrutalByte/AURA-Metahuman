"""Tests for performance monitoring functionality."""

import asyncio
import time
from unittest.mock import patch

import pytest

from core.performance_monitor import PerformanceMonitor, PerformanceMetrics, LatencyBucket


class TestPerformanceMetrics:
    """Test performance metrics data structure."""
    
    def test_metrics_initialization(self):
        """Test metrics initialization with default values."""
        metrics = PerformanceMetrics()
        
        assert metrics.total_requests == 0
        assert metrics.successful_requests == 0
        assert metrics.failed_requests == 0
        assert metrics.docker_operations_total == 0
        assert metrics.mcp_requests_total == 0
        assert metrics.cache_hits == 0
        assert metrics.cache_misses == 0
        assert metrics.memory_usage_mb == 0.0
        assert metrics.cpu_usage_percent == 0.0
    
    def test_success_rate_calculations(self):
        """Test success rate calculations."""
        metrics = PerformanceMetrics()
        
        # Test with no requests
        assert metrics.get_success_rate() == 100.0
        assert metrics.get_docker_success_rate() == 100.0
        assert metrics.get_mcp_success_rate() == 100.0
        
        # Test with some requests
        metrics.total_requests = 100
        metrics.successful_requests = 80
        metrics.failed_requests = 20
        
        assert metrics.get_success_rate() == 80.0
        
        # Test Docker operations
        metrics.docker_operations_total = 50
        metrics.docker_operations_successful = 45
        metrics.docker_operations_failed = 5
        
        assert metrics.get_docker_success_rate() == 90.0
        
        # Test MCP operations
        metrics.mcp_requests_total = 30
        metrics.mcp_requests_successful = 27
        metrics.mcp_requests_failed = 3
        
        assert metrics.get_mcp_success_rate() == 90.0
    
    def test_latency_calculations(self):
        """Test latency calculations."""
        metrics = PerformanceMetrics()
        
        # Test with no requests
        assert metrics.get_average_mcp_latency_ms() == 0.0
        
        # Test with requests
        metrics.mcp_requests_total = 10
        metrics.mcp_request_latency_sum = 2.5  # 2.5 seconds total
        
        assert metrics.get_average_mcp_latency_ms() == 250.0  # 250ms average
    
    def test_cache_hit_rate(self):
        """Test cache hit rate calculation."""
        metrics = PerformanceMetrics()
        
        # Test with no cache requests
        assert metrics.get_cache_hit_rate() == 100.0
        
        # Test with cache requests
        metrics.cache_hits = 80
        metrics.cache_misses = 20
        
        assert metrics.get_cache_hit_rate() == 80.0
    
    def test_uptime_calculation(self):
        """Test uptime calculation."""
        metrics = PerformanceMetrics()
        
        # Should be very small (just created)
        uptime = metrics.get_uptime_seconds()
        assert 0 <= uptime <= 1.0


class TestLatencyBucket:
    """Test latency histogram bucket."""
    
    def test_bucket_initialization(self):
        """Test bucket initialization."""
        bucket = LatencyBucket(0.1)
        
        assert bucket.upper_bound == 0.1
        assert bucket.count == 0
    
    def test_bucket_counting(self):
        """Test bucket counting."""
        bucket = LatencyBucket(0.1)
        
        bucket.count += 1
        assert bucket.count == 1
        
        bucket.count += 5
        assert bucket.count == 6


class TestPerformanceMonitor:
    """Test performance monitor functionality."""
    
    @pytest.fixture
    def monitor(self):
        """Create performance monitor for testing."""
        return PerformanceMonitor(history_size=100)
    
    def test_monitor_initialization(self, monitor):
        """Test monitor initialization."""
        assert monitor.metrics.total_requests == 0
        assert monitor.history_size == 100
        assert len(monitor._mcp_latency_buckets) == 7  # 6 buckets + infinity
        assert len(monitor._active_alerts) == 0
    
    def test_record_request(self, monitor):
        """Test recording requests."""
        # Record successful request
        monitor.record_request(True, 0.1)
        
        assert monitor.metrics.total_requests == 1
        assert monitor.metrics.successful_requests == 1
        assert monitor.metrics.failed_requests == 0
        assert len(monitor._request_times) == 1
        
        # Record failed request
        monitor.record_request(False, 0.2)
        
        assert monitor.metrics.total_requests == 2
        assert monitor.metrics.successful_requests == 1
        assert monitor.metrics.failed_requests == 1
        assert len(monitor._request_times) == 2
    
    def test_record_docker_operation(self, monitor):
        """Test recording Docker operations."""
        # Record successful operation
        monitor.record_docker_operation('list_containers', True, 0.05)
        
        assert monitor.metrics.docker_operations_total == 1
        assert monitor.metrics.docker_operations_successful == 1
        assert monitor.metrics.docker_operations_failed == 0
        assert monitor._operation_counters['docker']['list_containers'] == 1
        assert monitor._operation_counters['docker_success']['list_containers'] == 1
        assert len(monitor._docker_operation_times) == 1
        
        # Record failed operation
        monitor.record_docker_operation('start_container', False, 0.1)
        
        assert monitor.metrics.docker_operations_total == 2
        assert monitor.metrics.docker_operations_successful == 1
        assert monitor.metrics.docker_operations_failed == 1
        assert monitor._operation_counters['docker']['start_container'] == 1
        assert monitor._operation_counters['docker_failed']['start_container'] == 1
    
    def test_record_mcp_request(self, monitor):
        """Test recording MCP requests."""
        # Record successful request
        monitor.record_mcp_request('get_containers', True, 0.05)
        
        assert monitor.metrics.mcp_requests_total == 1
        assert monitor.metrics.mcp_requests_successful == 1
        assert monitor.metrics.mcp_requests_failed == 0
        assert monitor.metrics.mcp_request_latency_sum == 0.05
        assert len(monitor._mcp_latencies) == 1
        assert monitor._operation_counters['mcp']['get_containers'] == 1
        assert monitor._operation_counters['mcp_success']['get_containers'] == 1
        
        # Check latency bucket
        assert monitor._mcp_latency_buckets[1].count == 1  # 50ms bucket
        
        # Record failed request
        monitor.record_mcp_request('start_container', False, 0.2)
        
        assert monitor.metrics.mcp_requests_total == 2
        assert monitor.metrics.mcp_requests_successful == 1
        assert monitor.metrics.mcp_requests_failed == 1
        assert monitor.metrics.mcp_request_latency_sum == 0.25
    
    def test_record_cache_operation(self, monitor):
        """Test recording cache operations."""
        # Record cache hit
        monitor.record_cache_operation('get', hit=True)
        
        assert monitor.metrics.cache_hits == 1
        assert monitor.metrics.cache_misses == 0
        
        # Record cache miss
        monitor.record_cache_operation('get', hit=False)
        
        assert monitor.metrics.cache_hits == 1
        assert monitor.metrics.cache_misses == 1
        
        # Record cache set
        monitor.record_cache_operation('set')
        
        assert monitor.metrics.cache_sets == 1
        
        # Record cache delete
        monitor.record_cache_operation('delete')
        
        assert monitor.metrics.cache_deletes == 1
    
    def test_record_error(self, monitor):
        """Test recording errors."""
        monitor.record_error('connection_error', 'Failed to connect', {'host': 'localhost'})
        
        assert monitor._error_counts['connection_error'] == 1
        assert len(monitor._recent_errors) == 1
        
        error = monitor._recent_errors[0]
        assert error['type'] == 'connection_error'
        assert error['message'] == 'Failed to connect'
        assert error['context']['host'] == 'localhost'
        assert 'timestamp' in error
    
    def test_update_resource_usage(self, monitor):
        """Test updating resource usage."""
        monitor.update_resource_usage(256.5, 45.2)
        
        assert monitor.metrics.memory_usage_mb == 256.5
        assert monitor.metrics.cpu_usage_percent == 45.2
        assert len(monitor._memory_usage_history) == 1
        assert len(monitor._cpu_usage_history) == 1
    
    def test_performance_alerts(self, monitor):
        """Test performance alert generation."""
        # Set low thresholds for testing
        monitor.set_alert_threshold('high_memory_mb', 100)
        monitor.set_alert_threshold('high_cpu_percent', 50)
        monitor.set_alert_threshold('low_success_rate', 90)
        
        # Trigger memory alert
        monitor.update_resource_usage(150, 30)
        
        assert len(monitor._active_alerts) == 1
        assert monitor._active_alerts[0]['type'] == 'high_memory'
        
        # Trigger CPU alert
        monitor.update_resource_usage(150, 60)
        
        assert len(monitor._active_alerts) == 2
        alert_types = [alert['type'] for alert in monitor._active_alerts]
        assert 'high_memory' in alert_types
        assert 'high_cpu' in alert_types
        
        # Trigger success rate alert
        monitor.metrics.total_requests = 100
        monitor.metrics.successful_requests = 80
        monitor.metrics.failed_requests = 20
        monitor.update_resource_usage(150, 60)  # Trigger alert check
        
        assert len(monitor._active_alerts) == 3
        alert_types = [alert['type'] for alert in monitor._active_alerts]
        assert 'low_success_rate' in alert_types
    
    def test_get_performance_summary(self, monitor):
        """Test getting performance summary."""
        # Add some data
        monitor.record_request(True, 0.1)
        monitor.record_docker_operation('list_containers', True, 0.05)
        monitor.record_mcp_request('get_containers', True, 0.03)
        monitor.record_cache_operation('get', hit=True)
        monitor.update_resource_usage(128.0, 25.5)
        
        summary = monitor.get_performance_summary()
        
        assert 'service_info' in summary
        assert 'request_metrics' in summary
        assert 'docker_metrics' in summary
        assert 'mcp_metrics' in summary
        assert 'cache_metrics' in summary
        assert 'resource_metrics' in summary
        assert 'alerts' in summary
        
        # Check specific values
        assert summary['request_metrics']['total_requests'] == 1
        assert summary['docker_metrics']['total_operations'] == 1
        assert summary['mcp_metrics']['total_requests'] == 1
        assert summary['cache_metrics']['hits'] == 1
        assert summary['resource_metrics']['memory_usage_mb'] == 128.0
    
    def test_get_latency_histogram(self, monitor):
        """Test getting latency histogram."""
        # Add some latencies
        monitor.record_mcp_request('test1', True, 0.005)  # 5ms
        monitor.record_mcp_request('test2', True, 0.08)   # 80ms
        monitor.record_mcp_request('test3', True, 0.3)    # 300ms
        monitor.record_mcp_request('test4', True, 2.0)    # 2s
        
        histogram = monitor.get_latency_histogram()
        
        assert len(histogram) == 7
        assert histogram[0]['upper_bound_ms'] == 10.0
        assert histogram[0]['count'] == 1  # 5ms request
        assert histogram[2]['upper_bound_ms'] == 100.0
        assert histogram[2]['count'] == 1  # 80ms request
        assert histogram[3]['upper_bound_ms'] == 500.0
        assert histogram[3]['count'] == 1  # 300ms request
        assert histogram[5]['upper_bound_ms'] == 5000.0
        assert histogram[5]['count'] == 1  # 2s request
    
    def test_get_operation_breakdown(self, monitor):
        """Test getting operation breakdown."""
        # Add some operations
        monitor.record_docker_operation('list_containers', True)
        monitor.record_docker_operation('list_containers', True)
        monitor.record_docker_operation('start_container', False)
        monitor.record_mcp_request('get_containers', True, 0.05)
        monitor.record_mcp_request('start_container', False, 0.1)
        
        breakdown = monitor.get_operation_breakdown()
        
        assert breakdown['docker_operations']['list_containers'] == 2
        assert breakdown['docker_operations']['start_container'] == 1
        assert breakdown['docker_success']['list_containers'] == 2
        assert breakdown['docker_failed']['start_container'] == 1
        assert breakdown['mcp_operations']['get_containers'] == 1
        assert breakdown['mcp_operations']['start_container'] == 1
        assert breakdown['mcp_success']['get_containers'] == 1
        assert breakdown['mcp_failed']['start_container'] == 1
    
    def test_get_recent_errors(self, monitor):
        """Test getting recent errors."""
        # Add some errors
        monitor.record_error('error1', 'Message 1')
        monitor.record_error('error2', 'Message 2')
        monitor.record_error('error3', 'Message 3')
        
        recent_errors = monitor.get_recent_errors(limit=2)
        
        assert len(recent_errors) == 2
        assert recent_errors[0]['type'] == 'error2'  # Second to last
        assert recent_errors[1]['type'] == 'error3'  # Last
    
    def test_get_error_summary(self, monitor):
        """Test getting error summary."""
        # Add some errors
        monitor.record_error('connection_error', 'Message 1')
        monitor.record_error('connection_error', 'Message 2')
        monitor.record_error('timeout_error', 'Message 3')
        
        error_summary = monitor.get_error_summary()
        
        assert error_summary['connection_error'] == 2
        assert error_summary['timeout_error'] == 1
    
    def test_get_trending_data(self, monitor):
        """Test getting trending data."""
        # Add some data
        monitor.record_mcp_request('test', True, 0.1)
        monitor.record_mcp_request('test', True, 0.2)
        monitor.update_resource_usage(100, 50)
        monitor.update_resource_usage(120, 60)
        
        trending = monitor.get_trending_data(minutes=5)
        
        assert trending['time_window_minutes'] == 5
        assert len(trending['mcp_latencies_ms']) == 2
        assert trending['mcp_latencies_ms'][0] == 100.0  # 0.1s -> 100ms
        assert trending['mcp_latencies_ms'][1] == 200.0  # 0.2s -> 200ms
        assert len(trending['memory_usage_mb']) == 2
        assert len(trending['cpu_usage_percent']) == 2
    
    def test_get_health_status(self, monitor):
        """Test getting health status."""
        # Test healthy status
        monitor.record_request(True)
        monitor.record_docker_operation('test', True)
        monitor.record_mcp_request('test', True, 0.05)
        monitor.update_resource_usage(100, 50)
        
        health = monitor.get_health_status()
        
        assert health['healthy'] == True
        assert len(health['issues']) == 0
        
        # Test unhealthy status
        monitor.metrics.total_requests = 100
        monitor.metrics.successful_requests = 90  # 90% success rate (below 95%)
        monitor.metrics.failed_requests = 10
        monitor.update_resource_usage(600, 90)  # High resource usage
        
        health = monitor.get_health_status()
        
        assert health['healthy'] == False
        assert len(health['issues']) > 0
        assert any('success rate' in issue for issue in health['issues'])
        assert any('memory usage' in issue for issue in health['issues'])
        assert any('CPU usage' in issue for issue in health['issues'])
    
    def test_reset_metrics(self, monitor):
        """Test resetting metrics."""
        # Add some data
        monitor.record_request(True)
        monitor.record_docker_operation('test', True)
        monitor.record_mcp_request('test', True, 0.1)
        monitor.record_error('test_error', 'Test message')
        monitor.update_resource_usage(100, 50)
        
        # Verify data exists
        assert monitor.metrics.total_requests == 1
        assert len(monitor._mcp_latencies) == 1
        assert len(monitor._error_counts) == 1
        
        # Reset
        monitor.reset_metrics()
        
        # Verify data is cleared
        assert monitor.metrics.total_requests == 0
        assert len(monitor._mcp_latencies) == 0
        assert len(monitor._error_counts) == 0
        assert len(monitor._recent_errors) == 0
        assert len(monitor._active_alerts) == 0
    
    def test_set_alert_threshold(self, monitor):
        """Test setting custom alert thresholds."""
        # Set custom threshold
        monitor.set_alert_threshold('high_memory_mb', 200)
        
        assert monitor._alert_thresholds['high_memory_mb'] == 200
        
        # Test with invalid threshold type
        monitor.set_alert_threshold('invalid_type', 100)
        
        # Should not add invalid threshold
        assert 'invalid_type' not in monitor._alert_thresholds
    
    def test_history_size_limit(self, monitor):
        """Test that history size is properly limited."""
        # Create monitor with small history size
        small_monitor = PerformanceMonitor(history_size=3)
        
        # Add more items than history size
        for i in range(5):
            small_monitor.record_mcp_request(f'test{i}', True, 0.1)
            small_monitor.update_resource_usage(100 + i, 50 + i)
        
        # Should only keep last 3 items
        assert len(small_monitor._mcp_latencies) == 3
        assert len(small_monitor._memory_usage_history) == 3
        assert len(small_monitor._cpu_usage_history) == 3