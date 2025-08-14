"""Integration utilities for health monitoring system."""

import asyncio
import os
from pathlib import Path
from typing import Dict, List, Optional
import structlog

from .health_monitor import HealthMonitor
from .models import HealthMonitorConfig, HealthCheckConfig, ServiceType

logger = structlog.get_logger(__name__)


class HealthMonitorIntegration:
    """Integration utilities for AURA health monitoring."""
    
    @staticmethod
    def create_aura_config() -> HealthMonitorConfig:
        """Create health monitor configuration for AURA services."""
        # Get service URLs from environment or use defaults
        services = [
            HealthCheckConfig(
                service_name="aura_web_server",
                service_type=ServiceType.WEB_SERVER,
                url=os.getenv("AURA_WEB_SERVER_URL", "http://localhost:8090"),
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0,
                dependencies=["llm_service", "speech_service", "memory_service"]
            ),
            HealthCheckConfig(
                service_name="llm_service",
                service_type=ServiceType.LLM_SERVICE,
                url=os.getenv("AURA_LLM_SERVICE_URL", "http://localhost:8080"),
                health_endpoint="/health",
                timeout_seconds=10.0,  # LLM service may be slower
                interval_seconds=30.0,
                dependencies=["memory_service", "knowledge_service", "search_service"]
            ),
            HealthCheckConfig(
                service_name="speech_service",
                service_type=ServiceType.SPEECH_SERVICE,
                url=os.getenv("AURA_SPEECH_SERVICE_URL", "http://localhost:50052"),
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0,
                dependencies=["avatar_service"]
            ),
            HealthCheckConfig(
                service_name="memory_service",
                service_type=ServiceType.MEMORY_SERVICE,
                url=os.getenv("AURA_MEMORY_SERVICE_URL", "http://localhost:8001"),
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0,
                dependencies=["milvus"]
            ),
            HealthCheckConfig(
                service_name="knowledge_service",
                service_type=ServiceType.KNOWLEDGE_SERVICE,
                url=os.getenv("AURA_KNOWLEDGE_SERVICE_URL", "http://localhost:8092"),
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0,
                dependencies=["neo4j"]
            ),
            HealthCheckConfig(
                service_name="search_service",
                service_type=ServiceType.SEARCH_SERVICE,
                url=os.getenv("AURA_SEARCH_SERVICE_URL", "http://localhost:8091"),
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0,
                dependencies=[]  # External API dependency
            ),
            HealthCheckConfig(
                service_name="avatar_service",
                service_type=ServiceType.AVATAR_SERVICE,
                url=os.getenv("AURA_AVATAR_SERVICE_URL", "http://localhost:8095"),
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0,
                dependencies=[]
            ),
            HealthCheckConfig(
                service_name="docker_mcp_service",
                service_type=ServiceType.DOCKER_MCP_SERVICE,
                url=os.getenv("AURA_DOCKER_MCP_SERVICE_URL", "http://localhost:8096"),
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=30.0,
                dependencies=[]  # Docker socket dependency
            ),
            HealthCheckConfig(
                service_name="neo4j",
                service_type=ServiceType.NEO4J,
                url=os.getenv("NEO4J_URL", "http://localhost:7474"),
                health_endpoint="/",
                timeout_seconds=5.0,
                interval_seconds=60.0,
                dependencies=[]
            ),
            HealthCheckConfig(
                service_name="milvus",
                service_type=ServiceType.MILVUS,
                url=os.getenv("MILVUS_URL", "http://localhost:9091"),
                health_endpoint="/health",
                timeout_seconds=5.0,
                interval_seconds=60.0,
                dependencies=["etcd", "minio"]
            )
        ]
        
        return HealthMonitorConfig(
            enabled=True,
            check_interval_seconds=30.0,
            services=services,
            max_concurrent_checks=10,
            circuit_breaker_enabled=True,
            store_history=True,
            history_retention_days=7
        )
    
    @staticmethod
    async def setup_health_monitoring() -> HealthMonitor:
        """Set up and start health monitoring for AURA."""
        logger.info("Setting up AURA health monitoring")
        
        # Create configuration
        config = HealthMonitorIntegration.create_aura_config()
        
        # Create health monitor
        health_monitor = HealthMonitor(config)
        
        # Add logging callbacks
        async def log_status_change(service_name: str, previous_status, current_status):
            logger.info("Service status changed",
                       service=service_name,
                       previous=previous_status,
                       current=current_status)
        
        async def log_system_health(system_health):
            logger.info("System health update",
                       overall_status=system_health.overall_status,
                       healthy=system_health.healthy_services,
                       degraded=system_health.degraded_services,
                       unhealthy=system_health.unhealthy_services)
        
        health_monitor.add_status_change_callback(log_status_change)
        health_monitor.add_system_health_callback(log_system_health)
        
        # Start monitoring
        await health_monitor.start()
        
        logger.info("AURA health monitoring started successfully")
        return health_monitor
    
    @staticmethod
    def get_service_health_summary(health_monitor: HealthMonitor) -> Dict:
        """Get a summary of service health for display."""
        system_health = health_monitor.last_system_health
        
        if not system_health:
            return {
                "status": "unknown",
                "message": "Health monitoring not yet available",
                "services": {}
            }
        
        summary = {
            "status": system_health.overall_status,
            "timestamp": system_health.timestamp.isoformat(),
            "total_services": system_health.total_services,
            "healthy": system_health.healthy_services,
            "degraded": system_health.degraded_services,
            "unhealthy": system_health.unhealthy_services,
            "services": {}
        }
        
        # Add service details
        for service_name, service_health in system_health.services.items():
            summary["services"][service_name] = {
                "status": service_health.overall_status,
                "url": service_health.url,
                "last_check": service_health.last_check.isoformat(),
                "response_time": None,
                "error_count": len([c for c in service_health.health_checks if c.status == "unhealthy"])
            }
            
            # Get response time from connectivity check
            for check in service_health.health_checks:
                if check.name == "connectivity" and check.response_time_ms:
                    summary["services"][service_name]["response_time"] = check.response_time_ms
                    break
        
        return summary
    
    @staticmethod
    async def validate_service_endpoints() -> Dict[str, bool]:
        """Validate that all AURA service endpoints are accessible."""
        logger.info("Validating AURA service endpoints")
        
        config = HealthMonitorIntegration.create_aura_config()
        health_checker = HealthMonitor(config).health_checker
        
        results = {}
        
        for service_config in config.services:
            try:
                result = await health_checker._check_connectivity(service_config)
                results[service_config.service_name] = result.status == "healthy"
                
                logger.info("Service endpoint validation",
                           service=service_config.service_name,
                           url=service_config.url,
                           accessible=results[service_config.service_name])
                
            except Exception as e:
                results[service_config.service_name] = False
                logger.error("Service endpoint validation failed",
                           service=service_config.service_name,
                           error=str(e))
        
        return results


