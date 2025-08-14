"""Debugging tools for Docker MCP Integration Service."""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
import structlog
from pathlib import Path

# Import types for type hints only
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .mcp_client import MCPClient
    from .docker_socket_client import DockerSocketClient
    from .exceptions import MCPError, DockerError

logger = structlog.get_logger(__name__)


class DebugLevel(Enum):
    """Debug levels for different types of debugging."""
    BASIC = "basic"
    DETAILED = "detailed"
    VERBOSE = "verbose"
    TRACE = "trace"


@dataclass
class MCPProtocolTrace:
    """Trace information for MCP protocol communication."""
    timestamp: datetime
    direction: str  # "request" or "response"
    method: Optional[str] = None
    message_id: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    duration_ms: Optional[float] = None
    connection_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "direction": self.direction,
            "method": self.method,
            "message_id": self.message_id,
            "payload": self.payload,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "connection_id": self.connection_id
        }


@dataclass
class DockerOperationTrace:
    """Trace information for Docker operations."""
    timestamp: datetime
    operation: str
    resource: str
    parameters: Optional[Dict[str, Any]] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    duration_ms: Optional[float] = None
    source: str = "unknown"  # "mcp", "socket", "fallback"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "operation": self.operation,
            "resource": self.resource,
            "parameters": self.parameters,
            "result": self.result,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "source": self.source
        }


class MCPProtocolDebugger:
    """Debugger for MCP protocol communication."""
    
    def __init__(self, max_traces: int = 1000):
        self.max_traces = max_traces
        self.traces: List[MCPProtocolTrace] = []
        self.active_requests: Dict[str, MCPProtocolTrace] = {}
        self.debug_level = DebugLevel.BASIC
        self.enabled = True
        
        # Statistics
        self.stats = {
            "total_requests": 0,
            "total_responses": 0,
            "total_errors": 0,
            "average_response_time": 0.0,
            "methods": {},
            "error_types": {}
        }
    
    def set_debug_level(self, level: DebugLevel):
        """Set the debug level."""
        self.debug_level = level
        logger.info("MCP protocol debug level changed", level=level.value)
    
    def enable(self):
        """Enable MCP protocol debugging."""
        self.enabled = True
        logger.info("MCP protocol debugging enabled")
    
    def disable(self):
        """Disable MCP protocol debugging."""
        self.enabled = False
        logger.info("MCP protocol debugging disabled")
    
    def trace_request(
        self,
        method: str,
        message_id: str,
        payload: Dict[str, Any],
        connection_id: Optional[str] = None
    ):
        """Trace an outgoing MCP request."""
        if not self.enabled:
            return
        
        trace = MCPProtocolTrace(
            timestamp=datetime.utcnow(),
            direction="request",
            method=method,
            message_id=message_id,
            payload=payload if self.debug_level in [DebugLevel.DETAILED, DebugLevel.VERBOSE, DebugLevel.TRACE] else None,
            connection_id=connection_id
        )
        
        self.active_requests[message_id] = trace
        self._add_trace(trace)
        
        # Update statistics
        self.stats["total_requests"] += 1
        self.stats["methods"][method] = self.stats["methods"].get(method, 0) + 1
        
        if self.debug_level in [DebugLevel.VERBOSE, DebugLevel.TRACE]:
            logger.debug("MCP request traced", 
                        method=method, 
                        message_id=message_id,
                        connection_id=connection_id,
                        payload_size=len(json.dumps(payload)) if payload else 0)
    
    def trace_response(
        self,
        message_id: str,
        payload: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
        connection_id: Optional[str] = None
    ):
        """Trace an incoming MCP response."""
        if not self.enabled:
            return
        
        # Calculate duration if we have the matching request
        duration_ms = None
        if message_id in self.active_requests:
            request_trace = self.active_requests[message_id]
            duration_ms = (datetime.utcnow() - request_trace.timestamp).total_seconds() * 1000
            del self.active_requests[message_id]
        
        trace = MCPProtocolTrace(
            timestamp=datetime.utcnow(),
            direction="response",
            message_id=message_id,
            payload=payload if self.debug_level in [DebugLevel.DETAILED, DebugLevel.VERBOSE, DebugLevel.TRACE] else None,
            error=error,
            duration_ms=duration_ms,
            connection_id=connection_id
        )
        
        self._add_trace(trace)
        
        # Update statistics
        self.stats["total_responses"] += 1
        if error:
            self.stats["total_errors"] += 1
            error_type = error.split(":")[0] if ":" in error else error
            self.stats["error_types"][error_type] = self.stats["error_types"].get(error_type, 0) + 1
        
        if duration_ms:
            # Update average response time
            total_responses = self.stats["total_responses"]
            current_avg = self.stats["average_response_time"]
            self.stats["average_response_time"] = ((current_avg * (total_responses - 1)) + duration_ms) / total_responses
        
        if self.debug_level in [DebugLevel.VERBOSE, DebugLevel.TRACE]:
            logger.debug("MCP response traced", 
                        message_id=message_id,
                        connection_id=connection_id,
                        duration_ms=duration_ms,
                        error=error,
                        payload_size=len(json.dumps(payload)) if payload else 0)
    
    def _add_trace(self, trace: MCPProtocolTrace):
        """Add trace to the collection."""
        self.traces.append(trace)
        
        # Maintain max traces limit
        if len(self.traces) > self.max_traces:
            self.traces = self.traces[-self.max_traces:]
    
    def get_traces(
        self,
        limit: int = 100,
        method: Optional[str] = None,
        direction: Optional[str] = None,
        since: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """Get traces with optional filtering."""
        filtered_traces = self.traces
        
        # Apply filters
        if method:
            filtered_traces = [t for t in filtered_traces if t.method == method]
        
        if direction:
            filtered_traces = [t for t in filtered_traces if t.direction == direction]
        
        if since:
            filtered_traces = [t for t in filtered_traces if t.timestamp >= since]
        
        # Sort by timestamp (most recent first) and limit
        filtered_traces.sort(key=lambda x: x.timestamp, reverse=True)
        return [trace.to_dict() for trace in filtered_traces[:limit]]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get debugging statistics."""
        return {
            "enabled": self.enabled,
            "debug_level": self.debug_level.value,
            "total_traces": len(self.traces),
            "active_requests": len(self.active_requests),
            "statistics": self.stats.copy()
        }
    
    def clear_traces(self):
        """Clear all traces."""
        self.traces.clear()
        self.active_requests.clear()
        logger.info("MCP protocol traces cleared")
    
    def export_traces(self, file_path: str, format: str = "json"):
        """Export traces to file."""
        try:
            traces_data = {
                "export_timestamp": datetime.utcnow().isoformat(),
                "debug_level": self.debug_level.value,
                "statistics": self.stats,
                "traces": [trace.to_dict() for trace in self.traces]
            }
            
            with open(file_path, 'w') as f:
                if format == "json":
                    json.dump(traces_data, f, indent=2)
                else:
                    raise ValueError(f"Unsupported export format: {format}")
            
            logger.info("MCP traces exported", file_path=file_path, count=len(self.traces))
            
        except Exception as e:
            logger.error("Failed to export MCP traces", error=str(e), file_path=file_path)
            raise


class DockerOperationDebugger:
    """Debugger for Docker operations."""
    
    def __init__(self, max_traces: int = 1000):
        self.max_traces = max_traces
        self.traces: List[DockerOperationTrace] = []
        self.debug_level = DebugLevel.BASIC
        self.enabled = True
        
        # Statistics
        self.stats = {
            "total_operations": 0,
            "successful_operations": 0,
            "failed_operations": 0,
            "operations_by_type": {},
            "operations_by_source": {},
            "average_duration": 0.0
        }
    
    def set_debug_level(self, level: DebugLevel):
        """Set the debug level."""
        self.debug_level = level
        logger.info("Docker operation debug level changed", level=level.value)
    
    def enable(self):
        """Enable Docker operation debugging."""
        self.enabled = True
        logger.info("Docker operation debugging enabled")
    
    def disable(self):
        """Disable Docker operation debugging."""
        self.enabled = False
        logger.info("Docker operation debugging disabled")
    
    def trace_operation(
        self,
        operation: str,
        resource: str,
        parameters: Optional[Dict[str, Any]] = None,
        result: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
        duration_ms: Optional[float] = None,
        source: str = "unknown"
    ):
        """Trace a Docker operation."""
        if not self.enabled:
            return
        
        trace = DockerOperationTrace(
            timestamp=datetime.utcnow(),
            operation=operation,
            resource=resource,
            parameters=parameters if self.debug_level in [DebugLevel.DETAILED, DebugLevel.VERBOSE, DebugLevel.TRACE] else None,
            result=result if self.debug_level in [DebugLevel.VERBOSE, DebugLevel.TRACE] else None,
            error=error,
            duration_ms=duration_ms,
            source=source
        )
        
        self._add_trace(trace)
        
        # Update statistics
        self.stats["total_operations"] += 1
        if error:
            self.stats["failed_operations"] += 1
        else:
            self.stats["successful_operations"] += 1
        
        self.stats["operations_by_type"][operation] = self.stats["operations_by_type"].get(operation, 0) + 1
        self.stats["operations_by_source"][source] = self.stats["operations_by_source"].get(source, 0) + 1
        
        if duration_ms:
            # Update average duration
            total_ops = self.stats["total_operations"]
            current_avg = self.stats["average_duration"]
            self.stats["average_duration"] = ((current_avg * (total_ops - 1)) + duration_ms) / total_ops
        
        if self.debug_level in [DebugLevel.VERBOSE, DebugLevel.TRACE]:
            logger.debug("Docker operation traced",
                        operation=operation,
                        resource=resource,
                        source=source,
                        duration_ms=duration_ms,
                        error=error,
                        success=error is None)
    
    def _add_trace(self, trace: DockerOperationTrace):
        """Add trace to the collection."""
        self.traces.append(trace)
        
        # Maintain max traces limit
        if len(self.traces) > self.max_traces:
            self.traces = self.traces[-self.max_traces:]
    
    def get_traces(
        self,
        limit: int = 100,
        operation: Optional[str] = None,
        source: Optional[str] = None,
        since: Optional[datetime] = None,
        errors_only: bool = False
    ) -> List[Dict[str, Any]]:
        """Get traces with optional filtering."""
        filtered_traces = self.traces
        
        # Apply filters
        if operation:
            filtered_traces = [t for t in filtered_traces if t.operation == operation]
        
        if source:
            filtered_traces = [t for t in filtered_traces if t.source == source]
        
        if since:
            filtered_traces = [t for t in filtered_traces if t.timestamp >= since]
        
        if errors_only:
            filtered_traces = [t for t in filtered_traces if t.error is not None]
        
        # Sort by timestamp (most recent first) and limit
        filtered_traces.sort(key=lambda x: x.timestamp, reverse=True)
        return [trace.to_dict() for trace in filtered_traces[:limit]]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get debugging statistics."""
        return {
            "enabled": self.enabled,
            "debug_level": self.debug_level.value,
            "total_traces": len(self.traces),
            "statistics": self.stats.copy()
        }
    
    def clear_traces(self):
        """Clear all traces."""
        self.traces.clear()
        logger.info("Docker operation traces cleared")
    
    def export_traces(self, file_path: str, format: str = "json"):
        """Export traces to file."""
        try:
            traces_data = {
                "export_timestamp": datetime.utcnow().isoformat(),
                "debug_level": self.debug_level.value,
                "statistics": self.stats,
                "traces": [trace.to_dict() for trace in self.traces]
            }
            
            with open(file_path, 'w') as f:
                if format == "json":
                    json.dump(traces_data, f, indent=2)
                else:
                    raise ValueError(f"Unsupported export format: {format}")
            
            logger.info("Docker operation traces exported", file_path=file_path, count=len(self.traces))
            
        except Exception as e:
            logger.error("Failed to export Docker operation traces", error=str(e), file_path=file_path)
            raise


class DebugManager:
    """Central manager for all debugging tools."""
    
    def __init__(self):
        self.mcp_debugger = MCPProtocolDebugger()
        self.docker_debugger = DockerOperationDebugger()
        self.enabled = True
        self.debug_level = DebugLevel.BASIC
    
    def set_debug_level(self, level: DebugLevel):
        """Set debug level for all debuggers."""
        self.debug_level = level
        self.mcp_debugger.set_debug_level(level)
        self.docker_debugger.set_debug_level(level)
        logger.info("Global debug level changed", level=level.value)
    
    def enable_all(self):
        """Enable all debugging."""
        self.enabled = True
        self.mcp_debugger.enable()
        self.docker_debugger.enable()
        logger.info("All debugging enabled")
    
    def disable_all(self):
        """Disable all debugging."""
        self.enabled = False
        self.mcp_debugger.disable()
        self.docker_debugger.disable()
        logger.info("All debugging disabled")
    
    def get_status(self) -> Dict[str, Any]:
        """Get overall debugging status."""
        return {
            "enabled": self.enabled,
            "debug_level": self.debug_level.value,
            "mcp_debugger": self.mcp_debugger.get_statistics(),
            "docker_debugger": self.docker_debugger.get_statistics()
        }
    
    def clear_all_traces(self):
        """Clear all traces from all debuggers."""
        self.mcp_debugger.clear_traces()
        self.docker_debugger.clear_traces()
        logger.info("All debug traces cleared")
    
    def export_all_traces(self, directory: str):
        """Export all traces to a directory."""
        try:
            Path(directory).mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            
            # Export MCP traces
            mcp_file = Path(directory) / f"mcp_traces_{timestamp}.json"
            self.mcp_debugger.export_traces(str(mcp_file))
            
            # Export Docker traces
            docker_file = Path(directory) / f"docker_traces_{timestamp}.json"
            self.docker_debugger.export_traces(str(docker_file))
            
            # Export combined status
            status_file = Path(directory) / f"debug_status_{timestamp}.json"
            with open(status_file, 'w') as f:
                json.dump(self.get_status(), f, indent=2)
            
            logger.info("All debug traces exported", directory=directory)
            
        except Exception as e:
            logger.error("Failed to export all debug traces", error=str(e), directory=directory)
            raise


# Global debug manager instance
debug_manager = DebugManager()


def get_debug_manager() -> DebugManager:
    """Get the global debug manager instance."""
    return debug_manager


# Convenience functions for easy debugging
def trace_mcp_request(method: str, message_id: str, payload: Dict[str, Any], connection_id: Optional[str] = None):
    """Convenience function to trace MCP request."""
    debug_manager.mcp_debugger.trace_request(method, message_id, payload, connection_id)


def trace_mcp_response(message_id: str, payload: Optional[Dict[str, Any]] = None, error: Optional[str] = None, connection_id: Optional[str] = None):
    """Convenience function to trace MCP response."""
    debug_manager.mcp_debugger.trace_response(message_id, payload, error, connection_id)


def trace_docker_operation(operation: str, resource: str, **kwargs):
    """Convenience function to trace Docker operation."""
    debug_manager.docker_debugger.trace_operation(operation, resource, **kwargs)


# Decorator for automatic tracing
def trace_docker_op(operation: str, resource_param: str = "resource"):
    """Decorator to automatically trace Docker operations."""
    def decorator(func: Callable) -> Callable:
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            resource = kwargs.get(resource_param, "unknown")
            error = None
            result = None
            
            try:
                result = await func(*args, **kwargs)
                return result
            except Exception as e:
                error = str(e)
                raise
            finally:
                duration_ms = (time.time() - start_time) * 1000
                trace_docker_operation(
                    operation=operation,
                    resource=resource,
                    parameters=kwargs if debug_manager.debug_level in [DebugLevel.DETAILED, DebugLevel.VERBOSE, DebugLevel.TRACE] else None,
                    result=result if debug_manager.debug_level in [DebugLevel.VERBOSE, DebugLevel.TRACE] else None,
                    error=error,
                    duration_ms=duration_ms,
                    source="traced"
                )
        
        return wrapper
    return decorator