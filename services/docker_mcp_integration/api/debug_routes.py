"""API routes for debugging and logging capabilities."""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field
import structlog

from core.debug_tools import get_debug_manager, DebugLevel
from core.log_aggregator import LogAggregator, LogLevel, EventType
from core.service_manager import ServiceManager

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/debug", tags=["debugging"])


# Request/Response Models
class DebugStatusResponse(BaseModel):
    """Debug status response model."""
    enabled: bool
    debug_level: str
    mcp_debugger: Dict[str, Any]
    docker_debugger: Dict[str, Any]


class DebugLevelRequest(BaseModel):
    """Debug level change request."""
    level: str = Field(..., description="Debug level: basic, detailed, verbose, trace")


class MCPTraceResponse(BaseModel):
    """MCP trace response model."""
    traces: List[Dict[str, Any]]
    total_count: int
    filtered_count: int


class DockerTraceResponse(BaseModel):
    """Docker operation trace response model."""
    traces: List[Dict[str, Any]]
    total_count: int
    filtered_count: int


class LogQueryRequest(BaseModel):
    """Log query request model."""
    limit: int = Field(default=100, ge=1, le=1000)
    level: Optional[str] = None
    service: Optional[str] = None
    container: Optional[str] = None
    since_hours: Optional[int] = Field(default=None, ge=1, le=168)  # Max 1 week


class EventQueryRequest(BaseModel):
    """Event query request model."""
    limit: int = Field(default=100, ge=1, le=1000)
    event_type: Optional[str] = None
    service: Optional[str] = None
    container: Optional[str] = None
    since_hours: Optional[int] = Field(default=None, ge=1, le=168)  # Max 1 week


class LogAggregationResponse(BaseModel):
    """Log aggregation response model."""
    logs: List[Dict[str, Any]]
    events: List[Dict[str, Any]]
    statistics: Dict[str, Any]


class ExportRequest(BaseModel):
    """Export request model."""
    format: str = Field(default="json", description="Export format: json")
    include_mcp_traces: bool = True
    include_docker_traces: bool = True
    include_logs: bool = True
    include_events: bool = True


# Dependency to get service manager
async def get_service_manager() -> ServiceManager:
    """Get service manager from app state."""
    # This would be injected by FastAPI dependency system
    # For now, we'll assume it's available globally
    from ..main import service_manager
    if not service_manager:
        raise HTTPException(status_code=503, detail="Service manager not available")
    return service_manager


@router.get("/status", response_model=DebugStatusResponse)
async def get_debug_status():
    """Get current debugging status."""
    try:
        debug_manager = get_debug_manager()
        status = debug_manager.get_status()
        
        return DebugStatusResponse(
            enabled=status["enabled"],
            debug_level=status["debug_level"],
            mcp_debugger=status["mcp_debugger"],
            docker_debugger=status["docker_debugger"]
        )
    
    except Exception as e:
        logger.error("Failed to get debug status", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/level")
async def set_debug_level(request: DebugLevelRequest):
    """Set the global debug level."""
    try:
        # Validate debug level
        try:
            level = DebugLevel(request.level.lower())
        except ValueError:
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid debug level. Must be one of: {[l.value for l in DebugLevel]}"
            )
        
        debug_manager = get_debug_manager()
        debug_manager.set_debug_level(level)
        
        logger.info("Debug level changed", level=level.value)
        
        return {"message": f"Debug level set to {level.value}", "level": level.value}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to set debug level", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/enable")
