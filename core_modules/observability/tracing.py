"""
Distributed Tracing Implementation using OpenTelemetry
Provides comprehensive tracing capabilities for the AURA dependency management system
"""

import asyncio
import functools
import logging
import time
from contextlib import contextmanager
from typing import Any, Dict, Optional, Callable, Union, List
from dataclasses import dataclass
from enum import Enum

from opentelemetry import trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.instrumentation.asyncio import AsyncIOInstrumentor
from opentelemetry.instrumentation.neo4j import Neo4jInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.propagate import inject, extract
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.semconv.trace import SpanAttributes
from opentelemetry.trace import Status, StatusCode
from opentelemetry.util.http import get_excluded_urls

logger = logging.getLogger(__name__)

class SpanKind(Enum):
    """Span kinds for different types of operations"""
    INTERNAL = "internal"
    SERVER = "server"
    CLIENT = "client"
    PRODUCER = "producer"
    CONSUMER = "consumer"

class TracingConfig:
    """Configuration for distributed tracing"""
    def __init__(self):
        self.service_name = "aura-dependency-manager"
        self.service_version = "1.0.0"
        self.environment = "production"
        self.jaeger_endpoint = "http://localhost:14268/api/traces"
        self.otlp_endpoint = "http://localhost:4317"
        self.console_export = False
        self.sample_rate = 1.0
        self.max_tag_value_length = 1024
        self.max_events = 128
        self.max_attributes = 128
        self.excluded_urls = get_excluded_urls("OTEL_PYTHON_FASTAPI_EXCLUDED_URLS")

@dataclass
class TraceContext:
    """Context information for a trace"""
    trace_id: str
    span_id: str
    parent_span_id: Optional[str]
    baggage: Dict[str, str]
    correlation_id: Optional[str]

