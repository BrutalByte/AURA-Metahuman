#!/usr/bin/env python3
"""
Standardized error handling for AURA services.
Provides consistent error logging, response formatting, and monitoring integration.
"""

import logging
import traceback
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, Union
from enum import Enum
import grpc
from fastapi import HTTPException
from fastapi.responses import JSONResponse


class ErrorSeverity(Enum):
    """Error severity levels for monitoring and alerting."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(Enum):
    """Error categories for classification and handling."""
    VALIDATION = "validation"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    RESOURCE_NOT_FOUND = "resource_not_found"
    EXTERNAL_SERVICE = "external_service"
    DATABASE = "database"
    NETWORK = "network"
    INTERNAL = "internal"
    CONFIGURATION = "configuration"


class ServiceError(Exception):
    """Base exception for service errors with structured information."""
    
    def __init__(
        self,
        message: str,
        category: ErrorCategory,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        details: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
        cause: Optional[Exception] = None
    ):
        super().__init__(message)
        self.message = message
        self.category = category
        self.severity = severity
        self.details = details or {}
        self.correlation_id = correlation_id or str(uuid.uuid4())
        self.cause = cause
        self.timestamp = datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert error to dictionary for logging and responses."""
        return {
            "error_id": self.correlation_id,
            "message": self.message,
            "category": self.category.value,
            "severity": self.severity.value,
            "details": self.details,
            "timestamp": self.timestamp.isoformat(),
            "cause": str(self.cause) if self.cause else None
        }


class ErrorHandler:
    """Centralized error handler for services."""
    
    def __init__(self, service_name: str, logger: Optional[logging.Logger] = None):
        self.service_name = service_name
        self.logger = logger or logging.getLogger(service_name)
    
    def handle_error(
        self,
        error: Union[Exception, ServiceError],
        context: str = "",
        **kwargs
    ) -> ServiceError:
        """
        Handle and log an error with proper formatting.
        
        Args:
            error: The exception or ServiceError to handle
            context: Additional context about where the error occurred
            **kwargs: Additional details to include
        
        Returns:
            ServiceError: Standardized error object
        """
        if isinstance(error, ServiceError):
            service_error = error
        else:
            # Convert generic exception to ServiceError
            service_error = ServiceError(
                message=str(error),
                category=self._categorize_error(error),
                severity=self._assess_severity(error),
                details=kwargs,
                cause=error
            )
        
        # Add context if provided
        if context:
            service_error.details["context"] = context
            service_error.details["service"] = self.service_name
        
        # Log the error
        self._log_error(service_error)
        
        return service_error
    
    def _categorize_error(self, error: Exception) -> ErrorCategory:
        """Automatically categorize errors based on type."""
        error_type = type(error).__name__
        
        if "validation" in error_type.lower() or "invalid" in str(error).lower():
            return ErrorCategory.VALIDATION
        elif "connection" in error_type.lower() or "network" in error_type.lower():
            return ErrorCategory.NETWORK
        elif "database" in error_type.lower() or "sql" in error_type.lower():
            return ErrorCategory.DATABASE
        elif "auth" in error_type.lower():
            return ErrorCategory.AUTHENTICATION
        elif "not found" in str(error).lower():
            return ErrorCategory.RESOURCE_NOT_FOUND
        else:
            return ErrorCategory.INTERNAL
    
    def _assess_severity(self, error: Exception) -> ErrorSeverity:
        """Automatically assess error severity."""
        error_str = str(error).lower()
        
        if any(keyword in error_str for keyword in ["critical", "fatal", "security"]):
            return ErrorSeverity.CRITICAL
        elif any(keyword in error_str for keyword in ["connection", "database", "timeout"]):
            return ErrorSeverity.HIGH
        elif any(keyword in error_str for keyword in ["validation", "not found"]):
            return ErrorSeverity.LOW
        else:
            return ErrorSeverity.MEDIUM
    
    def _log_error(self, error: ServiceError):
        """Log error with appropriate level and formatting."""
        log_data = error.to_dict()
        log_message = f"[{error.correlation_id}] {error.message}"
        
        if error.severity == ErrorSeverity.CRITICAL:
            self.logger.critical(log_message, extra=log_data)
        elif error.severity == ErrorSeverity.HIGH:
            self.logger.error(log_message, extra=log_data)
        elif error.severity == ErrorSeverity.MEDIUM:
            self.logger.warning(log_message, extra=log_data)
        else:
            self.logger.info(log_message, extra=log_data)
        
        # Log stack trace for internal errors
        if error.category == ErrorCategory.INTERNAL and error.cause:
            self.logger.debug(f"Stack trace for {error.correlation_id}:", 
                            exc_info=error.cause)


def create_http_error_response(error: ServiceError) -> JSONResponse:
    """Create standardized HTTP error response."""
    status_code_map = {
        ErrorCategory.VALIDATION: 400,
        ErrorCategory.AUTHENTICATION: 401,
        ErrorCategory.AUTHORIZATION: 403,
        ErrorCategory.RESOURCE_NOT_FOUND: 404,
        ErrorCategory.EXTERNAL_SERVICE: 502,
        ErrorCategory.DATABASE: 503,
        ErrorCategory.NETWORK: 503,
        ErrorCategory.CONFIGURATION: 500,
        ErrorCategory.INTERNAL: 500,
    }
    
    status_code = status_code_map.get(error.category, 500)
    
    response_data = {
        "error": {
            "id": error.correlation_id,
            "message": error.message,
            "category": error.category.value,
            "timestamp": error.timestamp.isoformat()
        }
    }
    
    # Include details for non-production environments
    if error.details and error.severity != ErrorSeverity.CRITICAL:
        response_data["error"]["details"] = error.details
    
    return JSONResponse(
        status_code=status_code,
        content=response_data,
        headers={"X-Error-ID": error.correlation_id}
    )


def create_grpc_error(error: ServiceError) -> grpc.StatusCode:
    """Convert ServiceError to appropriate gRPC status code."""
    status_map = {
        ErrorCategory.VALIDATION: grpc.StatusCode.INVALID_ARGUMENT,
        ErrorCategory.AUTHENTICATION: grpc.StatusCode.UNAUTHENTICATED,
        ErrorCategory.AUTHORIZATION: grpc.StatusCode.PERMISSION_DENIED,
        ErrorCategory.RESOURCE_NOT_FOUND: grpc.StatusCode.NOT_FOUND,
        ErrorCategory.EXTERNAL_SERVICE: grpc.StatusCode.UNAVAILABLE,
        ErrorCategory.DATABASE: grpc.StatusCode.UNAVAILABLE,
        ErrorCategory.NETWORK: grpc.StatusCode.UNAVAILABLE,
        ErrorCategory.CONFIGURATION: grpc.StatusCode.INTERNAL,
        ErrorCategory.INTERNAL: grpc.StatusCode.INTERNAL,
    }
    
    return status_map.get(error.category, grpc.StatusCode.INTERNAL)


# Decorator for automatic error handling
def handle_service_errors(error_handler: ErrorHandler):
    """Decorator to automatically handle service errors."""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except ServiceError:
                raise  # Re-raise ServiceErrors as-is
            except Exception as e:
                service_error = error_handler.handle_error(e, context=func.__name__)
                raise service_error
        
        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except ServiceError:
                raise  # Re-raise ServiceErrors as-is
            except Exception as e:
                service_error = error_handler.handle_error(e, context=func.__name__)
                raise service_error
        
        # Return appropriate wrapper based on function type
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator