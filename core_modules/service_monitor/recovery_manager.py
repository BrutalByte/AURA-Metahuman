"""
Service Recovery Manager
Handles automatic service recovery with exponential backoff and intelligent retry strategies
"""

import asyncio
import time
import uuid
import subprocess
import docker
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
import structlog

from .models import (
    ServiceState,
    ServiceStatus,
    ServiceFailure,
    FailureType,
    RecoveryAction,
    RecoveryStrategy,
    ServiceMonitorConfig
)

logger = structlog.get_logger(__name__)


class RecoveryStatus(Enum):
    """Recovery operation status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RecoveryOperation:
    """Represents a single recovery operation."""
    
    def __init__(self, service_name: str, failure: ServiceFailure, action: RecoveryAction):
        self.operation_id = str(uuid.uuid4())
        self.service_name = service_name
        self.failure = failure
        self.action = action
        self.status = RecoveryStatus.PENDING
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.error_message: Optional[str] = None
        self.attempt_number = 1
        
    def start(self):
        """Mark recovery as started."""
        self.status = RecoveryStatus.IN_PROGRESS
        self.started_at = datetime.utcnow()
        
    def complete_success(self):
        """Mark recovery as successful."""
        self.status = RecoveryStatus.SUCCESS
        self.completed_at = datetime.utcnow()
        
    def complete_failure(self, error_message: str):
        """Mark recovery as failed."""
        self.status = RecoveryStatus.FAILED
        self.completed_at = datetime.utcnow()
        self.error_message = error_message
        
    def cancel(self):
        """Cancel recovery operation."""
        self.status = RecoveryStatus.CANCELLED
        self.completed_at = datetime.utcnow()
        
    @property
    def duration(self) -> Optional[float]:
        """Get operation duration in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None


