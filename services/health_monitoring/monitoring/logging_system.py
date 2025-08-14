#!/usr/bin/env python3
"""
Enhanced Logging and Tracing System for Dependency Manager
Provides structured logging, distributed tracing, and log aggregation capabilities
"""

import asyncio
import logging
import logging.handlers
import json
import time
import uuid
import traceback
from typing import Dict, List, Any, Optional, Callable, Union
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from contextlib import contextmanager
from enum import Enum
import threading
from concurrent.futures import ThreadPoolExecutor
import aiohttp
import os
import sys
from pathlib import Path

# Configure basic logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LogLevel(Enum):
    """Log level enumeration."""
    TRACE = 5
    DEBUG = 10
    INFO = 20
    WARNING = 30
    ERROR = 40
    CRITICAL = 50

class TraceLevel(Enum):
    """Trace level enumeration."""
    SPAN = "span"
    EVENT = "event"
    LOG = "log"

@dataclass
class TraceContext:
    """Represents a distributed tracing context."""
    trace_id: str
    span_id: str
    parent_span_id: Optional[str] = None
    operation_name: str = ""
    service_name: str = ""
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    duration_ms: Optional[float] = None
    tags: Dict[str, Any] = field(default_factory=dict)
    logs: List[Dict[str, Any]] = field(default_factory=list)
    status: str = "ok"  # ok, error, timeout
    error: Optional[str] = None

@dataclass
class LogEntry:
    """Represents a structured log entry."""
    timestamp: datetime
    level: str
    message: str
    logger_name: str
    module: str
    function: str
    line_number: int
    thread_id: int
    process_id: int
    trace_id: Optional[str] = None
    span_id: Optional[str] = None
    service_name: str = ""
    component: str = ""
    tags: Dict[str, Any] = field(default_factory=dict)
    extra_data: Dict[str, Any] = field(default_factory=dict)
    exception_info: Optional[str] = None

