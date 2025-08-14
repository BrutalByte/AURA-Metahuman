"""API routes for Docker MCP Integration Service."""

from fastapi import APIRouter, HTTPException, Depends, Request
from typing import List, Optional, Dict, Any
from datetime import datetime

from models.container import (
    ContainerInfo, 
    ContainerListRequest, 
    ContainerListResponse,
    ContainerOperationRequest,
    ContainerOperationResponse
)
from models.mcp import MCPConnectionState, MCPServerInfo
from core.service_manager import ServiceManager
from .health_routes import router as health_router
from .debug_routes import router as debug_router

router = APIRouter()

# Include health monitoring routes
router.include_router(health_router)

# Include debugging and logging routes
router.include_router(debug_router)

# Dependency to get service manager from app state
async def get_service_manager(request: Request) -> ServiceManager:
    """Get service manager instance from app state."""
    service_manager = getattr(request.app.state, 'service_manager', None)
    if service_manager is None:
        raise HTTPException(status_code=503, detail="Service manager not initialized")
    return service_manager


@router.get("/docker/containers", response_model=ContainerListResponse)
async def list_containers(
    all: bool = False,
    limit: Optional[int] = None,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """List Docker containers."""
    request = ContainerListRequest(all=all, limit=limit)
    try:
        containers = await service_manager.list_containers(request)
        return ContainerListResponse(
            containers=containers,
            total_count=len(containers),
            aura_services_count=len([c for c in containers if c.is_aura_service]),
            running_count=len([c for c in containers if c.status == "running"])
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/docker/containers/{container_id}", response_model=ContainerInfo)
async def get_container(
    container_id: str,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get detailed information about a specific container."""
    try:
        container = await service_manager.get_container(container_id)
        if not container:
            raise HTTPException(status_code=404, detail="Container not found")
        return container
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/docker/containers/{container_id}/start", response_model=ContainerOperationResponse)
async def start_container(
    container_id: str,
    force: bool = False,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Start a container."""
    request = ContainerOperationRequest(container_id=container_id, force=force)
    try:
        success = await service_manager.start_container(request)
        return ContainerOperationResponse(
            success=success,
            message="Container started successfully" if success else "Failed to start container",
            container_id=container_id,
            operation="start"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/docker/containers/{container_id}/stop", response_model=ContainerOperationResponse)
async def stop_container(
    container_id: str,
    force: bool = False,
    timeout: Optional[int] = None,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Stop a container."""
    request = ContainerOperationRequest(
        container_id=container_id, 
        force=force, 
        timeout=timeout
    )
    try:
        success = await service_manager.stop_container(request)
        return ContainerOperationResponse(
            success=success,
            message="Container stopped successfully" if success else "Failed to stop container",
            container_id=container_id,
            operation="stop"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/docker/containers/{container_id}/restart", response_model=ContainerOperationResponse)
async def restart_container(
    container_id: str,
    timeout: Optional[int] = None,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Restart a container."""
    request = ContainerOperationRequest(
        container_id=container_id, 
        timeout=timeout
    )
    try:
        success = await service_manager.restart_container(request)
        return ContainerOperationResponse(
            success=success,
            message="Container restarted successfully" if success else "Failed to restart container",
            container_id=container_id,
            operation="restart"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/docker/containers/{container_id}/logs")
async def get_container_logs(
    container_id: str,
    tail: int = 100,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get container logs."""
    try:
        logs = await service_manager.get_container_logs(container_id, tail)
        return {"container_id": container_id, "logs": logs}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/docker/containers/{container_id}/stats")
async def get_container_stats(
    container_id: str,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get container resource statistics."""
    try:
        stats = await service_manager.get_container_stats(container_id)
        return {"container_id": container_id, "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/mcp/connection", response_model=MCPConnectionState)
async def get_mcp_connection_state(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get MCP connection state."""
    try:
        state = await service_manager.get_mcp_connection_state()
        return state
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/mcp/server", response_model=MCPServerInfo)
async def get_mcp_server_info(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get MCP server information."""
    try:
        info = await service_manager.get_mcp_server_info()
        if not info:
            raise HTTPException(status_code=404, detail="MCP server not available")
        return info
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/mcp/reconnect")
async def reconnect_mcp_server(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Reconnect to MCP server."""
    try:
        success = await service_manager.reconnect_mcp()
        return {
            "success": success,
            "message": "Reconnection successful" if success else "Reconnection failed"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/discovery/status")
async def get_discovery_status(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get discovery engine status."""
    try:
        status = await service_manager.get_discovery_status()
        return status
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/discovery/refresh")
async def refresh_discovery(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Refresh discovery of Docker and MCP resources."""
    try:
        result = await service_manager.refresh_discovery()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/performance/metrics")
async def get_performance_metrics(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get detailed performance metrics."""
    try:
        metrics = await service_manager.get_performance_metrics()
        return metrics
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/performance/summary")
async def get_performance_summary(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get performance summary."""
    try:
        if service_manager.performance_monitor:
            summary = service_manager.performance_monitor.get_performance_summary()
            return summary
        else:
            return {"error": "Performance monitor not initialized"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/performance/health")
async def get_performance_health(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get performance health status."""
    try:
        if service_manager.performance_monitor:
            health = service_manager.performance_monitor.get_health_status()
            return health
        else:
            return {"error": "Performance monitor not initialized"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics")
async def get_service_metrics(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get comprehensive service performance metrics."""
    try:
        metrics = await service_manager.get_metrics()
        return metrics
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics/prometheus")
async def get_prometheus_metrics(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get metrics in Prometheus format."""
    try:
        if hasattr(service_manager, 'prometheus_exporter') and service_manager.prometheus_exporter:
            from fastapi.responses import PlainTextResponse
            metrics_text = service_manager.prometheus_exporter.get_metrics()
            return PlainTextResponse(content=metrics_text, media_type="text/plain")
        else:
            raise HTTPException(status_code=503, detail="Prometheus exporter not available")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cache/statistics")
async def get_cache_statistics(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get cache performance statistics."""
    try:
        if not service_manager.cache_manager:
            raise HTTPException(status_code=404, detail="Cache not enabled")
        
        stats = service_manager.cache_manager.get_cache_statistics()
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cache/health")
async def get_cache_health(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get cache health status."""
    try:
        if not service_manager.cache_manager:
            raise HTTPException(status_code=404, detail="Cache not enabled")
        
        health = service_manager.cache_manager.get_cache_health()
        return health
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cache/clear")
async def clear_cache(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Clear all cache entries."""
    try:
        if not service_manager.cache_manager:
            raise HTTPException(status_code=404, detail="Cache not enabled")
        
        service_manager.cache_manager.clear()
        return {"success": True, "message": "Cache cleared successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cache/save")
async def save_cache_to_persistence(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Manually save cache to persistent storage."""
    try:
        if not service_manager.cache_manager:
            raise HTTPException(status_code=404, detail="Cache not enabled")
        
        await service_manager.cache_manager.save_to_persistence()
        return {"success": True, "message": "Cache saved to persistence"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def get_service_health(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get comprehensive service health status."""
    try:
        health = await service_manager.health_check()
        return health
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status")
async def get_service_status(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get detailed service status information."""
    try:
        status = await service_manager.get_status()
        return status
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Knowledge Graph endpoints
@router.get("/knowledge/containers/{container_id}/dependencies")
async def get_container_dependencies(
    container_id: str,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get container dependency information from knowledge graph."""
    try:
        dependencies = await service_manager.query_container_dependencies(container_id)
        return dependencies
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/knowledge/topology/aura-services")
async def get_aura_service_topology(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get AURA service topology from knowledge graph."""
    try:
        topology = await service_manager.get_aura_service_topology()
        return topology
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/knowledge/containers/{container_id}/status")
async def update_container_status_in_knowledge_graph(
    container_id: str,
    new_status: str,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Update container status in knowledge graph."""
    try:
        from models.container import ContainerStatus
        
        # Validate status
        try:
            status_enum = ContainerStatus(new_status)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {new_status}")
        
        success = await service_manager.update_container_status_in_knowledge_graph(
            container_id, status_enum
        )
        
        return {
            "success": success,
            "container_id": container_id,
            "new_status": new_status,
            "message": "Status updated successfully" if success else "Failed to update status"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/knowledge/cleanup")
async def cleanup_knowledge_graph(
    retention_hours: int = 24,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Clean up old entries from knowledge graph."""
    try:
        cleaned_count = await service_manager.cleanup_knowledge_graph(retention_hours)
        return {
            "success": True,
            "cleaned_count": cleaned_count,
            "retention_hours": retention_hours,
            "message": f"Cleaned up {cleaned_count} old entries"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/knowledge/health")
async def get_knowledge_graph_health(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get knowledge graph integration health status."""
    try:
        if not service_manager.knowledge_graph:
            return {
                "status": "unavailable",
                "message": "Knowledge graph integration not initialized"
            }
        
        # Try to perform a simple query to test connectivity
        test_result = await service_manager.knowledge_graph.knowledge_client.search_knowledge(
            query="docker_container_system", top_k=1
        )
        
        return {
            "status": "healthy" if test_result else "degraded",
            "knowledge_client": service_manager.knowledge_client is not None,
            "knowledge_graph": service_manager.knowledge_graph is not None,
            "test_query_results": len(test_result) if test_result else 0,
            "message": "Knowledge graph is operational" if test_result else "Knowledge graph may have issues"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Knowledge graph health check failed: {str(e)}"
        }

# Memory integration endpoints
@router.get("/memory/containers/events/search")
async def search_container_events_in_memory(
    query: str,
    top_k: int = 10,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Search container events using semantic search."""
    try:
        results = await service_manager.search_container_events_in_memory(query, top_k)
        return {
            "query": query,
            "results_count": len(results),
            "results": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/memory/containers/metrics/search")
async def search_container_metrics_in_memory(
    query: str,
    top_k: int = 10,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Search container metrics using semantic search."""
    try:
        results = await service_manager.search_container_metrics_in_memory(query, top_k)
        return {
            "query": query,
            "results_count": len(results),
            "results": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/memory/containers/logs/search")
async def search_container_logs_in_memory(
    query: str,
    top_k: int = 10,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Search container logs using semantic search."""
    try:
        results = await service_manager.search_container_logs_in_memory(query, top_k)
        return {
            "query": query,
            "results_count": len(results),
            "results": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/memory/containers/{container_id}/insights")
async def get_container_insights_from_memory(
    container_id: str,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get container insights from memory analysis."""
    try:
        insights = await service_manager.get_container_insights_from_memory(container_id)
        return insights
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/memory/containers/{container_id}/logs")
async def store_container_logs_in_memory(
    container_id: str,
    logs: str,
    log_level: str = "info",
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Store container logs in memory for semantic search."""
    try:
        success = await service_manager.store_container_logs_in_memory(
            container_id, logs, log_level
        )
        return {
            "success": success,
            "container_id": container_id,
            "log_level": log_level,
            "message": "Logs stored successfully" if success else "Failed to store logs"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/memory/containers/{container_id}/events")
async def store_container_event_in_memory(
    container_id: str,
    event_type: str,
    additional_context: Optional[Dict[str, Any]] = None,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Store a container event in memory."""
    try:
        from core.memory_integration import EventType
        
        # Validate event type
        try:
            event_enum = EventType(event_type)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid event type: {event_type}")
        
        success = await service_manager.store_container_event_in_memory(
            container_id, event_enum, additional_context
        )
        
        return {
            "success": success,
            "container_id": container_id,
            "event_type": event_type,
            "message": "Event stored successfully" if success else "Failed to store event"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/memory/health")
async def get_memory_integration_health(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get memory integration health status."""
    try:
        if not service_manager.memory_integration:
            return {
                "status": "unavailable",
                "message": "Memory integration not initialized"
            }
        
        # Try to perform a simple search to test connectivity
        test_result = await service_manager.memory_integration.search_container_events(
            query="docker container", top_k=1
        )
        
        return {
            "status": "healthy" if test_result is not None else "degraded",
            "memory_client": service_manager.memory_client is not None,
            "memory_integration": service_manager.memory_integration is not None,
            "test_search_results": len(test_result) if test_result else 0,
            "collections": service_manager.memory_integration.collections if service_manager.memory_integration else {},
            "message": "Memory integration is operational" if test_result is not None else "Memory integration may have issues"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Memory integration health check failed: {str(e)}"
        }

# LLM integration endpoints
@router.get("/llm/containers/{container_id}/health-analysis")
async def analyze_container_health_with_llm(
    container_id: str,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Analyze container health using LLM."""
    try:
        analysis = await service_manager.analyze_container_health_with_llm(container_id)
        if analysis:
            return analysis
        else:
            raise HTTPException(status_code=404, detail="Analysis could not be completed")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/llm/system/performance-analysis")
async def analyze_system_performance_with_llm(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Analyze system-wide container performance using LLM."""
    try:
        analysis = await service_manager.analyze_system_performance_with_llm()
        if analysis:
            return analysis
        else:
            raise HTTPException(status_code=404, detail="Analysis could not be completed")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/llm/aura-services/health-analysis")
async def analyze_aura_services_health_with_llm(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Analyze AURA services health using LLM."""
    try:
        analysis = await service_manager.analyze_aura_services_health_with_llm()
        if analysis:
            return analysis
        else:
            raise HTTPException(status_code=404, detail="Analysis could not be completed")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/llm/docker/command-generation")
async def generate_docker_command_with_llm(
    natural_request: str,
    container_id: Optional[str] = None,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Generate Docker commands from natural language using LLM."""
    try:
        command = await service_manager.generate_docker_command_with_llm(natural_request, container_id)
        if command:
            return {
                "natural_request": natural_request,
                "container_id": container_id,
                "generated_command": command,
                "timestamp": datetime.utcnow().isoformat()
            }
        else:
            raise HTTPException(status_code=404, detail="Command could not be generated")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/llm/containers/{container_id}/log-analysis")
async def analyze_container_logs_with_llm(
    container_id: str,
    logs: str,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Analyze container logs using LLM."""
    try:
        analysis = await service_manager.analyze_container_logs_with_llm(container_id, logs)
        if analysis:
            return analysis
        else:
            raise HTTPException(status_code=404, detail="Log analysis could not be completed")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/llm/troubleshooting")
async def generate_troubleshooting_steps_with_llm(
    problem_description: str,
    container_id: Optional[str] = None,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Generate troubleshooting steps using LLM."""
    try:
        steps = await service_manager.generate_troubleshooting_steps_with_llm(problem_description, container_id)
        if steps:
            return {
                "problem_description": problem_description,
                "container_id": container_id,
                "troubleshooting_steps": steps,
                "timestamp": datetime.utcnow().isoformat()
            }
        else:
            raise HTTPException(status_code=404, detail="Troubleshooting steps could not be generated")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/llm/system/optimization-suggestions")
async def suggest_container_optimizations_with_llm(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Suggest container optimizations using LLM."""
    try:
        suggestions = await service_manager.suggest_container_optimizations_with_llm()
        if suggestions:
            return {
                "optimization_suggestions": suggestions,
                "timestamp": datetime.utcnow().isoformat()
            }
        else:
            raise HTTPException(status_code=404, detail="Optimization suggestions could not be generated")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/llm/analysis/history")
async def get_llm_analysis_history(
    container_id: Optional[str] = None,
    analysis_type: Optional[str] = None,
    limit: int = 10,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get LLM analysis history."""
    try:
        history = await service_manager.get_llm_analysis_history(container_id, analysis_type, limit)
        return {
            "container_id": container_id,
            "analysis_type": analysis_type,
            "limit": limit,
            "history_count": len(history),
            "history": history
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/llm/containers/{container_id}/intelligent-insights")
async def get_intelligent_container_insights(
    container_id: str,
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get comprehensive intelligent insights for a container."""
    try:
        insights = await service_manager.get_intelligent_container_insights(container_id)
        return insights
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/llm/health")
async def get_llm_integration_health(
    service_manager: ServiceManager = Depends(get_service_manager)
):
    """Get LLM integration health status."""
    try:
        if not service_manager.llm_integration:
            return {
                "status": "unavailable",
                "message": "LLM integration not initialized"
            }
        
        # Try to perform a simple chat completion to test connectivity
        test_response = await service_manager.llm_client.chat_completion([
            {"role": "user", "content": "Hello, respond with 'OK' if you're working."}
        ])
        
        return {
            "status": "healthy" if test_response else "degraded",
            "llm_client": service_manager.llm_client is not None,
            "llm_integration": service_manager.llm_integration is not None,
            "test_response": test_response[:50] if test_response else None,
            "message": "LLM integration is operational" if test_response else "LLM integration may have issues"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"LLM integration health check failed: {str(e)}"
        }