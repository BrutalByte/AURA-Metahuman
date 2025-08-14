"""Docker socket manager with fallback integration and security validation."""

import asyncio
import os
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
import structlog

from .docker_socket_client import DockerSocketClient, DockerSocketConfig, DockerSocketConnectionError
from .docker_mcp_adapter import DockerAPIRequest, DockerAPIResponse, DockerOperation

logger = structlog.get_logger(__name__)


class SocketAccessLevel(Enum):
    """Docker socket access levels."""
    NONE = "none"           # No access
    READ_ONLY = "read_only" # Read-only operations
    FULL = "full"          # Full read/write access


@dataclass
class SocketSecurityPolicy:
    """Security policy for Docker socket access."""
    allowed_operations: List[DockerOperation]
    access_level: SocketAccessLevel = SocketAccessLevel.READ_ONLY
    require_permission_validation: bool = True
    allowed_container_patterns: List[str] = None  # Regex patterns for allowed containers
    blocked_container_patterns: List[str] = None  # Regex patterns for blocked containers
    max_concurrent_operations: int = 10
    operation_timeout: float = 30.0
    audit_operations: bool = True
    
    def __post_init__(self):
        if self.allowed_container_patterns is None:
            self.allowed_container_patterns = []
        if self.blocked_container_patterns is None:
            self.blocked_container_patterns = []


