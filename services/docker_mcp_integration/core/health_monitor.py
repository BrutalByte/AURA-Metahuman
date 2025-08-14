"""Comprehensive health monitoring system for Docker MCP Integration Service."""

import asyncio
import psutil
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
import structlog

from .performance_monitor import PerformanceMonitor
from .mcp_health import MCPHealthMonitor, MCPHealthStatus, MCPServerHealth
from .mcp_discovery import MCPServerDiscovery

logger = structlog.get_logger(__name__)


class HealthStatus(Enum):
    """Overall health status."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class HealthAlert:
    """Health monitoring alert."""
    id: str
    severity: AlertSeverity
    title: str
    message: str
    component: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    resolved: bool = False
    resolved_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ComponentHealth:
    """Health status for a system component."""
    name: str
    status: HealthStatus
    message: str
    last_check: datetime = field(default_factory=datetime.utcnow)
    response_time_ms: Optional[float] = None
    details: Dict[str, Any] = field(default_factory=dict)
    error_count: int = 0
    warning_count: int = 0


@dataclass
class SystemHealth:
    """Overall system health status."""
    overall_status: HealthStatus
    components: Dict[str, ComponentHealth]
    alerts: List[HealthAlert]
    uptime_seconds: float
    last_updated: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


class HealthMonitor:
    """Comprehensive health monitoring system."""
    
    def __init__(self, 
                 performance_monitor: PerformanceMonitor,
                 mcp_discovery: MCPServerDiscovery):
        self.performance_monitor = performance_monitor
        self.mcp_discovery = mcp_discovery
        
        # Initialize MCP health monitor
        self.mcp_health_monitor = MCPHealthMonitor(mcp_discovery)
        
        # Health tracking
        self.component_health: Dict[str, ComponentHealth] = {}
        self.active_alerts: Dict[str, HealthAlert] = {}
        self.alert_history: List[HealthAlert] = []
        self.max_alert_history = 1000
        
        # Monitoring configuration
        self.check_interval = 30  # seconds
        self.is_monitoring = False
        self.monitoring_task: Optional[asyncio.Task] = None
        self.startup_time = datetime.utcnow()
        
        # Alert callbacks
        self.alert_callbacks: List[Callable[[HealthAlert], None]] = []
        
        # Health thresholds
        self.thresholds = {
            'cpu_warning': 70.0,
            'cpu_critical': 85.0,
            'memory_warning': 70.0,
            'memory_critical': 85.0,
            'disk_warning': 80.0,
            'disk_critical': 90.0,
            'response_time_warning': 1000,  # ms
            'response_time_critical': 5000,  # ms
            'error_rate_warning': 5.0,  # %
            'error_rate_critical': 10.0,  # %
        }
        
        logger.info("Health monitor initialized")
    
    async def start_monitoring(self):
        """Start comprehensive health monitoring."""
        if self.is_monitoring:
            logger.warning("Health monitoring already running")
            return
        
        logger.info("Starting comprehensive health monitoring", 
                   interval=self.check_interval)
        
        # Start MCP health monitoring
        await self.mcp_health_monitor.start_monitoring()
        
        # Set up MCP health callbacks
        self.mcp_health_monitor.add_health_callback(self._on_mcp_health_change)
        self.mcp_health_monitor.add_alert_callback(self._on_mcp_alert)
        
        # Start main monitoring loop
        self.is_monitoring = True
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
        
        logger.info("Comprehensive health monitoring started")
    
    async def stop_monitoring(self):
        """Stop health monitoring."""
        if not self.is_monitoring:
            return
        
        logger.info("Stopping comprehensive health monitoring")
        
        self.is_monitoring = False
        
        # Stop MCP health monitoring
        await self.mcp_health_monitor.stop_monitoring()
        
        # Stop main monitoring task
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Comprehensive health monitoring stopped")
    
    async def _monitoring_loop(self):
        """Main health monitoring loop."""
        try:
            while self.is_monitoring:
                try:
                    await self._perform_health_checks()
                    await self._update_system_metrics()
                    await self._check_alerts()
                    await asyncio.sleep(self.check_interval)
                    
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error("Error in health monitoring loop", error=str(e))
                    await asyncio.sleep(self.check_interval)
                    
        except asyncio.CancelledError:
            logger.info("Health monitoring loop cancelled")
        except Exception as e:
            logger.error("Health monitoring loop failed", error=str(e))
    
    async def _perform_health_checks(self):
        """Perform health checks on all components."""
        
        # Check Docker client health
        await self._check_docker_client_health()
        
        # Check MCP connectivity
        await self._check_mcp_connectivity()
        
        # Check cache health
        await self._check_cache_health()
        
        # Check integration services
        await self._check_integration_services_health()
        
        # Check system resources
        await self._check_system_resources()
    
    async def _check_docker_client_health(self):
        """Check Docker client connectivity and functionality."""
        start_time = time.time()
        
        try:
            # This would typically check Docker socket connectivity
            # For now, we'll simulate based on performance metrics
            docker_metrics = self.performance_monitor.get_operation_breakdown()
            docker_success_rate = 100.0
            
            if docker_metrics.get('docker_operations'):
                total_ops = sum(docker_metrics['docker_operations'].values())
                failed_ops = sum(docker_metrics.get('docker_failed', {}).values())
                if total_ops > 0:
                    docker_success_rate = ((total_ops - failed_ops) / total_ops) * 100
            
            response_time = (time.time() - start_time) * 1000
            
            if docker_success_rate >= 95:
                status = HealthStatus.HEALTHY
                message = f"Docker client healthy (success rate: {docker_success_rate:.1f}%)"
            elif docker_success_rate >= 80:
                status = HealthStatus.DEGRADED
                message = f"Docker client degraded (success rate: {docker_success_rate:.1f}%)"
            else:
                status = HealthStatus.UNHEALTHY
                message = f"Docker client unhealthy (success rate: {docker_success_rate:.1f}%)"
            
            self.component_health['docker_client'] = ComponentHealth(
                name='docker_client',
                status=status,
                message=message,
                response_time_ms=response_time,
                details={
                    'success_rate': docker_success_rate,
                    'total_operations': sum(docker_metrics.get('docker_operations', {}).values()),
                    'failed_operations': sum(docker_metrics.get('docker_failed', {}).values())
                }
            )
            
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            self.component_health['docker_client'] = ComponentHealth(
                name='docker_client',
                status=HealthStatus.UNHEALTHY,
                message=f"Docker client check failed: {str(e)}",
                response_time_ms=response_time,
                error_count=1
            )
    
    async def _check_mcp_connectivity(self):
        """Check MCP server connectivity."""
        start_time = time.time()
        
        try:
            # Get MCP health from the MCP health monitor
            all_server_health = self.mcp_health_monitor.get_all_server_health()
            
            if not all_server_health:
                self.component_health['mcp_connectivity'] = ComponentHealth(
                    name='mcp_connectivity',
                    status=HealthStatus.UNKNOWN,
                    message="No MCP servers discovered",
                    response_time_ms=(time.time() - start_time) * 1000
                )
                return
            
            # Aggregate MCP server health
            healthy_servers = sum(1 for h in all_server_health.values() 
                                if h.overall_status == MCPHealthStatus.HEALTHY)
            degraded_servers = sum(1 for h in all_server_health.values() 
                                 if h.overall_status == MCPHealthStatus.DEGRADED)
            unhealthy_servers = sum(1 for h in all_server_health.values() 
                                  if h.overall_status == MCPHealthStatus.UNHEALTHY)
            
            total_servers = len(all_server_health)
            
            if unhealthy_servers == 0 and degraded_servers == 0:
                status = HealthStatus.HEALTHY
                message = f"All {total_servers} MCP servers healthy"
            elif unhealthy_servers == 0:
                status = HealthStatus.DEGRADED
                message = f"{degraded_servers}/{total_servers} MCP servers degraded"
            else:
                status = HealthStatus.UNHEALTHY
                message = f"{unhealthy_servers}/{total_servers} MCP servers unhealthy"
            
            response_time = (time.time() - start_time) * 1000
            
            self.component_health['mcp_connectivity'] = ComponentHealth(
                name='mcp_connectivity',
                status=status,
                message=message,
                response_time_ms=response_time,
                details={
                    'total_servers': total_servers,
                    'healthy_servers': healthy_servers,
                    'degraded_servers': degraded_servers,
                    'unhealthy_servers': unhealthy_servers,
                    'server_details': {
                        name: {
                            'status': health.overall_status.value,
                            'availability': health.availability_percentage,
                            'consecutive_failures': health.consecutive_failures
                        }
                        for name, health in all_server_health.items()
                    }
                },
                error_count=unhealthy_servers,
                warning_count=degraded_servers
            )
            
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            self.component_health['mcp_connectivity'] = ComponentHealth(
                name='mcp_connectivity',
                status=HealthStatus.UNHEALTHY,
                message=f"MCP connectivity check failed: {str(e)}",
                response_time_ms=response_time,
                error_count=1
            )
    
    async def _check_cache_health(self):
        """Check cache system health."""
        start_time = time.time()
        
        try:
            cache_metrics = self.performance_monitor.get_performance_summary()['cache_metrics']
            
            hit_rate = cache_metrics['hit_rate_percent']
            total_operations = cache_metrics['hits'] + cache_metrics['misses']
            
            if hit_rate >= 80:
                status = HealthStatus.HEALTHY
                message = f"Cache healthy (hit rate: {hit_rate:.1f}%)"
            elif hit_rate >= 60:
                status = HealthStatus.DEGRADED
                message = f"Cache degraded (hit rate: {hit_rate:.1f}%)"
            else:
                status = HealthStatus.UNHEALTHY
                message = f"Cache unhealthy (hit rate: {hit_rate:.1f}%)"
            
            response_time = (time.time() - start_time) * 1000
            
            self.component_health['cache'] = ComponentHealth(
                name='cache',
                status=status,
                message=message,
                response_time_ms=response_time,
                details={
                    'hit_rate': hit_rate,
                    'total_operations': total_operations,
                    'hits': cache_metrics['hits'],
                    'misses': cache_metrics['misses']
                }
            )
            
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            self.component_health['cache'] = ComponentHealth(
                name='cache',
                status=HealthStatus.UNKNOWN,
                message=f"Cache health check failed: {str(e)}",
                response_time_ms=response_time,
                error_count=1
            )
    
    async def _check_integration_services_health(self):
        """Check integration services (Knowledge, Memory, LLM) health."""
        start_time = time.time()
        
        try:
            # This is a simplified check - in a real implementation,
            # you would ping each integration service
            
            # For now, assume healthy if no recent errors
            recent_errors = self.performance_monitor.get_recent_errors(10)
            integration_errors = [
                error for error in recent_errors 
                if any(service in error.get('context', {}).get('component', '') 
                      for service in ['knowledge', 'memory', 'llm'])
            ]
            
            if len(integration_errors) == 0:
                status = HealthStatus.HEALTHY
                message = "All integration services healthy"
            elif len(integration_errors) <= 2:
                status = HealthStatus.DEGRADED
                message = f"{len(integration_errors)} recent integration errors"
            else:
                status = HealthStatus.UNHEALTHY
                message = f"{len(integration_errors)} recent integration errors"
            
            response_time = (time.time() - start_time) * 1000
            
            self.component_health['integration_services'] = ComponentHealth(
                name='integration_services',
                status=status,
                message=message,
                response_time_ms=response_time,
                details={
                    'recent_errors': len(integration_errors),
                    'error_details': integration_errors[:5]  # Last 5 errors
                },
                error_count=len(integration_errors) if status == HealthStatus.UNHEALTHY else 0,
                warning_count=len(integration_errors) if status == HealthStatus.DEGRADED else 0
            )
            
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            self.component_health['integration_services'] = ComponentHealth(
                name='integration_services',
                status=HealthStatus.UNKNOWN,
                message=f"Integration services check failed: {str(e)}",
                response_time_ms=response_time,
                error_count=1
            )
    
    async def _check_system_resources(self):
        """Check system resource usage."""
        start_time = time.time()
        
        try:
            # Get system resource usage
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            # Update performance monitor
            self.performance_monitor.update_resource_usage(
                memory.used / (1024 * 1024),  # MB
                cpu_percent
            )
            
            # Determine status based on thresholds
            issues = []
            warnings = []
            
            if cpu_percent >= self.thresholds['cpu_critical']:
                issues.append(f"Critical CPU usage: {cpu_percent:.1f}%")
            elif cpu_percent >= self.thresholds['cpu_warning']:
                warnings.append(f"High CPU usage: {cpu_percent:.1f}%")
            
            memory_percent = memory.percent
            if memory_percent >= self.thresholds['memory_critical']:
                issues.append(f"Critical memory usage: {memory_percent:.1f}%")
            elif memory_percent >= self.thresholds['memory_warning']:
                warnings.append(f"High memory usage: {memory_percent:.1f}%")
            
            disk_percent = (disk.used / disk.total) * 100
            if disk_percent >= self.thresholds['disk_critical']:
                issues.append(f"Critical disk usage: {disk_percent:.1f}%")
            elif disk_percent >= self.thresholds['disk_warning']:
                warnings.append(f"High disk usage: {disk_percent:.1f}%")
            
            if issues:
                status = HealthStatus.UNHEALTHY
                message = "; ".join(issues)
            elif warnings:
                status = HealthStatus.DEGRADED
                message = "; ".join(warnings)
            else:
                status = HealthStatus.HEALTHY
                message = "System resources normal"
            
            response_time = (time.time() - start_time) * 1000
            
            self.component_health['system_resources'] = ComponentHealth(
                name='system_resources',
                status=status,
                message=message,
                response_time_ms=response_time,
                details={
                    'cpu_percent': cpu_percent,
                    'memory_percent': memory_percent,
                    'memory_used_mb': memory.used / (1024 * 1024),
                    'memory_total_mb': memory.total / (1024 * 1024),
                    'disk_percent': disk_percent,
                    'disk_used_gb': disk.used / (1024 * 1024 * 1024),
                    'disk_total_gb': disk.total / (1024 * 1024 * 1024)
                },
                error_count=len(issues),
                warning_count=len(warnings)
            )
            
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            self.component_health['system_resources'] = ComponentHealth(
                name='system_resources',
                status=HealthStatus.UNKNOWN,
                message=f"System resources check failed: {str(e)}",
                response_time_ms=response_time,
                error_count=1
            )
    
    async def _update_system_metrics(self):
        """Update system-wide metrics."""
        try:
            # Update performance monitor with current resource usage
            # This is already done in _check_system_resources
            pass
            
        except Exception as e:
            logger.error("Error updating system metrics", error=str(e))
    
    async def _check_alerts(self):
        """Check for alert conditions and manage alerts."""
        
        # Check component health for alert conditions
        for component_name, health in self.component_health.items():
            await self._check_component_alerts(component_name, health)
        
        # Check performance metrics for alert conditions
        await self._check_performance_alerts()
        
        # Clean up resolved alerts
        await self._cleanup_resolved_alerts()
    
    async def _check_component_alerts(self, component_name: str, health: ComponentHealth):
        """Check for alerts based on component health."""
        
        alert_id = f"component_{component_name}_health"
        
        if health.status == HealthStatus.UNHEALTHY:
            if alert_id not in self.active_alerts:
                alert = HealthAlert(
                    id=alert_id,
                    severity=AlertSeverity.CRITICAL,
                    title=f"{component_name.replace('_', ' ').title()} Unhealthy",
                    message=health.message,
                    component=component_name,
                    metadata={
                        'component_status': health.status.value,
                        'error_count': health.error_count,
                        'response_time_ms': health.response_time_ms
                    }
                )
                await self._trigger_alert(alert)
        
        elif health.status == HealthStatus.DEGRADED:
            if alert_id not in self.active_alerts:
                alert = HealthAlert(
                    id=alert_id,
                    severity=AlertSeverity.WARNING,
                    title=f"{component_name.replace('_', ' ').title()} Degraded",
                    message=health.message,
                    component=component_name,
                    metadata={
                        'component_status': health.status.value,
                        'warning_count': health.warning_count,
                        'response_time_ms': health.response_time_ms
                    }
                )
                await self._trigger_alert(alert)
        
        else:
            # Component is healthy, resolve any existing alerts
            if alert_id in self.active_alerts:
                await self._resolve_alert(alert_id)
    
    async def _check_performance_alerts(self):
        """Check performance metrics for alert conditions."""
        
        performance_summary = self.performance_monitor.get_performance_summary()
        
        # Check success rate
        success_rate = performance_summary['request_metrics']['success_rate_percent']
        alert_id = "performance_success_rate"
        
        if success_rate < self.thresholds['error_rate_critical']:
            if alert_id not in self.active_alerts:
                alert = HealthAlert(
                    id=alert_id,
                    severity=AlertSeverity.CRITICAL,
                    title="Critical Success Rate",
                    message=f"Request success rate is critically low: {success_rate:.1f}%",
                    component="performance",
                    metadata={'success_rate': success_rate}
                )
                await self._trigger_alert(alert)
        elif success_rate < (100 - self.thresholds['error_rate_warning']):
            if alert_id not in self.active_alerts:
                alert = HealthAlert(
                    id=alert_id,
                    severity=AlertSeverity.WARNING,
                    title="Low Success Rate",
                    message=f"Request success rate is low: {success_rate:.1f}%",
                    component="performance",
                    metadata={'success_rate': success_rate}
                )
                await self._trigger_alert(alert)
        else:
            if alert_id in self.active_alerts:
                await self._resolve_alert(alert_id)
        
        # Check MCP latency
        mcp_latency = performance_summary['mcp_metrics']['average_latency_ms']
        alert_id = "performance_mcp_latency"
        
        if mcp_latency > self.thresholds['response_time_critical']:
            if alert_id not in self.active_alerts:
                alert = HealthAlert(
                    id=alert_id,
                    severity=AlertSeverity.CRITICAL,
                    title="Critical MCP Latency",
                    message=f"MCP response time is critically high: {mcp_latency:.1f}ms",
                    component="performance",
                    metadata={'latency_ms': mcp_latency}
                )
                await self._trigger_alert(alert)
        elif mcp_latency > self.thresholds['response_time_warning']:
            if alert_id not in self.active_alerts:
                alert = HealthAlert(
                    id=alert_id,
                    severity=AlertSeverity.WARNING,
                    title="High MCP Latency",
                    message=f"MCP response time is high: {mcp_latency:.1f}ms",
                    component="performance",
                    metadata={'latency_ms': mcp_latency}
                )
                await self._trigger_alert(alert)
        else:
            if alert_id in self.active_alerts:
                await self._resolve_alert(alert_id)
    
    async def _trigger_alert(self, alert: HealthAlert):
        """Trigger a new alert."""
        
        self.active_alerts[alert.id] = alert
        self.alert_history.append(alert)
        
        # Trim alert history
        if len(self.alert_history) > self.max_alert_history:
            self.alert_history = self.alert_history[-self.max_alert_history:]
        
        logger.warning("Health alert triggered", 
                      alert_id=alert.id,
                      severity=alert.severity.value,
                      title=alert.title,
                      component=alert.component)
        
        # Notify callbacks
        await self._notify_alert_callbacks(alert)
    
    async def _resolve_alert(self, alert_id: str):
        """Resolve an active alert."""
        
        if alert_id in self.active_alerts:
            alert = self.active_alerts[alert_id]
            alert.resolved = True
            alert.resolved_at = datetime.utcnow()
            
            del self.active_alerts[alert_id]
            
            logger.info("Health alert resolved", 
                       alert_id=alert_id,
                       title=alert.title,
                       component=alert.component)
    
    async def _cleanup_resolved_alerts(self):
        """Clean up old resolved alerts from history."""
        
        cutoff_time = datetime.utcnow() - timedelta(hours=24)
        
        self.alert_history = [
            alert for alert in self.alert_history
            if not alert.resolved or alert.resolved_at > cutoff_time
        ]
    
    async def _notify_alert_callbacks(self, alert: HealthAlert):
        """Notify alert callbacks."""
        
        for callback in self.alert_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(alert)
                else:
                    callback(alert)
            except Exception as e:
                logger.error("Error in alert callback", error=str(e))
    
    async def _on_mcp_health_change(self, server_name: str, server_health: MCPServerHealth):
        """Handle MCP health status changes."""
        
        logger.info("MCP server health changed", 
                   server=server_name,
                   status=server_health.overall_status.value,
                   consecutive_failures=server_health.consecutive_failures)
        
        # This will be handled by the main health check loop
        # which aggregates MCP server health
    
    async def _on_mcp_alert(self, server_name: str, alert_check):
        """Handle MCP alerts."""
        
        alert_id = f"mcp_{server_name}_{alert_check.name}"
        
        if alert_check.status == MCPHealthStatus.UNHEALTHY:
            if alert_id not in self.active_alerts:
                alert = HealthAlert(
                    id=alert_id,
                    severity=AlertSeverity.CRITICAL,
                    title=f"MCP Server {server_name} Issue",
                    message=alert_check.message,
                    component="mcp_connectivity",
                    metadata={
                        'server_name': server_name,
                        'check_name': alert_check.name,
                        'response_time_ms': alert_check.response_time_ms
                    }
                )
                await self._trigger_alert(alert)
    
    def add_alert_callback(self, callback: Callable[[HealthAlert], None]):
        """Add alert callback."""
        self.alert_callbacks.append(callback)
    
    def get_system_health(self) -> SystemHealth:
        """Get comprehensive system health status."""
        
        # Determine overall status
        component_statuses = [health.status for health in self.component_health.values()]
        
        if any(status == HealthStatus.UNHEALTHY for status in component_statuses):
            overall_status = HealthStatus.UNHEALTHY
        elif any(status == HealthStatus.DEGRADED for status in component_statuses):
            overall_status = HealthStatus.DEGRADED
        elif any(status == HealthStatus.UNKNOWN for status in component_statuses):
            overall_status = HealthStatus.UNKNOWN
        else:
            overall_status = HealthStatus.HEALTHY
        
        uptime_seconds = (datetime.utcnow() - self.startup_time).total_seconds()
        
        return SystemHealth(
            overall_status=overall_status,
            components=self.component_health.copy(),
            alerts=list(self.active_alerts.values()),
            uptime_seconds=uptime_seconds,
            metadata={
                'monitoring_enabled': self.is_monitoring,
                'check_interval': self.check_interval,
                'total_components': len(self.component_health),
                'active_alerts': len(self.active_alerts),
                'startup_time': self.startup_time.isoformat()
            }
        )
    
    def get_component_health(self, component_name: str) -> Optional[ComponentHealth]:
        """Get health status for a specific component."""
        return self.component_health.get(component_name)
    
    def get_active_alerts(self) -> List[HealthAlert]:
        """Get all active alerts."""
        return list(self.active_alerts.values())
    
    def get_alert_history(self, limit: int = 100) -> List[HealthAlert]:
        """Get alert history."""
        return self.alert_history[-limit:]
    
    def set_threshold(self, threshold_name: str, value: float):
        """Set a health threshold."""
        if threshold_name in self.thresholds:
            self.thresholds[threshold_name] = value
            logger.info("Health threshold updated", 
                       threshold=threshold_name, value=value)
        else:
            logger.warning("Unknown threshold", threshold=threshold_name)
    
    async def force_health_check(self):
        """Force an immediate health check."""
        logger.info("Forcing comprehensive health check")
        await self._perform_health_checks()
        return self.get_system_health()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert health monitor state to dictionary."""
        
        system_health = self.get_system_health()
        
        return {
            'overall_status': system_health.overall_status.value,
            'uptime_seconds': system_health.uptime_seconds,
            'last_updated': system_health.last_updated.isoformat(),
            'monitoring_enabled': self.is_monitoring,
            'components': {
                name: {
                    'status': health.status.value,
                    'message': health.message,
                    'last_check': health.last_check.isoformat(),
                    'response_time_ms': health.response_time_ms,
                    'error_count': health.error_count,
                    'warning_count': health.warning_count
                }
                for name, health in system_health.components.items()
            },
            'active_alerts': [
                {
                    'id': alert.id,
                    'severity': alert.severity.value,
                    'title': alert.title,
                    'message': alert.message,
                    'component': alert.component,
                    'timestamp': alert.timestamp.isoformat()
                }
                for alert in system_health.alerts
            ],
            'thresholds': self.thresholds,
            'metadata': system_health.metadata
        }