class StructuredFormatter(logging.Formatter):
    """Custom formatter for structured logging."""
    
    def __init__(self, service_name: str = "dependency-manager"):
        super().__init__()
        self.service_name = service_name
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as structured JSON."""
        # Get trace context if available
        trace_context = getattr(record, 'trace_context', None)
        
        log_entry = {
            'timestamp': datetime.fromtimestamp(record.created).isoformat(),
            'level': record.levelname,
            'message': record.getMessage(),
            'logger': record.name,
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
            'thread_id': record.thread,
            'process_id': record.process,
            'service_name': self.service_name
        }
        
        # Add trace information if available
        if trace_context:
            log_entry.update({
                'trace_id': trace_context.trace_id,
                'span_id': trace_context.span_id,
                'parent_span_id': trace_context.parent_span_id,
                'operation': trace_context.operation_name
            })
        
        # Add exception information if present
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
        
        # Add any extra fields
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname',
                          'filename', 'module', 'lineno', 'funcName', 'created',
                          'msecs', 'relativeCreated', 'thread', 'threadName',
                          'processName', 'process', 'getMessage', 'exc_info',
                          'exc_text', 'stack_info', 'trace_context']:
                log_entry[key] = value
        
        return json.dumps(log_entry, default=str)

class TraceManager:
    """Manages distributed tracing contexts."""
    
    def __init__(self):
        self._local = threading.local()
        self._active_spans: Dict[str, TraceContext] = {}
        self._completed_spans: List[TraceContext] = []
        self._max_completed_spans = 10000
        self._lock = threading.Lock()
    
    def start_span(self, operation_name: str, service_name: str = "", 
                   parent_context: Optional[TraceContext] = None) -> TraceContext:
        """Start a new tracing span."""
        trace_id = parent_context.trace_id if parent_context else str(uuid.uuid4())
        span_id = str(uuid.uuid4())
        parent_span_id = parent_context.span_id if parent_context else None
        
        context = TraceContext(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            operation_name=operation_name,
            service_name=service_name,
            start_time=datetime.now()
        )
        
        with self._lock:
            self._active_spans[span_id] = context
        
        # Set as current context
        self._local.current_context = context
        
        return context
    
    def finish_span(self, context: TraceContext, status: str = "ok", error: str = None):
        """Finish a tracing span."""
        context.end_time = datetime.now()
        context.duration_ms = (context.end_time - context.start_time).total_seconds() * 1000
        context.status = status
        context.error = error
        
        with self._lock:
            # Move from active to completed
            if context.span_id in self._active_spans:
                del self._active_spans[context.span_id]
            
            self._completed_spans.append(context)
            
            # Limit completed spans to prevent memory issues
            if len(self._completed_spans) > self._max_completed_spans:
                self._completed_spans = self._completed_spans[-self._max_completed_spans//2:]
    
    def get_current_context(self) -> Optional[TraceContext]:
        """Get the current tracing context."""
        return getattr(self._local, 'current_context', None)
    
    def set_current_context(self, context: Optional[TraceContext]):
        """Set the current tracing context."""
        self._local.current_context = context
    
    def add_log_to_span(self, context: TraceContext, level: str, message: str, **kwargs):
        """Add a log entry to a span."""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'level': level,
            'message': message,
            **kwargs
        }
        context.logs.append(log_entry)
    
    def add_tag_to_span(self, context: TraceContext, key: str, value: Any):
        """Add a tag to a span."""
        context.tags[key] = value
    
    def get_active_spans(self) -> List[TraceContext]:
        """Get all active spans."""
        with self._lock:
            return list(self._active_spans.values())
    
    def get_completed_spans(self, limit: int = 100) -> List[TraceContext]:
        """Get completed spans."""
        with self._lock:
            return self._completed_spans[-limit:]
    
    @contextmanager
    def span(self, operation_name: str, service_name: str = "", **tags):
        """Context manager for creating spans."""
        parent_context = self.get_current_context()
        context = self.start_span(operation_name, service_name, parent_context)
        
        # Add tags
        for key, value in tags.items():
            self.add_tag_to_span(context, key, value)
        
        try:
            yield context
            self.finish_span(context, "ok")
        except Exception as e:
            self.finish_span(context, "error", str(e))
            raise
        finally:
            # Restore parent context
            self.set_current_context(parent_context)

class EnhancedLoggingSystem:
    """Enhanced logging system with structured logging and distributed tracing."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.service_name = config.get('service_name', 'dependency-manager')
        self.log_level = getattr(logging, config.get('log_level', 'INFO').upper())
        self.trace_manager = TraceManager()
        
        # Initialize loggers
        self.loggers: Dict[str, logging.Logger] = {}
        self.handlers: List[logging.Handler] = []
        
        # Log aggregation
        self.log_buffer: List[LogEntry] = []
        self.max_buffer_size = config.get('max_buffer_size', 10000)
        self.buffer_lock = threading.Lock()
        
        # Background tasks
        self.log_shipper_task = None
        self.running = False
        self.executor = ThreadPoolExecutor(max_workers=2)
        
        # Initialize logging system
        self._setup_logging()
        
        logger.info("Enhanced logging system initialized")
    
    def _setup_logging(self):
        """Setup logging configuration."""
        # Create log directory
        log_dir = Path(self.config.get('log_directory', 'logs'))
        log_dir.mkdir(exist_ok=True)
        
        # Setup root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(self.log_level)
        
        # Clear existing handlers
        root_logger.handlers.clear()
        
        # Console handler with structured formatting
        if self.config.get('console_logging', True):
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(self.log_level)
            console_handler.setFormatter(StructuredFormatter(self.service_name))
            root_logger.addHandler(console_handler)
            self.handlers.append(console_handler)
        
        # File handler with rotation
        if self.config.get('file_logging', True):
            file_handler = logging.handlers.RotatingFileHandler(
                log_dir / f"{self.service_name}.log",
                maxBytes=self.config.get('max_file_size', 100 * 1024 * 1024),  # 100MB
                backupCount=self.config.get('backup_count', 5)
            )
            file_handler.setLevel(self.log_level)
            file_handler.setFormatter(StructuredFormatter(self.service_name))
            root_logger.addHandler(file_handler)
            self.handlers.append(file_handler)
        
        # JSON file handler for structured logs
        if self.config.get('json_logging', True):
            json_handler = logging.handlers.RotatingFileHandler(
                log_dir / f"{self.service_name}.json",
                maxBytes=self.config.get('max_file_size', 100 * 1024 * 1024),
                backupCount=self.config.get('backup_count', 5)
            )
            json_handler.setLevel(self.log_level)
            json_handler.setFormatter(StructuredFormatter(self.service_name))
            root_logger.addHandler(json_handler)
            self.handlers.append(json_handler)
        
        # Error file handler
        if self.config.get('error_logging', True):
            error_handler = logging.handlers.RotatingFileHandler(
                log_dir / f"{self.service_name}-errors.log",
                maxBytes=self.config.get('max_file_size', 50 * 1024 * 1024),
                backupCount=self.config.get('backup_count', 10)
            )
            error_handler.setLevel(logging.ERROR)
            error_handler.setFormatter(StructuredFormatter(self.service_name))
            root_logger.addHandler(error_handler)
            self.handlers.append(error_handler)
        
        # Custom log filter to add trace context
        class TraceContextFilter(logging.Filter):
            def __init__(self, trace_manager):
                super().__init__()
                self.trace_manager = trace_manager
            
            def filter(self, record):
                # Add trace context to log record
                context = self.trace_manager.get_current_context()
                if context:
                    record.trace_context = context
                return True
        
        trace_filter = TraceContextFilter(self.trace_manager)
        for handler in self.handlers:
            handler.addFilter(trace_filter)
    
    def get_logger(self, name: str) -> logging.Logger:
        """Get a logger instance."""
        if name not in self.loggers:
            self.loggers[name] = logging.getLogger(name)
        return self.loggers[name]
    
    async def start(self):
        """Start the logging system."""
        if self.running:
            logger.warning("Logging system is already running")
            return
        
        self.running = True
        logger.info("Starting enhanced logging system")
        
        # Start log shipping task if configured
        if self.config.get('log_shipping', {}).get('enabled', False):
            self.log_shipper_task = asyncio.create_task(self._log_shipping_loop())
        
        logger.info("Enhanced logging system started")
    
    async def stop(self):
        """Stop the logging system."""
        if not self.running:
            return
        
        self.running = False
        logger.info("Stopping enhanced logging system")
        
        # Cancel log shipping task
        if self.log_shipper_task:
            self.log_shipper_task.cancel()
            try:
                await self.log_shipper_task
            except asyncio.CancelledError:
                pass
        
        # Flush all handlers
        for handler in self.handlers:
            handler.flush()
        
        self.executor.shutdown(wait=True)
        
        logger.info("Enhanced logging system stopped")
    
    async def _log_shipping_loop(self):
        """Background task for shipping logs to external systems."""
        shipping_config = self.config.get('log_shipping', {})
        interval = shipping_config.get('interval', 60)  # seconds
        
        while self.running:
            try:
                await self._ship_logs()
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in log shipping loop: {e}")
                await asyncio.sleep(interval)
    
    async def _ship_logs(self):
        """Ship logs to external systems."""
        shipping_config = self.config.get('log_shipping', {})
        
        # Get logs to ship
        with self.buffer_lock:
            if not self.log_buffer:
                return
            
            logs_to_ship = self.log_buffer.copy()
            self.log_buffer.clear()
        
        # Ship to configured destinations
        if shipping_config.get('elasticsearch', {}).get('enabled', False):
            await self._ship_to_elasticsearch(logs_to_ship, shipping_config['elasticsearch'])
        
        if shipping_config.get('webhook', {}).get('enabled', False):
            await self._ship_to_webhook(logs_to_ship, shipping_config['webhook'])
        
        if shipping_config.get('syslog', {}).get('enabled', False):
            await self._ship_to_syslog(logs_to_ship, shipping_config['syslog'])
    
    async def _ship_to_elasticsearch(self, logs: List[LogEntry], config: Dict[str, Any]):
        """Ship logs to Elasticsearch."""
        try:
            url = f"{config['url']}/_bulk"
            headers = {'Content-Type': 'application/x-ndjson'}
            
            # Prepare bulk request
            bulk_data = []
            index_name = config.get('index', f"{self.service_name}-logs")
            
            for log_entry in logs:
                # Index metadata
                bulk_data.append(json.dumps({
                    "index": {
                        "_index": f"{index_name}-{datetime.now().strftime('%Y.%m.%d')}",
                        "_type": "_doc"
                    }
                }))
                
                # Log document
                bulk_data.append(json.dumps(asdict(log_entry), default=str))
            
            bulk_body = '\n'.join(bulk_data) + '\n'
            
            # Send to Elasticsearch
            async with aiohttp.ClientSession() as session:
                async with session.post(url, data=bulk_body, headers=headers) as response:
                    if response.status == 200:
                        logger.debug(f"Successfully shipped {len(logs)} logs to Elasticsearch")
                    else:
                        logger.warning(f"Failed to ship logs to Elasticsearch: {response.status}")
        
        except Exception as e:
            logger.error(f"Error shipping logs to Elasticsearch: {e}")
    
    async def _ship_to_webhook(self, logs: List[LogEntry], config: Dict[str, Any]):
        """Ship logs to webhook endpoint."""
        try:
            url = config['url']
            headers = {'Content-Type': 'application/json'}
            
            # Prepare payload
            payload = {
                'service': self.service_name,
                'timestamp': datetime.now().isoformat(),
                'logs': [asdict(log_entry) for log_entry in logs]
            }
            
            # Send to webhook
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, headers=headers) as response:
                    if response.status == 200:
                        logger.debug(f"Successfully shipped {len(logs)} logs to webhook")
                    else:
                        logger.warning(f"Failed to ship logs to webhook: {response.status}")
        
        except Exception as e:
            logger.error(f"Error shipping logs to webhook: {e}")
    
    async def _ship_to_syslog(self, logs: List[LogEntry], config: Dict[str, Any]):
        """Ship logs to syslog server."""
        try:
            # Implementation would depend on syslog configuration
            logger.debug(f"Syslog shipping not implemented yet for {len(logs)} logs")
        except Exception as e:
            logger.error(f"Error shipping logs to syslog: {e}")
    
    def log_with_trace(self, level: str, message: str, logger_name: str = "", **kwargs):
        """Log a message with trace context."""
        log_logger = self.get_logger(logger_name or __name__)
        
        # Add trace context to kwargs
        context = self.trace_manager.get_current_context()
        if context:
            kwargs.update({
                'trace_id': context.trace_id,
                'span_id': context.span_id,
                'operation': context.operation_name
            })
        
        # Log the message
        getattr(log_logger, level.lower())(message, extra=kwargs)
        
        # Add to trace span if available
        if context:
            self.trace_manager.add_log_to_span(context, level, message, **kwargs)
        
        # Add to buffer for shipping
        if self.config.get('log_shipping', {}).get('enabled', False):
            log_entry = LogEntry(
                timestamp=datetime.now(),
                level=level.upper(),
                message=message,
                logger_name=logger_name,
                module=kwargs.get('module', ''),
                function=kwargs.get('function', ''),
                line_number=kwargs.get('line_number', 0),
                thread_id=threading.get_ident(),
                process_id=os.getpid(),
                trace_id=context.trace_id if context else None,
                span_id=context.span_id if context else None,
                service_name=self.service_name,
                tags=kwargs
            )
            
            with self.buffer_lock:
                self.log_buffer.append(log_entry)
                
                # Limit buffer size
                if len(self.log_buffer) > self.max_buffer_size:
                    self.log_buffer = self.log_buffer[-self.max_buffer_size//2:]
    
    def get_trace_summary(self) -> Dict[str, Any]:
        """Get a summary of tracing data."""
        active_spans = self.trace_manager.get_active_spans()
        completed_spans = self.trace_manager.get_completed_spans(100)
        
        # Calculate statistics
        if completed_spans:
            durations = [span.duration_ms for span in completed_spans if span.duration_ms]
            avg_duration = sum(durations) / len(durations) if durations else 0
            error_count = len([span for span in completed_spans if span.status == "error"])
            error_rate = error_count / len(completed_spans) if completed_spans else 0
        else:
            avg_duration = 0
            error_count = 0
            error_rate = 0
        
        return {
            'active_spans': len(active_spans),
            'completed_spans': len(completed_spans),
            'average_duration_ms': avg_duration,
            'error_count': error_count,
            'error_rate': error_rate,
            'recent_operations': [
                {
                    'operation': span.operation_name,
                    'service': span.service_name,
                    'duration_ms': span.duration_ms,
                    'status': span.status,
                    'timestamp': span.start_time.isoformat()
                }
                for span in completed_spans[-10:]
            ]
        }
    
    def export_traces(self, format: str = 'json') -> Union[str, Dict[str, Any]]:
        """Export trace data."""
        completed_spans = self.trace_manager.get_completed_spans(1000)
        
        if format == 'json':
            return {
                'service': self.service_name,
                'timestamp': datetime.now().isoformat(),
                'spans': [asdict(span) for span in completed_spans]
            }
        elif format == 'jaeger':
            # Convert to Jaeger format
            return self._convert_to_jaeger_format(completed_spans)
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    def _convert_to_jaeger_format(self, spans: List[TraceContext]) -> Dict[str, Any]:
        """Convert spans to Jaeger tracing format."""
        jaeger_spans = []
        
        for span in spans:
            jaeger_span = {
                'traceID': span.trace_id,
                'spanID': span.span_id,
                'parentSpanID': span.parent_span_id,
                'operationName': span.operation_name,
                'startTime': int(span.start_time.timestamp() * 1000000),  # microseconds
                'duration': int((span.duration_ms or 0) * 1000),  # microseconds
                'tags': [{'key': k, 'value': v} for k, v in span.tags.items()],
                'logs': [
                    {
                        'timestamp': int(datetime.fromisoformat(log['timestamp']).timestamp() * 1000000),
                        'fields': [{'key': k, 'value': v} for k, v in log.items() if k != 'timestamp']
                    }
                    for log in span.logs
                ],
                'process': {
                    'serviceName': span.service_name or self.service_name,
                    'tags': []
                }
            }
            jaeger_spans.append(jaeger_span)
        
        return {
            'data': [{
                'traceID': spans[0].trace_id if spans else '',
                'spans': jaeger_spans,
                'processes': {}
            }]
        }

# Global logging system instance
_logging_system_instance = None

def get_logging_system(config: Dict[str, Any] = None) -> EnhancedLoggingSystem:
    """Get the global logging system instance."""
    global _logging_system_instance
    
    if _logging_system_instance is None:
        if config is None:
            config = {
                'service_name': 'dependency-manager',
                'log_level': 'INFO',
                'console_logging': True,
                'file_logging': True,
                'json_logging': True,
                'error_logging': True
            }
        _logging_system_instance = EnhancedLoggingSystem(config)
    
    return _logging_system_instance

def get_trace_manager() -> TraceManager:
    """Get the global trace manager instance."""
    return get_logging_system().trace_manager

# Convenience functions
def trace_span(operation_name: str, service_name: str = "", **tags):
    """Decorator for tracing function calls."""
    def decorator(func):
        if asyncio.iscoroutinefunction(func):
            async def async_wrapper(*args, **kwargs):
                trace_manager = get_trace_manager()
                with trace_manager.span(operation_name, service_name, **tags):
                    return await func(*args, **kwargs)
            return async_wrapper
        else:
            def sync_wrapper(*args, **kwargs):
                trace_manager = get_trace_manager()
                with trace_manager.span(operation_name, service_name, **tags):
                    return func(*args, **kwargs)
            return sync_wrapper
    return decorator

def log_with_trace(level: str, message: str, **kwargs):
    """Log a message with trace context."""
    logging_system = get_logging_system()
    logging_system.log_with_trace(level, message, **kwargs)

# Convenience logging functions
def trace_debug(message: str, **kwargs):
    log_with_trace('debug', message, **kwargs)

def trace_info(message: str, **kwargs):
    log_with_trace('info', message, **kwargs)

def trace_warning(message: str, **kwargs):
    log_with_trace('warning', message, **kwargs)

def trace_error(message: str, **kwargs):
    log_with_trace('error', message, **kwargs)

def trace_critical(message: str, **kwargs):
    log_with_trace('critical', message, **kwargs)

if __name__ == "__main__":
    # Example usage
    async def main():
        config = {
            'service_name': 'dependency-manager',
            'log_level': 'DEBUG',
            'log_directory': 'logs',
            'log_shipping': {
                'enabled': True,
                'interval': 30,
                'elasticsearch': {
                    'enabled': False,
                    'url': 'http://localhost:9200',
                    'index': 'dependency-manager-logs'
                },
                'webhook': {
                    'enabled': False,
                    'url': 'http://localhost:8080/logs'
                }
            }
        }
        
        logging_system = EnhancedLoggingSystem(config)
        await logging_system.start()
        
        # Example tracing and logging
        trace_manager = logging_system.trace_manager
        
        with trace_manager.span("example_operation", "dependency-manager", component="test"):
            trace_info("Starting example operation")
            
            with trace_manager.span("sub_operation", "dependency-manager"):
                trace_debug("Performing sub operation")
                await asyncio.sleep(0.1)
                trace_info("Sub operation completed")
            
            trace_info("Example operation completed")
        
        # Print trace summary
        summary = logging_system.get_trace_summary()
        print(json.dumps(summary, indent=2))
        
        await logging_system.stop()
    
    asyncio.run(main())