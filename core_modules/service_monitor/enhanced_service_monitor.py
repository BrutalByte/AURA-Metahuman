"""
Enhanced Service Monitor with Auto-Recovery
Integrates service monitoring with automatic recovery capabilities
"""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
import structlog

from .models import (
    ServiceState,
    ServiceStatus,
    ServiceMonitorConfig,
    SystemMonitoringConfig,
    MonitoringEvent,
    ServiceFailure,
    FailureType,
    RecoveryStrategy,
    RecoveryAction
)
from .service_monitor import ServiceMonitor
from .recovery_manager import RecoveryManager, RecoveryOperation

logger = structlog.get_logger(__name__)


class EnhancedServiceMonitor:
    """Enhanced service monitor with automatic recovery capabilities."""
    
    def __init__(self, config: SystemMonitoringConfig):
        self.config = config
        self.service_monitors: Dict[str, ServiceMonitor] = {}
        self.recovery_manager = RecoveryManager()
        
        # System state
        self.is_monitoring = False
        self.monitoring_task: Optional[asyncio.Task] = None
        self.system_health_task: Optional[asyncio.Task] = None
        
        # Event tracking
        self.event_callbacks: List[Callable[[MonitoringEvent], None]] = []
        self.system_events: List[MonitoringEvent] = []
        
        # Performance tracking
        self.system_start_time = datetime.utcnow()
        self.total_failures = 0
        self.total_recoveries = 0
        
        # Setup recovery callbacks
        self.recovery_manager.add_recovery_callback(self._on_recovery_event)
        
        # Initialize service monitors
        self._initialize_service_monitors()
    
    def _initialize_service_monitors(self):
        """Initialize individual service monitors."""
        for service_config in self.config.services:
            try:
                # Create service monitor
                monitor = ServiceMonitor(service_config)
                
                # Add event callback to handle failures
                monitor.add_event_callback(self._on_service_event)
                
                # Register with recovery manager
                self.recovery_manager.register_service(service_config)
                
                # Store monitor
                self.service_monitors[service_config.service_name] = monitor
                
                logger.info("Service monitor initialized", 
                           service=service_config.service_name)
                
            except Exception as e:
                logger.error("Failed to initialize service monitor", 
                           service=service_config.service_name, 
                           error=str(e), exc_info=True)
    
    async def start_monitoring(self):
        """Start monitoring all services."""
        if self.is_monitoring:
            logger.warning("Enhanced monitoring already started")
            return
        
        logger.info("Starting enhanced service monitoring", 
                   services=len(self.service_monitors))
        
        try:
            # Start individual service monitors
            for service_name, monitor in self.service_monitors.items():
                try:
                    await monitor.start_monitoring()
                    logger.debug("Started monitoring", service=service_name)
                except Exception as e:
                    logger.error("Failed to start service monitor", 
                               service=service_name, error=str(e))
            
            # Start system health monitoring
            self.is_monitoring = True
            self.system_health_task = asyncio.create_task(self._system_health_loop())
            
            # Emit system start event
            await self._emit_system_event(
                "monitoring_started",
                "Enhanced service monitoring started",
                details={"services": list(self.service_monitors.keys())}
            )
            
            logger.info("Enhanced service monitoring started successfully")
            
        except Exception as e:
            logger.error("Failed to start enhanced monitoring", error=str(e), exc_info=True)
            self.is_monitoring = False
            raise
    
    async def stop_monitoring(self):
        """Stop monitoring all services."""
        if not self.is_monitoring:
            return
        
        logger.info("Stopping enhanced service monitoring")
        
        self.is_monitoring = False
        
        # Stop system health monitoring
        if self.system_health_task:
            self.system_health_task.cancel()
            try:
                await self.system_health_task
            except asyncio.CancelledError:
                pass
        
        # Stop individual service monitors
        for service_name, monitor in self.service_monitors.items():
            try:
                await monitor.stop_monitoring()
                logger.debug("Stopped monitoring", service=service_name)
            except Exception as e:
                logger.error("Failed to stop service monitor", 
                           service=service_name, error=str(e))
        
        # Emit system stop event
        await self._emit_system_event(
            "monitoring_stopped",
            "Enhanced service monitoring stopped"
        )
        
        logger.info("Enhanced service monitoring stopped")
    
    async def _system_health_loop(self):
        """System-wide health monitoring loop."""
        try:
            while self.is_monitoring:
                try:
                    # Check overall system health
                    await self._check_system_health()
                    
                    # Clean up old events
                    await self._cleanup_old_events()
                    
                    # Sleep until next check
                    await asyncio.sleep(self.config.global_monitoring_interval_seconds)
                    
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error("Error in system health loop", error=str(e), exc_info=True)
                    await asyncio.sleep(30)  # Wait before retrying
                    
        except asyncio.CancelledError:
            logger.info("System health loop cancelled")
        except Exception as e:
            logger.error("System health loop failed", error=str(e), exc_info=True)
    
    async def _check_system_health(self):
        """Check overall system health and dependencies."""
        unhealthy_services = []
        critical_services_down = []
        
        for service_name, monitor in self.service_monitors.items():
            status = monitor.get_status()
            
            if not status.is_healthy:
                unhealthy_services.append(service_name)
                
                # Check if it's a critical service
                service_config = next(
                    (s for s in self.config.services if s.service_name == service_name),
                    None
                )
                if service_config and hasattr(service_config, 'critical') and service_config.critical:
                    critical_services_down.append(service_name)
        
        # Check dependency chains
        await self._check_service_dependencies()
        
        # Emit system health event if needed
        if unhealthy_services:
            await self._emit_system_event(
                "system_health_degraded",
                f"System health degraded: {len(unhealthy_services)} services unhealthy",
                severity="warning" if not critical_services_down else "error",
                details={
                    "unhealthy_services": unhealthy_services,
                    "critical_services_down": critical_services_down
                }
            )
    
    async def _check_service_dependencies(self):
        """Check service dependency chains and cascade failures."""
        for service_name, monitor in self.service_monitors.items():
            service_config = next(
                (s for s in self.config.services if s.service_name == service_name),
                None
            )
            
            if not service_config:
                continue
            
            status = monitor.get_status()
            
            # If service is unhealthy, check dependents
            if not status.is_healthy:
                dependencies = service_config.recovery_strategy.dependencies
                dependents = service_config.recovery_strategy.dependents
                
                # Check if dependencies are healthy
                unhealthy_dependencies = []
                for dep_name in dependencies:
                    if dep_name in self.service_monitors:
                        dep_status = self.service_monitors[dep_name].get_status()
                        if not dep_status.is_healthy:
                            unhealthy_dependencies.append(dep_name)
                
                # If dependencies are unhealthy, this might be a cascade failure
                if unhealthy_dependencies:
                    await self._emit_system_event(
                        "cascade_failure_detected",
                        f"Cascade failure detected: {service_name} depends on unhealthy services",
                        severity="error",
                        details={
                            "service": service_name,
                            "unhealthy_dependencies": unhealthy_dependencies
                        }
                    )
    
    async def _on_service_event(self, event: MonitoringEvent):
        """Handle service monitoring events."""
        # Store event
        self.system_events.append(event)
        
        # Handle failure events
        if event.event_type == "service_failure":
            await self._handle_service_failure(event)
        
        # Notify callbacks
        await self._notify_event_callbacks(event)
        
        logger.debug("Service event processed", 
                    service=event.service_name,
                    event_type=event.event_type,
                    severity=event.severity)
    
    async def _handle_service_failure(self, event: MonitoringEvent):
        """Handle service failure events."""
        service_name = event.service_name
        self.total_failures += 1
        
        # Get service monitor
        monitor = self.service_monitors.get(service_name)
        if not monitor:
            logger.error("No monitor found for failed service", service=service_name)
            return
        
        # Get last failure from service status
        status = monitor.get_status()
        if not status.last_failure:
            logger.error("No failure information available", service=service_name)
            return
        
        # Attempt recovery
        logger.info("Attempting automatic recovery", 
                   service=service_name,
                   failure_type=status.last_failure.failure_type)
        
        recovery_started = await self.recovery_manager.handle_service_failure(
            service_name, status.last_failure
        )
        
        if recovery_started:
            await self._emit_system_event(
                "recovery_started",
                f"Automatic recovery started for {service_name}",
                details={
                    "service": service_name,
                    "failure_type": status.last_failure.failure_type,
                    "failure_count": status.failure_count
                }
            )
        else:
            await self._emit_system_event(
                "recovery_not_attempted",
                f"Automatic recovery not attempted for {service_name}",
                severity="warning",
                details={
                    "service": service_name,
                    "failure_type": status.last_failure.failure_type,
                    "reason": "Recovery limits reached or conditions not met"
                }
            )
    
    async def _on_recovery_event(self, operation: RecoveryOperation):
        """Handle recovery operation events."""
        if operation.status.value in ["success", "failed", "cancelled"]:
            self.total_recoveries += 1
            
            severity = "info" if operation.status.value == "success" else "error"
            
            await self._emit_system_event(
                f"recovery_{operation.status.value}",
                f"Recovery {operation.status.value} for {operation.service_name}",
                severity=severity,
                details={
                    "service": operation.service_name,
                    "action": operation.action.value,
                    "attempt": operation.attempt_number,
                    "duration": operation.duration,
                    "error": operation.error_message
                }
            )
            
            logger.info("Recovery operation completed", 
                       service=operation.service_name,
                       status=operation.status.value,
                       action=operation.action.value,
                       duration=operation.duration)
    
    async def _emit_system_event(self, event_type: str, message: str, 
                                severity: str = "info", details: Optional[Dict[str, Any]] = None):
        """Emit a system-wide monitoring event."""
        event = MonitoringEvent(
            event_id=f"system_{int(time.time() * 1000)}",
            service_name="system",
            event_type=event_type,
            message=message,
            severity=severity,
            details=details or {}
        )
        
        self.system_events.append(event)
        await self._notify_event_callbacks(event)
    
    async def _notify_event_callbacks(self, event: MonitoringEvent):
        """Notify event callbacks."""
        for callback in self.event_callbacks:
            try:
                await callback(event)
            except Exception as e:
                logger.error("Error in event callback", 
                           event_type=event.event_type, 
                           error=str(e), exc_info=True)
    
    async def _cleanup_old_events(self):
        """Clean up old events based on retention policy."""
        cutoff_date = datetime.utcnow() - timedelta(days=self.config.event_retention_days)
        
        # Clean system events
        self.system_events = [
            event for event in self.system_events 
            if event.timestamp > cutoff_date
        ]
        
        # Clean service events (handled by individual monitors)
        for monitor in self.service_monitors.values():
            # This would be implemented in the ServiceMonitor class
            pass
    
    def add_event_callback(self, callback: Callable[[MonitoringEvent], None]):
        """Add event callback."""
        self.event_callbacks.append(callback)
    
    def remove_event_callback(self, callback: Callable[[MonitoringEvent], None]):
        """Remove event callback."""
        if callback in self.event_callbacks:
            self.event_callbacks.remove(callback)
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status."""
        service_statuses = {}
        healthy_services = 0
        total_services = len(self.service_monitors)
        
        for service_name, monitor in self.service_monitors.items():
            status = monitor.get_status()
            service_statuses[service_name] = {
                "state": status.state.value if hasattr(status.state, 'value') else str(status.state),
                "is_healthy": status.is_healthy,
                "failure_count": status.failure_count,
                "last_health_check": status.last_health_check.isoformat() if status.last_health_check else None,
                "recovery_in_progress": status.recovery_in_progress,
                "recovery_attempts": status.recovery_attempts
            }
            
            if status.is_healthy:
                healthy_services += 1
        
        # Get recovery statistics
        recovery_stats = self.recovery_manager.get_recovery_stats()
        active_recoveries = self.recovery_manager.get_active_recoveries()
        
        return {
            "monitoring_active": self.is_monitoring,
            "system_start_time": self.system_start_time.isoformat(),
            "uptime_seconds": (datetime.utcnow() - self.system_start_time).total_seconds(),
            "services": {
                "total": total_services,
                "healthy": healthy_services,
                "unhealthy": total_services - healthy_services,
                "health_percentage": (healthy_services / total_services * 100) if total_services > 0 else 0
            },
            "service_details": service_statuses,
            "recovery": {
                "total_failures": self.total_failures,
                "total_recoveries": self.total_recoveries,
                "active_recoveries": len(active_recoveries),
                "recovery_stats": recovery_stats
            },
            "recent_events": [
                {
                    "timestamp": event.timestamp.isoformat(),
                    "service": event.service_name,
                    "type": event.event_type,
                    "message": event.message,
                    "severity": event.severity
                }
                for event in self.system_events[-10:]  # Last 10 events
            ]
        }
    
    def get_service_status(self, service_name: str) -> Optional[Dict[str, Any]]:
        """Get detailed status for a specific service."""
        if service_name not in self.service_monitors:
            return None
        
        monitor = self.service_monitors[service_name]
        status = monitor.get_status()
        
        # Get recovery information
        recovery_history = self.recovery_manager.get_recovery_history(service_name, count=5)
        active_recovery = self.recovery_manager.get_active_recoveries().get(service_name)
        
        return {
            "service_name": service_name,
            "state": status.state.value,
            "is_healthy": status.is_healthy,
            "last_health_check": status.last_health_check.isoformat() if status.last_health_check else None,
            "health_check_failures": status.health_check_failures,
            "failure_count": status.failure_count,
            "last_failure": {
                "type": status.last_failure.failure_type.value,
                "message": status.last_failure.error_message,
                "timestamp": status.last_failure.timestamp.isoformat()
            } if status.last_failure else None,
            "recovery": {
                "in_progress": status.recovery_in_progress,
                "attempts": status.recovery_attempts,
                "last_attempt": status.last_recovery_attempt.isoformat() if status.last_recovery_attempt else None,
                "active_operation": {
                    "action": active_recovery.action.value,
                    "started_at": active_recovery.started_at.isoformat(),
                    "attempt_number": active_recovery.attempt_number
                } if active_recovery else None,
                "history": [
                    {
                        "action": op.action.value,
                        "status": op.status.value,
                        "started_at": op.started_at.isoformat() if op.started_at else None,
                        "duration": op.duration,
                        "error": op.error_message
                    }
                    for op in recovery_history
                ]
            },
            "metrics": {
                "current": status.current_metrics.dict() if status.current_metrics else None,
                "recent": [m.dict() for m in status.metrics_history[-5:]]  # Last 5 metrics
            },
            "started_at": status.started_at.isoformat() if status.started_at else None,
            "last_seen_healthy": status.last_seen_healthy.isoformat() if status.last_seen_healthy else None
        }
    
    async def force_service_recovery(self, service_name: str, action: RecoveryAction) -> bool:
        """Force recovery for a specific service."""
        return await self.recovery_manager.force_recovery(service_name, action)
    
    def cancel_service_recovery(self, service_name: str) -> bool:
        """Cancel active recovery for a service."""
        return self.recovery_manager.cancel_recovery(service_name)
    
    def get_recovery_statistics(self) -> Dict[str, Any]:
        """Get detailed recovery statistics."""
        return self.recovery_manager.get_recovery_stats()
    
    def is_system_healthy(self) -> bool:
        """Check if the overall system is healthy."""
        if not self.is_monitoring:
            return False
        
        # Check if critical services are healthy
        for service_config in self.config.services:
            if hasattr(service_config, 'critical') and service_config.critical:
                monitor = self.service_monitors.get(service_config.service_name)
                if not monitor or not monitor.get_status().is_healthy:
                    return False
        
        return True
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform comprehensive health check."""
        # Trigger immediate health checks for all services
        for monitor in self.service_monitors.values():
            # This would trigger an immediate metrics collection
            pass
        
        return self.get_system_status()


