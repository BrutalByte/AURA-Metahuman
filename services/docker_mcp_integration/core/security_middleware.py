"""Security middleware for Docker MCP Integration API."""

import asyncio
import time
from typing import Callable, Dict, Any, Optional
from fastapi import Request, Response, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
import structlog

from .security_manager import SecurityManager, SecurityContext, AuthenticationMethod

logger = structlog.get_logger(__name__)


class SecurityMiddleware(BaseHTTPMiddleware):
    """Security middleware for API requests."""
    
    def __init__(self, app, security_manager: SecurityManager):
        super().__init__(app)
        self.security_manager = security_manager
        self.security_bearer = HTTPBearer(auto_error=False)
        
        # Paths that don't require authentication
        self.public_paths = {
            "/health",
            "/metrics",
            "/docs",
            "/openapi.json",
            "/redoc"
        }
        
        # Rate limiting storage
        self.request_counts: Dict[str, list] = {}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request through security middleware."""
        
        start_time = time.time()
        client_ip = self._get_client_ip(request)
        
        # Skip security for public paths
        if request.url.path in self.public_paths:
            response = await call_next(request)
            return self._add_security_headers(response)
        
        try:
            # Authenticate request
            security_context = await self._authenticate_request(request, client_ip)
            
            if not security_context:
                logger.warning("Authentication failed", 
                             path=request.url.path, client_ip=client_ip)
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required"
                )
            
            # Add security context to request state
            request.state.security_context = security_context
            
            # Check rate limits
            if not self._check_rate_limits(client_ip):
                logger.warning("Rate limit exceeded", 
                             client_ip=client_ip, path=request.url.path)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded"
                )
            
            # Validate request
            await self._validate_request(request, security_context)
            
            # Process request
            response = await call_next(request)
            
            # Add security headers
            response = self._add_security_headers(response)
            
            # Log successful request
            processing_time = time.time() - start_time
            logger.info("Request processed successfully",
                       path=request.url.path,
                       method=request.method,
                       client_ip=client_ip,
                       user_id=security_context.user_id,
                       processing_time=processing_time)
            
            return response
            
        except HTTPException:
            # Re-raise HTTP exceptions
            raise
            
        except Exception as e:
            logger.error("Security middleware error",
                        path=request.url.path,
                        client_ip=client_ip,
                        error=str(e))
            
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal security error"
            )

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address from request."""
        
        # Check for forwarded headers (reverse proxy)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # Fallback to direct connection
        if hasattr(request.client, "host"):
            return request.client.host
        
        return "unknown"

    async def _authenticate_request(self, request: Request, client_ip: str) -> Optional[SecurityContext]:
        """Authenticate incoming request."""
        
        # Extract headers
        headers = dict(request.headers)
        
        # Use security manager for authentication
        return self.security_manager.authenticate_request(headers, client_ip)

    def _check_rate_limits(self, client_ip: str) -> bool:
        """Check if client is within rate limits."""
        
        if not self.security_manager.config.enable_rate_limiting:
            return True
        
        current_time = time.time()
        
        # Initialize client tracking
        if client_ip not in self.request_counts:
            self.request_counts[client_ip] = []
        
        # Clean old requests (older than 1 hour)
        self.request_counts[client_ip] = [
            req_time for req_time in self.request_counts[client_ip]
            if current_time - req_time < 3600  # 1 hour
        ]
        
        # Check minute limit
        recent_requests = [
            req_time for req_time in self.request_counts[client_ip]
            if current_time - req_time < 60  # 1 minute
        ]
        
        if len(recent_requests) >= self.security_manager.config.max_requests_per_minute:
            return False
        
        # Check hour limit
        if len(self.request_counts[client_ip]) >= self.security_manager.config.max_requests_per_hour:
            return False
        
        # Record current request
        self.request_counts[client_ip].append(current_time)
        
        return True

    async def _validate_request(self, request: Request, context: SecurityContext):
        """Validate request parameters and content."""
        
        # Validate request size
        content_length = request.headers.get("content-length")
        if content_length:
            size = int(content_length)
            max_size = 10 * 1024 * 1024  # 10MB
            if size > max_size:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"Request too large: {size} bytes (max: {max_size})"
                )
        
        # Validate content type for POST/PUT requests
        if request.method in ["POST", "PUT", "PATCH"]:
            content_type = request.headers.get("content-type", "")
            if not content_type.startswith("application/json"):
                raise HTTPException(
                    status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                    detail="Only application/json content type is supported"
                )
        
        # Validate user agent
        user_agent = request.headers.get("user-agent", "")
        if not user_agent or len(user_agent) > 500:
            logger.warning("Suspicious user agent", 
                          user_agent=user_agent[:100], client_ip=context.client_ip)
        
        # Check for suspicious headers
        suspicious_headers = [
            "x-forwarded-host", "x-forwarded-server", "x-forwarded-proto"
        ]
        
        for header in suspicious_headers:
            if header in request.headers:
                logger.warning("Suspicious header detected", 
                              header=header, value=request.headers[header][:100])

    def _add_security_headers(self, response: Response) -> Response:
        """Add security headers to response."""
        
        security_headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
            "Content-Security-Policy": "default-src 'self'",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
            "X-Permitted-Cross-Domain-Policies": "none"
        }
        
        for header, value in security_headers.items():
            response.headers[header] = value
        
        return response


