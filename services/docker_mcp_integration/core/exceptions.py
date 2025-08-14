"""Custom exceptions for Docker MCP Integration."""

from typing import Any, Dict, Optional


class DockerMCPException(Exception):
    """Base exception for Docker MCP Integration."""
    
    def __init__(
        self, 
        message: str, 
        error_code: str = "DOCKER_MCP_ERROR",
        details: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.error_code = error_code
        self.details = details or {}
        super().__init__(message)


class DockerConnectionError(DockerMCPException):
    """Docker connection related errors."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "DOCKER_CONNECTION_ERROR", details)


class MCPConnectionError(DockerMCPException):
    """MCP connection related errors."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, "MCP_CONNECTION_ERROR", details)


class ContainerNotFoundError(DockerMCPException):
    """Container not found error."""
    
    def __init__(self, container_id: str):
        super().__init__(
            f"Container not found: {container_id}",
            "CONTAINER_NOT_FOUND",
            {"container_id": container_id}
        )


class ContainerOperationError(DockerMCPException):
    """Container operation errors."""
    
    def __init__(self, operation: str, container_id: str, reason: str):
        super().__init__(
            f"Failed to {operation} container {container_id}: {reason}",
            "CONTAINER_OPERATION_ERROR",
            {"operation": operation, "container_id": container_id, "reason": reason}
        )


class ServiceNotInitializedError(DockerMCPException):
    """Service not initialized error."""
    
    def __init__(self, service_name: str):
        super().__init__(
            f"Service not initialized: {service_name}",
            "SERVICE_NOT_INITIALIZED",
            {"service_name": service_name}
        )


class ConfigurationError(DockerMCPException):
    """Configuration related errors."""
    
    def __init__(self, message: str, config_key: Optional[str] = None):
        details = {"config_key": config_key} if config_key else {}
        super().__init__(message, "CONFIGURATION_ERROR", details)