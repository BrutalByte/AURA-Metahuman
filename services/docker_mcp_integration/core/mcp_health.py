"""MCP Server health monitoring and validation system."""

import asyncio
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from enum import Enum
import structlog

from .mcp_discovery import MCPServerDiscovery, MCPServerInfo, DockerMCPServerInfo

logger = structlog.get_logger(__name__)


class MCPHealthStatus(Enum):
    """MCP server health status."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class MCPHealthCheck:
    """Individual health check result."""
    name: str
    status: MCPHealthStatus
    message: str
    response_time_ms: Optional[float] = None
    timestamp: Optional[datetime] = None
    details: Optional[Dict[str, Any]] = None


@dataclass
class MCPServerHealth:
    """Complete health information for an MCP server."""
    server_name: str
    overall_status: MCPHealthStatus
    last_check: datetime
    uptime_seconds: Optional[float] = None
    checks: List[MCPHealthCheck] = None
    error_count: int = 0
    warning_count: int = 0
    consecutive_failures: int = 0
    last_success: Optional[datetime] = None
    availability_percentage: float = 0.0


class MCPHealthMonitor:
    """Monitors MCP server health and provides alerts."""
    
    def __init__(self, discovery: MCPServerDiscovery):
        self.discovery = discovery
        
        # Health tracking
        self.server_health: Dict[str, MCPServerHealth] = {}
        self.health_history: Dict[str, List[MCPHealthCheck]] = {}
        self.max_history_size = 100
        
        # Monitoring configuration
        self.check_interval = 30  # seconds
        self.failure_threshold = 3  # consecutive failures before marking unhealthy
        self.degraded_threshold = 2  # consecutive failures before marking degraded
        self.response_time_threshold = 5000  # ms - above this is considered slow
        
        # Monitoring state
        self.is_monitoring = False
        self.monitoring_task: Optional[asyncio.Task] = None
        
        # Callbacks
        self.health_callbacks: List[Callable[[str, MCPServerHealth], None]] = []
        self.alert_callbacks: List[Callable[[str, MCPHealthCheck], None]] = []
    
    async def start_monitoring(self):
        """Start continuous health monitoring."""
        if self.is_monitoring:
            logger.warning("MCP health monitoring already running")
            return
        
        logger.info("Starting MCP health monitoring", interval=self.check_interval)
        
        # Initialize health tracking for discovered servers
        await self._initialize_health_tracking()
        
        # Start monitoring loop
        self.is_monitoring = True
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
        
        logger.info("MCP health monitoring started")
    
    async def stop_monitoring(self):
        """Stop health monitoring."""
        if not self.is_monitoring:
            return
        
        logger.info("Stopping MCP health monitoring")
        
        self.is_monitoring = False
        
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        
        logger.info("MCP health monitoring stopped")
    
    async def _initialize_health_tracking(self):
        """Initialize health tracking for all discovered servers."""
        servers = self.discovery.get_all_servers()
        
        for server_name, server_info in servers.items():
            if server_name not in self.server_health:
                self.server_health[server_name] = MCPServerHealth(
                    server_name=server_name,
                    overall_status=MCPHealthStatus.UNKNOWN,
                    last_check=datetime.utcnow(),
                    checks=[]
                )
                self.health_history[server_name] = []
        
        logger.info("Health tracking initialized", server_count=len(self.server_health))
    
    async def _monitoring_loop(self):
        """Main health monitoring loop."""
        try:
            while self.is_monitoring:
                try:
                    await self._perform_health_checks()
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
        """Perform health checks on all servers."""
        servers = self.discovery.get_all_servers()
        
        # Run health checks concurrently
        tasks = []
        for server_name in servers:
            tasks.append(self._check_server_health(server_name))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        for i, result in enumerate(results):
            server_name = list(servers.keys())[i]
            
            if isinstance(result, Exception):
                logger.error("Health check failed", 
                           server=server_name, error=str(result))
                await self._record_health_check_error(server_name, str(result))
            elif result:
                await self._process_health_check_result(server_name, result)
    
    async def _check_server_health(self, server_name: str) -> List[MCPHealthCheck]:
        """Perform comprehensive health check on a server."""
        checks = []
        
        try:
            # Basic connectivity check
            connectivity_check = await self._check_connectivity(server_name)
            checks.append(connectivity_check)
            
            # Response time check
            response_time_check = await self._check_response_time(server_name)
            checks.append(response_time_check)
            
            # Capability check
            capability_check = await self._check_capabilities(server_name)
            checks.append(capability_check)
            
            # Docker-specific checks if this is the Docker MCP server
            docker_server = self.discovery.get_docker_mcp_server()
            if docker_server and docker_server.name == server_name:
                docker_checks = await self._check_docker_functionality(server_name)
                checks.extend(docker_checks)
        
        except Exception as e:
            logger.error("Error performing health checks", 
                        server=server_name, error=str(e))
            checks.append(MCPHealthCheck(
                name="health_check_error",
                status=MCPHealthStatus.UNHEALTHY,
                message=f"Health check failed: {str(e)}",
                timestamp=datetime.utcnow()
            ))
        
        return checks
    
    async def _check_connectivity(self, server_name: str) -> MCPHealthCheck:
        """Check basic server connectivity."""
        start_time = asyncio.get_event_loop().time()
        
        try:
            health_info = await self.discovery.get_mcp_server_health(server_name)
            response_time = (asyncio.get_event_loop().time() - start_time) * 1000
            
            if health_info.get("available", False):
                return MCPHealthCheck(
                    name="connectivity",
                    status=MCPHealthStatus.HEALTHY,
                    message="Server is reachable",
                    response_time_ms=response_time,
                    timestamp=datetime.utcnow(),
                    details=health_info
                )
            else:
                return MCPHealthCheck(
                    name="connectivity",
                    status=MCPHealthStatus.UNHEALTHY,
                    message=f"Server unreachable: {health_info.get('error', 'Unknown error')}",
                    response_time_ms=response_time,
                    timestamp=datetime.utcnow()
                )
        
        except Exception as e:
            response_time = (asyncio.get_event_loop().time() - start_time) * 1000
            return MCPHealthCheck(
                name="connectivity",
                status=MCPHealthStatus.UNHEALTHY,
                message=f"Connectivity check failed: {str(e)}",
                response_time_ms=response_time,
                timestamp=datetime.utcnow()
            )
    
    async def _check_response_time(self, server_name: str) -> MCPHealthCheck:
        """Check server response time."""
        try:
            health_info = await self.discovery.get_mcp_server_health(server_name)
            response_time = health_info.get("response_time_ms", 0)
            
            if response_time < self.response_time_threshold:
                status = MCPHealthStatus.HEALTHY
                message = f"Response time OK: {response_time:.1f}ms"
            else:
                status = MCPHealthStatus.DEGRADED
                message = f"Slow response time: {response_time:.1f}ms"
            
            return MCPHealthCheck(
                name="response_time",
                status=status,
                message=message,
                response_time_ms=response_time,
                timestamp=datetime.utcnow()
            )
        
        except Exception as e:
            return MCPHealthCheck(
                name="response_time",
                status=MCPHealthStatus.UNKNOWN,
                message=f"Response time check failed: {str(e)}",
                timestamp=datetime.utcnow()
            )
    
    async def _check_capabilities(self, server_name: str) -> MCPHealthCheck:
        """Check server capabilities."""
        try:
            servers = self.discovery.get_all_servers()
            server_info = servers.get(server_name)
            
            if not server_info:
                return MCPHealthCheck(
                    name="capabilities",
                    status=MCPHealthStatus.UNKNOWN,
                    message="Server info not available",
                    timestamp=datetime.utcnow()
                )
            
            if server_info.capabilities:
                return MCPHealthCheck(
                    name="capabilities",
                    status=MCPHealthStatus.HEALTHY,
                    message=f"Capabilities available: {[cap.value for cap in server_info.capabilities]}",
                    timestamp=datetime.utcnow(),
                    details={"capabilities": [cap.value for cap in server_info.capabilities]}
                )
            else:
                return MCPHealthCheck(
                    name="capabilities",
                    status=MCPHealthStatus.DEGRADED,
                    message="No capabilities reported",
                    timestamp=datetime.utcnow()
                )
        
        except Exception as e:
            return MCPHealthCheck(
                name="capabilities",
                status=MCPHealthStatus.UNKNOWN,
                message=f"Capability check failed: {str(e)}",
                timestamp=datetime.utcnow()
            )
    
    async def _check_docker_functionality(self, server_name: str) -> List[MCPHealthCheck]:
        """Check Docker-specific functionality."""
        checks = []
        
        try:
            docker_info = self.discovery.get_docker_mcp_capabilities()
            
            if not docker_info:
                checks.append(MCPHealthCheck(
                    name="docker_capabilities",
                    status=MCPHealthStatus.UNKNOWN,
                    message="Docker capabilities not available",
                    timestamp=datetime.utcnow()
                ))
                return checks
            
            # Check container support
            if docker_info.supports_containers:
                checks.append(MCPHealthCheck(
                    name="docker_containers",
                    status=MCPHealthStatus.HEALTHY,
                    message="Container operations supported",
                    timestamp=datetime.utcnow()
                ))
            else:
                checks.append(MCPHealthCheck(
                    name="docker_containers",
                    status=MCPHealthStatus.DEGRADED,
                    message="Container operations not supported",
                    timestamp=datetime.utcnow()
                ))
            
            # Check available tools
            if docker_info.available_tools:
                checks.append(MCPHealthCheck(
                    name="docker_tools",
                    status=MCPHealthStatus.HEALTHY,
                    message=f"Docker tools available: {len(docker_info.available_tools)}",
                    timestamp=datetime.utcnow(),
                    details={"tools": docker_info.available_tools}
                ))
            else:
                checks.append(MCPHealthCheck(
                    name="docker_tools",
                    status=MCPHealthStatus.DEGRADED,
                    message="No Docker tools available",
                    timestamp=datetime.utcnow()
                ))
            
            # Check Docker version
            if docker_info.docker_version:
                checks.append(MCPHealthCheck(
                    name="docker_version",
                    status=MCPHealthStatus.HEALTHY,
                    message=f"Docker version: {docker_info.docker_version}",
                    timestamp=datetime.utcnow(),
                    details={"version": docker_info.docker_version}
                ))
        
        except Exception as e:
            checks.append(MCPHealthCheck(
                name="docker_functionality",
                status=MCPHealthStatus.UNKNOWN,
                message=f"Docker functionality check failed: {str(e)}",
                timestamp=datetime.utcnow()
            ))
        
        return checks
    
    async def _process_health_check_result(self, server_name: str, checks: List[MCPHealthCheck]):
        """Process health check results and update server health."""
        
        if server_name not in self.server_health:
            self.server_health[server_name] = MCPServerHealth(
                server_name=server_name,
                overall_status=MCPHealthStatus.UNKNOWN,
                last_check=datetime.utcnow(),
                checks=[]
            )
        
        server_health = self.server_health[server_name]
        
        # Update checks
        server_health.checks = checks
        server_health.last_check = datetime.utcnow()
        
        # Calculate overall status
        healthy_checks = sum(1 for check in checks if check.status == MCPHealthStatus.HEALTHY)
        degraded_checks = sum(1 for check in checks if check.status == MCPHealthStatus.DEGRADED)
        unhealthy_checks = sum(1 for check in checks if check.status == MCPHealthStatus.UNHEALTHY)
        
        server_health.error_count = unhealthy_checks
        server_health.warning_count = degraded_checks
        
        # Determine overall status
        if unhealthy_checks > 0:
            new_status = MCPHealthStatus.UNHEALTHY
            server_health.consecutive_failures += 1
        elif degraded_checks > 0:
            new_status = MCPHealthStatus.DEGRADED
            server_health.consecutive_failures = 0
            server_health.last_success = datetime.utcnow()
        else:
            new_status = MCPHealthStatus.HEALTHY
            server_health.consecutive_failures = 0
            server_health.last_success = datetime.utcnow()
        
        # Update overall status
        previous_status = server_health.overall_status
        server_health.overall_status = new_status
        
        # Calculate availability percentage
        await self._update_availability_percentage(server_name)
        
        # Add to history
        if server_name not in self.health_history:
            self.health_history[server_name] = []
        
        for check in checks:
            self.health_history[server_name].append(check)
        
        # Trim history
        if len(self.health_history[server_name]) > self.max_history_size:
            self.health_history[server_name] = self.health_history[server_name][-self.max_history_size:]
        
        # Notify callbacks if status changed
        if previous_status != new_status:
            logger.info("MCP server health status changed", 
                       server=server_name,
                       previous=previous_status.value,
                       current=new_status.value)
            
            await self._notify_health_callbacks(server_name, server_health)
        
        # Check for alerts
        await self._check_alerts(server_name, checks)
    
    async def _record_health_check_error(self, server_name: str, error_message: str):
        """Record a health check error."""
        
        error_check = MCPHealthCheck(
            name="health_check",
            status=MCPHealthStatus.UNHEALTHY,
            message=f"Health check error: {error_message}",
            timestamp=datetime.utcnow()
        )
        
        await self._process_health_check_result(server_name, [error_check])
    
    async def _update_availability_percentage(self, server_name: str):
        """Update availability percentage based on recent history."""
        
        if server_name not in self.health_history:
            return
        
        history = self.health_history[server_name]
        
        # Look at last 24 hours or last 50 checks, whichever is smaller
        cutoff_time = datetime.utcnow() - timedelta(hours=24)
        recent_checks = [
            check for check in history[-50:] 
            if check.timestamp and check.timestamp > cutoff_time
        ]
        
        if not recent_checks:
            return
        
        # Count successful checks (healthy or degraded)
        successful_checks = sum(
            1 for check in recent_checks 
            if check.status in [MCPHealthStatus.HEALTHY, MCPHealthStatus.DEGRADED]
        )
        
        availability = (successful_checks / len(recent_checks)) * 100
        self.server_health[server_name].availability_percentage = availability
    
    async def _check_alerts(self, server_name: str, checks: List[MCPHealthCheck]):
        """Check if any alerts should be triggered."""
        
        server_health = self.server_health[server_name]
        
        # Alert on consecutive failures
        if server_health.consecutive_failures >= self.failure_threshold:
            alert_check = MCPHealthCheck(
                name="consecutive_failures",
                status=MCPHealthStatus.UNHEALTHY,
                message=f"Server has {server_health.consecutive_failures} consecutive failures",
                timestamp=datetime.utcnow(),
                details={"consecutive_failures": server_health.consecutive_failures}
            )
            
            await self._notify_alert_callbacks(server_name, alert_check)
        
        # Alert on slow response times
        for check in checks:
            if (check.name == "response_time" and 
                check.response_time_ms and 
                check.response_time_ms > self.response_time_threshold):
                
                await self._notify_alert_callbacks(server_name, check)
    
    async def _notify_health_callbacks(self, server_name: str, server_health: MCPServerHealth):
        """Notify health change callbacks."""
        
        for callback in self.health_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(server_name, server_health)
                else:
                    callback(server_name, server_health)
            except Exception as e:
                logger.error("Error in health callback", error=str(e))
    
    async def _notify_alert_callbacks(self, server_name: str, alert_check: MCPHealthCheck):
        """Notify alert callbacks."""
        
        for callback in self.alert_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(server_name, alert_check)
                else:
                    callback(server_name, alert_check)
            except Exception as e:
                logger.error("Error in alert callback", error=str(e))
    
    def add_health_callback(self, callback: Callable[[str, MCPServerHealth], None]):
        """Add health change callback."""
        self.health_callbacks.append(callback)
    
    def add_alert_callback(self, callback: Callable[[str, MCPHealthCheck], None]):
        """Add alert callback."""
        self.alert_callbacks.append(callback)
    
    def get_server_health(self, server_name: str) -> Optional[MCPServerHealth]:
        """Get health information for a specific server."""
        return self.server_health.get(server_name)
    
    def get_all_server_health(self) -> Dict[str, MCPServerHealth]:
        """Get health information for all servers."""
        return self.server_health
    
    def get_health_history(self, server_name: str, limit: int = 50) -> List[MCPHealthCheck]:
        """Get health check history for a server."""
        if server_name not in self.health_history:
            return []
        
        return self.health_history[server_name][-limit:]
    
    async def force_health_check(self, server_name: str) -> List[MCPHealthCheck]:
        """Force an immediate health check for a server."""
        
        logger.info("Forcing health check", server=server_name)
        
        checks = await self._check_server_health(server_name)
        await self._process_health_check_result(server_name, checks)
        
        return checks
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert health monitor state to dictionary."""
        
        return {
            "is_monitoring": self.is_monitoring,
            "check_interval": self.check_interval,
            "server_count": len(self.server_health),
            "servers": {
                name: {
                    "overall_status": health.overall_status.value,
                    "last_check": health.last_check.isoformat(),
                    "consecutive_failures": health.consecutive_failures,
                    "availability_percentage": health.availability_percentage,
                    "error_count": health.error_count,
                    "warning_count": health.warning_count
                }
                for name, health in self.server_health.items()
            }
        }