"""Service manager for Docker MCP Integration."""

import asyncio
import os # Added for os.path.exists in DockerClient
import socket # Added for socket in DockerClient
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any
import docker # Added for docker-py client
import docker.errors # Added for docker-py errors

import structlog
import httpx # Added for HTTP requests

from config import Settings
from models.container import (
    ContainerInfo, 
    ContainerListRequest, 
    ContainerOperationRequest,
    ContainerStatus,
    AuraServiceType,
    PortMapping,
    NetworkInfo,
    VolumeMount,
    ResourceMetrics,
    NetworkIO,
    DiskIO
)
from models.mcp import MCPConnectionState, MCPServerInfo, MCPConnectionStatus, MCPError, MCPErrorCode
from .interfaces import (
    ConnectionManagerInterface,
    DiscoveryEngineInterface,
    CacheInterface,
    EventHandlerInterface,
    IntegrationServiceInterface
)
from .docker_client import DockerClient
from .mcp_client import MCPClient
from .cache_manager import CacheManager
from .knowledge_client import KnowledgeClient # Added for Knowledge Service integration
from .knowledge_graph_integration import KnowledgeGraphIntegration
from .memory_client import MemoryClient
from .memory_integration import MemoryIntegration, EventType
from .llm_client import LLMClient
from .llm_integration import LLMIntegration, AnalysisType
from .discovery_engine import DiscoveryEngine
from .docker_discovery import DockerSocketDetector
from .mcp_discovery import MCPServerDiscovery
from .performance_monitor import PerformanceMonitor
from .health_monitor import HealthMonitor

logger = structlog.get_logger(__name__)


class ServiceState(Enum):
    """Service manager state enumeration."""
    UNINITIALIZED = "uninitialized"
    INITIALIZING = "initializing"
    INITIALIZED = "initialized"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


