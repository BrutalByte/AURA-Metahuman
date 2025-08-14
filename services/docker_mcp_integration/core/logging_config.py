"""Enhanced logging configuration for Docker MCP Integration."""

import logging
import sys
import json
from datetime import datetime
from typing import Dict, Any, Optional, List
import structlog
from structlog.typing import FilteringBoundLogger
from pathlib import Path

from config import Settings


class DockerMCPLogProcessor:
    """Custom log processor for Docker MCP operations."""
    
    def __init__(self):
        self.operation_context = {}
    
    def __call__(self, logger, method_name, event_dict):
        """Process log events with Docker MCP context."""
        
        # Add service context
        event_dict["service"] = "docker_mcp_integration"
        
        # Add operation context if available
        if hasattr(logger, '_context') and logger._context:
            event_dict.update(logger._context)
        
        # Enhance Docker operation logs
        if "docker_operation" in event_dict:
            event_dict["category"] = "docker_operation"
            
        # Enhance MCP protocol logs
        if "mcp_method" in event_dict or "mcp_request" in event_dict:
            event_dict["category"] = "mcp_protocol"
        
        # Add timestamp if not present
        if "timestamp" not in event_dict:
            event_dict["timestamp"] = datetime.utcnow().isoformat()
        
        return event_dict


class StructuredLogHandler(logging.Handler):
    """Custom handler for structured logging with file output."""
    
    def __init__(self, log_directory: str = "logs/structured"):
        super().__init__()
        self.log_directory = Path(log_directory)
        self.log_directory.mkdir(parents=True, exist_ok=True)
        
        # Separate log files by category
        self.log_files = {
            "general": self.log_directory / "docker_mcp_general.log",
            "docker_operations": self.log_directory / "docker_operations.log",
            "mcp_protocol": self.log_directory / "mcp_protocol.log",
            "security": self.log_directory / "security.log",
            "performance": self.log_directory / "performance.log",
            "errors": self.log_directory / "errors.log"
        }
    
    def emit(self, record):
        """Emit a log record to appropriate file."""
        try:
            # Convert log record to structured format
            log_data = {
                "timestamp": datetime.fromtimestamp(record.created).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
                "module": record.module,
                "function": record.funcName,
                "line": record.lineno
            }
            
            # Add extra fields if present
            if hasattr(record, '__dict__'):
                for key, value in record.__dict__.items():
                    if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname', 
                                  'filename', 'module', 'lineno', 'funcName', 'created', 
                                  'msecs', 'relativeCreated', 'thread', 'threadName', 
                                  'processName', 'process', 'getMessage', 'exc_info', 
                                  'exc_text', 'stack_info']:
                        log_data[key] = value
            
            # Determine log file based on category
            category = getattr(record, 'category', 'general')
            log_file = self.log_files.get(category, self.log_files["general"])
            
            # Write to appropriate log file
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(log_data) + '\n')
                
        except Exception:
            self.handleError(record)


