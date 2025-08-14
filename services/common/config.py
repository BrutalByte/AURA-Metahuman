#!/usr/bin/env python3
"""
Centralized configuration management for AURA services.
Provides environment-based configuration with validation and defaults.
"""

import os
from typing import Dict, Any, Optional, Union, List
from dataclasses import dataclass, field
from enum import Enum


class Environment(Enum):
    """Deployment environments."""
    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"


@dataclass
class DatabaseConfig:
    """Database connection configuration."""
    host: str = "localhost"
    port: int = 5432
    database: str = "aura"
    username: str = "aura"
    password: str = ""
    pool_size: int = 10
    timeout: int = 30
    ssl_enabled: bool = False


@dataclass
class RedisConfig:
    """Redis configuration."""
    host: str = "localhost"
    port: int = 6379
    database: int = 0
    password: Optional[str] = None
    timeout: int = 5
    max_connections: int = 20


@dataclass
class ServicePorts:
    """Standard service port configuration."""
    # HTTP API ports
    WEB_SERVER: int = 8080
    KNOWLEDGE_SERVICE: int = 8092
    MEMORY_SERVICE: int = 8000
    SEARCH_SERVICE: int = 8091
    SPEECH_SERVICE: int = 8093
    LLM_SERVICE: int = 8094
    AVATAR_SERVICE: int = 8095
    AUTH_SERVICE: int = 8096
    
    # gRPC ports
    KNOWLEDGE_GRPC: int = 50053
    MEMORY_GRPC: int = 50054
    SEARCH_GRPC: int = 50055
    SPEECH_GRPC: int = 50056
    LLM_GRPC: int = 50057
    AVATAR_GRPC: int = 50058
    AUTH_GRPC: int = 50059


@dataclass
class TimeoutConfig:
    """Timeout configuration for various operations."""
    # Network timeouts (seconds)
    HTTP_REQUEST: float = 15.0
    GRPC_REQUEST: float = 30.0
    DATABASE_QUERY: float = 10.0
    EXTERNAL_API: float = 30.0
    
    # Service timeouts
    SERVICE_STARTUP: float = 60.0
    SERVICE_SHUTDOWN: float = 30.0
    HEALTH_CHECK: float = 10.0
    
    # Cache timeouts
    CACHE_DEFAULT_TTL: int = 3600  # 1 hour
    SEARCH_CACHE_TTL: int = 1800   # 30 minutes
    AUTH_CACHE_TTL: int = 300      # 5 minutes


@dataclass
class CacheConfig:
    """Cache configuration."""
    # Cache sizes
    DEFAULT_MAX_SIZE: int = 1000
    SEARCH_CACHE_SIZE: int = 500
    AUTH_CACHE_SIZE: int = 200
    MEMORY_CACHE_SIZE: int = 2000
    
    # Cache TTL (seconds)
    DEFAULT_TTL: int = 3600
    SEARCH_TTL: int = 1800
    AUTH_TTL: int = 300


@dataclass
class SecurityConfig:
    """Security configuration."""
    # JWT settings
    JWT_EXPIRY: int = 3600  # 1 hour
    JWT_ALGORITHM: str = "HS256"
    
    # Session settings
    SESSION_TIMEOUT: int = 7200  # 2 hours
    MAX_FAILED_ATTEMPTS: int = 5
    LOCKOUT_DURATION: int = 900  # 15 minutes
    
    # Password requirements
    PASSWORD_MIN_LENGTH: int = 8
    PASSWORD_REQUIRE_COMPLEXITY: bool = True
    
    # Rate limiting
    DEFAULT_RATE_LIMIT: int = 1000  # requests per hour
    AUTH_RATE_LIMIT: int = 10       # auth attempts per 5 minutes


@dataclass
class LoggingConfig:
    """Logging configuration."""
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    backup_count: int = 5
    log_to_file: bool = True
    log_to_console: bool = True


