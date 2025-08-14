"""
API routes for health monitoring service.

Provides REST API endpoints for health monitoring, service management,
and system status information.
"""

import logging
from datetime import datetime
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Create API router
router = APIRouter()

# Global references to services (will be set by main.py)
health_monitor = None
recovery_engine = None
distributed_coordinator = None
metrics_collector = None
config_manager = None


def get_health_monitor():
    """Dependency to get health monitor service."""
    if not health_monitor:
        raise HTTPException(status_code=503, detail="Health monitor service not available")
    return health_monitor


def get_config_manager():
    """Dependency to get configuration manager."""
    if not config_manager:
        raise HTTPException(status_code=503, detail="Configuration manager not available")
    return config_manager


# Pydantic models for API requests/responses
class ServiceStatusResponse(BaseModel):
    name: str
    status: str
    last_check: Optional[str]
    consecutive_failures: int
    total_failures: int
    last_success: Optional[str]
    recovery_in_progress: bool
    critical: bool
    dependencies: list


class SystemStatusResponse(BaseModel):
    total_services: int
    healthy_services: int
    failed_services: int
    degraded_services: int
    services: Dict[str, ServiceStatusResponse]


class ConfigUpdateRequest(BaseModel):
    key: str
    value: Any


@router.get("/health")
async def health_check():
    """Health check endpoint for the monitoring service itself."""
    return {
        "status": "healthy",
        "service": "health_monitoring_service",
        "version": "1.0.0"
    }


@router.get("/status", response_model=SystemStatusResponse)
async def get_system_status(monitor = Depends(get_health_monitor)):
    """Get overall system health status."""
    try:
        all_status = await monitor.get_all_service_status()
        
        # Count services by status
        healthy_count = sum(1 for s in all_status.values() if s["status"] == "healthy")
        failed_count = sum(1 for s in all_status.values() if s["status"] == "failed")
        degraded_count = sum(1 for s in all_status.values() if s["status"] == "degraded")
        
        return SystemStatusResponse(
            total_services=len(all_status),
            healthy_services=healthy_count,
            failed_services=failed_count,
            degraded_services=degraded_count,
            services={name: ServiceStatusResponse(**status) for name, status in all_status.items()}
        )
        
    except Exception as e:
        logger.error(f"Error getting system status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get system status")


@router.get("/services/{service_name}/status", response_model=ServiceStatusResponse)
async def get_service_status(service_name: str, monitor = Depends(get_health_monitor)):
    """Get status of a specific service."""
    try:
        status = await monitor.get_service_status(service_name)
        if not status:
            raise HTTPException(status_code=404, detail=f"Service {service_name} not found")
        
        return ServiceStatusResponse(**status)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting service status for {service_name}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get service status")


