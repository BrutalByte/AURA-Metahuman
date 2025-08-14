"""Secure Docker client with enhanced security validation."""

import asyncio
import json
import os
import stat
import time
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timedelta
import aiohttp
import structlog

from .security_manager import SecurityManager, SecurityContext
from .docker_socket_client import DockerSocketClient, DockerSocketConfig

logger = structlog.get_logger(__name__)


@dataclass
class SecureDockerConfig(DockerSocketConfig):
    """Extended Docker configuration with security settings."""
    enable_operation_validation: bool = True
    enable_resource_limits: bool = True
    max_container_memory: int = 2 * 1024 * 1024 * 1024  # 2GB
    max_container_cpu: float = 2.0  # 2 CPU cores
    allowed_image_registries: List[str] = None
    blocked_image_patterns: List[str] = None
    enable_network_isolation: bool = True
    enable_volume_validation: bool = True
    
    def __post_init__(self):
        if self.allowed_image_registries is None:
            self.allowed_image_registries = [
                "docker.io",
                "registry.hub.docker.com",
                "ghcr.io",
                "gcr.io"
            ]
        
        if self.blocked_image_patterns is None:
            self.blocked_image_patterns = [
                "*:latest",  # Discourage latest tags
                "*/malware*",
                "*/crypto*",
                "*bitcoin*",
                "*mining*"
            ]