@dataclass
class ServiceConfig:
    """Complete service configuration."""
    environment: Environment = Environment.DEVELOPMENT
    service_name: str = "aura_service"
    version: str = "1.0.0"
    debug: bool = False
    
    # Component configurations
    ports: ServicePorts = field(default_factory=ServicePorts)
    timeouts: TimeoutConfig = field(default_factory=TimeoutConfig)
    cache: CacheConfig = field(default_factory=CacheConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    redis: RedisConfig = field(default_factory=RedisConfig)


class ConfigManager:
    """Configuration manager with environment variable support."""
    
    def __init__(self, service_name: str = "aura_service"):
        self.service_name = service_name
        self._config: Optional[ServiceConfig] = None
    
    def load_config(self) -> ServiceConfig:
        """Load configuration from environment variables with defaults."""
        if self._config is not None:
            return self._config
        
        # Determine environment
        env_str = os.getenv("AURA_ENVIRONMENT", "development").lower()
        try:
            environment = Environment(env_str)
        except ValueError:
            environment = Environment.DEVELOPMENT
        
        # Build configuration
        config = ServiceConfig(
            environment=environment,
            service_name=self.service_name,
            version=os.getenv("AURA_VERSION", "1.0.0"),
            debug=self._get_bool_env("AURA_DEBUG", environment == Environment.DEVELOPMENT)
        )
        
        # Load port configuration
        config.ports = self._load_port_config()
        
        # Load timeout configuration
        config.timeouts = self._load_timeout_config()
        
        # Load cache configuration
        config.cache = self._load_cache_config()
        
        # Load security configuration
        config.security = self._load_security_config()
        
        # Load logging configuration
        config.logging = self._load_logging_config()
        
        # Load database configuration
        config.database = self._load_database_config()
        
        # Load Redis configuration
        config.redis = self._load_redis_config()
        
        self._config = config
        return config
    
    def _load_port_config(self) -> ServicePorts:
        """Load port configuration from environment."""
        return ServicePorts(
            WEB_SERVER=self._get_int_env("AURA_WEB_SERVER_PORT", ServicePorts.WEB_SERVER),
            KNOWLEDGE_SERVICE=self._get_int_env("KNOWLEDGE_SERVICE_PORT", ServicePorts.KNOWLEDGE_SERVICE),
            MEMORY_SERVICE=self._get_int_env("MEMORY_SERVICE_PORT", ServicePorts.MEMORY_SERVICE),
            SEARCH_SERVICE=self._get_int_env("SEARCH_SERVICE_PORT", ServicePorts.SEARCH_SERVICE),
            SPEECH_SERVICE=self._get_int_env("SPEECH_SERVICE_PORT", ServicePorts.SPEECH_SERVICE),
            LLM_SERVICE=self._get_int_env("LLM_SERVICE_PORT", ServicePorts.LLM_SERVICE),
            AVATAR_SERVICE=self._get_int_env("AVATAR_SERVICE_PORT", ServicePorts.AVATAR_SERVICE),
            AUTH_SERVICE=self._get_int_env("AUTH_SERVICE_PORT", ServicePorts.AUTH_SERVICE),
            
            KNOWLEDGE_GRPC=self._get_int_env("KNOWLEDGE_GRPC_PORT", ServicePorts.KNOWLEDGE_GRPC),
            MEMORY_GRPC=self._get_int_env("MEMORY_GRPC_PORT", ServicePorts.MEMORY_GRPC),
            SEARCH_GRPC=self._get_int_env("SEARCH_GRPC_PORT", ServicePorts.SEARCH_GRPC),
            SPEECH_GRPC=self._get_int_env("SPEECH_GRPC_PORT", ServicePorts.SPEECH_GRPC),
            LLM_GRPC=self._get_int_env("LLM_GRPC_PORT", ServicePorts.LLM_GRPC),
            AVATAR_GRPC=self._get_int_env("AVATAR_GRPC_PORT", ServicePorts.AVATAR_GRPC),
            AUTH_GRPC=self._get_int_env("AUTH_GRPC_PORT", ServicePorts.AUTH_GRPC),
        )
    
    def _load_timeout_config(self) -> TimeoutConfig:
        """Load timeout configuration from environment."""
        return TimeoutConfig(
            HTTP_REQUEST=self._get_float_env("AURA_HTTP_TIMEOUT", TimeoutConfig.HTTP_REQUEST),
            GRPC_REQUEST=self._get_float_env("AURA_GRPC_TIMEOUT", TimeoutConfig.GRPC_REQUEST),
            DATABASE_QUERY=self._get_float_env("AURA_DB_TIMEOUT", TimeoutConfig.DATABASE_QUERY),
            EXTERNAL_API=self._get_float_env("AURA_API_TIMEOUT", TimeoutConfig.EXTERNAL_API),
            SERVICE_STARTUP=self._get_float_env("AURA_STARTUP_TIMEOUT", TimeoutConfig.SERVICE_STARTUP),
            SERVICE_SHUTDOWN=self._get_float_env("AURA_SHUTDOWN_TIMEOUT", TimeoutConfig.SERVICE_SHUTDOWN),
            HEALTH_CHECK=self._get_float_env("AURA_HEALTH_TIMEOUT", TimeoutConfig.HEALTH_CHECK),
            CACHE_DEFAULT_TTL=self._get_int_env("AURA_CACHE_TTL", TimeoutConfig.CACHE_DEFAULT_TTL),
            SEARCH_CACHE_TTL=self._get_int_env("SEARCH_CACHE_TTL", TimeoutConfig.SEARCH_CACHE_TTL),
            AUTH_CACHE_TTL=self._get_int_env("AUTH_CACHE_TTL", TimeoutConfig.AUTH_CACHE_TTL),
        )
    
    def _load_cache_config(self) -> CacheConfig:
        """Load cache configuration from environment."""
        return CacheConfig(
            DEFAULT_MAX_SIZE=self._get_int_env("AURA_CACHE_SIZE", CacheConfig.DEFAULT_MAX_SIZE),
            SEARCH_CACHE_SIZE=self._get_int_env("SEARCH_CACHE_MAX_SIZE", CacheConfig.SEARCH_CACHE_SIZE),
            AUTH_CACHE_SIZE=self._get_int_env("AUTH_CACHE_SIZE", CacheConfig.AUTH_CACHE_SIZE),
            MEMORY_CACHE_SIZE=self._get_int_env("MEMORY_CACHE_SIZE", CacheConfig.MEMORY_CACHE_SIZE),
            DEFAULT_TTL=self._get_int_env("AURA_CACHE_TTL", CacheConfig.DEFAULT_TTL),
            SEARCH_TTL=self._get_int_env("SEARCH_CACHE_TTL_SECONDS", CacheConfig.SEARCH_TTL),
            AUTH_TTL=self._get_int_env("AUTH_CACHE_TTL", CacheConfig.AUTH_TTL),
        )
    
    def _load_security_config(self) -> SecurityConfig:
        """Load security configuration from environment."""
        return SecurityConfig(
            JWT_EXPIRY=self._get_int_env("JWT_EXPIRY", SecurityConfig.JWT_EXPIRY),
            JWT_ALGORITHM=os.getenv("JWT_ALGORITHM", SecurityConfig.JWT_ALGORITHM),
            SESSION_TIMEOUT=self._get_int_env("SESSION_TIMEOUT", SecurityConfig.SESSION_TIMEOUT),
            MAX_FAILED_ATTEMPTS=self._get_int_env("MAX_FAILED_ATTEMPTS", SecurityConfig.MAX_FAILED_ATTEMPTS),
            LOCKOUT_DURATION=self._get_int_env("LOCKOUT_DURATION", SecurityConfig.LOCKOUT_DURATION),
            PASSWORD_MIN_LENGTH=self._get_int_env("PASSWORD_MIN_LENGTH", SecurityConfig.PASSWORD_MIN_LENGTH),
            PASSWORD_REQUIRE_COMPLEXITY=self._get_bool_env("PASSWORD_REQUIRE_COMPLEXITY", SecurityConfig.PASSWORD_REQUIRE_COMPLEXITY),
            DEFAULT_RATE_LIMIT=self._get_int_env("DEFAULT_RATE_LIMIT", SecurityConfig.DEFAULT_RATE_LIMIT),
            AUTH_RATE_LIMIT=self._get_int_env("AUTH_RATE_LIMIT", SecurityConfig.AUTH_RATE_LIMIT),
        )
    
    def _load_logging_config(self) -> LoggingConfig:
        """Load logging configuration from environment."""
        return LoggingConfig(
            level=os.getenv("LOG_LEVEL", LoggingConfig.level),
            format=os.getenv("LOG_FORMAT", LoggingConfig.format),
            max_file_size=self._get_int_env("LOG_MAX_FILE_SIZE", LoggingConfig.max_file_size),
            backup_count=self._get_int_env("LOG_BACKUP_COUNT", LoggingConfig.backup_count),
            log_to_file=self._get_bool_env("LOG_TO_FILE", LoggingConfig.log_to_file),
            log_to_console=self._get_bool_env("LOG_TO_CONSOLE", LoggingConfig.log_to_console),
        )
    
    def _load_database_config(self) -> DatabaseConfig:
        """Load database configuration from environment."""
        return DatabaseConfig(
            host=os.getenv("DB_HOST", DatabaseConfig.host),
            port=self._get_int_env("DB_PORT", DatabaseConfig.port),
            database=os.getenv("DB_NAME", DatabaseConfig.database),
            username=os.getenv("DB_USER", DatabaseConfig.username),
            password=os.getenv("DB_PASSWORD", DatabaseConfig.password),
            pool_size=self._get_int_env("DB_POOL_SIZE", DatabaseConfig.pool_size),
            timeout=self._get_int_env("DB_TIMEOUT", DatabaseConfig.timeout),
            ssl_enabled=self._get_bool_env("DB_SSL_ENABLED", DatabaseConfig.ssl_enabled),
        )
    
    def _load_redis_config(self) -> RedisConfig:
        """Load Redis configuration from environment."""
        return RedisConfig(
            host=os.getenv("REDIS_HOST", RedisConfig.host),
            port=self._get_int_env("REDIS_PORT", RedisConfig.port),
            database=self._get_int_env("REDIS_DB", RedisConfig.database),
            password=os.getenv("REDIS_PASSWORD"),
            timeout=self._get_int_env("REDIS_TIMEOUT", RedisConfig.timeout),
            max_connections=self._get_int_env("REDIS_MAX_CONNECTIONS", RedisConfig.max_connections),
        )
    
    def _get_int_env(self, key: str, default: int) -> int:
        """Get integer environment variable with default."""
        try:
            return int(os.getenv(key, str(default)))
        except (ValueError, TypeError):
            return default
    
    def _get_float_env(self, key: str, default: float) -> float:
        """Get float environment variable with default."""
        try:
            return float(os.getenv(key, str(default)))
        except (ValueError, TypeError):
            return default
    
    def _get_bool_env(self, key: str, default: bool) -> bool:
        """Get boolean environment variable with default."""
        value = os.getenv(key, str(default)).lower()
        return value in ("true", "1", "yes", "on")
    
    def get_service_port(self, service_name: str, port_type: str = "http") -> int:
        """Get port for a specific service."""
        config = self.load_config()
        
        service_map = {
            "knowledge": (config.ports.KNOWLEDGE_SERVICE, config.ports.KNOWLEDGE_GRPC),
            "memory": (config.ports.MEMORY_SERVICE, config.ports.MEMORY_GRPC),
            "search": (config.ports.SEARCH_SERVICE, config.ports.SEARCH_GRPC),
            "speech": (config.ports.SPEECH_SERVICE, config.ports.SPEECH_GRPC),
            "llm": (config.ports.LLM_SERVICE, config.ports.LLM_GRPC),
            "avatar": (config.ports.AVATAR_SERVICE, config.ports.AVATAR_GRPC),
            "auth": (config.ports.AUTH_SERVICE, config.ports.AUTH_GRPC),
        }
        
        if service_name not in service_map:
            raise ValueError(f"Unknown service: {service_name}")
        
        http_port, grpc_port = service_map[service_name]
        return grpc_port if port_type == "grpc" else http_port


# Global configuration manager instance
_config_manager: Optional[ConfigManager] = None


def get_config_manager(service_name: str = "aura_service") -> ConfigManager:
    """Get global configuration manager instance."""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager(service_name)
    return _config_manager


def get_config(service_name: str = "aura_service") -> ServiceConfig:
    """Get service configuration."""
    return get_config_manager(service_name).load_config()