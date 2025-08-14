"""Docker API client that uses MCP adapter for Docker operations."""

import asyncio
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from datetime import datetime
import structlog

from .docker_mcp_adapter import (
    DockerMCPAdapter, DockerAPIRequest, DockerAPIResponse, DockerOperation
)
from .mcp_session import MCPSessionManager

logger = structlog.get_logger(__name__)


@dataclass
class ContainerInfo:
    """Container information structure."""
    id: str
    name: str
    image: str
    status: str
    state: str
    created: Union[str, int]
    ports: List[Dict[str, Any]]
    labels: Dict[str, str]
    network_settings: Dict[str, Any]
    mounts: List[Dict[str, Any]]
    
    @classmethod
    def from_docker_api(cls, data: Dict[str, Any]) -> 'ContainerInfo':
        """Create ContainerInfo from Docker API response."""
        names = data.get("Names", [])
        name = names[0].lstrip("/") if names else ""
        
        return cls(
            id=data.get("Id", ""),
            name=name,
            image=data.get("Image", ""),
            status=data.get("Status", ""),
            state=data.get("State", ""),
            created=data.get("Created", 0),
            ports=data.get("Ports", []),
            labels=data.get("Labels", {}),
            network_settings=data.get("NetworkSettings", {}),
            mounts=data.get("Mounts", [])
        )


@dataclass
class ImageInfo:
    """Image information structure."""
    id: str
    repo_tags: List[str]
    repo_digests: List[str]
    created: Union[str, int]
    size: int
    virtual_size: int
    labels: Dict[str, str]
    
    @classmethod
    def from_docker_api(cls, data: Dict[str, Any]) -> 'ImageInfo':
        """Create ImageInfo from Docker API response."""
        return cls(
            id=data.get("Id", ""),
            repo_tags=data.get("RepoTags", []),
            repo_digests=data.get("RepoDigests", []),
            created=data.get("Created", 0),
            size=data.get("Size", 0),
            virtual_size=data.get("VirtualSize", 0),
            labels=data.get("Labels", {})
        )


@dataclass
class NetworkInfo:
    """Network information structure."""
    id: str
    name: str
    driver: str
    scope: str
    created: str
    internal: bool
    attachable: bool
    containers: Dict[str, Any]
    options: Dict[str, str]
    labels: Dict[str, str]
    
    @classmethod
    def from_docker_api(cls, data: Dict[str, Any]) -> 'NetworkInfo':
        """Create NetworkInfo from Docker API response."""
        return cls(
            id=data.get("Id", ""),
            name=data.get("Name", ""),
            driver=data.get("Driver", ""),
            scope=data.get("Scope", ""),
            created=data.get("Created", ""),
            internal=data.get("Internal", False),
            attachable=data.get("Attachable", False),
            containers=data.get("Containers", {}),
            options=data.get("Options", {}),
            labels=data.get("Labels", {})
        )


@dataclass
class VolumeInfo:
    """Volume information structure."""
    name: str
    driver: str
    mountpoint: str
    created_at: str
    labels: Dict[str, str]
    options: Dict[str, str]
    scope: str
    
    @classmethod
    def from_docker_api(cls, data: Dict[str, Any]) -> 'VolumeInfo':
        """Create VolumeInfo from Docker API response."""
        return cls(
            name=data.get("Name", ""),
            driver=data.get("Driver", ""),
            mountpoint=data.get("Mountpoint", ""),
            created_at=data.get("CreatedAt", ""),
            labels=data.get("Labels", {}),
            options=data.get("Options", {}),
            scope=data.get("Scope", "")
        )


