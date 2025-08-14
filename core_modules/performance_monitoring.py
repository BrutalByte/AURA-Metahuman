"""
AURA Performance Monitoring System
Provides comprehensive performance monitoring, profiling, and optimization recommendations
"""

import asyncio
import time
import psutil
import threading
from typing import Dict, Any, Optional, List, Callable, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import statistics
import json

from .structured_logging import get_structured_logger, CorrelationManager
from .caching_system import get_cache_manager
from .connection_management import get_connection_manager

class MetricType(Enum):
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    TIMER = "timer"

class PerformanceLevel(Enum):
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    CRITICAL = "critical"

@dataclass
class PerformanceMetric:
    """Performance metric data point"""
    name: str
    value: float
    metric_type: MetricType
    timestamp: datetime
    tags: Dict[str, str] = field(default_factory=dict)
    correlation_id: Optional[str] = None

@dataclass
class SystemMetrics:
    """System resource metrics"""
    cpu_percent: float
    memory_percent: float
    memory_available: int
    disk_usage_percent: float
    network_io_sent: int
    network_io_recv: int
    active_connections: int
    timestamp: datetime

@dataclass
class ServiceMetrics:
    """Service-specific performance metrics"""
    service_name: str
    request_count: int
    error_count: int
    average_response_time: float
    p95_response_time: float
    p99_response_time: float
    active_requests: int
    cache_hit_rate: float
    timestamp: datetime

@dataclass
class PerformanceAlert:
    """Performance alert"""
    alert_id: str
    metric_name: str
    current_value: float
    threshold_value: float
    severity: PerformanceLevel
    message: str
    timestamp: datetime
    resolved: bool = False

