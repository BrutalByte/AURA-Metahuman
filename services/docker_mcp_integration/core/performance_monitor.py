"""Performance monitoring and metrics collection for Docker MCP Integration Service."""

import asyncio
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Deque
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class PerformanceMetrics:
    """Container for performance metrics."""
    
    # Request metrics
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    
    # Docker operation metrics
    docker_operations_total: int = 0
    docker_operations_successful: int = 0
    docker_operations_failed: int = 0
    
    # MCP operation metrics
    mcp_requests_total: int = 0
    mcp_requests_successful: int = 0
    mcp_requests_failed: int = 0
    mcp_request_latency_sum: float = 0.0
    
    # Cache metrics
    cache_hits: int = 0
    cache_misses: int = 0
    cache_sets: int = 0
    cache_deletes: int = 0
    
    # Resource usage metrics
    memory_usage_mb: float = 0.0
    cpu_usage_percent: float = 0.0
    
    # Timing metrics
    startup_time: datetime = field(default_factory=datetime.utcnow)
    last_updated: datetime = field(default_factory=datetime.utcnow)
    
    def get_success_rate(self) -> float:
        """Calculate overall success rate."""
        if self.total_requests == 0:
            return 100.0
        return (self.successful_requests / self.total_requests) * 100.0
    
    def get_docker_success_rate(self) -> float:
        """Calculate Docker operations success rate."""
        if self.docker_operations_total == 0:
            return 100.0
        return (self.docker_operations_successful / self.docker_operations_total) * 100.0
    
    def get_mcp_success_rate(self) -> float:
        """Calculate MCP requests success rate."""
        if self.mcp_requests_total == 0:
            return 100.0
        return (self.mcp_requests_successful / self.mcp_requests_total) * 100.0
    
    def get_average_mcp_latency_ms(self) -> float:
        """Calculate average MCP request latency in milliseconds."""
        if self.mcp_requests_total == 0:
            return 0.0
        return (self.mcp_request_latency_sum / self.mcp_requests_total) * 1000.0
    
    def get_cache_hit_rate(self) -> float:
        """Calculate cache hit rate."""
        total_cache_requests = self.cache_hits + self.cache_misses
        if total_cache_requests == 0:
            return 100.0
        return (self.cache_hits / total_cache_requests) * 100.0
    
    def get_uptime_seconds(self) -> float:
        """Get service uptime in seconds."""
        return (datetime.utcnow() - self.startup_time).total_seconds()


@dataclass
class LatencyBucket:
    """Latency histogram bucket."""
    upper_bound: float
    count: int = 0


