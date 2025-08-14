"""
Comprehensive Health Check Integration

This module provides integration between the comprehensive health check system
and the existing AURA health monitoring infrastructure.
"""

import asyncio
import logging
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
import httpx
from dataclasses import dataclass

from .models import HealthStatus, ServiceHealth, SystemHealth, HealthCheckConfig

logger = logging.getLogger(__name__)


@dataclass
class EnhancedHealthMetrics:
    """Enhanced health metrics with detailed component information."""
    service_name: str
    overall_status: str
    response_time: float
    components: Dict[str, Dict[str, Any]]
    metrics: Dict[str, Any]
    dependencies: Optional[Dict[str, Dict[str, Any]]] = None
    container_info: Optional[Dict[str, Any]] = None


class ComprehensiveHealthIntegration:
    """Integration layer for comprehensive health checking."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    async def check_enhanced_service_health(self, config: HealthCheckConfig) -> ServiceHealth:
        """
        Check service health with enhanced details from the new health endpoints.
        
        This method calls the enhanced health endpoints that provide detailed
        component status, metrics, and dependency information.
        """
        start_time = time.time()
        
        try:
            async with httpx.AsyncClient(timeout=config.timeout_seconds) as client:
                response = await client.get(f"{config.url}{config.health_endpoint}")
                response_time = time.time() - start_time
                
                if response.status_code == 200:
                    health_data = response.json()
                    
                    # Extract enhanced metrics
                    enhanced_metrics = self._extract_enhanced_metrics(
                        config.service_name, 
                        health_data, 
                        response_time
                    )
                    
                    # Convert to ServiceHealth format
                    service_health = self._convert_to_service_health(
                        config, 
                        enhanced_metrics, 
                        response_time
                    )
                    
                    return service_health
                else:
                    # Fallback to basic health check
                    return await self._basic_health_check(config, response_time)
                    
        except httpx.TimeoutException:
            return self._create_failed_service_health(
                config, 
                "timeout", 
                f"Health check timeout after {config.timeout_seconds}s"
            )
        except httpx.ConnectError as e:
            return self._create_failed_service_health(
                config, 
                "connection_failed", 
                f"Connection failed: {str(e)}"
            )
        except Exception as e:
            self.logger.error(f"Enhanced health check failed for {config.service_name}: {e}")
            return self._create_failed_service_health(
                config, 
                "check_failed", 
                f"Health check error: {str(e)}"
            )
    
    def _extract_enhanced_metrics(self, service_name: str, health_data: Dict[str, Any], response_time: float) -> EnhancedHealthMetrics:
        """Extract enhanced metrics from health response."""
        return EnhancedHealthMetrics(
            service_name=service_name,
            overall_status=health_data.get("status", "unknown"),
            response_time=response_time,
            components=health_data.get("components", {}),
            metrics=health_data.get("metrics", {}),
            dependencies=health_data.get("dependencies"),
            container_info=health_data.get("container")
        )
    
    def _convert_to_service_health(self, config: HealthCheckConfig, enhanced_metrics: EnhancedHealthMetrics, response_time: float) -> ServiceHealth:
        """Convert enhanced metrics to ServiceHealth format."""
        
        # Map status to HealthStatus enum
        status_mapping = {
            "healthy": HealthStatus.HEALTHY,
            "degraded": HealthStatus.DEGRADED,
            "unhealthy": HealthStatus.UNHEALTHY,
            "unknown": HealthStatus.UNKNOWN
        }
        
        overall_status = status_mapping.get(enhanced_metrics.overall_status, HealthStatus.UNKNOWN)
        
        # Create detailed checks for each component
        checks = {}
        
        # Add component checks
        for component_name, component_data in enhanced_metrics.components.items():
            component_status = status_mapping.get(component_data.get("status", "unknown"), HealthStatus.UNKNOWN)
            checks[f"{component_name}_status"] = {
                "status": component_status,
                "message": component_data.get("error") or f"{component_name} is {component_data.get('status', 'unknown')}",
                "details": component_data
            }
        
        # Add dependency checks if available
        if enhanced_metrics.dependencies:
            for dep_name, dep_data in enhanced_metrics.dependencies.items():
                dep_status = status_mapping.get(dep_data.get("status", "unknown"), HealthStatus.UNKNOWN)
                checks[f"dependency_{dep_name}"] = {
                    "status": dep_status,
                    "message": dep_data.get("error") or f"Dependency {dep_name} is {dep_data.get('status', 'unknown')}",
                    "details": dep_data
                }
        
        # Add container check if available
        if enhanced_metrics.container_info:
            container_status = enhanced_metrics.container_info.get("status", "unknown")
            container_health_status = HealthStatus.HEALTHY if container_status == "running" else HealthStatus.UNHEALTHY
            checks["container_status"] = {
                "status": container_health_status,
                "message": f"Container status: {container_status}",
                "details": enhanced_metrics.container_info
            }
        
        # Create comprehensive metrics
        comprehensive_metrics = {
            "response_time_ms": response_time * 1000,
            "timestamp": datetime.now().isoformat(),
            **enhanced_metrics.metrics
        }
        
        return ServiceHealth(
            service_name=config.service_name,
            service_type=config.service_type,
            overall_status=overall_status,
            checks=checks,
            metrics=comprehensive_metrics,
            last_check=datetime.now(),
            response_time=response_time
        )
    
    async def _basic_health_check(self, config: HealthCheckConfig, response_time: float) -> ServiceHealth:
        """Fallback to basic health check if enhanced endpoint fails."""
        return ServiceHealth(
            service_name=config.service_name,
            service_type=config.service_type,
            overall_status=HealthStatus.DEGRADED,
            checks={
                "basic_connectivity": {
                    "status": HealthStatus.DEGRADED,
                    "message": "Service responded but enhanced health check unavailable",
                    "details": {}
                }
            },
            metrics={
                "response_time_ms": response_time * 1000,
                "timestamp": datetime.now().isoformat()
            },
            last_check=datetime.now(),
            response_time=response_time
        )
    
    def _create_failed_service_health(self, config: HealthCheckConfig, failure_type: str, error_message: str) -> ServiceHealth:
        """Create ServiceHealth for failed health check."""
        return ServiceHealth(
            service_name=config.service_name,
            service_type=config.service_type,
            overall_status=HealthStatus.UNHEALTHY,
            checks={
                failure_type: {
                    "status": HealthStatus.UNHEALTHY,
                    "message": error_message,
                    "details": {"failure_type": failure_type}
                }
            },
            metrics={
                "timestamp": datetime.now().isoformat(),
                "error": error_message
            },
            last_check=datetime.now(),
            response_time=0.0
        )
    
    async def generate_comprehensive_system_health(self, service_healths: List[ServiceHealth]) -> SystemHealth:
        """Generate comprehensive system health report."""
        
        # Calculate service counts by status
        healthy_services = sum(1 for s in service_healths if s.overall_status == HealthStatus.HEALTHY)
        degraded_services = sum(1 for s in service_healths if s.overall_status == HealthStatus.DEGRADED)
        unhealthy_services = sum(1 for s in service_healths if s.overall_status == HealthStatus.UNHEALTHY)
        unknown_services = sum(1 for s in service_healths if s.overall_status == HealthStatus.UNKNOWN)
        
        # Determine overall system status
        if unhealthy_services > 0:
            overall_status = HealthStatus.UNHEALTHY
        elif degraded_services > 0:
            overall_status = HealthStatus.DEGRADED
        elif unknown_services > 0:
            overall_status = HealthStatus.DEGRADED
        else:
            overall_status = HealthStatus.HEALTHY
        
        # Collect system-wide metrics
        system_metrics = await self._collect_system_metrics(service_healths)
        
        # Create service dictionary
        services = {service.service_name: service for service in service_healths}
        
        return SystemHealth(
            overall_status=overall_status,
            services=services,
            healthy_services=healthy_services,
            degraded_services=degraded_services,
            unhealthy_services=unhealthy_services,
            unknown_services=unknown_services,
            system_metrics=system_metrics,
            timestamp=datetime.now()
        )
    
    async def _collect_system_metrics(self, service_healths: List[ServiceHealth]) -> Dict[str, Any]:
        """Collect system-wide metrics from service health data."""
        metrics = {
            "total_services": len(service_healths),
            "average_response_time": sum(s.response_time for s in service_healths) / len(service_healths) if service_healths else 0,
            "timestamp": datetime.now().isoformat()
        }
        
        # Aggregate memory and CPU usage if available
        total_memory_percent = 0
        total_cpu_percent = 0
        services_with_metrics = 0
        
        for service in service_healths:
            service_metrics = service.metrics or {}
            
            # Extract memory usage
            memory_usage = service_metrics.get("memory_usage", {})
            if isinstance(memory_usage, dict) and "percent" in memory_usage:
                total_memory_percent += memory_usage["percent"]
                services_with_metrics += 1
            
            # Extract CPU usage
            cpu_usage = service_metrics.get("cpu_usage", {})
            if isinstance(cpu_usage, dict) and "percent" in cpu_usage:
                total_cpu_percent += cpu_usage["percent"]
        
        if services_with_metrics > 0:
            metrics["average_memory_percent"] = total_memory_percent / services_with_metrics
            metrics["average_cpu_percent"] = total_cpu_percent / services_with_metrics
        
        # Add system-level metrics if available
        try:
            import psutil
            metrics.update({
                "system_cpu_percent": psutil.cpu_percent(interval=0.1),
                "system_memory_percent": psutil.virtual_memory().percent,
                "system_disk_percent": psutil.disk_usage('/').percent,
                "system_load_average": psutil.getloadavg() if hasattr(psutil, 'getloadavg') else None
            })
        except ImportError:
            metrics["system_metrics_available"] = False
        except Exception as e:
            metrics["system_metrics_error"] = str(e)
        
        return metrics


# Integration function for existing health monitor
async def create_enhanced_health_checker() -> ComprehensiveHealthIntegration:
    """Create an enhanced health checker instance."""
    return ComprehensiveHealthIntegration()