async def enable_debugging():
    """Enable all debugging."""
    try:
        debug_manager = get_debug_manager()
        debug_manager.enable_all()
        
        logger.info("Debugging enabled")
        
        return {"message": "Debugging enabled", "enabled": True}
    
    except Exception as e:
        logger.error("Failed to enable debugging", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/disable")
async def disable_debugging():
    """Disable all debugging."""
    try:
        debug_manager = get_debug_manager()
        debug_manager.disable_all()
        
        logger.info("Debugging disabled")
        
        return {"message": "Debugging disabled", "enabled": False}
    
    except Exception as e:
        logger.error("Failed to disable debugging", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/mcp/traces", response_model=MCPTraceResponse)
async def get_mcp_traces(
    limit: int = Query(default=100, ge=1, le=1000),
    method: Optional[str] = Query(default=None),
    direction: Optional[str] = Query(default=None),
    since_hours: Optional[int] = Query(default=None, ge=1, le=168)
):
    """Get MCP protocol traces."""
    try:
        debug_manager = get_debug_manager()
        
        # Calculate since timestamp
        since = None
        if since_hours:
            since = datetime.utcnow() - timedelta(hours=since_hours)
        
        traces = debug_manager.mcp_debugger.get_traces(
            limit=limit,
            method=method,
            direction=direction,
            since=since
        )
        
        total_count = len(debug_manager.mcp_debugger.traces)
        
        return MCPTraceResponse(
            traces=traces,
            total_count=total_count,
            filtered_count=len(traces)
        )
    
    except Exception as e:
        logger.error("Failed to get MCP traces", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/docker/traces", response_model=DockerTraceResponse)
async def get_docker_traces(
    limit: int = Query(default=100, ge=1, le=1000),
    operation: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    errors_only: bool = Query(default=False),
    since_hours: Optional[int] = Query(default=None, ge=1, le=168)
):
    """Get Docker operation traces."""
    try:
        debug_manager = get_debug_manager()
        
        # Calculate since timestamp
        since = None
        if since_hours:
            since = datetime.utcnow() - timedelta(hours=since_hours)
        
        traces = debug_manager.docker_debugger.get_traces(
            limit=limit,
            operation=operation,
            source=source,
            since=since,
            errors_only=errors_only
        )
        
        total_count = len(debug_manager.docker_debugger.traces)
        
        return DockerTraceResponse(
            traces=traces,
            total_count=total_count,
            filtered_count=len(traces)
        )
    
    except Exception as e:
        logger.error("Failed to get Docker traces", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/traces")
async def clear_all_traces():
    """Clear all debug traces."""
    try:
        debug_manager = get_debug_manager()
        debug_manager.clear_all_traces()
        
        logger.info("All debug traces cleared")
        
        return {"message": "All debug traces cleared"}
    
    except Exception as e:
        logger.error("Failed to clear debug traces", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/export")
async def export_debug_data(request: ExportRequest):
    """Export debug data to files."""
    try:
        debug_manager = get_debug_manager()
        
        # Create export directory with timestamp
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        export_dir = f"logs/debug_export_{timestamp}"
        
        debug_manager.export_all_traces(export_dir)
        
        logger.info("Debug data exported", directory=export_dir)
        
        return {
            "message": "Debug data exported successfully",
            "export_directory": export_dir,
            "timestamp": timestamp
        }
    
    except Exception as e:
        logger.error("Failed to export debug data", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/logs/aggregated", response_model=LogAggregationResponse)
async def get_aggregated_logs(
    request: LogQueryRequest = Depends(),
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get aggregated container logs."""
    try:
        # Get log aggregator from service manager
        log_aggregator = getattr(service_manager, 'log_aggregator', None)
        if not log_aggregator:
            raise HTTPException(status_code=503, detail="Log aggregator not available")
        
        # Calculate since timestamp
        since = None
        if request.since_hours:
            since = datetime.utcnow() - timedelta(hours=request.since_hours)
        
        # Parse log level
        level = None
        if request.level:
            try:
                level = LogLevel(request.level.lower())
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid log level. Must be one of: {[l.value for l in LogLevel]}"
                )
        
        # Get logs
        logs = log_aggregator.get_logs(
            limit=request.limit,
            level=level,
            service=request.service,
            container=request.container,
            since=since
        )
        
        # Get events (empty for now, can be extended)
        events = []
        
        # Get statistics
        statistics = log_aggregator.get_statistics()
        
        return LogAggregationResponse(
            logs=logs,
            events=events,
            statistics=statistics
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get aggregated logs", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/events/aggregated")
async def get_aggregated_events(
    request: EventQueryRequest = Depends(),
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get aggregated container events."""
    try:
        # Get log aggregator from service manager
        log_aggregator = getattr(service_manager, 'log_aggregator', None)
        if not log_aggregator:
            raise HTTPException(status_code=503, detail="Log aggregator not available")
        
        # Calculate since timestamp
        since = None
        if request.since_hours:
            since = datetime.utcnow() - timedelta(hours=request.since_hours)
        
        # Parse event type
        event_type = None
        if request.event_type:
            try:
                event_type = EventType(request.event_type.lower())
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid event type. Must be one of: {[e.value for e in EventType]}"
                )
        
        # Get events
        events = log_aggregator.get_events(
            limit=request.limit,
            event_type=event_type,
            service=request.service,
            container=request.container,
            since=since
        )
        
        return {
            "events": events,
            "total_count": len(events),
            "statistics": log_aggregator.get_statistics()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get aggregated events", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/logs/start-monitoring")
async def start_log_monitoring(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Start log aggregation monitoring."""
    try:
        log_aggregator = getattr(service_manager, 'log_aggregator', None)
        if not log_aggregator:
            raise HTTPException(status_code=503, detail="Log aggregator not available")
        
        if log_aggregator.is_monitoring:
            return {"message": "Log monitoring already active", "monitoring": True}
        
        await log_aggregator.start_monitoring()
        
        logger.info("Log aggregation monitoring started")
        
        return {"message": "Log monitoring started", "monitoring": True}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to start log monitoring", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/logs/stop-monitoring")
async def stop_log_monitoring(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Stop log aggregation monitoring."""
    try:
        log_aggregator = getattr(service_manager, 'log_aggregator', None)
        if not log_aggregator:
            raise HTTPException(status_code=503, detail="Log aggregator not available")
        
        if not log_aggregator.is_monitoring:
            return {"message": "Log monitoring not active", "monitoring": False}
        
        await log_aggregator.stop_monitoring()
        
        logger.info("Log aggregation monitoring stopped")
        
        return {"message": "Log monitoring stopped", "monitoring": False}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to stop log monitoring", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/logs/clear")
async def clear_aggregated_logs(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Clear all aggregated logs and events."""
    try:
        log_aggregator = getattr(service_manager, 'log_aggregator', None)
        if not log_aggregator:
            raise HTTPException(status_code=503, detail="Log aggregator not available")
        
        log_aggregator.clear_logs()
        
        logger.info("Aggregated logs cleared")
        
        return {"message": "All aggregated logs and events cleared"}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to clear aggregated logs", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/logs/statistics")
async def get_log_statistics(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get log aggregation statistics."""
    try:
        log_aggregator = getattr(service_manager, 'log_aggregator', None)
        if not log_aggregator:
            raise HTTPException(status_code=503, detail="Log aggregator not available")
        
        statistics = log_aggregator.get_statistics()
        
        return {
            "statistics": statistics,
            "debug_status": get_debug_manager().get_status()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get log statistics", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))