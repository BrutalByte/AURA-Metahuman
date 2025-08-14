"""MCP integration manager combining discovery, health monitoring, and validation."""

import asyncio
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from datetime import datetime
import structlog

from .mcp_discovery import MCPServerDiscovery, MCPServerInfo, DockerMCPServerInfo
from .mcp_health import MCPHealthMonitor, MCPServerHealth, MCPHealthStatus, MCPHealthCheck

logger = structlog.get_logger(__name__)


@dataclass
class MCPIntegrationStatus:
    """Complete MCP integration status."""
    docker_mcp_available: bool
    docker_mcp_server: Optional[MCPServerInfo]
    docker_mcp_capabilities: Optional[DockerMCPServerInfo]
    docker_mcp_health: Optional[MCPServerHealth]
    all_servers: Dict[str, MCPServerInfo]
    server_health: Dict[str, MCPServerHealth]
    discovery_completed: bool
    monitoring_active: bool
    last_discovery: Optional[datetime]
    last_health_check: Optional[datetime]
    integration_errors: List[str]
    recommendations: List[str]


class MCPIntegrationManager:
    """Manages complete MCP integration including discovery, health monitoring, and validation."""
    
    def __init__(self):
        self.discovery = MCPServerDiscovery()
        self.health_monitor: Optional[MCPHealthMonitor] = None
        
        # Integration state
        self.is_initialized = False
        self.docker_mcp_validated = False
        self.last_status: Optional[MCPIntegrationStatus] = None
        
        # Configuration
        self.auto_discovery_interval = 300  # 5 minutes
        self.validation_retry_attempts = 3
        self.validation_retry_delay = 10  # seconds
        
        # Monitoring
        self.auto_discovery_task: Optional[asyncio.Task] = None
        self.is_auto_discovering = False
        
        # Callbacks
        self.status_callbacks: List[Callable[[MCPIntegrationStatus], None]] = []
        self.docker_mcp_callbacks: List[Callable[[bool, str], None]] = []
    
    async def initialize(self) -> MCPIntegrationStatus:
        """
        Initialize MCP integration with discovery and health monitoring.
        
        Returns:
            Complete integration status
        """
        logger.info("Initializing MCP integration manager")
        
        try:
            # Discover MCP servers
            logger.info("Starting MCP server discovery")
            discovered_servers = await self.discovery.discover_mcp_servers()
            
            # Validate Docker MCP server if found
            docker_mcp_server = self.discovery.get_docker_mcp_server()
            docker_mcp_validated = False
            validation_error = ""
            
            if docker_mcp_server:
                logger.info("Validating Docker MCP server", 
                           server=docker_mcp_server.name,
                           endpoint=docker_mcp_server.endpoint_url)
                
                for attempt in range(self.validation_retry_attempts):
                    try:
                        is_valid, error_msg = await self.discovery.validate_docker_mcp_server()
                        if is_valid:
                            docker_mcp_validated = True
                            self.docker_mcp_validated = True
                            logger.info("Docker MCP server validation successful")
                            break
                        else:
                            validation_error = error_msg
                            logger.warning("Docker MCP server validation failed", 
                                         attempt=attempt + 1,
                                         error=error_msg)
                            
                            if attempt < self.validation_retry_attempts - 1:
                                await asyncio.sleep(self.validation_retry_delay)
                    
                    except Exception as e:
                        validation_error = str(e)
                        logger.error("Docker MCP server validation error", 
                                   attempt=attempt + 1,
                                   error=str(e))
                        
                        if attempt < self.validation_retry_attempts - 1:
                            await asyncio.sleep(self.validation_retry_delay)
            
            # Initialize health monitoring
            self.health_monitor = MCPHealthMonitor(self.discovery)
            
            # Set up health monitoring callbacks
            self.health_monitor.add_health_callback(self._on_health_change)
            self.health_monitor.add_alert_callback(self._on_health_alert)
            
            # Start health monitoring
            await self.health_monitor.start_monitoring()
            
            # Generate initial status
            status = await self._generate_status()
            self.last_status = status
            self.is_initialized = True
            
            # Notify callbacks
            await self._notify_status_callbacks(status)
            
            # Notify Docker MCP callbacks
            await self._notify_docker_mcp_callbacks(docker_mcp_validated, validation_error)
            
            logger.info("MCP integration manager initialized successfully",
                       servers_discovered=len(discovered_servers),
                       docker_mcp_available=docker_mcp_validated,
                       monitoring_active=True)
            
            return status
            
        except Exception as e:
            logger.error("Failed to initialize MCP integration manager", error=str(e))
            
            # Return error status
            error_status = MCPIntegrationStatus(
                docker_mcp_available=False,
                docker_mcp_server=None,
                docker_mcp_capabilities=None,
                docker_mcp_health=None,
                all_servers={},
                server_health={},
                discovery_completed=False,
                monitoring_active=False,
                last_discovery=None,
                last_health_check=None,
                integration_errors=[str(e)],
                recommendations=["Check MCP server availability", "Verify network connectivity"]
            )
            
            self.last_status = error_status
            return error_status
    
    async def start_auto_discovery(self):
        """Start automatic periodic discovery of MCP servers."""
        if self.is_auto_discovering:
            logger.warning("Auto-discovery already running")
            return
        
        logger.info("Starting automatic MCP server discovery", 
                   interval=self.auto_discovery_interval)
        
        self.is_auto_discovering = True
        self.auto_discovery_task = asyncio.create_task(self._auto_discovery_loop())
    
    async def stop_auto_discovery(self):
        """Stop automatic discovery."""
        if not self.is_auto_discovering:
            return
        
        logger.info("Stopping automatic MCP server discovery")
        
        self.is_auto_discovering = False
        
        if self.auto_discovery_task:
            self.auto_discovery_task.cancel()
            try:
                await self.auto_discovery_task
            except asyncio.CancelledError:
                pass
    
    async def shutdown(self):
        """Shutdown MCP integration manager."""
        logger.info("Shutting down MCP integration manager")
        
        # Stop auto-discovery
        await self.stop_auto_discovery()
        
        # Stop health monitoring
        if self.health_monitor:
            await self.health_monitor.stop_monitoring()
        
        self.is_initialized = False
        logger.info("MCP integration manager shutdown complete")
    
    async def _auto_discovery_loop(self):
        """Automatic discovery loop."""
        try:
            while self.is_auto_discovering:
                try:
                    logger.debug("Running automatic MCP server discovery")
                    
                    # Re-discover servers
                    await self.discovery.discover_mcp_servers()
                    
                    # Update status
                    status = await self._generate_status()
                    self.last_status = status
                    
                    # Notify callbacks
                    await self._notify_status_callbacks(status)
                    
                    await asyncio.sleep(self.auto_discovery_interval)
                    
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error("Error in auto-discovery loop", error=str(e))
                    await asyncio.sleep(self.auto_discovery_interval)
                    
        except asyncio.CancelledError:
            logger.info("Auto-discovery loop cancelled")
        except Exception as e:
            logger.error("Auto-discovery loop failed", error=str(e))
    
    async def _generate_status(self) -> MCPIntegrationStatus:
        """Generate complete integration status."""
        
        # Get discovery information
        docker_mcp_server = self.discovery.get_docker_mcp_server()
        docker_mcp_capabilities = self.discovery.get_docker_mcp_capabilities()
        all_servers = self.discovery.get_all_servers()
        
        # Get health information
        server_health = {}
        docker_mcp_health = None
        last_health_check = None
        
        if self.health_monitor:
            server_health = self.health_monitor.get_all_server_health()
            
            if docker_mcp_server:
                docker_mcp_health = self.health_monitor.get_server_health(docker_mcp_server.name)
            
            # Find most recent health check
            for health in server_health.values():
                if not last_health_check or health.last_check > last_health_check:
                    last_health_check = health.last_check
        
        # Determine Docker MCP availability
        docker_mcp_available = (
            docker_mcp_server is not None and
            docker_mcp_server.is_available and
            self.docker_mcp_validated and
            (docker_mcp_health is None or docker_mcp_health.overall_status != MCPHealthStatus.UNHEALTHY)
        )
        
        # Generate integration errors and recommendations
        integration_errors = []
        recommendations = []
        
        if not docker_mcp_server:
            integration_errors.append("Docker MCP server not found")
            recommendations.extend([
                "Ensure Docker Desktop is running",
                "Check if MCP server is enabled in Docker Desktop",
                "Verify MCP server is listening on expected ports"
            ])
        elif not docker_mcp_server.is_available:
            integration_errors.append(f"Docker MCP server not available: {docker_mcp_server.error_message}")
            recommendations.extend([
                "Check Docker Desktop MCP server configuration",
                "Verify network connectivity to MCP server",
                "Check firewall settings"
            ])
        elif not self.docker_mcp_validated:
            integration_errors.append("Docker MCP server validation failed")
            recommendations.extend([
                "Check Docker MCP server functionality",
                "Verify MCP server supports required Docker operations",
                "Check MCP server logs for errors"
            ])
        
        if docker_mcp_health and docker_mcp_health.overall_status == MCPHealthStatus.UNHEALTHY:
            integration_errors.append("Docker MCP server is unhealthy")
            recommendations.append("Check Docker MCP server health and logs")
        
        # Check for servers with health issues
        unhealthy_servers = [
            name for name, health in server_health.items()
            if health.overall_status == MCPHealthStatus.UNHEALTHY
        ]
        
        if unhealthy_servers:
            integration_errors.append(f"Unhealthy MCP servers: {', '.join(unhealthy_servers)}")
            recommendations.append("Check unhealthy server logs and connectivity")
        
        return MCPIntegrationStatus(
            docker_mcp_available=docker_mcp_available,
            docker_mcp_server=docker_mcp_server,
            docker_mcp_capabilities=docker_mcp_capabilities,
            docker_mcp_health=docker_mcp_health,
            all_servers=all_servers,
            server_health=server_health,
            discovery_completed=True,
            monitoring_active=self.health_monitor is not None and self.health_monitor.is_monitoring,
            last_discovery=datetime.utcnow(),
            last_health_check=last_health_check,
            integration_errors=integration_errors,
            recommendations=recommendations
        )
    
    async def _on_health_change(self, server_name: str, server_health: MCPServerHealth):
        """Handle health status changes."""
        
        logger.info("MCP server health changed", 
                   server=server_name,
                   status=server_health.overall_status.value)
        
        # Update status and notify callbacks
        status = await self._generate_status()
        self.last_status = status
        await self._notify_status_callbacks(status)
        
        # If this is the Docker MCP server, notify Docker MCP callbacks
        docker_mcp_server = self.discovery.get_docker_mcp_server()
        if docker_mcp_server and docker_mcp_server.name == server_name:
            is_available = server_health.overall_status != MCPHealthStatus.UNHEALTHY
            error_msg = "Docker MCP server is unhealthy" if not is_available else ""
            await self._notify_docker_mcp_callbacks(is_available, error_msg)
    
    async def _on_health_alert(self, server_name: str, alert_check: MCPHealthCheck):
        """Handle health alerts."""
        
        logger.warning("MCP server health alert", 
                      server=server_name,
                      alert=alert_check.name,
                      message=alert_check.message)
        
        # Could implement additional alert handling here
        # (e.g., send notifications, trigger recovery actions)
    
    async def _notify_status_callbacks(self, status: MCPIntegrationStatus):
        """Notify status change callbacks."""
        
        for callback in self.status_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(status)
                else:
                    callback(status)
            except Exception as e:
                logger.error("Error in status callback", error=str(e))
    
    async def _notify_docker_mcp_callbacks(self, is_available: bool, error_message: str):
        """Notify Docker MCP status callbacks."""
        
        for callback in self.docker_mcp_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(is_available, error_message)
                else:
                    callback(is_available, error_message)
            except Exception as e:
                logger.error("Error in Docker MCP callback", error=str(e))
    
    async def get_status(self, force_refresh: bool = False) -> MCPIntegrationStatus:
        """
        Get current integration status.
        
        Args:
            force_refresh: Force refresh of status
            
        Returns:
            Current integration status
        """
        if force_refresh or not self.last_status:
            status = await self._generate_status()
            self.last_status = status
            return status
        
        return self.last_status
    
    async def rediscover_servers(self) -> Dict[str, MCPServerInfo]:
        """Force rediscovery of MCP servers."""
        
        logger.info("Forcing MCP server rediscovery")
        
        discovered_servers = await self.discovery.discover_mcp_servers()
        
        # Update status
        status = await self._generate_status()
        self.last_status = status
        await self._notify_status_callbacks(status)
        
        return discovered_servers
    
    async def validate_docker_mcp(self) -> Tuple[bool, str]:
        """Force validation of Docker MCP server."""
        
        logger.info("Forcing Docker MCP server validation")
        
        is_valid, error_msg = await self.discovery.validate_docker_mcp_server()
        self.docker_mcp_validated = is_valid
        
        # Update status
        status = await self._generate_status()
        self.last_status = status
        await self._notify_status_callbacks(status)
        await self._notify_docker_mcp_callbacks(is_valid, error_msg)
        
        return is_valid, error_msg
    
    async def force_health_check(self, server_name: Optional[str] = None) -> Dict[str, List[MCPHealthCheck]]:
        """
        Force health check for specific server or all servers.
        
        Args:
            server_name: Server to check (all if None)
            
        Returns:
            Health check results
        """
        if not self.health_monitor:
            return {}
        
        results = {}
        
        if server_name:
            checks = await self.health_monitor.force_health_check(server_name)
            results[server_name] = checks
        else:
            # Check all servers
            servers = self.discovery.get_all_servers()
            for name in servers:
                checks = await self.health_monitor.force_health_check(name)
                results[name] = checks
        
        # Update status
        status = await self._generate_status()
        self.last_status = status
        await self._notify_status_callbacks(status)
        
        return results
    
    def add_status_callback(self, callback: Callable[[MCPIntegrationStatus], None]):
        """Add status change callback."""
        self.status_callbacks.append(callback)
    
    def add_docker_mcp_callback(self, callback: Callable[[bool, str], None]):
        """Add Docker MCP status callback."""
        self.docker_mcp_callbacks.append(callback)
    
    def get_docker_mcp_server(self) -> Optional[MCPServerInfo]:
        """Get Docker MCP server info."""
        return self.discovery.get_docker_mcp_server()
    
    def get_docker_mcp_capabilities(self) -> Optional[DockerMCPServerInfo]:
        """Get Docker MCP capabilities."""
        return self.discovery.get_docker_mcp_capabilities()
    
    def get_server_health(self, server_name: str) -> Optional[MCPServerHealth]:
        """Get health info for specific server."""
        if not self.health_monitor:
            return None
        return self.health_monitor.get_server_health(server_name)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert integration manager state to dictionary."""
        
        return {
            "is_initialized": self.is_initialized,
            "docker_mcp_validated": self.docker_mcp_validated,
            "is_auto_discovering": self.is_auto_discovering,
            "auto_discovery_interval": self.auto_discovery_interval,
            "last_status": asdict(self.last_status) if self.last_status else None,
            "health_monitor": self.health_monitor.to_dict() if self.health_monitor else None
        }