"""Service monitoring data models."""

from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Any, Callable
from pydantic import BaseModel, Field


class ServiceState(str, Enum):
    """Service state enumeration."""
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    FAILED = "failed"
    RECOVERING = "recovering"
    UNKNOWN = "unknown"


class RecoveryAction(str, Enum):
    """Recovery action types."""
    RESTART = "restart"
    RECREATE = "recreate"
    SCALE_UP = "scale_up"
    SCALE_DOWN = "scale_down"
    ROLLBACK = "rollback"
    MANUAL_INTERVENTION = "manual_intervention"
    NONE = "none"


class FailureType(str, Enum):
    """Types of service failures."""
    CRASH = "crash"
    TIMEOUT = "timeout"
    HEALTH_CHECK_FAILED = "health_check_failed"
    RESOURCE_EXHAUSTION = "resource_exhaustion"
    DEPENDENCY_FAILURE = "dependency_failure"
    CONFIGURATION_ERROR = "configuration_error"
    NETWORK_ERROR = "network_error"
    UNKNOWN = "unknown"


class ServiceMetrics(BaseModel):
    """Service performance metrics."""
    cpu_usage_percent: float = Field(0.0, description="CPU usage percentage")
    memory_usage_mb: float = Field(0.0, description="Memory usage in MB")
    memory_limit_mb: Optional[float] = Field(None, description="Memory limit in MB")
    disk_usage_mb: float = Field(0.0, description="Disk usage in MB")
    network_rx_mb: float = Field(0.0, description="Network received in MB")
    network_tx_mb: float = Field(0.0, description="Network transmitted in MB")
    
    # Service-specific metrics
    request_count: int = Field(0, description="Total requests processed")
    error_count: int = Field(0, description="Total errors encountered")
    response_time_avg_ms: float = Field(0.0, description="Average response time in ms")
    active_connections: int = Field(0, description="Active connections")
    
    # Timestamps
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ServiceFailure(BaseModel):
    """Service failure information."""
    failure_id: str = Field(..., description="Unique failure identifier")
    service_name: str = Field(..., description="Name of the failed service")
    failure_type: FailureType = Field(..., description="Type of failure")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    # Failure details
    error_message: str = Field("", description="Error message")
    stack_trace: Optional[str] = Field(None, description="Stack trace if available")
    exit_code: Optional[int] = Field(None, description="Process exit code")
    
    # Context information
    metrics_before_failure: Optional[ServiceMetrics] = Field(None, description="Metrics before failure")
    logs_before_failure: List[str] = Field(default_factory=list, description="Recent log entries")
    
    # Recovery information
    recovery_attempted: bool = Field(False, description="Whether recovery was attempted")
    recovery_action: Optional[RecoveryAction] = Field(None, description="Recovery action taken")
    recovery_success: bool = Field(False, description="Whether recovery was successful")
    recovery_timestamp: Optional[datetime] = Field(None, description="When recovery was attempted")
    
    class Config:
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class RecoveryStrategy(BaseModel):
    """Recovery strategy configuration."""
    service_name: str = Field(..., description="Service name")
    
    # Recovery actions in order of preference
    recovery_actions: List[RecoveryAction] = Field(
        default=[RecoveryAction.RESTART, RecoveryAction.RECREATE],
        description="Recovery actions to try in order"
    )
    
    # Retry configuration
    max_retry_attempts: int = Field(3, description="Maximum retry attempts")
    retry_delay_seconds: float = Field(30.0, description="Initial retry delay")
    retry_backoff_multiplier: float = Field(2.0, description="Backoff multiplier")
    max_retry_delay_seconds: float = Field(300.0, description="Maximum retry delay")
    
    # Failure thresholds
    failure_threshold: int = Field(3, description="Failures before recovery")
    failure_window_minutes: float = Field(10.0, description="Time window for failure counting")
    
    # Health check configuration
    health_check_timeout_seconds: float = Field(30.0, description="Health check timeout")
    health_check_interval_seconds: float = Field(10.0, description="Health check interval during recovery")
    
    # Dependencies
    dependencies: List[str] = Field(default_factory=list, description="Service dependencies")
    dependents: List[str] = Field(default_factory=list, description="Services that depend on this one")
    
    # Custom recovery logic
    custom_recovery_script: Optional[str] = Field(None, description="Custom recovery script path")
    
    class Config:
        use_enum_values = True


