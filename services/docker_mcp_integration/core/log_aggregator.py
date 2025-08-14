"""Log aggregation system for Docker container events."""

import asyncio
import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set, Callable, AsyncGenerator
from dataclasses import dataclass, field
from enum import Enum
import structlog
from pathlib import Path
import aiofiles
from collections import defaultdict, deque

# Import types for type hints only
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .docker_socket_client import DockerSocketClient
    from .mcp_client import MCPClient
    from .exceptions import DockerError, MCPError

logger = structlog.get_logger(__name__)


class LogLevel(Enum):
    """Log levels for container events."""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class EventType(Enum):
    """Types of container events."""
    CONTAINER_START = "container_start"
    CONTAINER_STOP = "container_stop"
    CONTAINER_RESTART = "container_restart"
    CONTAINER_KILL = "container_kill"
    CONTAINER_DIE = "container_die"
    CONTAINER_PAUSE = "container_pause"
    CONTAINER_UNPAUSE = "container_unpause"
    CONTAINER_CREATE = "container_create"
    CONTAINER_DESTROY = "container_destroy"
    CONTAINER_UPDATE = "container_update"
    CONTAINER_RENAME = "container_rename"
    CONTAINER_ATTACH = "container_attach"
    CONTAINER_DETACH = "container_detach"
    CONTAINER_COPY = "container_copy"
    CONTAINER_ARCHIVE = "container_archive"
    CONTAINER_EXPORT = "container_export"
    CONTAINER_HEALTH = "container_health"
    CONTAINER_OOM = "container_oom"
    NETWORK_CONNECT = "network_connect"
    NETWORK_DISCONNECT = "network_disconnect"
    VOLUME_MOUNT = "volume_mount"
    VOLUME_UNMOUNT = "volume_unmount"
    IMAGE_PULL = "image_pull"
    IMAGE_PUSH = "image_push"
    IMAGE_DELETE = "image_delete"
    CUSTOM = "custom"


@dataclass
class ContainerLogEntry:
    """Individual container log entry."""
    timestamp: datetime
    container_id: str
    container_name: str
    service_name: Optional[str]
    log_level: LogLevel
    message: str
    source: str  # "stdout", "stderr", "docker_events", "mcp"
    raw_log: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "container_id": self.container_id,
            "container_name": self.container_name,
            "service_name": self.service_name,
            "log_level": self.log_level.value,
            "message": self.message,
            "source": self.source,
            "raw_log": self.raw_log,
            "metadata": self.metadata
        }


@dataclass
class ContainerEvent:
    """Container lifecycle event."""
    timestamp: datetime
    event_type: EventType
    container_id: str
    container_name: str
    service_name: Optional[str]
    image: Optional[str] = None
    status: Optional[str] = None
    attributes: Dict[str, Any] = field(default_factory=dict)
    source: str = "docker_events"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "event_type": self.event_type.value,
            "container_id": self.container_id,
            "container_name": self.container_name,
            "service_name": self.service_name,
            "image": self.image,
            "status": self.status,
            "attributes": self.attributes,
            "source": self.source
        }


