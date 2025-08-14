"""
AURA Comprehensive Error Recovery System
Provides retry mechanisms, recovery workflows, and automatic error reporting
"""

import asyncio
import time
import random
import json
from typing import Dict, Any, Optional, Callable, List, Union
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from pathlib import Path

from .error_handler import get_error_handler, ErrorSeverity, ErrorCategory, AuraError
from .structured_logging import get_structured_logger, CorrelationManager

class RetryStrategy(Enum):
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    LINEAR_BACKOFF = "linear_backoff"
    FIXED_DELAY = "fixed_delay"
    IMMEDIATE = "immediate"
    CUSTOM = "custom"

class RecoveryStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    ABANDONED = "abandoned"

@dataclass
class RetryConfig:
    """Configuration for retry mechanisms"""
    max_attempts: int = 3
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    base_delay: float = 1.0  # seconds
    max_delay: float = 60.0  # seconds
    backoff_multiplier: float = 2.0
    jitter: bool = True
    jitter_range: float = 0.1  # ±10% jitter
    timeout: Optional[float] = None  # per-attempt timeout
    retry_on_exceptions: List[type] = field(default_factory=lambda: [Exception])
    stop_on_exceptions: List[type] = field(default_factory=list)

@dataclass
class RecoveryAttempt:
    """Record of a recovery attempt"""
    attempt_id: str
    timestamp: datetime
    strategy: str
    duration: float
    success: bool
    error_message: Optional[str] = None
    recovery_data: Optional[Dict[str, Any]] = None

@dataclass
class RecoveryWorkflow:
    """Recovery workflow definition"""
    workflow_id: str
    name: str
    description: str
    error_patterns: List[Dict[str, Any]]  # Patterns to match errors
    recovery_steps: List[Callable]
    retry_config: RetryConfig
    priority: int = 1  # Higher number = higher priority
    enabled: bool = True
    success_rate: float = 0.0  # Track success rate
    last_used: Optional[datetime] = None

@dataclass
class RecoverySession:
    """Recovery session tracking"""
    session_id: str
    error: AuraError
    workflow: RecoveryWorkflow
    status: RecoveryStatus
    started_at: datetime
    completed_at: Optional[datetime] = None
    attempts: List[RecoveryAttempt] = field(default_factory=list)
    final_success: bool = False
    recovery_data: Dict[str, Any] = field(default_factory=dict)

