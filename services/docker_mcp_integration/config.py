"""Configuration management for Docker MCP Integration."""

import os
import yaml
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field, validator, ValidationError
from pydantic_settings import BaseSettings


class DockerConfig(BaseModel):
    """Docker configuration."""
    socket_path: str = Field("/var/run/docker.sock", description="Docker socket path")
    api_version: str = Field("auto", description="Docker API version")
    timeout: int = Field(30, description="Docker API timeout", ge=1, le=300)
    tls_verify: bool = Field(False, description="Verify TLS certificates")
    tls_ca_cert: Optional[str] = Field(None, description="TLS CA certificate path")
    tls_client_cert: Optional[str] = Field(None, description="TLS client certificate path")
    tls_client_key: Optional[str] = Field(None, description="TLS client key path")
    
    @validator('socket_path')
    def validate_socket_path(cls, v):
        """Validate Docker socket path."""
        if not v.startswith('/') and not v.startswith('tcp://') and not v.startswith('unix://'):
            raise ValueError('Docker socket path must be absolute path or valid URL')
        return v
    
    @validator('tls_ca_cert', 'tls_client_cert', 'tls_client_key')
    def validate_tls_files(cls, v):
        """Validate TLS certificate files exist if specified."""
        if v is not None and not Path(v).exists():
            logging.warning(f"TLS certificate file not found: {v}")
        return v


class MCPConfig(BaseModel):
    """MCP server configuration."""
    server_url: str = Field("http://host.docker.internal:3000", description="MCP server URL")
    timeout: int = Field(30, description="Connection timeout", ge=1, le=300)
    retry_attempts: int = Field(3, description="Retry attempts", ge=0, le=10)
    retry_delay: int = Field(5, description="Retry delay in seconds", ge=1, le=60)
    enable_tls: bool = Field(True, description="Enable TLS")
    verify_certificates: bool = Field(True, description="Verify certificates")
    max_connections: int = Field(10, description="Maximum connections", ge=1, le=100)
    authentication_token: Optional[str] = Field(None, description="Auth token")
    protocol_version: str = Field("1.0", description="MCP protocol version")
    heartbeat_interval: int = Field(30, description="Heartbeat interval in seconds", ge=10, le=300)
    
    @validator('server_url')
    def validate_server_url(cls, v):
        """Validate MCP server URL format."""
        if not (v.startswith('http://') or v.startswith('https://') or v.startswith('ws://') or v.startswith('wss://')):
            raise ValueError('MCP server URL must be a valid HTTP/HTTPS/WS/WSS URL')
        return v


class DiscoveryConfig(BaseModel):
    """Discovery configuration."""
    enabled: bool = Field(True, description="Enable discovery")
    interval: int = Field(60, description="Discovery interval in seconds", ge=10, le=3600)
    docker_socket_paths: List[str] = Field(
        default=["/var/run/docker.sock", "/var/run/docker.sock.raw"],
        description="Docker socket paths to check"
    )
    mcp_server_urls: List[str] = Field(
        default=["http://host.docker.internal:3000", "http://localhost:3000"],
        description="MCP server URLs to check"
    )
    health_check_timeout: int = Field(10, description="Health check timeout in seconds", ge=1, le=60)
    
    @validator('docker_socket_paths')
    def validate_socket_paths(cls, v):
        """Validate Docker socket paths."""
        if not v:
            raise ValueError('At least one Docker socket path must be specified')
        return v
    
    @validator('mcp_server_urls')
    def validate_server_urls(cls, v):
        """Validate MCP server URLs."""
        if not v:
            raise ValueError('At least one MCP server URL must be specified')
        for url in v:
            if not (url.startswith('http://') or url.startswith('https://')):
                raise ValueError(f'Invalid MCP server URL: {url}')
        return v


class RateLimitingConfig(BaseModel):
    """Rate limiting configuration."""
    enabled: bool = Field(True, description="Enable rate limiting")
    requests_per_minute: int = Field(100, description="Requests per minute", ge=1, le=10000)
    burst_size: int = Field(20, description="Burst size", ge=1, le=1000)


