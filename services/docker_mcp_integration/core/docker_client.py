"""Docker client implementation for container operations."""

import asyncio
import os
import socket
from datetime import datetime
from typing import Dict, List, Optional, Any
import docker
import docker.errors
import structlog

from models.container import (
    ContainerInfo, 
    ContainerListRequest, 
    ContainerOperationRequest,
    ContainerStatus,
    AuraServiceType,
    PortMapping,
    NetworkInfo,
    VolumeMount,
    ResourceMetrics,
    NetworkIO,
    DiskIO
)
from ..config import DockerConfig
from .interfaces import DockerClientInterface

logger = structlog.get_logger(__name__)


class DockerClient(DockerClientInterface):
    """Docker client implementation using docker-py."""
    
    def __init__(self, config: DockerConfig):
        self.config = config
        self._client: Optional[docker.DockerClient] = None
        self._api_client: Optional[docker.APIClient] = None
        self._connected = False
        
        # AURA service detection patterns
        self.aura_service_patterns = {
            "llm": ["llm_service", "llm-service"],
            "speech": ["speech_service", "speech-service"],
            "memory": ["memory_service", "memory-service"],
            "knowledge": ["knowledge_service", "knowledge-service"],
            "search": ["search_service", "search-service"],
            "avatar": ["avatar_service", "avatar-service"],
            "web": ["aura_web_server", "aura-web-server"],
            "docker_mcp": ["docker_mcp_integration", "docker-mcp-integration"]
        }
    
    async def initialize(self) -> bool:
        """Initialize Docker client connection."""
        try:
            logger.info("Initializing Docker client", socket_path=self.config.socket_path)
            
            # Check if Docker socket is available
            if not await self._check_docker_socket():
                logger.error("Docker socket not available", socket_path=self.config.socket_path)
                return False
            
            # Test Docker API availability
            if not await self.is_available():
                logger.error("Docker API not available")
                return False
            
            self._connected = True
            logger.info("Docker client initialized successfully")
            return True
            
        except Exception as e:
            logger.error("Failed to initialize Docker client", error=str(e), exc_info=True)
            self._connected = False
            return False
    
    async def _check_docker_socket(self) -> bool:
        """Check if Docker socket is accessible."""
        try:
            # Check if socket file exists
            if not os.path.exists(self.config.socket_path):
                logger.warning("Docker socket file does not exist", path=self.config.socket_path)
                return False
            
            # Check if socket is accessible
            if not os.access(self.config.socket_path, os.R_OK):
                logger.warning("Docker socket is not readable", path=self.config.socket_path)
                return False
            
            # Try to connect to socket
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                sock.connect(self.config.socket_path)
                sock.close()
                logger.debug("Docker socket connection test successful")
                return True
            except socket.error as e:
                logger.warning("Failed to connect to Docker socket", error=str(e))
                return False
            
        except Exception as e:
            logger.error("Error checking Docker socket", error=str(e), exc_info=True)
            return False
    
    async def _test_connection(self) -> None:
        """Test Docker client connection."""
        if not self._client:
            raise RuntimeError("Docker client not initialized")
        
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._client.ping)
        logger.debug("Docker client connection test successful")
    
    async def is_available(self) -> bool:
        """Check if Docker client is available."""
        try:
            # Test Docker API availability with a simple ping using sync client in thread
            import httpx
            
            def test_docker_api():
                transport = httpx.HTTPTransport(uds=self.config.socket_path)
                with httpx.Client(transport=transport, base_url="http://docker", timeout=5.0) as client:
                    response = client.get("/_ping")
                    return response.status_code == 200
            
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, test_docker_api)
            
        except Exception as e:
            logger.debug("Docker client availability check failed", error=str(e))
            return False
    
    async def get_docker_info(self) -> Dict[str, Any]:
        """Get Docker daemon information."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, self._client.info)
        
        return {
            "version": info.get("ServerVersion"),
            "api_version": info.get("ApiVersion"),
            "platform": info.get("OSType"),
            "architecture": info.get("Architecture"),
            "containers": info.get("Containers", 0),
            "containers_running": info.get("ContainersRunning", 0),
            "containers_paused": info.get("ContainersPaused", 0),
            "containers_stopped": info.get("ContainersStopped", 0),
            "images": info.get("Images", 0),
            "driver": info.get("Driver"),
            "memory_limit": info.get("MemoryLimit", False),
            "swap_limit": info.get("SwapLimit", False),
            "cpu_cfs_quota": info.get("CpuCfsQuota", False),
            "docker_root_dir": info.get("DockerRootDir"),
        }
    
    def _detect_aura_service(self, container_name: str, labels: Dict[str, str]) -> tuple[bool, Optional[AuraServiceType]]:
        """Detect if container is an AURA service and determine its type."""
        # Check labels first
        if "aura.service.type" in labels:
            service_type = labels["aura.service.type"]
            try:
                return True, AuraServiceType(service_type)
            except ValueError:
                pass
        
        # Check container name patterns
        container_name_lower = container_name.lower()
        for service_type, patterns in self.aura_service_patterns.items():
            for pattern in patterns:
                if pattern in container_name_lower:
                    try:
                        return True, AuraServiceType(service_type)
                    except ValueError:
                        return True, None
        
        return False, None
    
    def _convert_container_status(self, docker_status: str) -> ContainerStatus:
        """Convert Docker container status to our enum."""
        status_mapping = {
            "running": ContainerStatus.RUNNING,
            "exited": ContainerStatus.EXITED,
            "stopped": ContainerStatus.STOPPED,
            "paused": ContainerStatus.PAUSED,
            "restarting": ContainerStatus.RESTARTING,
            "removing": ContainerStatus.REMOVING,
            "dead": ContainerStatus.DEAD,
            "created": ContainerStatus.CREATED,
        }
        
        return status_mapping.get(docker_status.lower(), ContainerStatus.EXITED)
    
    def _extract_port_mappings(self, ports: Dict[str, Any]) -> List[PortMapping]:
        """Extract port mappings from Docker container ports."""
        port_mappings = []
        
        if not ports:
            return port_mappings
        
        for container_port, host_bindings in ports.items():
            if not host_bindings:
                continue
                
            # Parse container port (e.g., "8080/tcp")
            port_parts = container_port.split("/")
            port_num = int(port_parts[0])
            protocol = port_parts[1] if len(port_parts) > 1 else "tcp"
            
            for binding in host_bindings:
                port_mappings.append(PortMapping(
                    container_port=port_num,
                    host_port=int(binding["HostPort"]) if binding.get("HostPort") else None,
                    protocol=protocol,
                    host_ip=binding.get("HostIp", "0.0.0.0")
                ))
        
        return port_mappings
    
    def _extract_network_info(self, networks: Dict[str, Any]) -> List[NetworkInfo]:
        """Extract network information from Docker container networks."""
        network_info = []
        
        if not networks:
            return network_info
        
        for network_name, network_data in networks.items():
            if not network_data:
                continue
                
            network_info.append(NetworkInfo(
                name=network_name,
                ip_address=network_data.get("IPAddress", ""),
                gateway=network_data.get("Gateway", ""),
                subnet=network_data.get("IPPrefixLen", ""),
                mac_address=network_data.get("MacAddress")
            ))
        
        return network_info
    
    def _extract_volume_mounts(self, mounts: List[Dict[str, Any]]) -> List[VolumeMount]:
        """Extract volume mounts from Docker container mounts."""
        volume_mounts = []
        
        if not mounts:
            return volume_mounts
        
        for mount in mounts:
            volume_mounts.append(VolumeMount(
                source=mount.get("Source", ""),
                destination=mount.get("Destination", ""),
                mode=mount.get("Mode", "rw"),
                type=mount.get("Type", "bind")
            ))
        
        return volume_mounts
    
    async def list_containers(self, request: ContainerListRequest) -> List[ContainerInfo]:
        """List containers based on request parameters."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        try:
            # Use a simpler approach with direct HTTP requests to Docker API
            import httpx
            import json
            
            # Build query parameters
            params = {}
            if request.all:
                params['all'] = 'true'
            if request.filters:
                params['filters'] = json.dumps(request.filters)
            if request.limit:
                params['limit'] = str(request.limit)
            
            # Make HTTP request to Docker API via Unix socket using sync client in thread
            def get_containers():
                transport = httpx.HTTPTransport(uds=self.config.socket_path)
                with httpx.Client(transport=transport, base_url="http://docker") as client:
                    response = client.get("/containers/json", params=params)
                    response.raise_for_status()
                    return response.json()
            
            loop = asyncio.get_event_loop()
            containers_data = await loop.run_in_executor(None, get_containers)
            
            container_infos = []
            
            for container_data in containers_data:
                # Extract basic information from Docker API response
                container_id = container_data["Id"]
                names = container_data.get("Names", [])
                name = names[0].lstrip("/") if names else container_id[:12]
                image = container_data["Image"]
                image_id = container_data.get("ImageID", "")
                status = self._convert_container_status(container_data["State"])
                state = container_data["State"]
                
                # Extract timestamps
                created_at = datetime.fromtimestamp(container_data["Created"])
                
                # Extract labels
                labels = container_data.get("Labels") or {}
                
                # Detect AURA service
                is_aura_service, service_type = self._detect_aura_service(name, labels)
                
                # Extract port mappings
                ports = []
                if container_data.get("Ports"):
                    for port_data in container_data["Ports"]:
                        if port_data.get("PublicPort"):
                            ports.append(PortMapping(
                                container_port=port_data["PrivatePort"],
                                host_port=port_data["PublicPort"],
                                protocol=port_data.get("Type", "tcp"),
                                host_ip=port_data.get("IP", "0.0.0.0")
                            ))
                
                # Create simplified container info
                container_info = ContainerInfo(
                    id=container_id,
                    name=name,
                    image=image,
                    image_id=image_id,
                    status=status,
                    state=state,
                    ports=ports,
                    networks=[],  # Simplified - not extracting network details
                    volumes=[],   # Simplified - not extracting volume details
                    labels=labels,
                    environment={},  # Simplified - not extracting environment
                    created_at=created_at,
                    started_at=None,  # Simplified
                    finished_at=None,  # Simplified
                    is_aura_service=is_aura_service,
                    service_type=service_type,
                    command=container_data.get("Command", ""),
                    args=[],  # Simplified
                    working_dir=None,  # Simplified
                    user=None  # Simplified
                )
                
                container_infos.append(container_info)
                
                # Apply limit if specified
                if request.limit and len(container_infos) >= request.limit:
                    break
            
            logger.info("Listed containers", 
                       count=len(container_infos),
                       aura_services=len([c for c in container_infos if c.is_aura_service]))
            
            return container_infos
            
        except Exception as e:
            logger.error("Failed to list containers", error=str(e), exc_info=True)
            raise
    
    async def get_container(self, container_id: str) -> Optional[ContainerInfo]:
        """Get detailed information about a specific container."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        try:
            # Use list_containers with filter to get the specific container
            request = ContainerListRequest(
                all=True,
                filters={"id": container_id}
            )
            
            containers = await self.list_containers(request)
            
            if containers:
                return containers[0]
            
            # Try by name if ID didn't work
            request = ContainerListRequest(
                all=True,
                filters={"name": container_id}
            )
            
            containers = await self.list_containers(request)
            return containers[0] if containers else None
            
        except Exception as e:
            logger.error("Failed to get container", container_id=container_id, error=str(e), exc_info=True)
            raise
    
    async def start_container(self, request: ContainerOperationRequest) -> bool:
        """Start a container."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        try:
            loop = asyncio.get_event_loop()
            
            container = await loop.run_in_executor(
                None,
                lambda: self._client.containers.get(request.container_id)
            )
            
            await loop.run_in_executor(None, container.start)
            
            logger.info("Container started", container_id=request.container_id)
            return True
            
        except docker.errors.NotFound:
            logger.error("Container not found", container_id=request.container_id)
            return False
        except Exception as e:
            logger.error("Failed to start container", 
                        container_id=request.container_id, 
                        error=str(e), exc_info=True)
            return False
    
    async def stop_container(self, request: ContainerOperationRequest) -> bool:
        """Stop a container."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        try:
            loop = asyncio.get_event_loop()
            
            container = await loop.run_in_executor(
                None,
                lambda: self._client.containers.get(request.container_id)
            )
            
            await loop.run_in_executor(
                None,
                lambda: container.stop(timeout=request.timeout)
            )
            
            logger.info("Container stopped", container_id=request.container_id)
            return True
            
        except docker.errors.NotFound:
            logger.error("Container not found", container_id=request.container_id)
            return False
        except Exception as e:
            logger.error("Failed to stop container", 
                        container_id=request.container_id, 
                        error=str(e), exc_info=True)
            return False
    
    async def restart_container(self, request: ContainerOperationRequest) -> bool:
        """Restart a container."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        try:
            loop = asyncio.get_event_loop()
            
            container = await loop.run_in_executor(
                None,
                lambda: self._client.containers.get(request.container_id)
            )
            
            await loop.run_in_executor(
                None,
                lambda: container.restart(timeout=request.timeout)
            )
            
            logger.info("Container restarted", container_id=request.container_id)
            return True
            
        except docker.errors.NotFound:
            logger.error("Container not found", container_id=request.container_id)
            return False
        except Exception as e:
            logger.error("Failed to restart container", 
                        container_id=request.container_id, 
                        error=str(e), exc_info=True)
            return False
    
    async def get_container_logs(self, container_id: str, tail: int = 100) -> str:
        """Get container logs."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        try:
            loop = asyncio.get_event_loop()
            
            container = await loop.run_in_executor(
                None,
                lambda: self._client.containers.get(container_id)
            )
            
            logs = await loop.run_in_executor(
                None,
                lambda: container.logs(tail=tail, timestamps=True).decode('utf-8')
            )
            
            return logs
            
        except docker.errors.NotFound:
            logger.error("Container not found", container_id=container_id)
            return ""
        except Exception as e:
            logger.error("Failed to get container logs", 
                        container_id=container_id, 
                        error=str(e), exc_info=True)
            return ""
    
    async def get_container_stats(self, container_id: str) -> Dict[str, Any]:
        """Get container resource statistics."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        try:
            loop = asyncio.get_event_loop()
            
            container = await loop.run_in_executor(
                None,
                lambda: self._client.containers.get(container_id)
            )
            
            # Get stats (single reading, not streaming)
            stats = await loop.run_in_executor(
                None,
                lambda: container.stats(stream=False)
            )
            
            return stats
            
        except docker.errors.NotFound:
            logger.error("Container not found", container_id=container_id)
            return {}
        except Exception as e:
            logger.error("Failed to get container stats", 
                        container_id=container_id, 
                        error=str(e), exc_info=True)
            return {}
    
    async def close(self) -> None:
        """Close Docker client connections."""
        try:
            if self._client:
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, self._client.close)
                
            if self._api_client:
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(None, self._api_client.close)
                
            self._connected = False
            logger.info("Docker client connections closed")
            
        except Exception as e:
            logger.error("Error closing Docker client", error=str(e), exc_info=True)