async def main():
    """Main function for testing health monitoring integration."""
    # Set up logging
    import structlog
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer()
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    logger = structlog.get_logger(__name__)
    
    try:
        # Validate service endpoints
        logger.info("Starting health monitoring integration test")
        
        validation_results = await HealthMonitorIntegration.validate_service_endpoints()
        
        accessible_count = sum(validation_results.values())
        total_count = len(validation_results)
        
        logger.info("Service endpoint validation completed",
                   accessible=accessible_count,
                   total=total_count,
                   results=validation_results)
        
        if accessible_count > 0:
            # Set up health monitoring
            health_monitor = await HealthMonitorIntegration.setup_health_monitoring()
            
            # Run for a short time to test
            logger.info("Running health monitoring test for 30 seconds...")
            await asyncio.sleep(30)
            
            # Get summary
            summary = HealthMonitorIntegration.get_service_health_summary(health_monitor)
            logger.info("Health monitoring summary", summary=summary)
            
            # Stop monitoring
            await health_monitor.stop()
            logger.info("Health monitoring test completed successfully")
        else:
            logger.warning("No services accessible, skipping health monitoring test")
    
    except Exception as e:
        logger.error("Health monitoring integration test failed", error=str(e), exc_info=True)


if __name__ == "__main__":
    asyncio.run(main())