"""
AURA Service Management API
Provides endpoints for managing AURA services (start, stop, restart, logs, etc.)
"""

import asyncio
import subprocess
import json
import os
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
import aiohttp
import docker
from datetime import datetime, timedelta

from core_modules.structured_logging import get_structured_logger


# Request/Response Models
class ServiceActionRequest(BaseModel):
    action: str
    parameters: Optional[Dict[str, Any]] = None


class ServiceStatusResponse(BaseModel):
    name: str
    status: str
    last_check: str
    response_time: Optional[float] = None
    error_count: int = 0
    uptime: Optional[int] = None
    memory_usage: Optional[int] = None
    cpu_usage: Optional[float] = None
    restart_count: int = 0
    version: Optional[str] = None
    port: Optional[int] = None


# Service Management API Router
service_mgmt_router = APIRouter(prefix="/api/v1/services", tags=["service_management"])
logger = get_structured_logger("service_mgmt_api", "aura_web_server")


@service_mgmt_router.get("/status")
async def get_services_status():
    """Get comprehensive status of all AURA services"""
    try:
        services_status = {}
        
        # Get Docker container status
        docker_status = await _get_docker_services_status()
        
        # Get health status from health monitoring service
        health_status = await _get_health_status()
        
        # Combine and enhance the data
        for service_name in _get_expected_services():
            docker_info = docker_status.get(service_name, {})
            health_info = health_status.get("services", {}).get(service_name, {})
            
            services_status[service_name] = {
                "status": _determine_service_status(docker_info, health_info),
                "last_check": health_info.get("last_check", datetime.now().isoformat()),
                "response_time": health_info.get("response_time"),
                "error_count": health_info.get("error_count", 0),
                "uptime": _calculate_uptime(docker_info),
                "memory_usage": docker_info.get("memory_usage"),
                "cpu_usage": docker_info.get("cpu_usage"),
                "restart_count": docker_info.get("restart_count", 0),
                "version": docker_info.get("version"),
                "port": _get_service_port(service_name),
                "container_id": docker_info.get("container_id"),
                "image": docker_info.get("image")
            }
        
        return {
            "services": services_status,
            "timestamp": datetime.now().isoformat(),
            "total_services": len(services_status),
            "healthy_services": sum(1 for s in services_status.values() if s["status"] == "healthy"),
            "unhealthy_services": sum(1 for s in services_status.values() if s["status"] in ["unhealthy", "stopped"])
        }
        
    except Exception as e:
        logger.error("Failed to get services status", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to get services status")


@service_mgmt_router.post("/{service_name}/start")
async def start_service(service_name: str):
    """Start a specific service"""
    try:
        if service_name not in _get_expected_services():
            raise HTTPException(status_code=404, detail=f"Service not found: {service_name}")
        
        logger.info("Starting service", service_name=service_name)
        
        # Use Docker Compose to start the service
        result = await _execute_docker_compose_command(["start", service_name])
        
        if result["success"]:
            # Wait a moment for the service to start
            await asyncio.sleep(2)
            
            # Verify the service started
            status = await _get_service_status(service_name)
            
            return {
                "success": True,
                "message": f"Service {service_name} started successfully",
                "status": status,
                "timestamp": datetime.now().isoformat()
            }
        else:
            raise HTTPException(status_code=500, detail=f"Failed to start service: {result['error']}")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to start service", service_name=service_name, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to start service: {str(e)}")


@service_mgmt_router.post("/{service_name}/stop")
async def stop_service(service_name: str):
    """Stop a specific service"""
    try:
        if service_name not in _get_expected_services():
            raise HTTPException(status_code=404, detail=f"Service not found: {service_name}")
        
        logger.info("Stopping service", service_name=service_name)
        
        # Use Docker Compose to stop the service
        result = await _execute_docker_compose_command(["stop", service_name])
        
        if result["success"]:
            return {
                "success": True,
                "message": f"Service {service_name} stopped successfully",
                "timestamp": datetime.now().isoformat()
            }
        else:
            raise HTTPException(status_code=500, detail=f"Failed to stop service: {result['error']}")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to stop service", service_name=service_name, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to stop service: {str(e)}")