class CacheConfig(BaseModel):
    """Cache configuration."""
    enabled: bool = Field(True, description="Enable caching")
    ttl: int = Field(300, description="Default TTL in seconds", ge=1, le=86400)
    max_size: int = Field(1000, description="Maximum cache size", ge=1, le=100000)
    redis_url: Optional[str] = Field(None, description="Redis URL for distributed cache")
    cleanup_interval: int = Field(600, description="Cache cleanup interval in seconds", ge=60, le=3600)
    memory_threshold: float = Field(0.8, description="Memory threshold for cache eviction", ge=0.1, le=1.0)
    
    @validator('redis_url')
    def validate_redis_url(cls, v):
        """Validate Redis URL format."""
        if v is not None and not v.startswith('redis://'):
            raise ValueError('Redis URL must start with redis://')
        return v


class SecurityConfig(BaseModel):
    """Security configuration."""
    enable_tls: bool = Field(True, description="Enable TLS")
    verify_certificates: bool = Field(True, description="Verify certificates")
    max_connections: int = Field(10, description="Maximum connections", ge=1, le=1000)
    allowed_operations: List[str] = Field(
        default=["list", "get", "start", "stop", "restart", "logs", "stats", "inspect"],
        description="Allowed Docker operations"
    )
    audit_logging: bool = Field(True, description="Enable audit logging")
    rate_limiting: RateLimitingConfig = Field(default_factory=RateLimitingConfig)
    
    @validator('allowed_operations')
    def validate_operations(cls, v):
        """Validate allowed operations."""
        valid_ops = {"list", "get", "start", "stop", "restart", "logs", "stats", "inspect", "create", "remove"}
        invalid_ops = set(v) - valid_ops
        if invalid_ops:
            raise ValueError(f'Invalid operations: {invalid_ops}. Valid operations: {valid_ops}')
        return v


class MetricsCollectionConfig(BaseModel):
    """Metrics collection configuration."""
    enabled: bool = Field(True, description="Enable metrics collection")
    interval: int = Field(15, description="Collection interval in seconds", ge=5, le=300)
    retention_days: int = Field(7, description="Metrics retention in days", ge=1, le=365)


class MonitoringConfig(BaseModel):
    """Monitoring configuration."""
    enabled: bool = Field(True, description="Enable monitoring")
    metrics_port: int = Field(9090, description="Metrics port", ge=1024, le=65535)
    health_check_interval: int = Field(30, description="Health check interval", ge=5, le=300)
    log_level: str = Field("INFO", description="Log level")
    structured_logging: bool = Field(True, description="Enable structured logging")
    log_format: str = Field("json", description="Log format")
    metrics_collection: MetricsCollectionConfig = Field(default_factory=MetricsCollectionConfig)
    
    @validator('log_level')
    def validate_log_level(cls, v):
        """Validate log level."""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if v.upper() not in valid_levels:
            raise ValueError(f'Invalid log level: {v}. Valid levels: {valid_levels}')
        return v.upper()
    
    @validator('log_format')
    def validate_log_format(cls, v):
        """Validate log format."""
        valid_formats = {"json", "text", "structured"}
        if v.lower() not in valid_formats:
            raise ValueError(f'Invalid log format: {v}. Valid formats: {valid_formats}')
        return v.lower()


class AuraIntegrationConfig(BaseModel):
    """AURA integration configuration."""
    web_server_url: str = Field("http://aura_web_server:8090", description="AURA web server URL")
    llm_service_url: str = Field("http://llm_service:8080", description="AURA LLM service URL")
    llm_service_address: str = Field("llm_service:50051", description="AURA LLM service gRPC address")
    knowledge_service_url: str = Field("http://knowledge_service:8092", description="AURA knowledge service URL")
    knowledge_service_address: str = Field("knowledge_service:50053", description="AURA knowledge service gRPC address")
    memory_service_url: str = Field("http://memory_service:8000", description="AURA memory service URL")
    memory_service_address: str = Field("memory_service:50052", description="AURA memory service gRPC address")
    timeout: int = Field(30, description="AURA service timeout", ge=1, le=300)
    retry_attempts: int = Field(3, description="AURA service retry attempts", ge=0, le=10)


class ConfigurationError(Exception):
    """Configuration validation error."""
    pass


