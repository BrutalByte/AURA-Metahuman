#!/usr/bin/env python3
"""
Advanced Configuration Manager for AURA Dependency Manager
Provides dynamic configuration management, validation, and hot-reloading capabilities
"""

import asyncio
import logging
import json
import yaml
import os
import time
import hashlib
from typing import Dict, List, Any, Optional, Callable, Union, Set
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import threading
from concurrent.futures import ThreadPoolExecutor
import jsonschema
from cryptography.fernet import Fernet
import base64
from enum import Enum
import copy

# Import the new validation module
from .config_validation import ConfigValidator, ValidationResult

# Import error handling
from ..common.error_handling import (
    ErrorHandler, ErrorSeverity, CircuitBreakerConfig,
    get_error_handler, with_error_handling, with_circuit_breaker
)

# Configure logging
logger = logging.getLogger(__name__)

class ConfigFormat(Enum):
    """Configuration file formats."""
    JSON = "json"
    YAML = "yaml"
    TOML = "toml"
    INI = "ini"

class ConfigScope(Enum):
    """Configuration scope levels."""
    GLOBAL = "global"
    SERVICE = "service"
    ENVIRONMENT = "environment"
    USER = "user"

@dataclass
class ConfigChange:
    """Represents a configuration change event."""
    timestamp: datetime
    path: str
    old_value: Any
    new_value: Any
    changed_by: str
    scope: ConfigScope
    validated: bool = True
    applied: bool = False
    rollback_data: Optional[Dict[str, Any]] = None

@dataclass
class ConfigValidationRule:
    """Configuration validation rule."""
    path: str
    rule_type: str  # type, range, enum, regex, custom
    parameters: Dict[str, Any]
    error_message: str
    severity: str = "error"  # error, warning, info

@dataclass
class ConfigTemplate:
    """Configuration template definition."""
    name: str
    description: str
    schema: Dict[str, Any]
    default_values: Dict[str, Any]
    required_fields: List[str]
    validation_rules: List[ConfigValidationRule]
    environment_overrides: Dict[str, Dict[str, Any]] = field(default_factory=dict)

class ConfigFileWatcher(FileSystemEventHandler):
    """File system watcher for configuration changes."""
    
    def __init__(self, config_manager: 'AdvancedConfigManager'):
        self.config_manager = config_manager
        self.last_modified = {}
        
    def on_modified(self, event):
        if event.is_directory:
            return
            
        file_path = event.src_path
        
        # Debounce rapid file changes
        current_time = time.time()
        if file_path in self.last_modified:
            if current_time - self.last_modified[file_path] < 1.0:  # 1 second debounce
                return
        
        self.last_modified[file_path] = current_time
        
        # Check if this is a config file we're watching
        if self.config_manager._is_watched_file(file_path):
            logger.info(f"Configuration file changed: {file_path}")
            asyncio.create_task(self.config_manager._handle_file_change(file_path))

