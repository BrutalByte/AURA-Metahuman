"""Docker environment discovery and socket detection."""

import asyncio
import os
import socket
import stat
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import docker
import structlog
from dataclasses import dataclass
from enum import Enum

logger = structlog.get_logger(__name__)


class DockerSocketType(Enum):
    """Types of Docker socket connections."""
    UNIX_SOCKET = "unix"
    TCP_SOCKET = "tcp"
    NAMED_PIPE = "npipe"  # Windows
    SSH = "ssh"


@dataclass
class DockerEnvironment:
    """Information about detected Docker environment."""
    socket_path: str
    socket_type: DockerSocketType
    is_available: bool
    docker_version: Optional[str] = None
    api_version: Optional[str] = None
    platform: Optional[str] = None
    architecture: Optional[str] = None
    error_message: Optional[str] = None
    permissions_valid: bool = False
    is_swarm_mode: bool = False
    swarm_node_id: Optional[str] = None


class DockerSocketDetector:
    """Detects and validates Docker socket availability from within containers."""
    
    def __init__(self):
        self.common_socket_paths = [
            "/var/run/docker.sock",
            "/var/run/docker.sock.raw",
            "//./pipe/docker_engine",  # Windows named pipe
            "/run/docker.sock",
            "/tmp/docker.sock"
        ]
        
        # Environment variables that might contain Docker socket paths
        self.socket_env_vars = [
            "DOCKER_HOST",
            "DOCKER_SOCKET_PATH",
            "DOCKER_SOCK"
        ]
    
    async def detect_docker_environment(self) -> DockerEnvironment:
        """
        Detect Docker environment and socket availability.
        
        Returns:
            DockerEnvironment with detection results
        """
        logger.info("Starting Docker environment detection")
        
        # Try to detect socket from environment variables first
        socket_path = self._get_socket_from_env()
        
        if socket_path:
            logger.info("Found Docker socket from environment", socket_path=socket_path)
            env = await self._validate_docker_socket(socket_path)
            if env.is_available:
                return env
        
        # Try common socket paths
        for path in self.common_socket_paths:
            logger.debug("Checking Docker socket path", path=path)
            env = await self._validate_docker_socket(path)
            if env.is_available:
                logger.info("Found working Docker socket", path=path)
                return env
        
        # No working socket found
        logger.warning("No working Docker socket found")
        return DockerEnvironment(
            socket_path="",
            socket_type=DockerSocketType.UNIX_SOCKET,
            is_available=False,
            error_message="No accessible Docker socket found"
        )
    
    def _get_socket_from_env(self) -> Optional[str]:
        """Get Docker socket path from environment variables."""
        for env_var in self.socket_env_vars:
            value = os.getenv(env_var)
            if value:
                # Handle DOCKER_HOST format (e.g., unix:///var/run/docker.sock)
                if value.startswith("unix://"):
                    return value[7:]  # Remove unix:// prefix
                elif value.startswith("tcp://"):
                    return value  # Keep full TCP URL
                elif value.startswith("npipe://"):
                    return value  # Keep full named pipe URL
                else:
                    return value
        return None
    
    async def _validate_docker_socket(self, socket_path: str) -> DockerEnvironment:
        """
        Validate a Docker socket path and gather environment information.
        
        Args:
            socket_path: Path to Docker socket
            
        Returns:
            DockerEnvironment with validation results
        """
        socket_type = self._determine_socket_type(socket_path)
        
        env = DockerEnvironment(
            socket_path=socket_path,
            socket_type=socket_type,
            is_available=False
        )
        
        try:
            # Check if socket exists and is accessible
            if socket_type == DockerSocketType.UNIX_SOCKET:
                if not await self._check_unix_socket(socket_path):
                    env.error_message = f"Unix socket {socket_path} not accessible"
                    return env
            
            # Try to connect to Docker daemon
            client = await self._create_docker_client(socket_path)
            if not client:
                env.error_message = f"Failed to create Docker client for {socket_path}"
                return env
            
            # Get Docker daemon information
            try:
                info = await asyncio.get_event_loop().run_in_executor(
                    None, client.info
                )
                version_info = await asyncio.get_event_loop().run_in_executor(
                    None, client.version
                )
                
                env.is_available = True
                env.docker_version = version_info.get("Version")
                env.api_version = version_info.get("ApiVersion")
                env.platform = info.get("OSType")
                env.architecture = info.get("Architecture")
                env.permissions_valid = True
                
                # Check if Docker is in swarm mode
                swarm_info = info.get("Swarm", {})
                env.is_swarm_mode = swarm_info.get("LocalNodeState") == "active"
                if env.is_swarm_mode:
                    env.swarm_node_id = swarm_info.get("NodeID")
                
                logger.info(
                    "Docker environment validated successfully",
                    socket_path=socket_path,
                    docker_version=env.docker_version,
                    api_version=env.api_version,
                    platform=env.platform
                )
                
            except Exception as e:
                env.error_message = f"Failed to get Docker daemon info: {str(e)}"
                logger.error("Failed to get Docker daemon info", error=str(e))
            
            finally:
                client.close()
                
        except Exception as e:
            env.error_message = f"Docker socket validation failed: {str(e)}"
            logger.error("Docker socket validation failed", 
                        socket_path=socket_path, error=str(e))
        
        return env
    
    def _determine_socket_type(self, socket_path: str) -> DockerSocketType:
        """Determine the type of Docker socket."""
        if socket_path.startswith("tcp://") or socket_path.startswith("http://") or socket_path.startswith("https://"):
            return DockerSocketType.TCP_SOCKET
        elif socket_path.startswith("npipe://") or socket_path.startswith("//./pipe/"):
            return DockerSocketType.NAMED_PIPE
        elif socket_path.startswith("ssh://"):
            return DockerSocketType.SSH
        else:
            return DockerSocketType.UNIX_SOCKET
    
    async def _check_unix_socket(self, socket_path: str) -> bool:
        """Check if Unix socket exists and is accessible."""
        try:
            path = Path(socket_path)
            
            # Check if socket file exists
            if not path.exists():
                logger.debug("Socket file does not exist", path=socket_path)
                return False
            
            # Check if it's a socket
            if not stat.S_ISSOCK(path.stat().st_mode):
                logger.debug("Path is not a socket", path=socket_path)
                return False
            
            # Try to connect to the socket
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                sock.settimeout(5.0)  # 5 second timeout
                await asyncio.get_event_loop().run_in_executor(
                    None, sock.connect, socket_path
                )
                logger.debug("Successfully connected to Unix socket", path=socket_path)
                return True
            except (socket.error, OSError) as e:
                logger.debug("Failed to connect to Unix socket", 
                           path=socket_path, error=str(e))
                return False
            finally:
                sock.close()
                
        except Exception as e:
            logger.debug("Error checking Unix socket", 
                        path=socket_path, error=str(e))
            return False
    
    async def _create_docker_client(self, socket_path: str) -> Optional[docker.DockerClient]:
        """Create Docker client for the given socket path."""
        try:
            socket_type = self._determine_socket_type(socket_path)
            
            if socket_type == DockerSocketType.UNIX_SOCKET:
                base_url = f"unix://{socket_path}"
            elif socket_type == DockerSocketType.TCP_SOCKET:
                base_url = socket_path
            elif socket_type == DockerSocketType.NAMED_PIPE:
                base_url = socket_path
            else:
                logger.error("Unsupported socket type", socket_type=socket_type)
                return None
            
            # Create client with timeout
            client = docker.DockerClient(
                base_url=base_url,
                timeout=10,
                version="auto"
            )
            
            # Test the connection with a simple ping
            await asyncio.get_event_loop().run_in_executor(
                None, client.ping
            )
            
            return client
            
        except Exception as e:
            logger.error("Failed to create Docker client", 
                        socket_path=socket_path, error=str(e))
            return None
    
    async def get_docker_version_compatibility(self, env: DockerEnvironment) -> Dict[str, Any]:
        """
        Check Docker version compatibility and supported features.
        
        Args:
            env: Docker environment information
            
        Returns:
            Dictionary with compatibility information
        """
        if not env.is_available or not env.docker_version:
            return {
                "compatible": False,
                "reason": "Docker not available or version unknown"
            }
        
        try:
            # Parse version string (e.g., "20.10.17")
            version_parts = env.docker_version.split(".")
            major = int(version_parts[0])
            minor = int(version_parts[1]) if len(version_parts) > 1 else 0
            
            # Define minimum requirements
            min_major = 20
            min_minor = 10
            
            compatible = (major > min_major) or (major == min_major and minor >= min_minor)
            
            # Check supported features
            features = {
                "buildkit": major >= 18,
                "swarm_mode": major >= 1 and minor >= 12,
                "secrets": major >= 17,
                "configs": major >= 17,
                "multi_stage_builds": major >= 17,
                "health_checks": major >= 1 and minor >= 12,
                "compose_v3": major >= 17,
            }
            
            return {
                "compatible": compatible,
                "version": env.docker_version,
                "api_version": env.api_version,
                "minimum_required": f"{min_major}.{min_minor}",
                "supported_features": features,
                "platform": env.platform,
                "architecture": env.architecture,
                "swarm_mode": env.is_swarm_mode
            }
            
        except (ValueError, IndexError) as e:
            logger.error("Failed to parse Docker version", 
                        version=env.docker_version, error=str(e))
            return {
                "compatible": False,
                "reason": f"Failed to parse version: {env.docker_version}"
            }
    
    async def get_container_context(self, env: DockerEnvironment) -> Dict[str, Any]:
        """
        Get information about the current container context.
        
        Args:
            env: Docker environment information
            
        Returns:
            Dictionary with container context information
        """
        context = {
            "running_in_container": False,
            "container_id": None,
            "container_name": None,
            "is_aura_service": False,
            "aura_network": None,
            "mounted_volumes": [],
            "environment_variables": {}
        }
        
        try:
            # Check if we're running in a container
            if Path("/.dockerenv").exists():
                context["running_in_container"] = True
                logger.info("Detected running inside Docker container")
            
            # Try to get container ID from cgroup
            try:
                with open("/proc/self/cgroup", "r") as f:
                    cgroup_content = f.read()
                    for line in cgroup_content.split("\n"):
                        if "docker" in line and "/" in line:
                            # Extract container ID from cgroup path
                            parts = line.split("/")
                            for part in reversed(parts):
                                if len(part) == 64 and part.isalnum():
                                    context["container_id"] = part[:12]  # Short ID
                                    break
                            break
            except (FileNotFoundError, PermissionError):
                pass
            
            # If we have Docker access, get more detailed container info
            if env.is_available and context["container_id"]:
                client = await self._create_docker_client(env.socket_path)
                if client:
                    try:
                        container = await asyncio.get_event_loop().run_in_executor(
                            None, client.containers.get, context["container_id"]
                        )
                        
                        context["container_name"] = container.name
                        
                        # Check if this is an AURA service
                        labels = container.labels
                        if "aura.service" in labels or "com.docker.compose.project" in labels:
                            context["is_aura_service"] = True
                        
                        # Get network information
                        networks = container.attrs.get("NetworkSettings", {}).get("Networks", {})
                        for network_name in networks:
                            if "aura" in network_name.lower():
                                context["aura_network"] = network_name
                                break
                        
                        # Get mounted volumes
                        mounts = container.attrs.get("Mounts", [])
                        for mount in mounts:
                            context["mounted_volumes"].append({
                                "source": mount.get("Source"),
                                "destination": mount.get("Destination"),
                                "type": mount.get("Type"),
                                "read_only": mount.get("RW", True) is False
                            })
                        
                    except Exception as e:
                        logger.warning("Failed to get detailed container info", error=str(e))
                    finally:
                        client.close()
            
            # Get relevant environment variables
            aura_env_vars = {}
            for key, value in os.environ.items():
                if key.startswith(("AURA_", "DOCKER_", "MCP_")):
                    aura_env_vars[key] = value
            context["environment_variables"] = aura_env_vars
            
        except Exception as e:
            logger.error("Failed to get container context", error=str(e))
        
        return context
    
    async def generate_troubleshooting_guide(self, env: DockerEnvironment) -> List[str]:
        """
        Generate troubleshooting steps based on detection results.
        
        Args:
            env: Docker environment information
            
        Returns:
            List of troubleshooting steps
        """
        steps = []
        
        if not env.is_available:
            steps.append("Docker socket is not accessible. Common solutions:")
            
            if env.socket_type == DockerSocketType.UNIX_SOCKET:
                steps.extend([
                    "1. Ensure Docker socket is mounted in the container:",
                    "   Add to docker-compose.yml:",
                    "   volumes:",
                    "     - /var/run/docker.sock:/var/run/docker.sock:ro",
                    "",
                    "2. Check Docker socket permissions:",
                    "   sudo chmod 666 /var/run/docker.sock",
                    "",
                    "3. Add user to docker group:",
                    "   sudo usermod -aG docker $USER",
                    "",
                    "4. Restart Docker service:",
                    "   sudo systemctl restart docker"
                ])
            
            elif env.socket_type == DockerSocketType.TCP_SOCKET:
                steps.extend([
                    "1. Ensure Docker daemon is configured for TCP access",
                    "2. Check firewall settings for Docker port (usually 2376)",
                    "3. Verify TLS certificates if using secure connection",
                    "4. Test connection: docker -H tcp://host:port info"
                ])
            
            steps.extend([
                "",
                "5. Verify Docker is running:",
                "   docker info",
                "",
                "6. Check container network connectivity:",
                "   ping host.docker.internal  # From inside container"
            ])
        
        elif env.error_message:
            steps.append(f"Docker socket detected but error occurred: {env.error_message}")
            steps.extend([
                "",
                "Troubleshooting steps:",
                "1. Check Docker daemon logs:",
                "   journalctl -u docker.service",
                "",
                "2. Verify Docker API version compatibility",
                "3. Check available disk space and memory",
                "4. Restart Docker daemon if necessary"
            ])
        
        else:
            steps.extend([
                "Docker environment detected successfully!",
                f"Socket: {env.socket_path}",
                f"Version: {env.docker_version}",
                f"API Version: {env.api_version}",
                f"Platform: {env.platform}",
                "",
                "System is ready for Docker MCP integration."
            ])
        
        return steps