class TracingManager:
    """Manages distributed tracing for the application"""
    
    def __init__(self, config: Optional[TracingConfig] = None):
        self.config = config or TracingConfig()
        self.tracer_provider: Optional[TracerProvider] = None
        self.tracer: Optional[trace.Tracer] = None
        self._initialized = False
        
    def initialize(self) -> None:
        """Initialize the tracing system"""
        if self._initialized:
            return
            
        try:
            # Create resource with service information
            resource = Resource.create({
                "service.name": self.config.service_name,
                "service.version": self.config.service_version,
                "deployment.environment": self.config.environment,
            })
            
            # Create tracer provider
            self.tracer_provider = TracerProvider(resource=resource)
            trace.set_tracer_provider(self.tracer_provider)
            
            # Add span processors
            self._setup_exporters()
            
            # Get tracer
            self.tracer = trace.get_tracer(
                __name__,
                version=self.config.service_version
            )
            
            # Initialize instrumentations
            self._setup_instrumentations()
            
            self._initialized = True
            logger.info("Distributed tracing initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize tracing: {e}")
            raise
    
    def _setup_exporters(self) -> None:
        """Setup trace exporters"""
        if not self.tracer_provider:
            return
            
        # Jaeger exporter
        try:
            jaeger_exporter = JaegerExporter(
                agent_host_name="localhost",
                agent_port=6831,
                collector_endpoint=self.config.jaeger_endpoint,
            )
            self.tracer_provider.add_span_processor(
                BatchSpanProcessor(jaeger_exporter)
            )
            logger.info("Jaeger exporter configured")
        except Exception as e:
            logger.warning(f"Failed to setup Jaeger exporter: {e}")
        
        # OTLP exporter
        try:
            otlp_exporter = OTLPSpanExporter(
                endpoint=self.config.otlp_endpoint,
                insecure=True
            )
            self.tracer_provider.add_span_processor(
                BatchSpanProcessor(otlp_exporter)
            )
            logger.info("OTLP exporter configured")
        except Exception as e:
            logger.warning(f"Failed to setup OTLP exporter: {e}")
        
        # Console exporter for development
        if self.config.console_export:
            console_exporter = ConsoleSpanExporter()
            self.tracer_provider.add_span_processor(
                BatchSpanProcessor(console_exporter)
            )
            logger.info("Console exporter configured")
    
    def _setup_instrumentations(self) -> None:
        """Setup automatic instrumentations"""
        try:
            # FastAPI instrumentation
            FastAPIInstrumentor.instrument(
                excluded_urls=self.config.excluded_urls
            )
            
            # Requests instrumentation
            RequestsInstrumentor().instrument()
            
            # AsyncIO instrumentation
            AsyncIOInstrumentor().instrument()
            
            # Neo4j instrumentation
            Neo4jInstrumentor().instrument()
            
            # Redis instrumentation
            RedisInstrumentor().instrument()
            
            logger.info("Auto-instrumentations configured")
            
        except Exception as e:
            logger.warning(f"Failed to setup instrumentations: {e}")
    
    def create_span(
        self,
        name: str,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Optional[Dict[str, Any]] = None,
        parent: Optional[trace.Span] = None
    ) -> trace.Span:
        """Create a new span"""
        if not self.tracer:
            raise RuntimeError("Tracing not initialized")
        
        span_kind_mapping = {
            SpanKind.INTERNAL: trace.SpanKind.INTERNAL,
            SpanKind.SERVER: trace.SpanKind.SERVER,
            SpanKind.CLIENT: trace.SpanKind.CLIENT,
            SpanKind.PRODUCER: trace.SpanKind.PRODUCER,
            SpanKind.CONSUMER: trace.SpanKind.CONSUMER,
        }
        
        span = self.tracer.start_span(
            name=name,
            kind=span_kind_mapping[kind],
            attributes=attributes or {},
            context=trace.set_span_in_context(parent) if parent else None
        )
        
        return span
    
    def get_current_span(self) -> Optional[trace.Span]:
        """Get the current active span"""
        return trace.get_current_span()
    
    def get_trace_context(self) -> Optional[TraceContext]:
        """Get current trace context information"""
        current_span = self.get_current_span()
        if not current_span or not current_span.get_span_context().is_valid:
            return None
        
        span_context = current_span.get_span_context()
        return TraceContext(
            trace_id=format(span_context.trace_id, '032x'),
            span_id=format(span_context.span_id, '016x'),
            parent_span_id=None,  # Would need to track parent separately
            baggage={},  # Would need to implement baggage handling
            correlation_id=current_span.get_attribute("correlation.id")
        )
    
    def inject_context(self, carrier: Dict[str, str]) -> None:
        """Inject trace context into carrier (e.g., HTTP headers)"""
        inject(carrier)
    
    def extract_context(self, carrier: Dict[str, str]) -> Any:
        """Extract trace context from carrier"""
        return extract(carrier)
    
    def add_event(
        self,
        name: str,
        attributes: Optional[Dict[str, Any]] = None,
        timestamp: Optional[int] = None
    ) -> None:
        """Add an event to the current span"""
        current_span = self.get_current_span()
        if current_span:
            current_span.add_event(
                name=name,
                attributes=attributes or {},
                timestamp=timestamp
            )
    
    def set_attribute(self, key: str, value: Any) -> None:
        """Set an attribute on the current span"""
        current_span = self.get_current_span()
        if current_span:
            current_span.set_attribute(key, value)
    
    def set_status(self, status_code: StatusCode, description: Optional[str] = None) -> None:
        """Set the status of the current span"""
        current_span = self.get_current_span()
        if current_span:
            current_span.set_status(Status(status_code, description))
    
    def record_exception(self, exception: Exception) -> None:
        """Record an exception in the current span"""
        current_span = self.get_current_span()
        if current_span:
            current_span.record_exception(exception)
            current_span.set_status(Status(StatusCode.ERROR, str(exception)))
    
    def shutdown(self) -> None:
        """Shutdown the tracing system"""
        if self.tracer_provider:
            self.tracer_provider.shutdown()
        self._initialized = False
        logger.info("Tracing system shutdown")