class RecoveryManager:
    """Manages automatic service recovery operations."""
    
    def __init__(self):
        self.docker_client: Optional[docker.DockerClient] = None
        self.recovery_strategies: Dict[str, RecoveryStrategy] = {}
        self.active_recoveries: Dict[str, RecoveryOperation] = {}
        self.recovery_history: List[RecoveryOperation] = []
        
        # Recovery state tracking
        self.service_recovery_attempts: Dict[str, int] = {}
        self.service_last_recovery: Dict[str, datetime] = {}
        self.global_recovery_count = 0
        self.max_concurrent_recoveries = 3
        
        # Callbacks
        self.recovery_callbacks: List[Callable[[RecoveryOperation], None]] = []
        
        # Initialize Docker client
        self._initialize_docker_client()
        
    def _initialize_docker_client(self):
        """Initialize Docker client for container operations."""
        try:
            self.docker_client = docker.from_env()
            logger.info("Docker client initialized for recovery operations")
        except Exception as e:
            logger.error("Failed to initialize Docker client", error=str(e))
            self.docker_client = None
    
    def register_service(self, config: ServiceMonitorConfig):
        """Register a service with its recovery strategy."""
        self.recovery_strategies[config.service_name] = config.recovery_strategy
        self.service_recovery_attempts[config.service_name] = 0
        
        logger.info("Service registered for recovery", 
                   service=config.service_name,
                   max_attempts=config.recovery_strategy.max_retry_attempts)
    
    def unregister_service(self, service_name: str):
        """Unregister a service from recovery management."""
        self.recovery_strategies.pop(service_name, None)
        self.service_recovery_attempts.pop(service_name, None)
        self.service_last_recovery.pop(service_name, None)
        
        # Cancel any active recovery
        if service_name in self.active_recoveries:
            self.active_recoveries[service_name].cancel()
            del self.active_recoveries[service_name]
        
        logger.info("Service unregistered from recovery", service=service_name)
    
    async def handle_service_failure(self, service_name: str, failure: ServiceFailure) -> bool:
        """Handle a service failure and attempt recovery."""
        if service_name not in self.recovery_strategies:
            logger.warning("No recovery strategy for service", service=service_name)
            return False
        
        strategy = self.recovery_strategies[service_name]
        
        # Check if we should attempt recovery
        if not self._should_attempt_recovery(service_name, strategy):
            logger.info("Recovery not attempted due to limits", 
                       service=service_name,
                       attempts=self.service_recovery_attempts[service_name],
                       max_attempts=strategy.max_retry_attempts)
            return False
        
        # Check concurrent recovery limit
        if len(self.active_recoveries) >= self.max_concurrent_recoveries:
            logger.warning("Maximum concurrent recoveries reached", 
                          active=len(self.active_recoveries),
                          max_concurrent=self.max_concurrent_recoveries)
            return False
        
        # Start recovery process
        return await self._start_recovery(service_name, failure, strategy)
    
    def _should_attempt_recovery(self, service_name: str, strategy: RecoveryStrategy) -> bool:
        """Check if recovery should be attempted for a service."""
        current_attempts = self.service_recovery_attempts.get(service_name, 0)
        
        # Check max attempts
        if current_attempts >= strategy.max_retry_attempts:
            return False
        
        # Check cooldown period
        last_recovery = self.service_last_recovery.get(service_name)
        if last_recovery:
            cooldown_seconds = strategy.retry_delay_seconds * (2 ** current_attempts)
            cooldown_seconds = min(cooldown_seconds, strategy.max_retry_delay_seconds)
            
            time_since_last = (datetime.utcnow() - last_recovery).total_seconds()
            if time_since_last < cooldown_seconds:
                return False
        
        return True
    
    async def _start_recovery(self, service_name: str, failure: ServiceFailure, 
                            strategy: RecoveryStrategy) -> bool:
        """Start recovery process for a service."""
        # Determine recovery action
        attempt_number = self.service_recovery_attempts.get(service_name, 0) + 1
        action_index = min(attempt_number - 1, len(strategy.recovery_actions) - 1)
        recovery_action = strategy.recovery_actions[action_index]
        
        # Create recovery operation
        operation = RecoveryOperation(service_name, failure, recovery_action)
        operation.attempt_number = attempt_number
        
        # Track recovery
        self.active_recoveries[service_name] = operation
        self.service_recovery_attempts[service_name] = attempt_number
        self.service_last_recovery[service_name] = datetime.utcnow()
        self.global_recovery_count += 1
        
        logger.info("Starting service recovery", 
                   service=service_name,
                   action=recovery_action,
                   attempt=attempt_number,
                   failure_type=failure.failure_type)
        
        # Start recovery operation
        operation.start()
        
        # Notify callbacks
        await self._notify_recovery_callbacks(operation)
        
        # Execute recovery in background
        asyncio.create_task(self._execute_recovery(operation, strategy))
        
        return True
    
    async def _execute_recovery(self, operation: RecoveryOperation, strategy: RecoveryStrategy):
        """Execute the actual recovery operation."""
        try:
            success = False
            
            # Execute recovery action
            if operation.action == RecoveryAction.RESTART:
                success = await self._restart_service(operation.service_name, strategy)
            elif operation.action == RecoveryAction.RECREATE:
                success = await self._recreate_service(operation.service_name, strategy)
            elif operation.action == RecoveryAction.SCALE_UP:
                success = await self._scale_service(operation.service_name, strategy, scale_up=True)
            elif operation.action == RecoveryAction.SCALE_DOWN:
                success = await self._scale_service(operation.service_name, strategy, scale_up=False)
            elif operation.action == RecoveryAction.ROLLBACK:
                success = await self._rollback_service(operation.service_name, strategy)
            elif operation.action == RecoveryAction.MANUAL_INTERVENTION:
                success = await self._request_manual_intervention(operation.service_name, strategy)
            else:
                logger.warning("Unknown recovery action", 
                              service=operation.service_name, 
                              action=operation.action)
                success = False
            
            # Complete operation
            if success:
                operation.complete_success()
                logger.info("Service recovery successful", 
                           service=operation.service_name,
                           action=operation.action,
                           duration=operation.duration)
                
                # Reset recovery attempts on success
                self.service_recovery_attempts[operation.service_name] = 0
            else:
                operation.complete_failure("Recovery action failed")
                logger.error("Service recovery failed", 
                            service=operation.service_name,
                            action=operation.action,
                            attempt=operation.attempt_number)
            
        except Exception as e:
            operation.complete_failure(str(e))
            logger.error("Recovery operation exception", 
                        service=operation.service_name,
                        error=str(e), exc_info=True)
        
        finally:
            # Clean up
            self.active_recoveries.pop(operation.service_name, None)
            self.recovery_history.append(operation)
            
            # Keep only recent history
            if len(self.recovery_history) > 100:
                self.recovery_history = self.recovery_history[-100:]
            
            # Notify callbacks
            await self._notify_recovery_callbacks(operation)
    
    async def _restart_service(self, service_name: str, strategy: RecoveryStrategy) -> bool:
        """Restart a service."""
        try:
            if self.docker_client:
                # Try Docker container restart
                try:
                    container = self.docker_client.containers.get(f"aura-{service_name.replace('_', '-')}")
                    container.restart(timeout=30)
                    
                    # Wait for container to be running
                    await self._wait_for_container_running(container, timeout=60)
                    
                    logger.info("Container restarted successfully", 
                               service=service_name, 
                               container=container.name)
                    return True
                    
                except docker.errors.NotFound:
                    logger.debug("Container not found, trying docker-compose", service=service_name)
                    
                    # Try docker-compose restart
                    result = subprocess.run([
                        "docker-compose", "restart", service_name
                    ], capture_output=True, text=True, timeout=120)
                    
                    if result.returncode == 0:
                        logger.info("Service restarted via docker-compose", service=service_name)
                        return True
                    else:
                        logger.error("Docker-compose restart failed", 
                                   service=service_name, 
                                   error=result.stderr)
                        return False
            
            # If no Docker, try custom recovery script
            if strategy.custom_recovery_script:
                result = subprocess.run([
                    strategy.custom_recovery_script, "restart", service_name
                ], capture_output=True, text=True, timeout=120)
                
                return result.returncode == 0
            
            return False
            
        except Exception as e:
            logger.error("Failed to restart service", 
                        service=service_name, error=str(e), exc_info=True)
            return False
    
    async def _recreate_service(self, service_name: str, strategy: RecoveryStrategy) -> bool:
        """Recreate a service (remove and start fresh)."""
        try:
            if self.docker_client:
                container_name = f"aura-{service_name.replace('_', '-')}"
                
                try:
                    # Stop and remove existing container
                    container = self.docker_client.containers.get(container_name)
                    container.stop(timeout=30)
                    container.remove()
                    
                    logger.info("Container removed", service=service_name, container=container_name)
                    
                except docker.errors.NotFound:
                    logger.debug("Container not found for removal", service=service_name)
                
                # Recreate via docker-compose
                result = subprocess.run([
                    "docker-compose", "up", "-d", "--force-recreate", service_name
                ], capture_output=True, text=True, timeout=180)
                
                if result.returncode == 0:
                    logger.info("Service recreated successfully", service=service_name)
                    return True
                else:
                    logger.error("Service recreation failed", 
                               service=service_name, 
                               error=result.stderr)
                    return False
            
            return False
            
        except Exception as e:
            logger.error("Failed to recreate service", 
                        service=service_name, error=str(e), exc_info=True)
            return False
    
    async def _scale_service(self, service_name: str, strategy: RecoveryStrategy, 
                           scale_up: bool = True) -> bool:
        """Scale a service up or down."""
        try:
            # This is a placeholder for scaling logic
            # In a real implementation, you might:
            # 1. Use docker-compose scale
            # 2. Use Kubernetes scaling
            # 3. Use custom scaling logic
            
            scale_factor = 2 if scale_up else 1
            
            result = subprocess.run([
                "docker-compose", "up", "-d", "--scale", f"{service_name}={scale_factor}"
            ], capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0:
                action = "scaled up" if scale_up else "scaled down"
                logger.info(f"Service {action} successfully", 
                           service=service_name, scale_factor=scale_factor)
                return True
            else:
                logger.error("Service scaling failed", 
                           service=service_name, 
                           error=result.stderr)
                return False
            
        except Exception as e:
            logger.error("Failed to scale service", 
                        service=service_name, error=str(e), exc_info=True)
            return False
    
    async def _rollback_service(self, service_name: str, strategy: RecoveryStrategy) -> bool:
        """Rollback a service to previous version."""
        try:
            # This is a placeholder for rollback logic
            # In a real implementation, you might:
            # 1. Use Docker image tags
            # 2. Use git-based deployments
            # 3. Use backup configurations
            
            logger.info("Rollback not implemented yet", service=service_name)
            return False
            
        except Exception as e:
            logger.error("Failed to rollback service", 
                        service=service_name, error=str(e), exc_info=True)
            return False
    
    async def _request_manual_intervention(self, service_name: str, 
                                         strategy: RecoveryStrategy) -> bool:
        """Request manual intervention for service recovery."""
        try:
            # Log the manual intervention request
            logger.critical("Manual intervention required", 
                           service=service_name,
                           message="Automatic recovery failed, manual intervention needed")
            
            # In a real implementation, you might:
            # 1. Send alerts to administrators
            # 2. Create tickets in issue tracking systems
            # 3. Send notifications via webhooks
            # 4. Update monitoring dashboards
            
            return True  # Always "succeeds" as it's just a notification
            
        except Exception as e:
            logger.error("Failed to request manual intervention", 
                        service=service_name, error=str(e), exc_info=True)
            return False
    
    async def _wait_for_container_running(self, container, timeout: int = 60):
        """Wait for a container to be in running state."""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                container.reload()
                if container.status == 'running':
                    return True
                await asyncio.sleep(2)
            except Exception:
                await asyncio.sleep(2)
        
        raise TimeoutError(f"Container did not start within {timeout} seconds")
    
    async def _notify_recovery_callbacks(self, operation: RecoveryOperation):
        """Notify recovery callbacks."""
        for callback in self.recovery_callbacks:
            try:
                await callback(operation)
            except Exception as e:
                logger.error("Error in recovery callback", 
                           service=operation.service_name, 
                           error=str(e), exc_info=True)
    
    def add_recovery_callback(self, callback: Callable[[RecoveryOperation], None]):
        """Add recovery callback."""
        self.recovery_callbacks.append(callback)
    
    def remove_recovery_callback(self, callback: Callable[[RecoveryOperation], None]):
        """Remove recovery callback."""
        if callback in self.recovery_callbacks:
            self.recovery_callbacks.remove(callback)
    
    def get_active_recoveries(self) -> Dict[str, RecoveryOperation]:
        """Get currently active recovery operations."""
        return self.active_recoveries.copy()
    
    def get_recovery_history(self, service_name: Optional[str] = None, 
                           count: int = 10) -> List[RecoveryOperation]:
        """Get recovery history."""
        history = self.recovery_history
        
        if service_name:
            history = [op for op in history if op.service_name == service_name]
        
        return history[-count:]
    
    def get_recovery_stats(self) -> Dict[str, Any]:
        """Get recovery statistics."""
        total_recoveries = len(self.recovery_history)
        successful_recoveries = len([op for op in self.recovery_history 
                                   if op.status == RecoveryStatus.SUCCESS])
        
        service_stats = {}
        for service_name in self.recovery_strategies.keys():
            service_history = [op for op in self.recovery_history 
                             if op.service_name == service_name]
            service_successful = len([op for op in service_history 
                                    if op.status == RecoveryStatus.SUCCESS])
            
            service_stats[service_name] = {
                "total_recoveries": len(service_history),
                "successful_recoveries": service_successful,
                "success_rate": service_successful / len(service_history) if service_history else 0,
                "current_attempts": self.service_recovery_attempts.get(service_name, 0),
                "last_recovery": self.service_last_recovery.get(service_name)
            }
        
        return {
            "total_recoveries": total_recoveries,
            "successful_recoveries": successful_recoveries,
            "overall_success_rate": successful_recoveries / total_recoveries if total_recoveries else 0,
            "active_recoveries": len(self.active_recoveries),
            "services": service_stats
        }
    
    async def force_recovery(self, service_name: str, action: RecoveryAction) -> bool:
        """Force a recovery operation for a service."""
        if service_name not in self.recovery_strategies:
            logger.error("Cannot force recovery for unregistered service", service=service_name)
            return False
        
        if service_name in self.active_recoveries:
            logger.warning("Recovery already in progress", service=service_name)
            return False
        
        # Create a synthetic failure for forced recovery
        failure = ServiceFailure(
            failure_id=str(uuid.uuid4()),
            service_name=service_name,
            failure_type=FailureType.UNKNOWN,
            error_message="Forced recovery requested"
        )
        
        strategy = self.recovery_strategies[service_name]
        
        # Create and execute recovery operation
        operation = RecoveryOperation(service_name, failure, action)
        operation.attempt_number = self.service_recovery_attempts.get(service_name, 0) + 1
        
        self.active_recoveries[service_name] = operation
        operation.start()
        
        logger.info("Forced recovery started", service=service_name, action=action)
        
        # Execute recovery
        asyncio.create_task(self._execute_recovery(operation, strategy))
        
        return True
    
    def cancel_recovery(self, service_name: str) -> bool:
        """Cancel an active recovery operation."""
        if service_name not in self.active_recoveries:
            return False
        
        operation = self.active_recoveries[service_name]
        operation.cancel()
        
        del self.active_recoveries[service_name]
        self.recovery_history.append(operation)
        
        logger.info("Recovery operation cancelled", service=service_name)
        return True