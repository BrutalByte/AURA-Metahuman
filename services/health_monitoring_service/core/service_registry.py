"""
Service Registry for AURA Health Monitoring.

Manages the registry of all AURA services with their configurations,
health check endpoints, and dependency relationships.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set
from datetime import datetime

from .interfaces import ServiceStatusEnum

logger = logging.getLogger(__name__)


@dataclass
class ServiceConfig:
    """Configuration for a monitored service."""
    name: str
    address: str
    port: int
    health_endpoint: str = "/health"
    timeout: float = 10.0
    critical: bool = False
    dependencies: List[str] = field(default_factory=list)
    custom_checks: List[str] = field(default_factory=list)
    recovery_strategies: List[str] = field(default_factory=lambda: ["restart"])
    metadata: Dict[str, any] = field(default_factory=dict)


@dataclass
class ServiceInfo:
    """Runtime information about a service."""
    config: ServiceConfig
    status: ServiceStatusEnum = ServiceStatusEnum.UNKNOWN
    last_check: Optional[datetime] = None
    consecutive_failures: int = 0
    total_failures: int = 0
    last_success: Optional[datetime] = None
    recovery_in_progress: bool = False
    
    @property
    def url(self) -> str:
        """Get the full URL for the service."""
        return f"http://{self.config.address}:{self.config.port}"
    
    @property
    def health_url(self) -> str:
        """Get the health check URL for the service."""
        return f"{self.url}{self.config.health_endpoint}"


class ServiceRegistry:
    """Registry for managing AURA services and their configurations."""
    
    def __init__(self):
        self._services: Dict[str, ServiceInfo] = {}
        self._dependency_graph: Dict[str, Set[str]] = {}
        self._reverse_dependencies: Dict[str, Set[str]] = {}
        self._lock = asyncio.Lock()
        self.logger = logging.getLogger(__name__)
    
    async def initialize(self) -> None:
        """Initialize the service registry with default AURA services."""
        self.logger.info("Initializing service registry...")
        
        # Define default AURA services
        default_services = [
            ServiceConfig(
                name="llm_service",
                address="llm_service",
                port=8080,
                critical=True,
                custom_checks=["model_loaded", "gpu_available"],
                metadata={"type": "ai_core", "gpu_required": True}
            ),
            ServiceConfig(
                name="speech_service",
                address="speech_service",
                port=50052,
                critical=False,
                dependencies=["llm_service"],
                custom_checks=["models_loaded", "audio_devices"],
                metadata={"type": "ai_feature", "protocols": ["grpc", "http"]}
            ),
            ServiceConfig(
                name="memory_service",
                address="memory_service",
                port=8000,
                critical=True,
                dependencies=["milvus-standalone"],
                custom_checks=["vector_db_connection"],
                metadata={"type": "data_storage", "database": "milvus"}
            ),
            ServiceConfig(
                name="knowledge_service",
                address="knowledge_service",
                port=8092,
                critical=False,
                dependencies=["neo4j"],
                custom_checks=["graph_db_connection"],
                metadata={"type": "data_storage", "database": "neo4j"}
            ),
            ServiceConfig(
                name="search_service",
                address="search_service",
                port=8091,
                critical=False,
                dependencies=["knowledge_service"],
                metadata={"type": "ai_feature", "external_apis": True}
            ),
            ServiceConfig(
                name="avatar_service",
                address="avatar_service",
                port=8095,
                critical=False,
                dependencies=["speech_service"],
                metadata={"type": "ui_feature", "graphics_required": True}
            ),
            ServiceConfig(
                name="aura_web_server",
                address="aura_web_server",
                port=8090,
                health_endpoint="/api/status/all",  # Use existing status endpoint
                critical=True,
                dependencies=["llm_service", "memory_service"],
                metadata={"type": "gateway", "public_facing": True}
            ),
            ServiceConfig(
                name="docker_mcp_integration",
                address="docker_mcp_integration",
                port=8096,
                health_endpoint="/health",
                critical=False,
                custom_checks=["docker_socket_access", "mcp_connection"],
                metadata={"type": "infrastructure", "docker_required": True, "http_only": True}
            ),
            # Infrastructure services
            ServiceConfig(
                name="neo4j",
                address="neo4j",
                port=7474,
                health_endpoint="/",  # Neo4j root endpoint returns 200 when healthy
                critical=True,
                metadata={"type": "database", "external": True}
            ),
            ServiceConfig(
                name="milvus-standalone",
                address="milvus-standalone",
                port=9091,
                health_endpoint="/health",
                critical=True,
                metadata={"type": "database", "external": True}
            ),
        ]
        
        # Register all default services
        for service_config in default_services:
            await self.register_service(service_config)
        
        self.logger.info(f"Registered {len(default_services)} default services")
    
    async def register_service(self, config: ServiceConfig) -> None:
        """Register a new service in the registry."""
        async with self._lock:
            service_info = ServiceInfo(config=config)
            self._services[config.name] = service_info
            
            # Build dependency graph
            self._dependency_graph[config.name] = set(config.dependencies)
            
            # Build reverse dependency graph
            for dependency in config.dependencies:
                if dependency not in self._reverse_dependencies:
                    self._reverse_dependencies[dependency] = set()
                self._reverse_dependencies[dependency].add(config.name)
        
        self.logger.info(f"Registered service: {config.name}")
    
    async def unregister_service(self, service_name: str) -> bool:
        """Unregister a service from the registry."""
        async with self._lock:
            if service_name not in self._services:
                return False
            
            # Remove from services
            del self._services[service_name]
            
            # Clean up dependency graphs
            if service_name in self._dependency_graph:
                del self._dependency_graph[service_name]
            
            if service_name in self._reverse_dependencies:
                del self._reverse_dependencies[service_name]
            
            # Remove from other services' dependencies
            for deps in self._reverse_dependencies.values():
                deps.discard(service_name)
        
        self.logger.info(f"Unregistered service: {service_name}")
        return True
    
    async def get_service(self, service_name: str) -> Optional[ServiceInfo]:
        """Get service information by name."""
        return self._services.get(service_name)
    
    async def get_all_services(self) -> Dict[str, ServiceInfo]:
        """Get all registered services."""
        return self._services.copy()
    
    async def get_critical_services(self) -> List[ServiceInfo]:
        """Get all critical services."""
        return [
            service for service in self._services.values()
            if service.config.critical
        ]
    
    async def get_dependencies(self, service_name: str) -> Set[str]:
        """Get direct dependencies of a service."""
        return self._dependency_graph.get(service_name, set()).copy()
    
    async def get_dependents(self, service_name: str) -> Set[str]:
        """Get services that depend on the given service."""
        return self._reverse_dependencies.get(service_name, set()).copy()
    
    async def get_dependency_chain(self, service_name: str) -> List[str]:
        """Get the full dependency chain for a service (topologically sorted)."""
        visited = set()
        chain = []
        
        def visit(name: str):
            if name in visited:
                return
            visited.add(name)
            
            # Visit dependencies first
            for dep in self._dependency_graph.get(name, set()):
                visit(dep)
            
            chain.append(name)
        
        visit(service_name)
        return chain
    
    async def get_impact_analysis(self, service_name: str) -> Dict[str, List[str]]:
        """Analyze the impact of a service failure."""
        directly_affected = list(await self.get_dependents(service_name))
        indirectly_affected = []
        
        # Find services that would be indirectly affected
        for dependent in directly_affected:
            indirect = await self.get_dependents(dependent)
            indirectly_affected.extend([s for s in indirect if s not in directly_affected])
        
        return {
            "directly_affected": directly_affected,
            "indirectly_affected": list(set(indirectly_affected))
        }
    
    async def update_service_status(self, service_name: str, status: ServiceStatusEnum, 
                                  last_check: datetime, consecutive_failures: int = 0) -> None:
        """Update service status information."""
        async with self._lock:
            if service_name not in self._services:
                self.logger.warning(f"Attempted to update status for unknown service: {service_name}")
                return
            
            service = self._services[service_name]
            old_status = service.status
            
            service.status = status
            service.last_check = last_check
            service.consecutive_failures = consecutive_failures
            
            if status == ServiceStatusEnum.HEALTHY:
                service.last_success = last_check
                service.recovery_in_progress = False
            elif status == ServiceStatusEnum.FAILED:
                service.total_failures += 1
            elif status == ServiceStatusEnum.RECOVERING:
                service.recovery_in_progress = True
            
            if old_status != status:
                self.logger.info(f"Service {service_name} status changed: {old_status.value} -> {status.value}")
    
    async def set_recovery_in_progress(self, service_name: str, in_progress: bool) -> None:
        """Set recovery status for a service."""
        async with self._lock:
            if service_name in self._services:
                self._services[service_name].recovery_in_progress = in_progress
    
    async def get_services_by_type(self, service_type: str) -> List[ServiceInfo]:
        """Get services by metadata type."""
        return [
            service for service in self._services.values()
            if service.config.metadata.get("type") == service_type
        ]
    
    async def get_healthy_services(self) -> List[ServiceInfo]:
        """Get all currently healthy services."""
        return [
            service for service in self._services.values()
            if service.status == ServiceStatusEnum.HEALTHY
        ]
    
    async def get_failed_services(self) -> List[ServiceInfo]:
        """Get all currently failed services."""
        return [
            service for service in self._services.values()
            if service.status == ServiceStatusEnum.FAILED
        ]
    
    async def get_recovery_order(self, failed_services: List[str]) -> List[str]:
        """Get the optimal order for recovering multiple failed services."""
        # Create a subgraph with only the failed services and their dependencies
        recovery_graph = {}
        all_services = set(failed_services)
        
        # Add dependencies of failed services to ensure proper ordering
        for service in failed_services:
            deps = await self.get_dependencies(service)
            all_services.update(deps)
        
        # Build recovery graph
        for service in all_services:
            recovery_graph[service] = self._dependency_graph.get(service, set()) & all_services
        
        # Topological sort for recovery order
        visited = set()
        order = []
        
        def visit(service: str):
            if service in visited:
                return
            visited.add(service)
            
            for dep in recovery_graph.get(service, set()):
                visit(dep)
            
            if service in failed_services:
                order.append(service)
        
        for service in failed_services:
            visit(service)
        
        return order
    
    async def validate_configuration(self) -> List[str]:
        """Validate service registry configuration and return any issues."""
        issues = []
        
        # Check for circular dependencies
        def has_cycle(service: str, path: Set[str]) -> bool:
            if service in path:
                return True
            
            path.add(service)
            for dep in self._dependency_graph.get(service, set()):
                if has_cycle(dep, path):
                    return True
            path.remove(service)
            return False
        
        for service in self._services:
            if has_cycle(service, set()):
                issues.append(f"Circular dependency detected involving service: {service}")
        
        # Check for missing dependencies
        for service_name, deps in self._dependency_graph.items():
            for dep in deps:
                if dep not in self._services:
                    issues.append(f"Service {service_name} depends on unknown service: {dep}")
        
        return issues