class PerformanceCollector:
    """Collects performance metrics from various sources"""
    
    def __init__(self):
        self.logger = get_structured_logger("performance_collector", "performance_monitoring")
        self.metrics: List[PerformanceMetric] = []
        self.system_metrics: List[SystemMetrics] = []
        self.service_metrics: Dict[str, List[ServiceMetrics]] = {}
        self.alerts: List[PerformanceAlert] = []
        
        # Collection settings
        self.collection_interval = 30.0  # seconds
        self.max_metrics_history = 1000
        self.max_system_history = 100
        
        # Collection tasks
        self._collection_task: Optional[asyncio.Task] = None
        self._system_collection_task: Optional[asyncio.Task] = None
        
        # Collection will be started when needed
        self._collection_started = False
    
    async def _start_collection(self):
        """Start metric collection tasks"""
        if not self._collection_started:
            self._collection_task = asyncio.create_task(self._collect_metrics_loop())
            self._system_collection_task = asyncio.create_task(self._collect_system_metrics_loop())
            self._collection_started = True
    
    async def _collect_metrics_loop(self):
        """Main metrics collection loop"""
        while True:
            try:
                await asyncio.sleep(self.collection_interval)
                await self._collect_all_metrics()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Metrics collection error", error=str(e))
    
    async def _collect_system_metrics_loop(self):
        """System metrics collection loop"""
        while True:
            try:
                await asyncio.sleep(self.collection_interval)
                await self._collect_system_metrics()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("System metrics collection error", error=str(e))
    
    async def _collect_all_metrics(self):
        """Collect metrics from all sources"""
        
        # Collect cache metrics
        await self._collect_cache_metrics()
        
        # Collect connection pool metrics
        await self._collect_connection_metrics()
        
        # Cleanup old metrics
        self._cleanup_old_metrics()
    
    async def _collect_cache_metrics(self):
        """Collect cache performance metrics"""
        try:
            cache_manager = get_cache_manager()
            all_metrics = await cache_manager.get_all_metrics()
            
            for cache_id, level_metrics in all_metrics.items():
                for level, metrics in level_metrics.items():
                    # Cache hit rate
                    self.record_metric(
                        f"cache_hit_rate",
                        metrics.hit_rate,
                        MetricType.GAUGE,
                        tags={"cache_id": cache_id, "level": level.value}
                    )
                    
                    # Cache operations
                    self.record_metric(
                        f"cache_operations_total",
                        metrics.total_operations,
                        MetricType.COUNTER,
                        tags={"cache_id": cache_id, "level": level.value}
                    )
                    
                    # Cache size
                    self.record_metric(
                        f"cache_size_bytes",
                        metrics.total_size,
                        MetricType.GAUGE,
                        tags={"cache_id": cache_id, "level": level.value}
                    )
                    
        except Exception as e:
            self.logger.error("Cache metrics collection failed", error=str(e))
    
    async def _collect_connection_metrics(self):
        """Collect connection pool metrics"""
        try:
            connection_manager = get_connection_manager()
            all_stats = connection_manager.get_all_statistics()
            
            for pool_id, pool_stats in all_stats["pools"].items():
                # Connection pool utilization
                utilization = pool_stats["active_connections"] / max(pool_stats["total_connections"], 1)
                self.record_metric(
                    "connection_pool_utilization",
                    utilization,
                    MetricType.GAUGE,
                    tags={"pool_id": pool_id}
                )
                
                # Average response time
                self.record_metric(
                    "connection_avg_response_time",
                    pool_stats["average_response_time"],
                    MetricType.GAUGE,
                    tags={"pool_id": pool_id}
                )
                
                # Error rate
                error_rate = pool_stats["total_errors"] / max(pool_stats["total_uses"], 1)
                self.record_metric(
                    "connection_error_rate",
                    error_rate,
                    MetricType.GAUGE,
                    tags={"pool_id": pool_id}
                )
                
        except Exception as e:
            self.logger.error("Connection metrics collection failed", error=str(e))
    
    async def _collect_system_metrics(self):
        """Collect system resource metrics"""
        try:
            import psutil
            
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            
            # Disk usage
            disk = psutil.disk_usage('/')
            
            # Network I/O
            network = psutil.net_io_counters()
            
            # Active connections (approximate)
            try:
                connections = len(psutil.net_connections())
            except (psutil.AccessDenied, OSError):
                connections = 0  # Fallback if permission denied
            
            system_metrics = SystemMetrics(
                cpu_percent=cpu_percent,
                memory_percent=memory.percent,
                memory_available=memory.available,
                disk_usage_percent=disk.percent,
                network_io_sent=network.bytes_sent,
                network_io_recv=network.bytes_recv,
                active_connections=connections,
                timestamp=datetime.now()
            )
            
            self.system_metrics.append(system_metrics)
            
            # Keep only recent system metrics
            if len(self.system_metrics) > self.max_system_history:
                self.system_metrics = self.system_metrics[-self.max_system_history:]
            
            # Record as individual metrics
            self.record_metric("system_cpu_percent", cpu_percent, MetricType.GAUGE)
            self.record_metric("system_memory_percent", memory.percent, MetricType.GAUGE)
            self.record_metric("system_disk_percent", disk.percent, MetricType.GAUGE)
            self.record_metric("system_active_connections", connections, MetricType.GAUGE)
            
            # Check for performance alerts
            await self._check_system_alerts(system_metrics)
            
        except Exception as e:
            self.logger.error("System metrics collection failed", error=str(e))
    
    async def ensure_collection_started(self):
        """Ensure metric collection is started"""
        if not self._collection_started:
            await self._start_collection()
    
    def record_metric(self, 
                     name: str, 
                     value: float, 
                     metric_type: MetricType,
                     tags: Optional[Dict[str, str]] = None):
        """Record a performance metric"""
        
        # Ensure collection is started (but don't await here since this is sync)
        if not self._collection_started:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self.ensure_collection_started())
            except RuntimeError:
                # No event loop running, collection will start later
                pass
        
        correlation_context = CorrelationManager.get_correlation_context()
        correlation_id = correlation_context.get('correlation_id')
        
        metric = PerformanceMetric(
            name=name,
            value=value,
            metric_type=metric_type,
            timestamp=datetime.now(),
            tags=tags or {},
            correlation_id=correlation_id
        )
        
        self.metrics.append(metric)
        
        # Keep only recent metrics
        if len(self.metrics) > self.max_metrics_history:
            self.metrics = self.metrics[-self.max_metrics_history:]
        
        self.logger.debug("Metric recorded", 
                         name=name, 
                         value=value, 
                         type=metric_type.value,
                         tags=tags)
    
    def record_service_metrics(self, service_name: str, metrics: ServiceMetrics):
        """Record service-specific metrics"""
        if service_name not in self.service_metrics:
            self.service_metrics[service_name] = []
        
        self.service_metrics[service_name].append(metrics)
        
        # Keep only recent service metrics
        if len(self.service_metrics[service_name]) > 100:
            self.service_metrics[service_name] = self.service_metrics[service_name][-100:]
        
        # Record as individual metrics
        self.record_metric(f"service_request_count", metrics.request_count, 
                          MetricType.COUNTER, {"service": service_name})
        self.record_metric(f"service_error_count", metrics.error_count, 
                          MetricType.COUNTER, {"service": service_name})
        self.record_metric(f"service_avg_response_time", metrics.average_response_time, 
                          MetricType.GAUGE, {"service": service_name})
        self.record_metric(f"service_cache_hit_rate", metrics.cache_hit_rate, 
                          MetricType.GAUGE, {"service": service_name})
    
    async def _check_system_alerts(self, metrics: SystemMetrics):
        """Check for system performance alerts"""
        alerts = []
        
        # CPU usage alerts
        if metrics.cpu_percent > 90:
            alerts.append(self._create_alert(
                "system_cpu_high", metrics.cpu_percent, 90,
                PerformanceLevel.CRITICAL, "CPU usage critically high"
            ))
        elif metrics.cpu_percent > 80:
            alerts.append(self._create_alert(
                "system_cpu_high", metrics.cpu_percent, 80,
                PerformanceLevel.POOR, "CPU usage high"
            ))
        
        # Memory usage alerts
        if metrics.memory_percent > 95:
            alerts.append(self._create_alert(
                "system_memory_high", metrics.memory_percent, 95,
                PerformanceLevel.CRITICAL, "Memory usage critically high"
            ))
        elif metrics.memory_percent > 85:
            alerts.append(self._create_alert(
                "system_memory_high", metrics.memory_percent, 85,
                PerformanceLevel.POOR, "Memory usage high"
            ))
        
        # Disk usage alerts
        if metrics.disk_usage_percent > 95:
            alerts.append(self._create_alert(
                "system_disk_full", metrics.disk_usage_percent, 95,
                PerformanceLevel.CRITICAL, "Disk space critically low"
            ))
        elif metrics.disk_usage_percent > 85:
            alerts.append(self._create_alert(
                "system_disk_full", metrics.disk_usage_percent, 85,
                PerformanceLevel.POOR, "Disk space low"
            ))
        
        # Add alerts
        for alert in alerts:
            self.alerts.append(alert)
            self.logger.warning("Performance alert", 
                              alert_id=alert.alert_id,
                              metric=alert.metric_name,
                              value=alert.current_value,
                              threshold=alert.threshold_value,
                              severity=alert.severity.value)
    
    def _create_alert(self, 
                     metric_name: str, 
                     current_value: float, 
                     threshold: float,
                     severity: PerformanceLevel, 
                     message: str) -> PerformanceAlert:
        """Create a performance alert"""
        import uuid
        
        return PerformanceAlert(
            alert_id=str(uuid.uuid4()),
            metric_name=metric_name,
            current_value=current_value,
            threshold_value=threshold,
            severity=severity,
            message=message,
            timestamp=datetime.now()
        )
    
    def _cleanup_old_metrics(self):
        """Clean up old metrics to prevent memory growth"""
        cutoff_time = datetime.now() - timedelta(hours=24)
        
        # Clean up general metrics
        self.metrics = [m for m in self.metrics if m.timestamp > cutoff_time]
        
        # Clean up alerts (keep for 7 days)
        alert_cutoff = datetime.now() - timedelta(days=7)
        self.alerts = [a for a in self.alerts if a.timestamp > alert_cutoff]
    
    def get_metrics_summary(self, 
                          time_range: Optional[timedelta] = None) -> Dict[str, Any]:
        """Get summary of performance metrics"""
        
        if time_range is None:
            time_range = timedelta(hours=1)
        
        cutoff_time = datetime.now() - time_range
        recent_metrics = [m for m in self.metrics if m.timestamp > cutoff_time]
        
        if not recent_metrics:
            return {"message": "No metrics available for the specified time range"}
        
        # Group metrics by name
        metric_groups = {}
        for metric in recent_metrics:
            if metric.name not in metric_groups:
                metric_groups[metric.name] = []
            metric_groups[metric.name].append(metric.value)
        
        # Calculate statistics
        summary = {}
        for name, values in metric_groups.items():
            if values:
                summary[name] = {
                    "count": len(values),
                    "min": min(values),
                    "max": max(values),
                    "avg": statistics.mean(values),
                    "median": statistics.median(values)
                }
                
                if len(values) > 1:
                    summary[name]["std_dev"] = statistics.stdev(values)
        
        return {
            "time_range_hours": time_range.total_seconds() / 3600,
            "total_metrics": len(recent_metrics),
            "unique_metrics": len(metric_groups),
            "metrics": summary
        }
    
    def get_system_health_score(self) -> Dict[str, Any]:
        """Calculate overall system health score"""
        
        if not self.system_metrics:
            return {"score": 0, "level": PerformanceLevel.CRITICAL.value, "message": "No system metrics available"}
        
        latest_metrics = self.system_metrics[-1]
        
        # Calculate component scores (0-100)
        cpu_score = max(0, 100 - latest_metrics.cpu_percent)
        memory_score = max(0, 100 - latest_metrics.memory_percent)
        disk_score = max(0, 100 - latest_metrics.disk_usage_percent)
        
        # Overall score (weighted average)
        overall_score = (cpu_score * 0.4 + memory_score * 0.4 + disk_score * 0.2)
        
        # Determine performance level
        if overall_score >= 90:
            level = PerformanceLevel.EXCELLENT
        elif overall_score >= 75:
            level = PerformanceLevel.GOOD
        elif overall_score >= 60:
            level = PerformanceLevel.FAIR
        elif overall_score >= 40:
            level = PerformanceLevel.POOR
        else:
            level = PerformanceLevel.CRITICAL
        
        return {
            "score": round(overall_score, 2),
            "level": level.value,
            "components": {
                "cpu": {"score": round(cpu_score, 2), "usage": latest_metrics.cpu_percent},
                "memory": {"score": round(memory_score, 2), "usage": latest_metrics.memory_percent},
                "disk": {"score": round(disk_score, 2), "usage": latest_metrics.disk_usage_percent}
            },
            "timestamp": latest_metrics.timestamp.isoformat(),
            "active_alerts": len(self.get_active_alerts())
        }
    
    def get_active_alerts(self) -> List[PerformanceAlert]:
        """Get currently active performance alerts"""
        return [alert for alert in self.alerts if not alert.resolved]
    
    async def stop_collection(self):
        """Stop metric collection"""
        if self._collection_task and not self._collection_task.done():
            self._collection_task.cancel()
        
        if self._system_collection_task and not self._system_collection_task.done():
            self._system_collection_task.cancel()
        
        self.logger.info("Performance collection stopped")

