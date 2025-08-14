"""Health monitoring data models."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class HealthStatus(str, Enum):
    """Health status enumeration."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class ServiceType(str, Enum):
    """AURA service types."""
    WEB_SERVER = "web_server"
    LLM_SERVICE = "llm_service"
    SPEECH_SERVICE = "speech_service"
    MEMORY_SERVICE = "memory_service"
    KNOWLEDGE_SERVICE = "knowledge_service"
    SEARCH_SERVICE = "search_service"
    AVATAR_SERVICE = "avatar_service"
    DOCKER_MCP_SERVICE = "docker_mcp_service"
    NEO4J = "neo4j"
    MILVUS = "milvus"
    ETCD = "etcd"
    MINIO = "minio"


class DependencyType(str, Enum):
    """Dependency types."""
    DATABASE = "database"
    EXTERNAL_API = "external_api"
    FILE_SYSTEM = "file_system"
    NETWORK = "network"
    GPU = "gpu"
    DOCKER = "docker"


class HealthCheckResult(BaseModel):
    """Individual health check result."""
    name: str = Field(..., description="Name of the health check")
    status: HealthStatus = Field(..., description="Health status")
    message: str = Field(..., description="Status message")
    details: Dict[str, Any] = Field(default_factory=dict, description="Additional details")
    response_time_ms: Optional[float] = Field(None, description="Response time in milliseconds")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Check timestamp")
    error: Optional[str] = Field(None, description="Error message if unhealthy")
    
    class Config:
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ServiceHealth(BaseModel):
    """Complete service health information."""
    service_name: str = Field(..., description="Service name")
    service_type: ServiceType = Field(..., description="Service type")
    overall_status: HealthStatus = Field(..., description="Overall service health")
    url: Optional[str] = Field(None, description="Service URL")
    version: Optional[str] = Field(None, description="Service version")
    uptime_seconds: Optional[float] = Field(None, description="Service uptime")
    
    # Health checks
    health_checks: List[HealthCheckResult] = Field(default_factory=list, description="Individual health checks")
    
    # Dependencies
    dependencies: Dict[str, HealthCheckResult] = Field(default_factory=dict, description="Dependency health")
    
    # Metrics
    metrics: Dict[str, Any] = Field(default_factory=dict, description="Service metrics")
    
    # Timestamps
    last_check: datetime = Field(default_factory=datetime.utcnow, description="Last health check time")
    last_healthy: Optional[datetime] = Field(None, description="Last time service was healthy")
    
    class Config:
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class SystemHealth(BaseModel):
    """Overall system health information."""
    overall_status: HealthStatus = Field(..., description="Overall system health")
    services: Dict[str, ServiceHealth] = Field(default_factory=dict, description="Service health status")
    
    # Summary statistics
    total_services: int = Field(0, description="Total number of services")
    healthy_services: int = Field(0, description="Number of healthy services")
    degraded_services: int = Field(0, description="Number of degraded services")
    unhealthy_services: int = Field(0, description="Number of unhealthy services")
    
    # System metrics
    system_metrics: Dict[str, Any] = Field(default_factory=dict, description="System-wide metrics")
    
    # Timestamps
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Health check timestamp")
    
    class Config:
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class HealthCheckConfig(BaseModel):
    """Health check configuration."""
    service_name: str = Field(..., description="Service name")
    service_type: ServiceType = Field(..., description="Service type")
    url: str = Field(..., description="Service URL")
    health_endpoint: str = Field("/health", description="Health check endpoint")
    timeout_seconds: float = Field(5.0, description="Health check timeout")
    interval_seconds: float = Field(30.0, description="Health check interval")
    retries: int = Field(3, description="Number of retries")
    enabled: bool = Field(True, description="Whether health checks are enabled")
    
    # Dependency checks
    dependencies: List[str] = Field(default_factory=list, description="Service dependencies")
    
    # Custom checks
    custom_checks: Dict[str, Dict[str, Any]] = Field(default_factory=dict, description="Custom health checks")
    
    class Config:
        use_enum_values = True


class AlertConfig(BaseModel):
    """Alert configuration."""
    enabled: bool = Field(True, description="Whether alerts are enabled")
    
    # Alert thresholds
    unhealthy_threshold_minutes: float = Field(5.0, description="Minutes before alerting on unhealthy service")
    degraded_threshold_minutes: float = Field(10.0, description="Minutes before alerting on degraded service")
    
    # Alert channels
    webhook_url: Optional[str] = Field(None, description="Webhook URL for alerts")
    email_recipients: List[str] = Field(default_factory=list, description="Email recipients")
    slack_webhook: Optional[str] = Field(None, description="Slack webhook URL")
    
    # Alert suppression
    suppress_duplicate_minutes: float = Field(60.0, description="Minutes to suppress duplicate alerts")


class HealthMonitorConfig(BaseModel):
    """Health monitor configuration."""
    enabled: bool = Field(True, description="Whether health monitoring is enabled")
    check_interval_seconds: float = Field(30.0, description="Global health check interval")
    
    # Service configurations
    services: List[HealthCheckConfig] = Field(default_factory=list, description="Service configurations")
    
    # Alert configuration
    alerts: AlertConfig = Field(default_factory=AlertConfig, description="Alert configuration")
    
    # Storage configuration
    store_history: bool = Field(True, description="Whether to store health check history")
    history_retention_days: int = Field(7, description="Days to retain health check history")
    
    # Performance settings
    max_concurrent_checks: int = Field(10, description="Maximum concurrent health checks")
    circuit_breaker_enabled: bool = Field(True, description="Enable circuit breaker for health checks")
    
    class Config:
        env_prefix = "HEALTH_MONITOR_"