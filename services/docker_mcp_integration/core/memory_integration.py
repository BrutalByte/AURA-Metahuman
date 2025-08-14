"""Memory service integration for Docker container events and metrics."""

import asyncio
import json
import structlog
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum

from .memory_client import MemoryClient
from ..models.container import ContainerInfo, ContainerStatus, AuraServiceType
from ..config import Settings

logger = structlog.get_logger(__name__)


class EventType(str, Enum):
    """Docker container event types."""
    CONTAINER_CREATED = "container_created"
    CONTAINER_STARTED = "container_started"
    CONTAINER_STOPPED = "container_stopped"
    CONTAINER_RESTARTED = "container_restarted"
    CONTAINER_REMOVED = "container_removed"
    STATUS_CHANGED = "status_changed"
    RESOURCE_ALERT = "resource_alert"
    NETWORK_CHANGED = "network_changed"
    VOLUME_MOUNTED = "volume_mounted"
    SERVICE_HEALTH_CHANGED = "service_health_changed"


@dataclass
class ContainerEvent:
    """Container event information for memory storage."""
    event_id: str
    event_type: EventType
    container_id: str
    container_name: str
    service_type: Optional[str]
    timestamp: datetime
    details: Dict[str, Any]
    context: Dict[str, Any]


@dataclass
class ContainerMetrics:
    """Container metrics for memory storage."""
    metrics_id: str
    container_id: str
    container_name: str
    service_type: Optional[str]
    timestamp: datetime
    cpu_percent: float
    memory_usage: int
    memory_percent: float
    network_io: Dict[str, int]
    disk_io: Dict[str, int]
    additional_metrics: Dict[str, Any]


