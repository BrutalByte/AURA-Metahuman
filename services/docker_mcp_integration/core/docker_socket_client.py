"""Docker socket client for direct Docker API access as MCP fallback."""

import asyncio
import json
import os
import stat
import socket
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
import aiohttp
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class DockerSocketConfig:
    """Configuration for Docker socket client."""
    socket_path: str = "/var/run/docker.sock"
    api_version: str = "v1.41"
    timeout: float = 30.0
    max_retries: int = 3
    retry_delay: float = 1.0
    verify_permissions: bool = True
    enable_tls: bool = False
    tls_cert_path: Optional[str] = None
    tls_key_path: Optional[str] = None
    tls_ca_path: Optional[str] = None


class DockerSocketPermissionError(Exception):
    """Exception raised when Docker socket permissions are insufficient."""
    pass


class DockerSocketConnectionError(Exception):
    """Exception raised when Docker socket connection fails."""
    pass


class DockerSocketClient:
    """Direct Docker socket client for fallback operations."""
    
    def __init__(self, config: DockerSocketConfig):
        self.config = config
        self.connector: Optional[aiohttp.UnixConnector] = None
        self.session: Optional[aiohttp.ClientSession] = None
        self.is_connected = False
        
        # API endpoint base
        self.base_url = f"http://localhost/{self.config.api_version}"
        
        # Connection state
        self.last_connection_check = None
        self.connection_failures = 0
        self.max_connection_failures = 5
    
    async def connect(self) -> bool:
        """Connect to Docker socket."""
        logger.info("Connecting to Docker socket", socket_path=self.config.socket_path)
        
        try:
            # Verify socket permissions
            if self.config.verify_permissions:
                await self._verify_socket_permissions()
            
            # Create Unix socket connector
            self.connector = aiohttp.UnixConnector(
                path=self.config.socket_path,
                timeout=aiohttp.ClientTimeout(total=self.config.timeout)
            )
            
            # Create HTTP session
            self.session = aiohttp.ClientSession(
                connector=self.connector,
                timeout=aiohttp.ClientTimeout(total=self.config.timeout)
            )
            
            # Test connection with ping
            if await self._test_connection():
                self.is_connected = True
                self.connection_failures = 0
                self.last_connection_check = datetime.utcnow()
                
                logger.info("Docker socket connection established successfully")
                return True
            else:
                await self._cleanup_connection()
                return False
        
        except Exception as e:
            logger.error("Failed to connect to Docker socket", error=str(e))
            await self._cleanup_connection()
            self.connection_failures += 1
            return False
    
    async def disconnect(self):
        """Disconnect from Docker socket."""
        logger.info("Disconnecting from Docker socket")
        
        await self._cleanup_connection()
        self.is_connected = False
        
        logger.info("Docker socket disconnected")
    
    async def _cleanup_connection(self):
        """Clean up connection resources."""
        if self.session:
            await self.session.close()
            self.session = None
        
        if self.connector:
            await self.connector.close()
            self.connector = None
    
    async def _verify_socket_permissions(self):
        """Verify Docker socket permissions and accessibility."""
        socket_path = Path(self.config.socket_path)
        
        # Check if socket exists
        if not socket_path.exists():
            raise DockerSocketPermissionError(
                f"Docker socket not found: {self.config.socket_path}"
            )
        
        # Check if it's a socket
        if not stat.S_ISSOCK(socket_path.stat().st_mode):
            raise DockerSocketPermissionError(
                f"Path is not a socket: {self.config.socket_path}"
            )
        
        # Check read/write permissions
        if not os.access(self.config.socket_path, os.R_OK | os.W_OK):
            raise DockerSocketPermissionError(
                f"Insufficient permissions for Docker socket: {self.config.socket_path}. "
                f"Ensure the socket is mounted with proper permissions in the container."
            )
        
        # Test socket connectivity
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(5.0)
            sock.connect(self.config.socket_path)
            sock.close()
        except (socket.error, OSError) as e:
            raise DockerSocketConnectionError(
                f"Cannot connect to Docker socket: {e}. "
                f"Ensure Docker daemon is running and socket is accessible."
            )
        
        logger.debug("Docker socket permissions verified successfully")
    
    async def _test_connection(self) -> bool:
        """Test Docker socket connection with ping."""
        try:
            response = await self._make_request("GET", "/_ping")
            return response.get("status") == 200
        except Exception as e:
            logger.error("Docker socket connection test failed", error=str(e))
            return False
    
    async def _make_request(
        self, 
        method: str, 
        endpoint: str, 
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """Make HTTP request to Docker API."""
        
        if not self.is_connected or not self.session:
            raise DockerSocketConnectionError("Not connected to Docker socket")
        
        url = f"{self.base_url}{endpoint}"
        
        # Default headers
        request_headers = {"Content-Type": "application/json"}
        if headers:
            request_headers.update(headers)
        
        try:
            async with self.session.request(
                method=method,
                url=url,
                params=params,
                json=json_data,
                headers=request_headers
            ) as response:
                
                # Handle different response types
                content_type = response.headers.get("Content-Type", "")
                
                if "application/json" in content_type:
                    data = await response.json()
                elif "text/plain" in content_type:
                    text = await response.text()
                    data = {"text": text}
                else:
                    # For binary or other content types
                    data = {"content": await response.read()}
                
                return {
                    "status": response.status,
                    "headers": dict(response.headers),
                    "data": data
                }
        
        except Exception as e:
            logger.error("Docker API request failed", 
                        method=method, endpoint=endpoint, error=str(e))
            raise DockerSocketConnectionError(f"Request failed: {e}")
    
    # Container operations
    
    async def list_containers(
        self, 
        all: bool = False, 
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List Docker containers."""
        
        params = {"all": "true" if all else "false"}
        
        if filters:
            # Convert filters to Docker API format
            filter_params = {}
            for key, value in filters.items():
                if isinstance(value, list):
                    filter_params[key] = value
                else:
                    filter_params[key] = [str(value)]
            
            params["filters"] = json.dumps(filter_params)
        
        response = await self._make_request("GET", "/containers/json", params=params)
        
        if response["status"] == 200:
            return response["data"]
        else:
            raise DockerSocketConnectionError(
                f"Failed to list containers: HTTP {response['status']}"
            )
    
    async def inspect_container(self, container_id: str) -> Dict[str, Any]:
        """Inspect a Docker container."""
        
        response = await self._make_request("GET", f"/containers/{container_id}/json")
        
        if response["status"] == 200:
            return response["data"]
        elif response["status"] == 404:
            raise DockerSocketConnectionError(f"Container not found: {container_id}")
        else:
            raise DockerSocketConnectionError(
                f"Failed to inspect container: HTTP {response['status']}"
            )
    
    async def start_container(self, container_id: str) -> bool:
        """Start a Docker container."""
        
        response = await self._make_request("POST", f"/containers/{container_id}/start")
        
        if response["status"] == 204:
            return True
        elif response["status"] == 304:
            # Container already started
            return True
        elif response["status"] == 404:
            raise DockerSocketConnectionError(f"Container not found: {container_id}")
        else:
            raise DockerSocketConnectionError(
                f"Failed to start container: HTTP {response['status']}"
            )
    
    async def stop_container(self, container_id: str, timeout: int = 10) -> bool:
        """Stop a Docker container."""
        
        params = {"t": timeout}
        response = await self._make_request(
            "POST", f"/containers/{container_id}/stop", params=params
        )
        
        if response["status"] == 204:
            return True
        elif response["status"] == 304:
            # Container already stopped
            return True
        elif response["status"] == 404:
            raise DockerSocketConnectionError(f"Container not found: {container_id}")
        else:
            raise DockerSocketConnectionError(
                f"Failed to stop container: HTTP {response['status']}"
            )
    
    async def restart_container(self, container_id: str, timeout: int = 10) -> bool:
        """Restart a Docker container."""
        
        params = {"t": timeout}
        response = await self._make_request(
            "POST", f"/containers/{container_id}/restart", params=params
        )
        
        if response["status"] == 204:
            return True
        elif response["status"] == 404:
            raise DockerSocketConnectionError(f"Container not found: {container_id}")
        else:
            raise DockerSocketConnectionError(
                f"Failed to restart container: HTTP {response['status']}"
            )
    
    async def get_container_logs(
        self, 
        container_id: str,
        follow: bool = False,
        tail: Optional[int] = None,
        since: Optional[str] = None,
        timestamps: bool = False,
        stdout: bool = True,
        stderr: bool = True
    ) -> str:
        """Get container logs."""
        
        params = {
            "follow": "true" if follow else "false",
            "stdout": "true" if stdout else "false",
            "stderr": "true" if stderr else "false",
            "timestamps": "true" if timestamps else "false"
        }
        
        if tail is not None:
            params["tail"] = str(tail)
        
        if since:
            params["since"] = since
        
        response = await self._make_request(
            "GET", f"/containers/{container_id}/logs", params=params
        )
        
        if response["status"] == 200:
            # Handle different response formats
            data = response["data"]
            if isinstance(data, dict) and "text" in data:
                return data["text"]
            elif isinstance(data, dict) and "content" in data:
                # Decode binary content
                return data["content"].decode("utf-8", errors="replace")
            else:
                return str(data)
        elif response["status"] == 404:
            raise DockerSocketConnectionError(f"Container not found: {container_id}")
        else:
            raise DockerSocketConnectionError(
                f"Failed to get container logs: HTTP {response['status']}"
            )
    
    # Image operations
    
    async def list_images(
        self, 
        all: bool = False, 
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List Docker images."""
        
        params = {"all": "true" if all else "false"}
        
        if filters:
            filter_params = {}
            for key, value in filters.items():
                if isinstance(value, list):
                    filter_params[key] = value
                else:
                    filter_params[key] = [str(value)]
            
            params["filters"] = json.dumps(filter_params)
        
        response = await self._make_request("GET", "/images/json", params=params)
        
        if response["status"] == 200:
            return response["data"]
        else:
            raise DockerSocketConnectionError(
                f"Failed to list images: HTTP {response['status']}"
            )
    
    async def inspect_image(self, image_id: str) -> Dict[str, Any]:
        """Inspect a Docker image."""
        
        response = await self._make_request("GET", f"/images/{image_id}/json")
        
        if response["status"] == 200:
            return response["data"]
        elif response["status"] == 404:
            raise DockerSocketConnectionError(f"Image not found: {image_id}")
        else:
            raise DockerSocketConnectionError(
                f"Failed to inspect image: HTTP {response['status']}"
            )
    
    # Network operations
    
    async def list_networks(
        self, 
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """List Docker networks."""
        
        params = {}
        
        if filters:
            filter_params = {}
            for key, value in filters.items():
                if isinstance(value, list):
                    filter_params[key] = value
                else:
                    filter_params[key] = [str(value)]
            
            params["filters"] = json.dumps(filter_params)
        
        response = await self._make_request("GET", "/networks", params=params)
        
        if response["status"] == 200:
            return response["data"]
        else:
            raise DockerSocketConnectionError(
                f"Failed to list networks: HTTP {response['status']}"
            )
    
    async def inspect_network(self, network_id: str) -> Dict[str, Any]:
        """Inspect a Docker network."""
        
        response = await self._make_request("GET", f"/networks/{network_id}")
        
        if response["status"] == 200:
            return response["data"]
        elif response["status"] == 404:
            raise DockerSocketConnectionError(f"Network not found: {network_id}")
        else:
            raise DockerSocketConnectionError(
                f"Failed to inspect network: HTTP {response['status']}"
            )
    
    # Volume operations
    
    async def list_volumes(
        self, 
        filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """List Docker volumes."""
        
        params = {}
        
        if filters:
            filter_params = {}
            for key, value in filters.items():
                if isinstance(value, list):
                    filter_params[key] = value
                else:
                    filter_params[key] = [str(value)]
            
            params["filters"] = json.dumps(filter_params)
        
        response = await self._make_request("GET", "/volumes", params=params)
        
        if response["status"] == 200:
            return response["data"]
        else:
            raise DockerSocketConnectionError(
                f"Failed to list volumes: HTTP {response['status']}"
            )
    
    async def inspect_volume(self, volume_name: str) -> Dict[str, Any]:
        """Inspect a Docker volume."""
        
        response = await self._make_request("GET", f"/volumes/{volume_name}")
        
        if response["status"] == 200:
            return response["data"]
        elif response["status"] == 404:
            raise DockerSocketConnectionError(f"Volume not found: {volume_name}")
        else:
            raise DockerSocketConnectionError(
                f"Failed to inspect volume: HTTP {response['status']}"
            )
    
    # System operations
    
    async def get_system_info(self) -> Dict[str, Any]:
        """Get Docker system information."""
        
        response = await self._make_request("GET", "/info")
        
        if response["status"] == 200:
            return response["data"]
        else:
            raise DockerSocketConnectionError(
                f"Failed to get system info: HTTP {response['status']}"
            )
    
    async def get_version(self) -> Dict[str, Any]:
        """Get Docker version information."""
        
        response = await self._make_request("GET", "/version")
        
        if response["status"] == 200:
            return response["data"]
        else:
            raise DockerSocketConnectionError(
                f"Failed to get version: HTTP {response['status']}"
            )
    
    async def ping(self) -> bool:
        """Ping Docker daemon."""
        
        try:
            response = await self._make_request("GET", "/_ping")
            return response["status"] == 200
        except Exception:
            return False
    
    # Health and status methods
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform comprehensive health check."""
        
        health_info = {
            "connected": self.is_connected,
            "socket_path": self.config.socket_path,
            "api_version": self.config.api_version,
            "connection_failures": self.connection_failures,
            "last_connection_check": self.last_connection_check.isoformat() if self.last_connection_check else None
        }
        
        if self.is_connected:
            try:
                # Test ping
                ping_success = await self.ping()
                health_info["ping_successful"] = ping_success
                
                if ping_success:
                    # Get basic system info
                    version_info = await self.get_version()
                    health_info["docker_version"] = version_info.get("Version")
                    health_info["api_version"] = version_info.get("ApiVersion")
                    
                    # Test basic operations
                    containers = await self.list_containers()
                    health_info["containers_accessible"] = True
                    health_info["container_count"] = len(containers)
                else:
                    health_info["ping_successful"] = False
            
            except Exception as e:
                health_info["ping_successful"] = False
                health_info["error"] = str(e)
        
        return health_info
    
    def get_connection_info(self) -> Dict[str, Any]:
        """Get connection information."""
        
        return {
            "socket_path": self.config.socket_path,
            "api_version": self.config.api_version,
            "timeout": self.config.timeout,
            "connected": self.is_connected,
            "connection_failures": self.connection_failures,
            "max_connection_failures": self.max_connection_failures,
            "verify_permissions": self.config.verify_permissions,
            "last_connection_check": self.last_connection_check.isoformat() if self.last_connection_check else None
        }