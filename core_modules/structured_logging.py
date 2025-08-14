"""
AURA Structured Logging System
Provides consistent, structured logging across all AURA components with correlation tracking
"""

import logging
import json
import time
import threading
from typing import Dict, Any, Optional, Union
from datetime import datetime
from contextvars import ContextVar
import uuid


# Context variable for correlation tracking
_correlation_context: ContextVar[Dict[str, Any]] = ContextVar('correlation_context', default={})


class CorrelationContext:
    """Context manager for correlation tracking"""
    
    def __init__(self, correlation_id: Optional[str] = None, **context):
        self.correlation_id = correlation_id or str(uuid.uuid4())
        self.context = context
        self.previous_context = None
    
    def __enter__(self):
        self.previous_context = _correlation_context.get({})
        new_context = self.previous_context.copy()
        new_context['correlation_id'] = self.correlation_id
        new_context.update(self.context)
        _correlation_context.set(new_context)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        _correlation_context.set(self.previous_context or {})


class CorrelationManager:
    """Manages correlation IDs and context across service calls"""
    
    @staticmethod
    def set_correlation_id(correlation_id: str):
        """Set correlation ID for current context"""
        context = _correlation_context.get({})
        context['correlation_id'] = correlation_id
        _correlation_context.set(context)
    
    @staticmethod
    def get_correlation_id() -> Optional[str]:
        """Get correlation ID from current context"""
        context = _correlation_context.get({})
        return context.get('correlation_id')
    
    @staticmethod
    def generate_correlation_id() -> str:
        """Generate a new correlation ID"""
        return str(uuid.uuid4())
    
    @staticmethod
    def set_correlation_context(context: Dict[str, Any]):
        """Set entire correlation context"""
        _correlation_context.set(context)
    
    @staticmethod
    def get_correlation_context() -> Dict[str, Any]:
        """Get entire correlation context"""
        return _correlation_context.get({})
    
    @staticmethod
    def clear_correlation_context():
        """Clear correlation context"""
        _correlation_context.set({})


class StructuredFormatter(logging.Formatter):
    """Custom formatter for structured logging"""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as structured JSON"""
        
        # Base log structure
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # Add correlation ID if available
        correlation_id = CorrelationManager.get_correlation_id()
        if correlation_id:
            log_entry['correlation_id'] = correlation_id
        
        # Add any extra fields from the log record
        extra_fields = {}
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname', 
                          'filename', 'module', 'lineno', 'funcName', 'created', 
                          'msecs', 'relativeCreated', 'thread', 'threadName', 
                          'processName', 'process', 'getMessage', 'exc_info', 
                          'exc_text', 'stack_info']:
                extra_fields[key] = value
        
        if extra_fields:
            log_entry['extra'] = extra_fields
        
        # Add exception info if present
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
        
        return json.dumps(log_entry, default=str, ensure_ascii=False)


class StructuredLogger:
    """Structured logger wrapper with additional functionality"""
    
    def __init__(self, name: str, component: str = "unknown"):
        self.logger = logging.getLogger(name)
        self.component = component
        
        # Set up structured formatter if not already configured
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(StructuredFormatter())
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)
    
    def _log_with_context(self, level: int, message: str, **kwargs):
        """Log message with additional context"""
        extra = {
            'component': self.component,
            **kwargs
        }
        self.logger.log(level, message, extra=extra)
    
    def debug(self, message: str, **kwargs):
        """Log debug message"""
        self._log_with_context(logging.DEBUG, message, **kwargs)
    
    def info(self, message: str, **kwargs):
        """Log info message"""
        self._log_with_context(logging.INFO, message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        """Log warning message"""
        self._log_with_context(logging.WARNING, message, **kwargs)
    
    def error(self, message: str, **kwargs):
        """Log error message"""
        self._log_with_context(logging.ERROR, message, **kwargs)
    
    def critical(self, message: str, **kwargs):
        """Log critical message"""
        self._log_with_context(logging.CRITICAL, message, **kwargs)
    
    def exception(self, message: str, **kwargs):
        """Log exception with traceback"""
        extra = {
            'component': self.component,
            **kwargs
        }
        self.logger.exception(message, extra=extra)


# Global logger registry
_logger_registry: Dict[str, StructuredLogger] = {}
_registry_lock = threading.Lock()


def get_structured_logger(name: str, component: str = "unknown") -> StructuredLogger:
    """Get or create a structured logger"""
    logger_key = f"{component}.{name}"
    
    with _registry_lock:
        if logger_key not in _logger_registry:
            _logger_registry[logger_key] = StructuredLogger(logger_key, component)
        
        return _logger_registry[logger_key]


def configure_logging(level: str = "INFO", 
                     format_type: str = "structured",
                     log_file: Optional[str] = None):
    """Configure global logging settings"""
    
    # Set logging level
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.getLogger().setLevel(numeric_level)
    
    # Clear existing handlers
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Add console handler
    console_handler = logging.StreamHandler()
    
    if format_type == "structured":
        console_handler.setFormatter(StructuredFormatter())
    else:
        console_handler.setFormatter(
            logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        )
    
    root_logger.addHandler(console_handler)
    
    # Add file handler if specified
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(StructuredFormatter())
        root_logger.addHandler(file_handler)


# Context manager for correlation tracking
class correlation_context:
    """Context manager for correlation tracking"""
    
    def __init__(self, correlation_id: Optional[str] = None, **context):
        self.correlation_id = correlation_id or CorrelationManager.generate_correlation_id()
        self.context = context
        self.previous_context = None
    
    def __enter__(self):
        self.previous_context = CorrelationManager.get_correlation_context()
        
        new_context = {
            'correlation_id': self.correlation_id,
            **self.context
        }
        CorrelationManager.set_correlation_context(new_context)
        
        return self.correlation_id
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.previous_context is not None:
            CorrelationManager.set_correlation_context(self.previous_context)
        else:
            CorrelationManager.clear_correlation_context()


# Decorator for automatic correlation tracking
def with_correlation(correlation_id: Optional[str] = None):
    """Decorator to automatically track correlation across function calls"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            with correlation_context(correlation_id):
                return func(*args, **kwargs)
        return wrapper
    return decorator