class Settings(BaseSettings):
    """Application settings."""
    
    # Service configuration
    service_name: str = Field("docker-mcp-integration", description="Service name")
    service_port: int = Field(8096, description="Service port", ge=1024, le=65535, env="DOCKER_MCP_SERVICE_PORT")
    grpc_port: int = Field(50056, description="gRPC service port", ge=1024, le=65535, env="DOCKER_MCP_GRPC_PORT")
    host: str = Field("0.0.0.0", description="Host to bind to")
    
    # Component configurations
    docker: DockerConfig = Field(default_factory=DockerConfig)
    mcp: MCPConfig = Field(default_factory=MCPConfig)
    discovery: DiscoveryConfig = Field(default_factory=DiscoveryConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    monitoring: MonitoringConfig = Field(default_factory=MonitoringConfig)
    aura: AuraIntegrationConfig = Field(default_factory=AuraIntegrationConfig)
    
    # Environment-specific settings
    environment: str = Field("development", description="Environment", env="ENVIRONMENT")
    debug: bool = Field(False, description="Debug mode", env="DEBUG")
    
    # Configuration file path
    config_file: Optional[str] = Field(None, description="Configuration file path")
    
    class Config:
        env_file = ".env"
        env_nested_delimiter = "__"
        case_sensitive = False
        extra = "ignore"  # Allow extra fields to be ignored
    
    @validator('service_port', 'grpc_port')
    def validate_ports(cls, v):
        """Validate port numbers."""
        if not (1024 <= v <= 65535):
            raise ValueError(f'Port must be between 1024 and 65535')
        return v
    
    @validator('environment')
    def validate_environment(cls, v):
        """Validate environment."""
        valid_envs = {"development", "testing", "staging", "production"}
        if v.lower() not in valid_envs:
            raise ValueError(f'Invalid environment: {v}. Valid environments: {valid_envs}')
        return v.lower()


def load_yaml_config(config_path: Union[str, Path]) -> Dict[str, Any]:
    """Load configuration from YAML file."""
    try:
        config_path = Path(config_path)
        if not config_path.exists():
            logging.warning(f"Configuration file not found: {config_path}")
            return {}
        
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f) or {}
        
        logging.info(f"Loaded configuration from {config_path}")
        return config
    except yaml.YAMLError as e:
        raise ConfigurationError(f"Invalid YAML in configuration file {config_path}: {e}")
    except Exception as e:
        raise ConfigurationError(f"Error loading configuration file {config_path}: {e}")


def merge_environment_config(base_config: Dict[str, Any], environment: str) -> Dict[str, Any]:
    """Merge environment-specific configuration."""
    if 'environments' not in base_config:
        return base_config
    
    env_config = base_config.get('environments', {}).get(environment, {})
    if not env_config:
        return base_config
    
    # Deep merge environment config
    merged_config = base_config.copy()
    for key, value in env_config.items():
        if key in merged_config and isinstance(merged_config[key], dict) and isinstance(value, dict):
            merged_config[key] = {**merged_config[key], **value}
        else:
            merged_config[key] = value
    
    # Remove environments section from final config
    merged_config.pop('environments', None)
    
    logging.info(f"Applied environment-specific configuration for: {environment}")
    return merged_config


def validate_configuration(config: Dict[str, Any]) -> List[str]:
    """Validate configuration and return list of errors."""
    errors = []
    
    try:
        # Try to create Settings instance to validate
        Settings(**config)
    except ValidationError as e:
        for error in e.errors():
            field = '.'.join(str(x) for x in error['loc'])
            errors.append(f"Configuration error in {field}: {error['msg']}")
    except Exception as e:
        errors.append(f"Configuration validation error: {e}")
    
    return errors


def get_default_config_paths() -> List[Path]:
    """Get default configuration file paths."""
    paths = []
    
    # Global config directory
    global_config = Path(__file__).parent.parent.parent / "config" / "docker_mcp_config.yaml"
    if global_config.exists():
        paths.append(global_config)
    
    # Service-specific config
    service_config = Path(__file__).parent / "config.yaml"
    if service_config.exists():
        paths.append(service_config)
    
    # Environment-specific config
    env = os.getenv('ENVIRONMENT', 'development')
    env_config = Path(__file__).parent / f"config.{env}.yaml"
    if env_config.exists():
        paths.append(env_config)
    
    return paths


_settings: Optional[Settings] = None

def flatten_config(config_data: Dict[str, Any], parent_key: str = '', sep: str = '__') -> Dict[str, Any]:
    """Flatten nested configuration dictionary."""
    items = []
    for k, v in config_data.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_config(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)


