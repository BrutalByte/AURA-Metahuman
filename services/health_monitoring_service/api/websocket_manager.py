"""
WebSocket manager for real-time health status updates.

Manages WebSocket connections and broadcasts health status changes
to connected clients in real-time.
"""

import asyncio
import json
import logging
import time
from typing import Dict, Set, Any
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manages WebSocket connections for real-time health updates."""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.connection_metadata: Dict[str, Dict[str, Any]] = {}
        self._lock = asyncio.Lock()
        self.logger = logging.getLogger(__name__)
    
    async def connect(self, websocket: WebSocket) -> str:
        """Accept a new WebSocket connection and return client ID."""
        await websocket.accept()
        
        # Generate unique client ID
        client_id = f"client_{int(time.time() * 1000)}_{id(websocket)}"
        
        async with self._lock:
            self.active_connections[client_id] = websocket
            self.connection_metadata[client_id] = {
                "connected_at": time.time(),
                "last_ping": time.time(),
                "subscriptions": set()
            }
        
        client_host = getattr(websocket.client, 'host', 'unknown') if websocket.client else 'unknown'
        self.logger.info(f"WebSocket client connected: {client_id} from {client_host}")
        
        # Send initial connection confirmation
        await self._send_to_client(client_id, {
            "type": "connection_established",
            "client_id": client_id,
            "timestamp": time.time()
        })
        
        return client_id
    
    def disconnect(self, client_id: str) -> None:
        """Disconnect a WebSocket client."""
        async def _disconnect():
            async with self._lock:
                if client_id in self.active_connections:
                    del self.active_connections[client_id]
                if client_id in self.connection_metadata:
                    del self.connection_metadata[client_id]
        
        asyncio.create_task(_disconnect())
        self.logger.info(f"WebSocket client disconnected: {client_id}")
    
    async def broadcast_health_update(self, service_name: str, health_status: Dict[str, Any]) -> None:
        """Broadcast health status update to all connected clients."""
        message = {
            "type": "health_update",
            "service_name": service_name,
            "status": health_status,
            "timestamp": time.time()
        }
        
        await self.broadcast(message)
    
    async def broadcast_recovery_update(self, service_name: str, recovery_progress: Dict[str, Any]) -> None:
        """Broadcast recovery progress update to all connected clients."""
        message = {
            "type": "recovery_update",
            "service_name": service_name,
            "progress": recovery_progress,
            "timestamp": time.time()
        }
        
        await self.broadcast(message)
    
    async def broadcast_system_alert(self, alert_type: str, message: str, severity: str = "info") -> None:
        """Broadcast system alert to all connected clients."""
        alert_message = {
            "type": "system_alert",
            "alert_type": alert_type,
            "message": message,
            "severity": severity,
            "timestamp": time.time()
        }
        
        await self.broadcast(alert_message)
    
    async def broadcast(self, message: Dict[str, Any]) -> None:
        """Broadcast message to all connected clients."""
        if not self.active_connections:
            return
        
        message_json = json.dumps(message)
        disconnected_clients = []
        
        async with self._lock:
            for client_id, websocket in list(self.active_connections.items()):
                try:
                    await websocket.send_text(message_json)
                except Exception as e:
                    self.logger.warning(f"Failed to send message to client {client_id}: {e}")
                    disconnected_clients.append(client_id)
        
        # Clean up disconnected clients
        for client_id in disconnected_clients:
            self.disconnect(client_id)
    
    async def send_to_client(self, client_id: str, message: Dict[str, Any]) -> bool:
        """Send message to a specific client."""
        return await self._send_to_client(client_id, message)
    
    async def _send_to_client(self, client_id: str, message: Dict[str, Any]) -> bool:
        """Internal method to send message to a specific client."""
        async with self._lock:
            websocket = self.active_connections.get(client_id)
            if not websocket:
                return False
            
            try:
                await websocket.send_json(message)
                return True
            except Exception as e:
                self.logger.warning(f"Failed to send message to client {client_id}: {e}")
                # Mark for disconnection
                self.disconnect(client_id)
                return False
    
    async def subscribe_client(self, client_id: str, service_name: str) -> bool:
        """Subscribe a client to updates for a specific service."""
        async with self._lock:
            if client_id not in self.connection_metadata:
                return False
            
            self.connection_metadata[client_id]["subscriptions"].add(service_name)
            
        self.logger.debug(f"Client {client_id} subscribed to service {service_name}")
        return True
    
    async def unsubscribe_client(self, client_id: str, service_name: str) -> bool:
        """Unsubscribe a client from updates for a specific service."""
        async with self._lock:
            if client_id not in self.connection_metadata:
                return False
            
            self.connection_metadata[client_id]["subscriptions"].discard(service_name)
            
        self.logger.debug(f"Client {client_id} unsubscribed from service {service_name}")
        return True
    
    async def get_subscribed_clients(self, service_name: str) -> Set[str]:
        """Get clients subscribed to a specific service."""
        subscribed_clients = set()
        
        async with self._lock:
            for client_id, metadata in self.connection_metadata.items():
                if service_name in metadata.get("subscriptions", set()):
                    subscribed_clients.add(client_id)
        
        return subscribed_clients
    
    async def broadcast_to_subscribers(self, service_name: str, message: Dict[str, Any]) -> None:
        """Broadcast message only to clients subscribed to a specific service."""
        subscribed_clients = await self.get_subscribed_clients(service_name)
        
        if not subscribed_clients:
            return
        
        message_json = json.dumps(message)
        disconnected_clients = []
        
        async with self._lock:
            for client_id in subscribed_clients:
                websocket = self.active_connections.get(client_id)
                if websocket:
                    try:
                        await websocket.send_text(message_json)
                    except Exception as e:
                        self.logger.warning(f"Failed to send message to subscriber {client_id}: {e}")
                        disconnected_clients.append(client_id)
        
        # Clean up disconnected clients
        for client_id in disconnected_clients:
            self.disconnect(client_id)
    
    async def ping_clients(self) -> None:
        """Send ping to all connected clients to keep connections alive."""
        ping_message = {
            "type": "ping",
            "timestamp": time.time()
        }
        
        await self.broadcast(ping_message)
        
        # Update last ping time
        current_time = time.time()
        async with self._lock:
            for client_id in self.connection_metadata:
                self.connection_metadata[client_id]["last_ping"] = current_time
    
    async def get_connection_stats(self) -> Dict[str, Any]:
        """Get statistics about WebSocket connections."""
        async with self._lock:
            total_connections = len(self.active_connections)
            
            # Calculate connection durations
            current_time = time.time()
            connection_durations = []
            total_subscriptions = 0
            
            for metadata in self.connection_metadata.values():
                duration = current_time - metadata["connected_at"]
                connection_durations.append(duration)
                total_subscriptions += len(metadata.get("subscriptions", set()))
            
            avg_duration = sum(connection_durations) / len(connection_durations) if connection_durations else 0
            
            return {
                "total_connections": total_connections,
                "total_subscriptions": total_subscriptions,
                "average_connection_duration": avg_duration,
                "longest_connection": max(connection_durations) if connection_durations else 0
            }
    
    async def cleanup_stale_connections(self, max_age_seconds: float = 3600) -> int:
        """Clean up connections that haven't been active recently."""
        current_time = time.time()
        stale_clients = []
        
        async with self._lock:
            for client_id, metadata in self.connection_metadata.items():
                last_ping = metadata.get("last_ping", metadata["connected_at"])
                if current_time - last_ping > max_age_seconds:
                    stale_clients.append(client_id)
        
        # Disconnect stale clients
        for client_id in stale_clients:
            self.disconnect(client_id)
            self.logger.info(f"Cleaned up stale WebSocket connection: {client_id}")
        
        return len(stale_clients)