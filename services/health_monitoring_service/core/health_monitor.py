"""
Health Monitor Service - Core monitoring coordinator.

Manages continuous health monitoring of all AURA services with
intelligent failure detection and status reporting.
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Optional

from .interfaces import ServiceStatusEnum
from .service_registry import ServiceRegistry
from .health_checkers import CompositeHealthChecker

logger = logging.getLogger(__name__)


class HealthMonitorService:
    """Central coordinator for health monitoring activities."""
    
    def __init__(self, config_manager, recovery_engine, metrics_collector, websocket_manager):
        self.config_manager = config_manager
        self.recovery_engine = recovery_engine
        self.metrics_collector = metrics_collector
        self.websocket_manager = websocket_manager
        
        self.service_registry = ServiceRegistry()
        self.health_checker = CompositeHealthChecker()
        
        self._monitoring_task: Optional[asyncio.Task] = None
        self._running = False
        self.logger = logging.getLogger(__name__)
    
    async def initialize(self) -> None:
        """Initialize the health monitoring service."""
        self.logger.info("Initializing Health Monitor Service...")
        
        # Initialize service registry
        await self.service_registry.initialize()
        
        # Validate configuration
        issues = await self.service_registry.validate_configuration()
        if issues:
            self.logger.warning(f"Configuration issues found: {issues}")
        
        self.logger.info("Health Monitor Service initialized")
    
    async def start_monitoring(self) -> None:
        """Start continuous health monitoring."""
        if self._running:
            self.logger.warning("Health monitoring already running")
            return
        
        self._running = True
        self._monitoring_task = asyncio.create_task(self._monitoring_loop())
        self.logger.info("Health monitoring started")
    
    async def stop_monitoring(self) -> None:
        """Stop health monitoring."""
        self._running = False
        
        if self._monitoring_task:
            self._monitoring_task.cancel()
            try:
                await self._monitoring_task
            except asyncio.CancelledError:
                pass
        
        self.logger.info("Health monitoring stopped")
    
    async def _monitoring_loop(self) -> None:
        """Main monitoring loop."""
        self.logger.info("Starting health monitoring loop")
        
        while self._running:
            try:
                # Get all services to monitor
                services = await self.service_registry.get_all_services()
                
                # Check health of all services concurrently
                tasks = []
                for service_name, service_info in services.items():
                    task = asyncio.create_task(
                        self._check_service_health(service_name, service_info)
                    )
                    tasks.append(task)
                
                # Wait for all health checks to complete
                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)
                
                # Wait before next monitoring cycle
                check_interval = await self.config_manager.get_config("health_monitoring.check_interval", 30)
                await asyncio.sleep(check_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in monitoring loop: {e}", exc_info=True)
                await asyncio.sleep(5)  # Brief pause before retrying
    
    async def _check_service_health(self, service_name: str, service_info) -> None:
        """Check health of a single service."""
        try:
            # Prepare health check configuration
            config = {
                "address": service_info.config.address,
                "port": service_info.config.port,
                "health_endpoint": service_info.config.health_endpoint,
                "timeout": service_info.config.timeout,
                "container_name": service_name,
                "check_container": service_info.config.metadata.get("type") != "external",  # Don't check containers for external services
                "http_only": service_info.config.metadata.get("http_only", False)  # Use only HTTP checks if specified
            }
            
            # Perform health check
            health_status = await self.health_checker.check_health(service_name, config)
            
            # Update service registry
            consecutive_failures = service_info.consecutive_failures
            if health_status.status == ServiceStatusEnum.HEALTHY:
                consecutive_failures = 0
            elif health_status.status == ServiceStatusEnum.FAILED:
                consecutive_failures += 1
            
            await self.service_registry.update_service_status(
                service_name,
                health_status.status,
                health_status.last_check,
                consecutive_failures
            )
            
            # Collect metrics
            if self.metrics_collector:
                await self.metrics_collector.collect_metrics(service_name, health_status.metrics)
            
            # Broadcast status update
            if self.websocket_manager:
                await self.websocket_manager.broadcast_health_update(
                    service_name,
                    {
                        "status": health_status.status.value,
                        "last_check": health_status.last_check.isoformat(),
                        "response_time": health_status.response_time,
                        "error_details": health_status.error_details,
                        "metrics": health_status.metrics
                    }
                )
            
            # Trigger recovery if needed
            failure_threshold = await self.config_manager.get_config("health_monitoring.failure_threshold", 2)
            if consecutive_failures >= failure_threshold and not service_info.recovery_in_progress:
                self.logger.warning(f"Service {service_name} failed {consecutive_failures} times, triggering recovery")
                
                if self.recovery_engine:
                    # Trigger recovery in background
                    asyncio.create_task(self._trigger_recovery(service_name, health_status, consecutive_failures))
            
        except Exception as e:
            self.logger.error(f"Error checking health for {service_name}: {e}", exc_info=True)
    
    async def _trigger_recovery(self, service_name: str, health_status, consecutive_failures: int) -> None:
        """Trigger recovery for a failed service."""
        try:
            # Mark recovery in progress
            await self.service_registry.set_recovery_in_progress(service_name, True)
            
            # Analyze failure type based on error details and service info
            failure_type = self._analyze_failure_type(health_status.error_details, service_name)
            
            # Get service info for additional context
            service_info = await self.service_registry.get_service(service_name)
            
            # Create comprehensive failure context
            from .interfaces import FailureContext
            
            failure_context = FailureContext(
                service_name=service_name,
                failure_type=failure_type,
                failure_count=consecutive_failures,
                last_success=service_info.last_success if service_info else datetime.now(),
                error_details=health_status.error_details or "Health check failed",
                resource_constraints={
                    "memory_limit": health_status.metrics.get("memory_limit", 0),
                    "cpu_limit": health_status.metrics.get("cpu_limit", 0)
                },
                available_nodes=[],  # Will be populated by distributed coordinator
                dependency_impact=service_info.config.dependencies if service_info else []
            )
            
            self.logger.info(f"Triggering recovery for {service_name}: "
                           f"type={failure_type.value}, failures={consecutive_failures}")
            
            # Attempt recovery
            recovery_progress = await self.recovery_engine.recover_service(service_name, failure_context)
            
            # Broadcast recovery update
            if self.websocket_manager:
                await self.websocket_manager.broadcast_recovery_update(
                    service_name,
                    {
                        "strategy": recovery_progress.strategy.value,
                        "attempts": recovery_progress.attempts,
                        "max_attempts": recovery_progress.max_attempts,
                        "current_step": recovery_progress.current_step,
                        "progress_percent": recovery_progress.progress_percent,
                        "error_details": recovery_progress.error_details,
                        "estimated_completion": recovery_progress.estimated_completion.isoformat() if recovery_progress.estimated_completion else None
                    }
                )
            
            # Log recovery result
            if recovery_progress.progress_percent >= 100.0 and not recovery_progress.error_details:
                self.logger.info(f"Recovery successful for {service_name}: {recovery_progress.current_step}")
            else:
                self.logger.warning(f"Recovery incomplete for {service_name}: {recovery_progress.current_step}")
            
        except Exception as e:
            self.logger.error(f"Error triggering recovery for {service_name}: {e}", exc_info=True)
        finally:
            # Clear recovery in progress flag after a delay to allow recovery to take effect
            await asyncio.sleep(5)
            await self.service_registry.set_recovery_in_progress(service_name, False)
    
    def _analyze_failure_type(self, error_details: Optional[str], service_name: str) -> 'FailureTypeEnum':
        """Analyze the type of failure based on error details and service context."""
        from .interfaces import FailureTypeEnum
        
        if not error_details:
            return FailureTypeEnum.INFRASTRUCTURE
        
        error_lower = error_details.lower()
        
        # Analyze error patterns to determine failure type
        if any(keyword in error_lower for keyword in ['timeout', 'connection', 'network', 'unreachable']):
            return FailureTypeEnum.TRANSIENT
        elif any(keyword in error_lower for keyword in ['memory', 'cpu', 'resource', 'limit', 'oom']):
            return FailureTypeEnum.RESOURCE
        elif any(keyword in error_lower for keyword in ['config', 'permission', 'auth', 'credential']):
            return FailureTypeEnum.CONFIGURATION
        elif any(keyword in error_lower for keyword in ['container', 'docker', 'not found', 'exit']):
            return FailureTypeEnum.INFRASTRUCTURE
        else:
            # Default to infrastructure failure
            return FailureTypeEnum.INFRASTRUCTURE
    
    async def get_service_status(self, service_name: str) -> Optional[Dict]:
        """Get current status of a specific service."""
        service_info = await self.service_registry.get_service(service_name)
        if not service_info:
            return None
        
        return {
            "name": service_name,
            "status": service_info.status.value,
            "last_check": service_info.last_check.isoformat() if service_info.last_check else None,
            "consecutive_failures": service_info.consecutive_failures,
            "total_failures": service_info.total_failures,
            "last_success": service_info.last_success.isoformat() if service_info.last_success else None,
            "recovery_in_progress": service_info.recovery_in_progress,
            "critical": service_info.config.critical,
            "dependencies": service_info.config.dependencies
        }
    
    async def get_all_service_status(self) -> Dict[str, Dict]:
        """Get status of all monitored services."""
        services = await self.service_registry.get_all_services()
        status_dict = {}
        
        for service_name in services:
            status = await self.get_service_status(service_name)
            if status:
                status_dict[service_name] = status
        
        return status_dict
    
    async def shutdown(self) -> None:
        """Shutdown the health monitoring service."""
        self.logger.info("Shutting down Health Monitor Service...")
        
        await self.stop_monitoring()
        
        if self.health_checker:
            await self.health_checker.close()
        
        self.logger.info("Health Monitor Service shutdown complete")