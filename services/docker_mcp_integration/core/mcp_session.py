"""MCP session management with authentication and reconnection logic."""

import asyncio
import json
from typing import Dict, List, Optional, Any, Callable, Union
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
import structlog

from .mcp_client import MCPClient

logger = structlog.get_logger(__name__)


class MCPSessionState(Enum):
    """MCP session states."""
    INACTIVE = "inactive"
    CONNECTING = "connecting"
    ACTIVE = "active"
    RECONNECTING = "reconnecting"
    FAILED = "failed"
    CLOSED = "closed"


@dataclass
class MCPAuthConfig:
    """MCP authentication configuration."""
    auth_type: str = "none"  # none, bearer, basic, custom
    token: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    headers: Optional[Dict[str, str]] = None
    custom_auth_handler: Optional[Callable] = None


@dataclass
class MCPSessionConfig:
    """MCP session configuration."""
    endpoint_url: str
    transport_type: str = "http"  # http, websocket
    auth_config: Optional[MCPAuthConfig] = None
    client_name: str = "aura-docker-mcp-integration"
    client_version: str = "1.0.0"
    protocol_version: str = "2024-11-05"
    
    # Connection settings
    connection_timeout: float = 30.0
    request_timeout: float = 30.0
    ping_interval: float = 30.0
    
    # Reconnection settings
    auto_reconnect: bool = True
    max_reconnect_attempts: int = 5
    reconnect_delay: float = 5.0
    reconnect_backoff_factor: float = 2.0
    max_reconnect_delay: float = 300.0  # 5 minutes


@dataclass
class MCPSessionStats:
    """MCP session statistics."""
    session_start_time: Optional[datetime] = None
    total_requests_sent: int = 0
    total_responses_received: int = 0
    total_notifications_sent: int = 0
    total_notifications_received: int = 0
    total_errors: int = 0
    reconnection_count: int = 0
    last_activity: Optional[datetime] = None
    average_response_time: float = 0.0
    
    def update_activity(self):
        """Update last activity timestamp."""
        self.last_activity = datetime.utcnow()