def configure_logging(settings: Settings) -> FilteringBoundLogger:
    """Configure enhanced structured logging for the service."""
    
    # Create structured log handler
    structured_handler = StructuredLogHandler()
    structured_handler.setLevel(getattr(logging, settings.monitoring.log_level.upper(), logging.INFO))
    
    # Configure standard library logging
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.monitoring.log_level.upper(), logging.INFO))
    
    # Add console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, settings.monitoring.log_level.upper(), logging.INFO))
    console_formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    console_handler.setFormatter(console_formatter)
    
    # Add handlers to root logger
    root_logger.addHandler(console_handler)
    root_logger.addHandler(structured_handler)
    
    # Configure structlog processors
    processors = [
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        DockerMCPLogProcessor(),  # Custom processor for Docker MCP context
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
    ]
    
    # Add JSON renderer for production, console for development
    if settings.environment == "production":
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer(colors=True))
    
    # Configure structlog
    structlog.configure(
        processors=processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    return structlog.get_logger("docker_mcp_integration")


def get_request_logger(request_id: Optional[str] = None) -> FilteringBoundLogger:
    """Get a logger with request context."""
    logger = structlog.get_logger("docker_mcp_integration")
    if request_id:
        logger = logger.bind(request_id=request_id)
    return logger


def log_service_event(
    logger: FilteringBoundLogger,
    event_type: str,
    message: str,
    **kwargs: Any
) -> None:
    """Log a service event with consistent structure."""
    logger.info(
        message,
        event_type=event_type,
        service="docker_mcp_integration",
        **kwargs
    )


def log_error_with_context(
    logger: FilteringBoundLogger,
    error: Exception,
    context: Dict[str, Any],
    message: str = "An error occurred"
) -> None:
    """Log an error with full context information."""
    logger.error(
        message,
        error=str(error),
        error_type=type(error).__name__,
        context=context,
        category="errors",
        exc_info=True
    )


def log_docker_operation(
    logger: FilteringBoundLogger,
    operation: str,
    resource: str,
    parameters: Optional[Dict[str, Any]] = None,
    result: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
    duration_ms: Optional[float] = None,
    source: str = "unknown"
) -> None:
    """Log a Docker operation with structured information."""
    logger.info(
        f"Docker operation: {operation} on {resource}",
        docker_operation=operation,
        resource=resource,
        parameters=parameters,
        result=result,
        error=error,
        duration_ms=duration_ms,
        source=source,
        category="docker_operations",
        success=error is None
    )


def log_mcp_request(
    logger: FilteringBoundLogger,
    method: str,
    message_id: str,
    parameters: Optional[Dict[str, Any]] = None,
    connection_id: Optional[str] = None
) -> None:
    """Log an MCP request."""
    logger.info(
        f"MCP request: {method}",
        mcp_method=method,
        mcp_message_id=message_id,
        mcp_parameters=parameters,
        mcp_connection_id=connection_id,
        category="mcp_protocol",
        direction="request"
    )


def log_mcp_response(
    logger: FilteringBoundLogger,
    method: str,
    message_id: str,
    success: bool,
    result: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
    duration_ms: Optional[float] = None,
    connection_id: Optional[str] = None
) -> None:
    """Log an MCP response."""
    logger.info(
        f"MCP response: {method} - {'success' if success else 'error'}",
        mcp_method=method,
        mcp_message_id=message_id,
        mcp_result=result,
        mcp_error=error,
        mcp_duration_ms=duration_ms,
        mcp_connection_id=connection_id,
        category="mcp_protocol",
        direction="response",
        success=success
    )


def log_security_event(
    logger: FilteringBoundLogger,
    event_type: str,
    details: str,
    user_id: Optional[str] = None,
    client_ip: Optional[str] = None,
    severity: str = "info"
) -> None:
    """Log a security event."""
    logger.info(
        f"Security event: {event_type} - {details}",
        security_event_type=event_type,
        security_details=details,
        user_id=user_id,
        client_ip=client_ip,
        security_severity=severity,
        category="security"
    )


def log_performance_metric(
    logger: FilteringBoundLogger,
    metric_name: str,
    value: float,
    unit: str = "ms",
    context: Optional[Dict[str, Any]] = None
) -> None:
    """Log a performance metric."""
    logger.info(
        f"Performance metric: {metric_name} = {value} {unit}",
        performance_metric=metric_name,
        performance_value=value,
        performance_unit=unit,
        performance_context=context,
        category="performance"
    )


def log_container_event(
    logger: FilteringBoundLogger,
    event_type: str,
    container_id: str,
    container_name: str,
    service_name: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None
) -> None:
    """Log a container lifecycle event."""
    logger.info(
        f"Container event: {event_type} - {container_name}",
        container_event_type=event_type,
        container_id=container_id,
        container_name=container_name,
        service_name=service_name,
        container_details=details,
        category="docker_operations"
    )


def create_operation_logger(
    base_logger: FilteringBoundLogger,
    operation: str,
    resource: str,
    request_id: Optional[str] = None
) -> FilteringBoundLogger:
    """Create a logger with operation context."""
    return base_logger.bind(
        operation=operation,
        resource=resource,
        request_id=request_id,
        operation_start_time=datetime.utcnow().isoformat()
    )


def get_debug_logger(component: str) -> FilteringBoundLogger:
    """Get a debug logger for a specific component."""
    logger = structlog.get_logger(f"docker_mcp_integration.{component}")
    return logger.bind(component=component, debug_mode=True)


def setup_log_rotation(log_directory: str = "logs", max_size_mb: int = 100, backup_count: int = 5):
    """Set up log rotation for structured logs."""
    from logging.handlers import RotatingFileHandler
    
    log_dir = Path(log_directory)
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # Set up rotating file handler
    log_file = log_dir / "docker_mcp_integration.log"
    handler = RotatingFileHandler(
        log_file,
        maxBytes=max_size_mb * 1024 * 1024,
        backupCount=backup_count
    )
    
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    handler.setFormatter(formatter)
    
    # Add to root logger
    logging.getLogger().addHandler(handler)
    
    return handler