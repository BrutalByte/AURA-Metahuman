"""
Prometheus Metrics Collection for AURA
Provides comprehensive metrics collection for monitoring and observability
"""

import time
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import asyncio
import threading
from collections import defaultdict, Counter

from .structured_logging import get_structured_logger, CorrelationManager
from .performance_monitoring import get_performance_collector, MetricType

logger = get_structured_logger("prometheus_metrics", "monitoring")

class MetricType(Enum):
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"

@dataclass
class PrometheusMetric:
    """Prometheus metric definition"""
    name: str
    metric_type: MetricType
    description: str
    labels: List[str] = None
    buckets: List[float] = None  # For histograms
    quantiles: List[float] = None  # For summaries
    
    def __post_init__(self):
        if self.labels is None:
            self.labels = []
        if self.buckets is None and self.metric_type == MetricType.HISTOGRAM:
            self.buckets = [0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0]
        if self.quantiles is None and self.metric_type == MetricType.SUMMARY:
            self.quantiles = [0.5, 0.9, 0.95, 0.99]

class PrometheusRegistry:
    """Registry for Prometheus metrics"""
    
    def __init__(self):
        self.metrics: Dict[str, PrometheusMetric] = {}
        self.values: Dict[str, Dict[tuple, float]] = defaultdict(lambda: defaultdict(float))
        self.histograms: Dict[str, Dict[tuple, Dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
        self.summaries: Dict[str, Dict[tuple, List[float]]] = defaultdict(lambda: defaultdict(list))
        self.lock = threading.RLock()
        self.logger = get_structured_logger("prometheus_registry", "monitoring")
    
    def register_metric(self, metric: PrometheusMetric):
        """Register a new metric"""
        with self.lock:
            if metric.name in self.metrics:
                raise ValueError(f"Metric {metric.name} already registered")
            
            self.metrics[metric.name] = metric
            self.logger.info("Metric registered", 
                           name=metric.name, 
                           type=metric.metric_type.value)
    
    def counter_inc(self, name: str, labels: Dict[str, str] = None, value: float = 1.0):
        """Increment a counter metric"""
        self._validate_metric(name, MetricType.COUNTER)
        label_tuple = self._labels_to_tuple(name, labels)
        
        with self.lock:
            self.values[name][label_tuple] += value
    
    def gauge_set(self, name: str, labels: Dict[str, str] = None, value: float = 0.0):
        """Set a gauge metric value"""
        self._validate_metric(name, MetricType.GAUGE)
        label_tuple = self._labels_to_tuple(name, labels)
        
        with self.lock:
            self.values[name][label_tuple] = value
    
    def gauge_inc(self, name: str, labels: Dict[str, str] = None, value: float = 1.0):
        """Increment a gauge metric"""
        self._validate_metric(name, MetricType.GAUGE)
        label_tuple = self._labels_to_tuple(name, labels)
        
        with self.lock:
            self.values[name][label_tuple] += value
    
    def gauge_dec(self, name: str, labels: Dict[str, str] = None, value: float = 1.0):
        """Decrement a gauge metric"""
        self._validate_metric(name, MetricType.GAUGE)
        label_tuple = self._labels_to_tuple(name, labels)
        
        with self.lock:
            self.values[name][label_tuple] -= value
    
    def histogram_observe(self, name: str, labels: Dict[str, str] = None, value: float = 0.0):
        """Observe a value for a histogram metric"""
        self._validate_metric(name, MetricType.HISTOGRAM)
        label_tuple = self._labels_to_tuple(name, labels)
        metric = self.metrics[name]
        
        with self.lock:
            histogram = self.histograms[name][label_tuple]
            
            # Increment count
            histogram['count'] += 1
            
            # Add to sum
            histogram['sum'] += value
            
            # Update buckets
            for bucket in metric.buckets:
                if value <= bucket:
                    histogram[f'bucket_{bucket}'] += 1
            
            # Add infinity bucket
            histogram['bucket_inf'] += 1
    
    def summary_observe(self, name: str, labels: Dict[str, str] = None, value: float = 0.0):
        """Observe a value for a summary metric"""
        self._validate_metric(name, MetricType.SUMMARY)
        label_tuple = self._labels_to_tuple(name, labels)
        
        with self.lock:
            self.summaries[name][label_tuple].append(value)
            
            # Keep only recent values (last 1000)
            if len(self.summaries[name][label_tuple]) > 1000:
                self.summaries[name][label_tuple] = self.summaries[name][label_tuple][-1000:]
    
    def _validate_metric(self, name: str, expected_type: MetricType):
        """Validate metric exists and has correct type"""
        if name not in self.metrics:
            raise ValueError(f"Metric {name} not registered")
        
        if self.metrics[name].metric_type != expected_type:
            raise ValueError(f"Metric {name} is not of type {expected_type.value}")
    
    def _labels_to_tuple(self, name: str, labels: Dict[str, str] = None) -> tuple:
        """Convert labels dict to sorted tuple for consistent hashing"""
        if labels is None:
            labels = {}
        
        metric = self.metrics[name]
        
        # Validate all required labels are present
        for required_label in metric.labels:
            if required_label not in labels:
                raise ValueError(f"Required label {required_label} missing for metric {name}")
        
        # Create sorted tuple of label values
        return tuple(labels.get(label, "") for label in sorted(metric.labels))
    
    def generate_prometheus_format(self) -> str:
        """Generate metrics in Prometheus exposition format"""
        lines = []
        
        with self.lock:
            for name, metric in self.metrics.items():
                # Add help and type comments
                lines.append(f"# HELP {name} {metric.description}")
                lines.append(f"# TYPE {name} {metric.metric_type.value}")
                
                if metric.metric_type in [MetricType.COUNTER, MetricType.GAUGE]:
                    # Simple metrics
                    for label_tuple, value in self.values[name].items():
                        label_str = self._format_labels(metric.labels, label_tuple)
                        lines.append(f"{name}{label_str} {value}")
                
                elif metric.metric_type == MetricType.HISTOGRAM:
                    # Histogram metrics
                    for label_tuple, histogram in self.histograms[name].items():
                        label_str = self._format_labels(metric.labels, label_tuple)
                        
                        # Buckets
                        for bucket in metric.buckets:
                            bucket_count = histogram.get(f'bucket_{bucket}', 0)
                            bucket_label = self._add_bucket_label(label_str, bucket)
                            lines.append(f"{name}_bucket{bucket_label} {bucket_count}")
                        
                        # Infinity bucket
                        inf_count = histogram.get('bucket_inf', 0)
                        inf_label = self._add_bucket_label(label_str, '+Inf')
                        lines.append(f"{name}_bucket{inf_label} {inf_count}")
                        
                        # Count and sum
                        lines.append(f"{name}_count{label_str} {histogram.get('count', 0)}")
                        lines.append(f"{name}_sum{label_str} {histogram.get('sum', 0)}")
                
                elif metric.metric_type == MetricType.SUMMARY:
                    # Summary metrics
                    for label_tuple, values in self.summaries[name].items():
                        if not values:
                            continue
                        
                        label_str = self._format_labels(metric.labels, label_tuple)
                        
                        # Calculate quantiles
                        sorted_values = sorted(values)
                        count = len(sorted_values)
                        total = sum(sorted_values)
                        
                        for quantile in metric.quantiles:
                            index = int(quantile * (count - 1))
                            quantile_value = sorted_values[index] if sorted_values else 0
                            quantile_label = self._add_quantile_label(label_str, quantile)
                            lines.append(f"{name}{quantile_label} {quantile_value}")
                        
                        # Count and sum
                        lines.append(f"{name}_count{label_str} {count}")
                        lines.append(f"{name}_sum{label_str} {total}")
                
                lines.append("")  # Empty line between metrics
        
        return "\n".join(lines)
    
    def _format_labels(self, label_names: List[str], label_values: tuple) -> str:
        """Format labels for Prometheus output"""
        if not label_names or not label_values:
            return ""
        
        label_pairs = []
        for name, value in zip(label_names, label_values):
            if value:  # Only include non-empty values
                escaped_value = value.replace('\\', '\\\\').replace('"', '\\"')
                label_pairs.append(f'{name}="{escaped_value}"')
        
        if label_pairs:
            return "{" + ",".join(label_pairs) + "}"
        return ""
    
    def _add_bucket_label(self, existing_labels: str, bucket: str) -> str:
        """Add bucket label to existing labels"""
        if existing_labels and existing_labels != "{}":
            # Remove closing brace and add bucket label
            return existing_labels[:-1] + f',le="{bucket}"' + "}"
        else:
            return f'{{le="{bucket}"}}'
    
    def _add_quantile_label(self, existing_labels: str, quantile: float) -> str:
        """Add quantile label to existing labels"""
        if existing_labels and existing_labels != "{}":
            # Remove closing brace and add quantile label
            return existing_labels[:-1] + f',quantile="{quantile}"' + "}"
        else:
            return f'{{quantile="{quantile}"}}'

class AURAMetrics:
    """AURA-specific Prometheus metrics"""
    
    def __init__(self, registry: PrometheusRegistry):
        self.registry = registry
        self.logger = get_structured_logger("aura_metrics", "monitoring")
        
        # Register AURA-specific metrics
        self._register_aura_metrics()
    
    def _register_aura_metrics(self):
        """Register all AURA-specific metrics"""
        
        # HTTP request metrics
        self.registry.register_metric(PrometheusMetric(
            name="aura_http_requests_total",
            metric_type=MetricType.COUNTER,
            description="Total number of HTTP requests",
            labels=["method", "endpoint", "status_code", "service"]
        ))
        
        self.registry.register_metric(PrometheusMetric(
            name="aura_http_request_duration_seconds",
            metric_type=MetricType.HISTOGRAM,
            description="HTTP request duration in seconds",
            labels=["method", "endpoint", "service"]
        ))
        
        # Service health metrics
        self.registry.register_metric(PrometheusMetric(
            name="aura_service_health_status",
            metric_type=MetricType.GAUGE,
            description="Service health status (1=healthy, 0=unhealthy)",
            labels=["service"]
        ))
        
        self.registry.register_metric(PrometheusMetric(
            name="aura_service_response_time_seconds",
            metric_type=MetricType.GAUGE,
            description="Service response time in seconds",
            labels=["service"]
        ))
        
        # LLM-specific metrics
        self.registry.register_metric(PrometheusMetric(
            name="aura_llm_tokens_processed_total",
            metric_type=MetricType.COUNTER,
            description="Total number of tokens processed by LLM",
            labels=["model", "operation"]
        ))
        
        self.registry.register_metric(PrometheusMetric(
            name="aura_llm_inference_duration_seconds",
            metric_type=MetricType.HISTOGRAM,
            description="LLM inference duration in seconds",
            labels=["model", "operation"]
        ))
        
        # Memory service metrics
        self.registry.register_metric(PrometheusMetric(
            name="aura_memory_embeddings_total",
            metric_type=MetricType.COUNTER,
            description="Total number of embeddings stored",
            labels=["collection"]
        ))
        
        self.registry.register_metric(PrometheusMetric(
            name="aura_memory_search_duration_seconds",
            metric_type=MetricType.HISTOGRAM,
            description="Memory search duration in seconds",
            labels=["collection", "search_type"]
        ))
        
        # Cache metrics
        self.registry.register_metric(PrometheusMetric(
            name="aura_cache_operations_total",
            metric_type=MetricType.COUNTER,
            description="Total number of cache operations",
            labels=["cache_id", "operation", "result"]
        ))
        
        self.registry.register_metric(PrometheusMetric(
            name="aura_cache_hit_rate",
            metric_type=MetricType.GAUGE,
            description="Cache hit rate",
            labels=["cache_id", "level"]
        ))
        
        # Connection pool metrics
        self.registry.register_metric(PrometheusMetric(
            name="aura_connection_pool_active",
            metric_type=MetricType.GAUGE,
            description="Number of active connections in pool",
            labels=["pool_id", "target"]
        ))
        
        self.registry.register_metric(PrometheusMetric(
            name="aura_connection_pool_idle",
            metric_type=MetricType.GAUGE,
            description="Number of idle connections in pool",
            labels=["pool_id", "target"]
        ))
        
        # System resource metrics
        self.registry.register_metric(PrometheusMetric(
            name="aura_system_cpu_usage_percent",
            metric_type=MetricType.GAUGE,
            description="System CPU usage percentage"
        ))
        
        self.registry.register_metric(PrometheusMetric(
            name="aura_system_memory_usage_percent",
            metric_type=MetricType.GAUGE,
            description="System memory usage percentage"
        ))
        
        self.registry.register_metric(PrometheusMetric(
            name="aura_system_disk_usage_percent",
            metric_type=MetricType.GAUGE,
            description="System disk usage percentage"
        ))
        
        self.logger.info("AURA metrics registered")
    
    # Convenience methods for common metrics
    def record_http_request(self, method: str, endpoint: str, status_code: int, 
                          service: str, duration: float):
        """Record HTTP request metrics"""
        labels = {
            "method": method,
            "endpoint": endpoint,
            "status_code": str(status_code),
            "service": service
        }
        
        self.registry.counter_inc("aura_http_requests_total", labels)
        self.registry.histogram_observe("aura_http_request_duration_seconds", 
                                      {"method": method, "endpoint": endpoint, "service": service}, 
                                      duration)
    
    def update_service_health(self, service: str, is_healthy: bool, response_time: float):
        """Update service health metrics"""
        self.registry.gauge_set("aura_service_health_status", 
                              {"service": service}, 
                              1.0 if is_healthy else 0.0)
        self.registry.gauge_set("aura_service_response_time_seconds", 
                              {"service": service}, 
                              response_time)
    
    def record_llm_inference(self, model: str, operation: str, tokens: int, duration: float):
        """Record LLM inference metrics"""
        self.registry.counter_inc("aura_llm_tokens_processed_total", 
                                {"model": model, "operation": operation}, 
                                tokens)
        self.registry.histogram_observe("aura_llm_inference_duration_seconds", 
                                      {"model": model, "operation": operation}, 
                                      duration)
    
    def record_cache_operation(self, cache_id: str, operation: str, result: str):
        """Record cache operation metrics"""
        self.registry.counter_inc("aura_cache_operations_total", 
                                {"cache_id": cache_id, "operation": operation, "result": result})
    
    def update_cache_hit_rate(self, cache_id: str, level: str, hit_rate: float):
        """Update cache hit rate metrics"""
        self.registry.gauge_set("aura_cache_hit_rate", 
                              {"cache_id": cache_id, "level": level}, 
                              hit_rate)
    
    def update_connection_pool_stats(self, pool_id: str, target: str, 
                                   active_connections: int, idle_connections: int):
        """Update connection pool metrics"""
        labels = {"pool_id": pool_id, "target": target}
        self.registry.gauge_set("aura_connection_pool_active", labels, active_connections)
        self.registry.gauge_set("aura_connection_pool_idle", labels, idle_connections)
    
    def update_system_metrics(self, cpu_percent: float, memory_percent: float, disk_percent: float):
        """Update system resource metrics"""
        self.registry.gauge_set("aura_system_cpu_usage_percent", {}, cpu_percent)
        self.registry.gauge_set("aura_system_memory_usage_percent", {}, memory_percent)
        self.registry.gauge_set("aura_system_disk_usage_percent", {}, disk_percent)

class MetricsCollector:
    """Automatic metrics collection from AURA components"""
    
    def __init__(self, registry: PrometheusRegistry, aura_metrics: AURAMetrics):
        self.registry = registry
        self.aura_metrics = aura_metrics
        self.logger = get_structured_logger("metrics_collector", "monitoring")
        self.performance_collector = get_performance_collector()
        self._collection_task: Optional[asyncio.Task] = None
        self._running = False
    
    async def start_collection(self, interval: float = 30.0):
        """Start automatic metrics collection"""
        if self._running:
            return
        
        self._running = True
        self._collection_task = asyncio.create_task(self._collection_loop(interval))
        self.logger.info("Metrics collection started", interval=interval)
    
    async def stop_collection(self):
        """Stop automatic metrics collection"""
        self._running = False
        
        if self._collection_task and not self._collection_task.done():
            self._collection_task.cancel()
            try:
                await self._collection_task
            except asyncio.CancelledError:
                pass
        
        self.logger.info("Metrics collection stopped")
    
    async def _collection_loop(self, interval: float):
        """Main collection loop"""
        while self._running:
            try:
                await self._collect_all_metrics()
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Metrics collection error", error=str(e))
                await asyncio.sleep(interval)
    
    async def _collect_all_metrics(self):
        """Collect metrics from all sources"""
        try:
            # Collect system metrics
            await self._collect_system_metrics()
            
            # Collect cache metrics
            await self._collect_cache_metrics()
            
            # Collect connection pool metrics
            await self._collect_connection_metrics()
            
        except Exception as e:
            self.logger.error("Error collecting metrics", error=str(e))
    
    async def _collect_system_metrics(self):
        """Collect system resource metrics"""
        try:
            import psutil
            
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            self.aura_metrics.update_system_metrics(
                cpu_percent=cpu_percent,
                memory_percent=memory.percent,
                disk_percent=disk.percent
            )
            
        except Exception as e:
            self.logger.error("System metrics collection failed", error=str(e))
    
    async def _collect_cache_metrics(self):
        """Collect cache metrics"""
        try:
            from .caching_system import get_cache_manager
            
            cache_manager = get_cache_manager()
            all_metrics = await cache_manager.get_all_metrics()
            
            for cache_id, level_metrics in all_metrics.items():
                for level, metrics in level_metrics.items():
                    self.aura_metrics.update_cache_hit_rate(
                        cache_id=cache_id,
                        level=level.value,
                        hit_rate=metrics.hit_rate
                    )
                    
        except Exception as e:
            self.logger.error("Cache metrics collection failed", error=str(e))
    
    async def _collect_connection_metrics(self):
        """Collect connection pool metrics"""
        try:
            from .connection_management import get_connection_manager
            
            connection_manager = get_connection_manager()
            all_stats = connection_manager.get_all_statistics()
            
            for pool_id, pool_stats in all_stats["pools"].items():
                self.aura_metrics.update_connection_pool_stats(
                    pool_id=pool_id,
                    target=pool_stats["target"],
                    active_connections=pool_stats["active_connections"],
                    idle_connections=pool_stats["idle_connections"]
                )
                
        except Exception as e:
            self.logger.error("Connection metrics collection failed", error=str(e))

# Global instances
_global_registry: Optional[PrometheusRegistry] = None
_global_aura_metrics: Optional[AURAMetrics] = None
_global_collector: Optional[MetricsCollector] = None

def get_prometheus_registry() -> PrometheusRegistry:
    """Get global Prometheus registry"""
    global _global_registry
    if _global_registry is None:
        _global_registry = PrometheusRegistry()
    return _global_registry

def get_aura_metrics() -> AURAMetrics:
    """Get global AURA metrics instance"""
    global _global_aura_metrics
    if _global_aura_metrics is None:
        registry = get_prometheus_registry()
        _global_aura_metrics = AURAMetrics(registry)
    return _global_aura_metrics

def get_metrics_collector() -> MetricsCollector:
    """Get global metrics collector"""
    global _global_collector
    if _global_collector is None:
        registry = get_prometheus_registry()
        aura_metrics = get_aura_metrics()
        _global_collector = MetricsCollector(registry, aura_metrics)
    return _global_collector

# Decorator for automatic HTTP request metrics
def track_http_request(service: str):
    """Decorator to automatically track HTTP request metrics"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            method = kwargs.get('method', 'GET')
            endpoint = kwargs.get('endpoint', 'unknown')
            
            try:
                result = await func(*args, **kwargs)
                status_code = getattr(result, 'status_code', 200)
                duration = time.time() - start_time
                
                aura_metrics = get_aura_metrics()
                aura_metrics.record_http_request(method, endpoint, status_code, service, duration)
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                aura_metrics = get_aura_metrics()
                aura_metrics.record_http_request(method, endpoint, 500, service, duration)
                raise
        
        return wrapper
    return decorator