@router.post("/services/{service_name}/recover")
async def trigger_service_recovery(service_name: str, monitor = Depends(get_health_monitor)):
    """Manually trigger recovery for a specific service."""
    try:
        # Check if service exists
        status = await monitor.get_service_status(service_name)
        if not status:
            raise HTTPException(status_code=404, detail=f"Service {service_name} not found")
        
        # For now, just return a placeholder response
        # Full recovery implementation will be added in subsequent tasks
        return {
            "message": f"Recovery triggered for service {service_name}",
            "service": service_name,
            "status": "recovery_initiated"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error triggering recovery for {service_name}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to trigger recovery")


@router.get("/services")
async def list_services(monitor = Depends(get_health_monitor)):
    """List all monitored services."""
    try:
        all_status = await monitor.get_all_service_status()
        return {
            "services": list(all_status.keys()),
            "total_count": len(all_status)
        }
        
    except Exception as e:
        logger.error(f"Error listing services: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to list services")


@router.get("/config")
async def get_configuration(config_mgr = Depends(get_config_manager)):
    """Get current configuration."""
    try:
        config = await config_mgr.get_all_config()
        return {"configuration": config}
        
    except Exception as e:
        logger.error(f"Error getting configuration: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get configuration")


@router.post("/config")
async def update_configuration(request: ConfigUpdateRequest, config_mgr = Depends(get_config_manager)):
    """Update configuration value."""
    try:
        await config_mgr.set_config(request.key, request.value)
        return {
            "message": "Configuration updated successfully",
            "key": request.key,
            "value": request.value
        }
        
    except Exception as e:
        logger.error(f"Error updating configuration: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to update configuration")


@router.post("/config/reload")
async def reload_configuration(config_mgr = Depends(get_config_manager)):
    """Reload configuration from sources."""
    try:
        await config_mgr.reload_config()
        return {"message": "Configuration reloaded successfully"}
        
    except Exception as e:
        logger.error(f"Error reloading configuration: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to reload configuration")


@router.get("/metrics/{service_name}")
async def get_service_metrics(service_name: str):
    """Get metrics for a specific service."""
    # Placeholder implementation - will be expanded in metrics task
    return {
        "service": service_name,
        "metrics": {
            "placeholder": "Metrics collection will be implemented in subsequent tasks"
        }
    }


@router.get("/recovery/{service_name}/status")
async def get_recovery_status(service_name: str):
    """Get recovery status for a specific service."""
    try:
        if not recovery_engine:
            raise HTTPException(status_code=503, detail="Recovery engine not available")
        
        status = await recovery_engine.get_recovery_status(service_name)
        return {
            "service": service_name,
            "recovery_status": status
        }
        
    except Exception as e:
        logger.error(f"Error getting recovery status for {service_name}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get recovery status")


@router.get("/recovery/statistics")
async def get_recovery_statistics():
    """Get overall recovery statistics."""
    try:
        if not recovery_engine:
            raise HTTPException(status_code=503, detail="Recovery engine not available")
        
        stats = await recovery_engine.get_recovery_statistics()
        return {"recovery_statistics": stats}
        
    except Exception as e:
        logger.error(f"Error getting recovery statistics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get recovery statistics")


@router.post("/services/{service_name}/recover")
async def trigger_manual_recovery(service_name: str, monitor = Depends(get_health_monitor)):
    """Manually trigger recovery for a specific service."""
    try:
        # Check if service exists
        status = await monitor.get_service_status(service_name)
        if not status:
            raise HTTPException(status_code=404, detail=f"Service {service_name} not found")
        
        # Get service info for recovery context
        service_info = await monitor.service_registry.get_service(service_name)
        if not service_info:
            raise HTTPException(status_code=404, detail=f"Service {service_name} not found in registry")
        
        # Create failure context for manual recovery
        from core.interfaces import FailureContext, FailureTypeEnum
        
        failure_context = FailureContext(
            service_name=service_name,
            failure_type=FailureTypeEnum.INFRASTRUCTURE,  # Default for manual recovery
            failure_count=service_info.consecutive_failures,
            last_success=service_info.last_success or datetime.now(),
            error_details="Manual recovery triggered",
            resource_constraints={},
            available_nodes=[],
            dependency_impact=service_info.config.dependencies
        )
        
        # Trigger recovery
        if recovery_engine:
            recovery_progress = await recovery_engine.recover_service(service_name, failure_context)
            
            return {
                "message": f"Recovery triggered for service {service_name}",
                "service": service_name,
                "recovery_progress": {
                    "strategy": recovery_progress.strategy.value,
                    "attempts": recovery_progress.attempts,
                    "max_attempts": recovery_progress.max_attempts,
                    "current_step": recovery_progress.current_step,
                    "progress_percent": recovery_progress.progress_percent,
                    "error_details": recovery_progress.error_details
                }
            }
        else:
            raise HTTPException(status_code=503, detail="Recovery engine not available")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error triggering manual recovery for {service_name}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to trigger recovery")


@router.get("/distributed/nodes")
async def get_distributed_nodes():
    """Get information about distributed AURA nodes."""
    # Placeholder implementation - will be expanded in distributed coordination task
    return {
        "nodes": [],
        "message": "Distributed coordination will be implemented in subsequent tasks"
    }


# Set global service references (called from main.py)
def set_service_references(hm, re, dc, mc, cm):
    """Set global references to service instances."""
    global health_monitor, recovery_engine, distributed_coordinator, metrics_collector, config_manager
    health_monitor = hm
    recovery_engine = re
    distributed_coordinator = dc
    metrics_collector = mc
    config_manager = cm