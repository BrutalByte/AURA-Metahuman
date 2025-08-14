"""
AURA Middleware Components
Middleware for correlation ID tracking, structured logging, and error handling
"""

import time
import uuid
from typing import Callable, Optional, Dict, Any
from fastapi import Request, Response, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from .structured_logging import (
    get_logger, 
    CorrelationContext, 
    set_correlation_context,
    get_correlation_context
)
from .error_handler import handle_error, ErrorSeverity, ErrorCategory

class CorrelationMiddleware(BaseHTTPMiddleware):
    """Middleware to handle correlation ID tracking across requests"""
    
    def __init__(
        self, 
        app: ASGIApp,
        service_name: str,
        correlation_header: str = "X-Correlation-ID",
        request_header: str = "X-Request-ID",
        user_header: str = "X-User-ID",
        session_header: str = "X-Session-ID"
    ):
        super().__init__(app)
        self.service_name = service_name
        self.correlation_header = correlation_header
        self.request_header = request_header
        self.user_header = user_header
        self.session_header = session_header
        self.logger = get_logger(f"{service_name}_middleware")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request with correlation context"""
        start_time = time.time()
        
        # Extract or generate correlation IDs
        correlation_id = request.headers.get(self.correlation_header)
        request_id = request.headers.get(self.request_header)
        user_id = request.headers.get(self.user_header)
        session_id = request.headers.get(self.session_header)
        
        # Generate IDs if not provided
        if not correlation_id:
            correlation_id = f"corr_{uuid.uuid4().hex[:12]}"
        if not request_id:
            request_id = f"req_{uuid.uuid4().hex[:8]}"
        
        # Set correlation context
        with CorrelationContext(
            correlation_id=correlation_id,
            request_id=request_id,
            user_id=user_id,
            session_id=session_id
        ):
            # Log request start
            self.logger.info(
                f"Request started: {request.method} {request.url.path}",
                method=request.method,
                path=request.url.path,
                query_params=dict(request.query_params),
                client_ip=request.client.host if request.client else None,
                user_agent=request.headers.get("user-agent")
            )
            
            try:
                # Process request
                response = await call_next(request)
                
                # Calculate processing time
                process_time = time.time() - start_time
                
                # Add correlation headers to response
                response.headers[self.correlation_header] = correlation_id
                response.headers[self.request_header] = request_id
                response.headers["X-Process-Time"] = str(process_time)
                
                # Log successful response
                self.logger.info(
                    f"Request completed: {request.method} {request.url.path}",
                    method=request.method,
                    path=request.url.path,
                    status_code=response.status_code,
                    process_time=process_time
                )
                
                return response
                
            except Exception as e:
                # Calculate processing time for error case
                process_time = time.time() - start_time
                
                # Handle error with structured logging
                error = handle_error(
                    exception=e,
                    severity=ErrorSeverity.HIGH,
                    category=ErrorCategory.SERVICE,
                    service=self.service_name,
                    auto_recover=False,
                    method=request.method,
                    path=request.url.path,
                    process_time=process_time
                )
                
                # Log error
                self.logger.error(
                    f"Request failed: {request.method} {request.url.path}",
                    method=request.method,
                    path=request.url.path,
                    error_id=error.error_id,
                    error_message=str(e),
                    process_time=process_time
                )
                
                # Return error response with correlation headers
                error_response = JSONResponse(
                    status_code=500,
                    content={
                        "error": "Internal Server Error",
                        "error_id": error.error_id,
                        "correlation_id": correlation_id,
                        "request_id": request_id,
                        "message": str(e) if self.service_name != "production" else "An error occurred"
                    }
                )
                
                error_response.headers[self.correlation_header] = correlation_id
                error_response.headers[self.request_header] = request_id
                error_response.headers["X-Process-Time"] = str(process_time)
                
                return error_response

class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for detailed request/response logging"""
    
    def __init__(
        self, 
        app: ASGIApp,
        service_name: str,
        log_request_body: bool = False,
        log_response_body: bool = False,
        max_body_size: int = 1024
    ):
        super().__init__(app)
        self.service_name = service_name
        self.log_request_body = log_request_body
        self.log_response_body = log_response_body
        self.max_body_size = max_body_size
        self.logger = get_logger(f"{service_name}_request_logger")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Log detailed request/response information"""
        
        # Log request details
        request_data = {
            "method": request.method,
            "url": str(request.url),
            "headers": dict(request.headers),
            "path_params": request.path_params,
            "query_params": dict(request.query_params)
        }
        
        # Optionally log request body
        if self.log_request_body and request.method in ["POST", "PUT", "PATCH"]:
            try:
                body = await request.body()
                if len(body) <= self.max_body_size:
                    request_data["body"] = body.decode('utf-8')
                else:
                    request_data["body"] = f"<body too large: {len(body)} bytes>"
            except Exception as e:
                request_data["body_error"] = str(e)
        
        self.logger.debug("Incoming request", **request_data)
        
        # Process request
        response = await call_next(request)
        
        # Log response details
        response_data = {
            "status_code": response.status_code,
            "headers": dict(response.headers)
        }
        
        # Optionally log response body
        if self.log_response_body and hasattr(response, 'body'):
            try:
                if hasattr(response.body, '__len__') and len(response.body) <= self.max_body_size:
                    response_data["body"] = response.body.decode('utf-8') if isinstance(response.body, bytes) else str(response.body)
                else:
                    response_data["body"] = f"<body too large or not accessible>"
            except Exception as e:
                response_data["body_error"] = str(e)
        
        self.logger.debug("Outgoing response", **response_data)
        
        return response

class PerformanceMiddleware(BaseHTTPMiddleware):
    """Middleware for performance monitoring and metrics"""
    
    def __init__(
        self, 
        app: ASGIApp,
        service_name: str,
        slow_request_threshold: float = 1.0
    ):
        super().__init__(app)
        self.service_name = service_name
        self.slow_request_threshold = slow_request_threshold
        self.logger = get_logger(f"{service_name}_performance")
        
        # Performance metrics
        self.metrics = {
            "total_requests": 0,
            "slow_requests": 0,
            "error_requests": 0,
            "total_time": 0.0,
            "by_endpoint": {}
        }
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Monitor request performance"""
        start_time = time.time()
        endpoint = f"{request.method} {request.url.path}"
        
        try:
            response = await call_next(request)
            process_time = time.time() - start_time
            
            # Update metrics
            self.metrics["total_requests"] += 1
            self.metrics["total_time"] += process_time
            
            if endpoint not in self.metrics["by_endpoint"]:
                self.metrics["by_endpoint"][endpoint] = {
                    "count": 0,
                    "total_time": 0.0,
                    "slow_count": 0,
                    "error_count": 0
                }
            
            endpoint_metrics = self.metrics["by_endpoint"][endpoint]
            endpoint_metrics["count"] += 1
            endpoint_metrics["total_time"] += process_time
            
            # Check for slow requests
            if process_time > self.slow_request_threshold:
                self.metrics["slow_requests"] += 1
                endpoint_metrics["slow_count"] += 1
                
                self.logger.warning(
                    f"Slow request detected: {endpoint}",
                    process_time=process_time,
                    threshold=self.slow_request_threshold,
                    endpoint=endpoint
                )
            
            # Log performance metrics
            self.logger.debug(
                f"Request performance: {endpoint}",
                process_time=process_time,
                endpoint=endpoint,
                status_code=response.status_code
            )
            
            return response
            
        except Exception as e:
            process_time = time.time() - start_time
            
            # Update error metrics
            self.metrics["error_requests"] += 1
            if endpoint in self.metrics["by_endpoint"]:
                self.metrics["by_endpoint"][endpoint]["error_count"] += 1
            
            self.logger.error(
                f"Request error: {endpoint}",
                process_time=process_time,
                endpoint=endpoint,
                error=str(e)
            )
            
            raise
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get performance metrics"""
        avg_time = (
            self.metrics["total_time"] / self.metrics["total_requests"] 
            if self.metrics["total_requests"] > 0 else 0
        )
        
        return {
            **self.metrics,
            "average_time": avg_time,
            "slow_request_percentage": (
                (self.metrics["slow_requests"] / self.metrics["total_requests"]) * 100
                if self.metrics["total_requests"] > 0 else 0
            ),
            "error_percentage": (
                (self.metrics["error_requests"] / self.metrics["total_requests"]) * 100
                if self.metrics["total_requests"] > 0 else 0
            )
        }

def setup_middleware(app, service_name: str, enable_detailed_logging: bool = False):
    """Setup all middleware for a FastAPI application"""
    
    # Add performance monitoring
    app.add_middleware(PerformanceMiddleware, service_name=service_name)
    
    # Add detailed logging if enabled
    if enable_detailed_logging:
        app.add_middleware(
            LoggingMiddleware, 
            service_name=service_name,
            log_request_body=True,
            log_response_body=False  # Usually too verbose
        )
    
    # Add correlation ID tracking (should be last to wrap everything)
    app.add_middleware(CorrelationMiddleware, service_name=service_name)
    
    return app

# gRPC interceptor for correlation context
class CorrelationInterceptor:
    """gRPC interceptor for correlation ID handling"""
    
    def __init__(self, service_name: str):
        self.service_name = service_name
        self.logger = get_logger(f"{service_name}_grpc")
    
    def intercept_service(self, continuation, handler_call_details):
        """Intercept gRPC service calls"""
        
        def wrapper(request, context):
            # Extract correlation context from metadata
            metadata = dict(context.invocation_metadata())
            
            correlation_id = metadata.get('correlation-id')
            request_id = metadata.get('request-id')
            user_id = metadata.get('user-id')
            session_id = metadata.get('session-id')
            
            # Generate IDs if not provided
            if not correlation_id:
                correlation_id = f"grpc_corr_{uuid.uuid4().hex[:12]}"
            if not request_id:
                request_id = f"grpc_req_{uuid.uuid4().hex[:8]}"
            
            # Set correlation context
            with CorrelationContext(
                correlation_id=correlation_id,
                request_id=request_id,
                user_id=user_id,
                session_id=session_id
            ):
                start_time = time.time()
                
                self.logger.info(
                    f"gRPC call started: {handler_call_details.method}",
                    method=handler_call_details.method,
                    service=self.service_name
                )
                
                try:
                    # Process the request
                    response = continuation(request, context)
                    
                    process_time = time.time() - start_time
                    
                    self.logger.info(
                        f"gRPC call completed: {handler_call_details.method}",
                        method=handler_call_details.method,
                        service=self.service_name,
                        process_time=process_time
                    )
                    
                    return response
                    
                except Exception as e:
                    process_time = time.time() - start_time
                    
                    # Handle error
                    error = handle_error(
                        exception=e,
                        severity=ErrorSeverity.HIGH,
                        category=ErrorCategory.SERVICE,
                        service=self.service_name,
                        method=handler_call_details.method,
                        process_time=process_time
                    )
                    
                    self.logger.error(
                        f"gRPC call failed: {handler_call_details.method}",
                        method=handler_call_details.method,
                        service=self.service_name,
                        error_id=error.error_id,
                        process_time=process_time
                    )
                    
                    raise
        
        return wrapper