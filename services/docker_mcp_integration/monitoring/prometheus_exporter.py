"""Prometheus metrics exporter for Docker MCP Integration Service."""

import time
from typing import Dict, Any, Optional
from prometheus_client import Counter, Gauge, Histogram, CollectorRegistry, generate_latest
import structlog

from core.health_monitor import HealthMonitor, HealthStatus, AlertSeverity
from core.performance_monitor import PerformanceMonitor

logger = structlog.get_logger(__name__)


class PrometheusExporter:
    """Exports health and performance metrics to Prometheus."""
    
    def __init__(self, 
                 health_monitor: Optional[HealthMonitor] = None,
                 performance_monitor: Optional[PerformanceMonitor] = None,
                 service_name: str = "docker-mcp-integration"):
        self.health_monitor = health_monitor
        self.performance_monitor = performance_monitor
        self.service_name = service_name
        
        # Create custom registry
        self.registry = CollectorRegistry()
        
        # Initialize metrics
        self._init_metrics()
        
        logger.info("Prometheus exporter initialized", service=service_name)
    
    def _init_metrics(self):
        """Initialize Prometheus metrics."""
        
        # Health metrics
        self.health_status = Gauge(
            'docker_mcp_health_status',
            'Overall health status (0=unhealthy, 1=degraded, 2=healthy)',
            ['service'],
            registry=self.registry
        )
        
        self.component_health_status = Gauge(
            'docker_mcp_component_health_status',
            'Component health status (0=unhealthy, 1=degraded, 2=healthy)',
            ['component', 'service'],
            registry=self.registry
        )
        
        self.active_alerts_total = Gauge(
            'docker_mcp_active_alerts_total',
            'Number of active health alerts',
            ['service'],
            registry=self.registry
        )
        
        self.alert_total = Counter(
            'docker_mcp_alerts_total',
            'Total number of alerts triggered',
            ['service', 'severity', 'component'],
            registry=self.registry
        )
        
        # Performance metrics
        self.requests_total = Counter(
            'docker_mcp_requests_total',
            'Total number of requests processed',
            ['service', 'endpoint'],
            registry=self.registry
        )
        
        self.requests_successful_total = Counter(
            'docker_mcp_requests_successful_total',
            'Total number of successful requests',
            ['service', 'endpoint'],
            registry=self.registry
        )
        
        self.requests_failed_total = Counter(
            'docker_mcp_requests_failed_total',
            'Total number of failed requests',
            ['service', 'endpoint'],
            registry=self.registry
        )
        
        self.request_latency_seconds = Histogram(
            'docker_mcp_request_latency_seconds',
            'Request latency in seconds',
            ['service', 'endpoint'],
            buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0],
            registry=self.registry
        )
        
        # Docker operation metrics
        self.docker_operations_total = Counter(
            'docker_mcp_docker_operations_total',
            'Total number of Docker operations',
            ['service', 'operation'],
            registry=self.registry
        )
        
        self.docker_operations_successful_total = Counter(
            'docker_mcp_docker_operations_successful_total',
            'Total number of successful Docker operations',
            ['service', 'operation'],
            registry=self.registry
        )
        
        self.docker_operations_failed_total = Counter(
            'docker_mcp_docker_operations_failed_total',
            'Total number of failed Docker operations',
            ['service', 'operation'],
            registry=self.registry
        )
        
        # MCP metrics
        self.mcp_requests_total = Counter(
            'docker_mcp_mcp_requests_total',
            'Total number of MCP requests',
            ['service', 'server', 'method'],
            registry=self.registry
        )
        
        self.mcp_requests_successful_total = Counter(
            'docker_mcp_mcp_requests_successful_total',
            'Total number of successful MCP requests',
            ['service', 'server', 'method'],
            registry=self.registry
        )
        
        self.mcp_requests_failed_total = Counter(
            'docker_mcp_mcp_requests_failed_total',
            'Total number of failed MCP requests',
            ['service', 'server', 'method'],
            registry=self.registry
        )
        
        self.mcp_request_latency_seconds = Histogram(
            'docker_mcp_mcp_request_latency_seconds',
            'MCP request latency in seconds',
            ['service', 'server', 'method'],
            buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0],
            registry=self.registry
        )
        
        # Cache metrics
        self.cache_hit_rate = Gauge(
            'docker_mcp_cache_hit_rate',
            'Cache hit rate percentage',
            ['service'],
            registry=self.registry
        )
        
        self.cache_operations_total = Counter(
            'docker_mcp_cache_operations_total',
            'Total number of cache operations',
            ['service', 'operation'],
            registry=self.registry
        )
        
        # Resource metrics
        self.cpu_usage_percent = Gauge(
            'docker_mcp_cpu_usage_percent',
            'CPU usage percentage',
            ['service'],
            registry=self.registry
        )
        
        self.memory_usage_percent = Gauge(
            'docker_mcp_memory_usage_percent',
            'Memory usage percentage',
            ['service'],
            registry=self.registry
        )
        
        self.memory_usage_bytes = Gauge(
            'docker_mcp_memory_usage_bytes',
            'Memory usage in bytes',
            ['service'],
            registry=self.registry
        )
        
        # Service metrics
        self.uptime_seconds = Gauge(
            'docker_mcp_uptime_seconds',
            'Service uptime in seconds',
            ['service'],
            registry=self.registry
        )
        
        self.component_response_time_seconds = Gauge(
            'docker_mcp_component_response_time_seconds',
            'Component response time in seconds',
            ['service', 'component'],
            registry=self.registry
        )
        
        # MCP server health metrics
        self.mcp_server_health_status = Gauge(
            'docker_mcp_server_health_status',
            'MCP server health status (0=unhealthy, 1=degraded, 2=healthy)',
            ['service', 'server'],
            registry=self.registry
        )
        
        self.mcp_server_availability_percent = Gauge(
            'docker_mcp_server_availability_percent',
            'MCP server availability percentage',
            ['service', 'server'],
            registry=self.registry
        )
        
        self.mcp_server_consecutive_failures = Gauge(
            'docker_mcp_server_consecutive_failures',
            'Number of consecutive failures for MCP server',
            ['service', 'server'],
            registry=self.registry
        )
    
    def update_metrics(self):
        """Update all metrics with current values."""
        try:
            self._update_health_metrics()
            self._update_performance_metrics()
            self._update_mcp_metrics()
            
        except Exception as e:
            logger.error("Error updating Prometheus metrics", error=str(e))
    
    def _update_health_metrics(self):
        """Update health-related metrics."""
        if not self.health_monitor:
            return
        
        try:
            system_health = self.health_monitor.get_system_health()
            
            # Overall health status
            health_value = self._health_status_to_value(system_health.overall_status)
            self.health_status.labels(service=self.service_name).set(health_value)
            
            # Component health status
            for component_name, component_health in system_health.components.items():
                component_value = self._health_status_to_value(component_health.status)
                self.component_health_status.labels(
                    component=component_name,
                    service=self.service_name
                ).set(component_value)
                
                # Component response time
                if component_health.response_time_ms:
                    self.component_response_time_seconds.labels(
                        service=self.service_name,
                        component=component_name
                    ).set(component_health.response_time_ms / 1000.0)
            
            # Active alerts
            self.active_alerts_total.labels(service=self.service_name).set(len(system_health.alerts))
            
            # Service uptime
            self.uptime_seconds.labels(service=self.service_name).set(system_health.uptime_seconds)
            
        except Exception as e:
            logger.error("Error updating health metrics", error=str(e))
    
    def _update_performance_metrics(self):
        """Update performance-related metrics."""
        if not self.performance_monitor:
            return
        
        try:
            performance_summary = self.performance_monitor.get_performance_summary()
            
            # Request metrics
            request_metrics = performance_summary['request_metrics']
            self.requests_total.labels(
                service=self.service_name,
                endpoint='all'
            )._value._value = request_metrics['total_requests']
            
            self.requests_successful_total.labels(
                service=self.service_name,
                endpoint='all'
            )._value._value = request_metrics['successful_requests']
            
            self.requests_failed_total.labels(
                service=self.service_name,
                endpoint='all'
            )._value._value = request_metrics['failed_requests']
            
            # Docker operation metrics
            docker_metrics = performance_summary['docker_metrics']
            self.docker_operations_total.labels(
                service=self.service_name,
                operation='all'
            )._value._value = docker_metrics['total_operations']
            
            self.docker_operations_successful_total.labels(
                service=self.service_name,
                operation='all'
            )._value._value = docker_metrics['successful_operations']
            
            self.docker_operations_failed_total.labels(
                service=self.service_name,
                operation='all'
            )._value._value = docker_metrics['failed_operations']
            
            # MCP metrics
            mcp_metrics = performance_summary['mcp_metrics']
            self.mcp_requests_total.labels(
                service=self.service_name,
                server='all',
                method='all'
            )._value._value = mcp_metrics['total_requests']
            
            self.mcp_requests_successful_total.labels(
                service=self.service_name,
                server='all',
                method='all'
            )._value._value = mcp_metrics['successful_requests']
            
            self.mcp_requests_failed_total.labels(
                service=self.service_name,
                server='all',
                method='all'
            )._value._value = mcp_metrics['failed_requests']
            
            # Cache metrics
            cache_metrics = performance_summary['cache_metrics']
            self.cache_hit_rate.labels(service=self.service_name).set(
                cache_metrics['hit_rate_percent']
            )
            
            # Resource metrics
            resource_metrics = performance_summary['resource_metrics']
            self.cpu_usage_percent.labels(service=self.service_name).set(
                resource_metrics['cpu_usage_percent']
            )
            
            self.memory_usage_bytes.labels(service=self.service_name).set(
                resource_metrics['memory_usage_mb'] * 1024 * 1024
            )
            
            # Calculate memory usage percentage (assuming 16GB total for now)
            memory_percent = (resource_metrics['memory_usage_mb'] / (16 * 1024)) * 100
            self.memory_usage_percent.labels(service=self.service_name).set(memory_percent)
            
        except Exception as e:
            logger.error("Error updating performance metrics", error=str(e))
    
    def _update_mcp_metrics(self):
        """Update MCP server-specific metrics."""
        if not self.health_monitor or not self.health_monitor.mcp_health_monitor:
            return
        
        try:
            all_server_health = self.health_monitor.mcp_health_monitor.get_all_server_health()
            
            for server_name, server_health in all_server_health.items():
                # Server health status
                health_value = self._mcp_health_status_to_value(server_health.overall_status)
                self.mcp_server_health_status.labels(
                    service=self.service_name,
                    server=server_name
                ).set(health_value)
                
                # Server availability
                self.mcp_server_availability_percent.labels(
                    service=self.service_name,
                    server=server_name
                ).set(server_health.availability_percentage)
                
                # Consecutive failures
                self.mcp_server_consecutive_failures.labels(
                    service=self.service_name,
                    server=server_name
                ).set(server_health.consecutive_failures)
                
        except Exception as e:
            logger.error("Error updating MCP metrics", error=str(e))
    
    def _health_status_to_value(self, status: HealthStatus) -> float:
        """Convert health status to numeric value."""
        status_map = {
            HealthStatus.UNHEALTHY: 0.0,
            HealthStatus.DEGRADED: 1.0,
            HealthStatus.HEALTHY: 2.0,
            HealthStatus.UNKNOWN: -1.0
        }
        return status_map.get(status, -1.0)
    
    def _mcp_health_status_to_value(self, status) -> float:
        """Convert MCP health status to numeric value."""
        # Import here to avoid circular imports
        from core.mcp_health import MCPHealthStatus
        
        status_map = {
            MCPHealthStatus.UNHEALTHY: 0.0,
            MCPHealthStatus.DEGRADED: 1.0,
            MCPHealthStatus.HEALTHY: 2.0,
            MCPHealthStatus.UNKNOWN: -1.0
        }
        return status_map.get(status, -1.0)
    
    def record_alert(self, alert):
        """Record an alert in metrics."""
        try:
            self.alert_total.labels(
                service=self.service_name,
                severity=alert.severity.value,
                component=alert.component
            ).inc()
            
        except Exception as e:
            logger.error("Error recording alert metric", error=str(e))
    
    def record_request(self, endpoint: str, success: bool, latency_seconds: float):
        """Record a request in metrics."""
        try:
            self.requests_total.labels(
                service=self.service_name,
                endpoint=endpoint
            ).inc()
            
            if success:
                self.requests_successful_total.labels(
                    service=self.service_name,
                    endpoint=endpoint
                ).inc()
            else:
                self.requests_failed_total.labels(
                    service=self.service_name,
                    endpoint=endpoint
                ).inc()
            
            self.request_latency_seconds.labels(
                service=self.service_name,
                endpoint=endpoint
            ).observe(latency_seconds)
            
        except Exception as e:
            logger.error("Error recording request metric", error=str(e))
    
    def record_docker_operation(self, operation: str, success: bool):
        """Record a Docker operation in metrics."""
        try:
            self.docker_operations_total.labels(
                service=self.service_name,
                operation=operation
            ).inc()
            
            if success:
                self.docker_operations_successful_total.labels(
                    service=self.service_name,
                    operation=operation
                ).inc()
            else:
                self.docker_operations_failed_total.labels(
                    service=self.service_name,
                    operation=operation
                ).inc()
                
        except Exception as e:
            logger.error("Error recording Docker operation metric", error=str(e))
    
    def record_mcp_request(self, server: str, method: str, success: bool, latency_seconds: float):
        """Record an MCP request in metrics."""
        try:
            self.mcp_requests_total.labels(
                service=self.service_name,
                server=server,
                method=method
            ).inc()
            
            if success:
                self.mcp_requests_successful_total.labels(
                    service=self.service_name,
                    server=server,
                    method=method
                ).inc()
            else:
                self.mcp_requests_failed_total.labels(
                    service=self.service_name,
                    server=server,
                    method=method
                ).inc()
            
            self.mcp_request_latency_seconds.labels(
                service=self.service_name,
                server=server,
                method=method
            ).observe(latency_seconds)
            
        except Exception as e:
            logger.error("Error recording MCP request metric", error=str(e))
    
    def record_cache_operation(self, operation: str):
        """Record a cache operation in metrics."""
        try:
            self.cache_operations_total.labels(
                service=self.service_name,
                operation=operation
            ).inc()
            
        except Exception as e:
            logger.error("Error recording cache operation metric", error=str(e))
    
    def get_metrics(self) -> str:
        """Get metrics in Prometheus format."""
        try:
            # Update metrics before generating output
            self.update_metrics()
            
            # Generate Prometheus format
            return generate_latest(self.registry).decode('utf-8')
            
        except Exception as e:
            logger.error("Error generating Prometheus metrics", error=str(e))
            return ""
    
    def get_metrics_dict(self) -> Dict[str, Any]:
        """Get metrics as dictionary."""
        try:
            self.update_metrics()
            
            metrics_dict = {}
            
            # Collect all metric families
            for metric_family in self.registry.collect():
                for sample in metric_family.samples:
                    metrics_dict[sample.name] = {
                        'value': sample.value,
                        'labels': sample.labels,
                        'timestamp': time.time()
                    }
            
            return metrics_dict
            
        except Exception as e:
            logger.error("Error generating metrics dictionary", error=str(e))
            return {}