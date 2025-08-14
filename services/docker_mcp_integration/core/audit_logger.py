"""Comprehensive audit logging system for Docker MCP Integration."""

import asyncio
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field, asdict
from enum import Enum
import structlog
import aiofiles
from concurrent.futures import ThreadPoolExecutor

from .security_manager import SecurityContext, SecurityEvent

logger = structlog.get_logger(__name__)


class AuditEventType(Enum):
    """Types of audit events."""
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    DOCKER_OPERATION = "docker_operation"
    MCP_REQUEST = "mcp_request"
    API_ACCESS = "api_access"
    SECURITY_VIOLATION = "security_violation"
    CONFIGURATION_CHANGE = "configuration_change"
    SYSTEM_EVENT = "system_event"
    ERROR = "error"


class AuditSeverity(Enum):
    """Audit event severity levels."""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class AuditEvent:
    """Comprehensive audit event."""
    event_id: str
    event_type: AuditEventType
    severity: AuditSeverity
    timestamp: datetime
    message: str
    
    # Security context
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    client_ip: Optional[str] = None
    user_agent: Optional[str] = None
    
    # Request context
    request_id: Optional[str] = None
    method: Optional[str] = None
    endpoint: Optional[str] = None
    
    # Operation context
    operation: Optional[str] = None
    resource: Optional[str] = None
    parameters: Optional[Dict[str, Any]] = None
    
    # Result context
    success: Optional[bool] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    
    # Performance context
    duration_ms: Optional[float] = None
    
    # Additional metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert audit event to dictionary."""
        data = asdict(self)
        
        # Convert enums to strings
        data["event_type"] = self.event_type.value
        data["severity"] = self.severity.value
        
        # Convert datetime to ISO string
        data["timestamp"] = self.timestamp.isoformat()
        
        return data
    
    def to_json(self) -> str:
        """Convert audit event to JSON string."""
        return json.dumps(self.to_dict(), default=str)


