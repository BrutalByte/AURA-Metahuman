"""
Recovery Engine - Intelligent service recovery and failover.

Orchestrates recovery strategies based on failure analysis and implements
intelligent decision-making for service recovery with exponential backoff.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set
from dataclasses import dataclass

from .interfaces import (
    FailureContext, 
    RecoveryProgress, 
    RecoveryStrategyEnum,
    FailureTypeEnum,
    IRecoveryStrategy
)
from .recovery_strategies import (
    RestartStrategy,
    ResourceScalingStrategy,
    GracefulDegradationStrategy,
    ServiceMigrationStrategy,
    DistributedFailoverStrategy
)

logger = logging.getLogger(__name__)


@dataclass
class RecoveryAttempt:
    """Record of a recovery attempt."""
    service_name: str
    strategy: RecoveryStrategyEnum
    timestamp: datetime
    success: bool
    duration: float
    error_details: Optional[str] = None


class RecoveryEngine:
    """Intelligent service recovery orchestrator."""
    
    def __init__(self, config_manager, distributed_coordinator):
        self.config_manager = config_manager
        self.distributed_coordinator = distributed_coordinator
        self.logger = logging.getLogger(__name__)
        
        # Recovery strategies
        self.strategies: Dict[RecoveryStrategyEnum, IRecoveryStrategy] = {}
        
        # Recovery tracking
        self.recovery_history: Dict[str, List[RecoveryAttempt]] = {}
        self.active_recoveries: Set[str] = set()
        self.backoff_timers: Dict[str, datetime] = {}
        
        # Configuration
        self.max_recovery_attempts = 3
        self.backoff_base_seconds = 30
        self.backoff_multiplier = 2.0
        self.max_backoff_seconds = 300
    
    async def initialize(self) -> None:
        """Initialize the recovery engine with strategies."""
        self.logger.info("Initializing Recovery Engine...")
        
        # Initialize recovery strategies
        self.strategies = {
            RecoveryStrategyEnum.RESTART: RestartStrategy(),
            RecoveryStrategyEnum.SCALE: ResourceScalingStrategy(),
            RecoveryStrategyEnum.DEGRADE: GracefulDegradationStrategy(),
            RecoveryStrategyEnum.MIGRATE: ServiceMigrationStrategy(),
            RecoveryStrategyEnum.FAILOVER: DistributedFailoverStrategy()
        }
        
        # Load configuration
        self.max_recovery_attempts = await self.config_manager.get_config(
            "recovery.max_attempts", 3
        )
        self.backoff_base_seconds = await self.config_manager.get_config(
            "recovery.backoff_base_seconds", 30
        )
        self.backoff_multiplier = await self.config_manager.get_config(
            "recovery.backoff_multiplier", 2.0
        )
        self.max_backoff_seconds = await self.config_manager.get_config(
            "recovery.max_backoff_seconds", 300
        )
        
        self.logger.info("Recovery Engine initialized with strategies: %s", 
                        list(self.strategies.keys()))
    
    async def recover_service(self, service_name: str, failure_context: FailureContext) -> RecoveryProgress:
        """Attempt to recover a failed service using intelligent strategy selection."""
        
        # Check if recovery is already in progress
        if service_name in self.active_recoveries:
            self.logger.info(f"Recovery already in progress for service: {service_name}")
            return RecoveryProgress(
                strategy=RecoveryStrategyEnum.RESTART,
                attempts=0,
                max_attempts=self.max_recovery_attempts,
                current_step="Recovery already in progress",
                progress_percent=50.0
            )
        
        # Check backoff timer
        if await self._is_in_backoff(service_name):
            backoff_remaining = self._get_backoff_remaining(service_name)
            self.logger.info(f"Service {service_name} is in backoff period, {backoff_remaining:.0f}s remaining")
            return RecoveryProgress(
                strategy=RecoveryStrategyEnum.RESTART,
                attempts=0,
                max_attempts=self.max_recovery_attempts,
                current_step=f"Waiting for backoff period ({backoff_remaining:.0f}s remaining)",
                progress_percent=0.0
            )
        
        # Mark recovery as active
        self.active_recoveries.add(service_name)
        
        try:
            # Analyze failure and select recovery strategy
            strategy = await self._select_recovery_strategy(failure_context)
            
            if not strategy:
                self.logger.warning(f"No suitable recovery strategy found for {service_name}")
                return RecoveryProgress(
                    strategy=RecoveryStrategyEnum.DEGRADE,
                    attempts=1,
                    max_attempts=1,
                    current_step="No recovery strategy available",
                    progress_percent=0.0,
                    error_details="No suitable recovery strategy found"
                )
            
            self.logger.info(f"Selected recovery strategy {strategy} for service {service_name}")
            
            # Execute recovery
            start_time = time.time()
            recovery_progress = await self.strategies[strategy].recover(failure_context)
            duration = time.time() - start_time
            
            # Record recovery attempt
            success = recovery_progress.progress_percent >= 100.0 and not recovery_progress.error_details
            await self._record_recovery_attempt(
                service_name, strategy, success, duration, recovery_progress.error_details
            )
            
            # Set backoff timer if recovery failed
            if not success:
                await self._set_backoff_timer(service_name)
            
            return recovery_progress
            
        except Exception as e:
            self.logger.error(f"Error during recovery for {service_name}: {e}", exc_info=True)
            
            # Record failed attempt
            await self._record_recovery_attempt(
                service_name, RecoveryStrategyEnum.RESTART, False, 0.0, str(e)
            )
            
            # Set backoff timer
            await self._set_backoff_timer(service_name)
            
            return RecoveryProgress(
                strategy=RecoveryStrategyEnum.RESTART,
                attempts=1,
                max_attempts=self.max_recovery_attempts,
                current_step="Recovery failed with error",
                progress_percent=0.0,
                error_details=str(e)
            )
        
        finally:
            # Remove from active recoveries
            self.active_recoveries.discard(service_name)
    
    async def _select_recovery_strategy(self, failure_context: FailureContext) -> Optional[RecoveryStrategyEnum]:
        """Select the best recovery strategy based on failure analysis."""
        
        # Get recovery history for this service
        service_history = self.recovery_history.get(failure_context.service_name, [])
        recent_attempts = [
            attempt for attempt in service_history
            if attempt.timestamp > datetime.now() - timedelta(hours=1)
        ]
        
        # Strategy selection priority based on failure type and history
        strategy_priorities = {
            FailureTypeEnum.TRANSIENT: [
                RecoveryStrategyEnum.RESTART,
                RecoveryStrategyEnum.DEGRADE
            ],
            FailureTypeEnum.RESOURCE: [
                RecoveryStrategyEnum.SCALE,
                RecoveryStrategyEnum.RESTART,
                RecoveryStrategyEnum.MIGRATE,
                RecoveryStrategyEnum.DEGRADE
            ],
            FailureTypeEnum.CONFIGURATION: [
                RecoveryStrategyEnum.RESTART,
                RecoveryStrategyEnum.DEGRADE
            ],
            FailureTypeEnum.INFRASTRUCTURE: [
                RecoveryStrategyEnum.RESTART,
                RecoveryStrategyEnum.MIGRATE,
                RecoveryStrategyEnum.FAILOVER,
                RecoveryStrategyEnum.DEGRADE
            ],
            FailureTypeEnum.DISTRIBUTED: [
                RecoveryStrategyEnum.FAILOVER,
                RecoveryStrategyEnum.MIGRATE,
                RecoveryStrategyEnum.DEGRADE
            ]
        }
        
        # Get priority list for this failure type
        priorities = strategy_priorities.get(failure_context.failure_type, [
            RecoveryStrategyEnum.RESTART,
            RecoveryStrategyEnum.DEGRADE
        ])
        
        # Filter out strategies that have been tried recently and failed
        failed_strategies = {
            attempt.strategy for attempt in recent_attempts
            if not attempt.success
        }
        
        # Select first available strategy that hasn't failed recently
        for strategy in priorities:
            if strategy not in failed_strategies:
                # Check if strategy can handle this failure
                if strategy in self.strategies:
                    can_recover = await self.strategies[strategy].can_recover(failure_context)
                    if can_recover:
                        return strategy
        
        # If all strategies have been tried, fall back to graceful degradation
        return RecoveryStrategyEnum.DEGRADE
    
    async def _record_recovery_attempt(self, service_name: str, strategy: RecoveryStrategyEnum, 
                                     success: bool, duration: float, error_details: Optional[str] = None):
        """Record a recovery attempt for analysis and learning."""
        attempt = RecoveryAttempt(
            service_name=service_name,
            strategy=strategy,
            timestamp=datetime.now(),
            success=success,
            duration=duration,
            error_details=error_details
        )
        
        if service_name not in self.recovery_history:
            self.recovery_history[service_name] = []
        
        self.recovery_history[service_name].append(attempt)
        
        # Keep only recent history (last 24 hours)
        cutoff_time = datetime.now() - timedelta(hours=24)
        self.recovery_history[service_name] = [
            a for a in self.recovery_history[service_name]
            if a.timestamp > cutoff_time
        ]
        
        self.logger.info(f"Recorded recovery attempt for {service_name}: "
                        f"strategy={strategy.value}, success={success}, duration={duration:.1f}s")
    
    async def _is_in_backoff(self, service_name: str) -> bool:
        """Check if a service is in backoff period."""
        if service_name not in self.backoff_timers:
            return False
        
        return datetime.now() < self.backoff_timers[service_name]
    
    def _get_backoff_remaining(self, service_name: str) -> float:
        """Get remaining backoff time in seconds."""
        if service_name not in self.backoff_timers:
            return 0.0
        
        remaining = (self.backoff_timers[service_name] - datetime.now()).total_seconds()
        return max(0.0, remaining)
    
    async def _set_backoff_timer(self, service_name: str):
        """Set exponential backoff timer for a service."""
        # Calculate backoff time based on recent failure count
        service_history = self.recovery_history.get(service_name, [])
        recent_failures = [
            attempt for attempt in service_history
            if not attempt.success and 
            attempt.timestamp > datetime.now() - timedelta(hours=1)
        ]
        
        failure_count = len(recent_failures)
        backoff_seconds = min(
            self.backoff_base_seconds * (self.backoff_multiplier ** failure_count),
            self.max_backoff_seconds
        )
        
        self.backoff_timers[service_name] = datetime.now() + timedelta(seconds=backoff_seconds)
        
        self.logger.info(f"Set backoff timer for {service_name}: {backoff_seconds:.0f}s "
                        f"(failure count: {failure_count})")
    
    async def get_recovery_status(self, service_name: str) -> Dict[str, any]:
        """Get recovery status for a service."""
        history = self.recovery_history.get(service_name, [])
        recent_history = [
            attempt for attempt in history
            if attempt.timestamp > datetime.now() - timedelta(hours=24)
        ]
        
        return {
            "active_recovery": service_name in self.active_recoveries,
            "in_backoff": await self._is_in_backoff(service_name),
            "backoff_remaining": self._get_backoff_remaining(service_name),
            "total_attempts": len(recent_history),
            "successful_attempts": len([a for a in recent_history if a.success]),
            "last_attempt": recent_history[-1].timestamp.isoformat() if recent_history else None,
            "last_success": next(
                (a.timestamp.isoformat() for a in reversed(recent_history) if a.success),
                None
            )
        }
    
    async def get_recovery_statistics(self) -> Dict[str, any]:
        """Get overall recovery statistics."""
        all_attempts = []
        for service_history in self.recovery_history.values():
            all_attempts.extend(service_history)
        
        recent_attempts = [
            attempt for attempt in all_attempts
            if attempt.timestamp > datetime.now() - timedelta(hours=24)
        ]
        
        if not recent_attempts:
            return {
                "total_attempts": 0,
                "success_rate": 0.0,
                "average_duration": 0.0,
                "strategy_effectiveness": {}
            }
        
        successful_attempts = [a for a in recent_attempts if a.success]
        
        # Calculate strategy effectiveness
        strategy_stats = {}
        for strategy in RecoveryStrategyEnum:
            strategy_attempts = [a for a in recent_attempts if a.strategy == strategy]
            if strategy_attempts:
                successful = [a for a in strategy_attempts if a.success]
                strategy_stats[strategy.value] = {
                    "attempts": len(strategy_attempts),
                    "successes": len(successful),
                    "success_rate": len(successful) / len(strategy_attempts),
                    "average_duration": sum(a.duration for a in strategy_attempts) / len(strategy_attempts)
                }
        
        return {
            "total_attempts": len(recent_attempts),
            "successful_attempts": len(successful_attempts),
            "success_rate": len(successful_attempts) / len(recent_attempts),
            "average_duration": sum(a.duration for a in recent_attempts) / len(recent_attempts),
            "active_recoveries": len(self.active_recoveries),
            "services_in_backoff": len(self.backoff_timers),
            "strategy_effectiveness": strategy_stats
        }
    
    async def shutdown(self) -> None:
        """Shutdown the recovery engine."""
        self.logger.info("Shutting down Recovery Engine...")
        
        # Wait for active recoveries to complete (with timeout)
        if self.active_recoveries:
            self.logger.info(f"Waiting for {len(self.active_recoveries)} active recoveries to complete...")
            
            timeout = 60  # 60 second timeout
            start_time = time.time()
            
            while self.active_recoveries and (time.time() - start_time) < timeout:
                await asyncio.sleep(1)
            
            if self.active_recoveries:
                self.logger.warning(f"Shutdown with {len(self.active_recoveries)} recoveries still active")
        
        self.logger.info("Recovery Engine shutdown complete")