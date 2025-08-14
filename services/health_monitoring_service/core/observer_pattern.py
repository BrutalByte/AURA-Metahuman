# Observer Pattern for Health Status Updates

from abc import ABC, abstractmethod
from typing import List, Dict, Any
import logging

logger = logging.getLogger(__name__)

class HealthStatusObserver(ABC):
    """Abstract observer for health status changes."""
    
    @abstractmethod
    async def on_status_change(self, service_name: str, old_status: str, new_status: str, details: Dict[str, Any]) -> None:
        """Handle health status change notification."""
        pass

class WebSocketObserver(HealthStatusObserver):
    """Observer that broadcasts status changes via WebSocket."""
    
    def __init__(self, websocket_manager):
        self.websocket_manager = websocket_manager
    
    async def on_status_change(self, service_name: str, old_status: str, new_status: str, details: Dict[str, Any]) -> None:
        """Broadcast status change to WebSocket clients."""
        try:
            await self.websocket_manager.broadcast_health_update(service_name, {
                "old_status": old_status,
                "new_status": new_status,
                "timestamp": details.get("timestamp"),
                "details": details
            })
        except Exception as e:
            logger.error(f"Error broadcasting status change: {e}")

class MetricsObserver(HealthStatusObserver):
    """Observer that collects metrics from status changes."""
    
    def __init__(self, metrics_collector):
        self.metrics_collector = metrics_collector
    
    async def on_status_change(self, service_name: str, old_status: str, new_status: str, details: Dict[str, Any]) -> None:
        """Collect metrics from status changes."""
        try:
            metrics = {
                "status_change": {
                    "from": old_status,
                    "to": new_status,
                    "timestamp": details.get("timestamp"),
                    "response_time": details.get("response_time")
                }
            }
            await self.metrics_collector.collect_metrics(service_name, metrics)
        except Exception as e:
            logger.error(f"Error collecting status change metrics: {e}")

class HealthStatusSubject:
    """Subject that notifies observers of health status changes."""
    
    def __init__(self):
        self._observers: List[HealthStatusObserver] = []
    
    def attach(self, observer: HealthStatusObserver) -> None:
        """Attach an observer."""
        self._observers.append(observer)
    
    def detach(self, observer: HealthStatusObserver) -> None:
        """Detach an observer."""
        if observer in self._observers:
            self._observers.remove(observer)
    
    async def notify(self, service_name: str, old_status: str, new_status: str, details: Dict[str, Any]) -> None:
        """Notify all observers of status change."""
        for observer in self._observers:
            try:
                await observer.on_status_change(service_name, old_status, new_status, details)
            except Exception as e:
                logger.error(f"Error notifying observer {type(observer).__name__}: {e}")

# Integration example for HealthMonitorService
class EnhancedHealthMonitorService(HealthStatusSubject):
    """Health monitor with observer pattern integration."""
    
    def __init__(self, config_manager, recovery_engine, metrics_collector, websocket_manager):
        super().__init__()
        # ... existing initialization ...
        
        # Attach observers
        if websocket_manager:
            self.attach(WebSocketObserver(websocket_manager))
        if metrics_collector:
            self.attach(MetricsObserver(metrics_collector))
    
    async def _update_service_status(self, service_name: str, old_status: str, new_status: str, details: Dict[str, Any]):
        """Update service status and notify observers."""
        # Update internal status
        # ... existing status update logic ...
        
        # Notify observers if status changed
        if old_status != new_status:
            await self.notify(service_name, old_status, new_status, details)