class AuditLogStorage:
    """Storage backend for audit logs."""
    
    def __init__(self, log_directory: str = "logs/audit"):
        self.log_directory = Path(log_directory)
        self.log_directory.mkdir(parents=True, exist_ok=True)
        
        # Current log file
        self.current_log_file = None
        self.current_date = None
        
        # Thread pool for async file operations
        self.executor = ThreadPoolExecutor(max_workers=2)
        
        # Buffer for batch writing
        self.buffer: List[AuditEvent] = []
        self.buffer_size = 100
        self.flush_interval = 30  # seconds
        self.last_flush = time.time()
        
        # Start background flush task
        self._flush_task = None

    async def start(self):
        """Start the audit log storage."""
        logger.info("Starting audit log storage", directory=str(self.log_directory))
        
        # Start background flush task
        self._flush_task = asyncio.create_task(self._background_flush())

    async def stop(self):
        """Stop the audit log storage."""
        logger.info("Stopping audit log storage")
        
        # Cancel background task
        if self._flush_task:
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass
        
        # Flush remaining events
        await self.flush()
        
        # Shutdown executor
        self.executor.shutdown(wait=True)

    async def write_event(self, event: AuditEvent):
        """Write audit event to storage."""
        
        # Add to buffer
        self.buffer.append(event)
        
        # Flush if buffer is full
        if len(self.buffer) >= self.buffer_size:
            await self.flush()

    async def flush(self):
        """Flush buffered events to storage."""
        
        if not self.buffer:
            return
        
        try:
            # Get current log file
            log_file = await self._get_current_log_file()
            
            # Prepare events for writing
            events_to_write = self.buffer.copy()
            self.buffer.clear()
            
            # Write events asynchronously
            await self._write_events_to_file(log_file, events_to_write)
            
            self.last_flush = time.time()
            
            logger.debug("Flushed audit events", count=len(events_to_write))
            
        except Exception as e:
            logger.error("Failed to flush audit events", error=str(e))
            # Put events back in buffer for retry
            self.buffer.extend(events_to_write)

    async def _get_current_log_file(self) -> Path:
        """Get current log file path."""
        
        current_date = datetime.now().date()
        
        if self.current_date != current_date:
            self.current_date = current_date
            self.current_log_file = self.log_directory / f"audit-{current_date.isoformat()}.jsonl"
        
        return self.current_log_file

    async def _write_events_to_file(self, log_file: Path, events: List[AuditEvent]):
        """Write events to log file."""
        
        def write_sync():
            with open(log_file, "a", encoding="utf-8") as f:
                for event in events:
                    f.write(event.to_json() + "\n")
        
        # Execute in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(self.executor, write_sync)

    async def _background_flush(self):
        """Background task to flush events periodically."""
        
        while True:
            try:
                await asyncio.sleep(self.flush_interval)
                
                # Flush if enough time has passed
                if time.time() - self.last_flush >= self.flush_interval:
                    await self.flush()
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Background flush error", error=str(e))

    async def read_events(
        self, 
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        event_type: Optional[AuditEventType] = None,
        severity: Optional[AuditSeverity] = None,
        user_id: Optional[str] = None,
        limit: int = 1000
    ) -> List[Dict[str, Any]]:
        """Read audit events with filtering."""
        
        events = []
        
        # Determine date range
        if not start_date:
            start_date = datetime.now() - timedelta(days=7)
        if not end_date:
            end_date = datetime.now()
        
        # Get log files in date range
        log_files = await self._get_log_files_in_range(start_date, end_date)
        
        # Read events from files
        for log_file in log_files:
            file_events = await self._read_events_from_file(
                log_file, event_type, severity, user_id, limit - len(events)
            )
            events.extend(file_events)
            
            if len(events) >= limit:
                break
        
        # Sort by timestamp (most recent first)
        events.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        
        return events[:limit]

    async def _get_log_files_in_range(
        self, 
        start_date: datetime, 
        end_date: datetime
    ) -> List[Path]:
        """Get log files within date range."""
        
        log_files = []
        current_date = start_date.date()
        
        while current_date <= end_date.date():
            log_file = self.log_directory / f"audit-{current_date.isoformat()}.jsonl"
            if log_file.exists():
                log_files.append(log_file)
            current_date += timedelta(days=1)
        
        return log_files

    async def _read_events_from_file(
        self,
        log_file: Path,
        event_type: Optional[AuditEventType] = None,
        severity: Optional[AuditSeverity] = None,
        user_id: Optional[str] = None,
        limit: int = 1000
    ) -> List[Dict[str, Any]]:
        """Read events from a single log file."""
        
        events = []
        
        try:
            async with aiofiles.open(log_file, "r", encoding="utf-8") as f:
                async for line in f:
                    if len(events) >= limit:
                        break
                    
                    try:
                        event_data = json.loads(line.strip())
                        
                        # Apply filters
                        if event_type and event_data.get("event_type") != event_type.value:
                            continue
                        
                        if severity and event_data.get("severity") != severity.value:
                            continue
                        
                        if user_id and event_data.get("user_id") != user_id:
                            continue
                        
                        events.append(event_data)
                        
                    except json.JSONDecodeError:
                        logger.warning("Invalid JSON in audit log", file=str(log_file))
                        continue
        
        except Exception as e:
            logger.error("Failed to read audit log file", file=str(log_file), error=str(e))
        
        return events

    async def cleanup_old_logs(self, retention_days: int = 90):
        """Clean up old audit log files."""
        
        cutoff_date = datetime.now().date() - timedelta(days=retention_days)
        
        try:
            for log_file in self.log_directory.glob("audit-*.jsonl"):
                # Extract date from filename
                try:
                    date_str = log_file.stem.split("-", 1)[1]
                    file_date = datetime.fromisoformat(date_str).date()
                    
                    if file_date < cutoff_date:
                        log_file.unlink()
                        logger.info("Deleted old audit log", file=str(log_file))
                        
                except (ValueError, IndexError):
                    logger.warning("Invalid audit log filename", file=str(log_file))
        
        except Exception as e:
            logger.error("Failed to cleanup old audit logs", error=str(e))

    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage statistics."""
        
        try:
            log_files = list(self.log_directory.glob("audit-*.jsonl"))
            total_size = sum(f.stat().st_size for f in log_files)
            
            return {
                "log_directory": str(self.log_directory),
                "total_files": len(log_files),
                "total_size_bytes": total_size,
                "total_size_mb": round(total_size / (1024 * 1024), 2),
                "buffer_size": len(self.buffer),
                "last_flush": self.last_flush
            }
        
        except Exception as e:
            logger.error("Failed to get storage stats", error=str(e))
            return {"error": str(e)}


class AuditLogger:
    """Main audit logging system."""
    
    def __init__(self, storage: AuditLogStorage):
        self.storage = storage
        self.event_counter = 0
        
        # Event statistics
        self.event_stats: Dict[str, int] = {}
        self.severity_stats: Dict[str, int] = {}

    async def start(self):
        """Start the audit logger."""
        await self.storage.start()
        logger.info("Audit logger started")

    async def stop(self):
        """Stop the audit logger."""
        await self.storage.stop()
        logger.info("Audit logger stopped")

    async def log_event(
        self,
        event_type: AuditEventType,
        severity: AuditSeverity,
        message: str,
        context: Optional[SecurityContext] = None,
        **kwargs
    ):
        """Log an audit event."""
        
        self.event_counter += 1
        
        # Create audit event
        event = AuditEvent(
            event_id=f"audit-{int(time.time())}-{self.event_counter:06d}",
            event_type=event_type,
            severity=severity,
            timestamp=datetime.utcnow(),
            message=message,
            **kwargs
        )
        
        # Add security context if provided
        if context:
            event.user_id = context.user_id
            event.session_id = context.session_id
            event.client_ip = context.client_ip
            event.user_agent = context.user_agent
        
        # Update statistics
        self.event_stats[event_type.value] = self.event_stats.get(event_type.value, 0) + 1
        self.severity_stats[severity.value] = self.severity_stats.get(severity.value, 0) + 1
        
        # Write to storage
        await self.storage.write_event(event)
        
        # Log to structured logger as well
        logger.bind(
            event_id=event.event_id,
            event_type=event_type.value,
            severity=severity.value,
            user_id=event.user_id,
            client_ip=event.client_ip
        ).info(message)

    async def log_authentication(
        self,
        success: bool,
        context: SecurityContext,
        method: str = "unknown",
        error_message: Optional[str] = None
    ):
        """Log authentication event."""
        
        severity = AuditSeverity.INFO if success else AuditSeverity.WARNING
        message = f"Authentication {'successful' if success else 'failed'} using {method}"
        
        await self.log_event(
            AuditEventType.AUTHENTICATION,
            severity,
            message,
            context,
            operation="authenticate",
            success=success,
            error_message=error_message,
            metadata={"authentication_method": method}
        )

    async def log_authorization(
        self,
        success: bool,
        context: SecurityContext,
        operation: str,
        resource: str,
        error_message: Optional[str] = None
    ):
        """Log authorization event."""
        
        severity = AuditSeverity.INFO if success else AuditSeverity.WARNING
        message = f"Authorization {'granted' if success else 'denied'} for {operation} on {resource}"
        
        await self.log_event(
            AuditEventType.AUTHORIZATION,
            severity,
            message,
            context,
            operation=operation,
            resource=resource,
            success=success,
            error_message=error_message
        )

    async def log_docker_operation(
        self,
        operation: str,
        context: SecurityContext,
        resource: str,
        parameters: Optional[Dict[str, Any]] = None,
        success: Optional[bool] = None,
        duration_ms: Optional[float] = None,
        error_message: Optional[str] = None
    ):
        """Log Docker operation."""
        
        if success is None:
            severity = AuditSeverity.INFO
        else:
            severity = AuditSeverity.INFO if success else AuditSeverity.ERROR
        
        message = f"Docker operation {operation} on {resource}"
        if success is not None:
            message += f" - {'success' if success else 'failed'}"
        
        await self.log_event(
            AuditEventType.DOCKER_OPERATION,
            severity,
            message,
            context,
            operation=operation,
            resource=resource,
            parameters=parameters,
            success=success,
            duration_ms=duration_ms,
            error_message=error_message
        )

    async def log_mcp_request(
        self,
        method: str,
        context: SecurityContext,
        request_id: str,
        parameters: Optional[Dict[str, Any]] = None,
        success: Optional[bool] = None,
        duration_ms: Optional[float] = None,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None
    ):
        """Log MCP request."""
        
        if success is None:
            severity = AuditSeverity.INFO
        else:
            severity = AuditSeverity.INFO if success else AuditSeverity.ERROR
        
        message = f"MCP request {method}"
        if success is not None:
            message += f" - {'success' if success else 'failed'}"
        
        await self.log_event(
            AuditEventType.MCP_REQUEST,
            severity,
            message,
            context,
            request_id=request_id,
            method=method,
            parameters=parameters,
            success=success,
            duration_ms=duration_ms,
            error_code=error_code,
            error_message=error_message
        )

    async def log_api_access(
        self,
        method: str,
        endpoint: str,
        context: SecurityContext,
        status_code: int,
        duration_ms: float,
        request_id: Optional[str] = None
    ):
        """Log API access."""
        
        if status_code < 400:
            severity = AuditSeverity.INFO
        elif status_code < 500:
            severity = AuditSeverity.WARNING
        else:
            severity = AuditSeverity.ERROR
        
        message = f"{method} {endpoint} - {status_code}"
        
        await self.log_event(
            AuditEventType.API_ACCESS,
            severity,
            message,
            context,
            request_id=request_id,
            method=method,
            endpoint=endpoint,
            success=status_code < 400,
            duration_ms=duration_ms,
            metadata={"status_code": status_code}
        )

    async def log_security_violation(
        self,
        violation_type: str,
        context: SecurityContext,
        details: str,
        severity: AuditSeverity = AuditSeverity.WARNING
    ):
        """Log security violation."""
        
        message = f"Security violation: {violation_type} - {details}"
        
        await self.log_event(
            AuditEventType.SECURITY_VIOLATION,
            severity,
            message,
            context,
            operation=violation_type,
            error_message=details,
            success=False
        )

    async def log_configuration_change(
        self,
        change_type: str,
        context: SecurityContext,
        old_value: Any = None,
        new_value: Any = None,
        details: Optional[str] = None
    ):
        """Log configuration change."""
        
        message = f"Configuration changed: {change_type}"
        if details:
            message += f" - {details}"
        
        await self.log_event(
            AuditEventType.CONFIGURATION_CHANGE,
            AuditSeverity.INFO,
            message,
            context,
            operation=change_type,
            metadata={
                "old_value": str(old_value) if old_value is not None else None,
                "new_value": str(new_value) if new_value is not None else None
            }
        )

    async def log_system_event(
        self,
        event_name: str,
        severity: AuditSeverity,
        message: str,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Log system event."""
        
        await self.log_event(
            AuditEventType.SYSTEM_EVENT,
            severity,
            message,
            operation=event_name,
            metadata=metadata or {}
        )

    async def log_error(
        self,
        error_type: str,
        error_message: str,
        context: Optional[SecurityContext] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Log error event."""
        
        await self.log_event(
            AuditEventType.ERROR,
            AuditSeverity.ERROR,
            f"Error: {error_type} - {error_message}",
            context,
            operation=error_type,
            error_message=error_message,
            success=False,
            metadata=metadata or {}
        )

    async def get_events(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        event_type: Optional[AuditEventType] = None,
        severity: Optional[AuditSeverity] = None,
        user_id: Optional[str] = None,
        limit: int = 1000
    ) -> List[Dict[str, Any]]:
        """Get audit events with filtering."""
        
        return await self.storage.read_events(
            start_date, end_date, event_type, severity, user_id, limit
        )

    def get_statistics(self) -> Dict[str, Any]:
        """Get audit statistics."""
        
        return {
            "total_events": self.event_counter,
            "event_types": self.event_stats.copy(),
            "severity_levels": self.severity_stats.copy(),
            "storage": self.storage.get_storage_stats()
        }

    async def cleanup_old_logs(self, retention_days: int = 90):
        """Clean up old audit logs."""
        await self.storage.cleanup_old_logs(retention_days)