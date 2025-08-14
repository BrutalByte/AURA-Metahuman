"""
Structured Logging for AURA Dependency Management
Provides comprehensive logging capabilities with structured output and correlation
"""

import json
import logging
import logging.config
import sys
import time
from typing import Dict, Any, Optional, List, Union
from dataclasses import dataclass, asdict
from enum import Enum
import traceback
from pathlib import Path

from .correlation import get_correlation_id, get_request_context

class LogLevel(Enum):
    """Log levels"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"

@dataclass
class LogEntry:
    """Structured log entry"""
    timestamp: float
    level: str
    message: str
    logger_name: str
    module: str
    function: str
    line_number: int
    correlation_id: Optional[str] = None
    request_id: Optional[str] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    service_name: str = "aura-dependency-manager"
    component: Optional[str] = None
    operation: Optional[str] = None
    duration_ms: Optional[float] = None
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    stack_trace: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

class StructuredFormatter(logging.Formatter):
    """Custom formatter for structured JSON logging"""
    
    def __init__(self, service_name: str = "aura-dependency-manager"):
        super().__init__()
        self.service_name = service_name
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as structured JSON"""
        # Get correlation information
        correlation_id = get_correlation_id()
        request_context = get_request_context()
        
        # Create base log entry
        log_entry = LogEntry(
            timestamp=record.created,
            level=record.levelname,
            message=record.getMessage(),
            logger_name=record.name,
            module=record.module,
            function=record.funcName,
            line_number=record.lineno,
            service_name=self.service_name,
            correlation_id=correlation_id
        )
        
        # Add request context if available
        if request_context:
            log_entry.request_id = request_context.request_id
            log_entry.user_id = request_context.user_id
            log_entry.session_id = request_context.session_id
        
        # Add extra fields from record
        if hasattr(record, 'component'):
            log_entry.component = record.component
        if hasattr(record, 'operation'):
            log_entry.operation = record.operation
        if hasattr(record, 'duration_ms'):
            log_entry.duration_ms = record.duration_ms
        if hasattr(record, 'metadata'):
            log_entry.metadata.update(record.metadata)
        
        # Handle exceptions
        if record.exc_info:
            log_entry.error_type = record.exc_info[0].__name__
            log_entry.error_message = str(record.exc_info[1])
            log_entry.stack_trace = self.formatException(record.exc_info)
        
        # Convert to dictionary and then JSON
        log_dict = asdict(log_entry)
        
        # Remove None values
        log_dict = {k: v for k, v in log_dict.items() if v is not None}
        
        return json.dumps(log_dict, default=str)