class LogParser:
    """Parser for different log formats."""
    
    def __init__(self):
        # Common log patterns
        self.patterns = {
            "timestamp_iso": re.compile(r'(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)'),
            "log_level": re.compile(r'\b(DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL)\b', re.IGNORECASE),
            "json_log": re.compile(r'^\s*\{.*\}\s*$'),
            "docker_compose_service": re.compile(r'^([a-zA-Z0-9_-]+)\s*\|\s*(.*)$'),
            "python_traceback": re.compile(r'Traceback \(most recent call last\):'),
            "http_request": re.compile(r'(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\s+([^\s]+)\s+HTTP/\d\.\d'),
            "ip_address": re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b'),
            "uuid": re.compile(r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b', re.IGNORECASE)
        }
    
    def parse_log_entry(self, raw_log: str, container_info: Dict[str, Any]) -> ContainerLogEntry:
        """Parse a raw log entry into a structured format."""
        
        # Extract timestamp
        timestamp = self._extract_timestamp(raw_log)
        
        # Extract log level
        log_level = self._extract_log_level(raw_log)
        
        # Extract message (clean up the raw log)
        message = self._extract_message(raw_log)
        
        # Extract metadata
        metadata = self._extract_metadata(raw_log)
        
        # Determine source
        source = "stdout"  # Default, can be overridden
        
        return ContainerLogEntry(
            timestamp=timestamp,
            container_id=container_info.get("id", "unknown"),
            container_name=container_info.get("name", "unknown"),
            service_name=self._extract_service_name(container_info),
            log_level=log_level,
            message=message,
            source=source,
            raw_log=raw_log,
            metadata=metadata
        )
    
    def _extract_timestamp(self, raw_log: str) -> datetime:
        """Extract timestamp from log entry."""
        match = self.patterns["timestamp_iso"].search(raw_log)
        if match:
            try:
                timestamp_str = match.group(1)
                # Handle different timestamp formats
                for fmt in [
                    "%Y-%m-%dT%H:%M:%S.%fZ",
                    "%Y-%m-%dT%H:%M:%SZ",
                    "%Y-%m-%dT%H:%M:%S.%f",
                    "%Y-%m-%dT%H:%M:%S",
                    "%Y-%m-%d %H:%M:%S.%f",
                    "%Y-%m-%d %H:%M:%S"
                ]:
                    try:
                        return datetime.strptime(timestamp_str.replace("Z", ""), fmt.replace("Z", ""))
                    except ValueError:
                        continue
            except Exception:
                pass
        
        # Fallback to current time
        return datetime.utcnow()
    
    def _extract_log_level(self, raw_log: str) -> LogLevel:
        """Extract log level from log entry."""
        match = self.patterns["log_level"].search(raw_log)
        if match:
            level_str = match.group(1).upper()
            if level_str in ["WARN", "WARNING"]:
                return LogLevel.WARNING
            elif level_str in ["FATAL", "CRITICAL"]:
                return LogLevel.CRITICAL
            else:
                try:
                    return LogLevel(level_str.lower())
                except ValueError:
                    pass
        
        # Try to infer from content
        raw_lower = raw_log.lower()
        if any(word in raw_lower for word in ["error", "exception", "failed", "failure"]):
            return LogLevel.ERROR
        elif any(word in raw_lower for word in ["warn", "warning", "deprecated"]):
            return LogLevel.WARNING
        elif any(word in raw_lower for word in ["debug", "trace"]):
            return LogLevel.DEBUG
        
        return LogLevel.INFO
    
    def _extract_message(self, raw_log: str) -> str:
        """Extract clean message from raw log."""
        # Remove timestamp if present
        message = self.patterns["timestamp_iso"].sub("", raw_log).strip()
        
        # Remove log level if present
        message = self.patterns["log_level"].sub("", message).strip()
        
        # Remove docker-compose service prefix if present
        compose_match = self.patterns["docker_compose_service"].match(message)
        if compose_match:
            message = compose_match.group(2).strip()
        
        # Clean up extra whitespace
        message = re.sub(r'\s+', ' ', message).strip()
        
        return message or raw_log.strip()
    
    def _extract_metadata(self, raw_log: str) -> Dict[str, Any]:
        """Extract metadata from log entry."""
        metadata = {}
        
        # Check if it's JSON
        if self.patterns["json_log"].match(raw_log):
            try:
                json_data = json.loads(raw_log)
                metadata["json_fields"] = json_data
                metadata["is_json"] = True
            except json.JSONDecodeError:
                pass
        
        # Extract IP addresses
        ip_matches = self.patterns["ip_address"].findall(raw_log)
        if ip_matches:
            metadata["ip_addresses"] = ip_matches
        
        # Extract UUIDs
        uuid_matches = self.patterns["uuid"].findall(raw_log)
        if uuid_matches:
            metadata["uuids"] = uuid_matches
        
        # Extract HTTP requests
        http_match = self.patterns["http_request"].search(raw_log)
        if http_match:
            metadata["http_method"] = http_match.group(1)
            metadata["http_path"] = http_match.group(2)
        
        # Check for Python traceback
        if self.patterns["python_traceback"].search(raw_log):
            metadata["has_traceback"] = True
        
        return metadata
    
    def _extract_service_name(self, container_info: Dict[str, Any]) -> Optional[str]:
        """Extract service name from container info."""
        # Try labels first
        labels = container_info.get("labels", {})
        
        # Docker Compose service name
        if "com.docker.compose.service" in labels:
            return labels["com.docker.compose.service"]
        
        # AURA service name
        if "aura.service.name" in labels:
            return labels["aura.service.name"]
        
        # Try to infer from container name
        name = container_info.get("name", "")
        if name.startswith("/"):
            name = name[1:]  # Remove leading slash
        
        # Common AURA service patterns
        aura_services = [
            "llm_service", "speech_service", "memory_service", "knowledge_service",
            "search_service", "avatar_service", "auth_service", "aura_web_server",
            "docker_mcp_integration"
        ]
        
        for service in aura_services:
            if service in name:
                return service
        
        return None


class LogAggregator:
    """Main log aggregation system."""
    
    def __init__(
        self,
        docker_client: Optional[Any] = None,
        mcp_client: Optional[Any] = None,
        max_entries: int = 10000,
        storage_directory: str = "logs/aggregated"
    ):
        self.docker_client = docker_client
        self.mcp_client = mcp_client
        self.max_entries = max_entries
        self.storage_directory = Path(storage_directory)
        self.storage_directory.mkdir(parents=True, exist_ok=True)
        
        # Log storage
        self.log_entries: deque = deque(maxlen=max_entries)
        self.events: deque = deque(maxlen=max_entries)
        
        # Parsers and filters
        self.log_parser = LogParser()
        self.filters: List[Callable[[ContainerLogEntry], bool]] = []
        self.event_filters: List[Callable[[ContainerEvent], bool]] = []
        
        # Monitoring state
        self.is_monitoring = False
        self.monitored_containers: Set[str] = set()
        self.monitoring_tasks: List[asyncio.Task] = []
        
        # Statistics
        self.stats = {
            "total_log_entries": 0,
            "total_events": 0,
            "entries_by_level": defaultdict(int),
            "entries_by_service": defaultdict(int),
            "events_by_type": defaultdict(int),
            "last_activity": None
        }
        
        # Configuration
        self.config = {
            "follow_logs": True,
            "include_timestamps": True,
            "buffer_size": 1000,
            "flush_interval": 30,  # seconds
            "auto_persist": True,
            "log_levels": [level.value for level in LogLevel],
            "event_types": [event_type.value for event_type in EventType]
        }
    
    async def start_monitoring(self, container_filters: Optional[Dict[str, Any]] = None):
        """Start monitoring container logs and events."""
        if self.is_monitoring:
            logger.warning("Log aggregation already monitoring")
            return
        
        self.is_monitoring = True
        logger.info("Starting log aggregation monitoring")
        
        try:
            # Start Docker events monitoring
            if self.docker_client:
                events_task = asyncio.create_task(self._monitor_docker_events())
                self.monitoring_tasks.append(events_task)
            
            # Start container log monitoring
            containers = await self._get_containers_to_monitor(container_filters)
            for container in containers:
                if container["id"] not in self.monitored_containers:
                    log_task = asyncio.create_task(self._monitor_container_logs(container))
                    self.monitoring_tasks.append(log_task)
                    self.monitored_containers.add(container["id"])
            
            # Start periodic persistence
            if self.config["auto_persist"]:
                persist_task = asyncio.create_task(self._periodic_persistence())
                self.monitoring_tasks.append(persist_task)
            
            logger.info("Log aggregation monitoring started", 
                       containers=len(self.monitored_containers),
                       tasks=len(self.monitoring_tasks))
        
        except Exception as e:
            logger.error("Failed to start log aggregation monitoring", error=str(e))
            await self.stop_monitoring()
            raise
    
    async def stop_monitoring(self):
        """Stop monitoring container logs and events."""
        if not self.is_monitoring:
            return
        
        self.is_monitoring = False
        logger.info("Stopping log aggregation monitoring")
        
        # Cancel all monitoring tasks
        for task in self.monitoring_tasks:
            task.cancel()
        
        # Wait for tasks to complete
        if self.monitoring_tasks:
            await asyncio.gather(*self.monitoring_tasks, return_exceptions=True)
        
        self.monitoring_tasks.clear()
        self.monitored_containers.clear()
        
        # Final persistence
        if self.config["auto_persist"]:
            await self.persist_logs()
        
        logger.info("Log aggregation monitoring stopped")
    
    async def _get_containers_to_monitor(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Get list of containers to monitor."""
        containers = []
        
        if self.docker_client:
            try:
                all_containers = await self.docker_client.list_containers(all=False)
                
                for container in all_containers:
                    # Apply filters if provided
                    if filters:
                        if not self._container_matches_filters(container, filters):
                            continue
                    
                    containers.append(container)
            
            except Exception as e:
                logger.error("Failed to get containers for monitoring", error=str(e))
        
        return containers
    
    def _container_matches_filters(self, container: Dict[str, Any], filters: Dict[str, Any]) -> bool:
        """Check if container matches the provided filters."""
        
        # Name filter
        if "names" in filters:
            container_names = container.get("names", [])
            if not any(name in container_names for name in filters["names"]):
                return False
        
        # Label filter
        if "labels" in filters:
            container_labels = container.get("labels", {})
            for key, value in filters["labels"].items():
                if container_labels.get(key) != value:
                    return False
        
        # Status filter
        if "status" in filters:
            if container.get("status", "").lower() not in [s.lower() for s in filters["status"]]:
                return False
        
        return True
    
    async def _monitor_docker_events(self):
        """Monitor Docker events."""
        try:
            logger.info("Starting Docker events monitoring")
            
            async for event in self.docker_client.events():
                if not self.is_monitoring:
                    break
                
                try:
                    container_event = await self._parse_docker_event(event)
                    if container_event:
                        await self._add_event(container_event)
                
                except Exception as e:
                    logger.error("Error processing Docker event", error=str(e), event=event)
        
        except asyncio.CancelledError:
            logger.info("Docker events monitoring cancelled")
        except Exception as e:
            logger.error("Docker events monitoring failed", error=str(e))
    
    async def _monitor_container_logs(self, container: Dict[str, Any]):
        """Monitor logs for a specific container."""
        container_id = container["id"]
        container_name = container.get("names", ["unknown"])[0]
        
        try:
            logger.debug("Starting log monitoring for container", 
                        container_id=container_id[:12],
                        container_name=container_name)
            
            async for log_line in self.docker_client.logs(
                container_id,
                follow=self.config["follow_logs"],
                timestamps=self.config["include_timestamps"]
            ):
                if not self.is_monitoring:
                    break
                
                try:
                    log_entry = self.log_parser.parse_log_entry(log_line, container)
                    
                    # Apply filters
                    if self._should_include_log_entry(log_entry):
                        await self._add_log_entry(log_entry)
                
                except Exception as e:
                    logger.error("Error processing log entry", 
                               error=str(e), 
                               container_id=container_id[:12],
                               log_line=log_line[:100])
        
        except asyncio.CancelledError:
            logger.debug("Container log monitoring cancelled", container_id=container_id[:12])
        except Exception as e:
            logger.error("Container log monitoring failed", 
                        error=str(e), 
                        container_id=container_id[:12])
    
    async def _parse_docker_event(self, event: Dict[str, Any]) -> Optional[ContainerEvent]:
        """Parse a Docker event into a ContainerEvent."""
        
        event_type_str = event.get("Type", "")
        action = event.get("Action", "")
        
        # Map Docker events to our event types
        event_type_mapping = {
            "start": EventType.CONTAINER_START,
            "stop": EventType.CONTAINER_STOP,
            "restart": EventType.CONTAINER_RESTART,
            "kill": EventType.CONTAINER_KILL,
            "die": EventType.CONTAINER_DIE,
            "pause": EventType.CONTAINER_PAUSE,
            "unpause": EventType.CONTAINER_UNPAUSE,
            "create": EventType.CONTAINER_CREATE,
            "destroy": EventType.CONTAINER_DESTROY,
            "update": EventType.CONTAINER_UPDATE,
            "rename": EventType.CONTAINER_RENAME,
            "attach": EventType.CONTAINER_ATTACH,
            "detach": EventType.CONTAINER_DETACH,
            "copy": EventType.CONTAINER_COPY,
            "archive": EventType.CONTAINER_ARCHIVE,
            "export": EventType.CONTAINER_EXPORT,
            "health_status": EventType.CONTAINER_HEALTH,
            "oom": EventType.CONTAINER_OOM,
            "connect": EventType.NETWORK_CONNECT,
            "disconnect": EventType.NETWORK_DISCONNECT
        }
        
        event_type = event_type_mapping.get(action, EventType.CUSTOM)
        
        # Only process container events
        if event_type_str != "container" and event_type == EventType.CUSTOM:
            return None
        
        actor = event.get("Actor", {})
        attributes = actor.get("Attributes", {})
        
        return ContainerEvent(
            timestamp=datetime.fromtimestamp(event.get("time", 0)),
            event_type=event_type,
            container_id=actor.get("ID", "unknown"),
            container_name=attributes.get("name", "unknown"),
            service_name=attributes.get("com.docker.compose.service"),
            image=attributes.get("image"),
            status=action,
            attributes=attributes,
            source="docker_events"
        )
    
    def _should_include_log_entry(self, log_entry: ContainerLogEntry) -> bool:
        """Check if log entry should be included based on filters."""
        
        # Check log level filter
        if log_entry.log_level.value not in self.config["log_levels"]:
            return False
        
        # Apply custom filters
        for filter_func in self.filters:
            if not filter_func(log_entry):
                return False
        
        return True
    
    def _should_include_event(self, event: ContainerEvent) -> bool:
        """Check if event should be included based on filters."""
        
        # Check event type filter
        if event.event_type.value not in self.config["event_types"]:
            return False
        
        # Apply custom filters
        for filter_func in self.event_filters:
            if not filter_func(event):
                return False
        
        return True
    
    async def _add_log_entry(self, log_entry: ContainerLogEntry):
        """Add a log entry to the aggregation."""
        self.log_entries.append(log_entry)
        
        # Update statistics
        self.stats["total_log_entries"] += 1
        self.stats["entries_by_level"][log_entry.log_level.value] += 1
        if log_entry.service_name:
            self.stats["entries_by_service"][log_entry.service_name] += 1
        self.stats["last_activity"] = datetime.utcnow()
        
        logger.debug("Log entry added", 
                    container=log_entry.container_name,
                    level=log_entry.log_level.value,
                    service=log_entry.service_name)
    
    async def _add_event(self, event: ContainerEvent):
        """Add an event to the aggregation."""
        if not self._should_include_event(event):
            return
        
        self.events.append(event)
        
        # Update statistics
        self.stats["total_events"] += 1
        self.stats["events_by_type"][event.event_type.value] += 1
        self.stats["last_activity"] = datetime.utcnow()
        
        logger.debug("Container event added",
                    container=event.container_name,
                    event_type=event.event_type.value,
                    service=event.service_name)
    
    async def _periodic_persistence(self):
        """Periodically persist logs to storage."""
        try:
            while self.is_monitoring:
                await asyncio.sleep(self.config["flush_interval"])
                await self.persist_logs()
        
        except asyncio.CancelledError:
            logger.info("Periodic persistence cancelled")
        except Exception as e:
            logger.error("Periodic persistence failed", error=str(e))
    
    async def persist_logs(self):
        """Persist current logs to storage."""
        try:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            
            # Persist log entries
            if self.log_entries:
                log_file = self.storage_directory / f"container_logs_{timestamp}.jsonl"
                async with aiofiles.open(log_file, 'w') as f:
                    for entry in self.log_entries:
                        await f.write(json.dumps(entry.to_dict()) + "\n")
                
                logger.info("Container logs persisted", 
                           file=str(log_file),
                           entries=len(self.log_entries))
            
            # Persist events
            if self.events:
                events_file = self.storage_directory / f"container_events_{timestamp}.jsonl"
                async with aiofiles.open(events_file, 'w') as f:
                    for event in self.events:
                        await f.write(json.dumps(event.to_dict()) + "\n")
                
                logger.info("Container events persisted",
                           file=str(events_file),
                           events=len(self.events))
        
        except Exception as e:
            logger.error("Failed to persist logs", error=str(e))
    
    def add_log_filter(self, filter_func: Callable[[ContainerLogEntry], bool]):
        """Add a custom log filter."""
        self.filters.append(filter_func)
        logger.info("Log filter added")
    
    def add_event_filter(self, filter_func: Callable[[ContainerEvent], bool]):
        """Add a custom event filter."""
        self.event_filters.append(filter_func)
        logger.info("Event filter added")
    
    def get_logs(
        self,
        limit: int = 100,
        level: Optional[LogLevel] = None,
        service: Optional[str] = None,
        container: Optional[str] = None,
        since: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """Get aggregated logs with filtering."""
        
        filtered_logs = list(self.log_entries)
        
        # Apply filters
        if level:
            filtered_logs = [log for log in filtered_logs if log.log_level == level]
        
        if service:
            filtered_logs = [log for log in filtered_logs if log.service_name == service]
        
        if container:
            filtered_logs = [log for log in filtered_logs 
                           if container in log.container_name or container in log.container_id]
        
        if since:
            filtered_logs = [log for log in filtered_logs if log.timestamp >= since]
        
        # Sort by timestamp (most recent first) and limit
        filtered_logs.sort(key=lambda x: x.timestamp, reverse=True)
        return [log.to_dict() for log in filtered_logs[:limit]]
    
    def get_events(
        self,
        limit: int = 100,
        event_type: Optional[EventType] = None,
        service: Optional[str] = None,
        container: Optional[str] = None,
        since: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """Get aggregated events with filtering."""
        
        filtered_events = list(self.events)
        
        # Apply filters
        if event_type:
            filtered_events = [event for event in filtered_events if event.event_type == event_type]
        
        if service:
            filtered_events = [event for event in filtered_events if event.service_name == service]
        
        if container:
            filtered_events = [event for event in filtered_events 
                             if container in event.container_name or container in event.container_id]
        
        if since:
            filtered_events = [event for event in filtered_events if event.timestamp >= since]
        
        # Sort by timestamp (most recent first) and limit
        filtered_events.sort(key=lambda x: x.timestamp, reverse=True)
        return [event.to_dict() for event in filtered_events[:limit]]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get aggregation statistics."""
        return {
            "is_monitoring": self.is_monitoring,
            "monitored_containers": len(self.monitored_containers),
            "total_log_entries": len(self.log_entries),
            "total_events": len(self.events),
            "statistics": self.stats.copy(),
            "configuration": self.config.copy()
        }
    
    def clear_logs(self):
        """Clear all aggregated logs and events."""
        self.log_entries.clear()
        self.events.clear()
        
        # Reset statistics
        self.stats = {
            "total_log_entries": 0,
            "total_events": 0,
            "entries_by_level": defaultdict(int),
            "entries_by_service": defaultdict(int),
            "events_by_type": defaultdict(int),
            "last_activity": None
        }
        
        logger.info("All aggregated logs and events cleared")
    
    def update_configuration(self, config_updates: Dict[str, Any]):
        """Update aggregation configuration."""
        self.config.update(config_updates)
        logger.info("Log aggregation configuration updated", updates=config_updates)