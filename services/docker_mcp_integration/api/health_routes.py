"""Health monitoring API routes for Docker MCP Integration Service."""

from fastapi import APIRouter, HTTPException, Depends, Request, Query
from typing import List, Optional, Dict, Any
from datetime import datetime

from core.service_manager import ServiceManager
from core.health_monitor import HealthStatus, AlertSeverity

router = APIRouter(prefix="/health", tags=["health"])

# Dependency to get service manager from app state
async def get_service_manager(request: Request) -> ServiceManager:
    """Get service manager instance from app state."""
    service_manager = getattr(request.app.state, 'service_manager', None)
    if service_manager is None:
        raise HTTPException(status_code=503, detail="Service manager not initialized")
    return service_manager


@router.get("/status")
async def get_health_status(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get comprehensive health status."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            # Fallback to basic health check
            basic_health = await service_manager.health_check()
            return {
                "status": "healthy" if basic_health.get("overall", False) else "unhealthy",
                "message": "Basic health check (comprehensive monitoring not available)",
                "components": basic_health,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        system_health = service_manager.health_monitor.get_system_health()
        
        return {
            "status": system_health.overall_status.value,
            "uptime_seconds": system_health.uptime_seconds,
            "last_updated": system_health.last_updated.isoformat(),
            "components": {
                name: {
                    "status": health.status.value,
                    "message": health.message,
                    "last_check": health.last_check.isoformat(),
                    "response_time_ms": health.response_time_ms,
                    "error_count": health.error_count,
                    "warning_count": health.warning_count,
                    "details": health.details
                }
                for name, health in system_health.components.items()
            },
            "active_alerts": len(system_health.alerts),
            "metadata": system_health.metadata
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/components")
async def get_component_health(
    component: Optional[str] = Query(None, description="Specific component to check"),
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get health status for all components or a specific component."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            raise HTTPException(status_code=503, detail="Health monitoring not available")
        
        if component:
            component_health = service_manager.health_monitor.get_component_health(component)
            if not component_health:
                raise HTTPException(status_code=404, detail=f"Component '{component}' not found")
            
            return {
                "component": component,
                "status": component_health.status.value,
                "message": component_health.message,
                "last_check": component_health.last_check.isoformat(),
                "response_time_ms": component_health.response_time_ms,
                "error_count": component_health.error_count,
                "warning_count": component_health.warning_count,
                "details": component_health.details
            }
        else:
            system_health = service_manager.health_monitor.get_system_health()
            return {
                "components": {
                    name: {
                        "status": health.status.value,
                        "message": health.message,
                        "last_check": health.last_check.isoformat(),
                        "response_time_ms": health.response_time_ms,
                        "error_count": health.error_count,
                        "warning_count": health.warning_count,
                        "details": health.details
                    }
                    for name, health in system_health.components.items()
                },
                "total_components": len(system_health.components),
                "healthy_components": sum(1 for h in system_health.components.values() 
                                        if h.status == HealthStatus.HEALTHY),
                "degraded_components": sum(1 for h in system_health.components.values() 
                                         if h.status == HealthStatus.DEGRADED),
                "unhealthy_components": sum(1 for h in system_health.components.values() 
                                          if h.status == HealthStatus.UNHEALTHY)
            }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/alerts")
async def get_health_alerts(
    severity: Optional[str] = Query(None, description="Filter by severity (info, warning, critical)"),
    component: Optional[str] = Query(None, description="Filter by component"),
    active_only: bool = Query(True, description="Show only active alerts"),
    limit: int = Query(50, description="Maximum number of alerts to return"),
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get health alerts."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            raise HTTPException(status_code=503, detail="Health monitoring not available")
        
        if active_only:
            alerts = service_manager.health_monitor.get_active_alerts()
        else:
            alerts = service_manager.health_monitor.get_alert_history(limit)
        
        # Apply filters
        if severity:
            try:
                severity_enum = AlertSeverity(severity.lower())
                alerts = [alert for alert in alerts if alert.severity == severity_enum]
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid severity: {severity}")
        
        if component:
            alerts = [alert for alert in alerts if alert.component == component]
        
        # Limit results
        alerts = alerts[:limit]
        
        return {
            "alerts": [
                {
                    "id": alert.id,
                    "severity": alert.severity.value,
                    "title": alert.title,
                    "message": alert.message,
                    "component": alert.component,
                    "timestamp": alert.timestamp.isoformat(),
                    "resolved": alert.resolved,
                    "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None,
                    "metadata": alert.metadata
                }
                for alert in alerts
            ],
            "total_alerts": len(alerts),
            "filters": {
                "severity": severity,
                "component": component,
                "active_only": active_only,
                "limit": limit
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/mcp")
async def get_mcp_health(
    server: Optional[str] = Query(None, description="Specific MCP server to check"),
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get MCP server health status."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            raise HTTPException(status_code=503, detail="Health monitoring not available")
        
        mcp_health_monitor = service_manager.health_monitor.mcp_health_monitor
        
        if server:
            server_health = mcp_health_monitor.get_server_health(server)
            if not server_health:
                raise HTTPException(status_code=404, detail=f"MCP server '{server}' not found")
            
            return {
                "server": server,
                "status": server_health.overall_status.value,
                "last_check": server_health.last_check.isoformat(),
                "uptime_seconds": server_health.uptime_seconds,
                "consecutive_failures": server_health.consecutive_failures,
                "availability_percentage": server_health.availability_percentage,
                "error_count": server_health.error_count,
                "warning_count": server_health.warning_count,
                "last_success": server_health.last_success.isoformat() if server_health.last_success else None,
                "checks": [
                    {
                        "name": check.name,
                        "status": check.status.value,
                        "message": check.message,
                        "response_time_ms": check.response_time_ms,
                        "timestamp": check.timestamp.isoformat() if check.timestamp else None,
                        "details": check.details
                    }
                    for check in (server_health.checks or [])
                ]
            }
        else:
            all_server_health = mcp_health_monitor.get_all_server_health()
            
            return {
                "servers": {
                    name: {
                        "status": health.overall_status.value,
                        "last_check": health.last_check.isoformat(),
                        "consecutive_failures": health.consecutive_failures,
                        "availability_percentage": health.availability_percentage,
                        "error_count": health.error_count,
                        "warning_count": health.warning_count
                    }
                    for name, health in all_server_health.items()
                },
                "summary": {
                    "total_servers": len(all_server_health),
                    "healthy_servers": sum(1 for h in all_server_health.values() 
                                         if h.overall_status.value == "healthy"),
                    "degraded_servers": sum(1 for h in all_server_health.values() 
                                          if h.overall_status.value == "degraded"),
                    "unhealthy_servers": sum(1 for h in all_server_health.values() 
                                           if h.overall_status.value == "unhealthy")
                }
            }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/mcp/{server_name}/history")
async def get_mcp_health_history(
    server_name: str,
    limit: int = Query(50, description="Maximum number of history entries"),
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get MCP server health check history."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            raise HTTPException(status_code=503, detail="Health monitoring not available")
        
        mcp_health_monitor = service_manager.health_monitor.mcp_health_monitor
        history = mcp_health_monitor.get_health_history(server_name, limit)
        
        if not history:
            raise HTTPException(status_code=404, detail=f"No history found for server '{server_name}'")
        
        return {
            "server": server_name,
            "history": [
                {
                    "name": check.name,
                    "status": check.status.value,
                    "message": check.message,
                    "response_time_ms": check.response_time_ms,
                    "timestamp": check.timestamp.isoformat() if check.timestamp else None,
                    "details": check.details
                }
                for check in history
            ],
            "total_entries": len(history),
            "limit": limit
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/check")
async def force_health_check(
    component: Optional[str] = Query(None, description="Specific component to check"),
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Force an immediate health check."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            # Fallback to basic health check
            basic_health = await service_manager.health_check()
            return {
                "status": "completed",
                "message": "Basic health check completed",
                "results": basic_health,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        if component == "mcp":
            # Force MCP health check
            mcp_health_monitor = service_manager.health_monitor.mcp_health_monitor
            servers = mcp_health_monitor.get_all_server_health()
            
            results = {}
            for server_name in servers:
                checks = await mcp_health_monitor.force_health_check(server_name)
                results[server_name] = [
                    {
                        "name": check.name,
                        "status": check.status.value,
                        "message": check.message,
                        "response_time_ms": check.response_time_ms
                    }
                    for check in checks
                ]
            
            return {
                "status": "completed",
                "message": "MCP health check completed",
                "results": results,
                "timestamp": datetime.utcnow().isoformat()
            }
        else:
            # Force comprehensive health check
            system_health = await service_manager.health_monitor.force_health_check()
            
            return {
                "status": "completed",
                "message": "Comprehensive health check completed",
                "overall_status": system_health.overall_status.value,
                "components": {
                    name: {
                        "status": health.status.value,
                        "message": health.message,
                        "response_time_ms": health.response_time_ms
                    }
                    for name, health in system_health.components.items()
                },
                "timestamp": datetime.utcnow().isoformat()
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/thresholds")
async def get_health_thresholds(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get current health monitoring thresholds."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            raise HTTPException(status_code=503, detail="Health monitoring not available")
        
        return {
            "thresholds": service_manager.health_monitor.thresholds,
            "description": {
                "cpu_warning": "CPU usage percentage that triggers warning",
                "cpu_critical": "CPU usage percentage that triggers critical alert",
                "memory_warning": "Memory usage percentage that triggers warning",
                "memory_critical": "Memory usage percentage that triggers critical alert",
                "disk_warning": "Disk usage percentage that triggers warning",
                "disk_critical": "Disk usage percentage that triggers critical alert",
                "response_time_warning": "Response time in ms that triggers warning",
                "response_time_critical": "Response time in ms that triggers critical alert",
                "error_rate_warning": "Error rate percentage that triggers warning",
                "error_rate_critical": "Error rate percentage that triggers critical alert"
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/thresholds/{threshold_name}")
async def update_health_threshold(
    threshold_name: str,
    value: float,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Update a health monitoring threshold."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            raise HTTPException(status_code=503, detail="Health monitoring not available")
        
        valid_thresholds = service_manager.health_monitor.thresholds.keys()
        if threshold_name not in valid_thresholds:
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid threshold name. Valid options: {list(valid_thresholds)}"
            )
        
        if value < 0 or value > 100:
            raise HTTPException(
                status_code=400, 
                detail="Threshold value must be between 0 and 100"
            )
        
        old_value = service_manager.health_monitor.thresholds[threshold_name]
        service_manager.health_monitor.set_threshold(threshold_name, value)
        
        return {
            "threshold_name": threshold_name,
            "old_value": old_value,
            "new_value": value,
            "message": f"Threshold '{threshold_name}' updated successfully",
            "timestamp": datetime.utcnow().isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitoring")
async def get_monitoring_status(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get health monitoring system status."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            return {
                "monitoring_enabled": False,
                "message": "Health monitoring not available",
                "basic_health_available": True
            }
        
        health_monitor = service_manager.health_monitor
        
        return {
            "monitoring_enabled": health_monitor.is_monitoring,
            "check_interval": health_monitor.check_interval,
            "startup_time": health_monitor.startup_time.isoformat(),
            "mcp_monitoring_enabled": health_monitor.mcp_health_monitor.is_monitoring,
            "mcp_check_interval": health_monitor.mcp_health_monitor.check_interval,
            "components_monitored": len(health_monitor.component_health),
            "active_alerts": len(health_monitor.active_alerts),
            "alert_callbacks": len(health_monitor.alert_callbacks),
            "thresholds": health_monitor.thresholds
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/monitoring/start")
async def start_health_monitoring(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Start health monitoring system."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            raise HTTPException(status_code=503, detail="Health monitoring not available")
        
        if service_manager.health_monitor.is_monitoring:
            return {
                "status": "already_running",
                "message": "Health monitoring is already running",
                "timestamp": datetime.utcnow().isoformat()
            }
        
        await service_manager.health_monitor.start_monitoring()
        
        return {
            "status": "started",
            "message": "Health monitoring started successfully",
            "check_interval": service_manager.health_monitor.check_interval,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/monitoring/stop")
async def stop_health_monitoring(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Stop health monitoring system."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            raise HTTPException(status_code=503, detail="Health monitoring not available")
        
        if not service_manager.health_monitor.is_monitoring:
            return {
                "status": "already_stopped",
                "message": "Health monitoring is not running",
                "timestamp": datetime.utcnow().isoformat()
            }
        
        await service_manager.health_monitor.stop_monitoring()
        
        return {
            "status": "stopped",
            "message": "Health monitoring stopped successfully",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dashboard")
async def get_health_dashboard_data(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get comprehensive health dashboard data."""
    try:
        if not hasattr(service_manager, 'health_monitor') or not service_manager.health_monitor:
            # Fallback to basic data
            basic_health = await service_manager.health_check()
            basic_metrics = await service_manager.get_metrics()
            
            return {
                "status": "basic",
                "message": "Comprehensive monitoring not available, showing basic data",
                "health": basic_health,
                "metrics": basic_metrics,
                "timestamp": datetime.utcnow().isoformat()
            }
        
        # Get comprehensive dashboard data
        system_health = service_manager.health_monitor.get_system_health()
        performance_metrics = await service_manager.get_performance_metrics()
        mcp_health = service_manager.health_monitor.mcp_health_monitor.to_dict()
        
        return {
            "status": "comprehensive",
            "overall_health": {
                "status": system_health.overall_status.value,
                "uptime_seconds": system_health.uptime_seconds,
                "last_updated": system_health.last_updated.isoformat()
            },
            "components": {
                name: {
                    "status": health.status.value,
                    "message": health.message,
                    "response_time_ms": health.response_time_ms,
                    "error_count": health.error_count,
                    "warning_count": health.warning_count
                }
                for name, health in system_health.components.items()
            },
            "alerts": {
                "active_count": len(system_health.alerts),
                "critical_count": sum(1 for alert in system_health.alerts 
                                    if alert.severity == AlertSeverity.CRITICAL),
                "warning_count": sum(1 for alert in system_health.alerts 
                                   if alert.severity == AlertSeverity.WARNING),
                "recent_alerts": [
                    {
                        "id": alert.id,
                        "severity": alert.severity.value,
                        "title": alert.title,
                        "component": alert.component,
                        "timestamp": alert.timestamp.isoformat()
                    }
                    for alert in system_health.alerts[:5]  # Last 5 alerts
                ]
            },
            "performance": performance_metrics,
            "mcp_health": mcp_health,
            "monitoring": {
                "enabled": service_manager.health_monitor.is_monitoring,
                "check_interval": service_manager.health_monitor.check_interval
            },
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))