# Performance logging utilities
class PerformanceLogger:
    """Logger for performance metrics"""
    
    def __init__(self, component: str):
        self.logger = get_structured_logger("performance", component)
    
    def log_operation_time(self, operation: str, duration: float, **kwargs):
        """Log operation execution time"""
        self.logger.info(
            f"Operation completed: {operation}",
            operation=operation,
            duration_seconds=duration,
            **kwargs
        )
    
    def log_resource_usage(self, resource_type: str, usage: Union[int, float], **kwargs):
        """Log resource usage"""
        self.logger.info(
            f"Resource usage: {resource_type}",
            resource_type=resource_type,
            usage=usage,
            **kwargs
        )


# Error logging utilities
class ErrorLogger:
    """Logger for error tracking and analysis"""
    
    def __init__(self, component: str):
        self.logger = get_structured_logger("error", component)
    
    def log_error(self, error_type: str, error_message: str, **kwargs):
        """Log structured error information"""
        self.logger.error(
            f"Error occurred: {error_type}",
            error_type=error_type,
            error_message=error_message,
            **kwargs
        )
    
    def log_exception(self, exception: Exception, context: str = "", **kwargs):
        """Log exception with context"""
        self.logger.exception(
            f"Exception in {context}: {str(exception)}",
            exception_type=type(exception).__name__,
            exception_message=str(exception),
            context=context,
            **kwargs
        )


# Audit logging utilities
class AuditLogger:
    """Logger for audit trails and security events"""
    
    def __init__(self, component: str):
        self.logger = get_structured_logger("audit", component)
    
    def log_access(self, user: str, resource: str, action: str, result: str, **kwargs):
        """Log access attempts"""
        self.logger.info(
            f"Access attempt: {user} -> {resource}",
            user=user,
            resource=resource,
            action=action,
            result=result,
            **kwargs
        )
    
    def log_configuration_change(self, user: str, component: str, change: str, **kwargs):
        """Log configuration changes"""
        self.logger.info(
            f"Configuration change: {component}",
            user=user,
            component=component,
            change=change,
            **kwargs
        )


# Initialize default logging configuration
configure_logging()