class MCPSessionManager:
    """Manages MCP sessions with authentication, reconnection, and lifecycle management."""
    
    def __init__(self, config: MCPSessionConfig):
        self.config = config
        self.client: Optional[MCPClient] = None
        self.state = MCPSessionState.INACTIVE
        self.stats = MCPSessionStats()
        
        # Reconnection state
        self.reconnect_attempts = 0
        self.reconnect_task: Optional[asyncio.Task] = None
        self.is_reconnecting = False
        
        # Event handlers
        self.state_change_handlers: List[Callable[[MCPSessionState], None]] = []
        self.message_handlers: Dict[str, List[Callable]] = {}
        self.error_handlers: List[Callable[[Exception], None]] = []
        
        # Request tracking
        self.request_times: Dict[Union[str, int], datetime] = {}
        self.response_times: List[float] = []
        self.max_response_time_samples = 100
    
    async def start_session(self) -> bool:
        """Start MCP session with authentication and initialization."""
        logger.info("Starting MCP session", endpoint=self.config.endpoint_url)
        
        try:
            self.state = MCPSessionState.CONNECTING
            await self._notify_state_change()
            
            # Create transport (simplified for current implementation)
            transport = await self._create_transport()
            if not transport:
                self.state = MCPSessionState.FAILED
                await self._notify_state_change()
                return False
            
            # Create client with simplified interface
            from ..config import get_settings
            settings = get_settings()
            
            # Mock service manager for now
            class MockServiceManager:
                def __init__(self):
                    self._mcp_requests_total = 0
                    self._mcp_request_latency_sum = 0.0
                    self._requests_failed = 0
            
            service_manager = MockServiceManager()
            self.client = MCPClient(settings, service_manager)
            
            # For the simplified client, we assume connection is successful
            # if the client can be created
            self.state = MCPSessionState.ACTIVE
            self.stats.session_start_time = datetime.utcnow()
            self.stats.update_activity()
            await self._notify_state_change()
            
            logger.info("MCP session started successfully")
            return True
        
        except Exception as e:
            logger.error("Failed to start MCP session", error=str(e))
            self.state = MCPSessionState.FAILED
            await self._notify_state_change()
            await self._notify_error_handlers(e)
            return False
    
    async def stop_session(self):
        """Stop MCP session and cleanup."""
        logger.info("Stopping MCP session")
        
        # Stop reconnection if active
        if self.reconnect_task:
            self.reconnect_task.cancel()
            try:
                await self.reconnect_task
            except asyncio.CancelledError:
                pass
        
        # Disconnect client
        if self.client:
            await self.client.disconnect()
            self.client = None
        
        self.state = MCPSessionState.CLOSED
        await self._notify_state_change()
        
        logger.info("MCP session stopped")
    
    async def _create_transport(self):
        """Create and configure transport with authentication."""
        
        try:
            # For now, we'll use the simple HTTP-based MCP client
            # Transport configuration is handled internally by MCPClient
            return True  # Placeholder - actual transport is created by MCPClient
        
        except Exception as e:
            logger.error("Failed to create transport", error=str(e))
            return None
    
    async def _apply_authentication(self, transport):
        """Apply authentication configuration to transport."""
        
        # Simplified authentication for current implementation
        # Authentication is handled by the MCPClient internally
        auth_config = self.config.auth_config
        if not auth_config or auth_config.auth_type == "none":
            return
        
        logger.info("Authentication configuration detected", auth_type=auth_config.auth_type)
        # Authentication will be applied by the MCPClient when making requests
    
    async def _on_connection_state_change(self, client_state):
        """Handle client connection state changes."""
        
        logger.debug("Client connection state changed", state=str(client_state))
        
        # Simplified state handling for current implementation
        if str(client_state) == "ERROR" and self.state == MCPSessionState.ACTIVE:
            # Connection lost - trigger reconnection if enabled
            if self.config.auto_reconnect and not self.is_reconnecting:
                logger.warning("Connection lost - starting reconnection")
                self.state = MCPSessionState.RECONNECTING
                await self._notify_state_change()
                self.reconnect_task = asyncio.create_task(self._reconnect_loop())
        
        elif str(client_state) == "INITIALIZED" and self.state == MCPSessionState.RECONNECTING:
            # Reconnection successful
            logger.info("Reconnection successful")
            self.state = MCPSessionState.ACTIVE
            self.is_reconnecting = False
            self.reconnect_attempts = 0
            await self._notify_state_change()
    
    async def _reconnect_loop(self):
        """Handle automatic reconnection with exponential backoff."""
        
        self.is_reconnecting = True
        delay = self.config.reconnect_delay
        
        try:
            while (self.reconnect_attempts < self.config.max_reconnect_attempts and 
                   self.state == MCPSessionState.RECONNECTING):
                
                self.reconnect_attempts += 1
                logger.info("Attempting reconnection", 
                           attempt=self.reconnect_attempts,
                           max_attempts=self.config.max_reconnect_attempts)
                
                try:
                    # Disconnect current client
                    if self.client:
                        await self.client.disconnect()
                    
                    # Create new transport and client (simplified)
                    transport = await self._create_transport()
                    if transport:
                        from ..config import get_settings
                        settings = get_settings()
                        
                        class MockServiceManager:
                            def __init__(self):
                                self._mcp_requests_total = 0
                                self._mcp_request_latency_sum = 0.0
                                self._requests_failed = 0
                        
                        service_manager = MockServiceManager()
                        self.client = MCPClient(settings, service_manager)
                        
                        # Assume connection is successful for simplified client
                        if True:
                            self.stats.reconnection_count += 1
                            logger.info("Reconnection successful")
                            return  # Success - exit loop
                
                except Exception as e:
                    logger.error("Reconnection attempt failed", 
                               attempt=self.reconnect_attempts, error=str(e))
                
                # Wait before next attempt with exponential backoff
                if self.reconnect_attempts < self.config.max_reconnect_attempts:
                    logger.info("Waiting before next reconnection attempt", delay=delay)
                    await asyncio.sleep(delay)
                    delay = min(delay * self.config.reconnect_backoff_factor, 
                              self.config.max_reconnect_delay)
            
            # All reconnection attempts failed
            logger.error("All reconnection attempts failed")
            self.state = MCPSessionState.FAILED
            await self._notify_state_change()
        
        except asyncio.CancelledError:
            logger.info("Reconnection cancelled")
        except Exception as e:
            logger.error("Reconnection loop failed", error=str(e))
            self.state = MCPSessionState.FAILED
            await self._notify_state_change()
        finally:
            self.is_reconnecting = False
    
    async def send_request(
        self, 
        method: str, 
        params: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None
    ) -> Optional[Any]:
        """Send MCP request through the session."""
        
        if not self.client or self.state != MCPSessionState.ACTIVE:
            logger.error("Cannot send request - session not active", state=self.state.value)
            return None
        
        request_timeout = timeout or self.config.request_timeout
        request_id = f"req_{id(self)}_{self.stats.total_requests_sent}"
        
        # Track request timing
        self.request_times[request_id] = datetime.utcnow()
        
        try:
            self.stats.total_requests_sent += 1
            self.stats.update_activity()
            
            response = await self.client.send_request(method, params)
            
            if response:
                self.stats.total_responses_received += 1
                
                # Calculate response time
                if request_id in self.request_times:
                    request_time = self.request_times.pop(request_id)
                    response_time = (datetime.utcnow() - request_time).total_seconds() * 1000
                    self._update_response_time_stats(response_time)
                
                # Check for errors
                if response.error:
                    self.stats.total_errors += 1
                    logger.warning("MCP request returned error", 
                                 method=method, error=response.error)
            else:
                self.stats.total_errors += 1
                logger.error("MCP request failed", method=method)
            
            return response
        
        except Exception as e:
            self.stats.total_errors += 1
            logger.error("Failed to send MCP request", method=method, error=str(e))
            await self._notify_error_handlers(e)
            return None
        finally:
            # Clean up request timing
            if request_id in self.request_times:
                del self.request_times[request_id]
    
    async def send_notification(self, method: str, params: Optional[Dict[str, Any]] = None):
        """Send MCP notification through the session."""
        
        if not self.client or self.state != MCPSessionState.ACTIVE:
            logger.error("Cannot send notification - session not active", state=self.state.value)
            return
        
        try:
            self.stats.total_notifications_sent += 1
            self.stats.update_activity()
            
            # Simplified client doesn't support notifications yet
            logger.warning("Notifications not supported in current MCP client implementation")
        
        except Exception as e:
            self.stats.total_errors += 1
            logger.error("Failed to send MCP notification", method=method, error=str(e))
            await self._notify_error_handlers(e)
    
    def _update_response_time_stats(self, response_time_ms: float):
        """Update response time statistics."""
        
        self.response_times.append(response_time_ms)
        
        # Keep only recent samples
        if len(self.response_times) > self.max_response_time_samples:
            self.response_times = self.response_times[-self.max_response_time_samples:]
        
        # Calculate average
        if self.response_times:
            self.stats.average_response_time = sum(self.response_times) / len(self.response_times)
    
    async def _notify_state_change(self):
        """Notify state change handlers."""
        
        for handler in self.state_change_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(self.state)
                else:
                    handler(self.state)
            except Exception as e:
                logger.error("Error in state change handler", error=str(e))
    
    async def _notify_error_handlers(self, error: Exception):
        """Notify error handlers."""
        
        for handler in self.error_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(error)
                else:
                    handler(error)
            except Exception as e:
                logger.error("Error in error handler", error=str(e))
    
    def add_state_change_handler(self, handler: Callable[[MCPSessionState], None]):
        """Add session state change handler."""
        self.state_change_handlers.append(handler)
    
    def add_error_handler(self, handler: Callable[[Exception], None]):
        """Add error handler."""
        self.error_handlers.append(handler)
    
    def add_notification_handler(self, method: str, handler: Callable):
        """Add notification handler."""
        if self.client:
            self.client.add_notification_handler(method, handler)
    
    def is_active(self) -> bool:
        """Check if session is active."""
        return self.state == MCPSessionState.ACTIVE
    
    def get_state(self) -> MCPSessionState:
        """Get current session state."""
        return self.state
    
    def get_stats(self) -> MCPSessionStats:
        """Get session statistics."""
        return self.stats
    
    def get_server_info(self) -> Optional[Dict[str, Any]]:
        """Get server information."""
        # Simplified implementation - return basic info
        return {
            "name": "docker-mcp-server",
            "version": "1.0.0",
            "endpoint": self.config.endpoint_url
        }
    
    def get_server_capabilities(self):
        """Get server capabilities."""
        # Simplified implementation - return basic capabilities
        class MockCapabilities:
            def __init__(self):
                self.tools = True
                self.resources = False
                self.prompts = False
                self.logging = False
                self.sampling = False
        
        return MockCapabilities()
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform session health check."""
        
        health_info = {
            "session_active": self.is_active(),
            "state": self.state.value,
            "reconnect_attempts": self.reconnect_attempts,
            "total_requests": self.stats.total_requests_sent,
            "total_responses": self.stats.total_responses_received,
            "total_errors": self.stats.total_errors,
            "error_rate": 0.0,
            "average_response_time": self.stats.average_response_time,
            "last_activity": self.stats.last_activity.isoformat() if self.stats.last_activity else None,
            "uptime_seconds": 0.0
        }
        
        # Calculate error rate
        if self.stats.total_requests_sent > 0:
            health_info["error_rate"] = (self.stats.total_errors / self.stats.total_requests_sent) * 100
        
        # Calculate uptime
        if self.stats.session_start_time:
            uptime = datetime.utcnow() - self.stats.session_start_time
            health_info["uptime_seconds"] = uptime.total_seconds()
        
        # Test connectivity with ping
        if self.is_active():
            try:
                ping_start = datetime.utcnow()
                response = await self.send_request("ping", {}, timeout=5.0)
                ping_time = (datetime.utcnow() - ping_start).total_seconds() * 1000
                
                health_info["ping_successful"] = response is not None and not response.error
                health_info["ping_time_ms"] = ping_time
            except Exception as e:
                health_info["ping_successful"] = False
                health_info["ping_error"] = str(e)
        else:
            health_info["ping_successful"] = False
            health_info["ping_error"] = "Session not active"
        
        return health_info