class ServiceManager:
    """Main service manager for Docker MCP Integration."""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.connection_manager: Optional[ConnectionManagerInterface] = None
        self.discovery_engine: Optional[DiscoveryEngine] = None
        self.cache: Optional[CacheInterface] = None
        self.event_handler: Optional[EventHandlerInterface] = None
        self.integration_service: Optional[IntegrationServiceInterface] = None
        self.docker_client: Optional[DockerClient] = None
        self.mcp_client: Optional[MCPClient] = None
        self.cache_manager: Optional[CacheManager] = None
        self.knowledge_client: Optional[KnowledgeClient] = None # Added KnowledgeClient instance
        self.knowledge_graph: Optional[KnowledgeGraphIntegration] = None # Added Knowledge Graph integration
        self.memory_client: Optional[MemoryClient] = None # Added Memory client
        self.memory_integration: Optional[MemoryIntegration] = None # Added Memory integration
        self.llm_client: Optional[LLMClient] = None # Added LLM client
        self.llm_integration: Optional[LLMIntegration] = None # Added LLM integration
        self.docker_socket_detector: Optional[DockerSocketDetector] = None
        self.mcp_server_discovery: Optional[MCPServerDiscovery] = None
        self.performance_monitor: Optional[PerformanceMonitor] = None
        self.health_monitor: Optional[HealthMonitor] = None
        self.log_aggregator: Optional[Any] = None  # LogAggregator instance
        self.debug_manager: Optional[Any] = None  # DebugManager instance
        self.prometheus_exporter: Optional[Any] = None  # Will be imported dynamically
        self._state = ServiceState.UNINITIALIZED
        self._state_lock = asyncio.Lock()

        # Legacy metrics (kept for backward compatibility)
        self._startup_time = datetime.utcnow()
        self._requests_total = 0
        self._requests_failed = 0
        self._docker_operations_total = 0
        self._mcp_requests_total = 0
        self._mcp_request_latency_sum = 0.0
        
    async def initialize(self) -> None:
        """Initialize the service manager."""
        async with self._state_lock:
            if self._state != ServiceState.UNINITIALIZED:
                logger.warning("Service manager already initialized", current_state=self._state.value)
                return
                
            self._state = ServiceState.INITIALIZING
            logger.info("Initializing service manager")
            
            try:
                # Validate configuration
                self._validate_configuration()
                
                # Initialize discovery components
                self.docker_socket_detector = DockerSocketDetector()
                self.mcp_server_discovery = MCPServerDiscovery()
                self.discovery_engine = DiscoveryEngine(
                    self.settings.discovery,
                    self.settings.docker,
                    self.settings.mcp
                )
                
                # Perform initial discovery
                logger.info("Starting Docker environment discovery")
                docker_env = await self.docker_socket_detector.detect_docker_environment()
                
                if docker_env.is_available:
                    logger.info("Docker environment discovered successfully", 
                               socket_path=docker_env.socket_path,
                               docker_version=docker_env.docker_version)
                    # Update Docker config with discovered socket path
                    self.settings.docker.socket_path = docker_env.socket_path
                else:
                    logger.warning("Docker environment not available", 
                                 error=docker_env.error_message)
                
                # Discover MCP servers
                logger.info("Starting MCP server discovery")
                discovered_servers = await self.mcp_server_discovery.discover_mcp_servers()
                
                if discovered_servers:
                    logger.info("MCP servers discovered", count=len(discovered_servers))
                    docker_mcp_server = self.mcp_server_discovery.get_docker_mcp_server()
                    if docker_mcp_server:
                        logger.info("Docker MCP server found", 
                                   endpoint=docker_mcp_server.endpoint_url)
                        # Update MCP config with discovered server
                        self.settings.mcp.server_url = docker_mcp_server.endpoint_url
                else:
                    logger.warning("No MCP servers discovered")
                
                # Initialize Docker client
                self.docker_client = DockerClient(self.settings.docker)
                docker_available = await self.docker_client.initialize()
                
                if docker_available:
                    logger.info("Docker client initialized successfully")
                else:
                    logger.warning("Docker client initialization failed, continuing with limited functionality")
                
                # Initialize MCP client
                self.mcp_client = MCPClient(self.settings, service_manager=self) # Pass self to MCPClient

                # Initialize Cache Manager
                if self.settings.cache.enabled:
                    self.cache_manager = CacheManager(
                        default_ttl=self.settings.cache.default_ttl,
                        max_size=getattr(self.settings.cache, 'max_size', 1000),
                        persistence_enabled=getattr(self.settings.cache, 'persistence_enabled', True),
                        persistence_path=getattr(self.settings.cache, 'persistence_path', None)
                    )
                    await self.cache_manager.initialize()

                # Initialize Knowledge Client
                self.knowledge_client = KnowledgeClient(self.settings)
                
                # Initialize Knowledge Graph Integration
                self.knowledge_graph = KnowledgeGraphIntegration(self.settings)
                await self.knowledge_graph.initialize()
                
                # Initialize Memory Client and Integration
                self.memory_client = MemoryClient(self.settings)
                self.memory_integration = MemoryIntegration(self.settings)
                await self.memory_integration.initialize()
                
                # Initialize LLM Client and Integration
                self.llm_client = LLMClient(self.settings)
                self.llm_integration = LLMIntegration(self.settings)
                await self.llm_integration.initialize()

                # Initialize Performance Monitor
                self.performance_monitor = PerformanceMonitor(history_size=1000)

                # Initialize Health Monitor
                self.health_monitor = HealthMonitor(
                    performance_monitor=self.performance_monitor,
                    mcp_discovery=self.mcp_server_discovery
                )

                # Initialize Log Aggregator
                from .log_aggregator import LogAggregator
                self.log_aggregator = LogAggregator(
                    docker_client=self.docker_client,
                    mcp_client=self.mcp_client,
                    max_entries=getattr(self.settings.monitoring, 'max_log_entries', 10000),
                    storage_directory=getattr(self.settings.monitoring, 'log_storage_directory', 'logs/aggregated')
                )

                # Initialize Debug Tools
                from .debug_tools import get_debug_manager
                self.debug_manager = get_debug_manager()
                
                # Set debug level from configuration
                if hasattr(self.settings.monitoring, 'debug_level'):
                    from .debug_tools import DebugLevel
                    try:
                        debug_level = DebugLevel(self.settings.monitoring.debug_level.lower())
                        self.debug_manager.set_debug_level(debug_level)
                    except ValueError:
                        logger.warning("Invalid debug level in configuration", 
                                     level=self.settings.monitoring.debug_level)

                # Initialize Prometheus Exporter (optional)
                try:
                    from monitoring.prometheus_exporter import PrometheusExporter
                    self.prometheus_exporter = PrometheusExporter(
                        health_monitor=self.health_monitor,
                        performance_monitor=self.performance_monitor,
                        service_name=self.settings.service_name
                    )
                    
                    # Set up alert callback to record alerts in Prometheus
                    if self.health_monitor:
                        self.health_monitor.add_alert_callback(
                            lambda alert: self.prometheus_exporter.record_alert(alert)
                        )
                    
                    logger.info("Prometheus exporter initialized")
                except ImportError:
                    logger.warning("Prometheus client not available, metrics export disabled")
                except Exception as e:
                    logger.warning("Failed to initialize Prometheus exporter", error=str(e))

                self._state = ServiceState.INITIALIZED
                logger.info("Service manager initialized successfully")
                
            except Exception as e:
                self._state = ServiceState.ERROR
                logger.error("Failed to initialize service manager", error=str(e), exc_info=True)
                raise
    
    def _validate_configuration(self) -> None:
        """Validate service configuration."""
        if not self.settings.docker.socket_path:
            raise ValueError("Docker socket path not configured")
        
        if not self.settings.mcp.server_url:
            raise ValueError("MCP server URL not configured")
        
        if self.settings.service_port <= 0 or self.settings.service_port > 65535:
            raise ValueError(f"Invalid service port: {self.settings.service_port}")
    
    async def start(self) -> None:
        """Start the service manager."""
        async with self._state_lock:
            if self._state == ServiceState.UNINITIALIZED:
                await self.initialize()
                
            if self._state == ServiceState.RUNNING:
                return
                
            if self._state != ServiceState.INITIALIZED:
                raise RuntimeError(f"Cannot start service in state: {self._state}")
                
            self._state = ServiceState.STARTING
            logger.info("Starting service manager")
            
            try:
                # Start background tasks
                if self.cache_manager:
                    await self.cache_manager.start_cleanup_loop(interval=self.settings.cache.cleanup_interval)

                # Start health monitoring
                if self.health_monitor:
                    await self.health_monitor.start_monitoring()

                # Start log aggregation monitoring
                if self.log_aggregator:
                    await self.log_aggregator.start_monitoring()
                    logger.info("Log aggregation monitoring started")

                self._state = ServiceState.RUNNING
                logger.info("Service manager started successfully")
                
            except Exception as e:
                self._state = ServiceState.ERROR
                logger.error("Failed to start service manager", error=str(e), exc_info=True)
                raise
    
    async def stop(self) -> None:
        """Stop the service manager."""
        async with self._state_lock:
            if self._state not in [ServiceState.RUNNING, ServiceState.STARTING]:
                return
                
            self._state = ServiceState.STOPPING
            logger.info("Stopping service manager")
            
            try:
                # Stop background tasks and cleanup
                if self.log_aggregator:
                    await self.log_aggregator.stop_monitoring()
                    logger.info("Log aggregation monitoring stopped")
                if self.health_monitor:
                    await self.health_monitor.stop_monitoring()
                if self.cache_manager:
                    await self.cache_manager.stop_cleanup_loop()
                if self.mcp_client:
                    await self.mcp_client.close()
                if self.knowledge_client:
                    await self.knowledge_client.close()
                if self.knowledge_graph:
                    await self.knowledge_graph.close()
                if self.memory_client:
                    await self.memory_client.close()
                if self.memory_integration:
                    await self.memory_integration.close()
                if self.llm_client:
                    await self.llm_client.close()
                if self.llm_integration:
                    await self.llm_integration.close()
                self._state = ServiceState.STOPPED
                logger.info("Service manager stopped successfully")
                
            except Exception as e:
                self._state = ServiceState.ERROR
                logger.error("Error stopping service manager", error=str(e), exc_info=True)
    
    async def health_check(self) -> Dict[str, bool]:
        """Perform health check on all components."""
        is_initialized = self._state in [ServiceState.INITIALIZED, ServiceState.STARTING, ServiceState.RUNNING, ServiceState.STOPPING]
        is_running = self._state == ServiceState.RUNNING
        
        health_status = {
            "overall": False,
            "initialized": is_initialized,
            "running": is_running,
            "docker_client": False,
            "mcp_client": False,
            "discovery_engine": False,
            "docker_socket_detector": False,
            "mcp_server_discovery": False,
            "cache": False
        }
        
        try:
            if is_initialized and is_running:
                # Check Docker client
                if self.docker_client:
                    health_status["docker_client"] = await self.docker_client.is_available()
                
                # Check MCP client connection
                mcp_connection_state = await self.get_mcp_connection_state()
                health_status["mcp_client"] = mcp_connection_state.status == MCPConnectionStatus.CONNECTED

                # Check discovery components
                health_status["discovery_engine"] = self.discovery_engine is not None
                health_status["docker_socket_detector"] = self.docker_socket_detector is not None
                health_status["mcp_server_discovery"] = self.mcp_server_discovery is not None
                
                health_status["cache"] = self.cache_manager is not None # Cache is healthy if initialized
                
                # Overall health is true if all critical components are healthy
                health_status["overall"] = (
                    health_status["docker_client"] and
                    health_status["discovery_engine"] and
                    health_status["docker_socket_detector"] and
                    health_status["mcp_server_discovery"]
                )
            
        except Exception as e:
            logger.error("Health check failed", error=str(e), exc_info=True)
        
        return health_status
    
    async def get_metrics(self) -> Dict[str, Any]:
        """Get service metrics."""
        if self.performance_monitor:
            # Get comprehensive metrics from performance monitor
            performance_summary = self.performance_monitor.get_performance_summary()
            performance_summary["service"] = self.settings.service_name
            performance_summary["timestamp"] = datetime.utcnow().isoformat()
            return performance_summary
        else:
            # Fallback to legacy metrics
            return {
                "service": self.settings.service_name,
                "uptime_seconds": (datetime.utcnow() - self._startup_time).total_seconds() if hasattr(self, '_startup_time') else 0,
                "requests_total": self._requests_total,
                "requests_failed": self._requests_failed,
                "docker_operations_total": self._docker_operations_total,
                "mcp_requests_total": self._mcp_requests_total,
                "mcp_request_latency_ms_avg": self._mcp_request_latency_sum / max(1, self._mcp_requests_total) * 1000 if self._mcp_requests_total > 0 else 0,
                "cache_hits": self.cache_manager.cache_hits if self.cache_manager else 0,
                "cache_misses": self.cache_manager.cache_misses if self.cache_manager else 0,
                "timestamp": datetime.utcnow().isoformat()
            }
    
    async def get_status(self) -> Dict[str, Any]:
        """Get detailed service status."""
        is_initialized = self._state in [ServiceState.INITIALIZED, ServiceState.STARTING, ServiceState.RUNNING, ServiceState.STOPPING]
        is_running = self._state == ServiceState.RUNNING
        
        return {
            "service": self.settings.service_name,
            "version": "1.0.0",
            "state": self._state.value,
            "initialized": is_initialized,
            "running": is_running,
            "configuration": {
                "docker_socket": self.settings.docker.socket_path,
                "mcp_server": self.settings.mcp.server_url,
                "cache_enabled": self.settings.cache.enabled,
                "discovery_enabled": self.settings.discovery.enabled
            },
            "health": await self.health_check(),
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def get_performance_metrics(self) -> Dict[str, Any]:
        """Get detailed performance metrics."""
        if not self.performance_monitor:
            return {"error": "Performance monitor not initialized"}
        
        return {
            "summary": self.performance_monitor.get_performance_summary(),
            "latency_histogram": self.performance_monitor.get_latency_histogram(),
            "operation_breakdown": self.performance_monitor.get_operation_breakdown(),
            "recent_errors": self.performance_monitor.get_recent_errors(),
            "error_summary": self.performance_monitor.get_error_summary(),
            "trending_data": self.performance_monitor.get_trending_data(),
            "health_status": self.performance_monitor.get_health_status()
        }
    
    # Container management methods
    async def list_containers(self, request: ContainerListRequest) -> List[ContainerInfo]:
        """List containers based on request parameters."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        # Try to get from cache first
        cache_key = f"containers_list_{request.all}_{request.limit}_{request.filters}"
        if self.cache_manager and self.settings.cache.enabled:
            cached_data = await self.cache_manager.get(cache_key)
            if cached_data:
                logger.info("Returning container list from cache")
                # Record cache hit in performance monitor
                if self.performance_monitor:
                    self.performance_monitor.record_cache_operation('get', hit=True)
                return cached_data
            else:
                # Record cache miss in performance monitor
                if self.performance_monitor:
                    self.performance_monitor.record_cache_operation('get', hit=False)

        try:
            # Use a simpler approach with direct HTTP requests to Docker API
            import httpx
            import json
            
            # Build query parameters
            params = {}
            if request.all:
                params['all'] = 'true'
            if request.filters:
                params['filters'] = json.dumps(request.filters)
            if request.limit:
                params['limit'] = str(request.limit)
            
            # Make HTTP request to Docker API via Unix socket using sync client in thread
            def get_containers():
                transport = httpx.HTTPTransport(uds=self.config.socket_path)
                with httpx.Client(transport=transport, base_url="http://docker") as client:
                    response = client.get("/containers/json", params=params)
                    response.raise_for_status()
                    return response.json()
            
            loop = asyncio.get_event_loop()
            containers_data = await loop.run_in_executor(None, get_containers)
            
            container_infos = []
            
            for container_data in containers_data:
                # Extract basic information from Docker API response
                container_id = container_data["Id"]
                names = container_data.get("Names", [])
                name = names[0].lstrip("/") if names else container_id[:12]
                image = container_data["Image"]
                image_id = container_data.get("ImageID", "")
                status = self._convert_container_status(container_data["State"])
                state = container_data["State"]
                
                # Extract timestamps
                created_at = datetime.fromtimestamp(container_data["Created"])
                
                # Extract labels
                labels = container_data.get("Labels") or {}
                
                # Detect AURA service
                is_aura_service, service_type = self._detect_aura_service(name, labels);
                
                # Extract port mappings
                ports = []
                if container_data.get("Ports"):
                    for port_data in container_data["Ports"]:
                        if port_data.get("PublicPort"):
                            ports.append(PortMapping(
                                container_port=port_data["PrivatePort"],
                                host_port=port_data["PublicPort"],
                                protocol=port_data.get("Type", "tcp"),
                                host_ip=port_data.get("IP", "0.0.0.0")
                            ))
                
                # Create simplified container info
                container_info = ContainerInfo(
                    id=container_id,
                    name=name,
                    image=image,
                    image_id=image_id,
                    status=status,
                    state=state,
                    ports=ports,
                    networks=[],  # Simplified - not extracting network details
                    volumes=[],   # Simplified - not extracting volume details
                    labels=labels,
                    environment={},  # Simplified - not extracting environment
                    created_at=created_at,
                    started_at=None,  # Simplified
                    finished_at=None,  # Simplified
                    is_aura_service=is_aura_service,
                    service_type=service_type,
                    command=container_data.get("Command", ""),
                    args=[],  # Simplified
                    working_dir=None,  # Simplified
                    user=None  # Simplified
                )
                
                container_infos.append(container_info)
                
                # Apply limit if specified
                if request.limit and len(container_infos) >= request.limit:
                    break
            
            logger.info("Listed containers", 
                       count=len(container_infos),
                       aura_services=len([c for c in container_infos if c.is_aura_service]))
            
            # Store in cache
            if self.cache_manager and self.settings.cache.enabled:
                await self.cache_manager.set(cache_key, container_infos)
                # Record cache set in performance monitor
                if self.performance_monitor:
                    self.performance_monitor.record_cache_operation('set')

            # Update knowledge graph with complete container topology
            if self.knowledge_graph and container_infos:
                await self.knowledge_graph.store_container_topology(container_infos)
            
            # Store container metrics in memory for semantic search
            if self.memory_integration and container_infos:
                for container in container_infos:
                    # Store resource metrics
                    await self.memory_integration.store_container_resource_metrics(container)
                    
                    # Store lifecycle events for new containers
                    if container.status == ContainerStatus.RUNNING and container.started_at:
                        # Check if container was recently started (within last 5 minutes)
                        time_since_start = datetime.utcnow() - container.started_at
                        if time_since_start.total_seconds() < 300:  # 5 minutes
                            await self.memory_integration.store_container_lifecycle_event(
                                container, EventType.CONTAINER_STARTED
                            )

            # Increment performance metrics
            self._docker_operations_total += 1
            self._requests_total += 1
            
            # Record in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('list_containers', True)
                self.performance_monitor.record_request(True)

            return container_infos
            
        except Exception as e:
            logger.error("Failed to list containers", error=str(e), exc_info=True)
            self._requests_failed += 1
            
            # Record failure in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('list_containers', False)
                self.performance_monitor.record_request(False)
                self.performance_monitor.record_error('docker_operation_failed', str(e), {'operation': 'list_containers'})
            
            raise
    
    
    async def get_container(self, container_id: str) -> Optional[ContainerInfo]:
        """Get detailed information about a specific container."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        # Try to get from cache first
        cache_key = f"container_info_{container_id}"
        if self.cache_manager and self.settings.cache.enabled:
            cached_data = await self.cache_manager.get(cache_key)
            if cached_data:
                logger.info("Returning container info from cache", container_id=container_id)
                # Record cache hit in performance monitor
                if self.performance_monitor:
                    self.performance_monitor.record_cache_operation('get', hit=True)
                return cached_data
            else:
                # Record cache miss in performance monitor
                if self.performance_monitor:
                    self.performance_monitor.record_cache_operation('get', hit=False)

        try:
            # Use list_containers with filter to get the specific container
            request = ContainerListRequest(
                all=True,
                filters={"id": container_id}
            )
            
            containers = await self.list_containers(request)
            
            if containers:
                container_info = containers[0]
                # Store in cache
                if self.cache_manager and self.settings.cache.enabled:
                    await self.cache_manager.set(cache_key, container_info)
                    # Record cache set in performance monitor
                    if self.performance_monitor:
                        self.performance_monitor.record_cache_operation('set')
                
                # Increment performance metrics
                self._docker_operations_total += 1
                self._requests_total += 1
                
                # Record in performance monitor
                if self.performance_monitor:
                    self.performance_monitor.record_docker_operation('get_container', True)
                    self.performance_monitor.record_request(True)
                
                return container_info
            
            # Try by name if ID didn't work
            request = ContainerListRequest(
                all=True,
                filters={"name": container_id}
            )
            
            containers = await self.list_containers(request)
            if containers:
                container_info = containers[0]
                # Store in cache
                if self.cache_manager and self.settings.cache.enabled:
                    await self.cache_manager.set(cache_key, container_info)
                    # Record cache set in performance monitor
                    if self.performance_monitor:
                        self.performance_monitor.record_cache_operation('set')
                
                # Increment performance metrics
                self._docker_operations_total += 1
                self._requests_total += 1
                
                # Record in performance monitor
                if self.performance_monitor:
                    self.performance_monitor.record_docker_operation('get_container', True)
                    self.performance_monitor.record_request(True)
                
                return container_info
            return None
            
        except Exception as e:
            logger.error("Failed to get container", container_id=container_id, error=str(e), exc_info=True)
            self._requests_failed += 1
            
            # Record failure in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('get_container', False)
                self.performance_monitor.record_request(False)
                self.performance_monitor.record_error('docker_operation_failed', str(e), {'operation': 'get_container', 'container_id': container_id})
            
            raise
    
    async def start_container(self, request: ContainerOperationRequest) -> bool:
        """Start a container."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        try:
            loop = asyncio.get_event_loop()
            
            container = await loop.run_in_executor(
                None,
                lambda: self._client.containers.get(request.container_id)
            )
            
            await loop.run_in_executor(None, container.start)
            
            logger.info("Container started", container_id=request.container_id)
            
            # Store container start event in memory
            if self.memory_integration:
                await self.store_container_event_in_memory(
                    request.container_id, EventType.CONTAINER_STARTED,
                    {"operation": "manual_start", "force": request.force}
                )
            
            if self.cache_manager and self.settings.cache.enabled:
                await self.cache_manager.delete(f"container_info_{request.container_id}") # Invalidate cache
                # Note: We can't easily delete wildcard patterns, so we'll clear the whole cache
                await self.cache_manager.clear() # Clear cache to invalidate list cache
                # Record cache operations in performance monitor
                if self.performance_monitor:
                    self.performance_monitor.record_cache_operation('delete')
                    self.performance_monitor.record_cache_operation('clear')
            
            # Increment performance metrics
            self._docker_operations_total += 1
            self._requests_total += 1
            
            # Record in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('start_container', True)
                self.performance_monitor.record_request(True)
            
            return True
            
        except docker.errors.NotFound:
            logger.error("Container not found", container_id=request.container_id)
            self._requests_failed += 1
            
            # Record failure in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('start_container', False)
                self.performance_monitor.record_request(False)
                self.performance_monitor.record_error('container_not_found', 'Container not found', {'operation': 'start_container', 'container_id': request.container_id})
            
            return False
        except Exception as e:
            logger.error("Failed to start container", 
                        container_id=request.container_id, 
                        error=str(e), exc_info=True)
            self._requests_failed += 1
            
            # Record failure in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('start_container', False)
                self.performance_monitor.record_request(False)
                self.performance_monitor.record_error('docker_operation_failed', str(e), {'operation': 'start_container', 'container_id': request.container_id})
            
            return False
    
    async def stop_container(self, request: ContainerOperationRequest) -> bool:
        """Stop a container."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        try:
            loop = asyncio.get_event_loop()
            
            container = await loop.run_in_executor(
                None,
                lambda: self._client.containers.get(request.container_id)
            )
            
            await loop.run_in_executor(
                None,
                lambda: container.stop(timeout=request.timeout)
            )
            
            logger.info("Container stopped", container_id=request.container_id)
            
            # Store container stop event in memory
            if self.memory_integration:
                await self.store_container_event_in_memory(
                    request.container_id, EventType.CONTAINER_STOPPED,
                    {"operation": "manual_stop", "force": request.force, "timeout": request.timeout}
                )
            
            if self.cache_manager and self.settings.cache.enabled:
                await self.cache_manager.delete(f"container_info_{request.container_id}") # Invalidate cache
                # Note: We can't easily delete wildcard patterns, so we'll clear the whole cache
                await self.cache_manager.clear() # Clear cache to invalidate list cache
                # Record cache operations in performance monitor
                if self.performance_monitor:
                    self.performance_monitor.record_cache_operation('delete')
                    self.performance_monitor.record_cache_operation('clear')
            
            # Increment performance metrics
            self._docker_operations_total += 1
            self._requests_total += 1
            
            # Record in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('stop_container', True)
                self.performance_monitor.record_request(True)
            
            return True
            
        except docker.errors.NotFound:
            logger.error("Container not found", container_id=request.container_id)
            self._requests_failed += 1
            
            # Record failure in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('stop_container', False)
                self.performance_monitor.record_request(False)
                self.performance_monitor.record_error('container_not_found', 'Container not found', {'operation': 'stop_container', 'container_id': request.container_id})
            
            return False
        except Exception as e:
            logger.error("Failed to stop container", 
                        container_id=request.container_id, 
                        error=str(e), exc_info=True)
            self._requests_failed += 1
            
            # Record failure in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('stop_container', False)
                self.performance_monitor.record_request(False)
                self.performance_monitor.record_error('docker_operation_failed', str(e), {'operation': 'stop_container', 'container_id': request.container_id})
            
            return False
    
    async def restart_container(self, request: ContainerOperationRequest) -> bool:
        """Restart a container."""
        if not await self.is_available():
            raise RuntimeError("Docker client not available")
        
        try:
            loop = asyncio.get_event_loop()
            
            container = await loop.run_in_executor(
                None,
                lambda: self._client.containers.get(request.container_id)
            )
            
            await loop.run_in_executor(
                None,
                lambda: container.restart(timeout=request.timeout)
            )
            
            logger.info("Container restarted", container_id=request.container_id)
            
            # Store container restart event in memory
            if self.memory_integration:
                await self.store_container_event_in_memory(
                    request.container_id, EventType.CONTAINER_RESTARTED,
                    {"operation": "manual_restart", "timeout": request.timeout}
                )
            
            if self.cache_manager and self.settings.cache.enabled:
                await self.cache_manager.delete(f"container_info_{request.container_id}") # Invalidate cache
                # Note: We can't easily delete wildcard patterns, so we'll clear the whole cache
                await self.cache_manager.clear() # Clear cache to invalidate list cache
                # Record cache operations in performance monitor
                if self.performance_monitor:
                    self.performance_monitor.record_cache_operation('delete')
                    self.performance_monitor.record_cache_operation('clear')
            
            # Increment performance metrics
            self._docker_operations_total += 1
            self._requests_total += 1
            
            # Record in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('restart_container', True)
                self.performance_monitor.record_request(True)
            
            return True
            
        except docker.errors.NotFound:
            logger.error("Container not found", container_id=request.container_id)
            self._requests_failed += 1
            
            # Record failure in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('restart_container', False)
                self.performance_monitor.record_request(False)
                self.performance_monitor.record_error('container_not_found', 'Container not found', {'operation': 'restart_container', 'container_id': request.container_id})
            
            return False
        except Exception as e:
            logger.error("Failed to restart container", 
                        container_id=request.container_id, 
                        error=str(e), exc_info=True)
            self._requests_failed += 1
            
            # Record failure in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('restart_container', False)
                self.performance_monitor.record_request(False)
                self.performance_monitor.record_error('docker_operation_failed', str(e), {'operation': 'restart_container', 'container_id': request.container_id})
            
            return False
    
    async def get_container_logs(self, container_id: str, tail: int = 100) -> str:
        """Get container logs."""
        if self._state != ServiceState.RUNNING:
            raise RuntimeError(f"Service not running, current state: {self._state}")
        
        if not self.docker_client:
            logger.error("Docker client not available")
            return ""
        
        try:
            logs = await self.docker_client.get_container_logs(container_id, tail)
            logger.info("Successfully retrieved container logs", container_id=container_id, log_length=len(logs))
            self._docker_operations_total += 1 # Increment Docker operations
            self._requests_total += 1
            
            # Record in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('get_container_logs', True)
                self.performance_monitor.record_request(True)
            
            return logs
        except Exception as e:
            logger.error("Failed to get container logs", container_id=container_id, error=str(e), exc_info=True)
            self._requests_failed += 1
            
            # Record failure in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('get_container_logs', False)
                self.performance_monitor.record_request(False)
                self.performance_monitor.record_error('docker_operation_failed', str(e), {'operation': 'get_container_logs', 'container_id': container_id})
            
            return ""
    
    async def get_container_stats(self, container_id: str) -> Dict[str, Any]:
        """Get container statistics."""
        if self._state != ServiceState.RUNNING:
            raise RuntimeError(f"Service not running, current state: {self._state}")
        
        if not self.docker_client:
            logger.error("Docker client not available")
            return {}
        
        try:
            stats = await self.docker_client.get_container_stats(container_id)
            logger.info("Successfully retrieved container stats", container_id=container_id)
            self._docker_operations_total += 1 # Increment Docker operations
            self._requests_total += 1
            
            # Record in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('get_container_stats', True)
                self.performance_monitor.record_request(True)
            
            return stats
        except Exception as e:
            logger.error("Failed to get container stats", container_id=container_id, error=str(e), exc_info=True)
            self._requests_failed += 1
            
            # Record failure in performance monitor
            if self.performance_monitor:
                self.performance_monitor.record_docker_operation('get_container_stats', False)
                self.performance_monitor.record_request(False)
                self.performance_monitor.record_error('docker_operation_failed', str(e), {'operation': 'get_container_stats', 'container_id': container_id})
            
            return {}
    
    # MCP management methods
    async def get_mcp_connection_state(self) -> MCPConnectionState:
        """Get MCP connection state."""
        mcp_server_info = await self.get_mcp_server_info()
        if mcp_server_info:
            return MCPConnectionState(
                status=MCPConnectionStatus.CONNECTED,
                server_info=mcp_server_info,
                last_connected=datetime.utcnow()
            )
        else:
            return MCPConnectionState(
                status=MCPConnectionStatus.DISCONNECTED,
                last_error=MCPError(
                    code=MCPErrorCode.CONNECTION_ERROR,
                    message="Could not connect to MCP Server or get info."
                )
            )
    
    async def get_mcp_server_info(self) -> Optional[MCPServerInfo]:
        """Get MCP server information."""
        mcp_url = self.settings.mcp.server_url
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{mcp_url}/info", timeout=self.settings.mcp.timeout)
                response.raise_for_status() # Raise an exception for 4xx/5xx responses
                info_data = response.json()
                return MCPServerInfo(**info_data)
        except httpx.RequestError as e:
            logger.error("MCP Server connection error", url=mcp_url, error=str(e), exc_info=True)
            return None
        except Exception as e:
            logger.error("Failed to get MCP Server info", url=mcp_url, error=str(e), exc_info=True)
            return None
    
    async def reconnect_mcp(self) -> bool:
        """Reconnect to MCP server."""
        # Placeholder implementation
        logger.info("Reconnecting to MCP server")
        # In a real scenario, this would involve re-establishing the connection
        # and potentially re-subscribing to events.
        mcp_info = await self.get_mcp_server_info()
        return mcp_info is not None
    
    # Discovery methods
    async def get_discovery_status(self) -> Dict[str, Any]:
        """Get discovery status."""
        if not self.discovery_engine:
            return {
                "enabled": False,
                "error": "Discovery engine not initialized"
            }
        
        return await self.discovery_engine.get_discovery_status()
    
    async def refresh_discovery(self) -> Dict[str, Any]:
        """Refresh discovery."""
        logger.info("Refreshing discovery")
        
        if not self.docker_socket_detector or not self.mcp_server_discovery:
            return {
                "success": False,
                "error": "Discovery components not initialized",
                "timestamp": datetime.utcnow().isoformat()
            }
        
        try:
            # Refresh Docker environment discovery
            docker_env = await self.docker_socket_detector.detect_docker_environment()
            
            # Refresh MCP server discovery
            discovered_servers = await self.mcp_server_discovery.discover_mcp_servers()
            
            docker_mcp_server = self.mcp_server_discovery.get_docker_mcp_server()
            
            return {
                "success": True,
                "docker_found": docker_env.is_available,
                "docker_socket": docker_env.socket_path if docker_env.is_available else None,
                "docker_version": docker_env.docker_version,
                "mcp_found": docker_mcp_server is not None,
                "mcp_endpoint": docker_mcp_server.endpoint_url if docker_mcp_server else None,
                "mcp_servers_count": len(discovered_servers),
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error("Discovery refresh failed", error=str(e), exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }

    async def translate_docker_to_mcp(self, docker_method: str, docker_params: Dict[str, Any]) -> Dict[str, Any]:
        """Placeholder for translating Docker API calls to MCP protocol messages."""
        logger.info("Translating Docker API to MCP", docker_method=docker_method, docker_params=docker_params)
        # In a real implementation, this would involve a mapping layer that converts
        # Docker API requests (e.g., /containers/json) into MCP method calls (e.g., docker.containers.list)
        # and transforms parameters accordingly.

        mcp_method = f"docker.{docker_method.replace('/', '.')}" # Simple heuristic
        mcp_params = docker_params # For now, direct pass-through

        logger.info("Translated to MCP", mcp_method=mcp_method, mcp_params=mcp_params)
        return {"method": mcp_method, "params": mcp_params}

    async def update_knowledge_graph_with_container_info(self, container_info: ContainerInfo):
        """Updates the knowledge graph with container information."""
        if not self.knowledge_graph:
            logger.warning("Knowledge graph integration not initialized. Skipping knowledge graph update.")
            return

        logger.info("Updating knowledge graph with container info", container_id=container_info.id, container_name=container_info.name)
        
        # Use the comprehensive knowledge graph integration
        success = await self.knowledge_graph.store_container_topology([container_info])
        if success:
            logger.info("Successfully updated knowledge graph with container topology", container_id=container_info.id)
        else:
            logger.error("Failed to update knowledge graph with container topology", container_id=container_info.id)    

    # Knowledge Graph integration methods
    async def query_container_dependencies(self, container_id: str) -> Dict[str, Any]:
        """Query container dependency information from knowledge graph."""
        if not self.knowledge_graph:
            logger.warning("Knowledge graph integration not initialized")
            return {"error": "Knowledge graph not available"}
        
        return await self.knowledge_graph.query_container_dependencies(container_id)
    
    async def update_container_status_in_knowledge_graph(self, container_id: str, new_status: ContainerStatus) -> bool:
        """Update container status in knowledge graph."""
        if not self.knowledge_graph:
            logger.warning("Knowledge graph integration not initialized")
            return False
        
        return await self.knowledge_graph.update_container_status(container_id, new_status)
    
    async def cleanup_knowledge_graph(self, retention_hours: int = 24) -> int:
        """Clean up old entries from knowledge graph."""
        if not self.knowledge_graph:
            logger.warning("Knowledge graph integration not initialized")
            return 0
        
        return await self.knowledge_graph.cleanup_old_entries(retention_hours)
    
    async def get_aura_service_topology(self) -> Dict[str, Any]:
        """Get AURA service topology from knowledge graph."""
        if not self.knowledge_graph:
            return {"error": "Knowledge graph not available"}
        
        try:
            # Get all containers and filter for AURA services
            containers = await self.list_containers(ContainerListRequest(all=True))
            aura_services = [c for c in containers if c.is_aura_service]
            
            if not aura_services:
                return {"services": [], "relationships": []}
            
            # Build service topology
            topology = {
                "services": [],
                "relationships": [],
                "networks": {},
                "resource_usage": {}
            }
            
            for service in aura_services:
                service_info = {
                    "id": service.id,
                    "name": service.name,
                    "type": service.service_type.value if service.service_type else "unknown",
                    "status": service.status.value,
                    "image": service.image,
                    "ports": [{"container": p.container_port, "host": p.host_port} for p in service.ports],
                    "networks": [net.name for net in service.networks],
                    "created_at": service.created_at.isoformat(),
                    "started_at": service.started_at.isoformat() if service.started_at else None
                }
                
                if service.resource_usage:
                    service_info["resource_usage"] = {
                        "cpu_percent": service.resource_usage.cpu_percent,
                        "memory_usage": service.resource_usage.memory_usage,
                        "memory_percent": service.resource_usage.memory_percent
                    }
                
                topology["services"].append(service_info)
                
                # Query dependencies for this service
                deps = await self.query_container_dependencies(service.id)
                if "dependencies" in deps:
                    for dep_id in deps["dependencies"]:
                        topology["relationships"].append({
                            "from": service.id,
                            "to": dep_id,
                            "type": "depends_on"
                        })
                
                if "dependents" in deps:
                    for dep_id in deps["dependents"]:
                        topology["relationships"].append({
                            "from": dep_id,
                            "to": service.id,
                            "type": "depends_on"
                        })
            
            return topology
            
        except Exception as e:
            logger.error("Failed to get AURA service topology", error=str(e), exc_info=True)
            return {"error": str(e)}
    
    # Utility methods
    async def is_available(self) -> bool:
        """Check if the service is available for operations."""
        return self._state == ServiceState.RUNNING and self.docker_client is not None   
 
    # Memory integration methods
    async def store_container_event_in_memory(self, container_id: str, event_type: EventType, 
                                            additional_context: Optional[Dict[str, Any]] = None) -> bool:
        """Store a container event in memory."""
        if not self.memory_integration:
            logger.warning("Memory integration not initialized")
            return False
        
        # Get container info
        container = await self.get_container(container_id)
        if not container:
            logger.warning("Container not found", container_id=container_id)
            return False
        
        return await self.memory_integration.store_container_lifecycle_event(
            container, event_type, additional_context
        )
    
    async def store_container_logs_in_memory(self, container_id: str, logs: str, 
                                           log_level: str = "info") -> bool:
        """Store container logs in memory for semantic search."""
        if not self.memory_integration:
            logger.warning("Memory integration not initialized")
            return False
        
        # Get container info
        container = await self.get_container(container_id)
        if not container:
            logger.warning("Container not found", container_id=container_id)
            return False
        
        return await self.memory_integration.store_container_logs(
            container_id=container.id,
            container_name=container.name,
            service_type=container.service_type.value if container.service_type else None,
            logs=logs,
            log_level=log_level
        )
    
    async def search_container_events_in_memory(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        """Search container events using semantic search."""
        if not self.memory_integration:
            logger.warning("Memory integration not initialized")
            return []
        
        return await self.memory_integration.search_container_events(query, top_k)
    
    async def search_container_metrics_in_memory(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        """Search container metrics using semantic search."""
        if not self.memory_integration:
            logger.warning("Memory integration not initialized")
            return []
        
        return await self.memory_integration.search_container_metrics(query, top_k)
    
    async def search_container_logs_in_memory(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        """Search container logs using semantic search."""
        if not self.memory_integration:
            logger.warning("Memory integration not initialized")
            return []
        
        return await self.memory_integration.search_container_logs(query, top_k)
    
    async def get_container_insights_from_memory(self, container_id: str) -> Dict[str, Any]:
        """Get container insights from memory analysis."""
        if not self.memory_integration:
            return {"error": "Memory integration not available"}
        
        try:
            container = await self.get_container(container_id)
            if not container:
                return {"error": "Container not found"}
            
            # Search for events related to this container
            events = await self.memory_integration.search_container_events(
                query=f"container {container.name} {container_id[:12]}", top_k=20
            )
            
            # Search for metrics related to this container
            metrics = await self.memory_integration.search_container_metrics(
                query=f"container {container.name} resource usage", top_k=10
            )
            
            # Search for logs related to this container
            logs = await self.memory_integration.search_container_logs(
                query=f"container {container.name} logs", top_k=10
            )
            
            # Analyze patterns
            insights = {
                "container_id": container_id,
                "container_name": container.name,
                "service_type": container.service_type.value if container.service_type else None,
                "events_count": len(events),
                "metrics_count": len(metrics),
                "logs_count": len(logs),
                "recent_events": events[:5],  # Most recent events
                "performance_metrics": metrics[:3],  # Recent performance data
                "log_patterns": logs[:3],  # Recent log patterns
                "analysis": self._analyze_container_insights(events, metrics, logs)
            }
            
            return insights
            
        except Exception as e:
            logger.error("Failed to get container insights", 
                        container_id=container_id, error=str(e), exc_info=True)
            return {"error": str(e)}
    
    def _analyze_container_insights(self, events: List[Dict], metrics: List[Dict], 
                                   logs: List[Dict]) -> Dict[str, Any]:
        """Analyze container insights from memory data."""
        analysis = {
            "health_status": "unknown",
            "performance_trends": [],
            "common_issues": [],
            "recommendations": []
        }
        
        # Analyze events for health patterns
        restart_count = sum(1 for event in events if "restart" in event.get("content", "").lower())
        error_count = sum(1 for event in events if "error" in event.get("content", "").lower())
        
        if restart_count > 3:
            analysis["health_status"] = "unstable"
            analysis["common_issues"].append(f"Container has restarted {restart_count} times")
            analysis["recommendations"].append("Investigate container stability issues")
        elif error_count > 5:
            analysis["health_status"] = "degraded"
            analysis["common_issues"].append(f"Multiple errors detected ({error_count} events)")
            analysis["recommendations"].append("Review error logs for root cause analysis")
        else:
            analysis["health_status"] = "stable"
        
        # Analyze metrics for performance trends
        high_cpu_count = sum(1 for metric in metrics if "high cpu" in metric.get("content", "").lower())
        high_memory_count = sum(1 for metric in metrics if "high memory" in metric.get("content", "").lower())
        
        if high_cpu_count > 2:
            analysis["performance_trends"].append("Frequent high CPU usage detected")
            analysis["recommendations"].append("Consider CPU optimization or scaling")
        
        if high_memory_count > 2:
            analysis["performance_trends"].append("Frequent high memory usage detected")
            analysis["recommendations"].append("Consider memory optimization or scaling")
        
        # Analyze logs for common patterns
        timeout_count = sum(1 for log in logs if "timeout" in log.get("content", "").lower())
        connection_issues = sum(1 for log in logs if "connection" in log.get("content", "").lower())
        
        if timeout_count > 1:
            analysis["common_issues"].append("Timeout issues detected in logs")
            analysis["recommendations"].append("Check network connectivity and service dependencies")
        
        if connection_issues > 1:
            analysis["common_issues"].append("Connection issues detected in logs")
            analysis["recommendations"].append("Verify service endpoints and network configuration")
        
        return analysis    

    # LLM integration methods
    async def analyze_container_health_with_llm(self, container_id: str) -> Optional[Dict[str, Any]]:
        """Analyze container health using LLM."""
        if not self.llm_integration:
            logger.warning("LLM integration not initialized")
            return None
        
        # Get container info
        container = await self.get_container(container_id)
        if not container:
            logger.warning("Container not found", container_id=container_id)
            return None
        
        analysis = await self.llm_integration.analyze_container_health(container)
        if analysis:
            return {
                "analysis_id": analysis.analysis_id,
                "analysis_type": analysis.analysis_type.value,
                "container_id": analysis.container_id,
                "container_name": analysis.container_name,
                "timestamp": analysis.timestamp.isoformat(),
                "analysis_result": analysis.analysis_result,
                "confidence_score": analysis.confidence_score,
                "recommendations": analysis.recommendations,
                "metadata": analysis.metadata
            }
        return None
    
    async def analyze_system_performance_with_llm(self) -> Optional[Dict[str, Any]]:
        """Analyze system-wide container performance using LLM."""
        if not self.llm_integration:
            logger.warning("LLM integration not initialized")
            return None
        
        # Get all containers
        containers = await self.list_containers(ContainerListRequest(all=True))
        if not containers:
            return None
        
        analysis = await self.llm_integration.analyze_container_performance(containers)
        if analysis:
            return {
                "analysis_id": analysis.analysis_id,
                "analysis_type": analysis.analysis_type.value,
                "timestamp": analysis.timestamp.isoformat(),
                "analysis_result": analysis.analysis_result,
                "confidence_score": analysis.confidence_score,
                "recommendations": analysis.recommendations,
                "metadata": analysis.metadata
            }
        return None
    
    async def analyze_aura_services_health_with_llm(self) -> Optional[Dict[str, Any]]:
        """Analyze AURA services health using LLM."""
        if not self.llm_integration:
            logger.warning("LLM integration not initialized")
            return None
        
        # Get AURA services
        containers = await self.list_containers(ContainerListRequest(all=True))
        aura_services = [c for c in containers if c.is_aura_service]
        
        if not aura_services:
            return {"error": "No AURA services found"}
        
        analysis = await self.llm_integration.analyze_aura_service_health(aura_services)
        if analysis:
            return {
                "analysis_id": analysis.analysis_id,
                "analysis_type": analysis.analysis_type.value,
                "timestamp": analysis.timestamp.isoformat(),
                "analysis_result": analysis.analysis_result,
                "confidence_score": analysis.confidence_score,
                "recommendations": analysis.recommendations,
                "metadata": analysis.metadata
            }
        return None
    
    async def generate_docker_command_with_llm(self, natural_request: str, 
                                             container_id: Optional[str] = None) -> Optional[str]:
        """Generate Docker commands from natural language using LLM."""
        if not self.llm_integration:
            logger.warning("LLM integration not initialized")
            return None
        
        container_context = None
        if container_id:
            container_context = await self.get_container(container_id)
        
        return await self.llm_integration.generate_docker_command(natural_request, container_context)
    
    async def analyze_container_logs_with_llm(self, container_id: str, logs: str) -> Optional[Dict[str, Any]]:
        """Analyze container logs using LLM."""
        if not self.llm_integration:
            logger.warning("LLM integration not initialized")
            return None
        
        # Get container info
        container = await self.get_container(container_id)
        if not container:
            logger.warning("Container not found", container_id=container_id)
            return None
        
        analysis = await self.llm_integration.analyze_container_logs(container, logs)
        if analysis:
            return {
                "analysis_id": analysis.analysis_id,
                "analysis_type": analysis.analysis_type.value,
                "container_id": analysis.container_id,
                "container_name": analysis.container_name,
                "timestamp": analysis.timestamp.isoformat(),
                "analysis_result": analysis.analysis_result,
                "confidence_score": analysis.confidence_score,
                "recommendations": analysis.recommendations,
                "metadata": analysis.metadata
            }
        return None
    
    async def generate_troubleshooting_steps_with_llm(self, problem_description: str, 
                                                    container_id: Optional[str] = None) -> Optional[str]:
        """Generate troubleshooting steps using LLM."""
        if not self.llm_integration:
            logger.warning("LLM integration not initialized")
            return None
        
        container_context = None
        if container_id:
            container_context = await self.get_container(container_id)
        
        return await self.llm_integration.generate_troubleshooting_steps(problem_description, container_context)
    
    async def suggest_container_optimizations_with_llm(self) -> Optional[str]:
        """Suggest container optimizations using LLM."""
        if not self.llm_integration:
            logger.warning("LLM integration not initialized")
            return None
        
        # Get all containers
        containers = await self.list_containers(ContainerListRequest(all=True))
        if not containers:
            return None
        
        return await self.llm_integration.suggest_container_optimizations(containers)
    
    async def get_llm_analysis_history(self, container_id: Optional[str] = None, 
                                     analysis_type: Optional[str] = None,
                                     limit: int = 10) -> List[Dict[str, Any]]:
        """Get LLM analysis history."""
        if not self.llm_integration:
            return []
        
        analysis_type_enum = None
        if analysis_type:
            try:
                analysis_type_enum = AnalysisType(analysis_type)
            except ValueError:
                logger.warning("Invalid analysis type", analysis_type=analysis_type)
        
        analyses = await self.llm_integration.get_recent_analyses(
            container_id=container_id,
            analysis_type=analysis_type_enum,
            limit=limit
        )
        
        return [
            {
                "analysis_id": analysis.analysis_id,
                "analysis_type": analysis.analysis_type.value,
                "container_id": analysis.container_id,
                "container_name": analysis.container_name,
                "timestamp": analysis.timestamp.isoformat(),
                "confidence_score": analysis.confidence_score,
                "recommendations_count": len(analysis.recommendations),
                "metadata": analysis.metadata
            }
            for analysis in analyses
        ]
    
    async def get_intelligent_container_insights(self, container_id: str) -> Dict[str, Any]:
        """Get comprehensive intelligent insights for a container."""
        if not self.llm_integration:
            return {"error": "LLM integration not available"}
        
        try:
            container = await self.get_container(container_id)
            if not container:
                return {"error": "Container not found"}
            
            insights = {
                "container_id": container_id,
                "container_name": container.name,
                "service_type": container.service_type.value if container.service_type else None,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Get health analysis
            health_analysis = await self.llm_integration.analyze_container_health(container)
            if health_analysis:
                insights["health_analysis"] = {
                    "analysis_result": health_analysis.analysis_result,
                    "confidence_score": health_analysis.confidence_score,
                    "recommendations": health_analysis.recommendations
                }
            
            # Get recent logs and analyze them
            try:
                logs = await self.get_container_logs(container_id, tail=200)
                if logs:
                    log_analysis = await self.llm_integration.analyze_container_logs(container, logs)
                    if log_analysis:
                        insights["log_analysis"] = {
                            "analysis_result": log_analysis.analysis_result,
                            "confidence_score": log_analysis.confidence_score,
                            "recommendations": log_analysis.recommendations
                        }
            except Exception as e:
                logger.warning("Failed to analyze logs", container_id=container_id, error=str(e))
            
            # Get memory insights if available
            if self.memory_integration:
                memory_insights = await self.get_container_insights_from_memory(container_id)
                if "error" not in memory_insights:
                    insights["memory_insights"] = memory_insights
            
            # Get knowledge graph dependencies if available
            if self.knowledge_graph:
                dependencies = await self.query_container_dependencies(container_id)
                if "error" not in dependencies:
                    insights["dependencies"] = dependencies
            
            return insights
            
        except Exception as e:
            logger.error("Failed to get intelligent container insights", 
                        container_id=container_id, error=str(e), exc_info=True)
            return {"error": str(e)}