# Global performance collector instance
_global_performance_collector: Optional[PerformanceCollector] = None

def get_performance_collector() -> PerformanceCollector:
    """Get global performance collector instance"""
    global _global_performance_collector
    if _global_performance_collector is None:
        _global_performance_collector = PerformanceCollector()
    return _global_performance_collector

# Decorator for performance monitoring
def monitor_performance(metric_name: Optional[str] = None):
    """Decorator for monitoring function performance"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            collector = get_performance_collector()
            name = metric_name or f"{func.__module__}.{func.__name__}"
            
            start_time = time.time()
            
            try:
                result = await func(*args, **kwargs)
                execution_time = time.time() - start_time
                
                collector.record_metric(
                    f"{name}_execution_time",
                    execution_time,
                    MetricType.TIMER
                )
                
                collector.record_metric(
                    f"{name}_success_count",
                    1,
                    MetricType.COUNTER
                )
                
                return result
                
            except Exception as e:
                execution_time = time.time() - start_time
                
                collector.record_metric(
                    f"{name}_execution_time",
                    execution_time,
                    MetricType.TIMER
                )
                
                collector.record_metric(
                    f"{name}_error_count",
                    1,
                    MetricType.COUNTER
                )
                
                raise
        
        def sync_wrapper(*args, **kwargs):
            collector = get_performance_collector()
            name = metric_name or f"{func.__module__}.{func.__name__}"
            
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                execution_time = time.time() - start_time
                
                collector.record_metric(
                    f"{name}_execution_time",
                    execution_time,
                    MetricType.TIMER
                )
                
                collector.record_metric(
                    f"{name}_success_count",
                    1,
                    MetricType.COUNTER
                )
                
                return result
                
            except Exception as e:
                execution_time = time.time() - start_time
                
                collector.record_metric(
                    f"{name}_execution_time",
                    execution_time,
                    MetricType.TIMER
                )
                
                collector.record_metric(
                    f"{name}_error_count",
                    1,
                    MetricType.COUNTER
                )
                
                raise
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator