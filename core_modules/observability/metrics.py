"""
Advanced Metrics Collection and Management
Provides comprehensive metrics capabilities for the AURA dependency management system
"""

import time
import logging
from typing import Dict, Any, Optional, List, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
from contextlib import contextmanager
from collections import defaultdict, deque
import threading
from concurrent.futures import ThreadPoolExecutor

from opentelemetry import metrics
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from prometheus_client import CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST

logger = logging.getLogger(__name__)

class MetricType(Enum):
    """Types of metrics"""
    COUNTER = "counter"
    HISTOGRAM = "histogram"
    GAUGE = "gauge"
    UP_DOWN_COUNTER = "up_down_counter"

@dataclass
class MetricDefinition:
    """Definition of a metric"""
    name: str
    description: str
    unit: str
    metric_type: MetricType
    labels: List[str] = field(default_factory=list)

class MetricsConfig:
    """Configuration for metrics collection"""
    def __init__(self):
        self.service_name = "aura-dependency-manager"
        self.service_version = "1.0.0"
        self.environment = "production"
        self.prometheus_port = 8000
        self.otlp_endpoint = "http://localhost:4317"
        self.export_interval = 30  # seconds
        self.enable_prometheus = True
        self.enable_otlp = True
        self.custom_registry = None

class MetricsManager:
    """Manages metrics collection and export"""
    
    def __init__(self, config: Optional[MetricsConfig] = None):
        self.config = config or MetricsConfig()
        self.meter_provider: Optional[MeterProvider] = None
        self.meter: Optional[metrics.Meter] = None
        self.registry = self.config.custom_registry or CollectorRegistry()
        self._instruments: Dict[str, Any] = {}
        self._initialized = False
        
        # Business metrics storage
        self._business_metrics: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
        self._metric_lock = threading.Lock()
        
    def initialize(self) -> None:
        """Initialize the metrics system"""
        if self._initialized:
            return
            
        try:
            # Create resource
            resource = Resource.create({
                "service.name": self.config.service_name,
                "service.version": self.config.service_version,
                "deployment.environment": self.config.environment,
            })
            
            # Setup metric readers
            readers = []
            
            if self.config.enable_prometheus:
                prometheus_reader = PrometheusMetricReader(registry=self.registry)
                readers.append(prometheus_reader)
            
            if self.config.enable_otlp:
                otlp_exporter = OTLPMetricExporter(
                    endpoint=self.config.otlp_endpoint,
                    insecure=True
                )
                otlp_reader = PeriodicExportingMetricReader(
                    exporter=otlp_exporter,
                    export_interval_millis=self.config.export_interval * 1000
                )
                readers.append(otlp_reader)
            
            # Create meter provider
            self.meter_provider = MeterProvider(
                resource=resource,
                metric_readers=readers
            )
            metrics.set_meter_provider(self.meter_provider)
            
            # Get meter
            self.meter = metrics.get_meter(
                __name__,
                version=self.config.service_version
            )
            
            # Initialize standard metrics
            self._initialize_standard_metrics()
            
            self._initialized = True
            logger.info("Metrics system initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize metrics: {e}")
            raise
    
    def _initialize_standard_metrics(self) -> None:
        """Initialize standard application metrics"""
        if not self.meter:
            return
        
        # Standard dependency management metrics
        standard_metrics = [
            MetricDefinition(
                name="dependency_operations_total",
                description="Total number of dependency operations",
                unit="1",
                metric_type=MetricType.COUNTER,
                labels=["operation", "service", "status"]
            ),
            MetricDefinition(
                name="dependency_operation_duration",
                description="Duration of dependency operations",
                unit="s",
                metric_type=MetricType.HISTOGRAM,
                labels=["operation", "service"]
            ),
            MetricDefinition(
                name="active_dependencies",
                description="Number of active dependencies",
                unit="1",
                metric_type=MetricType.GAUGE,
                labels=["service"]
            ),
            MetricDefinition(
                name="prediction_requests_total",
                description="Total number of prediction requests",
                unit="1",
                metric_type=MetricType.COUNTER,
                labels=["service", "prediction_type", "status"]
            ),
            MetricDefinition(
                name="prediction_accuracy",
                description="Accuracy of predictions",
                unit="1",
                metric_type=MetricType.HISTOGRAM,
                labels=["service", "prediction_type"]
            ),
            MetricDefinition(
                name="simulation_executions_total",
                description="Total number of simulation executions",
                unit="1",
                metric_type=MetricType.COUNTER,
                labels=["scenario", "status"]
            ),
            MetricDefinition(
                name="simulation_duration",
                description="Duration of simulation executions",
                unit="s",
                metric_type=MetricType.HISTOGRAM,
                labels=["scenario"]
            ),
            MetricDefinition(
                name="active_simulations",
                description="Number of currently running simulations",
                unit="1",
                metric_type=MetricType.GAUGE
            ),
            MetricDefinition(
                name="suggestion_generations_total",
                description="Total number of suggestions generated",
                unit="1",
                metric_type=MetricType.COUNTER,
                labels=["suggestion_type", "confidence_level"]
            ),
            MetricDefinition(
                name="suggestion_approvals_total",
                description="Total number of suggestions approved",
                unit="1",
                metric_type=MetricType.COUNTER,
                labels=["suggestion_type", "action"]
            ),
            MetricDefinition(
                name="system_health_score",
                description="Overall system health score",
                unit="1",
                metric_type=MetricType.GAUGE
            ),
            MetricDefinition(
                name="api_requests_total",
                description="Total number of API requests",
                unit="1",
                metric_type=MetricType.COUNTER,
                labels=["method", "endpoint", "status_code"]
            ),
            MetricDefinition(
                name="api_request_duration",
                description="Duration of API requests",
                unit="s",
                metric_type=MetricType.HISTOGRAM,
                labels=["method", "endpoint"]
            ),
        ]
        
        for metric_def in standard_metrics:
            self._create_instrument(metric_def)
    
    def _create_instrument(self, metric_def: MetricDefinition) -> Any:
        """Create a metric instrument"""
        if not self.meter:
            raise RuntimeError("Metrics not initialized")
        
        if metric_def.name in self._instruments:
            return self._instruments[metric_def.name]
        
        if metric_def.metric_type == MetricType.COUNTER:
            instrument = self.meter.create_counter(
                name=metric_def.name,
                description=metric_def.description,
                unit=metric_def.unit
            )
        elif metric_def.metric_type == MetricType.HISTOGRAM:
            instrument = self.meter.create_histogram(
                name=metric_def.name,
                description=metric_def.description,
                unit=metric_def.unit
            )
        elif metric_def.metric_type == MetricType.GAUGE:
            instrument = self.meter.create_observable_gauge(
                name=metric_def.name,
                description=metric_def.description,
                unit=metric_def.unit,
                callbacks=[self._gauge_callback_factory(metric_def.name)]
            )
        elif metric_def.metric_type == MetricType.UP_DOWN_COUNTER:
            instrument = self.meter.create_up_down_counter(
                name=metric_def.name,
                description=metric_def.description,
                unit=metric_def.unit
            )
        else:
            raise ValueError(f"Unknown metric type: {metric_def.metric_type}")
        
        self._instruments[metric_def.name] = instrument
        return instrument
    
    def _gauge_callback_factory(self, metric_name: str) -> Callable:
        """Factory for gauge callback functions"""
        def callback(options):
            with self._metric_lock:
                if metric_name in self._business_metrics:
                    values = list(self._business_metrics[metric_name])
                    if values:
                        # Return the most recent value
                        yield metrics.Observation(values[-1])
        return callback
    
    def counter(self, name: str, value: Union[int, float] = 1, labels: Optional[Dict[str, str]] = None) -> None:
        """Increment a counter metric"""
        if name not in self._instruments:
            logger.warning(f"Counter {name} not found")
            return
        
        instrument = self._instruments[name]
        instrument.add(value, labels or {})
    
    def histogram(self, name: str, value: Union[int, float], labels: Optional[Dict[str, str]] = None) -> None:
        """Record a histogram value"""
        if name not in self._instruments:
            logger.warning(f"Histogram {name} not found")
            return
        
        instrument = self._instruments[name]
        instrument.record(value, labels or {})
    
    def gauge(self, name: str, value: Union[int, float], labels: Optional[Dict[str, str]] = None) -> None:
        """Set a gauge value"""
        with self._metric_lock:
            self._business_metrics[name].append(value)
    
    def up_down_counter(self, name: str, value: Union[int, float], labels: Optional[Dict[str, str]] = None) -> None:
        """Add to an up-down counter"""
        if name not in self._instruments:
            logger.warning(f"Up-down counter {name} not found")
            return
        
        instrument = self._instruments[name]
        instrument.add(value, labels or {})
    
    def create_custom_metric(self, metric_def: MetricDefinition) -> Any:
        """Create a custom metric"""
        return self._create_instrument(metric_def)
    
    def get_prometheus_metrics(self) -> str:
        """Get Prometheus formatted metrics"""
        return generate_latest(self.registry).decode('utf-8')
    
    def get_metrics_content_type(self) -> str:
        """Get the content type for Prometheus metrics"""
        return CONTENT_TYPE_LATEST
    
    def shutdown(self) -> None:
        """Shutdown the metrics system"""
        if self.meter_provider:
            self.meter_provider.shutdown()
        self._initialized = False
        logger.info("Metrics system shutdown")

# Global metrics manager instance
_metrics_manager: Optional[MetricsManager] = None

def get_metrics_manager() -> MetricsManager:
    """Get the global metrics manager instance"""
    global _metrics_manager
    if _metrics_manager is None:
        _metrics_manager = MetricsManager()
        _metrics_manager.initialize()
    return _metrics_manager

# Convenience functions

def counter(name: str, value: Union[int, float] = 1, labels: Optional[Dict[str, str]] = None) -> None:
    """Increment a counter metric"""
    get_metrics_manager().counter(name, value, labels)

def histogram(name: str, value: Union[int, float], labels: Optional[Dict[str, str]] = None) -> None:
    """Record a histogram value"""
    get_metrics_manager().histogram(name, value, labels)

def gauge(name: str, value: Union[int, float], labels: Optional[Dict[str, str]] = None) -> None:
    """Set a gauge value"""
    get_metrics_manager().gauge(name, value, labels)

def up_down_counter(name: str, value: Union[int, float], labels: Optional[Dict[str, str]] = None) -> None:
    """Add to an up-down counter"""
    get_metrics_manager().up_down_counter(name, value, labels)

# Specialized metrics for dependency management

class DependencyMetrics:
    """Specialized metrics for dependency operations"""
    
    def __init__(self, metrics_manager: Optional[MetricsManager] = None):
        self.metrics_manager = metrics_manager or get_metrics_manager()
    
    def record_dependency_operation(
        self,
        operation: str,
        service: str,
        status: str = "success",
        duration: Optional[float] = None
    ) -> None:
        """Record a dependency operation"""
        labels = {
            "operation": operation,
            "service": service,
            "status": status
        }
        
        self.metrics_manager.counter("dependency_operations_total", 1, labels)
        
        if duration is not None:
            self.metrics_manager.histogram(
                "dependency_operation_duration",
                duration,
                {"operation": operation, "service": service}
            )
    
    def update_active_dependencies(self, service: str, count: int) -> None:
        """Update the count of active dependencies for a service"""
        self.metrics_manager.gauge(
            "active_dependencies",
            count,
            {"service": service}
        )
    
    def record_prediction_request(
        self,
        service: str,
        prediction_type: str,
        status: str = "success",
        accuracy: Optional[float] = None
    ) -> None:
        """Record a prediction request"""
        labels = {
            "service": service,
            "prediction_type": prediction_type,
            "status": status
        }
        
        self.metrics_manager.counter("prediction_requests_total", 1, labels)
        
        if accuracy is not None:
            self.metrics_manager.histogram(
                "prediction_accuracy",
                accuracy,
                {"service": service, "prediction_type": prediction_type}
            )
    
    def record_simulation_execution(
        self,
        scenario: str,
        status: str = "success",
        duration: Optional[float] = None
    ) -> None:
        """Record a simulation execution"""
        labels = {
            "scenario": scenario,
            "status": status
        }
        
        self.metrics_manager.counter("simulation_executions_total", 1, labels)
        
        if duration is not None:
            self.metrics_manager.histogram(
                "simulation_duration",
                duration,
                {"scenario": scenario}
            )
    
    def update_active_simulations(self, count: int) -> None:
        """Update the count of active simulations"""
        self.metrics_manager.gauge("active_simulations", count)
    
    def record_suggestion_generation(
        self,
        suggestion_type: str,
        confidence_level: str
    ) -> None:
        """Record a suggestion generation"""
        labels = {
            "suggestion_type": suggestion_type,
            "confidence_level": confidence_level
        }
        
        self.metrics_manager.counter("suggestion_generations_total", 1, labels)
    
    def record_suggestion_approval(
        self,
        suggestion_type: str,
        action: str
    ) -> None:
        """Record a suggestion approval"""
        labels = {
            "suggestion_type": suggestion_type,
            "action": action
        }
        
        self.metrics_manager.counter("suggestion_approvals_total", 1, labels)
    
    def update_system_health_score(self, score: float) -> None:
        """Update the system health score"""
        self.metrics_manager.gauge("system_health_score", score)

class APIMetrics:
    """Specialized metrics for API operations"""
    
    def __init__(self, metrics_manager: Optional[MetricsManager] = None):
        self.metrics_manager = metrics_manager or get_metrics_manager()
    
    def record_api_request(
        self,
        method: str,
        endpoint: str,
        status_code: int,
        duration: Optional[float] = None
    ) -> None:
        """Record an API request"""
        labels = {
            "method": method,
            "endpoint": endpoint,
            "status_code": str(status_code)
        }
        
        self.metrics_manager.counter("api_requests_total", 1, labels)
        
        if duration is not None:
            self.metrics_manager.histogram(
                "api_request_duration",
                duration,
                {"method": method, "endpoint": endpoint}
            )

# Context managers for automatic metrics

@contextmanager
def timed_operation(
    metric_name: str,
    labels: Optional[Dict[str, str]] = None,
    counter_name: Optional[str] = None
):
    """Context manager for timing operations"""
    start_time = time.perf_counter()
    success = True
    
    try:
        yield
    except Exception:
        success = False
        raise
    finally:
        duration = time.perf_counter() - start_time
        histogram(metric_name, duration, labels)
        
        if counter_name:
            counter_labels = dict(labels or {})
            counter_labels["status"] = "success" if success else "error"
            counter(counter_name, 1, counter_labels)

@contextmanager
def dependency_operation_metrics(
    operation: str,
    service: str,
    dependency_metrics: Optional[DependencyMetrics] = None
):
    """Context manager for dependency operation metrics"""
    dep_metrics = dependency_metrics or DependencyMetrics()
    start_time = time.perf_counter()
    success = True
    
    try:
        yield
    except Exception:
        success = False
        raise
    finally:
        duration = time.perf_counter() - start_time
        status = "success" if success else "error"
        dep_metrics.record_dependency_operation(operation, service, status, duration)

@contextmanager
def api_request_metrics(
    method: str,
    endpoint: str,
    api_metrics: Optional[APIMetrics] = None
):
    """Context manager for API request metrics"""
    api_met = api_metrics or APIMetrics()
    start_time = time.perf_counter()
    status_code = 200
    
    try:
        yield
    except Exception as e:
        # Try to extract status code from exception
        if hasattr(e, 'status_code'):
            status_code = e.status_code
        else:
            status_code = 500
        raise
    finally:
        duration = time.perf_counter() - start_time
        api_met.record_api_request(method, endpoint, status_code, duration)

# Business metrics aggregation

class BusinessMetricsAggregator:
    """Aggregates business metrics for reporting"""
    
    def __init__(self, metrics_manager: Optional[MetricsManager] = None):
        self.metrics_manager = metrics_manager or get_metrics_manager()
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="metrics-agg")
    
    def calculate_dependency_health_score(self, services: List[str]) -> float:
        """Calculate overall dependency health score"""
        # This would integrate with actual dependency data
        # For now, return a placeholder calculation
        total_score = 0.0
        for service in services:
            # Get service-specific metrics and calculate health
            service_score = self._calculate_service_health(service)
            total_score += service_score
        
        if services:
            overall_score = total_score / len(services)
        else:
            overall_score = 1.0
        
        # Update the gauge
        self.metrics_manager.gauge("system_health_score", overall_score)
        
        return overall_score
    
    def _calculate_service_health(self, service: str) -> float:
        """Calculate health score for a specific service"""
        # Placeholder implementation
        # In reality, this would analyze:
        # - Error rates
        # - Response times
        # - Dependency availability
        # - Prediction accuracy
        return 0.95  # Placeholder
    
    def generate_metrics_summary(self) -> Dict[str, Any]:
        """Generate a summary of key metrics"""
        return {
            "timestamp": time.time(),
            "system_health": self._calculate_service_health("system"),
            "active_services": len(self._get_active_services()),
            "total_dependencies": self._count_total_dependencies(),
            "prediction_accuracy": self._get_average_prediction_accuracy(),
            "simulation_success_rate": self._get_simulation_success_rate()
        }
    
    def _get_active_services(self) -> List[str]:
        """Get list of active services"""
        # Placeholder - would integrate with service registry
        return ["service1", "service2", "service3"]
    
    def _count_total_dependencies(self) -> int:
        """Count total number of dependencies"""
        # Placeholder - would query dependency database
        return 42
    
    def _get_average_prediction_accuracy(self) -> float:
        """Get average prediction accuracy"""
        # Placeholder - would analyze prediction metrics
        return 0.89
    
    def _get_simulation_success_rate(self) -> float:
        """Get simulation success rate"""
        # Placeholder - would analyze simulation metrics
        return 0.95
    
    def shutdown(self) -> None:
        """Shutdown the aggregator"""
        self.executor.shutdown(wait=True)