"""Main health monitoring service."""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
import structlog

from .models import (
    HealthStatus,
    SystemHealth,
    ServiceHealth,
    HealthCheckConfig,
    HealthMonitorConfig,
    AlertConfig,
    ServiceType
)
from .health_checker import HealthChecker
from .alerting import AlertManager

logger = structlog.get_logger(__name__)


class HealthMonitor:
    """Main health monitoring service for AURA."""
    
    def __init__(self, config: HealthMonitorConfig):
        self.config = config
        self.health_checker = HealthChecker()
        self.alert_manager = AlertManager(config.alerts)
        
        # State management
        self.is_running = False
        self.last_system_health: Optional[SystemHealth] = None
        self.monitoring_task: Optional[asyncio.Task] = None
        
        # Event callbacks
        self.status_change_callbacks: List[Callable[[str, HealthStatus, HealthStatus], None]] = []
        self.system_health_callbacks: List[Callable[[SystemHealth], None]] = []
        
        # Performance tracking
        self.check_count = 0
        self.total_check_time = 0.0
        self.start_time = time.time()
    
    async def start(self):
        """Start the health monitoring service."""
        if self.is_running:
            logger.warning("Health monitor is already running")
            return
        
        logger.info("Starting health monitor", 
                   interval=self.config.check_interval_seconds,
                   services=len(self.config.services))
        
        self.is_running = True
        self.start_time = time.time()
        
        # Start monitoring task
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
        
        # Perform initial health check
        await self._perform_health_check()
        
        logger.info("Health monitor started successfully")
    
    async def stop(self):
        """Stop the health monitoring service."""
        if not self.is_running:
            return
        
        logger.info("Stopping health monitor")
        
        self.is_running = False
        
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        
        await self.alert_manager.stop()
        
        logger.info("Health monitor stopped")
    
    async def _monitoring_loop(self):
        """Main monitoring loop."""
        try:
            while self.is_running:
                try:
                    await self._perform_health_check()
                    await asyncio.sleep(self.config.check_interval_seconds)
                    
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error("Error in monitoring loop", error=str(e), exc_info=True)
                    await asyncio.sleep(min(self.config.check_interval_seconds, 30))
                    
        except asyncio.CancelledError:
            logger.info("Monitoring loop cancelled")
        except Exception as e:
            logger.error("Monitoring loop failed", error=str(e), exc_info=True)
    
    async def _perform_health_check(self):
        """Perform system health check."""
        if not self.config.services:
            logger.warning("No services configured for health monitoring")
            return
        
        start_time = time.time()
        
        try:
            # Check system health
            system_health = await self.health_checker.check_system_health(self.config.services)
            
            # Update performance metrics
            check_duration = time.time() - start_time
            self.check_count += 1
            self.total_check_time += check_duration
            
            system_health.system_metrics.update({
                "check_duration_seconds": check_duration,
                "average_check_duration": self.total_check_time / self.check_count,
                "total_checks": self.check_count,
                "monitor_uptime_seconds": time.time() - self.start_time
            })
            
            # Check for status changes and trigger alerts
            await self._process_status_changes(system_health)
            
            # Update last system health
            self.last_system_health = system_health
            
            # Notify callbacks
            for callback in self.system_health_callbacks:
                try:
                    await callback(system_health)
                except Exception as e:
                    logger.error("Error in system health callback", error=str(e), exc_info=True)
            
            logger.debug("Health check completed",
                        overall_status=system_health.overall_status,
                        duration_ms=check_duration * 1000,
                        healthy=system_health.healthy_services,
                        degraded=system_health.degraded_services,
                        unhealthy=system_health.unhealthy_services)
            
        except Exception as e:
            logger.error("Health check failed", error=str(e), exc_info=True)
    
    async def _process_status_changes(self, current_health: SystemHealth):
        """Process status changes and trigger alerts."""
        if not self.last_system_health:
            return
        
        # Check for service status changes
        for service_name, current_service in current_health.services.items():
            if service_name in self.last_system_health.services:
                previous_service = self.last_system_health.services[service_name]
                
                if current_service.overall_status != previous_service.overall_status:
                    logger.info("Service status changed",
                               service=service_name,
                               previous_status=previous_service.overall_status,
                               current_status=current_service.overall_status)
                    
                    # Trigger status change callbacks
                    for callback in self.status_change_callbacks:
                        try:
                            await callback(service_name, previous_service.overall_status, current_service.overall_status)
                        except Exception as e:
                            logger.error("Error in status change callback", error=str(e), exc_info=True)
                    
                    # Send alert
                    await self.alert_manager.send_status_change_alert(
                        service_name,
                        previous_service.overall_status,
                        current_service.overall_status,
                        current_service
                    )
        
        # Check for new services
        for service_name, current_service in current_health.services.items():
            if service_name not in self.last_system_health.services:
                logger.info("New service detected", service=service_name, status=current_service.overall_status)
                
                await self.alert_manager.send_new_service_alert(service_name, current_service)
        
        # Check for removed services
        for service_name in self.last_system_health.services:
            if service_name not in current_health.services:
                logger.warning("Service disappeared", service=service_name)
                
                await self.alert_manager.send_service_disappeared_alert(service_name)
    
    async def get_system_health(self) -> Optional[SystemHealth]:
        """Get current system health."""
        return self.last_system_health
    
    async def get_service_health(self, service_name: str) -> Optional[ServiceHealth]:
        """Get health of a specific service."""
        if not self.last_system_health:
            return None
        
        return self.last_system_health.services.get(service_name)
    
    async def check_service_now(self, service_name: str) -> Optional[ServiceHealth]:
        """Perform immediate health check for a specific service."""
        service_config = None
        for config in self.config.services:
            if config.service_name == service_name:
                service_config = config
                break
        
        if not service_config:
            logger.error("Service configuration not found", service=service_name)
            return None
        
        try:
            return await self.health_checker.check_service_health(service_config)
        except Exception as e:
            logger.error("Immediate health check failed", service=service_name, error=str(e), exc_info=True)
            return None
    
    async def get_service_history(self, service_name: str, limit: int = 50) -> List[Any]:
        """Get health check history for a service."""
        return self.health_checker.get_check_history(service_name, limit)
    
    def add_status_change_callback(self, callback: Callable[[str, HealthStatus, HealthStatus], None]):
        """Add callback for service status changes."""
        self.status_change_callbacks.append(callback)
    
    def add_system_health_callback(self, callback: Callable[[SystemHealth], None]):
        """Add callback for system health updates."""
        self.system_health_callbacks.append(callback)
    
    def remove_status_change_callback(self, callback: Callable[[str, HealthStatus, HealthStatus], None]):
        """Remove status change callback."""
        if callback in self.status_change_callbacks:
            self.status_change_callbacks.remove(callback)
    
    def remove_system_health_callback(self, callback: Callable[[SystemHealth], None]):
        """Remove system health callback."""
        if callback in self.system_health_callbacks:
            self.system_health_callbacks.remove(callback)
    
    async def get_monitor_stats(self) -> Dict[str, Any]:
        """Get health monitor statistics."""
        uptime = time.time() - self.start_time
        
        return {
            "is_running": self.is_running,
            "uptime_seconds": uptime,
            "total_checks": self.check_count,
            "average_check_duration": self.total_check_time / max(self.check_count, 1),
            "checks_per_minute": (self.check_count / max(uptime / 60, 1)),
            "configured_services": len(self.config.services),
            "last_check_time": self.last_system_health.timestamp if self.last_system_health else None,
            "circuit_breakers": {
                name: {
                    "state": cb.state,
                    "failure_count": cb.failure_count,
                    "last_failure": cb.last_failure_time
                }
                for name, cb in self.health_checker.circuit_breakers.items()
            }
        }
    
    @classmethod
    def create_default_config(cls) -> HealthMonitorConfig:
        """Create default health monitor configuration for AURA services."""
        services = [
            HealthCheckConfig(
                service_name="aura_web_server",
                service_type=ServiceType.WEB_SERVER,
                url="http://localhost:8090",
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0
            ),
            HealthCheckConfig(
                service_name="llm_service",
                service_type=ServiceType.LLM_SERVICE,
                url="http://localhost:8080",
                health_endpoint="/health",
                timeout_seconds=10.0,
                interval_seconds=30.0
            ),
            HealthCheckConfig(
                service_name="speech_service",
                service_type=ServiceType.SPEECH_SERVICE,
                url="http://localhost:50052",
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0
            ),
            HealthCheckConfig(
                service_name="memory_service",
                service_type=ServiceType.MEMORY_SERVICE,
                url="http://localhost:8001",
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0
            ),
            HealthCheckConfig(
                service_name="knowledge_service",
                service_type=ServiceType.KNOWLEDGE_SERVICE,
                url="http://localhost:8092",
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0
            ),
            HealthCheckConfig(
                service_name="search_service",
                service_type=ServiceType.SEARCH_SERVICE,
                url="http://localhost:8091",
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0
            ),
            HealthCheckConfig(
                service_name="avatar_service",
                service_type=ServiceType.AVATAR_SERVICE,
                url="http://localhost:8095",
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0
            ),
            HealthCheckConfig(
                service_name="docker_mcp_service",
                service_type=ServiceType.DOCKER_MCP_SERVICE,
                url="http://localhost:8096",
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0
            ),
            HealthCheckConfig(
                service_name="neo4j",
                service_type=ServiceType.NEO4J,
                url="http://localhost:7474",
                health_endpoint="/",
                timeout_seconds=5.0,
                interval_seconds=60.0
            ),
            HealthCheckConfig(
                service_name="milvus",
                service_type=ServiceType.MILVUS,
                url="http://localhost:9091",
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=60.0
            )
        ]
        
        return HealthMonitorConfig(
            enabled=True,
            check_interval_seconds=30.0,
            services=services,
            max_concurrent_checks=10,
            circuit_breaker_enabled=True
        )