class MemoryIntegration:
    """Integrates Docker container information with AURA's Memory service."""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.memory_client = MemoryClient(settings)
        self._event_buffer: List[ContainerEvent] = []
        self._metrics_buffer: List[ContainerMetrics] = []
        self._buffer_lock = asyncio.Lock()
        self._flush_task: Optional[asyncio.Task] = None
        
        # Collection names for different types of data
        self.collections = {
            "events": "docker_container_events",
            "metrics": "docker_container_metrics", 
            "logs": "docker_container_logs",
            "topology": "docker_container_topology",
            "insights": "docker_container_insights"
        }
        
    async def initialize(self) -> None:
        """Initialize the memory integration."""
        logger.info("Initializing Memory integration")
        
        # Start background flush task
        self._flush_task = asyncio.create_task(self._flush_buffers_periodically())
        
        # Store initial system context
        await self._store_system_context()
        
        logger.info("Memory integration initialized")
    
    async def _store_system_context(self) -> None:
        """Store initial system context in memory."""
        try:
            context_id = f"docker_system_context_{datetime.utcnow().timestamp()}"
            context_content = f"""
            Docker Container System Context
            
            Timestamp: {datetime.utcnow().isoformat()}
            
            This memory contains context about the Docker container system running AURA services.
            It includes information about container lifecycle events, resource usage patterns,
            and service interactions.
            
            Key concepts:
            - Container events: Creation, start, stop, restart, removal
            - Resource metrics: CPU, memory, network, disk usage
            - Service health: AURA service status and performance
            - Network topology: Container connectivity and communication
            - Log patterns: Important log events and error patterns
            
            This context helps with:
            - Understanding container behavior patterns
            - Identifying resource usage trends
            - Detecting service health issues
            - Optimizing container resource allocation
            - Troubleshooting container problems
            """
            
            context_metadata = {
                "type": "system_context",
                "category": "docker_infrastructure",
                "created_at": datetime.utcnow().isoformat(),
                "version": "1.0"
            }
            
            await self.memory_client.store_memory(
                memory_id=context_id,
                content=context_content,
                metadata=context_metadata,
                collection_name=self.collections["insights"]
            )
            
            logger.info("System context stored in memory")
            
        except Exception as e:
            logger.error("Failed to store system context", error=str(e), exc_info=True)
    
    async def store_container_event(self, event: ContainerEvent) -> bool:
        """Store a container event in memory."""
        try:
            # Create semantic content for the event
            content = self._create_event_content(event)
            
            # Create metadata
            metadata = {
                "event_type": event.event_type.value,
                "container_id": event.container_id,
                "container_name": event.container_name,
                "service_type": event.service_type or "",
                "timestamp": event.timestamp.isoformat(),
                "details": json.dumps(event.details),
                "context": json.dumps(event.context)
            }
            
            # Store in memory
            success = await self.memory_client.store_memory(
                memory_id=event.event_id,
                content=content,
                metadata=metadata,
                collection_name=self.collections["events"]
            )
            
            if success:
                logger.info("Container event stored in memory", 
                           event_id=event.event_id, event_type=event.event_type.value)
            else:
                logger.error("Failed to store container event", 
                            event_id=event.event_id, event_type=event.event_type.value)
            
            return success
            
        except Exception as e:
            logger.error("Error storing container event", 
                        event_id=event.event_id, error=str(e), exc_info=True)
            return False
    
    def _create_event_content(self, event: ContainerEvent) -> str:
        """Create semantic content for a container event."""
        service_info = f" (AURA {event.service_type} service)" if event.service_type else ""
        
        content = f"""
        Container Event: {event.event_type.value.replace('_', ' ').title()}
        
        Container: {event.container_name}{service_info}
        Container ID: {event.container_id}
        Timestamp: {event.timestamp.isoformat()}
        
        Event Details:
        """
        
        for key, value in event.details.items():
            content += f"- {key.replace('_', ' ').title()}: {value}\n"
        
        if event.context:
            content += "\nContext Information:\n"
            for key, value in event.context.items():
                content += f"- {key.replace('_', ' ').title()}: {value}\n"
        
        # Add semantic interpretation
        content += f"\nSemantic Interpretation:\n"
        content += self._get_event_interpretation(event)
        
        return content
    
    def _get_event_interpretation(self, event: ContainerEvent) -> str:
        """Get semantic interpretation of the event."""
        interpretations = {
            EventType.CONTAINER_CREATED: "A new container was created, indicating deployment or scaling activity.",
            EventType.CONTAINER_STARTED: "A container started successfully, service is now available.",
            EventType.CONTAINER_STOPPED: "A container stopped, service may be unavailable or scaling down.",
            EventType.CONTAINER_RESTARTED: "A container restarted, possibly due to health issues or updates.",
            EventType.CONTAINER_REMOVED: "A container was removed, indicating cleanup or decommissioning.",
            EventType.STATUS_CHANGED: "Container status changed, affecting service availability.",
            EventType.RESOURCE_ALERT: "Resource usage alert, may indicate performance issues.",
            EventType.NETWORK_CHANGED: "Network configuration changed, affecting connectivity.",
            EventType.VOLUME_MOUNTED: "Volume mounted, affecting data persistence.",
            EventType.SERVICE_HEALTH_CHANGED: "Service health status changed, affecting system reliability."
        }
        
        base_interpretation = interpretations.get(event.event_type, "Container event occurred.")
        
        # Add service-specific context
        if event.service_type:
            service_context = {
                "llm": "This affects AI language processing capabilities.",
                "speech": "This affects voice recognition and synthesis features.",
                "memory": "This affects system memory and knowledge storage.",
                "knowledge": "This affects knowledge graph and information retrieval.",
                "search": "This affects web search and information gathering.",
                "avatar": "This affects visual representation and interaction.",
                "web": "This affects the main web interface and API gateway.",
                "docker_mcp": "This affects container management and monitoring."
            }
            
            if event.service_type in service_context:
                base_interpretation += f" {service_context[event.service_type]}"
        
        return base_interpretation
    
    async def store_container_metrics(self, metrics: ContainerMetrics) -> bool:
        """Store container metrics in memory."""
        try:
            # Create semantic content for the metrics
            content = self._create_metrics_content(metrics)
            
            # Create metadata
            metadata = {
                "metrics_type": "container_metrics",
                "container_id": metrics.container_id,
                "container_name": metrics.container_name,
                "service_type": metrics.service_type or "",
                "timestamp": metrics.timestamp.isoformat(),
                "cpu_percent": str(metrics.cpu_percent),
                "memory_usage": str(metrics.memory_usage),
                "memory_percent": str(metrics.memory_percent),
                "network_io": json.dumps(metrics.network_io),
                "disk_io": json.dumps(metrics.disk_io),
                "additional_metrics": json.dumps(metrics.additional_metrics)
            }
            
            # Store in memory
            success = await self.memory_client.store_memory(
                memory_id=metrics.metrics_id,
                content=content,
                metadata=metadata,
                collection_name=self.collections["metrics"]
            )
            
            if success:
                logger.debug("Container metrics stored in memory", 
                           metrics_id=metrics.metrics_id, container_name=metrics.container_name)
            else:
                logger.error("Failed to store container metrics", 
                            metrics_id=metrics.metrics_id, container_name=metrics.container_name)
            
            return success
            
        except Exception as e:
            logger.error("Error storing container metrics", 
                        metrics_id=metrics.metrics_id, error=str(e), exc_info=True)
            return False
    
    def _create_metrics_content(self, metrics: ContainerMetrics) -> str:
        """Create semantic content for container metrics."""
        service_info = f" (AURA {metrics.service_type} service)" if metrics.service_type else ""
        
        content = f"""
        Container Resource Metrics
        
        Container: {metrics.container_name}{service_info}
        Container ID: {metrics.container_id}
        Timestamp: {metrics.timestamp.isoformat()}
        
        Resource Usage:
        - CPU Usage: {metrics.cpu_percent:.2f}%
        - Memory Usage: {metrics.memory_usage:,} bytes ({metrics.memory_percent:.2f}%)
        - Network I/O: RX {metrics.network_io.get('rx_bytes', 0):,} bytes, TX {metrics.network_io.get('tx_bytes', 0):,} bytes
        - Disk I/O: Read {metrics.disk_io.get('read_bytes', 0):,} bytes, Write {metrics.disk_io.get('write_bytes', 0):,} bytes
        
        Performance Analysis:
        """
        
        # Add performance analysis
        content += self._analyze_metrics_performance(metrics)
        
        if metrics.additional_metrics:
            content += "\nAdditional Metrics:\n"
            for key, value in metrics.additional_metrics.items():
                content += f"- {key.replace('_', ' ').title()}: {value}\n"
        
        return content
    
    def _analyze_metrics_performance(self, metrics: ContainerMetrics) -> str:
        """Analyze metrics performance and provide insights."""
        analysis = []
        
        # CPU analysis
        if metrics.cpu_percent > 80:
            analysis.append("High CPU usage detected - may indicate performance bottleneck")
        elif metrics.cpu_percent < 5:
            analysis.append("Low CPU usage - container may be idle or underutilized")
        else:
            analysis.append("Normal CPU usage levels")
        
        # Memory analysis
        if metrics.memory_percent > 85:
            analysis.append("High memory usage - may need memory optimization or scaling")
        elif metrics.memory_percent < 10:
            analysis.append("Low memory usage - container may be over-provisioned")
        else:
            analysis.append("Normal memory usage levels")
        
        # Network analysis
        network_total = metrics.network_io.get('rx_bytes', 0) + metrics.network_io.get('tx_bytes', 0)
        if network_total > 100_000_000:  # 100MB
            analysis.append("High network activity - container is actively communicating")
        elif network_total < 1000:  # 1KB
            analysis.append("Low network activity - container may be isolated or idle")
        
        return "\n".join(f"- {item}" for item in analysis)
    
    async def store_container_logs(self, container_id: str, container_name: str, 
                                  service_type: Optional[str], logs: str, 
                                  log_level: str = "info") -> bool:
        """Store container logs in memory for semantic search."""
        try:
            log_id = f"logs_{container_id}_{datetime.utcnow().timestamp()}"
            service_info = f" (AURA {service_type} service)" if service_type else ""
            
            content = f"""
            Container Logs: {container_name}{service_info}
            
            Container ID: {container_id}
            Log Level: {log_level.upper()}
            Timestamp: {datetime.utcnow().isoformat()}
            
            Log Content:
            {logs}
            
            Log Analysis:
            {self._analyze_logs(logs, log_level)}
            """
            
            metadata = {
                "log_type": "container_logs",
                "container_id": container_id,
                "container_name": container_name,
                "service_type": service_type or "",
                "log_level": log_level,
                "timestamp": datetime.utcnow().isoformat(),
                "log_length": str(len(logs))
            }
            
            success = await self.memory_client.store_memory(
                memory_id=log_id,
                content=content,
                metadata=metadata,
                collection_name=self.collections["logs"]
            )
            
            if success:
                logger.debug("Container logs stored in memory", 
                           container_name=container_name, log_level=log_level)
            
            return success
            
        except Exception as e:
            logger.error("Error storing container logs", 
                        container_id=container_id, error=str(e), exc_info=True)
            return False
    
    def _analyze_logs(self, logs: str, log_level: str) -> str:
        """Analyze logs for patterns and insights."""
        analysis = []
        
        # Error pattern detection
        error_patterns = ["error", "exception", "failed", "timeout", "connection refused"]
        for pattern in error_patterns:
            if pattern.lower() in logs.lower():
                analysis.append(f"Detected {pattern} in logs - may indicate issues")
        
        # Performance pattern detection
        perf_patterns = ["slow", "latency", "timeout", "memory", "cpu"]
        for pattern in perf_patterns:
            if pattern.lower() in logs.lower():
                analysis.append(f"Performance-related keyword '{pattern}' found")
        
        # Service-specific patterns
        service_patterns = ["grpc", "http", "api", "database", "cache"]
        for pattern in service_patterns:
            if pattern.lower() in logs.lower():
                analysis.append(f"Service interaction '{pattern}' detected")
        
        if not analysis:
            analysis.append("No significant patterns detected in logs")
        
        return "\n".join(f"- {item}" for item in analysis)
    
    async def search_container_events(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        """Search container events using semantic search."""
        try:
            memories = await self.memory_client.retrieve_memories(
                query=query,
                top_k=top_k,
                collection_name=self.collections["events"]
            )
            
            results = []
            for memory in memories:
                result = {
                    "id": memory.id,
                    "content": memory.content,
                    "metadata": dict(memory.metadata.items()) if memory.metadata else {}
                }
                results.append(result)
            
            logger.info("Container events search completed", 
                       query=query, results_count=len(results))
            return results
            
        except Exception as e:
            logger.error("Error searching container events", 
                        query=query, error=str(e), exc_info=True)
            return []
    
    async def search_container_metrics(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        """Search container metrics using semantic search."""
        try:
            memories = await self.memory_client.retrieve_memories(
                query=query,
                top_k=top_k,
                collection_name=self.collections["metrics"]
            )
            
            results = []
            for memory in memories:
                result = {
                    "id": memory.id,
                    "content": memory.content,
                    "metadata": dict(memory.metadata.items()) if memory.metadata else {}
                }
                results.append(result)
            
            logger.info("Container metrics search completed", 
                       query=query, results_count=len(results))
            return results
            
        except Exception as e:
            logger.error("Error searching container metrics", 
                        query=query, error=str(e), exc_info=True)
            return []
    
    async def search_container_logs(self, query: str, top_k: int = 10) -> List[Dict[str, Any]]:
        """Search container logs using semantic search."""
        try:
            memories = await self.memory_client.retrieve_memories(
                query=query,
                top_k=top_k,
                collection_name=self.collections["logs"]
            )
            
            results = []
            for memory in memories:
                result = {
                    "id": memory.id,
                    "content": memory.content,
                    "metadata": dict(memory.metadata.items()) if memory.metadata else {}
                }
                results.append(result)
            
            logger.info("Container logs search completed", 
                       query=query, results_count=len(results))
            return results
            
        except Exception as e:
            logger.error("Error searching container logs", 
                        query=query, error=str(e), exc_info=True)
            return []
    
    async def store_container_lifecycle_event(self, container: ContainerInfo, 
                                            event_type: EventType, 
                                            additional_context: Optional[Dict[str, Any]] = None) -> bool:
        """Store a container lifecycle event."""
        event_id = f"event_{container.id}_{event_type.value}_{datetime.utcnow().timestamp()}"
        
        details = {
            "image": container.image,
            "status": container.status.value,
            "created_at": container.created_at.isoformat(),
            "started_at": container.started_at.isoformat() if container.started_at else None,
            "ports": [{"container": p.container_port, "host": p.host_port} for p in container.ports],
            "networks": [net.name for net in container.networks],
            "volumes": [{"source": v.source, "destination": v.destination} for v in container.volumes]
        }
        
        context = {
            "is_aura_service": container.is_aura_service,
            "service_type": container.service_type.value if container.service_type else None,
            "labels": container.labels,
            "environment_count": len(container.environment)
        }
        
        if additional_context:
            context.update(additional_context)
        
        event = ContainerEvent(
            event_id=event_id,
            event_type=event_type,
            container_id=container.id,
            container_name=container.name,
            service_type=container.service_type.value if container.service_type else None,
            timestamp=datetime.utcnow(),
            details=details,
            context=context
        )
        
        return await self.store_container_event(event)
    
    async def store_container_resource_metrics(self, container: ContainerInfo) -> bool:
        """Store container resource metrics."""
        if not container.resource_usage:
            return False
        
        metrics_id = f"metrics_{container.id}_{datetime.utcnow().timestamp()}"
        
        metrics = ContainerMetrics(
            metrics_id=metrics_id,
            container_id=container.id,
            container_name=container.name,
            service_type=container.service_type.value if container.service_type else None,
            timestamp=datetime.utcnow(),
            cpu_percent=container.resource_usage.cpu_percent,
            memory_usage=container.resource_usage.memory_usage,
            memory_percent=container.resource_usage.memory_percent,
            network_io={
                "rx_bytes": container.resource_usage.network_io.rx_bytes,
                "tx_bytes": container.resource_usage.network_io.tx_bytes,
                "rx_packets": container.resource_usage.network_io.rx_packets,
                "tx_packets": container.resource_usage.network_io.tx_packets
            },
            disk_io={
                "read_bytes": container.resource_usage.disk_io.read_bytes,
                "write_bytes": container.resource_usage.disk_io.write_bytes,
                "read_ops": container.resource_usage.disk_io.read_ops,
                "write_ops": container.resource_usage.disk_io.write_ops
            },
            additional_metrics={
                "pids": container.resource_usage.pids,
                "memory_limit": container.resource_usage.memory_limit
            }
        )
        
        return await self.store_container_metrics(metrics)
    
    async def _flush_buffers_periodically(self) -> None:
        """Periodically flush event and metrics buffers."""
        while True:
            try:
                await asyncio.sleep(30)  # Flush every 30 seconds
                await self._flush_buffers()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Error in buffer flush task", error=str(e), exc_info=True)
    
    async def _flush_buffers(self) -> None:
        """Flush buffered events and metrics to memory."""
        async with self._buffer_lock:
            # Flush events
            if self._event_buffer:
                events_to_flush = self._event_buffer.copy()
                self._event_buffer.clear()
                
                for event in events_to_flush:
                    await self.store_container_event(event)
            
            # Flush metrics
            if self._metrics_buffer:
                metrics_to_flush = self._metrics_buffer.copy()
                self._metrics_buffer.clear()
                
                for metrics in metrics_to_flush:
                    await self.store_container_metrics(metrics)
    
    async def close(self) -> None:
        """Close the memory integration."""
        if self._flush_task:
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass
        
        # Flush remaining buffers
        await self._flush_buffers()
        
        await self.memory_client.close()
        logger.info("Memory integration closed")