def get_settings(config_file: Optional[str] = None, reload: bool = False) -> Settings:
    """Get application settings (singleton pattern)."""
    global _settings
    
    if _settings is None or reload:
        try:
            # Load base configuration from YAML files
            config_data = {}
            
            # Load from default paths
            for config_path in get_default_config_paths():
                yaml_config = load_yaml_config(config_path)
                config_data.update(yaml_config)
            
            # Load from specific config file if provided
            if config_file:
                yaml_config = load_yaml_config(config_file)
                config_data.update(yaml_config)
            
            # Apply environment-specific overrides
            environment = os.getenv('ENVIRONMENT', config_data.get('service', {}).get('environment', 'development'))
            config_data = merge_environment_config(config_data, environment)
            
            # Flatten nested configuration for Pydantic
            flat_config = flatten_config(config_data)
            
            # Map service.* to top level for compatibility
            service_config = config_data.get('service', {})
            for key, value in service_config.items():
                if key == 'name':
                    flat_config['service_name'] = value
                elif key == 'port':
                    flat_config['service_port'] = value
                elif key == 'grpc_port':
                    flat_config['grpc_port'] = value
                elif key == 'host':
                    flat_config['host'] = value
                elif key == 'environment':
                    flat_config['environment'] = value
                elif key == 'debug':
                    flat_config['debug'] = value
            
            # Create settings instance
            _settings = Settings(**flat_config)
            
            logging.info(f"Configuration loaded successfully for environment: {_settings.environment}")
            
        except Exception as e:
            logging.error(f"Failed to load configuration: {e}")
            # Fall back to default settings
            _settings = Settings()
            logging.warning("Using default configuration due to loading error")
    
    return _settings


def reset_settings() -> None:
    """Reset settings (useful for testing)."""
    global _settings
    _settings = None


def reload_settings(config_file: Optional[str] = None) -> Settings:
    """Reload settings from configuration files."""
    return get_settings(config_file=config_file, reload=True)


def get_docker_config() -> DockerConfig:
    """Get Docker configuration."""
    return get_settings().docker


def get_mcp_config() -> MCPConfig:
    """Get MCP configuration."""
    return get_settings().mcp


def get_discovery_config() -> DiscoveryConfig:
    """Get discovery configuration."""
    return get_settings().discovery


def get_cache_config() -> CacheConfig:
    """Get cache configuration."""
    return get_settings().cache


def get_security_config() -> SecurityConfig:
    """Get security configuration."""
    return get_settings().security


def get_monitoring_config() -> MonitoringConfig:
    """Get monitoring configuration."""
    return get_settings().monitoring


def get_aura_config() -> AuraIntegrationConfig:
    """Get AURA integration configuration."""
    return get_settings().aura


def print_configuration_summary() -> None:
    """Print configuration summary for debugging."""
    settings = get_settings()
    
    print("=== Docker MCP Integration Configuration Summary ===")
    print(f"Environment: {settings.environment}")
    print(f"Debug Mode: {settings.debug}")
    print(f"Service Port: {settings.service_port}")
    print(f"gRPC Port: {settings.grpc_port}")
    print(f"Docker Socket: {settings.docker.socket_path}")
    print(f"MCP Server URL: {settings.mcp.server_url}")
    print(f"Cache Enabled: {settings.cache.enabled}")
    print(f"Discovery Enabled: {settings.discovery.enabled}")
    print(f"Monitoring Enabled: {settings.monitoring.enabled}")
    print(f"Log Level: {settings.monitoring.log_level}")
    print("=" * 55)


def validate_runtime_configuration() -> List[str]:
    """Validate runtime configuration and return warnings/errors."""
    settings = get_settings()
    issues = []
    
    # Check Docker socket accessibility
    docker_socket = Path(settings.docker.socket_path)
    if not docker_socket.exists():
        issues.append(f"Docker socket not found: {settings.docker.socket_path}")
    
    # Check TLS configuration consistency
    if settings.mcp.enable_tls and not settings.mcp.verify_certificates:
        issues.append("TLS enabled but certificate verification disabled - potential security risk")
    
    # Check cache configuration
    if settings.cache.enabled and settings.cache.redis_url:
        # Could add Redis connectivity check here
        pass
    
    # Check port conflicts
    if settings.service_port == settings.grpc_port:
        issues.append("Service port and gRPC port cannot be the same")
    
    return issues