class ServiceMonitorConfig(BaseModel):
    """Service monitor configuration."""
    service_name: str = Field(..., description="Service name")
    
    # Monitoring configuration
    enabled: bool = Field(True, description="Whether monitoring is enabled")
    monitoring_interval_seconds: float = Field(30.0, description="Monitoring interval")
    
    # Service identification
    container_name: Optional[str] = Field(None, description="Docker container name")
    process_name: Optional[str] = Field(None, description="Process name")
    service_url: Optional[str] = Field(None, description="Service URL for health checks")
    
    # Thresholds
    cpu_threshold_percent: float = Field(80.0, description="CPU usage threshold")
    memory_threshold_percent: float = Field(80.0, description="Memory usage threshold")
    disk_threshold_percent: float = Field(90.0, description="Disk usage threshold")
    response_time_threshold_ms: float = Field(5000.0, description="Response time threshold")
    error_rate_threshold_percent: float = Field(10.0, description="Error rate threshold")
    
    # Recovery strategy
    recovery_strategy: RecoveryStrategy = Field(..., description="Recovery strategy")
    
    # Alerting
    alert_on_failure: bool = Field(True, description="Send alerts on failure")
    alert_on_recovery: bool = Field(True, description="Send alerts on recovery")
    
    class Config:
        use_enum_values = True


class ServiceStatus(BaseModel):
    """Current service status."""
    service_name: str = Field(..., description="Service name")
    state: ServiceState = Field(..., description="Current service state")
    
    # Health information
    is_healthy: bool = Field(False, description="Whether service is healthy")
    last_health_check: Optional[datetime] = Field(None, description="Last health check time")
    health_check_failures: int = Field(0, description="Consecutive health check failures")
    
    # Performance metrics
    current_metrics: Optional[ServiceMetrics] = Field(None, description="Current metrics")
    metrics_history: List[ServiceMetrics] = Field(default_factory=list, description="Metrics history")
    
    # Failure tracking
    failure_count: int = Field(0, description="Total failure count")
    last_failure: Optional[ServiceFailure] = Field(None, description="Last failure")
    failure_history: List[ServiceFailure] = Field(default_factory=list, description="Failure history")
    
    # Recovery tracking
    recovery_in_progress: bool = Field(False, description="Whether recovery is in progress")
    recovery_attempts: int = Field(0, description="Current recovery attempts")
    last_recovery_attempt: Optional[datetime] = Field(None, description="Last recovery attempt time")
    
    # Timestamps
    started_at: Optional[datetime] = Field(None, description="When service was started")
    last_seen_healthy: Optional[datetime] = Field(None, description="Last time service was healthy")
    last_updated: datetime = Field(default_factory=datetime.utcnow, description="Last status update")
    
    class Config:
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class MonitoringEvent(BaseModel):
    """Monitoring event."""
    event_id: str = Field(..., description="Unique event identifier")
    service_name: str = Field(..., description="Service name")
    event_type: str = Field(..., description="Event type")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    # Event data
    message: str = Field("", description="Event message")
    details: Dict[str, Any] = Field(default_factory=dict, description="Event details")
    severity: str = Field("info", description="Event severity")
    
    # Context
    service_state_before: Optional[ServiceState] = Field(None, description="Service state before event")
    service_state_after: Optional[ServiceState] = Field(None, description="Service state after event")
    metrics: Optional[ServiceMetrics] = Field(None, description="Metrics at time of event")
    
    class Config:
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class SystemMonitoringConfig(BaseModel):
    """System-wide monitoring configuration."""
    enabled: bool = Field(True, description="Whether monitoring is enabled")
    
    # Global settings
    global_monitoring_interval_seconds: float = Field(30.0, description="Global monitoring interval")
    max_concurrent_recoveries: int = Field(3, description="Maximum concurrent recoveries")
    
    # Service configurations
    services: List[ServiceMonitorConfig] = Field(default_factory=list, description="Service configurations")
    
    # Event handling
    event_retention_days: int = Field(7, description="Days to retain monitoring events")
    metrics_retention_days: int = Field(30, description="Days to retain metrics")
    
    # Alerting
    alert_webhook_url: Optional[str] = Field(None, description="Webhook URL for alerts")
    alert_email_recipients: List[str] = Field(default_factory=list, description="Email recipients for alerts")
    
    # Recovery settings
    enable_auto_recovery: bool = Field(True, description="Enable automatic recovery")
    recovery_cooldown_minutes: float = Field(5.0, description="Cooldown between recovery attempts")
    
    class Config:
        env_prefix = "SERVICE_MONITOR_"