"""Discovery engine for Docker and MCP server detection."""

import asyncio
import os
import platform
import socket
from typing import Dict, List, Optional, Any
import aiohttp
import structlog

from models.mcp import MCPServerInfo
from ..config import DiscoveryConfig, DockerConfig, MCPConfig
from .interfaces import DiscoveryEngineInterface

logger = structlog.get_logger(__name__)


class DiscoveryEngine(DiscoveryEngineInterface):
    """Discovery engine for Docker and MCP server detection."""
    
    def __init__(self, discovery_config: DiscoveryConfig, docker_config: DockerConfig, mcp_config: MCPConfig):
        self.discovery_config = discovery_config
        self.docker_config = docker_config
        self.mcp_config = mcp_config
        self._last_discovery: Optional[Dict[str, Any]] = None
        
        # Platform-specific Docker socket paths
        self.platform_socket_paths = {
            "Linux": [
                "/var/run/docker.sock",
                "/var/run/docker.sock.raw",
                "/run/docker.sock"
            ],
            "Darwin": [  # macOS
                "/var/run/docker.sock",
                f"{os.path.expanduser('~')}/.docker/run/docker.sock",
                "/Users/Shared/.docker/run/docker.sock"
            ],
            "Windows": [
                "//./pipe/docker_engine",
                "npipe:////./pipe/docker_engine"
            ]
        }
        
        # Common MCP server URLs to check
        self.common_mcp_urls = [
            "http://host.docker.internal:3000",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://docker.for.mac.localhost:3000",
            "http://docker.for.win.localhost:3000"
        ]
    
    async def discover_docker_environment(self) -> Dict[str, Any]:
        """Discover Docker environment information."""
        logger.info("Starting Docker environment discovery")
        
        discovery_result = {
            "platform": platform.system(),
            "architecture": platform.machine(),
            "docker_detected": False,
            "docker_version": None,
            "docker_socket_path": None,
            "docker_socket_accessible": False,
            "docker_daemon_running": False,
            "docker_desktop_detected": False,
            "available_socket_paths": [],
            "error": None,
            "timestamp": asyncio.get_event_loop().time()
        }
        
        try:
            # Get platform-specific socket paths
            current_platform = platform.system()
            socket_paths = self.platform_socket_paths.get(current_platform, [])
            socket_paths.extend(self.discovery_config.docker_socket_paths)
            
            # Remove duplicates while preserving order
            socket_paths = list(dict.fromkeys(socket_paths))
            
            logger.debug("Checking Docker socket paths", paths=socket_paths)
            
            # Check each socket path
            for socket_path in socket_paths:
                if await self._check_docker_socket_path(socket_path):
                    discovery_result["available_socket_paths"].append(socket_path)
                    
                    if not discovery_result["docker_socket_path"]:
                        discovery_result["docker_socket_path"] = socket_path
                        discovery_result["docker_socket_accessible"] = True
            
            # If we found accessible sockets, try to get Docker info
            if discovery_result["docker_socket_accessible"]:
                docker_info = await self._get_docker_daemon_info(discovery_result["docker_socket_path"])
                if docker_info:
                    discovery_result["docker_detected"] = True
                    discovery_result["docker_daemon_running"] = True
                    discovery_result["docker_version"] = docker_info.get("version")
                    discovery_result["docker_desktop_detected"] = self._detect_docker_desktop(docker_info)
            
            self._last_discovery = discovery_result
            
            logger.info("Docker environment discovery completed", 
                       detected=discovery_result["docker_detected"],
                       desktop=discovery_result["docker_desktop_detected"],
                       socket=discovery_result["docker_socket_path"])
            
            return discovery_result
            
        except Exception as e:
            error_msg = f"Docker discovery failed: {str(e)}"
            logger.error("Docker environment discovery failed", error=str(e), exc_info=True)
            discovery_result["error"] = error_msg
            return discovery_result
    
    async def _check_docker_socket_path(self, socket_path: str) -> bool:
        """Check if a Docker socket path is accessible."""
        try:
            # Handle Windows named pipes
            if socket_path.startswith("npipe:") or socket_path.startswith("//./pipe/"):
                # For Windows named pipes, we'll need different logic
                # For now, just check if the path format is correct
                return platform.system() == "Windows"
            
            # Check if socket file exists (Unix sockets)
            if not os.path.exists(socket_path):
                logger.debug("Docker socket does not exist", path=socket_path)
                return False
            
            # Check if socket is accessible
            if not os.access(socket_path, os.R_OK):
                logger.debug("Docker socket is not readable", path=socket_path)
                return False
            
            # Try to connect to socket
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                sock.settimeout(2.0)  # 2 second timeout
                sock.connect(socket_path)
                sock.close()
                logger.debug("Docker socket connection successful", path=socket_path)
                return True
            except socket.error as e:
                logger.debug("Failed to connect to Docker socket", path=socket_path, error=str(e))
                return False
            
        except Exception as e:
            logger.debug("Error checking Docker socket", path=socket_path, error=str(e))
            return False
    
    async def _get_docker_daemon_info(self, socket_path: str) -> Optional[Dict[str, Any]]:
        """Get Docker daemon information via HTTP API."""
        try:
            # Create HTTP connector for Unix socket
            connector = aiohttp.UnixConnector(path=socket_path)
            
            async with aiohttp.ClientSession(
                connector=connector,
                timeout=aiohttp.ClientTimeout(total=5)
            ) as session:
                # Make request to Docker API
                async with session.get("http://localhost/version") as response:
                    if response.status == 200:
                        version_info = await response.json()
                        
                        # Also get system info
                        async with session.get("http://localhost/info") as info_response:
                            if info_response.status == 200:
                                system_info = await info_response.json()
                                
                                return {
                                    "version": version_info.get("Version"),
                                    "api_version": version_info.get("ApiVersion"),
                                    "platform": version_info.get("Os"),
                                    "architecture": version_info.get("Arch"),
                                    "containers": system_info.get("Containers", 0),
                                    "images": system_info.get("Images", 0),
                                    "server_version": system_info.get("ServerVersion"),
                                    "operating_system": system_info.get("OperatingSystem"),
                                    "name": system_info.get("Name"),
                                    "driver": system_info.get("Driver"),
                                    "docker_root_dir": system_info.get("DockerRootDir")
                                }
            
            return None
            
        except Exception as e:
            logger.debug("Failed to get Docker daemon info", socket=socket_path, error=str(e))
            return None
    
    def _detect_docker_desktop(self, docker_info: Dict[str, Any]) -> bool:
        """Detect if this is Docker Desktop based on system information."""
        try:
            # Check operating system string for Docker Desktop indicators
            os_info = docker_info.get("operating_system", "").lower()
            name = docker_info.get("name", "").lower()
            
            # Docker Desktop indicators
            desktop_indicators = [
                "docker desktop",
                "docker for mac",
                "docker for windows",
                "linuxkit",
                "docker-desktop"
            ]
            
            for indicator in desktop_indicators:
                if indicator in os_info or indicator in name:
                    return True
            
            # Check for Docker Desktop specific paths
            docker_root = docker_info.get("docker_root_dir", "")
            if "docker-desktop" in docker_root.lower():
                return True
            
            return False
            
        except Exception as e:
            logger.debug("Error detecting Docker Desktop", error=str(e))
            return False
    
    async def discover_mcp_server(self) -> Optional[MCPServerInfo]:
        """Discover MCP server availability."""
        logger.info("Starting MCP server discovery")
        
        # Combine configured URLs with common URLs
        urls_to_check = list(self.discovery_config.mcp_server_urls)
        urls_to_check.extend(self.common_mcp_urls)
        
        # Remove duplicates while preserving order
        urls_to_check = list(dict.fromkeys(urls_to_check))
        
        logger.debug("Checking MCP server URLs", urls=urls_to_check)
        
        for url in urls_to_check:
            try:
                server_info = await self._check_mcp_server_url(url)
                if server_info:
                    logger.info("MCP server discovered", url=url, name=server_info.name)
                    return server_info
                    
            except Exception as e:
                logger.debug("Failed to check MCP server URL", url=url, error=str(e))
                continue
        
        logger.warning("No MCP server found")
        return None
    
    async def _check_mcp_server_url(self, url: str) -> Optional[MCPServerInfo]:
        """Check if MCP server is available at the given URL."""
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=5)
            ) as session:
                # Try to get server info endpoint
                info_endpoints = [
                    f"{url}/info",
                    f"{url}/server/info",
                    f"{url}/mcp/info",
                    f"{url}/api/info",
                    f"{url}/"
                ]
                
                for endpoint in info_endpoints:
                    try:
                        async with session.get(endpoint) as response:
                            if response.status == 200:
                                try:
                                    data = await response.json()
                                    
                                    # Try to parse as MCP server info
                                    return MCPServerInfo(
                                        name=data.get("name", "Docker MCP Server"),
                                        version=data.get("version", "unknown"),
                                        protocol_version=data.get("protocol_version", "1.0"),
                                        capabilities=data.get("capabilities", []),
                                        endpoints={endpoint: url},
                                        authentication_required=data.get("auth_required", False),
                                        tls_enabled=url.startswith("https://")
                                    )
                                    
                                except Exception:
                                    # If JSON parsing fails, still consider it a valid server
                                    return MCPServerInfo(
                                        name="Docker MCP Server",
                                        version="unknown",
                                        protocol_version="1.0",
                                        capabilities=[],
                                        endpoints={endpoint: url},
                                        authentication_required=False,
                                        tls_enabled=url.startswith("https://")
                                    )
                    
                    except aiohttp.ClientError:
                        continue
                
                return None
                
        except Exception as e:
            logger.debug("Error checking MCP server URL", url=url, error=str(e))
            return None
    
    async def validate_docker_socket(self) -> bool:
        """Validate Docker socket availability."""
        try:
            socket_path = self.docker_config.socket_path
            return await self._check_docker_socket_path(socket_path)
            
        except Exception as e:
            logger.error("Error validating Docker socket", error=str(e), exc_info=True)
            return False
    
    async def validate_mcp_server(self, server_url: str) -> bool:
        """Validate MCP server connectivity."""
        try:
            server_info = await self._check_mcp_server_url(server_url)
            return server_info is not None
            
        except Exception as e:
            logger.error("Error validating MCP server", url=server_url, error=str(e), exc_info=True)
            return False
    
    async def get_discovery_recommendations(self) -> Dict[str, Any]:
        """Get recommendations based on discovery results."""
        if not self._last_discovery:
            await self.discover_docker_environment()
        
        recommendations = {
            "docker_setup": [],
            "mcp_setup": [],
            "container_setup": []
        }
        
        if not self._last_discovery["docker_detected"]:
            recommendations["docker_setup"].extend([
                "Install Docker Desktop from https://www.docker.com/products/docker-desktop",
                "Ensure Docker daemon is running",
                "Verify Docker socket is accessible from containers"
            ])
        
        if not self._last_discovery["docker_socket_accessible"]:
            recommendations["container_setup"].extend([
                "Mount Docker socket in container: -v /var/run/docker.sock:/var/run/docker.sock:ro",
                "Ensure container has permission to access Docker socket",
                "Check Docker socket path in container environment"
            ])
        
        if not self._last_discovery["docker_desktop_detected"]:
            recommendations["mcp_setup"].extend([
                "Install Docker Desktop (required for MCP server)",
                "Enable MCP server in Docker Desktop settings",
                "Verify MCP server is accessible from containers"
            ])
        
        return recommendations
    
    async def get_discovery_status(self) -> Dict[str, Any]:
        """Get current discovery status."""
        if not self._last_discovery:
            await self.discover_docker_environment()
        
        mcp_server = await self.discover_mcp_server()
        
        return {
            "docker": self._last_discovery,
            "mcp_server": {
                "detected": mcp_server is not None,
                "info": mcp_server.dict() if mcp_server else None
            },
            "recommendations": await self.get_discovery_recommendations(),
            "last_updated": self._last_discovery.get("timestamp") if self._last_discovery else None
        }