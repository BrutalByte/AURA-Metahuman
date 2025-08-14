"""
Correlation Management for Distributed Tracing
Provides correlation ID management and request tracking across services
"""

import uuid
import logging
import threading
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from contextlib import contextmanager
from contextvars import ContextVar
import time

from .tracing import get_current_span, get_tracing_manager

logger = logging.getLogger(__name__)

# Context variables for correlation tracking
_correlation_id: ContextVar[Optional[str]] = ContextVar('correlation_id', default=None)
_request_context: ContextVar[Optional[Dict[str, Any]]] = ContextVar('request_context', default=None)

@dataclass
class RequestContext:
    """Context information for a request"""
    correlation_id: str
    request_id: str
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    source_service: Optional[str] = None
    request_path: Optional[str] = None
    request_method: Optional[str] = None
    start_time: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

class CorrelationManager:
    """Manages correlation IDs and request context across services"""
    
    def __init__(self):
        self._local = threading.local()
        self._active_requests: Dict[str, RequestContext] = {}
        self._lock = threading.Lock()
    
    def generate_correlation_id(self) -> str:
        """Generate a new correlation ID"""
        return str(uuid.uuid4())
    
    def generate_request_id(self) -> str:
        """Generate a new request ID"""
        return str(uuid.uuid4())
    
    def set_correlation_id(self, correlation_id: str) -> None:
        """Set the correlation ID for the current context"""
        _correlation_id.set(correlation_id)
        
        # Also set in tracing span if available
        current_span = get_current_span()
        if current_span:
            current_span.set_attribute("correlation.id", correlation_id)
    
    def get_correlation_id(self) -> Optional[str]:
        """Get the correlation ID from the current context"""
        return _correlation_id.get()
    
    def set_request_context(self, context: RequestContext) -> None:
        """Set the request context for the current context"""
        _request_context.set(context.__dict__)
        self.set_correlation_id(context.correlation_id)
        
        # Store in active requests
        with self._lock:
            self._active_requests[context.correlation_id] = context
        
        # Add to tracing span
        current_span = get_current_span()
        if current_span:
            current_span.set_attribute("request.id", context.request_id)
            current_span.set_attribute("correlation.id", context.correlation_id)
            if context.user_id:
                current_span.set_attribute("user.id", context.user_id)
            if context.session_id:
                current_span.set_attribute("session.id", context.session_id)
            if context.source_service:
                current_span.set_attribute("source.service", context.source_service)
            if context.request_path:
                current_span.set_attribute("http.route", context.request_path)
            if context.request_method:
                current_span.set_attribute("http.method", context.request_method)
    
    def get_request_context(self) -> Optional[RequestContext]:
        """Get the request context from the current context"""
        context_dict = _request_context.get()
        if context_dict:
            return RequestContext(**context_dict)
        return None
    
    def create_request_context(
        self,
        correlation_id: Optional[str] = None,
        request_id: Optional[str] = None,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        source_service: Optional[str] = None,
        request_path: Optional[str] = None,
        request_method: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> RequestContext:
        """Create a new request context"""
        return RequestContext(
            correlation_id=correlation_id or self.generate_correlation_id(),
            request_id=request_id or self.generate_request_id(),
            user_id=user_id,
            session_id=session_id,
            source_service=source_service,
            request_path=request_path,
            request_method=request_method,
            metadata=metadata or {}
        )
    
    def propagate_context(self, headers: Dict[str, str]) -> Dict[str, str]:
        """Propagate correlation context to outgoing requests"""
        correlation_id = self.get_correlation_id()
        context = self.get_request_context()
        
        if correlation_id:
            headers["X-Correlation-ID"] = correlation_id
        
        if context:
            headers["X-Request-ID"] = context.request_id
            if context.user_id:
                headers["X-User-ID"] = context.user_id
            if context.session_id:
                headers["X-Session-ID"] = context.session_id
            if context.source_service:
                headers["X-Source-Service"] = context.source_service
        
        return headers
    
    def extract_context(self, headers: Dict[str, str]) -> Optional[RequestContext]:
        """Extract correlation context from incoming request headers"""
        correlation_id = headers.get("X-Correlation-ID")
        request_id = headers.get("X-Request-ID")
        user_id = headers.get("X-User-ID")
        session_id = headers.get("X-Session-ID")
        source_service = headers.get("X-Source-Service")
        
        if correlation_id:
            return self.create_request_context(
                correlation_id=correlation_id,
                request_id=request_id,
                user_id=user_id,
                session_id=session_id,
                source_service=source_service
            )
        
        return None
    
    def get_active_requests(self) -> List[RequestContext]:
        """Get all active request contexts"""
        with self._lock:
            return list(self._active_requests.values())
    
    def cleanup_request(self, correlation_id: str) -> None:
        """Clean up a completed request"""
        with self._lock:
            self._active_requests.pop(correlation_id, None)
    
    def cleanup_old_requests(self, max_age_seconds: int = 3600) -> None:
        """Clean up old request contexts"""
        current_time = time.time()
        to_remove = []
        
        with self._lock:
            for correlation_id, context in self._active_requests.items():
                if current_time - context.start_time > max_age_seconds:
                    to_remove.append(correlation_id)
            
            for correlation_id in to_remove:
                self._active_requests.pop(correlation_id, None)
        
        if to_remove:
            logger.info(f"Cleaned up {len(to_remove)} old request contexts")

# Global correlation manager instance
_correlation_manager: Optional[CorrelationManager] = None

def get_correlation_manager() -> CorrelationManager:
    """Get the global correlation manager instance"""
    global _correlation_manager
    if _correlation_manager is None:
        _correlation_manager = CorrelationManager()
    return _correlation_manager

# Convenience functions

def get_correlation_id() -> Optional[str]:
    """Get the current correlation ID"""
    return get_correlation_manager().get_correlation_id()

def set_correlation_id(correlation_id: str) -> None:
    """Set the correlation ID for the current context"""
    get_correlation_manager().set_correlation_id(correlation_id)

def get_request_context() -> Optional[RequestContext]:
    """Get the current request context"""
    return get_correlation_manager().get_request_context()

def set_request_context(context: RequestContext) -> None:
    """Set the request context for the current context"""
    get_correlation_manager().set_request_context(context)

# Context managers

@contextmanager
def correlation_context(correlation_id: Optional[str] = None):
    """Context manager for correlation ID"""
    manager = get_correlation_manager()
    
    if correlation_id is None:
        correlation_id = manager.generate_correlation_id()
    
    # Save previous context
    previous_correlation_id = manager.get_correlation_id()
    previous_context = manager.get_request_context()
    
    try:
        # Set new correlation ID
        manager.set_correlation_id(correlation_id)
        yield correlation_id
    finally:
        # Restore previous context
        if previous_correlation_id:
            manager.set_correlation_id(previous_correlation_id)
        if previous_context:
            manager.set_request_context(previous_context)

@contextmanager
def request_context(
    correlation_id: Optional[str] = None,
    user_id: Optional[str] = None,
    session_id: Optional[str] = None,
    source_service: Optional[str] = None,
    request_path: Optional[str] = None,
    request_method: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
):
    """Context manager for full request context"""
    manager = get_correlation_manager()
    
    # Create new context
    context = manager.create_request_context(
        correlation_id=correlation_id,
        user_id=user_id,
        session_id=session_id,
        source_service=source_service,
        request_path=request_path,
        request_method=request_method,
        metadata=metadata
    )
    
    # Save previous context
    previous_context = manager.get_request_context()
    
    try:
        # Set new context
        manager.set_request_context(context)
        yield context
    finally:
        # Clean up and restore
        manager.cleanup_request(context.correlation_id)
        if previous_context:
            manager.set_request_context(previous_context)

# Middleware integration helpers

class CorrelationMiddleware:
    """Middleware for handling correlation in web frameworks"""
    
    def __init__(self, correlation_manager: Optional[CorrelationManager] = None):
        self.correlation_manager = correlation_manager or get_correlation_manager()
    
    def process_request(self, headers: Dict[str, str], path: str, method: str) -> RequestContext:
        """Process incoming request and set up correlation context"""
        # Try to extract existing context
        context = self.correlation_manager.extract_context(headers)
        
        if not context:
            # Create new context
            context = self.correlation_manager.create_request_context(
                request_path=path,
                request_method=method
            )
        else:
            # Update with current request info
            context.request_path = path
            context.request_method = method
        
        # Set the context
        self.correlation_manager.set_request_context(context)
        
        return context
    
    def process_response(self, headers: Dict[str, str]) -> Dict[str, str]:
        """Process outgoing response and add correlation headers"""
        context = self.correlation_manager.get_request_context()
        
        if context:
            headers["X-Correlation-ID"] = context.correlation_id
            headers["X-Request-ID"] = context.request_id
        
        return headers
    
    def prepare_outgoing_request(self, headers: Dict[str, str]) -> Dict[str, str]:
        """Prepare headers for outgoing requests"""
        return self.correlation_manager.propagate_context(headers)

# Dependency-specific correlation utilities

class DependencyCorrelation:
    """Correlation utilities specific to dependency management"""
    
    def __init__(self, correlation_manager: Optional[CorrelationManager] = None):
        self.correlation_manager = correlation_manager or get_correlation_manager()
    
    @contextmanager
    def dependency_operation_context(
        self,
        operation: str,
        service: str,
        dependency: Optional[str] = None
    ):
        """Context manager for dependency operations"""
        context = self.correlation_manager.get_request_context()
        
        if not context:
            # Create new context for this operation
            context = self.correlation_manager.create_request_context(
                source_service="dependency-manager",
                metadata={
                    "operation": operation,
                    "service": service,
                    "dependency": dependency
                }
            )
            self.correlation_manager.set_request_context(context)
        else:
            # Add operation metadata to existing context
            context.metadata.update({
                "operation": operation,
                "service": service,
                "dependency": dependency
            })
        
        # Add to tracing span
        current_span = get_current_span()
        if current_span:
            current_span.set_attribute("dependency.operation", operation)
            current_span.set_attribute("dependency.service", service)
            if dependency:
                current_span.set_attribute("dependency.target", dependency)
        
        try:
            yield context
        finally:
            # Clean up operation-specific metadata
            if "operation" in context.metadata:
                del context.metadata["operation"]
            if "service" in context.metadata:
                del context.metadata["service"]
            if "dependency" in context.metadata:
                del context.metadata["dependency"]
    
    def correlate_prediction(
        self,
        service: str,
        prediction_type: str,
        correlation_id: Optional[str] = None
    ) -> str:
        """Create correlation for prediction operations"""
        if not correlation_id:
            correlation_id = self.correlation_manager.generate_correlation_id()
        
        context = self.correlation_manager.create_request_context(
            correlation_id=correlation_id,
            source_service="prediction-engine",
            metadata={
                "prediction_service": service,
                "prediction_type": prediction_type
            }
        )
        
        self.correlation_manager.set_request_context(context)
        return correlation_id
    
    def correlate_simulation(
        self,
        scenario: str,
        failed_services: List[str],
        correlation_id: Optional[str] = None
    ) -> str:
        """Create correlation for simulation operations"""
        if not correlation_id:
            correlation_id = self.correlation_manager.generate_correlation_id()
        
        context = self.correlation_manager.create_request_context(
            correlation_id=correlation_id,
            source_service="simulation-engine",
            metadata={
                "simulation_scenario": scenario,
                "failed_services": failed_services,
                "service_count": len(failed_services)
            }
        )
        
        self.correlation_manager.set_request_context(context)
        return correlation_id
    
    def get_operation_chain(self) -> List[str]:
        """Get the chain of operations for the current request"""
        context = self.correlation_manager.get_request_context()
        if not context:
            return []
        
        # This would be enhanced to track the actual operation chain
        # For now, return basic info
        operations = []
        if "operation" in context.metadata:
            operations.append(context.metadata["operation"])
        
        return operations

# Logging integration

class CorrelatedLogger:
    """Logger that automatically includes correlation information"""
    
    def __init__(self, logger: logging.Logger, correlation_manager: Optional[CorrelationManager] = None):
        self.logger = logger
        self.correlation_manager = correlation_manager or get_correlation_manager()
    
    def _get_correlation_extra(self) -> Dict[str, Any]:
        """Get correlation information for logging"""
        extra = {}
        
        correlation_id = self.correlation_manager.get_correlation_id()
        if correlation_id:
            extra["correlation_id"] = correlation_id
        
        context = self.correlation_manager.get_request_context()
        if context:
            extra["request_id"] = context.request_id
            if context.user_id:
                extra["user_id"] = context.user_id
            if context.session_id:
                extra["session_id"] = context.session_id
            if context.source_service:
                extra["source_service"] = context.source_service
        
        return extra
    
    def debug(self, msg: str, *args, **kwargs) -> None:
        """Log debug message with correlation info"""
        extra = kwargs.get("extra", {})
        extra.update(self._get_correlation_extra())
        kwargs["extra"] = extra
        self.logger.debug(msg, *args, **kwargs)
    
    def info(self, msg: str, *args, **kwargs) -> None:
        """Log info message with correlation info"""
        extra = kwargs.get("extra", {})
        extra.update(self._get_correlation_extra())
        kwargs["extra"] = extra
        self.logger.info(msg, *args, **kwargs)
    
    def warning(self, msg: str, *args, **kwargs) -> None:
        """Log warning message with correlation info"""
        extra = kwargs.get("extra", {})
        extra.update(self._get_correlation_extra())
        kwargs["extra"] = extra
        self.logger.warning(msg, *args, **kwargs)
    
    def error(self, msg: str, *args, **kwargs) -> None:
        """Log error message with correlation info"""
        extra = kwargs.get("extra", {})
        extra.update(self._get_correlation_extra())
        kwargs["extra"] = extra
        self.logger.error(msg, *args, **kwargs)
    
    def critical(self, msg: str, *args, **kwargs) -> None:
        """Log critical message with correlation info"""
        extra = kwargs.get("extra", {})
        extra.update(self._get_correlation_extra())
        kwargs["extra"] = extra
        self.logger.critical(msg, *args, **kwargs)

def get_correlated_logger(name: str) -> CorrelatedLogger:
    """Get a logger with automatic correlation information"""
    return CorrelatedLogger(logging.getLogger(name))