class SecureDockerClient(DockerSocketClient):
    """Secure Docker client with enhanced security validation."""
    
    def __init__(self, config: SecureDockerConfig, security_manager: SecurityManager):
        super().__init__(config)
        self.secure_config = config
        self.security_manager = security_manager
        
        # Security metrics
        self.blocked_operations = 0
        self.security_violations = 0
        self.validated_operations = 0
        
        # Operation history for audit
        self.operation_history: List[Dict[str, Any]] = []

    async def secure_operation(
        self, 
        operation: str, 
        context: SecurityContext,
        **kwargs
    ) -> Tuple[bool, Any, Optional[str]]:
        """Execute Docker operation with security validation."""
        
        logger.info("Executing secure Docker operation", 
                   operation=operation, user_id=context.user_id)
        
        # Record operation start
        operation_record = {
            "operation": operation,
            "user_id": context.user_id,
            "client_ip": context.client_ip,
            "timestamp": datetime.utcnow().isoformat(),
            "parameters": self._sanitize_parameters(kwargs)
        }
        
        try:
            # Validate operation authorization
            if not self.security_manager.authorize_operation(context, operation, "docker"):
                self.blocked_operations += 1
                operation_record["status"] = "blocked"
                operation_record["reason"] = "authorization_failed"
                self.operation_history.append(operation_record)
                
                return False, None, "Operation not authorized"
            
            # Validate operation parameters
            is_valid, validation_error = self._validate_operation_security(operation, kwargs)
            if not is_valid:
                self.security_violations += 1
                operation_record["status"] = "blocked"
                operation_record["reason"] = "security_validation_failed"
                operation_record["error"] = validation_error
                self.operation_history.append(operation_record)
                
                return False, None, validation_error
            
            # Execute operation based on type
            result = await self._execute_secure_operation(operation, **kwargs)
            
            self.validated_operations += 1
            operation_record["status"] = "success"
            operation_record["result_summary"] = self._summarize_result(result)
            self.operation_history.append(operation_record)
            
            logger.info("Secure Docker operation completed successfully", 
                       operation=operation, user_id=context.user_id)
            
            return True, result, None
            
        except Exception as e:
            operation_record["status"] = "error"
            operation_record["error"] = str(e)
            self.operation_history.append(operation_record)
            
            logger.error("Secure Docker operation failed", 
                        operation=operation, user_id=context.user_id, error=str(e))
            
            return False, None, f"Operation failed: {e}"
        
        finally:
            # Keep only recent operation history
            if len(self.operation_history) > 1000:
                self.operation_history = self.operation_history[-1000:]

    def _validate_operation_security(self, operation: str, params: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate operation security parameters."""
        
        if not self.secure_config.enable_operation_validation:
            return True, ""
        
        # Container operations validation
        if operation in ["start_container", "stop_container", "restart_container"]:
            return self._validate_container_operation(operation, params)
        
        elif operation in ["create_container", "run_container"]:
            return self._validate_container_creation(params)
        
        elif operation in ["pull_image", "push_image"]:
            return self._validate_image_operation(operation, params)
        
        elif operation in ["create_volume", "remove_volume"]:
            return self._validate_volume_operation(operation, params)
        
        elif operation in ["create_network", "remove_network"]:
            return self._validate_network_operation(operation, params)
        
        elif operation == "exec_container":
            return self._validate_exec_operation(params)
        
        return True, ""

    def _validate_container_operation(self, operation: str, params: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate container operations."""
        
        container_id = params.get("container_id")
        if not container_id:
            return False, "Container ID is required"
        
        # Validate container ID format
        if not isinstance(container_id, str) or len(container_id) < 12:
            return False, "Invalid container ID format"
        
        # Check for suspicious container IDs
        suspicious_patterns = ["../", "~", "$", "`", ";", "|", "&", "rm", "kill"]
        if any(pattern in container_id for pattern in suspicious_patterns):
            return False, "Container ID contains suspicious characters"
        
        return True, ""

    def _validate_container_creation(self, params: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate container creation parameters."""
        
        image = params.get("image")
        if not image:
            return False, "Image name is required"
        
        # Validate image name
        is_valid, error = self._validate_image_name(image)
        if not is_valid:
            return False, error
        
        # Validate resource limits
        if self.secure_config.enable_resource_limits:
            memory = params.get("memory")
            if memory and memory > self.secure_config.max_container_memory:
                return False, f"Memory limit exceeds maximum allowed: {self.secure_config.max_container_memory}"
            
            cpu_limit = params.get("cpu_limit")
            if cpu_limit and cpu_limit > self.secure_config.max_container_cpu:
                return False, f"CPU limit exceeds maximum allowed: {self.secure_config.max_container_cpu}"
        
        # Validate environment variables
        env_vars = params.get("environment", {})
        if env_vars:
            is_valid, error = self._validate_environment_variables(env_vars)
            if not is_valid:
                return False, error
        
        # Validate volume mounts
        volumes = params.get("volumes", [])
        if volumes and self.secure_config.enable_volume_validation:
            is_valid, error = self._validate_volume_mounts(volumes)
            if not is_valid:
                return False, error
        
        # Validate network settings
        networks = params.get("networks", [])
        if networks and self.secure_config.enable_network_isolation:
            is_valid, error = self._validate_network_settings(networks)
            if not is_valid:
                return False, error
        
        return True, ""

    def _validate_image_operation(self, operation: str, params: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate image operations."""
        
        image_name = params.get("image_name") or params.get("image")
        if not image_name:
            return False, "Image name is required"
        
        return self._validate_image_name(image_name)

    def _validate_image_name(self, image_name: str) -> Tuple[bool, str]:
        """Validate Docker image name."""
        
        # Check for suspicious characters
        suspicious_chars = ["../", "~", "$", "`", ";", "|", "&", "\\"]
        if any(char in image_name for char in suspicious_chars):
            return False, "Image name contains suspicious characters"
        
        # Check against blocked patterns
        for pattern in self.secure_config.blocked_image_patterns:
            if self._match_pattern(image_name, pattern):
                return False, f"Image matches blocked pattern: {pattern}"
        
        # Validate registry
        if ":" in image_name and "/" in image_name:
            registry = image_name.split("/")[0]
            if "." in registry and registry not in self.secure_config.allowed_image_registries:
                return False, f"Registry not in allowed list: {registry}"
        
        return True, ""

    def _validate_volume_operation(self, operation: str, params: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate volume operations."""
        
        volume_name = params.get("volume_name")
        if not volume_name:
            return False, "Volume name is required"
        
        # Validate volume name format
        if not volume_name.replace("_", "").replace("-", "").replace(".", "").isalnum():
            return False, "Volume name contains invalid characters"
        
        # Check for suspicious patterns
        suspicious_patterns = ["../", "~", "/etc", "/var", "/usr", "/root"]
        if any(pattern in volume_name for pattern in suspicious_patterns):
            return False, "Volume name contains suspicious path patterns"
        
        return True, ""

    def _validate_network_operation(self, operation: str, params: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate network operations."""
        
        network_name = params.get("network_name")
        if not network_name:
            return False, "Network name is required"
        
        # Validate network name
        if not network_name.replace("_", "").replace("-", "").isalnum():
            return False, "Network name contains invalid characters"
        
        # Check for reserved network names
        reserved_names = ["bridge", "host", "none", "default"]
        if network_name in reserved_names:
            return False, f"Network name is reserved: {network_name}"
        
        return True, ""

    def _validate_exec_operation(self, params: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate container exec operations."""
        
        # Exec operations are generally dangerous, so we're strict
        command = params.get("command", [])
        if not command:
            return False, "Command is required for exec operation"
        
        # Check for dangerous commands
        dangerous_commands = [
            "rm", "rmdir", "del", "format", "fdisk", "mkfs",
            "dd", "wget", "curl", "nc", "netcat", "telnet",
            "ssh", "scp", "rsync", "chmod", "chown", "su", "sudo"
        ]
        
        if isinstance(command, str):
            command_parts = command.split()
        else:
            command_parts = command
        
        if command_parts and command_parts[0] in dangerous_commands:
            return False, f"Command not allowed: {command_parts[0]}"
        
        # Check for shell injection patterns
        dangerous_patterns = [";", "|", "&", "$", "`", "$(", "&&", "||"]
        command_str = " ".join(command_parts) if isinstance(command, list) else command
        
        if any(pattern in command_str for pattern in dangerous_patterns):
            return False, "Command contains potentially dangerous patterns"
        
        return True, ""

    def _validate_environment_variables(self, env_vars: Dict[str, str]) -> Tuple[bool, str]:
        """Validate environment variables."""
        
        # Check for sensitive environment variables
        sensitive_vars = [
            "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY",
            "GOOGLE_APPLICATION_CREDENTIALS", "AZURE_CLIENT_SECRET",
            "DATABASE_PASSWORD", "DB_PASSWORD", "MYSQL_PASSWORD",
            "POSTGRES_PASSWORD", "REDIS_PASSWORD", "API_KEY",
            "SECRET_KEY", "PRIVATE_KEY", "TOKEN"
        ]
        
        for var_name in env_vars.keys():
            if var_name.upper() in sensitive_vars:
                logger.warning("Sensitive environment variable detected", 
                             variable=var_name)
                # Don't block, but log for audit
        
        # Check for injection attempts
        for var_name, var_value in env_vars.items():
            if not isinstance(var_value, str):
                continue
            
            dangerous_patterns = [";", "|", "&", "$", "`", "$("]
            if any(pattern in var_value for pattern in dangerous_patterns):
                return False, f"Environment variable contains dangerous patterns: {var_name}"
        
        return True, ""

    def _validate_volume_mounts(self, volumes: List[Dict[str, str]]) -> Tuple[bool, str]:
        """Validate volume mount configurations."""
        
        dangerous_paths = [
            "/", "/etc", "/usr", "/var", "/root", "/home",
            "/proc", "/sys", "/dev", "/boot", "/lib", "/bin", "/sbin"
        ]
        
        for volume in volumes:
            host_path = volume.get("host_path") or volume.get("source")
            if not host_path:
                continue
            
            # Check for dangerous host paths
            for dangerous_path in dangerous_paths:
                if host_path.startswith(dangerous_path):
                    return False, f"Volume mount to dangerous path not allowed: {host_path}"
            
            # Check for path traversal
            if "../" in host_path or "~" in host_path:
                return False, f"Volume mount contains path traversal: {host_path}"
        
        return True, ""

    def _validate_network_settings(self, networks: List[str]) -> Tuple[bool, str]:
        """Validate network settings."""
        
        # Check for host network mode (dangerous)
        if "host" in networks:
            return False, "Host network mode is not allowed for security reasons"
        
        return True, ""

    def _match_pattern(self, text: str, pattern: str) -> bool:
        """Simple pattern matching with wildcards."""
        
        if "*" not in pattern:
            return text == pattern
        
        # Simple wildcard matching
        parts = pattern.split("*")
        if not text.startswith(parts[0]):
            return False
        
        text = text[len(parts[0]):]
        
        for part in parts[1:-1]:
            if part not in text:
                return False
            text = text[text.index(part) + len(part):]
        
        if parts[-1] and not text.endswith(parts[-1]):
            return False
        
        return True

    async def _execute_secure_operation(self, operation: str, **kwargs) -> Any:
        """Execute the actual Docker operation."""
        
        # Map operation names to parent class methods
        operation_map = {
            "list_containers": self.list_containers,
            "inspect_container": self.inspect_container,
            "start_container": self.start_container,
            "stop_container": self.stop_container,
            "restart_container": self.restart_container,
            "get_container_logs": self.get_container_logs,
            "list_images": self.list_images,
            "inspect_image": self.inspect_image,
            "list_networks": self.list_networks,
            "inspect_network": self.inspect_network,
            "list_volumes": self.list_volumes,
            "inspect_volume": self.inspect_volume,
            "get_system_info": self.get_system_info,
            "get_version": self.get_version,
            "ping": self.ping
        }
        
        if operation not in operation_map:
            raise ValueError(f"Unsupported operation: {operation}")
        
        method = operation_map[operation]
        return await method(**kwargs)

    def _sanitize_parameters(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize parameters for logging."""
        
        sanitized = {}
        sensitive_keys = [
            "password", "secret", "key", "token", "credential",
            "auth", "api_key", "private_key"
        ]
        
        for key, value in params.items():
            if any(sensitive in key.lower() for sensitive in sensitive_keys):
                sanitized[key] = "[REDACTED]"
            elif isinstance(value, (dict, list)):
                sanitized[key] = "[COMPLEX_OBJECT]"
            else:
                sanitized[key] = str(value)[:100]  # Truncate long values
        
        return sanitized

    def _summarize_result(self, result: Any) -> str:
        """Create a summary of the operation result."""
        
        if isinstance(result, list):
            return f"List with {len(result)} items"
        elif isinstance(result, dict):
            return f"Dict with keys: {list(result.keys())[:5]}"
        elif isinstance(result, bool):
            return str(result)
        elif isinstance(result, str):
            return result[:100] + "..." if len(result) > 100 else result
        else:
            return str(type(result))

    async def security_health_check(self) -> Dict[str, Any]:
        """Perform security-focused health check."""
        
        base_health = await self.health_check()
        
        security_health = {
            **base_health,
            "security_features": {
                "operation_validation": self.secure_config.enable_operation_validation,
                "resource_limits": self.secure_config.enable_resource_limits,
                "network_isolation": self.secure_config.enable_network_isolation,
                "volume_validation": self.secure_config.enable_volume_validation,
                "tls_enabled": self.secure_config.enable_tls,
                "certificate_verification": self.secure_config.verify_certificates
            },
            "security_metrics": {
                "validated_operations": self.validated_operations,
                "blocked_operations": self.blocked_operations,
                "security_violations": self.security_violations,
                "operation_history_size": len(self.operation_history)
            },
            "security_config": {
                "max_container_memory": self.secure_config.max_container_memory,
                "max_container_cpu": self.secure_config.max_container_cpu,
                "allowed_registries": len(self.secure_config.allowed_image_registries),
                "blocked_patterns": len(self.secure_config.blocked_image_patterns)
            }
        }
        
        return security_health

    def get_security_audit_log(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get security audit log."""
        
        # Sort by timestamp (most recent first)
        sorted_history = sorted(
            self.operation_history,
            key=lambda x: x["timestamp"],
            reverse=True
        )
        
        return sorted_history[:limit]

    def get_security_metrics(self) -> Dict[str, Any]:
        """Get detailed security metrics."""
        
        total_operations = self.validated_operations + self.blocked_operations
        
        return {
            "total_operations": total_operations,
            "validated_operations": self.validated_operations,
            "blocked_operations": self.blocked_operations,
            "security_violations": self.security_violations,
            "validation_rate": (
                self.validated_operations / max(1, total_operations)
            ),
            "block_rate": (
                self.blocked_operations / max(1, total_operations)
            ),
            "recent_operations": len([
                op for op in self.operation_history
                if datetime.fromisoformat(op["timestamp"]) > 
                   datetime.utcnow().replace(tzinfo=None) - 
                   timedelta(hours=1)
            ]),
            "operation_types": self._get_operation_type_stats()
        }

    def _get_operation_type_stats(self) -> Dict[str, int]:
        """Get statistics by operation type."""
        
        stats = {}
        for operation in self.operation_history:
            op_type = operation["operation"]
            stats[op_type] = stats.get(op_type, 0) + 1
        
        return stats