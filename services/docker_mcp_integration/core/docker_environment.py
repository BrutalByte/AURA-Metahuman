"""Docker environment management with discovery and fallback capabilities."""

import asyncio
from typing import Dict, List, Optional, Any, Callable
import structlog
from dataclasses import dataclass, asdict
from datetime import datetime

from .docker_discovery import DockerSocketDetector, DockerEnvironment, DockerSocketType
from .docker_fallback import DockerFallbackManager, FallbackStrategy, FallbackOption

logger = structlog.get_logger(__name__)


@dataclass
class DockerEnvironmentStatus:
    """Complete Docker environment status information."""
    primary_environment: Optional[DockerEnvironment]
    fallback_environment: Optional[DockerEnvironment]
    active_strategy: Optional[FallbackStrategy]
    available_fallbacks: List[FallbackOption]
    container_context: Dict[str, Any]
    compatibility_info: Dict[str, Any]
    troubleshooting_steps: List[str]
    last_updated: datetime
    is_healthy: bool
    error_messages: List[str]


class DockerEnvironmentManager:
    """Manages Docker environment detection, fallback, and monitoring."""
    
    def __init__(self):
        self.detector = DockerSocketDetector()
        self.fallback_manager = DockerFallbackManager()
        
        # Current state
        self.current_environment: Optional[DockerEnvironment] = None
        self.current_strategy: Optional[FallbackStrategy] = None
        self.status_callbacks: List[Callable[[DockerEnvironmentStatus], None]] = []
        
        # Monitoring
        self.is_monitoring = False
        self.monitoring_task: Optional[asyncio.Task] = None
        self.monitoring_interval = 60  # seconds
        
        # Cache
        self._last_status: Optional[DockerEnvironmentStatus] = None
        self._cache_ttl = 30  # seconds
        self._last_cache_update: Optional[datetime] = None
    
    async def initialize(self) -> DockerEnvironmentStatus:
        """
        Initialize Docker environment detection and fallback.
        
        Returns:
            Complete Docker environment status
        """
        logger.info("Initializing Docker environment manager")
        
        try:
            # Detect primary Docker environment
            primary_env = await self.detector.detect_docker_environment()
            
            # Initialize fallback options
            fallback_options = await self.fallback_manager.initialize_fallback_options()
            
            # Determine active environment and strategy
            if primary_env.is_available:
                self.current_environment = primary_env
                self.current_strategy = FallbackStrategy.DIRECT_SOCKET
                logger.info("Primary Docker environment available", 
                           socket_path=primary_env.socket_path)
            else:
                # Try fallback options
                best_fallback = await self.fallback_manager.get_best_fallback()
                if best_fallback:
                    fallback_env = await self.fallback_manager.create_docker_environment_from_fallback(best_fallback)
                    self.current_environment = fallback_env
                    self.current_strategy = best_fallback.strategy
                    logger.info("Using fallback Docker environment", 
                               strategy=best_fallback.strategy.value)
                else:
                    # No options available - use degraded mode
                    degraded_option = FallbackOption(
                        strategy=FallbackStrategy.DEGRADED_MODE,
                        socket_path="",
                        description="Degraded mode",
                        priority=10,
                        requirements=[],
                        is_available=True
                    )
                    self.current_environment = await self.fallback_manager.create_docker_environment_from_fallback(degraded_option)
                    self.current_strategy = FallbackStrategy.DEGRADED_MODE
                    logger.warning("No Docker access available, running in degraded mode")
            
            # Generate complete status
            status = await self._generate_status(primary_env, fallback_options)
            self._last_status = status
            self._last_cache_update = datetime.utcnow()
            
            # Notify callbacks
            await self._notify_status_callbacks(status)
            
            logger.info("Docker environment manager initialized successfully",
                       strategy=self.current_strategy.value if self.current_strategy else "none",
                       is_healthy=status.is_healthy)
            
            return status
            
        except Exception as e:
            logger.error("Failed to initialize Docker environment manager", error=str(e))
            # Return error status
            return DockerEnvironmentStatus(
                primary_environment=None,
                fallback_environment=None,
                active_strategy=None,
                available_fallbacks=[],
                container_context={},
                compatibility_info={},
                troubleshooting_steps=[f"Initialization failed: {str(e)}"],
                last_updated=datetime.utcnow(),
                is_healthy=False,
                error_messages=[str(e)]
            )
    
    async def get_status(self, force_refresh: bool = False) -> DockerEnvironmentStatus:
        """
        Get current Docker environment status.
        
        Args:
            force_refresh: Force refresh of cached status
            
        Returns:
            Current Docker environment status
        """
        # Check cache
        if (not force_refresh and 
            self._last_status and 
            self._last_cache_update and
            (datetime.utcnow() - self._last_cache_update).total_seconds() < self._cache_ttl):
            return self._last_status
        
        # Refresh status
        try:
            primary_env = await self.detector.detect_docker_environment()
            fallback_options = await self.fallback_manager.initialize_fallback_options()
            
            status = await self._generate_status(primary_env, fallback_options)
            self._last_status = status
            self._last_cache_update = datetime.utcnow()
            
            return status
            
        except Exception as e:
            logger.error("Failed to get Docker environment status", error=str(e))
            # Return cached status if available, otherwise error status
            if self._last_status:
                return self._last_status
            else:
                return DockerEnvironmentStatus(
                    primary_environment=None,
                    fallback_environment=None,
                    active_strategy=None,
                    available_fallbacks=[],
                    container_context={},
                    compatibility_info={},
                    troubleshooting_steps=[f"Status check failed: {str(e)}"],
                    last_updated=datetime.utcnow(),
                    is_healthy=False,
                    error_messages=[str(e)]
                )
    
    async def _generate_status(self, primary_env: DockerEnvironment, fallback_options: List[FallbackOption]) -> DockerEnvironmentStatus:
        """Generate complete Docker environment status."""
        error_messages = []
        
        # Get container context
        container_context = {}
        if self.current_environment and self.current_environment.is_available:
            try:
                container_context = await self.detector.get_container_context(self.current_environment)
            except Exception as e:
                error_messages.append(f"Failed to get container context: {str(e)}")
        
        # Get compatibility info
        compatibility_info = {}
        if self.current_environment:
            try:
                compatibility_info = await self.detector.get_docker_version_compatibility(self.current_environment)
            except Exception as e:
                error_messages.append(f"Failed to get compatibility info: {str(e)}")
        
        # Generate troubleshooting steps
        troubleshooting_steps = []
        if self.current_environment:
            try:
                troubleshooting_steps = await self.detector.generate_troubleshooting_guide(self.current_environment)
            except Exception as e:
                error_messages.append(f"Failed to generate troubleshooting guide: {str(e)}")
                troubleshooting_steps = [f"Error generating troubleshooting guide: {str(e)}"]
        
        # Determine health status
        is_healthy = (
            self.current_environment is not None and
            self.current_environment.is_available and
            self.current_strategy != FallbackStrategy.DEGRADED_MODE and
            len(error_messages) == 0
        )
        
        return DockerEnvironmentStatus(
            primary_environment=primary_env,
            fallback_environment=self.current_environment if self.current_environment != primary_env else None,
            active_strategy=self.current_strategy,
            available_fallbacks=fallback_options,
            container_context=container_context,
            compatibility_info=compatibility_info,
            troubleshooting_steps=troubleshooting_steps,
            last_updated=datetime.utcnow(),
            is_healthy=is_healthy,
            error_messages=error_messages
        )
    
    async def switch_strategy(self, strategy: FallbackStrategy) -> bool:
        """
        Switch to a different Docker access strategy.
        
        Args:
            strategy: Strategy to switch to
            
        Returns:
            True if switch was successful
        """
        logger.info("Attempting to switch Docker strategy", 
                   current=self.current_strategy.value if self.current_strategy else "none",
                   target=strategy.value)
        
        try:
            # Get fallback option for the strategy
            option = await self.fallback_manager.get_fallback_by_strategy(strategy)
            if not option or not option.is_available:
                logger.error("Strategy not available", strategy=strategy.value)
                return False
            
            # Create environment from fallback
            new_env = await self.fallback_manager.create_docker_environment_from_fallback(option)
            
            # Update current state
            self.current_environment = new_env
            self.current_strategy = strategy
            
            # Clear cache to force refresh
            self._last_status = None
            self._last_cache_update = None
            
            # Notify callbacks
            status = await self.get_status(force_refresh=True)
            await self._notify_status_callbacks(status)
            
            logger.info("Successfully switched Docker strategy", 
                       strategy=strategy.value,
                       is_healthy=status.is_healthy)
            
            return True
            
        except Exception as e:
            logger.error("Failed to switch Docker strategy", 
                        strategy=strategy.value, error=str(e))
            return False
    
    async def start_monitoring(self):
        """Start continuous monitoring of Docker environment."""
        if self.is_monitoring:
            logger.warning("Docker environment monitoring already running")
            return
        
        logger.info("Starting Docker environment monitoring", 
                   interval=self.monitoring_interval)
        
        self.is_monitoring = True
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
    
    async def stop_monitoring(self):
        """Stop continuous monitoring of Docker environment."""
        if not self.is_monitoring:
            return
        
        logger.info("Stopping Docker environment monitoring")
        
        self.is_monitoring = False
        
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
    
    async def _monitoring_loop(self):
        """Main monitoring loop."""
        try:
            while self.is_monitoring:
                try:
                    # Check current status
                    status = await self.get_status(force_refresh=True)
                    
                    # If current strategy is not healthy, try to find a better one
                    if not status.is_healthy and status.available_fallbacks:
                        for option in status.available_fallbacks:
                            if option.is_available and option.strategy != self.current_strategy:
                                logger.info("Attempting automatic fallback", 
                                           from_strategy=self.current_strategy.value if self.current_strategy else "none",
                                           to_strategy=option.strategy.value)
                                
                                if await self.switch_strategy(option.strategy):
                                    break
                    
                    await asyncio.sleep(self.monitoring_interval)
                    
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error("Error in Docker environment monitoring loop", error=str(e))
                    await asyncio.sleep(self.monitoring_interval)
                    
        except asyncio.CancelledError:
            logger.info("Docker environment monitoring cancelled")
        except Exception as e:
            logger.error("Docker environment monitoring failed", error=str(e))
    
    def add_status_callback(self, callback: Callable[[DockerEnvironmentStatus], None]):
        """Add callback for status changes."""
        self.status_callbacks.append(callback)
    
    def remove_status_callback(self, callback: Callable[[DockerEnvironmentStatus], None]):
        """Remove status change callback."""
        if callback in self.status_callbacks:
            self.status_callbacks.remove(callback)
    
    async def _notify_status_callbacks(self, status: DockerEnvironmentStatus):
        """Notify all status change callbacks."""
        for callback in self.status_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(status)
                else:
                    callback(status)
            except Exception as e:
                logger.error("Error in status callback", error=str(e))
    
    async def get_setup_instructions(self, strategy: Optional[FallbackStrategy] = None) -> List[str]:
        """
        Get setup instructions for a specific strategy or the current one.
        
        Args:
            strategy: Strategy to get instructions for (current if None)
            
        Returns:
            List of setup instruction steps
        """
        target_strategy = strategy or self.current_strategy
        
        if not target_strategy:
            return ["No Docker strategy active. Run initialization first."]
        
        # Get fallback option for the strategy
        option = await self.fallback_manager.get_fallback_by_strategy(target_strategy)
        if not option:
            return [f"Strategy {target_strategy.value} not available."]
        
        return await self.fallback_manager.generate_setup_instructions(option)
    
    async def test_connection(self) -> Dict[str, Any]:
        """
        Test current Docker connection and return detailed results.
        
        Returns:
            Dictionary with test results
        """
        if not self.current_environment:
            return {
                "success": False,
                "error": "No Docker environment configured",
                "timestamp": datetime.utcnow().isoformat()
            }
        
        try:
            # Re-validate current environment
            env = await self.detector._validate_docker_socket(self.current_environment.socket_path)
            
            return {
                "success": env.is_available,
                "socket_path": env.socket_path,
                "socket_type": env.socket_type.value,
                "docker_version": env.docker_version,
                "api_version": env.api_version,
                "platform": env.platform,
                "architecture": env.architecture,
                "swarm_mode": env.is_swarm_mode,
                "error": env.error_message,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert current state to dictionary."""
        return {
            "current_environment": asdict(self.current_environment) if self.current_environment else None,
            "current_strategy": self.current_strategy.value if self.current_strategy else None,
            "is_monitoring": self.is_monitoring,
            "monitoring_interval": self.monitoring_interval,
            "last_cache_update": self._last_cache_update.isoformat() if self._last_cache_update else None
        }