# Global tracing manager instance
_tracing_manager: Optional[TracingManager] = None

def get_tracing_manager() -> TracingManager:
    """Get the global tracing manager instance"""
    global _tracing_manager
    if _tracing_manager is None:
        _tracing_manager = TracingManager()
        _tracing_manager.initialize()
    return _tracing_manager

def get_current_span() -> Optional[trace.Span]:
    """Get the current active span"""
    return get_tracing_manager().get_current_span()

# Decorators for tracing

def trace_async(
    name: Optional[str] = None,
    kind: SpanKind = SpanKind.INTERNAL,
    attributes: Optional[Dict[str, Any]] = None,
    record_exception: bool = True
):
    """Decorator for tracing async functions"""
    def decorator(func: Callable) -> Callable:
        span_name = name or f"{func.__module__}.{func.__qualname__}"
        
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            tracing_manager = get_tracing_manager()
            
            with tracing_manager.create_span(
                name=span_name,
                kind=kind,
                attributes=attributes
            ) as span:
                try:
                    # Add function metadata
                    span.set_attribute("function.name", func.__name__)
                    span.set_attribute("function.module", func.__module__)
                    
                    # Execute function
                    result = await func(*args, **kwargs)
                    
                    # Mark as successful
                    span.set_status(Status(StatusCode.OK))
                    
                    return result
                    
                except Exception as e:
                    if record_exception:
                        span.record_exception(e)
                        span.set_status(Status(StatusCode.ERROR, str(e)))
                    raise
        
        return wrapper
    return decorator

def trace_sync(
    name: Optional[str] = None,
    kind: SpanKind = SpanKind.INTERNAL,
    attributes: Optional[Dict[str, Any]] = None,
    record_exception: bool = True
):
    """Decorator for tracing synchronous functions"""
    def decorator(func: Callable) -> Callable:
        span_name = name or f"{func.__module__}.{func.__qualname__}"
        
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            tracing_manager = get_tracing_manager()
            
            with tracing_manager.create_span(
                name=span_name,
                kind=kind,
                attributes=attributes
            ) as span:
                try:
                    # Add function metadata
                    span.set_attribute("function.name", func.__name__)
                    span.set_attribute("function.module", func.__module__)
                    
                    # Execute function
                    result = func(*args, **kwargs)
                    
                    # Mark as successful
                    span.set_status(Status(StatusCode.OK))
                    
                    return result
                    
                except Exception as e:
                    if record_exception:
                        span.record_exception(e)
                        span.set_status(Status(StatusCode.ERROR, str(e)))
                    raise
        
        return wrapper
    return decorator

@contextmanager
def trace_context(
    name: str,
    kind: SpanKind = SpanKind.INTERNAL,
    attributes: Optional[Dict[str, Any]] = None
):
    """Context manager for manual tracing"""
    tracing_manager = get_tracing_manager()
    
    with tracing_manager.create_span(
        name=name,
        kind=kind,
        attributes=attributes
    ) as span:
        try:
            yield span
            span.set_status(Status(StatusCode.OK))
        except Exception as e:
            span.record_exception(e)
            span.set_status(Status(StatusCode.ERROR, str(e)))
            raise