@service_mgmt_router.post("/{service_name}/restart")
async def restart_service(service_name: str):
    """Restart a specific service"""
    try:
        if service_name not in _get_expected_services():
            raise HTTPException(status_code=404, detail=f"Service not found: {service_name}")
        
        logger.info("Restarting service", service_name=service_name)
        
        # Use Docker Compose to restart the service
        result = await _execute_docker_compose_command(["restart", service_name])
        
        if result["success"]:
            # Wait a moment for the service to restart
            await asyncio.sleep(3)
            
            # Verify the service restarted
            status = await _get_service_status(service_name)
            
            return {
                "success": True,
                "message": f"Service {service_name} restarted successfully",
                "status": status,
                "timestamp": datetime.now().isoformat()
            }
        else:
            raise HTTPException(status_code=500, detail=f"Failed to restart service: {result['error']}")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to restart service", service_name=service_name, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to restart service: {str(e)}")


@service_mgmt_router.get("/{service_name}/logs")
async def get_service_logs(
    service_name: str,
    lines: int = Query(100, description="Number of log lines to retrieve"),
    follow: bool = Query(False, description="Follow log output")
):
    """Get logs for a specific service"""
    try:
        if service_name not in _get_expected_services():
            raise HTTPException(status_code=404, detail=f"Service not found: {service_name}")
        
        logger.info("Fetching service logs", service_name=service_name, lines=lines)
        
        # Get logs using Docker Compose
        cmd = ["logs", "--tail", str(lines)]
        if follow:
            cmd.append("--follow")
        cmd.append(service_name)
        
        result = await _execute_docker_compose_command(cmd)
        
        if result["success"]:
            # Parse logs into lines
            log_lines = result["output"].split('\n') if result["output"] else []
            
            # Filter out empty lines
            log_lines = [line for line in log_lines if line.strip()]
            
            return {
                "service_name": service_name,
                "logs": log_lines,
                "total_lines": len(log_lines),
                "timestamp": datetime.now().isoformat()
            }
        else:
            raise HTTPException(status_code=500, detail=f"Failed to get logs: {result['error']}")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get service logs", service_name=service_name, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get logs: {str(e)}")


@service_mgmt_router.get("/{service_name}/status")
async def get_service_status(service_name: str):
    """Get detailed status for a specific service"""
    try:
        if service_name not in _get_expected_services():
            raise HTTPException(status_code=404, detail=f"Service not found: {service_name}")
        
        status = await _get_service_status(service_name)
        return status
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get service status", service_name=service_name, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get service status: {str(e)}")


@service_mgmt_router.post("/{service_name}/scale")
async def scale_service(service_name: str, replicas: int = Query(..., description="Number of replicas")):
    """Scale a service to the specified number of replicas"""
    try:
        if service_name not in _get_expected_services():
            raise HTTPException(status_code=404, detail=f"Service not found: {service_name}")
        
        if replicas < 0 or replicas > 10:
            raise HTTPException(status_code=400, detail="Replicas must be between 0 and 10")
        
        logger.info("Scaling service", service_name=service_name, replicas=replicas)
        
        # Use Docker Compose to scale the service
        result = await _execute_docker_compose_command(["up", "-d", "--scale", f"{service_name}={replicas}", service_name])
        
        if result["success"]:
            return {
                "success": True,
                "message": f"Service {service_name} scaled to {replicas} replicas",
                "replicas": replicas,
                "timestamp": datetime.now().isoformat()
            }
        else:
            raise HTTPException(status_code=500, detail=f"Failed to scale service: {result['error']}")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to scale service", service_name=service_name, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to scale service: {str(e)}")