class DockerSocketManager:
    """Manages Docker socket connections with security and fallback capabilities."""
    
    def __init__(
        self, 
        config: DockerSocketConfig,
        security_policy: Optional[SocketSecurityPolicy] = None
    ):
        self.config = config
        self.security_policy = security_policy or self._create_default_security_policy()
        
        # Socket client
        self.client: Optional[DockerSocketClient] = None
        self.is_initialized = False
        
        # Connection state
        self.last_health_check: Optional[datetime] = None
        self.consecutive_failures = 0
        self.max_consecutive_failures = 5
        
        # Security and auditing
        self.operation_audit_log: List[Dict[str, Any]] = []
        self.max_audit_entries = 1000
        self.active_operations = 0
        
        # Callbacks
        self.connection_callbacks: List[Callable[[bool, str], None]] = []
        self.security_callbacks: List[Callable[[str, str], None]] = []
        
        # Background tasks
        self.health_monitor_task: Optional[asyncio.Task] = None
        self.health_check_interval = 60.0  # seconds
    
    def _create_default_security_policy(self) -> SocketSecurityPolicy:
        """Create default security policy with read-only access."""
        
        # Default to read-only operations
        read_only_operations = [
            DockerOperation.CONTAINER_LIST,
            DockerOperation.CONTAINER_INSPECT,
            DockerOperation.CONTAINER_LOGS,
            DockerOperation.CONTAINER_STATS,
            DockerOperation.IMAGE_LIST,
            DockerOperation.IMAGE_INSPECT,
            DockerOperation.NETWORK_LIST,
            DockerOperation.NETWORK_INSPECT,
            DockerOperation.VOLUME_LIST,
            DockerOperation.VOLUME_INSPECT,
            DockerOperation.SYSTEM_INFO,
            DockerOperation.SYSTEM_VERSION,
            DockerOperation.SYSTEM_PING
        ]
        
        return SocketSecurityPolicy(
            allowed_operations=read_only_operations,
            access_level=SocketAccessLevel.READ_ONLY,
            require_permission_validation=True,
            audit_operations=True
        )
    
    async def initialize(self) -> bool:
        """Initialize Docker socket manager."""
        
        if self.is_initialized:
            logger.warning("Docker socket manager already initialized")
            return True
        
        logger.info("Initializing Docker socket manager", 
                   socket_path=self.config.socket_path,
                   access_level=self.security_policy.access_level.value)
        
        try:
            # Create socket client
            self.client = DockerSocketClient(self.config)
            
            # Test connection
            if not await self.client.connect():
                logger.error("Failed to connect to Docker socket")
                return False
            
            # Validate security permissions
            if not await self._validate_security_permissions():
                logger.error("Docker socket security validation failed")
                await self.client.disconnect()
                return False
            
            # Start health monitoring
            await self._start_health_monitoring()
            
            self.is_initialized = True
            self.consecutive_failures = 0
            
            logger.info("Docker socket manager initialized successfully")
            
            await self._notify_connection_callbacks(True, "Initialized successfully")
            
            return True
        
        except Exception as e:
            logger.error("Failed to initialize Docker socket manager", error=str(e))
            await self._cleanup()
            return False
    
    async def shutdown(self):
        """Shutdown Docker socket manager."""
        
        if not self.is_initialized:
            return
        
        logger.info("Shutting down Docker socket manager")
        
        await self._cleanup()
        
        self.is_initialized = False
        
        logger.info("Docker socket manager shutdown complete")
    
    async def _cleanup(self):
        """Clean up resources."""
        
        # Stop health monitoring
        if self.health_monitor_task:
            self.health_monitor_task.cancel()
            try:
                await self.health_monitor_task
            except asyncio.CancelledError:
                pass
            self.health_monitor_task = None
        
        # Disconnect client
        if self.client:
            await self.client.disconnect()
            self.client = None
    
    async def _validate_security_permissions(self) -> bool:
        """Validate Docker socket security permissions."""
        
        if not self.security_policy.require_permission_validation:
            return True
        
        try:
            # Test basic read operations
            if not await self.client.ping():
                logger.error("Docker socket ping failed during security validation")
                return False
            
            # Test container listing (basic read operation)
            try:
                await self.client.list_containers()
                logger.debug("Container listing permission validated")
            except Exception as e:
                logger.error("Container listing permission validation failed", error=str(e))
                return False
            
            # Test write operations if full access is configured
            if self.security_policy.access_level == SocketAccessLevel.FULL:
                # We don't actually perform write operations during validation
                # Just log that full access is configured
                logger.warning("Full Docker socket access configured - use with caution")
            
            return True
        
        except Exception as e:
            logger.error("Security permission validation failed", error=str(e))
            return False
    
    async def _start_health_monitoring(self):
        """Start background health monitoring."""
        
        if self.health_monitor_task:
            return
        
        self.health_monitor_task = asyncio.create_task(self._health_monitor_loop())
        
        logger.debug("Docker socket health monitoring started")
    
    async def _health_monitor_loop(self):
        """Background health monitoring loop."""
        
        try:
            while self.is_initialized:
                try:
                    await asyncio.sleep(self.health_check_interval)
                    await self._perform_health_check()
                
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error("Error in health monitor loop", error=str(e))
        
        except asyncio.CancelledError:
            logger.debug("Health monitor loop cancelled")
        except Exception as e:
            logger.error("Health monitor loop failed", error=str(e))
    
    async def _perform_health_check(self):
        """Perform health check on Docker socket connection."""
        
        try:
            if not self.client:
                return
            
            health_info = await self.client.health_check()
            
            if health_info.get("ping_successful", False):
                self.consecutive_failures = 0
                self.last_health_check = datetime.utcnow()
                
                logger.debug("Docker socket health check passed")
            else:
                self.consecutive_failures += 1
                
                logger.warning("Docker socket health check failed", 
                             consecutive_failures=self.consecutive_failures)
                
                # Attempt reconnection if too many failures
                if self.consecutive_failures >= self.max_consecutive_failures:
                    logger.error("Too many consecutive health check failures, attempting reconnection")
                    await self._attempt_reconnection()
        
        except Exception as e:
            self.consecutive_failures += 1
            logger.error("Health check error", 
                        error=str(e),
                        consecutive_failures=self.consecutive_failures)
    
    async def _attempt_reconnection(self):
        """Attempt to reconnect to Docker socket."""
        
        logger.info("Attempting Docker socket reconnection")
        
        try:
            # Disconnect current client
            if self.client:
                await self.client.disconnect()
            
            # Create new client and connect
            self.client = DockerSocketClient(self.config)
            
            if await self.client.connect():
                self.consecutive_failures = 0
                logger.info("Docker socket reconnection successful")
                await self._notify_connection_callbacks(True, "Reconnected successfully")
            else:
                logger.error("Docker socket reconnection failed")
                await self._notify_connection_callbacks(False, "Reconnection failed")
        
        except Exception as e:
            logger.error("Error during reconnection attempt", error=str(e))
            await self._notify_connection_callbacks(False, f"Reconnection error: {e}")
    
    async def execute_operation(self, request: DockerAPIRequest) -> DockerAPIResponse:
        """Execute Docker operation through socket with security validation."""
        
        if not self.is_initialized or not self.client:
            return DockerAPIResponse(
                success=False,
                error="Docker socket manager not initialized",
                error_code="NOT_INITIALIZED"
            )
        
        # Security validation
        security_check = await self._validate_operation_security(request)
        if not security_check["allowed"]:
            await self._audit_security_violation(request, security_check["reason"])
            return DockerAPIResponse(
                success=False,
                error=security_check["reason"],
                error_code="SECURITY_VIOLATION"
            )
        
        # Check concurrent operation limits
        if self.active_operations >= self.security_policy.max_concurrent_operations:
            return DockerAPIResponse(
                success=False,
                error="Too many concurrent operations",
                error_code="RATE_LIMITED"
            )
        
        self.active_operations += 1
        operation_start = datetime.utcnow()
        
        try:
            # Execute the operation
            result = await self._execute_docker_operation(request)
            
            # Audit successful operation
            if self.security_policy.audit_operations:
                await self._audit_operation(request, True, None, operation_start)
            
            return result
        
        except Exception as e:
            error_msg = str(e)
            
            # Audit failed operation
            if self.security_policy.audit_operations:
                await self._audit_operation(request, False, error_msg, operation_start)
            
            return DockerAPIResponse(
                success=False,
                error=error_msg,
                error_code="EXECUTION_ERROR"
            )
        
        finally:
            self.active_operations -= 1
    
    async def _validate_operation_security(self, request: DockerAPIRequest) -> Dict[str, Any]:
        """Validate operation against security policy."""
        
        # Check if operation is allowed
        if request.operation not in self.security_policy.allowed_operations:
            return {
                "allowed": False,
                "reason": f"Operation {request.operation.value} not allowed by security policy"
            }
        
        # Check access level for write operations
        write_operations = [
            DockerOperation.CONTAINER_START,
            DockerOperation.CONTAINER_STOP,
            DockerOperation.CONTAINER_RESTART,
            DockerOperation.CONTAINER_REMOVE,
            DockerOperation.IMAGE_PULL,
            DockerOperation.IMAGE_REMOVE,
            DockerOperation.NETWORK_CREATE,
            DockerOperation.NETWORK_REMOVE,
            DockerOperation.VOLUME_CREATE,
            DockerOperation.VOLUME_REMOVE
        ]
        
        if (request.operation in write_operations and 
            self.security_policy.access_level != SocketAccessLevel.FULL):
            return {
                "allowed": False,
                "reason": f"Write operation {request.operation.value} requires full access level"
            }
        
        # Check container-specific patterns if applicable
        if request.operation in [
            DockerOperation.CONTAINER_INSPECT,
            DockerOperation.CONTAINER_START,
            DockerOperation.CONTAINER_STOP,
            DockerOperation.CONTAINER_RESTART,
            DockerOperation.CONTAINER_REMOVE,
            DockerOperation.CONTAINER_LOGS
        ]:
            container_id = request.parameters.get("container_id") or request.parameters.get("container")
            if container_id:
                if not await self._validate_container_access(container_id):
                    return {
                        "allowed": False,
                        "reason": f"Access to container {container_id} not allowed by security policy"
                    }
        
        return {"allowed": True, "reason": ""}
    
    async def _validate_container_access(self, container_id: str) -> bool:
        """Validate access to specific container."""
        
        try:
            # Get container information
            container_info = await self.client.inspect_container(container_id)
            container_name = container_info.get("Name", "").lstrip("/")
            
            # Check against blocked patterns
            import re
            for pattern in self.security_policy.blocked_container_patterns:
                if re.search(pattern, container_name) or re.search(pattern, container_id):
                    return False
            
            # Check against allowed patterns (if specified)
            if self.security_policy.allowed_container_patterns:
                for pattern in self.security_policy.allowed_container_patterns:
                    if re.search(pattern, container_name) or re.search(pattern, container_id):
                        return True
                # If allowed patterns are specified but none match, deny access
                return False
            
            # If no specific patterns, allow access
            return True
        
        except Exception as e:
            logger.error("Error validating container access", 
                        container_id=container_id, error=str(e))
            return False
    
    async def _execute_docker_operation(self, request: DockerAPIRequest) -> DockerAPIResponse:
        """Execute Docker operation through socket client."""
        
        try:
            # Map operation to client method
            if request.operation == DockerOperation.CONTAINER_LIST:
                data = await self.client.list_containers(
                    all=request.parameters.get("all", False),
                    filters=request.filters
                )
            
            elif request.operation == DockerOperation.CONTAINER_INSPECT:
                container_id = request.parameters.get("container_id") or request.parameters.get("container")
                data = await self.client.inspect_container(container_id)
            
            elif request.operation == DockerOperation.CONTAINER_START:
                container_id = request.parameters.get("container_id") or request.parameters.get("container")
                success = await self.client.start_container(container_id)
                data = {"success": success}
            
            elif request.operation == DockerOperation.CONTAINER_STOP:
                container_id = request.parameters.get("container_id") or request.parameters.get("container")
                timeout = request.parameters.get("timeout", 10)
                success = await self.client.stop_container(container_id, timeout)
                data = {"success": success}
            
            elif request.operation == DockerOperation.CONTAINER_RESTART:
                container_id = request.parameters.get("container_id") or request.parameters.get("container")
                timeout = request.parameters.get("timeout", 10)
                success = await self.client.restart_container(container_id, timeout)
                data = {"success": success}
            
            elif request.operation == DockerOperation.CONTAINER_LOGS:
                container_id = request.parameters.get("container_id") or request.parameters.get("container")
                logs = await self.client.get_container_logs(
                    container_id,
                    follow=request.parameters.get("follow", False),
                    tail=request.parameters.get("tail"),
                    since=request.parameters.get("since"),
                    timestamps=request.parameters.get("timestamps", False)
                )
                data = {"logs": logs}
            
            elif request.operation == DockerOperation.IMAGE_LIST:
                data = await self.client.list_images(
                    all=request.parameters.get("all", False),
                    filters=request.filters
                )
            
            elif request.operation == DockerOperation.IMAGE_INSPECT:
                image_id = request.parameters.get("image_id") or request.parameters.get("image")
                data = await self.client.inspect_image(image_id)
            
            elif request.operation == DockerOperation.NETWORK_LIST:
                data = await self.client.list_networks(filters=request.filters)
            
            elif request.operation == DockerOperation.NETWORK_INSPECT:
                network_id = request.parameters.get("network_id") or request.parameters.get("network")
                data = await self.client.inspect_network(network_id)
            
            elif request.operation == DockerOperation.VOLUME_LIST:
                data = await self.client.list_volumes(filters=request.filters)
            
            elif request.operation == DockerOperation.VOLUME_INSPECT:
                volume_name = request.parameters.get("volume_name") or request.parameters.get("volume")
                data = await self.client.inspect_volume(volume_name)
            
            elif request.operation == DockerOperation.SYSTEM_INFO:
                data = await self.client.get_system_info()
            
            elif request.operation == DockerOperation.SYSTEM_VERSION:
                data = await self.client.get_version()
            
            elif request.operation == DockerOperation.SYSTEM_PING:
                success = await self.client.ping()
                data = {"success": success}
            
            else:
                raise DockerSocketConnectionError(f"Unsupported operation: {request.operation.value}")
            
            return DockerAPIResponse(
                success=True,
                data=data,
                metadata={
                    "source": "docker_socket",
                    "operation": request.operation.value,
                    "socket_path": self.config.socket_path
                }
            )
        
        except DockerSocketConnectionError as e:
            # Map socket errors to appropriate error codes
            error_msg = str(e).lower()
            
            if "not found" in error_msg:
                error_code = "RESOURCE_NOT_FOUND"
            elif "permission" in error_msg or "access" in error_msg:
                error_code = "PERMISSION_DENIED"
            elif "connection" in error_msg or "socket" in error_msg:
                error_code = "CONNECTION_ERROR"
            else:
                error_code = "DOCKER_SOCKET_ERROR"
            
            return DockerAPIResponse(
                success=False,
                error=str(e),
                error_code=error_code
            )
    
    async def _audit_operation(
        self, 
        request: DockerAPIRequest, 
        success: bool, 
        error: Optional[str],
        start_time: datetime
    ):
        """Audit Docker operation."""
        
        audit_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "operation": request.operation.value,
            "parameters": request.parameters,
            "filters": request.filters,
            "success": success,
            "error": error,
            "duration_ms": (datetime.utcnow() - start_time).total_seconds() * 1000,
            "socket_path": self.config.socket_path
        }
        
        self.operation_audit_log.append(audit_entry)
        
        # Trim audit log if too large
        if len(self.operation_audit_log) > self.max_audit_entries:
            self.operation_audit_log = self.operation_audit_log[-self.max_audit_entries:]
        
        logger.debug("Docker operation audited", 
                    operation=request.operation.value,
                    success=success)
    
    async def _audit_security_violation(self, request: DockerAPIRequest, reason: str):
        """Audit security violation."""
        
        violation_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "operation": request.operation.value,
            "parameters": request.parameters,
            "violation_reason": reason,
            "socket_path": self.config.socket_path
        }
        
        logger.warning("Docker socket security violation", 
                      operation=request.operation.value,
                      reason=reason)
        
        await self._notify_security_callbacks(request.operation.value, reason)
    
    async def _notify_connection_callbacks(self, connected: bool, message: str):
        """Notify connection status callbacks."""
        
        for callback in self.connection_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(connected, message)
                else:
                    callback(connected, message)
            except Exception as e:
                logger.error("Error in connection callback", error=str(e))
    
    async def _notify_security_callbacks(self, operation: str, reason: str):
        """Notify security violation callbacks."""
        
        for callback in self.security_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(operation, reason)
                else:
                    callback(operation, reason)
            except Exception as e:
                logger.error("Error in security callback", error=str(e))
    
    def add_connection_callback(self, callback: Callable[[bool, str], None]):
        """Add connection status callback."""
        self.connection_callbacks.append(callback)
    
    def add_security_callback(self, callback: Callable[[str, str], None]):
        """Add security violation callback."""
        self.security_callbacks.append(callback)
    
    def is_available(self) -> bool:
        """Check if Docker socket is available."""
        return (self.is_initialized and 
                self.client is not None and 
                self.client.is_connected and
                self.consecutive_failures < self.max_consecutive_failures)
    
    async def get_status(self) -> Dict[str, Any]:
        """Get Docker socket manager status."""
        
        status = {
            "initialized": self.is_initialized,
            "available": self.is_available(),
            "consecutive_failures": self.consecutive_failures,
            "max_consecutive_failures": self.max_consecutive_failures,
            "last_health_check": self.last_health_check.isoformat() if self.last_health_check else None,
            "active_operations": self.active_operations,
            "max_concurrent_operations": self.security_policy.max_concurrent_operations,
            "security_policy": {
                "access_level": self.security_policy.access_level.value,
                "allowed_operations": [op.value for op in self.security_policy.allowed_operations],
                "audit_operations": self.security_policy.audit_operations
            },
            "config": {
                "socket_path": self.config.socket_path,
                "api_version": self.config.api_version,
                "timeout": self.config.timeout,
                "verify_permissions": self.config.verify_permissions
            }
        }
        
        if self.client:
            client_info = self.client.get_connection_info()
            status["client"] = client_info
        
        return status
    
    def get_audit_log(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get operation audit log."""
        return self.operation_audit_log[-limit:]
    
    def get_supported_operations(self) -> List[str]:
        """Get list of supported operations."""
        return [op.value for op in self.security_policy.allowed_operations]