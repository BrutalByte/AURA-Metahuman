"""Core interfaces for Docker MCP Integration."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from models.container import ContainerInfo, ContainerListRequest, ContainerOperationRequest
from models.mcp import MCPResponse, MCPConnectionState, MCPServerInfo


class DockerClientInterface(ABC):
    """Abstract interface for Docker client operations."""
    
    @abstractmethod
    async def list_containers(self, request: ContainerListRequest) -> List[ContainerInfo]:
        """List containers based on request parameters."""
        pass
    
    @abstractmethod
    async def get_container(self, container_id: str) -> Optional[ContainerInfo]:
        """Get detailed information about a specific container."""
        pass
    
    @abstractmethod
    async def start_container(self, request: ContainerOperationRequest) -> bool:
        """Start a container."""
        pass
    
    @abstractmethod
    async def stop_container(self, request: ContainerOperationRequest) -> bool:
        """Stop a container."""
        pass
    
    @abstractmethod
    async def restart_container(self, request: ContainerOperationRequest) -> bool:
        """Restart a container."""
        pass
    
    @abstractmethod
    async def get_container_logs(self, container_id: str, tail: int = 100) -> str:
        """Get container logs."""
        pass
    
    @abstractmethod
    async def get_container_stats(self, container_id: str) -> Dict[str, Any]:
        """Get container resource statistics."""
        pass
    
    @abstractmethod
    async def is_available(self) -> bool:
        """Check if Docker client is available."""
        pass


class MCPClientInterface(ABC):
    """Abstract interface for MCP client operations."""
    
    @abstractmethod
    async def connect(self) -> bool:
        """Connect to MCP server."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Disconnect from MCP server."""
        pass
    
    @abstractmethod
    async def send_request(self, method: str, params: Optional[Dict[str, Any]] = None) -> MCPResponse:
        """Send a request to MCP server."""
        pass
    
    @abstractmethod
    async def get_connection_state(self) -> MCPConnectionState:
        """Get current connection state."""
        pass
    
    @abstractmethod
    async def get_server_info(self) -> Optional[MCPServerInfo]:
        """Get MCP server information."""
        pass
    
    @abstractmethod
    async def is_connected(self) -> bool:
        """Check if connected to MCP server."""
        pass


class DiscoveryEngineInterface(ABC):
    """Abstract interface for Docker and MCP discovery."""
    
    @abstractmethod
    async def discover_docker_environment(self) -> Dict[str, Any]:
        """Discover Docker environment information."""
        pass
    
    @abstractmethod
    async def discover_mcp_server(self) -> Optional[MCPServerInfo]:
        """Discover MCP server availability."""
        pass
    
    @abstractmethod
    async def validate_docker_socket(self) -> bool:
        """Validate Docker socket availability."""
        pass
    
    @abstractmethod
    async def validate_mcp_server(self, server_url: str) -> bool:
        """Validate MCP server connectivity."""
        pass


class ConnectionManagerInterface(ABC):
    """Abstract interface for connection management."""
    
    @abstractmethod
    async def initialize(self) -> bool:
        """Initialize connection manager."""
        pass
    
    @abstractmethod
    async def get_docker_client(self) -> DockerClientInterface:
        """Get Docker client instance."""
        pass
    
    @abstractmethod
    async def get_mcp_client(self) -> MCPClientInterface:
        """Get MCP client instance."""
        pass
    
    @abstractmethod
    async def health_check(self) -> Dict[str, bool]:
        """Perform health check on all connections."""
        pass
    
    @abstractmethod
    async def reconnect_all(self) -> Dict[str, bool]:
        """Reconnect all connections."""
        pass


class CacheInterface(ABC):
    """Abstract interface for caching operations."""
    
    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        pass
    
    @abstractmethod
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in cache with optional TTL."""
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> bool:
        """Delete value from cache."""
        pass
    
    @abstractmethod
    async def clear(self) -> bool:
        """Clear all cache entries."""
        pass
    
    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check if key exists in cache."""
        pass


class EventHandlerInterface(ABC):
    """Abstract interface for event handling."""
    
    @abstractmethod
    async def handle_container_event(self, event: Dict[str, Any]) -> None:
        """Handle container lifecycle events."""
        pass
    
    @abstractmethod
    async def handle_mcp_event(self, event: Dict[str, Any]) -> None:
        """Handle MCP server events."""
        pass
    
    @abstractmethod
    async def handle_error_event(self, error: Exception, context: Dict[str, Any]) -> None:
        """Handle error events."""
        pass


class IntegrationServiceInterface(ABC):
    """Abstract interface for AURA service integration."""
    
    @abstractmethod
    async def update_knowledge_graph(self, container_info: ContainerInfo) -> bool:
        """Update knowledge graph with container information."""
        pass
    
    @abstractmethod
    async def update_memory_service(self, event: Dict[str, Any]) -> bool:
        """Update memory service with container events."""
        pass
    
    @abstractmethod
    async def trigger_self_improvement(self, issue: Dict[str, Any]) -> bool:
        """Trigger self-improvement workflow for container issues."""
        pass
    
    @abstractmethod
    async def update_monitoring(self, metrics: Dict[str, Any]) -> bool:
        """Update monitoring systems with container metrics."""
        pass