class SecurityDependency:
    """FastAPI dependency for security context."""
    
    def __init__(self, security_manager: SecurityManager):
        self.security_manager = security_manager

    async def __call__(self, request: Request) -> SecurityContext:
        """Get security context from request."""
        
        if not hasattr(request.state, "security_context"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Security context not available"
            )
        
        return request.state.security_context


class OperationAuthorizer:
    """Authorizer for specific operations."""
    
    def __init__(self, security_manager: SecurityManager, operation: str):
        self.security_manager = security_manager
        self.operation = operation

    async def __call__(self, 
                      request: Request,
                      security_context: SecurityContext = None) -> SecurityContext:
        """Authorize operation for security context."""
        
        if not security_context:
            security_context = getattr(request.state, "security_context", None)
        
        if not security_context:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required"
            )
        
        # Extract resource from request path
        resource = self._extract_resource(request)
        
        # Check authorization
        if not self.security_manager.authorize_operation(
            security_context, self.operation, resource
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation '{self.operation}' not authorized"
            )
        
        return security_context

    def _extract_resource(self, request: Request) -> str:
        """Extract resource identifier from request."""
        
        # Extract from path parameters
        path_params = getattr(request, "path_params", {})
        
        if "container_id" in path_params:
            return f"container:{path_params['container_id']}"
        elif "image_id" in path_params:
            return f"image:{path_params['image_id']}"
        elif "network_id" in path_params:
            return f"network:{path_params['network_id']}"
        elif "volume_id" in path_params:
            return f"volume:{path_params['volume_id']}"
        else:
            return "docker"


def create_operation_authorizer(security_manager: SecurityManager, operation: str):
    """Create operation authorizer dependency."""
    return OperationAuthorizer(security_manager, operation)


class SecurityEventLogger:
    """Logger for security events."""
    
    def __init__(self, security_manager: SecurityManager):
        self.security_manager = security_manager

    async def log_api_access(self, 
                           request: Request, 
                           response: Response,
                           context: SecurityContext,
                           processing_time: float):
        """Log API access event."""
        
        event_data = {
            "event_type": "api_access",
            "method": request.method,
            "path": str(request.url.path),
            "status_code": response.status_code,
            "processing_time": processing_time,
            "user_agent": request.headers.get("user-agent", ""),
            "content_length": request.headers.get("content-length", "0")
        }
        
        severity = "info"
        if response.status_code >= 400:
            severity = "warning"
        if response.status_code >= 500:
            severity = "error"
        
        self.security_manager._log_security_event(
            "api_access",
            severity,
            f"{request.method} {request.url.path} - {response.status_code}",
            context,
            event_data
        )

    async def log_security_violation(self,
                                   request: Request,
                                   context: SecurityContext,
                                   violation_type: str,
                                   details: str):
        """Log security violation."""
        
        event_data = {
            "violation_type": violation_type,
            "method": request.method,
            "path": str(request.url.path),
            "details": details,
            "user_agent": request.headers.get("user-agent", "")
        }
        
        self.security_manager._log_security_event(
            "security_violation",
            "high",
            f"Security violation: {violation_type} - {details}",
            context,
            event_data
        )


def setup_security_middleware(app, security_manager: SecurityManager):
    """Setup security middleware for FastAPI app."""
    
    # Add security middleware
    app.add_middleware(SecurityMiddleware, security_manager=security_manager)
    
    # Create security dependencies
    security_dependency = SecurityDependency(security_manager)
    event_logger = SecurityEventLogger(security_manager)
    
    return {
        "security_dependency": security_dependency,
        "event_logger": event_logger,
        "create_authorizer": lambda op: create_operation_authorizer(security_manager, op)
    }