@service_mgmt_router.get("/docker/stats")
async def get_docker_stats():
    """Get Docker container statistics"""
    try:
        # Get Docker stats for all AURA containers
        stats = await _get_docker_stats()
        
        return {
            "stats": stats,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error("Failed to get Docker stats", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to get Docker stats")


# Helper functions

def _get_expected_services() -> List[str]:
    """Get list of expected AURA services"""
    return [
        "aura_web_server",
        "llm_service",
        "speech_service",
        "memory_service",
        "knowledge_service",
        "search_service",
        "avatar_service",
        "health_monitoring_service",
        "neo4j",
        "milvus-standalone",
        "etcd",
        "minio"
    ]


def _get_service_port(service_name: str) -> Optional[int]:
    """Get the expected port for a service"""
    port_mapping = {
        "aura_web_server": 8090,
        "llm_service": 8091,
        "speech_service": 8092,
        "memory_service": 8093,
        "knowledge_service": 8094,
        "search_service": 8095,
        "avatar_service": 8096,
        "health_monitoring_service": 8097,
        "neo4j": 7687,
        "milvus-standalone": 19530,
        "etcd": 2379,
        "minio": 9000
    }
    return port_mapping.get(service_name)


async def _execute_docker_compose_command(cmd: List[str]) -> Dict[str, Any]:
    """Execute a Docker Compose command"""
    try:
        # Change to project root directory
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        
        full_cmd = ["docker-compose"] + cmd
        
        process = await asyncio.create_subprocess_exec(
            *full_cmd,
            cwd=project_root,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        
        return {
            "success": process.returncode == 0,
            "output": stdout.decode() if stdout else "",
            "error": stderr.decode() if stderr else "",
            "return_code": process.returncode
        }
        
    except Exception as e:
        return {
            "success": False,
            "output": "",
            "error": str(e),
            "return_code": -1
        }


async def _get_docker_services_status() -> Dict[str, Any]:
    """Get status of Docker services"""
    try:
        client = docker.from_env()
        containers = client.containers.list(all=True)
        
        services_status = {}
        
        for container in containers:
            # Check if this is an AURA service
            service_name = _extract_service_name(container.name)
            if service_name in _get_expected_services():
                
                # Get container stats
                stats = None
                try:
                    stats = container.stats(stream=False)
                except:
                    pass
                
                services_status[service_name] = {
                    "container_id": container.id[:12],
                    "status": container.status,
                    "image": container.image.tags[0] if container.image.tags else "unknown",
                    "created": container.attrs["Created"],
                    "started_at": container.attrs["State"].get("StartedAt"),
                    "restart_count": container.attrs["RestartCount"],
                    "memory_usage": _extract_memory_usage(stats) if stats else None,
                    "cpu_usage": _extract_cpu_usage(stats) if stats else None,
                    "network_io": _extract_network_io(stats) if stats else None
                }
        
        return services_status
        
    except Exception as e:
        logger.error("Failed to get Docker services status", error=str(e))
        return {}


async def _get_health_status() -> Dict[str, Any]:
    """Get health status from health monitoring service"""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get("http://localhost:8097/api/v1/health/status", timeout=5) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.warning("Health service returned non-200 status", status=response.status)
                    return {}
    except Exception as e:
        logger.warning("Failed to get health status", error=str(e))
        return {}


async def _get_service_status(service_name: str) -> Dict[str, Any]:
    """Get detailed status for a specific service"""
    docker_status = await _get_docker_services_status()
    health_status = await _get_health_status()
    
    docker_info = docker_status.get(service_name, {})
    health_info = health_status.get("services", {}).get(service_name, {})
    
    return {
        "name": service_name,
        "status": _determine_service_status(docker_info, health_info),
        "last_check": health_info.get("last_check", datetime.now().isoformat()),
        "response_time": health_info.get("response_time"),
        "error_count": health_info.get("error_count", 0),
        "uptime": _calculate_uptime(docker_info),
        "memory_usage": docker_info.get("memory_usage"),
        "cpu_usage": docker_info.get("cpu_usage"),
        "restart_count": docker_info.get("restart_count", 0),
        "version": docker_info.get("version"),
        "port": _get_service_port(service_name),
        "container_id": docker_info.get("container_id"),
        "image": docker_info.get("image")
    }


def _determine_service_status(docker_info: Dict[str, Any], health_info: Dict[str, Any]) -> str:
    """Determine overall service status from Docker and health info"""
    docker_status = docker_info.get("status", "unknown")
    health_status = health_info.get("status", "unknown")
    
    # If container is not running, service is stopped
    if docker_status in ["exited", "dead", "created"]:
        return "stopped"
    
    # If container is running but health check fails, service is unhealthy
    if docker_status == "running":
        if health_status == "healthy":
            return "healthy"
        elif health_status == "degraded":
            return "degraded"
        elif health_status in ["unhealthy", "unknown"]:
            return "unhealthy"
        else:
            # Container running but no health info - assume healthy
            return "healthy"
    
    # Other Docker statuses
    if docker_status == "restarting":
        return "unhealthy"
    
    return "unknown"


def _calculate_uptime(docker_info: Dict[str, Any]) -> Optional[int]:
    """Calculate service uptime in seconds"""
    try:
        started_at = docker_info.get("started_at")
        if started_at:
            from dateutil import parser
            start_time = parser.parse(started_at)
            uptime = datetime.now(start_time.tzinfo) - start_time
            return int(uptime.total_seconds())
    except:
        pass
    return None


def _extract_service_name(container_name: str) -> str:
    """Extract service name from container name"""
    # Remove project prefix and instance suffix
    # e.g., "aura_llm_service_1" -> "llm_service"
    parts = container_name.split('_')
    if len(parts) >= 2:
        # Remove first part (project name) and last part (instance number)
        if parts[0].lower() in ["aura", "aura-copy"]:
            service_parts = parts[1:-1] if parts[-1].isdigit() else parts[1:]
            return '_'.join(service_parts)
    return container_name


def _extract_memory_usage(stats: Dict[str, Any]) -> Optional[int]:
    """Extract memory usage from Docker stats"""
    try:
        memory_stats = stats.get("memory_stats", {})
        usage = memory_stats.get("usage", 0)
        return usage
    except:
        return None


def _extract_cpu_usage(stats: Dict[str, Any]) -> Optional[float]:
    """Extract CPU usage percentage from Docker stats"""
    try:
        cpu_stats = stats.get("cpu_stats", {})
        precpu_stats = stats.get("precpu_stats", {})
        
        cpu_delta = cpu_stats.get("cpu_usage", {}).get("total_usage", 0) - \
                   precpu_stats.get("cpu_usage", {}).get("total_usage", 0)
        
        system_delta = cpu_stats.get("system_cpu_usage", 0) - \
                      precpu_stats.get("system_cpu_usage", 0)
        
        if system_delta > 0 and cpu_delta > 0:
            cpu_percent = (cpu_delta / system_delta) * len(cpu_stats.get("cpu_usage", {}).get("percpu_usage", [])) * 100
            return round(cpu_percent, 2)
    except:
        pass
    return None


def _extract_network_io(stats: Dict[str, Any]) -> Optional[Dict[str, int]]:
    """Extract network I/O from Docker stats"""
    try:
        networks = stats.get("networks", {})
        total_rx = 0
        total_tx = 0
        
        for network_stats in networks.values():
            total_rx += network_stats.get("rx_bytes", 0)
            total_tx += network_stats.get("tx_bytes", 0)
        
        return {
            "rx_bytes": total_rx,
            "tx_bytes": total_tx
        }
    except:
        return None


async def _get_docker_stats() -> Dict[str, Any]:
    """Get Docker container statistics"""
    try:
        client = docker.from_env()
        containers = client.containers.list()
        
        stats = {}
        
        for container in containers:
            service_name = _extract_service_name(container.name)
            if service_name in _get_expected_services():
                try:
                    container_stats = container.stats(stream=False)
                    stats[service_name] = {
                        "memory_usage": _extract_memory_usage(container_stats),
                        "cpu_usage": _extract_cpu_usage(container_stats),
                        "network_io": _extract_network_io(container_stats),
                        "timestamp": datetime.now().isoformat()
                    }
                except Exception as e:
                    logger.warning("Failed to get stats for container", 
                                 container=container.name, error=str(e))
        
        return stats
        
    except Exception as e:
        logger.error("Failed to get Docker stats", error=str(e))
        return {}