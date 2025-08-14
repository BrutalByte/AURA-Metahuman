"""Docker fallback mechanisms and socket mounting scenarios."""

import asyncio
import os
import platform
import subprocess
from typing import Dict, List, Optional, Tuple, Any
import structlog
from dataclasses import dataclass
from enum import Enum

from .docker_discovery import DockerEnvironment, DockerSocketType

logger = structlog.get_logger(__name__)


class FallbackStrategy(Enum):
    """Available fallback strategies for Docker access."""
    DIRECT_SOCKET = "direct_socket"
    TCP_CONNECTION = "tcp_connection"
    DOCKER_CONTEXT = "docker_context"
    DOCKER_MACHINE = "docker_machine"
    PODMAN_SOCKET = "podman_socket"
    DEGRADED_MODE = "degraded_mode"


@dataclass
class FallbackOption:
    """Information about a fallback option."""
    strategy: FallbackStrategy
    socket_path: str
    description: str
    priority: int
    requirements: List[str]
    is_available: bool = False
    error_message: Optional[str] = None


class DockerFallbackManager:
    """Manages fallback strategies for Docker socket access."""
    
    def __init__(self):
        self.fallback_options: List[FallbackOption] = []
        self.current_strategy: Optional[FallbackStrategy] = None
        self.platform = platform.system().lower()
    
    async def initialize_fallback_options(self) -> List[FallbackOption]:
        """
        Initialize and test all available fallback options.
        
        Returns:
            List of available fallback options sorted by priority
        """
        logger.info("Initializing Docker fallback options")
        
        # Define fallback options based on platform
        if self.platform == "linux":
            await self._init_linux_fallbacks()
        elif self.platform == "darwin":  # macOS
            await self._init_macos_fallbacks()
        elif self.platform == "windows":
            await self._init_windows_fallbacks()
        else:
            logger.warning("Unknown platform, using generic fallbacks", platform=self.platform)
            await self._init_generic_fallbacks()
        
        # Test availability of each option
        for option in self.fallback_options:
            await self._test_fallback_option(option)
        
        # Sort by priority (lower number = higher priority)
        self.fallback_options.sort(key=lambda x: (not x.is_available, x.priority))
        
        available_count = sum(1 for opt in self.fallback_options if opt.is_available)
        logger.info("Fallback options initialized", 
                   total=len(self.fallback_options), 
                   available=available_count)
        
        return self.fallback_options
    
    async def _init_linux_fallbacks(self):
        """Initialize Linux-specific fallback options."""
        self.fallback_options = [
            FallbackOption(
                strategy=FallbackStrategy.DIRECT_SOCKET,
                socket_path="/var/run/docker.sock",
                description="Standard Docker socket",
                priority=1,
                requirements=["Docker socket mounted in container"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.DIRECT_SOCKET,
                socket_path="/run/docker.sock",
                description="Alternative Docker socket location",
                priority=2,
                requirements=["Docker socket mounted in container"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.TCP_CONNECTION,
                socket_path="tcp://host.docker.internal:2376",
                description="Docker daemon TCP connection (secure)",
                priority=3,
                requirements=["Docker daemon configured for TCP", "TLS certificates"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.TCP_CONNECTION,
                socket_path="tcp://host.docker.internal:2375",
                description="Docker daemon TCP connection (insecure)",
                priority=4,
                requirements=["Docker daemon configured for TCP (insecure)"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.PODMAN_SOCKET,
                socket_path="/run/podman/podman.sock",
                description="Podman socket (Docker-compatible)",
                priority=5,
                requirements=["Podman installed and running"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.DEGRADED_MODE,
                socket_path="",
                description="Degraded mode (limited functionality)",
                priority=10,
                requirements=["None - always available"]
            )
        ]
    
    async def _init_macos_fallbacks(self):
        """Initialize macOS-specific fallback options."""
        self.fallback_options = [
            FallbackOption(
                strategy=FallbackStrategy.DIRECT_SOCKET,
                socket_path="/var/run/docker.sock",
                description="Docker Desktop socket",
                priority=1,
                requirements=["Docker Desktop running", "Socket mounted in container"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.TCP_CONNECTION,
                socket_path="tcp://host.docker.internal:2376",
                description="Docker Desktop TCP connection",
                priority=2,
                requirements=["Docker Desktop configured for TCP access"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.DOCKER_CONTEXT,
                socket_path="desktop-linux",
                description="Docker Desktop context",
                priority=3,
                requirements=["Docker Desktop with context support"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.DEGRADED_MODE,
                socket_path="",
                description="Degraded mode (limited functionality)",
                priority=10,
                requirements=["None - always available"]
            )
        ]
    
    async def _init_windows_fallbacks(self):
        """Initialize Windows-specific fallback options."""
        self.fallback_options = [
            FallbackOption(
                strategy=FallbackStrategy.DIRECT_SOCKET,
                socket_path="//./pipe/docker_engine",
                description="Docker Desktop named pipe",
                priority=1,
                requirements=["Docker Desktop running", "Named pipe accessible"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.TCP_CONNECTION,
                socket_path="tcp://host.docker.internal:2376",
                description="Docker Desktop TCP connection",
                priority=2,
                requirements=["Docker Desktop configured for TCP access"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.DEGRADED_MODE,
                socket_path="",
                description="Degraded mode (limited functionality)",
                priority=10,
                requirements=["None - always available"]
            )
        ]
    
    async def _init_generic_fallbacks(self):
        """Initialize generic fallback options."""
        self.fallback_options = [
            FallbackOption(
                strategy=FallbackStrategy.TCP_CONNECTION,
                socket_path="tcp://localhost:2376",
                description="Local Docker daemon TCP connection",
                priority=1,
                requirements=["Docker daemon configured for TCP access"]
            ),
            FallbackOption(
                strategy=FallbackStrategy.DEGRADED_MODE,
                socket_path="",
                description="Degraded mode (limited functionality)",
                priority=10,
                requirements=["None - always available"]
            )
        ]
    
    async def _test_fallback_option(self, option: FallbackOption):
        """Test if a fallback option is available."""
        try:
            if option.strategy == FallbackStrategy.DEGRADED_MODE:
                # Degraded mode is always available
                option.is_available = True
                return
            
            elif option.strategy == FallbackStrategy.DIRECT_SOCKET:
                # Test socket accessibility
                from .docker_discovery import DockerSocketDetector
                detector = DockerSocketDetector()
                env = await detector._validate_docker_socket(option.socket_path)
                option.is_available = env.is_available
                if not option.is_available:
                    option.error_message = env.error_message
            
            elif option.strategy == FallbackStrategy.TCP_CONNECTION:
                # Test TCP connection
                option.is_available = await self._test_tcp_connection(option.socket_path)
            
            elif option.strategy == FallbackStrategy.DOCKER_CONTEXT:
                # Test Docker context
                option.is_available = await self._test_docker_context(option.socket_path)
            
            elif option.strategy == FallbackStrategy.PODMAN_SOCKET:
                # Test Podman socket
                option.is_available = await self._test_podman_socket(option.socket_path)
            
            else:
                logger.warning("Unknown fallback strategy", strategy=option.strategy)
                option.is_available = False
                option.error_message = "Unknown strategy"
        
        except Exception as e:
            logger.error("Error testing fallback option", 
                        strategy=option.strategy, error=str(e))
            option.is_available = False
            option.error_message = str(e)
    
    async def _test_tcp_connection(self, socket_path: str) -> bool:
        """Test TCP connection to Docker daemon."""
        try:
            # Extract host and port from socket path
            if socket_path.startswith("tcp://"):
                url_part = socket_path[6:]  # Remove tcp://
                if ":" in url_part:
                    host, port = url_part.split(":", 1)
                    port = int(port)
                else:
                    host = url_part
                    port = 2376  # Default secure port
            else:
                return False
            
            # Test connection with timeout
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port),
                timeout=5.0
            )
            
            writer.close()
            await writer.wait_closed()
            return True
            
        except Exception as e:
            logger.debug("TCP connection test failed", 
                        socket_path=socket_path, error=str(e))
            return False
    
    async def _test_docker_context(self, context_name: str) -> bool:
        """Test Docker context availability."""
        try:
            # Run docker context ls to check if context exists
            process = await asyncio.create_subprocess_exec(
                "docker", "context", "ls", "--format", "{{.Name}}",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=10.0)
            
            if process.returncode == 0:
                contexts = stdout.decode().strip().split("\n")
                return context_name in contexts
            else:
                logger.debug("Docker context command failed", 
                           stderr=stderr.decode())
                return False
                
        except Exception as e:
            logger.debug("Docker context test failed", 
                        context=context_name, error=str(e))
            return False
    
    async def _test_podman_socket(self, socket_path: str) -> bool:
        """Test Podman socket availability."""
        try:
            from .docker_discovery import DockerSocketDetector
            detector = DockerSocketDetector()
            
            # Check if socket exists
            if not await detector._check_unix_socket(socket_path):
                return False
            
            # Try to create a client and test connection
            # Note: This would require podman-py or similar library
            # For now, just check socket existence
            return True
            
        except Exception as e:
            logger.debug("Podman socket test failed", 
                        socket_path=socket_path, error=str(e))
            return False
    
    async def get_best_fallback(self) -> Optional[FallbackOption]:
        """
        Get the best available fallback option.
        
        Returns:
            Best available fallback option or None if none available
        """
        if not self.fallback_options:
            await self.initialize_fallback_options()
        
        for option in self.fallback_options:
            if option.is_available:
                logger.info("Selected fallback option", 
                           strategy=option.strategy.value,
                           description=option.description)
                self.current_strategy = option.strategy
                return option
        
        logger.error("No fallback options available")
        return None
    
    async def get_fallback_by_strategy(self, strategy: FallbackStrategy) -> Optional[FallbackOption]:
        """
        Get fallback option by specific strategy.
        
        Args:
            strategy: Desired fallback strategy
            
        Returns:
            Fallback option if available, None otherwise
        """
        if not self.fallback_options:
            await self.initialize_fallback_options()
        
        for option in self.fallback_options:
            if option.strategy == strategy and option.is_available:
                return option
        
        return None
    
    async def create_docker_environment_from_fallback(self, option: FallbackOption) -> DockerEnvironment:
        """
        Create DockerEnvironment from fallback option.
        
        Args:
            option: Fallback option to use
            
        Returns:
            DockerEnvironment configured for the fallback
        """
        if option.strategy == FallbackStrategy.DEGRADED_MODE:
            return DockerEnvironment(
                socket_path="",
                socket_type=DockerSocketType.UNIX_SOCKET,
                is_available=False,
                error_message="Running in degraded mode - Docker access not available"
            )
        
        # For other strategies, validate the socket
        from .docker_discovery import DockerSocketDetector
        detector = DockerSocketDetector()
        
        return await detector._validate_docker_socket(option.socket_path)
    
    async def generate_setup_instructions(self, option: FallbackOption) -> List[str]:
        """
        Generate setup instructions for a fallback option.
        
        Args:
            option: Fallback option to generate instructions for
            
        Returns:
            List of setup instruction steps
        """
        instructions = []
        
        if option.strategy == FallbackStrategy.DIRECT_SOCKET:
            instructions.extend([
                f"To enable {option.description}:",
                "",
                "1. Add Docker socket volume to your docker-compose.yml:",
                "   services:",
                "     docker-mcp-integration:",
                "       volumes:",
                f"         - {option.socket_path}:{option.socket_path}:ro",
                "",
                "2. Ensure Docker daemon is running:",
                "   sudo systemctl start docker",
                "",
                "3. Check socket permissions:",
                f"   ls -la {option.socket_path}",
                f"   sudo chmod 666 {option.socket_path}  # If needed"
            ])
        
        elif option.strategy == FallbackStrategy.TCP_CONNECTION:
            instructions.extend([
                f"To enable {option.description}:",
                "",
                "1. Configure Docker daemon for TCP access:",
                "   Edit /etc/docker/daemon.json:",
                "   {",
                '     "hosts": ["unix:///var/run/docker.sock", "tcp://0.0.0.0:2376"]',
                "   }",
                "",
                "2. Restart Docker daemon:",
                "   sudo systemctl restart docker",
                "",
                "3. Test connection:",
                f"   docker -H {option.socket_path} info"
            ])
        
        elif option.strategy == FallbackStrategy.DOCKER_CONTEXT:
            instructions.extend([
                f"To enable {option.description}:",
                "",
                "1. List available Docker contexts:",
                "   docker context ls",
                "",
                "2. Use the desired context:",
                f"   docker context use {option.socket_path}",
                "",
                "3. Verify context is active:",
                "   docker context show"
            ])
        
        elif option.strategy == FallbackStrategy.PODMAN_SOCKET:
            instructions.extend([
                f"To enable {option.description}:",
                "",
                "1. Install Podman:",
                "   # Ubuntu/Debian:",
                "   sudo apt-get install podman",
                "   # RHEL/CentOS:",
                "   sudo yum install podman",
                "",
                "2. Start Podman socket:",
                "   systemctl --user start podman.socket",
                "",
                "3. Enable Podman socket:",
                "   systemctl --user enable podman.socket"
            ])
        
        elif option.strategy == FallbackStrategy.DEGRADED_MODE:
            instructions.extend([
                "Degraded Mode Information:",
                "",
                "In degraded mode, the following limitations apply:",
                "- No direct Docker container management",
                "- No real-time container metrics",
                "- No container log streaming",
                "- Limited Docker environment awareness",
                "",
                "To enable full functionality, configure one of the other options above."
            ])
        
        return instructions
    
    def get_current_strategy(self) -> Optional[FallbackStrategy]:
        """Get the currently active fallback strategy."""
        return self.current_strategy
    
    async def switch_fallback(self, strategy: FallbackStrategy) -> bool:
        """
        Switch to a different fallback strategy.
        
        Args:
            strategy: Strategy to switch to
            
        Returns:
            True if switch was successful, False otherwise
        """
        option = await self.get_fallback_by_strategy(strategy)
        if option and option.is_available:
            self.current_strategy = strategy
            logger.info("Switched fallback strategy", 
                       strategy=strategy.value,
                       description=option.description)
            return True
        else:
            logger.error("Cannot switch to fallback strategy", 
                        strategy=strategy.value,
                        available=option.is_available if option else False)
            return False