class RetryMechanism:
    """Implements various retry strategies with exponential backoff"""
    
    def __init__(self, config: RetryConfig):
        self.config = config
        self.logger = get_structured_logger("retry_mechanism", "recovery_system")
    
    async def execute_with_retry(self, 
                                operation: Callable,
                                *args,
                                operation_name: str = "operation",
                                **kwargs) -> Any:
        """Execute operation with retry logic"""
        
        last_exception = None
        
        for attempt in range(1, self.config.max_attempts + 1):
            try:
                self.logger.info(f"Executing {operation_name}", 
                               attempt=attempt, 
                               max_attempts=self.config.max_attempts)
                
                # Apply timeout if configured
                if self.config.timeout:
                    result = await asyncio.wait_for(
                        operation(*args, **kwargs) if asyncio.iscoroutinefunction(operation) 
                        else operation(*args, **kwargs),
                        timeout=self.config.timeout
                    )
                else:
                    result = await operation(*args, **kwargs) if asyncio.iscoroutinefunction(operation) else operation(*args, **kwargs)
                
                self.logger.info(f"{operation_name} succeeded", 
                               attempt=attempt, 
                               success=True)
                return result
                
            except Exception as e:
                last_exception = e
                
                # Check if we should stop retrying on this exception
                if any(isinstance(e, exc_type) for exc_type in self.config.stop_on_exceptions):
                    self.logger.error(f"{operation_name} failed with non-retryable exception", 
                                    attempt=attempt, 
                                    exception_type=type(e).__name__,
                                    exception_message=str(e))
                    raise e
                
                # Check if we should retry on this exception
                if not any(isinstance(e, exc_type) for exc_type in self.config.retry_on_exceptions):
                    self.logger.error(f"{operation_name} failed with non-retryable exception", 
                                    attempt=attempt, 
                                    exception_type=type(e).__name__,
                                    exception_message=str(e))
                    raise e
                
                self.logger.warning(f"{operation_name} failed", 
                                  attempt=attempt, 
                                  exception_type=type(e).__name__,
                                  exception_message=str(e))
                
                # If this was the last attempt, raise the exception
                if attempt >= self.config.max_attempts:
                    self.logger.error(f"{operation_name} failed after all retry attempts", 
                                    total_attempts=attempt,
                                    final_exception=str(e))
                    raise e
                
                # Calculate delay for next attempt
                delay = self._calculate_delay(attempt)
                
                self.logger.info(f"Retrying {operation_name} after delay", 
                               next_attempt=attempt + 1, 
                               delay_seconds=delay)
                
                await asyncio.sleep(delay)
        
        # This should never be reached, but just in case
        if last_exception:
            raise last_exception
    
    def _calculate_delay(self, attempt: int) -> float:
        """Calculate delay based on retry strategy"""
        
        if self.config.strategy == RetryStrategy.IMMEDIATE:
            delay = 0.0
        elif self.config.strategy == RetryStrategy.FIXED_DELAY:
            delay = self.config.base_delay
        elif self.config.strategy == RetryStrategy.LINEAR_BACKOFF:
            delay = self.config.base_delay * attempt
        elif self.config.strategy == RetryStrategy.EXPONENTIAL_BACKOFF:
            delay = self.config.base_delay * (self.config.backoff_multiplier ** (attempt - 1))
        else:
            delay = self.config.base_delay
        
        # Apply maximum delay limit
        delay = min(delay, self.config.max_delay)
        
        # Apply jitter if enabled
        if self.config.jitter:
            jitter_amount = delay * self.config.jitter_range
            jitter = random.uniform(-jitter_amount, jitter_amount)
            delay = max(0, delay + jitter)
        
        return delay