class PerformanceMonitor:
    """Advanced performance monitoring and metrics collection."""
    
    def __init__(self, history_size: int = 1000):
        self.metrics = PerformanceMetrics()
        self.history_size = history_size
        
        # Time-series data for trending
        self._request_times: Deque[float] = deque(maxlen=history_size)
        self._docker_operation_times: Deque[float] = deque(maxlen=history_size)
        self._mcp_latencies: Deque[float] = deque(maxlen=history_size)
        self._memory_usage_history: Deque[float] = deque(maxlen=history_size)
        self._cpu_usage_history: Deque[float] = deque(maxlen=history_size)
        
        # Latency histograms
        self._mcp_latency_buckets = [
            LatencyBucket(0.01),   # 10ms
            LatencyBucket(0.05),   # 50ms
            LatencyBucket(0.1),    # 100ms
            LatencyBucket(0.5),    # 500ms
            LatencyBucket(1.0),    # 1s
            LatencyBucket(5.0),    # 5s
            LatencyBucket(float('inf'))  # >5s
        ]
        
        # Operation counters by type
        self._operation_counters: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
        
        # Error tracking
        self._error_counts: Dict[str, int] = defaultdict(int)
        self._recent_errors: Deque[Dict[str, Any]] = deque(maxlen=100)
        
        # Performance alerts
        self._alert_thresholds = {
            'high_latency_ms': 1000,
            'low_success_rate': 95.0,
            'high_error_rate': 5.0,
            'high_memory_mb': 500,
            'high_cpu_percent': 80.0
        }
        
        self._active_alerts: List[Dict[str, Any]] = []
        
        logger.info("Performance monitor initialized", history_size=history_size)
    
    def record_request(self, success: bool, duration: Optional[float] = None) -> None:
        """Record a general request."""
        self.metrics.total_requests += 1
        if success:
            self.metrics.successful_requests += 1
        else:
            self.metrics.failed_requests += 1
        
        if duration is not None:
            self._request_times.append(duration)
        
        self.metrics.last_updated = datetime.utcnow()
    
    def record_docker_operation(self, operation_type: str, success: bool, duration: Optional[float] = None) -> None:
        """Record a Docker operation."""
        self.metrics.docker_operations_total += 1
        if success:
            self.metrics.docker_operations_successful += 1
        else:
            self.metrics.docker_operations_failed += 1
        
        # Track by operation type
        self._operation_counters['docker'][operation_type] += 1
        if success:
            self._operation_counters['docker_success'][operation_type] += 1
        else:
            self._operation_counters['docker_failed'][operation_type] += 1
        
        if duration is not None:
            self._docker_operation_times.append(duration)
        
        self.metrics.last_updated = datetime.utcnow()
    
    def record_mcp_request(self, method: str, success: bool, latency: float) -> None:
        """Record an MCP request."""
        self.metrics.mcp_requests_total += 1
        if success:
            self.metrics.mcp_requests_successful += 1
        else:
            self.metrics.mcp_requests_failed += 1
        
        self.metrics.mcp_request_latency_sum += latency
        self._mcp_latencies.append(latency)
        
        # Update latency histogram
        for bucket in self._mcp_latency_buckets:
            if latency <= bucket.upper_bound:
                bucket.count += 1
                break
        
        # Track by method
        self._operation_counters['mcp'][method] += 1
        if success:
            self._operation_counters['mcp_success'][method] += 1
        else:
            self._operation_counters['mcp_failed'][method] += 1
        
        self.metrics.last_updated = datetime.utcnow()
    
    def record_cache_operation(self, operation: str, hit: bool = False) -> None:
        """Record a cache operation."""
        if operation == 'get':
            if hit:
                self.metrics.cache_hits += 1
            else:
                self.metrics.cache_misses += 1
        elif operation == 'set':
            self.metrics.cache_sets += 1
        elif operation == 'delete':
            self.metrics.cache_deletes += 1
        
        self.metrics.last_updated = datetime.utcnow()
    
    def record_error(self, error_type: str, error_message: str, context: Optional[Dict[str, Any]] = None) -> None:
        """Record an error occurrence."""
        self._error_counts[error_type] += 1
        
        error_record = {
            'timestamp': datetime.utcnow().isoformat(),
            'type': error_type,
            'message': error_message,
            'context': context or {}
        }
        self._recent_errors.append(error_record)
        
        logger.warning("Error recorded", error_type=error_type, message=error_message, context=context)
    
    def update_resource_usage(self, memory_mb: float, cpu_percent: float) -> None:
        """Update resource usage metrics."""
        self.metrics.memory_usage_mb = memory_mb
        self.metrics.cpu_usage_percent = cpu_percent
        
        self._memory_usage_history.append(memory_mb)
        self._cpu_usage_history.append(cpu_percent)
        
        self.metrics.last_updated = datetime.utcnow()
        
        # Check for performance alerts
        self._check_performance_alerts()
    
    def _check_performance_alerts(self) -> None:
        """Check for performance alerts and update active alerts."""
        current_alerts = []
        
        # High latency alert
        avg_latency_ms = self.metrics.get_average_mcp_latency_ms()
        if avg_latency_ms > self._alert_thresholds['high_latency_ms']:
            current_alerts.append({
                'type': 'high_latency',
                'message': f'High MCP latency: {avg_latency_ms:.1f}ms',
                'severity': 'warning',
                'threshold': self._alert_thresholds['high_latency_ms'],
                'current_value': avg_latency_ms
            })
        
        # Low success rate alert
        success_rate = self.metrics.get_success_rate()
        if success_rate < self._alert_thresholds['low_success_rate']:
            current_alerts.append({
                'type': 'low_success_rate',
                'message': f'Low success rate: {success_rate:.1f}%',
                'severity': 'critical',
                'threshold': self._alert_thresholds['low_success_rate'],
                'current_value': success_rate
            })
        
        # High memory usage alert
        if self.metrics.memory_usage_mb > self._alert_thresholds['high_memory_mb']:
            current_alerts.append({
                'type': 'high_memory',
                'message': f'High memory usage: {self.metrics.memory_usage_mb:.1f}MB',
                'severity': 'warning',
                'threshold': self._alert_thresholds['high_memory_mb'],
                'current_value': self.metrics.memory_usage_mb
            })
        
        # High CPU usage alert
        if self.metrics.cpu_usage_percent > self._alert_thresholds['high_cpu_percent']:
            current_alerts.append({
                'type': 'high_cpu',
                'message': f'High CPU usage: {self.metrics.cpu_usage_percent:.1f}%',
                'severity': 'warning',
                'threshold': self._alert_thresholds['high_cpu_percent'],
                'current_value': self.metrics.cpu_usage_percent
            })
        
        # Update active alerts
        self._active_alerts = current_alerts
        
        # Log new alerts
        for alert in current_alerts:
            if alert not in self._active_alerts:
                logger.warning("Performance alert triggered", **alert)
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """Get comprehensive performance summary."""
        return {
            'service_info': {
                'uptime_seconds': self.metrics.get_uptime_seconds(),
                'startup_time': self.metrics.startup_time.isoformat(),
                'last_updated': self.metrics.last_updated.isoformat()
            },
            'request_metrics': {
                'total_requests': self.metrics.total_requests,
                'successful_requests': self.metrics.successful_requests,
                'failed_requests': self.metrics.failed_requests,
                'success_rate_percent': self.metrics.get_success_rate()
            },
            'docker_metrics': {
                'total_operations': self.metrics.docker_operations_total,
                'successful_operations': self.metrics.docker_operations_successful,
                'failed_operations': self.metrics.docker_operations_failed,
                'success_rate_percent': self.metrics.get_docker_success_rate()
            },
            'mcp_metrics': {
                'total_requests': self.metrics.mcp_requests_total,
                'successful_requests': self.metrics.mcp_requests_successful,
                'failed_requests': self.metrics.mcp_requests_failed,
                'success_rate_percent': self.metrics.get_mcp_success_rate(),
                'average_latency_ms': self.metrics.get_average_mcp_latency_ms()
            },
            'cache_metrics': {
                'hits': self.metrics.cache_hits,
                'misses': self.metrics.cache_misses,
                'sets': self.metrics.cache_sets,
                'deletes': self.metrics.cache_deletes,
                'hit_rate_percent': self.metrics.get_cache_hit_rate()
            },
            'resource_metrics': {
                'memory_usage_mb': self.metrics.memory_usage_mb,
                'cpu_usage_percent': self.metrics.cpu_usage_percent
            },
            'alerts': self._active_alerts
        }
    
    def get_latency_histogram(self) -> List[Dict[str, Any]]:
        """Get MCP latency histogram."""
        return [
            {
                'upper_bound_ms': bucket.upper_bound * 1000 if bucket.upper_bound != float('inf') else 'inf',
                'count': bucket.count
            }
            for bucket in self._mcp_latency_buckets
        ]
    
    def get_operation_breakdown(self) -> Dict[str, Any]:
        """Get breakdown of operations by type."""
        return {
            'docker_operations': dict(self._operation_counters['docker']),
            'docker_success': dict(self._operation_counters['docker_success']),
            'docker_failed': dict(self._operation_counters['docker_failed']),
            'mcp_operations': dict(self._operation_counters['mcp']),
            'mcp_success': dict(self._operation_counters['mcp_success']),
            'mcp_failed': dict(self._operation_counters['mcp_failed'])
        }
    
    def get_recent_errors(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent errors."""
        return list(self._recent_errors)[-limit:]
    
    def get_error_summary(self) -> Dict[str, int]:
        """Get error summary by type."""
        return dict(self._error_counts)
    
    def get_trending_data(self, minutes: int = 5) -> Dict[str, Any]:
        """Get trending data for the last N minutes."""
        cutoff_time = time.time() - (minutes * 60)
        
        # This is a simplified implementation
        # In a real scenario, you'd want to store timestamps with the data
        recent_mcp_latencies = list(self._mcp_latencies)[-100:]  # Last 100 requests
        recent_memory_usage = list(self._memory_usage_history)[-100:]
        recent_cpu_usage = list(self._cpu_usage_history)[-100:]
        
        return {
            'time_window_minutes': minutes,
            'mcp_latencies_ms': [lat * 1000 for lat in recent_mcp_latencies],
            'memory_usage_mb': recent_memory_usage,
            'cpu_usage_percent': recent_cpu_usage,
            'data_points': len(recent_mcp_latencies)
        }
    
    def reset_metrics(self) -> None:
        """Reset all metrics (useful for testing)."""
        self.metrics = PerformanceMetrics()
        self._request_times.clear()
        self._docker_operation_times.clear()
        self._mcp_latencies.clear()
        self._memory_usage_history.clear()
        self._cpu_usage_history.clear()
        
        for bucket in self._mcp_latency_buckets:
            bucket.count = 0
        
        self._operation_counters.clear()
        self._error_counts.clear()
        self._recent_errors.clear()
        self._active_alerts.clear()
        
        logger.info("Performance metrics reset")
    
    def set_alert_threshold(self, alert_type: str, threshold: float) -> None:
        """Set custom alert threshold."""
        if alert_type in self._alert_thresholds:
            self._alert_thresholds[alert_type] = threshold
            logger.info("Alert threshold updated", alert_type=alert_type, threshold=threshold)
        else:
            logger.warning("Unknown alert type", alert_type=alert_type)
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get overall health status based on metrics."""
        health_issues = []
        
        # Check success rates
        if self.metrics.get_success_rate() < 95.0:
            health_issues.append(f"Low overall success rate: {self.metrics.get_success_rate():.1f}%")
        
        if self.metrics.get_docker_success_rate() < 95.0:
            health_issues.append(f"Low Docker success rate: {self.metrics.get_docker_success_rate():.1f}%")
        
        if self.metrics.get_mcp_success_rate() < 95.0:
            health_issues.append(f"Low MCP success rate: {self.metrics.get_mcp_success_rate():.1f}%")
        
        # Check latency
        avg_latency = self.metrics.get_average_mcp_latency_ms()
        if avg_latency > 1000:
            health_issues.append(f"High MCP latency: {avg_latency:.1f}ms")
        
        # Check resource usage
        if self.metrics.memory_usage_mb > 500:
            health_issues.append(f"High memory usage: {self.metrics.memory_usage_mb:.1f}MB")
        
        if self.metrics.cpu_usage_percent > 80:
            health_issues.append(f"High CPU usage: {self.metrics.cpu_usage_percent:.1f}%")
        
        return {
            'healthy': len(health_issues) == 0,
            'issues': health_issues,
            'active_alerts': len(self._active_alerts),
            'uptime_seconds': self.metrics.get_uptime_seconds(),
            'total_requests': self.metrics.total_requests
        }