"""
Distributed Tracing System for AURA
Provides request tracing across service boundaries with correlation IDs
"""

import time
import uuid
import asyncio
import threading
from typing import Dict, Any, Optional, List, Callable, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from contextlib import asynccontextmanager, contextmanager
import json

from .structured_logging import get_structured_logger, CorrelationManager

logger = get_structured_logger("distributed_tracing", "tracing")

class SpanKind(Enum):
    """Types of spans"""
    SERVER = "server"
    CLIENT = "client"
    PRODUCER = "producer"
    CONSUMER = "consumer"
    INTERNAL = "internal"

class SpanStatus(Enum):
    """Span status"""
    OK = "ok"
    ERROR = "error"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"

@dataclass
class SpanContext:
    """Span context for distributed tracing"""
    trace_id: str
    span_id: str
    parent_span_id: Optional[str] = None
    baggage: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "baggage": self.baggage
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SpanContext':
        """Create from dictionary"""
        return cls(
            trace_id=data["trace_id"],
            span_id=data["span_id"],
            parent_span_id=data.get("parent_span_id"),
            baggage=data.get("baggage", {})
        )
    
    def to_headers(self) -> Dict[str, str]:
        """Convert to HTTP headers"""
        headers = {
            "X-Trace-Id": self.trace_id,
            "X-Span-Id": self.span_id
        }
        
        if self.parent_span_id:
            headers["X-Parent-Span-Id"] = self.parent_span_id
        
        if self.baggage:
            headers["X-Trace-Baggage"] = json.dumps(self.baggage)
        
        return headers
    
    @classmethod
    def from_headers(cls, headers: Dict[str, str]) -> Optional['SpanContext']:
        """Create from HTTP headers"""
        trace_id = headers.get("X-Trace-Id")
        span_id = headers.get("X-Span-Id")
        
        if not trace_id or not span_id:
            return None
        
        parent_span_id = headers.get("X-Parent-Span-Id")
        baggage_str = headers.get("X-Trace-Baggage", "{}")
        
        try:
            baggage = json.loads(baggage_str)
        except (json.JSONDecodeError, TypeError):
            baggage = {}
        
        return cls(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            baggage=baggage
        )