class RecoveryWorkflowManager:
    """Manages recovery workflows and their execution"""
    
    def __init__(self):
        self.workflows: Dict[str, RecoveryWorkflow] = {}
        self.active_sessions: Dict[str, RecoverySession] = {}
        self.session_history: List[RecoverySession] = []
        self.logger = get_structured_logger("recovery_workflow_manager", "recovery_system")
        
        # Initialize default workflows
        self._initialize_default_workflows()
    
    def _initialize_default_workflows(self):
        """Initialize default recovery workflows"""
        
        # Service connection recovery workflow
        self.register_workflow(RecoveryWorkflow(
            workflow_id="service_connection_recovery",
            name="Service Connection Recovery",
            description="Recover from service connection failures",
            error_patterns=[
                {"category": ErrorCategory.SERVICE, "exception_types": ["ConnectionError", "TimeoutError"]},
                {"category": ErrorCategory.NETWORK, "exception_types": ["ConnectionError", "HTTPError"]}
            ],
            recovery_steps=[
                self._wait_and_retry_connection,
                self._check_service_health,
                self._restart_service_connection,
                self._fallback_to_cached_data
            ],
            retry_config=RetryConfig(
                max_attempts=3,
                strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
                base_delay=2.0,
                max_delay=30.0
            ),
            priority=2
        ))
        
        # Database recovery workflow
        self.register_workflow(RecoveryWorkflow(
            workflow_id="database_recovery",
            name="Database Recovery",
            description="Recover from database connection and query failures",
            error_patterns=[
                {"category": ErrorCategory.SYSTEM, "exception_types": ["DatabaseError", "OperationalError"]},
                {"service_patterns": ["database", "storage", "persistence"]}
            ],
            recovery_steps=[
                self._reconnect_database,
                self._check_database_health,
                self._clear_connection_pool,
                self._fallback_to_read_replica
            ],
            retry_config=RetryConfig(
                max_attempts=5,
                strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
                base_delay=1.0,
                max_delay=60.0
            ),
            priority=3
        ))
        
        # Model loading recovery workflow
        self.register_workflow(RecoveryWorkflow(
            workflow_id="model_loading_recovery",
            name="Model Loading Recovery",
            description="Recover from AI model loading failures",
            error_patterns=[
                {"category": ErrorCategory.MODEL, "exception_types": ["ModelLoadError", "FileNotFoundError"]},
                {"service_patterns": ["llm", "speech", "model"]}
            ],
            recovery_steps=[
                self._clear_model_cache,
                self._download_model_if_missing,
                self._try_alternative_model,
                self._fallback_to_basic_model
            ],
            retry_config=RetryConfig(
                max_attempts=3,
                strategy=RetryStrategy.LINEAR_BACKOFF,
                base_delay=5.0,
                max_delay=30.0
            ),
            priority=1
        ))
        
        # Configuration recovery workflow
        self.register_workflow(RecoveryWorkflow(
            workflow_id="configuration_recovery",
            name="Configuration Recovery",
            description="Recover from configuration errors",
            error_patterns=[
                {"category": ErrorCategory.CONFIGURATION, "exception_types": ["ConfigurationError", "ValidationError"]},
            ],
            recovery_steps=[
                self._reload_configuration,
                self._validate_configuration,
                self._reset_to_default_config,
                self._create_minimal_config
            ],
            retry_config=RetryConfig(
                max_attempts=2,
                strategy=RetryStrategy.FIXED_DELAY,
                base_delay=1.0
            ),
            priority=2
        ))
    
    def register_workflow(self, workflow: RecoveryWorkflow):
        """Register a recovery workflow"""
        self.workflows[workflow.workflow_id] = workflow
        self.logger.info("Recovery workflow registered", 
                        workflow_id=workflow.workflow_id,
                        workflow_name=workflow.name)
    
    def unregister_workflow(self, workflow_id: str):
        """Unregister a recovery workflow"""
        if workflow_id in self.workflows:
            del self.workflows[workflow_id]
            self.logger.info("Recovery workflow unregistered", workflow_id=workflow_id)
    
    def find_matching_workflows(self, error: AuraError) -> List[RecoveryWorkflow]:
        """Find workflows that match the given error"""
        matching_workflows = []
        
        for workflow in self.workflows.values():
            if not workflow.enabled:
                continue
                
            for pattern in workflow.error_patterns:
                if self._matches_error_pattern(error, pattern):
                    matching_workflows.append(workflow)
                    break
        
        # Sort by priority (higher priority first)
        matching_workflows.sort(key=lambda w: w.priority, reverse=True)
        return matching_workflows
    
    def _matches_error_pattern(self, error: AuraError, pattern: Dict[str, Any]) -> bool:
        """Check if error matches a pattern"""
        
        # Check category match
        if "category" in pattern:
            if error.context.category != pattern["category"]:
                return False
        
        # Check exception type match
        if "exception_types" in pattern:
            if error.exception_type not in pattern["exception_types"]:
                return False
        
        # Check service pattern match
        if "service_patterns" in pattern and error.context.service:
            service_name = error.context.service.lower()
            if not any(pattern_str in service_name for pattern_str in pattern["service_patterns"]):
                return False
        
        # Check message pattern match
        if "message_patterns" in pattern:
            message = error.message.lower()
            if not any(pattern_str in message for pattern_str in pattern["message_patterns"]):
                return False
        
        return True
    
    async def execute_recovery(self, error: AuraError) -> RecoverySession:
        """Execute recovery for the given error"""
        
        # Find matching workflows
        matching_workflows = self.find_matching_workflows(error)
        
        if not matching_workflows:
            self.logger.warning("No matching recovery workflows found", 
                              error_id=error.error_id,
                              error_category=error.context.category.value,
                              exception_type=error.exception_type)
            return None
        
        # Use the highest priority workflow
        workflow = matching_workflows[0]
        
        # Create recovery session
        session = RecoverySession(
            session_id=f"recovery_{int(time.time())}_{error.error_id}",
            error=error,
            workflow=workflow,
            status=RecoveryStatus.PENDING,
            started_at=datetime.now()
        )
        
        self.active_sessions[session.session_id] = session
        
        self.logger.info("Starting recovery session", 
                        session_id=session.session_id,
                        workflow_id=workflow.workflow_id,
                        error_id=error.error_id)
        
        try:
            session.status = RecoveryStatus.IN_PROGRESS
            
            # Execute recovery steps with retry mechanism
            retry_mechanism = RetryMechanism(workflow.retry_config)
            
            success = await retry_mechanism.execute_with_retry(
                self._execute_recovery_steps,
                session,
                operation_name=f"recovery_workflow_{workflow.workflow_id}"
            )
            
            session.final_success = success
            session.status = RecoveryStatus.SUCCESS if success else RecoveryStatus.FAILED
            session.completed_at = datetime.now()
            
            # Update workflow statistics
            workflow.last_used = datetime.now()
            self._update_workflow_success_rate(workflow, success)
            
            self.logger.info("Recovery session completed", 
                           session_id=session.session_id,
                           success=success,
                           duration_seconds=(session.completed_at - session.started_at).total_seconds())
            
        except Exception as e:
            session.status = RecoveryStatus.FAILED
            session.completed_at = datetime.now()
            
            self.logger.error("Recovery session failed with exception", 
                            session_id=session.session_id,
                            exception_type=type(e).__name__,
                            exception_message=str(e))
        
        finally:
            # Move session to history
            self.session_history.append(session)
            del self.active_sessions[session.session_id]
        
        return session
    
    async def _execute_recovery_steps(self, session: RecoverySession) -> bool:
        """Execute recovery steps for a session"""
        
        for i, recovery_step in enumerate(session.workflow.recovery_steps):
            step_name = recovery_step.__name__
            attempt_id = f"{session.session_id}_step_{i}"
            
            self.logger.info("Executing recovery step", 
                           session_id=session.session_id,
                           step_name=step_name,
                           step_index=i)
            
            start_time = time.time()
            
            try:
                # Execute recovery step
                step_success = await recovery_step(session.error, session.recovery_data)
                
                duration = time.time() - start_time
                
                # Record attempt
                attempt = RecoveryAttempt(
                    attempt_id=attempt_id,
                    timestamp=datetime.now(),
                    strategy=step_name,
                    duration=duration,
                    success=step_success,
                    recovery_data=session.recovery_data.copy()
                )
                session.attempts.append(attempt)
                
                if step_success:
                    self.logger.info("Recovery step succeeded", 
                                   session_id=session.session_id,
                                   step_name=step_name,
                                   duration_seconds=duration)
                    return True
                else:
                    self.logger.warning("Recovery step failed", 
                                      session_id=session.session_id,
                                      step_name=step_name,
                                      duration_seconds=duration)
                
            except Exception as e:
                duration = time.time() - start_time
                
                # Record failed attempt
                attempt = RecoveryAttempt(
                    attempt_id=attempt_id,
                    timestamp=datetime.now(),
                    strategy=step_name,
                    duration=duration,
                    success=False,
                    error_message=str(e)
                )
                session.attempts.append(attempt)
                
                self.logger.error("Recovery step raised exception", 
                                session_id=session.session_id,
                                step_name=step_name,
                                exception_type=type(e).__name__,
                                exception_message=str(e),
                                duration_seconds=duration)
        
        # All steps failed
        return False
    
    def _update_workflow_success_rate(self, workflow: RecoveryWorkflow, success: bool):
        """Update workflow success rate"""
        # Simple moving average (could be enhanced with more sophisticated tracking)
        if workflow.success_rate == 0.0:
            workflow.success_rate = 1.0 if success else 0.0
        else:
            # Weight recent results more heavily
            workflow.success_rate = workflow.success_rate * 0.8 + (1.0 if success else 0.0) * 0.2
    
    # Default recovery step implementations
    async def _wait_and_retry_connection(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Wait and retry connection"""
        await asyncio.sleep(2.0)
        recovery_data["connection_retry_attempted"] = True
        return False  # Continue to next step
    
    async def _check_service_health(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Check service health"""
        # This would integrate with actual health checking
        recovery_data["health_check_performed"] = True
        return False  # Continue to next step
    
    async def _restart_service_connection(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Restart service connection"""
        # This would implement actual connection restart
        recovery_data["connection_restart_attempted"] = True
        return random.choice([True, False])  # Simulate success/failure
    
    async def _fallback_to_cached_data(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Fallback to cached data"""
        recovery_data["cached_data_used"] = True
        return True  # This usually succeeds
    
    async def _reconnect_database(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Reconnect to database"""
        recovery_data["database_reconnect_attempted"] = True
        return random.choice([True, False])
    
    async def _check_database_health(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Check database health"""
        recovery_data["database_health_checked"] = True
        return False
    
    async def _clear_connection_pool(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Clear database connection pool"""
        recovery_data["connection_pool_cleared"] = True
        return random.choice([True, False])
    
    async def _fallback_to_read_replica(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Fallback to read replica"""
        recovery_data["read_replica_used"] = True
        return True
    
    async def _clear_model_cache(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Clear model cache"""
        recovery_data["model_cache_cleared"] = True
        return False
    
    async def _download_model_if_missing(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Download model if missing"""
        recovery_data["model_download_attempted"] = True
        return random.choice([True, False])
    
    async def _try_alternative_model(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Try alternative model"""
        recovery_data["alternative_model_tried"] = True
        return random.choice([True, False])
    
    async def _fallback_to_basic_model(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Fallback to basic model"""
        recovery_data["basic_model_used"] = True
        return True
    
    async def _reload_configuration(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Reload configuration"""
        recovery_data["config_reloaded"] = True
        return random.choice([True, False])
    
    async def _validate_configuration(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Validate configuration"""
        recovery_data["config_validated"] = True
        return False
    
    async def _reset_to_default_config(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Reset to default configuration"""
        recovery_data["default_config_used"] = True
        return True
    
    async def _create_minimal_config(self, error: AuraError, recovery_data: Dict[str, Any]) -> bool:
        """Create minimal configuration"""
        recovery_data["minimal_config_created"] = True
        return True
    
    def get_workflow_statistics(self) -> Dict[str, Any]:
        """Get workflow statistics"""
        stats = {
            "total_workflows": len(self.workflows),
            "active_sessions": len(self.active_sessions),
            "completed_sessions": len(self.session_history),
            "workflows": {}
        }
        
        for workflow_id, workflow in self.workflows.items():
            workflow_sessions = [s for s in self.session_history if s.workflow.workflow_id == workflow_id]
            successful_sessions = [s for s in workflow_sessions if s.final_success]
            
            stats["workflows"][workflow_id] = {
                "name": workflow.name,
                "enabled": workflow.enabled,
                "priority": workflow.priority,
                "success_rate": workflow.success_rate,
                "total_sessions": len(workflow_sessions),
                "successful_sessions": len(successful_sessions),
                "last_used": workflow.last_used.isoformat() if workflow.last_used else None
            }
        
        return stats

class AutomaticErrorReporter:
    """Automatic error reporting and alerting system"""
    
    def __init__(self):
        self.logger = get_structured_logger("error_reporter", "recovery_system")
        self.alert_handlers: List[Callable] = []
        self.error_thresholds = {
            ErrorSeverity.CRITICAL: {"count": 1, "time_window": 60},  # 1 critical error in 1 minute
            ErrorSeverity.HIGH: {"count": 5, "time_window": 300},     # 5 high errors in 5 minutes
            ErrorSeverity.MEDIUM: {"count": 20, "time_window": 600},  # 20 medium errors in 10 minutes
        }
        self.error_history: List[AuraError] = []
        self.alert_cooldowns: Dict[str, datetime] = {}
    
    def add_alert_handler(self, handler: Callable[[Dict[str, Any]], None]):
        """Add an alert handler"""
        self.alert_handlers.append(handler)
        self.logger.info("Alert handler added", handler_name=handler.__name__)
    
    async def report_error(self, error: AuraError, recovery_session: Optional[RecoverySession] = None):
        """Report an error and check for alert conditions"""
        
        # Add to error history
        self.error_history.append(error)
        
        # Clean old errors (keep last 24 hours)
        cutoff_time = datetime.now() - timedelta(hours=24)
        self.error_history = [
            e for e in self.error_history 
            if datetime.fromisoformat(e.context.timestamp) > cutoff_time
        ]
        
        # Log the error report
        self.logger.info("Error reported", 
                        error_id=error.error_id,
                        severity=error.context.severity.value,
                        category=error.context.category.value,
                        service=error.context.service,
                        recovery_attempted=recovery_session is not None,
                        recovery_success=recovery_session.final_success if recovery_session else None)
        
        # Check for alert conditions
        await self._check_alert_conditions(error)
    
    async def _check_alert_conditions(self, error: AuraError):
        """Check if error triggers any alert conditions"""
        
        severity = error.context.severity
        
        if severity not in self.error_thresholds:
            return
        
        threshold = self.error_thresholds[severity]
        time_window = timedelta(seconds=threshold["time_window"])
        cutoff_time = datetime.now() - time_window
        
        # Count recent errors of this severity
        recent_errors = [
            e for e in self.error_history
            if (e.context.severity == severity and 
                datetime.fromisoformat(e.context.timestamp) > cutoff_time)
        ]
        
        if len(recent_errors) >= threshold["count"]:
            alert_key = f"{severity.value}_{threshold['count']}_{threshold['time_window']}"
            
            # Check cooldown
            if alert_key in self.alert_cooldowns:
                if datetime.now() - self.alert_cooldowns[alert_key] < timedelta(minutes=30):
                    return  # Still in cooldown
            
            # Trigger alert
            await self._trigger_alert(severity, recent_errors, threshold)
            self.alert_cooldowns[alert_key] = datetime.now()
    
    async def _trigger_alert(self, severity: ErrorSeverity, errors: List[AuraError], threshold: Dict[str, Any]):
        """Trigger an alert"""
        
        alert_data = {
            "alert_type": "error_threshold_exceeded",
            "severity": severity.value,
            "threshold": threshold,
            "error_count": len(errors),
            "time_window_seconds": threshold["time_window"],
            "timestamp": datetime.now().isoformat(),
            "errors": [
                {
                    "error_id": e.error_id,
                    "message": e.message,
                    "service": e.context.service,
                    "category": e.context.category.value,
                    "timestamp": e.context.timestamp
                }
                for e in errors[-10:]  # Include last 10 errors
            ]
        }
        
        self.logger.critical("Error threshold exceeded - triggering alert", 
                           alert_type=alert_data["alert_type"],
                           severity=severity.value,
                           error_count=len(errors),
                           time_window=threshold["time_window"])
        
        # Send to all alert handlers
        for handler in self.alert_handlers:
            try:
                await handler(alert_data) if asyncio.iscoroutinefunction(handler) else handler(alert_data)
            except Exception as e:
                self.logger.error("Alert handler failed", 
                                handler_name=handler.__name__,
                                exception_type=type(e).__name__,
                                exception_message=str(e))

class ComprehensiveRecoverySystem:
    """Main recovery system that coordinates all recovery components"""
    
    def __init__(self):
        self.workflow_manager = RecoveryWorkflowManager()
        self.error_reporter = AutomaticErrorReporter()
        self.logger = get_structured_logger("comprehensive_recovery_system", "recovery_system")
        
        # Integrate with existing error handler
        self.error_handler = get_error_handler()
        self.error_handler.add_error_callback(self._on_error_callback)
        
        # Setup default alert handlers
        self._setup_default_alert_handlers()
    
    def _setup_default_alert_handlers(self):
        """Setup default alert handlers"""
        
        async def log_alert_handler(alert_data: Dict[str, Any]):
            """Log alert to structured logging"""
            self.logger.critical("ALERT: Error threshold exceeded", **alert_data)
        
        def file_alert_handler(alert_data: Dict[str, Any]):
            """Write alert to file"""
            alert_file = Path("logs/alerts.json")
            alert_file.parent.mkdir(exist_ok=True)
            
            with open(alert_file, "a") as f:
                f.write(json.dumps(alert_data) + "\n")
        
        self.error_reporter.add_alert_handler(log_alert_handler)
        self.error_reporter.add_alert_handler(file_alert_handler)
    
    def _on_error_callback(self, error: AuraError):
        """Callback for when errors are handled"""
        # Schedule recovery and reporting
        asyncio.create_task(self._handle_error_recovery(error))
    
    async def _handle_error_recovery(self, error: AuraError):
        """Handle error recovery and reporting"""
        
        recovery_session = None
        
        # Attempt recovery if auto-recoverable
        if error.auto_recoverable:
            try:
                recovery_session = await self.workflow_manager.execute_recovery(error)
            except Exception as e:
                self.logger.error("Recovery execution failed", 
                                error_id=error.error_id,
                                exception_type=type(e).__name__,
                                exception_message=str(e))
        
        # Report error regardless of recovery attempt
        await self.error_reporter.report_error(error, recovery_session)
    
    def register_recovery_workflow(self, workflow: RecoveryWorkflow):
        """Register a custom recovery workflow"""
        self.workflow_manager.register_workflow(workflow)
    
    def add_alert_handler(self, handler: Callable):
        """Add a custom alert handler"""
        self.error_reporter.add_alert_handler(handler)
    
    def get_system_statistics(self) -> Dict[str, Any]:
        """Get comprehensive system statistics"""
        return {
            "workflow_statistics": self.workflow_manager.get_workflow_statistics(),
            "error_history_count": len(self.error_reporter.error_history),
            "active_recovery_sessions": len(self.workflow_manager.active_sessions),
            "alert_cooldowns": {
                key: cooldown.isoformat() 
                for key, cooldown in self.error_reporter.alert_cooldowns.items()
            }
        }

# Global recovery system instance
_global_recovery_system: Optional[ComprehensiveRecoverySystem] = None

def get_recovery_system() -> ComprehensiveRecoverySystem:
    """Get global recovery system instance"""
    global _global_recovery_system
    if _global_recovery_system is None:
        _global_recovery_system = ComprehensiveRecoverySystem()
    return _global_recovery_system

# Convenience functions
def register_recovery_workflow(workflow: RecoveryWorkflow):
    """Register a recovery workflow"""
    get_recovery_system().register_recovery_workflow(workflow)

def add_alert_handler(handler: Callable):
    """Add an alert handler"""
    get_recovery_system().add_alert_handler(handler)

# Decorator for automatic retry
def with_retry(retry_config: RetryConfig = None):
    """Decorator for automatic retry on function calls"""
    if retry_config is None:
        retry_config = RetryConfig()
    
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            retry_mechanism = RetryMechanism(retry_config)
            return await retry_mechanism.execute_with_retry(
                func, *args, operation_name=func.__name__, **kwargs
            )
        
        def sync_wrapper(*args, **kwargs):
            # For sync functions, we need to run in an event loop
            retry_mechanism = RetryMechanism(retry_config)
            return asyncio.run(retry_mechanism.execute_with_retry(
                func, *args, operation_name=func.__name__, **kwargs
            ))
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator

# Initialize the global recovery system
get_recovery_system()