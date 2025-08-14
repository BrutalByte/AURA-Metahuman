# Type Hint Improvements for Web Server

from typing import Dict, Any, Optional, Union, List
from fastapi import Request, Response
import httpx

# Improved function signatures with proper type hints

async def proxy_request(
    service_addr: Optional[str], 
    path: str, 
    request: Request, 
    timeout: float = 30.0
) -> Response:
    """Generic API proxy helper with proper type hints."""
    # Implementation remains the same
    pass

async def check_single_service_health(
    service_name: str, 
    address: Optional[str]
) -> Dict[str, Any]:
    """Check health of a single service with structured error handling."""
    # Implementation with better error handling
    pass

# Service registry improvements
class ServiceConfig:
    """Type-safe service configuration."""
    def __init__(
        self,
        address: Optional[str],
        health_endpoint: str = "/health",
        timeout: float = 30.0,
        critical: bool = False
    ):
        self.address = address
        self.health_endpoint = health_endpoint
        self.timeout = timeout
        self.critical = critical

# Enhanced service registry with type safety
SERVICE_CONFIGS: Dict[str, ServiceConfig] = {
    "llm": ServiceConfig(LLM_SERVICE_ADDR, critical=True),
    "speech": ServiceConfig(SPEECH_SERVICE_HTTP_ADDR),
    "memory": ServiceConfig(MEMORY_SERVICE_ADDR, critical=True),
    "knowledge": ServiceConfig(KNOWLEDGE_SERVICE_ADDR),
    "search": ServiceConfig(SEARCH_SERVICE_ADDR),
    "avatar": ServiceConfig(AVATAR_SERVICE_ADDR),
    "research": ServiceConfig(RESEARCH_SERVICE_ADDR, timeout=60.0),
    "docker_mcp": ServiceConfig(DOCKER_MCP_SERVICE_ADDR),
    "health_monitoring": ServiceConfig(HEALTH_MONITORING_SERVICE_ADDR)
}