@dataclass
class Span:
    """Distributed tracing span"""
    context: SpanContext
    operation_name: str
    service_name: str
    kind: SpanKind = SpanKind.INTERNAL
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    status: SpanStatus = SpanStatus.OK
    tags: Dict[str, Any] = field(default_factory=dict)
    logs: List[Dict[str, Any]] = field(default_factory=list)
    
    def set_tag(self, key: str, value: Any):
        """Set a tag on the span"""
        self.tags[key] = value
    
    def set_tags(self, tags: Dict[str, Any]):
        """Set multiple tags on the span"""
        self.tags.update(tags)
    
    def log(self, message: str, level: str = "info", **kwargs):
        """Add a log entry to the span"""
        log_entry = {
            "timestamp": time.time(),
            "level": level,
            "message": message,
            **kwargs
        }
        self.logs.append(log_entry)
    
    def set_status(self, status: SpanStatus, message: str = ""):
        """Set span status"""
        self.status = status
        if message:
            self.set_tag("status.message", message)
    
    def finish(self):
        """Finish the span"""
        if self.end_time is None:
            self.end_time = time.time()
    
    @property
    def duration(self) -> Optional[float]:
        """Get span duration in seconds"""
        if self.end_time is None:
            return None
        return self.end_time - self.start_time
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert span to dictionary for export"""
        return {
            "trace_id": self.context.trace_id,
            "span_id": self.context.span_id,
            "parent_span_id": self.context.parent_span_id,
            "operation_name": self.operation_name,
            "service_name": self.service_name,
            "kind": self.kind.value,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration": self.duration,
            "status": self.status.value,
            "tags": self.tags,
            "logs": self.logs
        }

class TraceExporter:
    """Base class for trace exporters"""
    
    async def export_spans(self, spans: List[Span]):
        """Export spans to external system"""
        raise NotImplementedError

class ConsoleTraceExporter(TraceExporter):
    """Export traces to console/logs"""
    
    def __init__(self):
        self.logger = get_structured_logger("console_trace_exporter", "tracing")
    
    async def export_spans(self, spans: List[Span]):
        """Export spans to console"""
        for span in spans:
            self.logger.info("Trace span", **span.to_dict())

class JaegerTraceExporter(TraceExporter):
    """Export traces to Jaeger"""
    
    def __init__(self, jaeger_endpoint: str = "http://localhost:14268/api/traces"):
        self.jaeger_endpoint = jaeger_endpoint
        self.logger = get_structured_logger("jaeger_trace_exporter", "tracing")
    
    async def export_spans(self, spans: List[Span]):
        """Export spans to Jaeger"""
        try:
            import aiohttp
            
            # Convert spans to Jaeger format
            jaeger_data = self._convert_to_jaeger_format(spans)
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.jaeger_endpoint,
                    json=jaeger_data,
                    headers={"Content-Type": "application/json"}
                ) as response:
                    if response.status == 200:
                        self.logger.debug("Spans exported to Jaeger", count=len(spans))
                    else:
                        self.logger.error("Failed to export spans to Jaeger", 
                                        status=response.status)
                        
        except Exception as e:
            self.logger.error("Jaeger export error", error=str(e))
    
    def _convert_to_jaeger_format(self, spans: List[Span]) -> Dict[str, Any]:
        """Convert spans to Jaeger format"""
        # Group spans by trace
        traces = {}
        
        for span in spans:
            trace_id = span.context.trace_id
            if trace_id not in traces:
                traces[trace_id] = []
            
            jaeger_span = {
                "traceID": trace_id,
                "spanID": span.context.span_id,
                "parentSpanID": span.context.parent_span_id or "",
                "operationName": span.operation_name,
                "startTime": int(span.start_time * 1_000_000),  # microseconds
                "duration": int((span.duration or 0) * 1_000_000),  # microseconds
                "tags": [{"key": k, "value": str(v)} for k, v in span.tags.items()],
                "logs": [
                    {
                        "timestamp": int(log["timestamp"] * 1_000_000),
                        "fields": [{"key": k, "value": str(v)} for k, v in log.items() if k != "timestamp"]
                    }
                    for log in span.logs
                ],
                "process": {
                    "serviceName": span.service_name,
                    "tags": []
                }
            }
            
            traces[trace_id].append(jaeger_span)
        
        return {
            "data": [
                {
                    "traceID": trace_id,
                    "spans": spans_list,
                    "processes": {}
                }
                for trace_id, spans_list in traces.items()
            ]
        }

class Tracer:
    """Distributed tracer"""
    
    def __init__(self, service_name: str, exporters: List[TraceExporter] = None):
        self.service_name = service_name
        self.exporters = exporters or [ConsoleTraceExporter()]
        self.active_spans: Dict[str, Span] = {}
        self.finished_spans: List[Span] = []
        self.logger = get_structured_logger(f"tracer_{service_name}", "tracing")
        self._lock = threading.RLock()
        self._export_task: Optional[asyncio.Task] = None
        self._running = False
        
        # Start export task
        self._start_export_task()
    
    def _start_export_task(self):
        """Start background export task"""
        if not self._running:
            self._running = True
            self._export_task = asyncio.create_task(self._export_loop())
    
    async def _export_loop(self):
        """Background export loop"""
        while self._running:
            try:
                await asyncio.sleep(5.0)  # Export every 5 seconds
                await self._export_finished_spans()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Export loop error", error=str(e))
    
    async def _export_finished_spans(self):
        """Export finished spans"""
        with self._lock:
            if not self.finished_spans:
                return
            
            spans_to_export = self.finished_spans.copy()
            self.finished_spans.clear()
        
        # Export to all exporters
        for exporter in self.exporters:
            try:
                await exporter.export_spans(spans_to_export)
            except Exception as e:
                self.logger.error("Exporter error", 
                                exporter=exporter.__class__.__name__, 
                                error=str(e))
    
    def start_span(self, 
                   operation_name: str, 
                   parent_context: Optional[SpanContext] = None,
                   kind: SpanKind = SpanKind.INTERNAL,
                   tags: Dict[str, Any] = None) -> Span:
        """Start a new span"""
        
        # Generate IDs
        if parent_context:
            trace_id = parent_context.trace_id
            parent_span_id = parent_context.span_id
        else:
            trace_id = self._generate_trace_id()
            parent_span_id = None
        
        span_id = self._generate_span_id()
        
        # Create span context
        context = SpanContext(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            baggage=parent_context.baggage.copy() if parent_context else {}
        )
        
        # Create span
        span = Span(
            context=context,
            operation_name=operation_name,
            service_name=self.service_name,
            kind=kind,
            tags=tags or {}
        )
        
        # Store active span
        with self._lock:
            self.active_spans[span_id] = span
        
        self.logger.debug("Span started", 
                         trace_id=trace_id,
                         span_id=span_id,
                         operation_name=operation_name)
        
        return span
    
    def finish_span(self, span: Span):
        """Finish a span"""
        span.finish()
        
        with self._lock:
            # Remove from active spans
            self.active_spans.pop(span.context.span_id, None)
            
            # Add to finished spans
            self.finished_spans.append(span)
        
        self.logger.debug("Span finished", 
                         trace_id=span.context.trace_id,
                         span_id=span.context.span_id,
                         duration=span.duration)
    
    @asynccontextmanager
    async def trace(self, 
                   operation_name: str,
                   parent_context: Optional[SpanContext] = None,
                   kind: SpanKind = SpanKind.INTERNAL,
                   tags: Dict[str, Any] = None):
        """Context manager for tracing"""
        span = self.start_span(operation_name, parent_context, kind, tags)
        
        # Set correlation context
        correlation_context = {
            "trace_id": span.context.trace_id,
            "span_id": span.context.span_id,
            "correlation_id": span.context.trace_id
        }
        
        try:
            with CorrelationManager.correlation_context(correlation_context):
                yield span
        except Exception as e:
            span.set_status(SpanStatus.ERROR, str(e))
            span.set_tag("error", True)
            span.set_tag("error.message", str(e))
            span.set_tag("error.type", type(e).__name__)
            raise
        finally:
            self.finish_span(span)
    
    def _generate_trace_id(self) -> str:
        """Generate a new trace ID"""
        return uuid.uuid4().hex
    
    def _generate_span_id(self) -> str:
        """Generate a new span ID"""
        return uuid.uuid4().hex[:16]
    
    async def close(self):
        """Close the tracer"""
        self._running = False
        
        if self._export_task and not self._export_task.done():
            self._export_task.cancel()
            try:
                await self._export_task
            except asyncio.CancelledError:
                pass
        
        # Export remaining spans
        await self._export_finished_spans()

class TracingMiddleware:
    """HTTP middleware for automatic tracing"""
    
    def __init__(self, tracer: Tracer):
        self.tracer = tracer
        self.logger = get_structured_logger("tracing_middleware", "tracing")
    
    async def __call__(self, request, call_next):
        """Process HTTP request with tracing"""
        # Extract trace context from headers
        parent_context = SpanContext.from_headers(dict(request.headers))
        
        # Start span
        operation_name = f"{request.method} {request.url.path}"
        
        async with self.tracer.trace(
            operation_name=operation_name,
            parent_context=parent_context,
            kind=SpanKind.SERVER,
            tags={
                "http.method": request.method,
                "http.url": str(request.url),
                "http.scheme": request.url.scheme,
                "http.host": request.url.hostname,
                "http.target": request.url.path
            }
        ) as span:
            
            # Add trace headers to response
            response = await call_next(request)
            
            # Update span with response info
            span.set_tag("http.status_code", response.status_code)
            
            if response.status_code >= 400:
                span.set_status(SpanStatus.ERROR, f"HTTP {response.status_code}")
            
            # Add trace headers to response
            trace_headers = span.context.to_headers()
            for key, value in trace_headers.items():
                response.headers[key] = value
            
            return response

# Global tracer instances
_global_tracers: Dict[str, Tracer] = {}

def get_tracer(service_name: str, exporters: List[TraceExporter] = None) -> Tracer:
    """Get or create a tracer for a service"""
    global _global_tracers
    
    if service_name not in _global_tracers:
        _global_tracers[service_name] = Tracer(service_name, exporters)
    
    return _global_tracers[service_name]

def trace_function(operation_name: str = None, 
                  service_name: str = "unknown",
                  kind: SpanKind = SpanKind.INTERNAL,
                  tags: Dict[str, Any] = None):
    """Decorator for automatic function tracing"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer(service_name)
            op_name = operation_name or f"{func.__module__}.{func.__name__}"
            
            # Try to get parent context from correlation manager
            correlation_context = CorrelationManager.get_correlation_context()
            parent_context = None
            
            if correlation_context.get("trace_id") and correlation_context.get("span_id"):
                parent_context = SpanContext(
                    trace_id=correlation_context["trace_id"],
                    span_id=correlation_context["span_id"]
                )
            
            async with tracer.trace(op_name, parent_context, kind, tags) as span:
                # Add function info
                span.set_tags({
                    "function.name": func.__name__,
                    "function.module": func.__module__,
                    "function.args_count": len(args),
                    "function.kwargs_count": len(kwargs)
                })
                
                result = await func(*args, **kwargs)
                return result
        
        def sync_wrapper(*args, **kwargs):
            # For sync functions, we'll just add correlation context
            tracer = get_tracer(service_name)
            op_name = operation_name or f"{func.__module__}.{func.__name__}"
            
            # Generate trace context for sync functions
            trace_id = tracer._generate_trace_id()
            span_id = tracer._generate_span_id()
            
            correlation_context = {
                "trace_id": trace_id,
                "span_id": span_id,
                "correlation_id": trace_id
            }
            
            with CorrelationManager.correlation_context(correlation_context):
                return func(*args, **kwargs)
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator

# Convenience functions
async def start_trace(operation_name: str, 
                     service_name: str = "aura",
                     parent_context: Optional[SpanContext] = None,
                     kind: SpanKind = SpanKind.INTERNAL,
                     tags: Dict[str, Any] = None) -> Span:
    """Start a new trace"""
    tracer = get_tracer(service_name)
    return tracer.start_span(operation_name, parent_context, kind, tags)

def extract_trace_context(headers: Dict[str, str]) -> Optional[SpanContext]:
    """Extract trace context from HTTP headers"""
    return SpanContext.from_headers(headers)

def inject_trace_context(context: SpanContext) -> Dict[str, str]:
    """Inject trace context into HTTP headers"""
    return context.to_headers()

async def close_all_tracers():
    """Close all global tracers"""
    global _global_tracers
    
    for tracer in _global_tracers.values():
        await tracer.close()
    
    _global_tracers.clear()