class DockerAPIClient:
    """Docker API client using MCP adapter for operations."""
    
    def __init__(self, adapter: DockerMCPAdapter):
        self.adapter = adapter
        self.session_manager = adapter.session_manager
        
        # Operation cache
        self.cache_enabled = True
        self.cache_ttl = 30  # seconds
        self.cache: Dict[str, Dict[str, Any]] = {}
    
    async def initialize(self) -> bool:
        """Initialize the Docker API client."""
        logger.info("Initializing Docker API client")
        
        if not await self.adapter.initialize():
            logger.error("Failed to initialize MCP adapter")
            return False
        
        logger.info("Docker API client initialized successfully")
        return True
    
    # Container operations
    
    async def list_containers(
        self, 
        all: bool = False, 
        filters: Optional[Dict[str, Any]] = None
    ) -> List[ContainerInfo]:
        """List Docker containers."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={"all": all},
            filters=filters
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to list containers", error=response.error)
            raise Exception(f"Failed to list containers: {response.error}")
        
        containers = []
        if response.data:
            for container_data in response.data:
                containers.append(ContainerInfo.from_docker_api(container_data))
        
        return containers
    
    async def get_container(self, container_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed container information."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_INSPECT,
            parameters={"container_id": container_id}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            if "not found" in response.error.lower():
                return None
            logger.error("Failed to inspect container", 
                        container=container_id, error=response.error)
            raise Exception(f"Failed to inspect container: {response.error}")
        
        return response.data
    
    async def start_container(self, container_id: str) -> bool:
        """Start a container."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_START,
            parameters={"container_id": container_id}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to start container", 
                        container=container_id, error=response.error)
            raise Exception(f"Failed to start container: {response.error}")
        
        return True
    
    async def stop_container(self, container_id: str, timeout: int = 10) -> bool:
        """Stop a container."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_STOP,
            parameters={"container_id": container_id, "timeout": timeout}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to stop container", 
                        container=container_id, error=response.error)
            raise Exception(f"Failed to stop container: {response.error}")
        
        return True
    
    async def restart_container(self, container_id: str, timeout: int = 10) -> bool:
        """Restart a container."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_RESTART,
            parameters={"container_id": container_id, "timeout": timeout}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to restart container", 
                        container=container_id, error=response.error)
            raise Exception(f"Failed to restart container: {response.error}")
        
        return True
    
    async def get_container_logs(
        self, 
        container_id: str, 
        follow: bool = False,
        tail: Optional[int] = None,
        since: Optional[str] = None
    ) -> str:
        """Get container logs."""
        
        params = {"container_id": container_id}
        if follow:
            params["follow"] = follow
        if tail is not None:
            params["tail"] = tail
        if since:
            params["since"] = since
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LOGS,
            parameters=params
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to get container logs", 
                        container=container_id, error=response.error)
            raise Exception(f"Failed to get container logs: {response.error}")
        
        # Return logs as string
        if isinstance(response.data, str):
            return response.data
        elif isinstance(response.data, dict):
            return response.data.get("logs", str(response.data))
        else:
            return str(response.data) if response.data else ""
    
    # Image operations
    
    async def list_images(
        self, 
        all: bool = False, 
        filters: Optional[Dict[str, Any]] = None
    ) -> List[ImageInfo]:
        """List Docker images."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.IMAGE_LIST,
            parameters={"all": all},
            filters=filters
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to list images", error=response.error)
            raise Exception(f"Failed to list images: {response.error}")
        
        images = []
        if response.data:
            for image_data in response.data:
                images.append(ImageInfo.from_docker_api(image_data))
        
        return images
    
    async def get_image(self, image_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed image information."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.IMAGE_INSPECT,
            parameters={"image_id": image_id}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            if "not found" in response.error.lower():
                return None
            logger.error("Failed to inspect image", 
                        image=image_id, error=response.error)
            raise Exception(f"Failed to inspect image: {response.error}")
        
        return response.data
    
    async def pull_image(self, image: str, tag: str = "latest") -> bool:
        """Pull a Docker image."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.IMAGE_PULL,
            parameters={"image": image, "tag": tag}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to pull image", 
                        image=f"{image}:{tag}", error=response.error)
            raise Exception(f"Failed to pull image: {response.error}")
        
        return True
    
    # Network operations
    
    async def list_networks(
        self, 
        filters: Optional[Dict[str, Any]] = None
    ) -> List[NetworkInfo]:
        """List Docker networks."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.NETWORK_LIST,
            parameters={},
            filters=filters
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to list networks", error=response.error)
            raise Exception(f"Failed to list networks: {response.error}")
        
        networks = []
        if response.data:
            for network_data in response.data:
                networks.append(NetworkInfo.from_docker_api(network_data))
        
        return networks
    
    async def get_network(self, network_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed network information."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.NETWORK_INSPECT,
            parameters={"network_id": network_id}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            if "not found" in response.error.lower():
                return None
            logger.error("Failed to inspect network", 
                        network=network_id, error=response.error)
            raise Exception(f"Failed to inspect network: {response.error}")
        
        return response.data
    
    # Volume operations
    
    async def list_volumes(
        self, 
        filters: Optional[Dict[str, Any]] = None
    ) -> List[VolumeInfo]:
        """List Docker volumes."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.VOLUME_LIST,
            parameters={},
            filters=filters
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to list volumes", error=response.error)
            raise Exception(f"Failed to list volumes: {response.error}")
        
        volumes = []
        if response.data and "Volumes" in response.data:
            for volume_data in response.data["Volumes"]:
                volumes.append(VolumeInfo.from_docker_api(volume_data))
        
        return volumes
    
    async def get_volume(self, volume_name: str) -> Optional[Dict[str, Any]]:
        """Get detailed volume information."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.VOLUME_INSPECT,
            parameters={"volume_name": volume_name}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            if "not found" in response.error.lower():
                return None
            logger.error("Failed to inspect volume", 
                        volume=volume_name, error=response.error)
            raise Exception(f"Failed to inspect volume: {response.error}")
        
        return response.data
    
    # System operations
    
    async def get_system_info(self) -> Dict[str, Any]:
        """Get Docker system information."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.SYSTEM_INFO,
            parameters={}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to get system info", error=response.error)
            raise Exception(f"Failed to get system info: {response.error}")
        
        return response.data or {}
    
    async def get_version(self) -> Dict[str, Any]:
        """Get Docker version information."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.SYSTEM_VERSION,
            parameters={}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        if not response.success:
            logger.error("Failed to get version info", error=response.error)
            raise Exception(f"Failed to get version info: {response.error}")
        
        return response.data or {}
    
    async def ping(self) -> bool:
        """Ping Docker daemon."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.SYSTEM_PING,
            parameters={}
        )
        
        response = await self.adapter.execute_docker_operation(request)
        
        return response.success
    
    # High-level convenience methods
    
    async def get_aura_containers(self) -> List[ContainerInfo]:
        """Get containers that belong to AURA."""
        
        # Filter containers by AURA-related labels or names
        all_containers = await self.list_containers(all=True)
        
        aura_containers = []
        for container in all_containers:
            # Check if container is part of AURA
            if (self._is_aura_container(container.name, container.labels) or
                self._is_aura_container_by_image(container.image)):
                aura_containers.append(container)
        
        return aura_containers
    
    def _is_aura_container(self, name: str, labels: Dict[str, str]) -> bool:
        """Check if container belongs to AURA based on name and labels."""
        
        # Check by name patterns
        aura_name_patterns = [
            "aura", "llm_service", "speech_service", "memory_service",
            "knowledge_service", "search_service", "avatar_service",
            "docker_mcp_integration", "aura_web_server"
        ]
        
        name_lower = name.lower()
        for pattern in aura_name_patterns:
            if pattern in name_lower:
                return True
        
        # Check by labels
        if labels:
            # Docker Compose labels
            if labels.get("com.docker.compose.project", "").lower() == "aura":
                return True
            
            # Custom AURA labels
            if labels.get("aura.service"):
                return True
            
            if labels.get("app") == "aura":
                return True
        
        return False
    
    def _is_aura_container_by_image(self, image: str) -> bool:
        """Check if container belongs to AURA based on image name."""
        
        image_lower = image.lower()
        aura_image_patterns = [
            "aura", "llm-service", "speech-service", "memory-service",
            "knowledge-service", "search-service", "avatar-service",
            "docker-mcp-integration", "web-server"
        ]
        
        for pattern in aura_image_patterns:
            if pattern in image_lower:
                return True
        
        return False
    
    async def get_container_by_name(self, name: str) -> Optional[ContainerInfo]:
        """Get container by name."""
        
        containers = await self.list_containers(all=True)
        
        for container in containers:
            if container.name == name or container.name == name.lstrip("/"):
                return container
        
        return None
    
    async def get_running_containers(self) -> List[ContainerInfo]:
        """Get only running containers."""
        
        containers = await self.list_containers(all=False)  # Only running by default
        return [c for c in containers if c.state.lower() == "running"]
    
    async def get_container_stats_summary(self) -> Dict[str, Any]:
        """Get summary statistics for containers."""
        
        containers = await self.list_containers(all=True)
        
        stats = {
            "total": len(containers),
            "running": 0,
            "stopped": 0,
            "paused": 0,
            "restarting": 0,
            "aura_containers": 0,
            "by_image": {},
            "by_status": {}
        }
        
        for container in containers:
            # Count by state
            state = container.state.lower()
            if state == "running":
                stats["running"] += 1
            elif state in ["stopped", "exited"]:
                stats["stopped"] += 1
            elif state == "paused":
                stats["paused"] += 1
            elif state == "restarting":
                stats["restarting"] += 1
            
            # Count by status
            status = container.status.lower()
            stats["by_status"][status] = stats["by_status"].get(status, 0) + 1
            
            # Count AURA containers
            if self._is_aura_container(container.name, container.labels):
                stats["aura_containers"] += 1
            
            # Count by image
            image = container.image.split(":")[0]  # Remove tag
            stats["by_image"][image] = stats["by_image"].get(image, 0) + 1
        
        return stats
    
    def get_supported_operations(self) -> List[str]:
        """Get list of supported Docker operations."""
        return [op.value for op in self.adapter.get_supported_operations()]
    
    def is_operation_supported(self, operation: str) -> bool:
        """Check if a Docker operation is supported."""
        try:
            docker_op = DockerOperation(operation)
            return self.adapter.is_operation_supported(docker_op)
        except ValueError:
            return False
    
    async def get_client_status(self) -> Dict[str, Any]:
        """Get Docker API client status."""
        
        adapter_status = await self.adapter.get_adapter_status()
        
        return {
            "initialized": adapter_status["initialized"],
            "session_active": adapter_status["session_active"],
            "supported_operations": adapter_status["supported_operations"],
            "available_operations": self.get_supported_operations(),
            "cache_enabled": self.cache_enabled,
            "cache_entries": len(self.cache)
        }