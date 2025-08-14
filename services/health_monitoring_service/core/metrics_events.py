"""
Event system for metrics operations using Observer pattern.

This module provides an event-driven architecture for metrics operations,
allowing loose coupling between components.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import List, Any, Dict

from .metrics_models import MetricEntry


class MetricsEventType(Enum):
    """Types of metrics events."""
    ENTRY_ADDED = "entry_added"
    BUFFER_FLUSHED = "buffer_flushed"
    STORAGE_ERROR = "storage_error"
    BACKPRESSURE_TRIGGERED = "backpressure_triggered"
    RETENTION_CLEANUP = "retention_cleanup"


@dataclass
class MetricsEvent:
    """Base class for metrics events."""
    event_type: MetricsEventType
    timestamp: datetime
    source: str
    data: Dict[str, Any]


class MetricsEventObserver(ABC):
    """Abstract base class for metrics event observers."""
    
    @abstractmethod
    async def handle_event(self, event: MetricsEvent) -> None:
        """Handle a metrics event."""
        pass


class MetricsEventPublisher:
    """Publisher for metrics events."""
    
    def __init__(self):
        self._observers: List[MetricsEventObserver] = []
    
    def subscribe(self, observer: MetricsEventObserver) -> None:
        """Subscribe an observer to events."""
        if observer not in self._observers:
            self._observers.append(observer)
    
    def unsubscribe(self, observer: MetricsEventObserver) -> None:
        """Unsubscribe an observer from events."""
        if observer in self._observers:
            self._observers.remove(observer)
    
    async def publish(self, event: MetricsEvent) -> None:
        """Publish an event to all observers."""
        for observer in self._observers:
            try:
                await observer.handle_event(event)
            except Exception as e:
                # Log error but don't stop other observers
                print(f"Error in observer {observer}: {e}")


class MetricsLogger(MetricsEventObserver):
    """Observer that logs metrics events."""
    
    async def handle_event(self, event: MetricsEvent) -> None:
        """Log the metrics event."""
        print(f"[{event.timestamp}] {event.event_type.value} from {event.source}: {event.data}")


class MetricsAlerter(MetricsEventObserver):
    """Observer that sends alerts for critical events."""
    
    async def handle_event(self, event: MetricsEvent) -> None:
        """Send alerts for critical events."""
        if event.event_type in [MetricsEventType.STORAGE_ERROR, MetricsEventType.BACKPRESSURE_TRIGGERED]:
            # Send alert (implementation would depend on alerting system)
            print(f"ALERT: {event.event_type.value} - {event.data}")