class DependencyTracer:
    """Specialized tracer for dependency management operations"""
    
    def __init__(self, tracing_manager: Optional[TracingManager] = None):
        self.tracing_manager = tracing_manager or get_tracing_manager()
    
    @contextmanager
    def trace_dependency_operation(
        self,
        operation: str,
        service_name: str,
        dependency_name: Optional[str] = None,
        attributes: Optional[Dict[str, Any]] = None
    ):
        """Trace a dependency management operation"""
        span_name = f"dependency.{operation}"
        span_attributes = {
            "dependency.operation": operation,
            "dependency.service": service_name,
            **(attributes or {})
        }
        
        if dependency_name:
            span_attributes["dependency.target"] = dependency_name
        
        with self.tracing_manager.create_span(
            name=span_name,
            kind=SpanKind.INTERNAL,
            attributes=span_attributes
        ) as span:
            try:
                yield span
                span.set_status(Status(StatusCode.OK))
            except Exception as e:
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                raise
    
    @contextmanager
    def trace_prediction(
        self,
        service_name: str,
        prediction_type: str,
        attributes: Optional[Dict[str, Any]] = None
    ):
        """Trace a prediction operation"""
        span_name = f"prediction.{prediction_type}"
        span_attributes = {
            "prediction.type": prediction_type,
            "prediction.service": service_name,
            **(attributes or {})
        }
        
        with self.tracing_manager.create_span(
            name=span_name,
            kind=SpanKind.INTERNAL,
            attributes=span_attributes
        ) as span:
            try:
                yield span
                span.set_status(Status(StatusCode.OK))
            except Exception as e:
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                raise
    
    @contextmanager
    def trace_simulation(
        self,
        scenario_name: str,
        failed_services: List[str],
        attributes: Optional[Dict[str, Any]] = None
    ):
        """Trace a simulation operation"""
        span_name = "simulation.execute"
        span_attributes = {
            "simulation.scenario": scenario_name,
            "simulation.failed_services": ",".join(failed_services),
            "simulation.service_count": len(failed_services),
            **(attributes or {})
        }
        
        with self.tracing_manager.create_span(
            name=span_name,
            kind=SpanKind.INTERNAL,
            attributes=span_attributes
        ) as span:
            try:
                yield span
                span.set_status(Status(StatusCode.OK))
            except Exception as e:
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                raise

# Performance monitoring utilities

class PerformanceTracker:
    """Track performance metrics within traces"""
    
    def __init__(self):
        self.start_time = None
        self.checkpoints = {}
    
    def start(self) -> None:
        """Start performance tracking"""
        self.start_time = time.perf_counter()
        current_span = get_current_span()
        if current_span:
            current_span.set_attribute("performance.start_time", self.start_time)
    
    def checkpoint(self, name: str) -> None:
        """Add a performance checkpoint"""
        if self.start_time is None:
            return
        
        checkpoint_time = time.perf_counter()
        elapsed = checkpoint_time - self.start_time
        self.checkpoints[name] = elapsed
        
        current_span = get_current_span()
        if current_span:
            current_span.set_attribute(f"performance.checkpoint.{name}", elapsed)
            current_span.add_event(
                name=f"checkpoint.{name}",
                attributes={"elapsed_time": elapsed}
            )
    
    def finish(self) -> float:
        """Finish performance tracking and return total time"""
        if self.start_time is None:
            return 0.0
        
        total_time = time.perf_counter() - self.start_time
        
        current_span = get_current_span()
        if current_span:
            current_span.set_attribute("performance.total_time", total_time)
            current_span.add_event(
                name="performance.completed",
                attributes={
                    "total_time": total_time,
                    "checkpoints": len(self.checkpoints)
                }
            )
        
        return total_time

@contextmanager
def performance_tracking():
    """Context manager for performance tracking"""
    tracker = PerformanceTracker()
    tracker.start()
    try:
        yield tracker
    finally:
        tracker.finish()

# Trace correlation utilities

def correlate_traces(correlation_id: str) -> None:
    """Add correlation ID to current span"""
    current_span = get_current_span()
    if current_span:
        current_span.set_attribute("correlation.id", correlation_id)

def get_trace_id() -> Optional[str]:
    """Get current trace ID"""
    current_span = get_current_span()
    if current_span:
        span_context = current_span.get_span_context()
        if span_context.is_valid:
            return format(span_context.trace_id, '032x')
    return None

def get_span_id() -> Optional[str]:
    """Get current span ID"""
    current_span = get_current_span()
    if current_span:
        span_context = current_span.get_span_context()
        if span_context.is_valid:
            return format(span_context.span_id, '016x')
    return None