# Global enhanced service monitor instance
_global_enhanced_monitor: Optional[EnhancedServiceMonitor] = None


def get_enhanced_service_monitor(config: Optional[SystemMonitoringConfig] = None) -> EnhancedServiceMonitor:
    """Get global enhanced service monitor instance."""
    global _global_enhanced_monitor
    
    if _global_enhanced_monitor is None:
        if config is None:
            # Create default configuration
            config = SystemMonitoringConfig()
        _global_enhanced_monitor = EnhancedServiceMonitor(config)
    
    return _global_enhanced_monitor


# Convenience functions
async def start_enhanced_monitoring(config: Optional[SystemMonitoringConfig] = None):
    """Start enhanced service monitoring."""
    monitor = get_enhanced_service_monitor(config)
    await monitor.start_monitoring()


async def stop_enhanced_monitoring():
    """Stop enhanced service monitoring."""
    global _global_enhanced_monitor
    if _global_enhanced_monitor:
        await _global_enhanced_monitor.stop_monitoring()


def get_system_health_status() -> Dict[str, Any]:
    """Get current system health status."""
    global _global_enhanced_monitor
    if _global_enhanced_monitor:
        return _global_enhanced_monitor.get_system_status()
    return {"error": "Enhanced monitoring not initialized"}


def is_system_healthy() -> bool:
    """Check if system is healthy."""
    global _global_enhanced_monitor
    if _global_enhanced_monitor:
        return _global_enhanced_monitor.is_system_healthy()
    return False