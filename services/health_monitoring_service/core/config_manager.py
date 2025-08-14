"""
Configuration Manager - Dynamic configuration management.

Manages configuration for the health monitoring system with
support for environment variables and configuration files.
"""

import os
import logging
from typing import Any, Dict
import yaml

logger = logging.getLogger(__name__)


class ConfigurationManager:
    """Configuration manager for health monitoring system."""
    
    def __init__(self):
        self.config: Dict[str, Any] = {}
        self.logger = logging.getLogger(__name__)
    
    async def initialize(self) -> None:
        """Initialize configuration from environment and files."""
        self.logger.info("Initializing Configuration Manager...")
        
        # Load default configuration
        self.config = {
            "health_monitoring": {
                "check_interval": int(os.getenv("HEALTH_CHECK_INTERVAL", "30")),
                "timeout": float(os.getenv("HEALTH_CHECK_TIMEOUT", "10.0")),
                "failure_threshold": int(os.getenv("HEALTH_FAILURE_THRESHOLD", "2")),
                "recovery_attempts": int(os.getenv("HEALTH_RECOVERY_ATTEMPTS", "3"))
            },
            "services": {},
            "distributed": {
                "enabled": os.getenv("DISTRIBUTED_ENABLED", "false").lower() == "true",
                "node_discovery": {
                    "method": os.getenv("NODE_DISCOVERY_METHOD", "multicast"),
                    "interval": int(os.getenv("NODE_DISCOVERY_INTERVAL", "60"))
                }
            },
            "logging": {
                "level": os.getenv("LOG_LEVEL", "INFO").upper()
            }
        }
        
        # Add buffer and storage configurations
        from .metrics_buffer import BufferConfig
        from .metrics_storage import StorageConfig
        
        self.buffer_config = BufferConfig()
        self.storage_config = StorageConfig()
        
        # Add additional configuration attributes
        self.enable_real_time_processing = True
        self.aggregator_config = {}  # Default aggregator config
        self.query_config = {}  # Default query config
        
        # Try to load configuration file if it exists
        config_file = os.getenv("HEALTH_CONFIG_FILE", "health_config.yaml")
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r') as f:
                    file_config = yaml.safe_load(f)
                    if file_config:
                        self._merge_config(self.config, file_config)
                        self.logger.info(f"Loaded configuration from {config_file}")
            except Exception as e:
                self.logger.error(f"Error loading config file {config_file}: {e}")
        
        self.logger.info("Configuration Manager initialized")
    
    def _merge_config(self, base: Dict[str, Any], override: Dict[str, Any]) -> None:
        """Recursively merge configuration dictionaries."""
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._merge_config(base[key], value)
            else:
                base[key] = value
    
    async def get_config(self, key: str, default: Any = None) -> Any:
        """Get configuration value using dot notation."""
        keys = key.split('.')
        value = self.config
        
        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default
    
    async def set_config(self, key: str, value: Any) -> None:
        """Set configuration value using dot notation."""
        keys = key.split('.')
        config = self.config
        
        # Navigate to the parent dictionary
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        # Set the value
        config[keys[-1]] = value
        self.logger.debug(f"Configuration updated: {key} = {value}")
    
    async def reload_config(self) -> None:
        """Reload configuration from sources."""
        await self.initialize()
        self.logger.info("Configuration reloaded")
    
    async def get_all_config(self) -> Dict[str, Any]:
        """Get all configuration."""
        return self.config.copy()
    
    async def shutdown(self) -> None:
        """Shutdown the configuration manager."""
        self.logger.info("Configuration Manager shutdown complete")