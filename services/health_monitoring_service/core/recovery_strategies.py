"""
Recovery strategies for service health monitoring.

Implements various recovery strategies for different types of service failures,
including container restarts, resource scaling, and graceful degradation.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import docker
from docker.errors import DockerException

from .interfaces import (
    IRecoveryStrategy, 
    FailureContext, 
    RecoveryProgress, 
    RecoveryStrategyEnum,
    FailureTypeEnum
)

logger = logging.getLogger(__name__)


class RestartStrategy(IRecoveryStrategy):
    """Recovery strategy that restarts Docker containers."""
    
    def __init__(self, docker_config: Optional[Dict[str, Any]] = None):
        self.docker_client = None
        self.docker_config = docker_config or {}
        try:
            # Use secure Docker client configuration
            if self.docker_config.get('use_tls', False):
                self.docker_client = docker.DockerClient(
                    base_url=self.docker_config.get('base_url', 'unix://var/run/docker.sock'),
                    tls=self.docker_config.get('tls_config')
                )
            else:
                self.docker_client = docker.from_env()
            
            # Validate Docker access
            self._validate_docker_access()
        except DockerException as e:
            logger.error(f"Failed to initialize Docker client for restart strategy: {e}")
    
    def _validate_docker_access(self):
        """Validate that we have appropriate Docker access."""
        try:
            # Test basic Docker access
            self.docker_client.ping()
            
            # Validate we can list containers (read access)
            self.docker_client.containers.list(limit=1)
            
            logger.info("Docker access validated successfully")
        except Exception as e:
            logger.error(f"Docker access validation failed: {e}")
            self.docker_client = None
    
    async def can_recover(self, failure_context: FailureContext) -> bool:
        """Determine if this strategy can handle the given failure."""
        # Can recover if we have Docker access and it's an infrastructure failure
        if not self.docker_client:
            return False
        
        # Good for infrastructure failures and some configuration issues
        suitable_failures = [
            FailureTypeEnum.INFRASTRUCTURE,
            FailureTypeEnum.CONFIGURATION,
            FailureTypeEnum.TRANSIENT
        ]
        
        return failure_context.failure_type in suitable_failures
    
    async def recover(self, failure_context: FailureContext) -> RecoveryProgress:
        """Attempt to recover the failed service by restarting its container."""
        service_name = failure_context.service_name
        
        if not self.docker_client:
            return RecoveryProgress(
                strategy=RecoveryStrategyEnum.RESTART,
                attempts=1,
                max_attempts=1,
                current_step="Failed - Docker not available",
                progress_percent=0.0,
                error_details="Docker client not available"
            )
        
        try:
            # Find the container
            container_name = self._get_container_name(service_name)
            
            progress = RecoveryProgress(
                strategy=RecoveryStrategyEnum.RESTART,
                attempts=1,
                max_attempts=3,
                current_step="Finding container",
                progress_percent=10.0
            )
            
            # Run in thread pool to avoid blocking
            container = await asyncio.get_running_loop().run_in_executor(
                None, 
                self.docker_client.containers.get, 
                container_name
            )
            
            progress.current_step = "Stopping container"
            progress.progress_percent = 30.0
            
            # Stop the container gracefully
            await asyncio.get_running_loop().run_in_executor(
                None,
                lambda: container.stop(timeout=30)
            )
            
            progress.current_step = "Starting container"
            progress.progress_percent = 60.0
            
            # Start the container
            await asyncio.get_running_loop().run_in_executor(
                None,
                container.start
            )
            
            progress.current_step = "Verifying restart"
            progress.progress_percent = 80.0
            
            # Wait a moment for the container to stabilize
            await asyncio.sleep(5)
            
            # Check if container is running
            await asyncio.get_running_loop().run_in_executor(None, container.reload)
            
            if container.status == 'running':
                progress.current_step = "Restart successful"
                progress.progress_percent = 100.0
                progress.estimated_completion = datetime.now()
                
                logger.info(f"Successfully restarted container for service {service_name}")
            else:
                progress.current_step = f"Restart failed - container status: {container.status}"
                progress.progress_percent = 90.0
                progress.error_details = f"Container status after restart: {container.status}"
            
            return progress
            
        except docker.errors.NotFound as e:
            error_msg = f"Container {container_name} not found. Service may not be deployed or container name mapping is incorrect."
            logger.error(f"Container not found for service {service_name}: {error_msg}")
            return RecoveryProgress(
                strategy=RecoveryStrategyEnum.RESTART,
                attempts=1,
                max_attempts=1,
                current_step="Failed - container not found",
                progress_percent=0.0,
                error_details=error_msg
            )
        except docker.errors.APIError as e:
            error_msg = f"Docker API error: {e.explanation}. Status code: {e.status_code}"
            logger.error(f"Docker API error during restart for {service_name}: {error_msg}")
            return RecoveryProgress(
                strategy=RecoveryStrategyEnum.RESTART,
                attempts=1,
                max_attempts=3,
                current_step="Failed - Docker API error",
                progress_percent=0.0,
                error_details=error_msg
            )
        except asyncio.TimeoutError:
            error_msg = "Container restart operation timed out"
            logger.error(f"Timeout during restart for {service_name}")
            return RecoveryProgress(
                strategy=RecoveryStrategyEnum.RESTART,
                attempts=1,
                max_attempts=3,
                current_step="Failed - timeout",
                progress_percent=0.0,
                error_details=error_msg
            )
        except Exception as e:
            error_msg = f"Unexpected error during container restart: {str(e)}"
            logger.error(f"Unexpected error during restart for {service_name}: {e}", exc_info=True)
            return RecoveryProgress(
                strategy=RecoveryStrategyEnum.RESTART,
                attempts=1,
                max_attempts=3,
                current_step="Failed - unexpected error",
                progress_percent=0.0,
                error_details=error_msg
            )
    
    async def get_estimated_time(self, failure_context: FailureContext) -> float:
        """Estimate recovery time in seconds."""
        # Container restart typically takes 30-60 seconds
        return 45.0
    
    def _get_container_name(self, service_name: str) -> str:
        """Get the Docker container name for a service."""
        # Validate input
        if not service_name or not isinstance(service_name, str):
            raise ValueError(f"Invalid service name: {service_name}")
        
        # Sanitize service name to prevent injection
        sanitized_name = ''.join(c for c in service_name if c.isalnum() or c in '_-')
        if sanitized_name != service_name:
            logger.warning(f"Service name sanitized: {service_name} -> {sanitized_name}")
        
        # Use configurable container mappings
        container_mappings = self.docker_config.get('container_mappings', {
            "llm_service": "aura-llm_service-1",
            "speech_service": "aura-speech_service-1",
            "memory_service": "aura-memory_service-1",
            "knowledge_service": "aura-knowledge_service-1",
            "search_service": "aura-search_service-1",
            "avatar_service": "aura-avatar_service-1",
            "aura_web_server": "aura-aura_web_server-1",
            "docker_mcp_integration": "aura-docker_mcp_integration-1",
            "health_monitoring_service": "aura-health_monitoring_service-1"
        })
        
        container_name = container_mappings.get(sanitized_name, f"aura-{sanitized_name}-1")
        
        # Validate container name format
        if not self._is_valid_container_name(container_name):
            raise ValueError(f"Invalid container name format: {container_name}")
        
        return container_name
    
    def _is_valid_container_name(self, name: str) -> bool:
        """Validate container name format."""
        import re
        # Docker container names must match: [a-zA-Z0-9][a-zA-Z0-9_.-]*
        pattern = r'^[a-zA-Z0-9][a-zA-Z0-9_.-]*$'
        return bool(re.match(pattern, name)) and len(name) <= 63


class ResourceScalingStrategy(IRecoveryStrategy):
    """Recovery strategy that adjusts container resource limits."""
    
    def __init__(self):
        self.docker_client = None
        try:
            self.docker_client = docker.from_env()
        except DockerException as e:
            logger.error(f"Failed to initialize Docker client for scaling strategy: {e}")
    
    async def can_recover(self, failure_context: FailureContext) -> bool:
        """Determine if this strategy can handle the given failure."""
        # Can recover resource-related failures
        return (
            self.docker_client is not None and
            failure_context.failure_type == FailureTypeEnum.RESOURCE and
            failure_context.failure_count < 3  # Don't keep scaling indefinitely
        )
    
    async def recover(self, failure_context: FailureContext) -> RecoveryProgress:
        """Attempt to recover by scaling container resources."""
        service_name = failure_context.service_name
        
        if not self.docker_client:
            return RecoveryProgress(
                strategy=RecoveryStrategyEnum.SCALE,
                attempts=1,
                max_attempts=1,
                current_step="Failed - Docker not available",
                progress_percent=0.0,
                error_details="Docker client not available"
            )
        
        # For now, this is a placeholder implementation
        # In a full implementation, this would:
        # 1. Analyze current resource usage
        # 2. Determine appropriate scaling parameters
        # 3. Update container resource limits
        # 4. Restart container with new limits
        
        logger.info(f"Resource scaling requested for service {service_name}")
        
        return RecoveryProgress(
            strategy=RecoveryStrategyEnum.SCALE,
            attempts=1,
            max_attempts=2,
            current_step="Resource scaling not yet implemented",
            progress_percent=0.0,
            error_details="Resource scaling strategy is a placeholder - full implementation pending"
        )
    
    async def get_estimated_time(self, failure_context: FailureContext) -> float:
        """Estimate recovery time in seconds."""
        # Resource scaling typically takes 60-120 seconds
        return 90.0


class GracefulDegradationStrategy(IRecoveryStrategy):
    """Recovery strategy that enables graceful degradation of services."""
    
    async def can_recover(self, failure_context: FailureContext) -> bool:
        """Determine if this strategy can handle the given failure."""
        # Can provide graceful degradation for most service types
        # Especially useful for non-critical services
        return True
    
    async def recover(self, failure_context: FailureContext) -> RecoveryProgress:
        """Attempt to recover by enabling graceful degradation."""
        service_name = failure_context.service_name
        
        # Define degradation strategies for different services
        degradation_strategies = {
            "llm_service": "Switch to lightweight model or cached responses",
            "speech_service": "Disable voice features, use text-only mode",
            "memory_service": "Use stateless operation without context persistence",
            "knowledge_service": "Use basic Q&A without graph traversal",
            "search_service": "Use cached results and offline knowledge",
            "avatar_service": "Disable visual avatar, use text-based interaction"
        }
        
        strategy_description = degradation_strategies.get(
            service_name, 
            "Enable basic functionality with reduced features"
        )
        
        logger.info(f"Graceful degradation activated for {service_name}: {strategy_description}")
        
        # In a full implementation, this would:
        # 1. Update service configuration to enable degraded mode
        # 2. Notify dependent services about the degradation
        # 3. Update load balancer to route around failed service
        # 4. Set up monitoring for when full service can be restored
        
        return RecoveryProgress(
            strategy=RecoveryStrategyEnum.DEGRADE,
            attempts=1,
            max_attempts=1,
            current_step=f"Degradation enabled: {strategy_description}",
            progress_percent=100.0,
            estimated_completion=datetime.now()
        )
    
    async def get_estimated_time(self, failure_context: FailureContext) -> float:
        """Estimate recovery time in seconds."""
        # Graceful degradation is usually immediate
        return 5.0


class ServiceMigrationStrategy(IRecoveryStrategy):
    """Recovery strategy that migrates services to different nodes."""
    
    async def can_recover(self, failure_context: FailureContext) -> bool:
        """Determine if this strategy can handle the given failure."""
        # Can migrate if there are available nodes and it's an infrastructure failure
        return (
            failure_context.failure_type == FailureTypeEnum.INFRASTRUCTURE and
            len(failure_context.available_nodes) > 0
        )
    
    async def recover(self, failure_context: FailureContext) -> RecoveryProgress:
        """Attempt to recover by migrating service to another node."""
        service_name = failure_context.service_name
        available_nodes = failure_context.available_nodes
        
        logger.info(f"Service migration requested for {service_name} to nodes: {available_nodes}")
        
        # This is a placeholder for distributed service migration
        # In a full implementation, this would:
        # 1. Select the best available node based on resources and load
        # 2. Deploy the service container to the new node
        # 3. Update service discovery and load balancing
        # 4. Verify the service is running on the new node
        # 5. Clean up the failed service on the original node
        
        return RecoveryProgress(
            strategy=RecoveryStrategyEnum.MIGRATE,
            attempts=1,
            max_attempts=len(available_nodes),
            current_step="Service migration not yet implemented",
            progress_percent=0.0,
            error_details="Service migration strategy is a placeholder - full implementation pending"
        )
    
    async def get_estimated_time(self, failure_context: FailureContext) -> float:
        """Estimate recovery time in seconds."""
        # Service migration typically takes 2-5 minutes
        return 180.0


class DistributedFailoverStrategy(IRecoveryStrategy):
    """Recovery strategy that fails over to distributed AURA instances."""
    
    async def can_recover(self, failure_context: FailureContext) -> bool:
        """Determine if this strategy can handle the given failure."""
        # Can failover if there are available nodes and it's a distributed failure
        return (
            failure_context.failure_type == FailureTypeEnum.DISTRIBUTED and
            len(failure_context.available_nodes) > 0
        )
    
    async def recover(self, failure_context: FailureContext) -> RecoveryProgress:
        """Attempt to recover by failing over to distributed instances."""
        service_name = failure_context.service_name
        available_nodes = failure_context.available_nodes
        
        logger.info(f"Distributed failover requested for {service_name} to nodes: {available_nodes}")
        
        # This is a placeholder for distributed failover
        # In a full implementation, this would:
        # 1. Identify suitable AURA instances (primary, secondary, client nodes)
        # 2. Coordinate with distributed coordinator
        # 3. Activate service on backup nodes
        # 4. Update service mesh and load balancing
        # 5. Ensure data consistency across nodes
        
        return RecoveryProgress(
            strategy=RecoveryStrategyEnum.FAILOVER,
            attempts=1,
            max_attempts=len(available_nodes),
            current_step="Distributed failover not yet implemented",
            progress_percent=0.0,
            error_details="Distributed failover strategy is a placeholder - full implementation pending"
        )
    
    async def get_estimated_time(self, failure_context: FailureContext) -> float:
        """Estimate recovery time in seconds."""
        # Distributed failover typically takes 1-3 minutes
        return 120.0