class AdvancedConfigManager:
    """Advanced configuration management system."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.configurations: Dict[str, Dict[str, Any]] = {}
        self.config_schemas: Dict[str, Dict[str, Any]] = {}
        self.config_templates: Dict[str, ConfigTemplate] = {}
        self.validation_rules: Dict[str, List[ConfigValidationRule]] = {}
        self.change_history: List[ConfigChange] = []
        self.change_listeners: Dict[str, List[Callable]] = {}
        self.watched_files: Set[str] = set()
        
        # File watching
        self.file_observer = Observer()
        self.file_watcher = ConfigFileWatcher(self)
        
        # Encryption for sensitive values
        self.encryption_key = self._get_or_create_encryption_key()
        self.cipher_suite = Fernet(self.encryption_key)
        
        # Threading
        self.lock = threading.RLock()
        self.executor = ThreadPoolExecutor(max_workers=4)
        
        # Configuration paths
        self.config_directories = config.get('config_directories', [
            '/etc/aura',
            '/opt/aura/config',
            './config'
        ])
        
        # Hot reload settings
        self.hot_reload_enabled = config.get('hot_reload_enabled', True)
        self.validation_enabled = config.get('validation_enabled', True)
        self.change_tracking_enabled = config.get('change_tracking_enabled', True)
        
        # Initialize built-in templates
        self._initialize_builtin_templates()
        
        # Initialize validator with enhanced error handling
        try:
            self.validator = ConfigValidator(self.config_templates, self.validation_rules)
            logger.info("ConfigValidator initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize ConfigValidator: {e}")
            # Create a fallback validator that always passes
            self.validator = None
        
        # Initialize error handling
        self.error_handler = get_error_handler("configuration_manager")
        self.error_handler.add_circuit_breaker("file_operations", CircuitBreakerConfig(
            failure_threshold=3,
            recovery_timeout=30,
            success_threshold=2
        ))
        
        # Validate all templates work with the validator
        if self.validator:
            asyncio.create_task(self._validate_all_templates())
        
        logger.info("Advanced configuration manager initialized")
    
    def _get_or_create_encryption_key(self) -> bytes:
        """Get or create encryption key for sensitive configuration values."""
        key_file = Path(self.config.get('encryption_key_file', '/etc/aura/config_key'))
        
        if key_file.exists():
            try:
                with open(key_file, 'rb') as f:
                    key_data = f.read()
                    if len(key_data) != 44:  # Fernet key should be 44 bytes when base64 encoded
                        raise ValueError("Invalid key length")
                    return key_data
            except Exception as e:
                logger.error(f"Failed to read encryption key: {e}")
                raise RuntimeError("Cannot start without valid encryption key")
        
        # Generate new key only in development mode
        if self.config.get('environment') == 'development':
            key = Fernet.generate_key()
            
            try:
                key_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)  # Secure directory permissions
                
                # Use atomic write to prevent partial key files
                temp_key_file = key_file.with_suffix('.tmp')
                with open(temp_key_file, 'wb') as f:
                    f.write(key)
                os.chmod(temp_key_file, 0o600)  # Restrict permissions before moving
                temp_key_file.replace(key_file)  # Atomic move
                
                logger.warning(f"Generated new encryption key for development: {key_file}")
                logger.warning("DO NOT use auto-generated keys in production!")
                logger.warning("Key file permissions set to 0o600 (owner read/write only)")
            except Exception as e:
                logger.error(f"Failed to save encryption key: {e}")
                # Clean up temp file if it exists
                if temp_key_file.exists():
                    temp_key_file.unlink()
                raise RuntimeError("Cannot create encryption key")
            
            return key
        else:
            raise RuntimeError(
                "Encryption key not found and not in development mode. "
                "Please provide a valid encryption key file or set environment to 'development'"
            )
    
    def _initialize_builtin_templates(self):
        """Initialize built-in configuration templates."""
        
        # Database configuration template
        db_template = ConfigTemplate(
            name="database",
            description="Database connection configuration",
            schema={
                "type": "object",
                "properties": {
                    "host": {"type": "string"},
                    "port": {"type": "integer", "minimum": 1, "maximum": 65535},
                    "database": {"type": "string"},
                    "username": {"type": "string"},
                    "password": {"type": "string"},
                    "pool_size": {"type": "integer", "minimum": 1, "maximum": 100},
                    "timeout": {"type": "integer", "minimum": 1, "maximum": 300},
                    "ssl_enabled": {"type": "boolean"}
                },
                "required": ["host", "database", "username"]
            },
            default_values={
                "host": "localhost",
                "port": 5432,
                "pool_size": 10,
                "timeout": 30,
                "ssl_enabled": False
            },
            required_fields=["host", "database", "username"],
            validation_rules=[
                ConfigValidationRule(
                    path="port",
                    rule_type="range",
                    parameters={"min": 1, "max": 65535},
                    error_message="Port must be between 1 and 65535"
                ),
                ConfigValidationRule(
                    path="pool_size",
                    rule_type="range",
                    parameters={"min": 1, "max": 100},
                    error_message="Pool size must be between 1 and 100"
                )
            ]
        )
        
        # Redis configuration template
        redis_template = ConfigTemplate(
            name="redis",
            description="Redis connection configuration",
            schema={
                "type": "object",
                "properties": {
                    "host": {"type": "string"},
                    "port": {"type": "integer", "minimum": 1, "maximum": 65535},
                    "database": {"type": "integer", "minimum": 0, "maximum": 15},
                    "password": {"type": ["string", "null"]},
                    "timeout": {"type": "integer", "minimum": 1, "maximum": 60},
                    "max_connections": {"type": "integer", "minimum": 1, "maximum": 1000}
                },
                "required": ["host"]
            },
            default_values={
                "host": "localhost",
                "port": 6379,
                "database": 0,
                "timeout": 5,
                "max_connections": 20
            },
            required_fields=["host"],
            validation_rules=[]
        )
        
        # Monitoring configuration template
        monitoring_template = ConfigTemplate(
            name="monitoring",
            description="Monitoring and observability configuration",
            schema={
                "type": "object",
                "properties": {
                    "enabled": {"type": "boolean"},
                    "metrics_port": {"type": "integer", "minimum": 1024, "maximum": 65535},
                    "dashboard_port": {"type": "integer", "minimum": 1024, "maximum": 65535},
                    "collection_interval": {"type": "integer", "minimum": 1, "maximum": 3600},
                    "retention_days": {"type": "integer", "minimum": 1, "maximum": 365},
                    "alert_thresholds": {
                        "type": "object",
                        "properties": {
                            "cpu_percent": {"type": "number", "minimum": 0, "maximum": 100},
                            "memory_percent": {"type": "number", "minimum": 0, "maximum": 100},
                            "disk_percent": {"type": "number", "minimum": 0, "maximum": 100}
                        }
                    }
                },
                "required": ["enabled"]
            },
            default_values={
                "enabled": True,
                "metrics_port": 9090,
                "dashboard_port": 8099,
                "collection_interval": 30,
                "retention_days": 30,
                "alert_thresholds": {
                    "cpu_percent": 80,
                    "memory_percent": 85,
                    "disk_percent": 90
                }
            },
            required_fields=["enabled"],
            validation_rules=[
                ConfigValidationRule(
                    path="collection_interval",
                    rule_type="range",
                    parameters={"min": 1, "max": 3600},
                    error_message="Collection interval must be between 1 and 3600 seconds"
                )
            ]
        )
        
        # Security configuration template
        security_template = ConfigTemplate(
            name="security",
            description="Security and authentication configuration",
            schema={
                "type": "object",
                "properties": {
                    "authentication_enabled": {"type": "boolean"},
                    "jwt_secret": {"type": "string", "minLength": 32},
                    "token_expiry": {"type": "integer", "minimum": 300, "maximum": 86400},
                    "rate_limiting": {
                        "type": "object",
                        "properties": {
                            "enabled": {"type": "boolean"},
                            "requests_per_minute": {"type": "integer", "minimum": 1, "maximum": 10000}
                        }
                    },
                    "cors": {
                        "type": "object",
                        "properties": {
                            "enabled": {"type": "boolean"},
                            "allowed_origins": {"type": "array", "items": {"type": "string"}}
                        }
                    }
                },
                "required": ["authentication_enabled"]
            },
            default_values={
                "authentication_enabled": True,
                "token_expiry": 3600,
                "rate_limiting": {
                    "enabled": True,
                    "requests_per_minute": 1000
                },
                "cors": {
                    "enabled": True,
                    "allowed_origins": ["http://localhost:3000"]
                }
            },
            required_fields=["authentication_enabled"],
            validation_rules=[
                ConfigValidationRule(
                    path="jwt_secret",
                    rule_type="custom",
                    parameters={"min_length": 32},
                    error_message="JWT secret must be at least 32 characters long"
                )
            ]
        )
        
        # Register templates
        self.config_templates = {
            "database": db_template,
            "redis": redis_template,
            "monitoring": monitoring_template,
            "security": security_template
        }
    
    async def start(self):
        """Start the configuration manager."""
        logger.info("Starting advanced configuration manager")
        
        # Load existing configurations
        await self._load_configurations()
        
        # Start file watching if enabled
        if self.hot_reload_enabled:
            await self._start_file_watching()
        
        logger.info("Advanced configuration manager started")
    
    async def stop(self):
        """Stop the configuration manager."""
        logger.info("Stopping advanced configuration manager")
        
        # Stop file watching
        if self.file_observer.is_alive():
            self.file_observer.stop()
            self.file_observer.join()
        
        self.executor.shutdown(wait=True)
        
        logger.info("Advanced configuration manager stopped")
    
    async def _load_configurations(self):
        """Load configurations from all configured directories."""
        for config_dir in self.config_directories:
            config_path = Path(config_dir)
            if config_path.exists() and config_path.is_dir():
                await self._load_configurations_from_directory(config_path)
    
    async def _load_configurations_from_directory(self, directory: Path):
        """Load configurations from a specific directory."""
        try:
            for file_path in directory.rglob("*.yaml"):
                await self._load_configuration_file(file_path)
            for file_path in directory.rglob("*.yml"):
                await self._load_configuration_file(file_path)
            for file_path in directory.rglob("*.json"):
                await self._load_configuration_file(file_path)
        except Exception as e:
            logger.error(f"Error loading configurations from {directory}: {e}")
    
    async def _load_configuration_file(self, file_path: Path):
        """Load a single configuration file."""
        try:
            with open(file_path, 'r') as f:
                if file_path.suffix.lower() in ['.yaml', '.yml']:
                    config_data = yaml.safe_load(f)
                elif file_path.suffix.lower() == '.json':
                    config_data = json.load(f)
                else:
                    logger.warning(f"Unsupported configuration file format: {file_path}")
                    return
            
            # Use filename (without extension) as configuration name
            config_name = file_path.stem
            
            # Validate configuration if validation is enabled
            if self.validation_enabled:
                validation_result = await self._validate_configuration(config_name, config_data)
                if not validation_result.get('valid', False):
                    logger.error(f"Configuration validation failed for {config_name}: {validation_result.get('errors', [])}")
                    return
            
            # Store configuration
            with self.lock:
                self.configurations[config_name] = config_data
                self.watched_files.add(str(file_path))
            
            logger.info(f"Loaded configuration: {config_name} from {file_path}")
            
        except Exception as e:
            logger.error(f"Error loading configuration file {file_path}: {e}")
    
    async def _start_file_watching(self):
        """Start watching configuration files for changes."""
        for config_dir in self.config_directories:
            config_path = Path(config_dir)
            if config_path.exists():
                self.file_observer.schedule(self.file_watcher, str(config_path), recursive=True)
        
        self.file_observer.start()
        logger.info("Started configuration file watching")
    
    def _is_watched_file(self, file_path: str) -> bool:
        """Check if a file is being watched for configuration changes."""
        return file_path in self.watched_files or any(
            file_path.endswith(ext) for ext in ['.yaml', '.yml', '.json']
        )
    
    async def _handle_file_change(self, file_path: str):
        """Handle configuration file change event."""
        try:
            path = Path(file_path)
            config_name = path.stem
            
            # Reload the configuration
            await self._load_configuration_file(path)
            
            # Notify listeners
            await self._notify_change_listeners(config_name, "file_changed")
            
        except Exception as e:
            logger.error(f"Error handling file change for {file_path}: {e}")
    
    async def get_configuration(self, name: str, scope: ConfigScope = ConfigScope.GLOBAL) -> Optional[Dict[str, Any]]:
        """Get configuration by name and scope."""
        with self.lock:
            config_key = f"{scope.value}:{name}" if scope != ConfigScope.GLOBAL else name
            
            if config_key in self.configurations:
                return copy.deepcopy(self.configurations[config_key])
            elif name in self.configurations:
                return copy.deepcopy(self.configurations[name])
            
            return None
    
    async def set_configuration(self, name: str, config_data: Dict[str, Any], 
                              scope: ConfigScope = ConfigScope.GLOBAL,
                              changed_by: str = "system") -> bool:
        """Set configuration with validation and change tracking."""
        try:
            # Validate configuration
            if self.validation_enabled:
                validation_result = await self._validate_configuration(name, config_data)
                if not validation_result.get('valid', False):
                    logger.error(f"Configuration validation failed: {validation_result.get('errors', [])}")
                    return False
            
            config_key = f"{scope.value}:{name}" if scope != ConfigScope.GLOBAL else name
            
            # Get old value for change tracking
            old_value = None
            with self.lock:
                if config_key in self.configurations:
                    old_value = copy.deepcopy(self.configurations[config_key])
            
            # Apply configuration
            with self.lock:
                self.configurations[config_key] = copy.deepcopy(config_data)
            
            # Track change
            if self.change_tracking_enabled:
                change = ConfigChange(
                    timestamp=datetime.now(),
                    path=config_key,
                    old_value=old_value,
                    new_value=copy.deepcopy(config_data),
                    changed_by=changed_by,
                    scope=scope,
                    validated=True,
                    applied=True,
                    rollback_data={"old_value": old_value} if old_value else None
                )
                self.change_history.append(change)
            
            # Notify listeners
            await self._notify_change_listeners(name, "configuration_updated")
            
            logger.info(f"Configuration updated: {config_key} by {changed_by}")
            return True
            
        except Exception as e:
            logger.error(f"Error setting configuration {name}: {e}")
            return False
    
    async def update_configuration(self, name: str, updates: Dict[str, Any],
                                 scope: ConfigScope = ConfigScope.GLOBAL,
                                 changed_by: str = "system") -> bool:
        """Update specific configuration values."""
        current_config = await self.get_configuration(name, scope)
        if current_config is None:
            logger.error(f"Configuration not found: {name}")
            return False
        
        # Merge updates
        updated_config = self._deep_merge(current_config, updates)
        
        return await self.set_configuration(name, updated_config, scope, changed_by)
    
    def _deep_merge(self, base: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
        """Deep merge two dictionaries."""
        result = copy.deepcopy(base)
        
        for key, value in updates.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = copy.deepcopy(value)
        
        return result
    
    async def delete_configuration(self, name: str, scope: ConfigScope = ConfigScope.GLOBAL,
                                 changed_by: str = "system") -> bool:
        """Delete a configuration."""
        try:
            config_key = f"{scope.value}:{name}" if scope != ConfigScope.GLOBAL else name
            
            old_value = None
            with self.lock:
                if config_key in self.configurations:
                    old_value = copy.deepcopy(self.configurations[config_key])
                    del self.configurations[config_key]
                else:
                    logger.warning(f"Configuration not found for deletion: {config_key}")
                    return False
            
            # Track change
            if self.change_tracking_enabled:
                change = ConfigChange(
                    timestamp=datetime.now(),
                    path=config_key,
                    old_value=old_value,
                    new_value=None,
                    changed_by=changed_by,
                    scope=scope,
                    validated=True,
                    applied=True,
                    rollback_data={"old_value": old_value}
                )
                self.change_history.append(change)
            
            # Notify listeners
            await self._notify_change_listeners(name, "configuration_deleted")
            
            logger.info(f"Configuration deleted: {config_key} by {changed_by}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting configuration {name}: {e}")
            return False
    
    async def _validate_configuration(self, name: str, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate configuration against schema and rules using the new validator."""
        try:
            # Check if validator is available
            if self.validator is None:
                logger.warning("ConfigValidator not available, using fallback validation")
                return await self._fallback_validation(name, config_data)
            
            # Use the new ConfigValidator for validation
            validation_result = await self.validator.validate_configuration(name, config_data)
            
            # Convert ValidationResult to dict format for backward compatibility
            result = self._convert_validation_result(validation_result)
            
            # Log validation results for debugging
            if not result["valid"]:
                logger.warning(f"Configuration validation failed for {name}: {result['errors']}")
            elif result.get("warnings"):
                logger.info(f"Configuration validation warnings for {name}: {result['warnings']}")
            
            return result
            
        except AttributeError as e:
            # Fallback to basic validation if new validator is not properly integrated
            logger.warning(f"New validator not fully integrated, using fallback: {e}")
            return await self._fallback_validation(name, config_data)
            
        except Exception as e:
            logger.error(f"Configuration validation error for {name}: {e}")
            return self._create_error_result(str(e))
    
    def _convert_validation_result(self, validation_result) -> Dict[str, Any]:
        """Convert ValidationResult to dict format for backward compatibility."""
        return {
            "valid": validation_result.valid,
            "errors": validation_result.errors,
            "warnings": validation_result.warnings,
            "details": getattr(validation_result, 'details', {})
        }
    
    def _create_error_result(self, error_message: str) -> Dict[str, Any]:
        """Create a standardized error result."""
        return {
            "valid": False,
            "errors": [f"Validation error: {error_message}"],
            "warnings": []
        }
    
    async def _fallback_validation(self, name: str, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback validation method when new validator is not available."""
        errors = []
        warnings = []
        
        try:
            # Basic validation against templates
            if name in self.config_templates:
                template = self.config_templates[name]
                
                # Check required fields
                for required_field in template.required_fields:
                    if required_field not in config_data:
                        errors.append(f"Missing required field: {required_field}")
                
                # Basic type checking using schema
                try:
                    jsonschema.validate(config_data, template.schema)
                except jsonschema.ValidationError as e:
                    errors.append(f"Schema validation error: {e.message}")
                    
                # Apply basic validation rules if available
                if name in self.validation_rules:
                    for rule in self.validation_rules[name]:
                        try:
                            # Basic rule validation
                            if hasattr(rule, 'path') and hasattr(rule, 'validator'):
                                value = self._get_nested_value(config_data, rule.path)
                                if value is not None and not rule.validator(value):
                                    errors.append(f"Validation failed for {rule.path}: {getattr(rule, 'message', 'Invalid value')}")
                        except Exception as rule_error:
                            warnings.append(f"Could not apply validation rule for {rule.path}: {rule_error}")
            else:
                warnings.append(f"No template found for configuration '{name}', skipping template validation")
                
        except Exception as e:
            errors.append(f"Fallback validation error: {e}")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "fallback_used": True
        }
    
    def _get_nested_value(self, data: Dict[str, Any], path: str) -> Any:
        """Get nested value from dictionary using dot notation."""
        try:
            keys = path.split('.')
            value = data
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return None
    
    async def _validate_all_templates(self):
        """Validate that all configuration templates work with the validator."""
        try:
            for template_name, template in self.config_templates.items():
                # Create a test configuration using default values
                test_config = template.default_values.copy()
                
                # Validate the test configuration
                result = await self._validate_configuration(template_name, test_config)
                
                if not result["valid"]:
                    logger.warning(f"Template '{template_name}' validation failed: {result['errors']}")
                else:
                    logger.debug(f"Template '{template_name}' validation passed")
                    
        except Exception as e:
            logger.error(f"Error validating templates: {e}")
    
    async def validate_template_compatibility(self, template_name: str) -> Dict[str, Any]:
        """Validate that a specific template is compatible with the validator."""
        if template_name not in self.config_templates:
            return {
                "valid": False,
                "errors": [f"Template '{template_name}' not found"],
                "warnings": []
            }
        
        template = self.config_templates[template_name]
        test_config = template.default_values.copy()
        
        return await self._validate_configuration(template_name, test_config)
    

    
    async def add_change_listener(self, config_name: str, callback: Callable):
        """Add a listener for configuration changes."""
        if config_name not in self.change_listeners:
            self.change_listeners[config_name] = []
        
        self.change_listeners[config_name].append(callback)
        logger.debug(f"Added change listener for configuration: {config_name}")
    
    async def remove_change_listener(self, config_name: str, callback: Callable):
        """Remove a configuration change listener."""
        if config_name in self.change_listeners:
            try:
                self.change_listeners[config_name].remove(callback)
                logger.debug(f"Removed change listener for configuration: {config_name}")
            except ValueError:
                pass
    
    async def _notify_change_listeners(self, config_name: str, change_type: str):
        """Notify all listeners of a configuration change."""
        if config_name in self.change_listeners:
            for callback in self.change_listeners[config_name]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(config_name, change_type)
                    else:
                        callback(config_name, change_type)
                except Exception as e:
                    logger.error(f"Error notifying change listener: {e}")
    
    async def encrypt_sensitive_value(self, value: str) -> str:
        """Encrypt a sensitive configuration value."""
        try:
            encrypted_value = self.cipher_suite.encrypt(value.encode())
            return base64.b64encode(encrypted_value).decode()
        except Exception as e:
            logger.error(f"Error encrypting value: {e}")
            raise
    
    async def decrypt_sensitive_value(self, encrypted_value: str) -> str:
        """Decrypt a sensitive configuration value."""
        try:
            encrypted_bytes = base64.b64decode(encrypted_value.encode())
            decrypted_value = self.cipher_suite.decrypt(encrypted_bytes)
            return decrypted_value.decode()
        except Exception as e:
            logger.error(f"Error decrypting value: {e}")
            raise
    
    async def create_configuration_from_template(self, template_name: str, config_name: str,
                                               overrides: Dict[str, Any] = None,
                                               environment: str = "default") -> bool:
        """Create a new configuration from a template."""
        if template_name not in self.config_templates:
            logger.error(f"Template not found: {template_name}")
            return False
        
        template = self.config_templates[template_name]
        
        # Start with default values
        config_data = copy.deepcopy(template.default_values)
        
        # Apply environment-specific overrides
        if environment in template.environment_overrides:
            config_data = self._deep_merge(config_data, template.environment_overrides[environment])
        
        # Apply user overrides
        if overrides:
            config_data = self._deep_merge(config_data, overrides)
        
        # Validate the final configuration
        if self.validation_enabled:
            validation_result = await self._validate_configuration(config_name, config_data)
            if not validation_result.get('valid', False):
                logger.error(f"Template-based configuration validation failed: {validation_result.get('errors', [])}")
                return False
        
        # Save the configuration
        return await self.set_configuration(config_name, config_data, changed_by="template_creation")
            config_data = self._deep_merge(config_data, overrides)
        
        # Set the configuration
        return await self.set_configuration(config_name, config_data, changed_by="template_creation")
    
    async def export_configuration(self, name: str, format: ConfigFormat = ConfigFormat.YAML,
                                 include_sensitive: bool = False) -> str:
        """Export configuration to string format."""
        config_data = await self.get_configuration(name)
        if config_data is None:
            raise ValueError(f"Configuration not found: {name}")
        
        # Remove sensitive values if not included
        if not include_sensitive:
            config_data = self._mask_sensitive_values(config_data)
        
        if format == ConfigFormat.JSON:
            return json.dumps(config_data, indent=2)
        elif format == ConfigFormat.YAML:
            return yaml.dump(config_data, default_flow_style=False, indent=2)
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    def _mask_sensitive_values(self, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """Mask sensitive values in configuration data."""
        sensitive_keys = ['password', 'secret', 'key', 'token', 'credential']
        masked_data = copy.deepcopy(config_data)
        
        def mask_recursive(data):
            if isinstance(data, dict):
                for key, value in data.items():
                    if any(sensitive_key in key.lower() for sensitive_key in sensitive_keys):
                        data[key] = "***MASKED***"
                    else:
                        mask_recursive(value)
            elif isinstance(data, list):
                for item in data:
                    mask_recursive(item)
        
        mask_recursive(masked_data)
        return masked_data
    
    async def rollback_configuration(self, name: str, change_index: int = -1) -> bool:
        """Rollback configuration to a previous state."""
        try:
            # Find the change to rollback
            relevant_changes = [
                change for change in self.change_history
                if change.path == name or change.path.endswith(f":{name}")
            ]
            
            if not relevant_changes:
                logger.error(f"No change history found for configuration: {name}")
                return False
            
            if abs(change_index) > len(relevant_changes):
                logger.error(f"Invalid change index: {change_index}")
                return False
            
            change_to_rollback = relevant_changes[change_index]
            
            if not change_to_rollback.rollback_data:
                logger.error(f"No rollback data available for change")
                return False
            
            old_value = change_to_rollback.rollback_data.get("old_value")
            
            if old_value is None:
                # This was a creation, so delete the configuration
                return await self.delete_configuration(name, changed_by="rollback")
            else:
                # Restore the old value
                return await self.set_configuration(name, old_value, changed_by="rollback")
            
        except Exception as e:
            logger.error(f"Error rolling back configuration {name}: {e}")
            return False
    
    async def get_configuration_history(self, name: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get change history for a configuration."""
        relevant_changes = [
            change for change in self.change_history
            if change.path == name or change.path.endswith(f":{name}")
        ]
        
        # Sort by timestamp (most recent first)
        relevant_changes.sort(key=lambda x: x.timestamp, reverse=True)
        
        # Limit results
        limited_changes = relevant_changes[:limit]
        
        return [asdict(change) for change in limited_changes]
    
    async def validate_all_configurations(self) -> Dict[str, Dict[str, Any]]:
        """Validate all loaded configurations."""
        validation_results = {}
        
        with self.lock:
            for config_name, config_data in self.configurations.items():
                # Extract base name (remove scope prefix if present)
                base_name = config_name.split(':', 1)[-1]
                validation_results[config_name] = await self._validate_configuration(base_name, config_data)
        
        return validation_results
    
    async def get_configuration_summary(self) -> Dict[str, Any]:
        """Get summary of all configurations."""
        with self.lock:
            total_configs = len(self.configurations)
            config_names = list(self.configurations.keys())
        
        total_changes = len(self.change_history)
        recent_changes = [
            asdict(change) for change in 
            sorted(self.change_history, key=lambda x: x.timestamp, reverse=True)[:10]
        ]
        
        return {
            "total_configurations": total_configs,
            "configuration_names": config_names,
            "total_changes": total_changes,
            "recent_changes": recent_changes,
            "templates_available": list(self.config_templates.keys()),
            "hot_reload_enabled": self.hot_reload_enabled,
            "validation_enabled": self.validation_enabled,
            "change_tracking_enabled": self.change_tracking_enabled,
            "watched_files": list(self.watched_files)
        }

# Global configuration manager instance
_config_manager_instance = None

def get_config_manager(config: Dict[str, Any] = None) -> AdvancedConfigManager:
    """Get the global configuration manager instance."""
    global _config_manager_instance
    
    if _config_manager_instance is None:
        if config is None:
            config = {
                'config_directories': ['/etc/aura', '/opt/aura/config', './config'],
                'hot_reload_enabled': True,
                'validation_enabled': True,
                'change_tracking_enabled': True,
                'encryption_key_file': '/etc/aura/config_key'
            }
        _config_manager_instance = AdvancedConfigManager(config)
    
    return _config_manager_instance

if __name__ == "__main__":
    # Example usage
    async def main():
        config = {
            'config_directories': ['./config'],
            'hot_reload_enabled': True,
            'validation_enabled': True,
            'change_tracking_enabled': True
        }
        
        manager = AdvancedConfigManager(config)
        await manager.start()
        
        # Create configuration from template
        await manager.create_configuration_from_template(
            "database",
            "main_db",
            overrides={
                "host": "production-db.example.com",
                "database": "aura_prod",
                "pool_size": 20
            }
        )
        
        # Get configuration
        db_config = await manager.get_configuration("main_db")
        print(f"Database config: {db_config}")
        
        # Update configuration
        await manager.update_configuration("main_db", {"timeout": 60})
        
        # Get configuration history
        history = await manager.get_configuration_history("main_db")
        print(f"Configuration history: {len(history)} changes")
        
        # Export configuration
        exported = await manager.export_configuration("main_db", ConfigFormat.YAML)
        print(f"Exported configuration:\n{exported}")
        
        await manager.stop()
    
    asyncio.run(main())