class TextFormatter(logging.Formatter):
    """Human-readable text formatter with correlation info"""
    
    def __init__(self):
        super().__init__(
            fmt='%(asctime)s [%(levelname)s] %(name)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record with correlation information"""
        # Add correlation info to the record
        correlation_id = get_correlation_id()
        if correlation_id:
            record.correlation_id = correlation_id[:8]  # Short version for readability
        
        # Format the base message
        formatted = super().format(record)
        
        # Add correlation info if available
        if hasattr(record, 'correlation_id'):
            formatted = f"[{record.correlation_id}] {formatted}"
        
        return formatted

class StructuredLogger:
    """Enhanced logger with structured output and correlation support"""
    
    def __init__(
        self,
        name: str,
        level: LogLevel = LogLevel.INFO,
        format_type: str = "json",
        service_name: str = "aura-dependency-manager"
    ):
        self.name = name
        self.service_name = service_name
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, level.value))
        
        # Configure formatter
        if format_type == "json":
            formatter = StructuredFormatter(service_name)
        else:
            formatter = TextFormatter()
        
        # Configure handler if not already configured
        if not self.logger.handlers:
            handler = logging.StreamHandler(sys.stdout)
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
    
    def _log(
        self,
        level: LogLevel,
        message: str,
        component: Optional[str] = None,
        operation: Optional[str] = None,
        duration_ms: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
        exc_info: Optional[bool] = None
    ) -> None:
        """Internal logging method"""
        extra = {}
        
        if component:
            extra['component'] = component
        if operation:
            extra['operation'] = operation
        if duration_ms is not None:
            extra['duration_ms'] = duration_ms
        if metadata:
            extra['metadata'] = metadata
        
        self.logger.log(
            getattr(logging, level.value),
            message,
            extra=extra,
            exc_info=exc_info
        )
    
    def debug(
        self,
        message: str,
        component: Optional[str] = None,
        operation: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log debug message"""
        self._log(LogLevel.DEBUG, message, component, operation, metadata=metadata)
    
    def info(
        self,
        message: str,
        component: Optional[str] = None,
        operation: Optional[str] = None,
        duration_ms: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log info message"""
        self._log(LogLevel.INFO, message, component, operation, duration_ms, metadata)
    
    def warning(
        self,
        message: str,
        component: Optional[str] = None,
        operation: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log warning message"""
        self._log(LogLevel.WARNING, message, component, operation, metadata=metadata)
    
    def error(
        self,
        message: str,
        component: Optional[str] = None,
        operation: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        exc_info: bool = True
    ) -> None:
        """Log error message"""
        self._log(LogLevel.ERROR, message, component, operation, metadata=metadata, exc_info=exc_info)
    
    def critical(
        self,
        message: str,
        component: Optional[str] = None,
        operation: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        exc_info: bool = True
    ) -> None:
        """Log critical message"""
        self._log(LogLevel.CRITICAL, message, component, operation, metadata=metadata, exc_info=exc_info)
    
    def log_operation_start(
        self,
        operation: str,
        component: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> float:
        """Log the start of an operation and return start time"""
        start_time = time.perf_counter()
        self.info(
            f"Starting operation: {operation}",
            component=component,
            operation=operation,
            metadata=metadata
        )
        return start_time
    
    def log_operation_end(
        self,
        operation: str,
        start_time: float,
        component: Optional[str] = None,
        success: bool = True,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log the end of an operation"""
        duration_ms = (time.perf_counter() - start_time) * 1000
        
        if success:
            self.info(
                f"Completed operation: {operation}",
                component=component,
                operation=operation,
                duration_ms=duration_ms,
                metadata=metadata
            )
        else:
            self.error(
                f"Failed operation: {operation}",
                component=component,
                operation=operation,
                duration_ms=duration_ms,
                metadata=metadata
            )
    
    def log_dependency_operation(
        self,
        operation: str,
        service: str,
        dependency: Optional[str] = None,
        success: bool = True,
        duration_ms: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log a dependency management operation"""
        op_metadata = {
            "service": service,
            **(metadata or {})
        }
        
        if dependency:
            op_metadata["dependency"] = dependency
        
        message = f"Dependency operation: {operation} for service {service}"
        if dependency:
            message += f" -> {dependency}"
        
        if success:
            self.info(
                message,
                component="dependency-manager",
                operation=operation,
                duration_ms=duration_ms,
                metadata=op_metadata
            )
        else:
            self.error(
                f"Failed: {message}",
                component="dependency-manager",
                operation=operation,
                duration_ms=duration_ms,
                metadata=op_metadata
            )
    
    def log_prediction(
        self,
        service: str,
        prediction_type: str,
        probability: float,
        confidence: float,
        success: bool = True,
        duration_ms: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log a prediction operation"""
        pred_metadata = {
            "service": service,
            "prediction_type": prediction_type,
            "probability": probability,
            "confidence": confidence,
            **(metadata or {})
        }
        
        message = f"Prediction for {service}: {prediction_type} (p={probability:.3f}, c={confidence:.3f})"
        
        if success:
            self.info(
                message,
                component="prediction-engine",
                operation="predict",
                duration_ms=duration_ms,
                metadata=pred_metadata
            )
        else:
            self.error(
                f"Failed: {message}",
                component="prediction-engine",
                operation="predict",
                duration_ms=duration_ms,
                metadata=pred_metadata
            )
    
    def log_simulation(
        self,
        scenario: str,
        failed_services: List[str],
        affected_services: int,
        success: bool = True,
        duration_ms: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log a simulation operation"""
        sim_metadata = {
            "scenario": scenario,
            "failed_services": failed_services,
            "failed_count": len(failed_services),
            "affected_count": affected_services,
            **(metadata or {})
        }
        
        message = f"Simulation '{scenario}': {len(failed_services)} failed, {affected_services} affected"
        
        if success:
            self.info(
                message,
                component="simulation-engine",
                operation="simulate",
                duration_ms=duration_ms,
                metadata=sim_metadata
            )
        else:
            self.error(
                f"Failed: {message}",
                component="simulation-engine",
                operation="simulate",
                duration_ms=duration_ms,
                metadata=sim_metadata
            )

class LoggingConfig:
    """Configuration for logging system"""
    
    @staticmethod
    def configure_logging(
        level: str = "INFO",
        format_type: str = "json",
        log_file: Optional[str] = None,
        service_name: str = "aura-dependency-manager"
    ) -> None:
        """Configure the logging system"""
        
        # Create formatters
        if format_type == "json":
            formatter = StructuredFormatter(service_name)
        else:
            formatter = TextFormatter()
        
        # Configure handlers
        handlers = []
        
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        handlers.append(console_handler)
        
        # File handler if specified
        if log_file:
            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(formatter)
            handlers.append(file_handler)
        
        # Configure root logger
        logging.basicConfig(
            level=getattr(logging, level.upper()),
            handlers=handlers,
            force=True
        )
        
        # Configure specific loggers
        loggers_config = {
            'aura': level,
            'dependency_manager': level,
            'prediction_engine': level,
            'simulation_engine': level,
            'adaptive_learning': level,
            'observability': level
        }
        
        for logger_name, logger_level in loggers_config.items():
            logger = logging.getLogger(logger_name)
            logger.setLevel(getattr(logging, logger_level.upper()))
    
    @staticmethod
    def configure_from_dict(config: Dict[str, Any]) -> None:
        """Configure logging from dictionary"""
        logging.config.dictConfig(config)
    
    @staticmethod
    def get_default_config(
        service_name: str = "aura-dependency-manager",
        log_level: str = "INFO",
        log_file: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get default logging configuration"""
        
        config = {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "structured": {
                    "()": StructuredFormatter,
                    "service_name": service_name
                },
                "text": {
                    "()": TextFormatter
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": log_level,
                    "formatter": "structured",
                    "stream": "ext://sys.stdout"
                }
            },
            "loggers": {
                "aura": {
                    "level": log_level,
                    "handlers": ["console"],
                    "propagate": False
                },
                "dependency_manager": {
                    "level": log_level,
                    "handlers": ["console"],
                    "propagate": False
                },
                "prediction_engine": {
                    "level": log_level,
                    "handlers": ["console"],
                    "propagate": False
                },
                "simulation_engine": {
                    "level": log_level,
                    "handlers": ["console"],
                    "propagate": False
                },
                "adaptive_learning": {
                    "level": log_level,
                    "handlers": ["console"],
                    "propagate": False
                },
                "observability": {
                    "level": log_level,
                    "handlers": ["console"],
                    "propagate": False
                }
            },
            "root": {
                "level": log_level,
                "handlers": ["console"]
            }
        }
        
        # Add file handler if specified
        if log_file:
            config["handlers"]["file"] = {
                "class": "logging.handlers.RotatingFileHandler",
                "level": log_level,
                "formatter": "structured",
                "filename": log_file,
                "maxBytes": 10485760,  # 10MB
                "backupCount": 5
            }
            
            # Add file handler to all loggers
            for logger_config in config["loggers"].values():
                logger_config["handlers"].append("file")
            config["root"]["handlers"].append("file")
        
        return config

# Global logger instances
_loggers: Dict[str, StructuredLogger] = {}

def get_logger(
    name: str,
    level: LogLevel = LogLevel.INFO,
    format_type: str = "json",
    service_name: str = "aura-dependency-manager"
) -> StructuredLogger:
    """Get a structured logger instance"""
    if name not in _loggers:
        _loggers[name] = StructuredLogger(name, level, format_type, service_name)
    return _loggers[name]

# Specialized loggers for different components

def get_dependency_logger() -> StructuredLogger:
    """Get logger for dependency management operations"""
    return get_logger("dependency_manager")

def get_prediction_logger() -> StructuredLogger:
    """Get logger for prediction engine operations"""
    return get_logger("prediction_engine")

def get_simulation_logger() -> StructuredLogger:
    """Get logger for simulation engine operations"""
    return get_logger("simulation_engine")

def get_learning_logger() -> StructuredLogger:
    """Get logger for adaptive learning operations"""
    return get_logger("adaptive_learning")

def get_observability_logger() -> StructuredLogger:
    """Get logger for observability operations"""
    return get_logger("observability")

# Context managers for operation logging

from contextlib import contextmanager

@contextmanager
def log_operation(
    logger: StructuredLogger,
    operation: str,
    component: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
):
    """Context manager for logging operations with timing"""
    start_time = logger.log_operation_start(operation, component, metadata)
    success = True
    
    try:
        yield
    except Exception:
        success = False
        raise
    finally:
        logger.log_operation_end(operation, start_time, component, success, metadata)

@contextmanager
def log_dependency_operation(
    operation: str,
    service: str,
    dependency: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
):
    """Context manager for logging dependency operations"""
    logger = get_dependency_logger()
    start_time = time.perf_counter()
    success = True
    
    try:
        yield
    except Exception:
        success = False
        raise
    finally:
        duration_ms = (time.perf_counter() - start_time) * 1000
        logger.log_dependency_operation(
            operation, service, dependency, success, duration_ms, metadata
        )

# Audit logging

class AuditLogger:
    """Specialized logger for audit events"""
    
    def __init__(self, service_name: str = "aura-dependency-manager"):
        self.logger = get_logger(f"{service_name}.audit", format_type="json")
    
    def log_configuration_change(
        self,
        user_id: Optional[str],
        action: str,
        resource: str,
        old_value: Any,
        new_value: Any,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log configuration changes"""
        audit_metadata = {
            "audit_type": "configuration_change",
            "user_id": user_id,
            "action": action,
            "resource": resource,
            "old_value": old_value,
            "new_value": new_value,
            **(metadata or {})
        }
        
        self.logger.info(
            f"Configuration change: {action} on {resource}",
            component="audit",
            operation="config_change",
            metadata=audit_metadata
        )
    
    def log_access_event(
        self,
        user_id: Optional[str],
        action: str,
        resource: str,
        success: bool,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log access events"""
        audit_metadata = {
            "audit_type": "access_event",
            "user_id": user_id,
            "action": action,
            "resource": resource,
            "success": success,
            **(metadata or {})
        }
        
        level = LogLevel.INFO if success else LogLevel.WARNING
        message = f"Access {'granted' if success else 'denied'}: {action} on {resource}"
        
        self.logger._log(
            level,
            message,
            component="audit",
            operation="access",
            metadata=audit_metadata
        )

# Global audit logger
_audit_logger: Optional[AuditLogger] = None

def get_audit_logger() -> AuditLogger:
    """Get the global audit logger"""
    global _audit_logger
    if _audit_logger is None:
        _audit_logger = AuditLogger()
    return _audit_logger