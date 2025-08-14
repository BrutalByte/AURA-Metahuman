"""Connection pooling and resilience management for MCP connections."""

import asyncio
import time
from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import structlog
import random

from .mcp_session import MCPSessionManager, MCPSessionConfig, MCPSessionState
from .mcp_client import MCPConnectionState

logger = structlog.get_logger(__name__)


class ConnectionStatus(Enum):
    """Connection status in the pool."""
    AVAILABLE = "available"
    IN_USE = "in_use"
    UNHEALTHY = "unhealthy"
    RECONNECTING = "reconnecting"
    FAILED = "failed"


@dataclass
class ConnectionMetrics:
    """Metrics for a connection."""
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_used: Optional[datetime] = None
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    reconnection_count: int = 0
    average_response_time: float = 0.0
    last_error: Optional[str] = None
    uptime_seconds: float = 0.0
    
    def update_request_success(self, response_time: float):
        """Update metrics for successful request."""
        self.total_requests += 1
        self.successful_requests += 1
        self.last_used = datetime.utcnow()
        
        # Update average response time
        if self.average_response_time == 0:
            self.average_response_time = response_time
        else:
            # Exponential moving average
            alpha = 0.1
            self.average_response_time = (alpha * response_time + 
                                       (1 - alpha) * self.average_response_time)
    
    def update_request_failure(self, error: str):
        """Update metrics for failed request."""
        self.total_requests += 1
        self.failed_requests += 1
        self.last_used = datetime.utcnow()
        self.last_error = error
    
    def get_success_rate(self) -> float:
        """Get success rate percentage."""
        if self.total_requests == 0:
            return 100.0
        return (self.successful_requests / self.total_requests) * 100.0
@da
taclass
class PooledConnection:
    """A pooled MCP connection."""
    id: str
    session: MCPSessionManager
    config: MCPSessionConfig
    status: ConnectionStatus = ConnectionStatus.AVAILABLE
    metrics: ConnectionMetrics = field(default_factory=ConnectionMetrics)
    health_check_task: Optional[asyncio.Task] = None
    last_health_check: Optional[datetime] = None
    consecutive_failures: int = 0
    
    def __post_init__(self):
        """Initialize connection after creation."""
        self.metrics.created_at = datetime.utcnow()
    
    async def start_health_monitoring(self, interval: float = 30.0):
        """Start health check monitoring for this connection."""
        if self.health_check_task:
            return
        
        self.health_check_task = asyncio.create_task(
            self._health_check_loop(interval)
        )
    
    async def stop_health_monitoring(self):
        """Stop health check monitoring."""
        if self.health_check_task:
            self.health_check_task.cancel()
            try:
                await self.health_check_task
            except asyncio.CancelledError:
                pass
            self.health_check_task = None
    
    async def _health_check_loop(self, interval: float):
        """Health check loop for the connection."""
        try:
            while True:
                await asyncio.sleep(interval)
                await self._perform_health_check()
        except asyncio.CancelledError:
            logger.debug("Health check loop cancelled", connection_id=self.id)
        except Exception as e:
            logger.error("Health check loop failed", 
                        connection_id=self.id, error=str(e))
    
    async def _perform_health_check(self):
        """Perform health check on the connection."""
        try:
            if not self.session.is_active():
                self.status = ConnectionStatus.UNHEALTHY
                self.consecutive_failures += 1
                return
            
            # Perform ping test
            health = await self.session.health_check()
            
            if health.get("session_active", False) and health.get("ping_successful", False):
                if self.status == ConnectionStatus.UNHEALTHY:
                    logger.info("Connection recovered", connection_id=self.id)
                
                self.status = ConnectionStatus.AVAILABLE
                self.consecutive_failures = 0
                self.last_health_check = datetime.utcnow()
            else:
                self.status = ConnectionStatus.UNHEALTHY
                self.consecutive_failures += 1
                self.metrics.last_error = health.get("ping_error", "Health check failed")
                
                logger.warning("Connection health check failed", 
                             connection_id=self.id,
                             consecutive_failures=self.consecutive_failures)
        
        except Exception as e:
            self.status = ConnectionStatus.UNHEALTHY
            self.consecutive_failures += 1
            self.metrics.last_error = str(e)
            
            logger.error("Health check error", 
                        connection_id=self.id, error=str(e))
    
    def is_healthy(self) -> bool:
        """Check if connection is healthy."""
        return (self.status in [ConnectionStatus.AVAILABLE, ConnectionStatus.IN_USE] and
                self.session.is_active())
    
    def is_available(self) -> bool:
        """Check if connection is available for use."""
        return self.status == ConnectionStatus.AVAILABLE and self.is_healthy()
    
    def mark_in_use(self):
        """Mark connection as in use."""
        self.status = ConnectionStatus.IN_USE
        self.metrics.last_used = datetime.utcnow()
    
    def mark_available(self):
        """Mark connection as available."""
        if self.is_healthy():
            self.status = ConnectionStatus.AVAILABLE
    
    def get_age_seconds(self) -> float:
        """Get connection age in seconds."""
        return (datetime.utcnow() - self.metrics.created_at).total_seconds()


class ConnectionLoadBalancer:
    """Load balancer for selecting connections from the pool."""
    
    def __init__(self, strategy: str = "round_robin"):
        self.strategy = strategy
        self.round_robin_index = 0
    
    def select_connection(self, connections: List[PooledConnection]) -> Optional[PooledConnection]:
        """Select a connection based on the load balancing strategy."""
        available_connections = [c for c in connections if c.is_available()]
        
        if not available_connections:
            return None
        
        if self.strategy == "round_robin":
            return self._round_robin_select(available_connections)
        elif self.strategy == "least_connections":
            return self._least_connections_select(available_connections)
        elif self.strategy == "fastest_response":
            return self._fastest_response_select(available_connections)
        elif self.strategy == "random":
            return self._random_select(available_connections)
        else:
            return available_connections[0]  # Default to first available
    
    def _round_robin_select(self, connections: List[PooledConnection]) -> PooledConnection:
        """Round-robin selection."""
        connection = connections[self.round_robin_index % len(connections)]
        self.round_robin_index += 1
        return connection
    
    def _least_connections_select(self, connections: List[PooledConnection]) -> PooledConnection:
        """Select connection with least active requests."""
        return min(connections, key=lambda c: c.metrics.total_requests)
    
    def _fastest_response_select(self, connections: List[PooledConnection]) -> PooledConnection:
        """Select connection with fastest average response time."""
        return min(connections, key=lambda c: c.metrics.average_response_time or float('inf'))
    
    def _random_select(self, connections: List[PooledConnection]) -> PooledConnection:
        """Random selection."""
        return random.choice(connections)
class MC
PConnectionPool:
    """Connection pool manager for MCP connections with resilience and load balancing."""
    
    def __init__(
        self,
        config: MCPSessionConfig,
        min_connections: int = 2,
        max_connections: int = 10,
        load_balancing_strategy: str = "round_robin"
    ):
        self.config = config
        self.min_connections = min_connections
        self.max_connections = max_connections
        
        # Connection management
        self.connections: Dict[str, PooledConnection] = {}
        self.connection_lock = asyncio.Lock()
        self.load_balancer = ConnectionLoadBalancer(load_balancing_strategy)
        
        # Pool state
        self.is_initialized = False
        self.is_shutting_down = False
        
        # Resilience settings
        self.health_check_interval = 30.0  # seconds
        self.max_consecutive_failures = 3
        self.reconnection_delay = 5.0  # seconds
        self.max_reconnection_delay = 300.0  # 5 minutes
        self.reconnection_backoff_factor = 2.0
        
        # Monitoring
        self.pool_metrics = {
            "total_connections_created": 0,
            "total_connections_destroyed": 0,
            "total_requests": 0,
            "total_failures": 0,
            "pool_created_at": datetime.utcnow()
        }
        
        # Background tasks
        self.maintenance_task: Optional[asyncio.Task] = None
        self.maintenance_interval = 60.0  # seconds
        
        # Event callbacks
        self.connection_callbacks: List[Callable[[str, str], None]] = []  # (connection_id, event)
        self.pool_callbacks: List[Callable[[Dict[str, Any]], None]] = []  # (pool_status)
    
    async def initialize(self) -> bool:
        """Initialize the connection pool."""
        if self.is_initialized:
            logger.warning("Connection pool already initialized")
            return True
        
        logger.info("Initializing MCP connection pool",
                   min_connections=self.min_connections,
                   max_connections=self.max_connections)
        
        try:
            # Create minimum number of connections
            for i in range(self.min_connections):
                connection = await self._create_connection()
                if connection:
                    self.connections[connection.id] = connection
                    await connection.start_health_monitoring(self.health_check_interval)
                else:
                    logger.error("Failed to create initial connection", index=i)
            
            if len(self.connections) == 0:
                logger.error("Failed to create any initial connections")
                return False
            
            # Start maintenance task
            self.maintenance_task = asyncio.create_task(self._maintenance_loop())
            
            self.is_initialized = True
            
            logger.info("Connection pool initialized successfully",
                       connections_created=len(self.connections))
            
            await self._notify_pool_callbacks()
            
            return True
        
        except Exception as e:
            logger.error("Failed to initialize connection pool", error=str(e))
            return False
    
    async def shutdown(self):
        """Shutdown the connection pool."""
        if not self.is_initialized:
            return
        
        logger.info("Shutting down MCP connection pool")
        
        self.is_shutting_down = True
        
        # Stop maintenance task
        if self.maintenance_task:
            self.maintenance_task.cancel()
            try:
                await self.maintenance_task
            except asyncio.CancelledError:
                pass
        
        # Close all connections
        async with self.connection_lock:
            for connection in list(self.connections.values()):
                await self._destroy_connection(connection)
            
            self.connections.clear()
        
        self.is_initialized = False
        
        logger.info("Connection pool shutdown complete")
    
    async def get_connection(self, timeout: float = 10.0) -> Optional[PooledConnection]:
        """Get a connection from the pool."""
        if not self.is_initialized or self.is_shutting_down:
            return None
        
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            async with self.connection_lock:
                # Try to get an available connection
                available_connections = [c for c in self.connections.values() if c.is_available()]
                
                if available_connections:
                    connection = self.load_balancer.select_connection(available_connections)
                    if connection:
                        connection.mark_in_use()
                        return connection
                
                # If no available connections and we can create more
                if len(self.connections) < self.max_connections:
                    connection = await self._create_connection()
                    if connection:
                        self.connections[connection.id] = connection
                        await connection.start_health_monitoring(self.health_check_interval)
                        connection.mark_in_use()
                        return connection
            
            # Wait a bit before retrying
            await asyncio.sleep(0.1)
        
        logger.warning("Failed to get connection from pool within timeout", timeout=timeout)
        return None
    
    async def return_connection(self, connection: PooledConnection):
        """Return a connection to the pool."""
        if connection.id not in self.connections:
            logger.warning("Attempting to return unknown connection", connection_id=connection.id)
            return
        
        connection.mark_available()
        
        # Update pool metrics
        self.pool_metrics["total_requests"] += 1
    
    async def _create_connection(self) -> Optional[PooledConnection]:
        """Create a new pooled connection."""
        try:
            connection_id = f"mcp_conn_{int(time.time() * 1000)}_{len(self.connections)}"
            
            # Create session manager
            session = MCPSessionManager(self.config)
            
            # Add session event handlers
            session.add_state_change_handler(
                lambda state: self._on_connection_state_change(connection_id, state)
            )
            session.add_error_handler(
                lambda error: self._on_connection_error(connection_id, error)
            )
            
            # Start session
            if not await session.start_session():
                logger.error("Failed to start session for new connection", connection_id=connection_id)
                return None
            
            # Create pooled connection
            connection = PooledConnection(
                id=connection_id,
                session=session,
                config=self.config
            )
            
            self.pool_metrics["total_connections_created"] += 1
            
            logger.debug("Created new pooled connection", connection_id=connection_id)
            
            await self._notify_connection_callbacks(connection_id, "created")
            
            return connection
        
        except Exception as e:
            logger.error("Failed to create pooled connection", error=str(e))
            return None
    
    async def _destroy_connection(self, connection: PooledConnection):
        """Destroy a pooled connection."""
        try:
            logger.debug("Destroying pooled connection", connection_id=connection.id)
            
            # Stop health monitoring
            await connection.stop_health_monitoring()
            
            # Stop session
            await connection.session.stop_session()
            
            # Remove from pool
            if connection.id in self.connections:
                del self.connections[connection.id]
            
            self.pool_metrics["total_connections_destroyed"] += 1
            
            await self._notify_connection_callbacks(connection.id, "destroyed")
        
        except Exception as e:
            logger.error("Error destroying connection", 
                        connection_id=connection.id, error=str(e))
    
    async def _maintenance_loop(self):
        """Background maintenance loop for the pool."""
        try:
            while not self.is_shutting_down:
                try:
                    await self._perform_maintenance()
                    await asyncio.sleep(self.maintenance_interval)
                
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error("Error in maintenance loop", error=str(e))
                    await asyncio.sleep(self.maintenance_interval)
        
        except asyncio.CancelledError:
            logger.debug("Maintenance loop cancelled")
        except Exception as e:
            logger.error("Maintenance loop failed", error=str(e))
    
    async def _perform_maintenance(self):
        """Perform pool maintenance tasks."""
        async with self.connection_lock:
            # Remove failed connections
            failed_connections = [
                c for c in self.connections.values()
                if c.status == ConnectionStatus.FAILED or
                c.consecutive_failures >= self.max_consecutive_failures
            ]
            
            for connection in failed_connections:
                logger.info("Removing failed connection", 
                           connection_id=connection.id,
                           consecutive_failures=connection.consecutive_failures)
                await self._destroy_connection(connection)
            
            # Ensure minimum connections
            current_healthy = len([c for c in self.connections.values() if c.is_healthy()])
            
            if current_healthy < self.min_connections:
                needed = self.min_connections - current_healthy
                logger.info("Creating connections to maintain minimum", 
                           current=current_healthy, needed=needed)
                
                for _ in range(needed):
                    if len(self.connections) < self.max_connections:
                        connection = await self._create_connection()
                        if connection:
                            self.connections[connection.id] = connection
                            await connection.start_health_monitoring(self.health_check_interval)
            
            # Update pool metrics
            await self._update_pool_metrics()
            
            # Notify callbacks
            await self._notify_pool_callbacks()
    
    async def _update_pool_metrics(self):
        """Update pool-level metrics."""
        total_requests = sum(c.metrics.total_requests for c in self.connections.values())
        total_failures = sum(c.metrics.failed_requests for c in self.connections.values())
        
        self.pool_metrics.update({
            "total_requests": total_requests,
            "total_failures": total_failures,
            "active_connections": len(self.connections),
            "healthy_connections": len([c for c in self.connections.values() if c.is_healthy()]),
            "available_connections": len([c for c in self.connections.values() if c.is_available()]),
            "average_response_time": self._calculate_average_response_time(),
            "success_rate": ((total_requests - total_failures) / total_requests * 100) if total_requests > 0 else 100.0
        })
    
    def _calculate_average_response_time(self) -> float:
        """Calculate average response time across all connections."""
        response_times = [c.metrics.average_response_time for c in self.connections.values() 
                         if c.metrics.average_response_time > 0]
        
        if not response_times:
            return 0.0
        
        return sum(response_times) / len(response_times)    
async def _on_connection_state_change(self, connection_id: str, state: MCPSessionState):
        """Handle connection state changes."""
        if connection_id not in self.connections:
            return
        
        connection = self.connections[connection_id]
        
        logger.debug("Connection state changed", 
                    connection_id=connection_id, state=state.value)
        
        if state == MCPSessionState.FAILED:
            connection.status = ConnectionStatus.FAILED
            connection.consecutive_failures += 1
        elif state == MCPSessionState.ACTIVE:
            if connection.status in [ConnectionStatus.RECONNECTING, ConnectionStatus.UNHEALTHY]:
                connection.status = ConnectionStatus.AVAILABLE
                connection.consecutive_failures = 0
                logger.info("Connection recovered", connection_id=connection_id)
        elif state == MCPSessionState.RECONNECTING:
            connection.status = ConnectionStatus.RECONNECTING
            connection.metrics.reconnection_count += 1
        
        await self._notify_connection_callbacks(connection_id, f"state_change_{state.value}")
    
    async def _on_connection_error(self, connection_id: str, error: Exception):
        """Handle connection errors."""
        if connection_id not in self.connections:
            return
        
        connection = self.connections[connection_id]
        connection.metrics.update_request_failure(str(error))
        
        logger.warning("Connection error", 
                      connection_id=connection_id, error=str(error))
        
        await self._notify_connection_callbacks(connection_id, f"error_{type(error).__name__}")
    
    async def _notify_connection_callbacks(self, connection_id: str, event: str):
        """Notify connection event callbacks."""
        for callback in self.connection_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(connection_id, event)
                else:
                    callback(connection_id, event)
            except Exception as e:
                logger.error("Error in connection callback", error=str(e))
    
    async def _notify_pool_callbacks(self):
        """Notify pool status callbacks."""
        status = await self.get_pool_status()
        
        for callback in self.pool_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(status)
                else:
                    callback(status)
            except Exception as e:
                logger.error("Error in pool callback", error=str(e))
    
    def add_connection_callback(self, callback: Callable[[str, str], None]):
        """Add connection event callback."""
        self.connection_callbacks.append(callback)
    
    def add_pool_callback(self, callback: Callable[[Dict[str, Any]], None]):
        """Add pool status callback."""
        self.pool_callbacks.append(callback)
    
    async def get_pool_status(self) -> Dict[str, Any]:
        """Get comprehensive pool status."""
        await self._update_pool_metrics()
        
        connections_status = {}
        for conn_id, connection in self.connections.items():
            connections_status[conn_id] = {
                "status": connection.status.value,
                "is_healthy": connection.is_healthy(),
                "is_available": connection.is_available(),
                "age_seconds": connection.get_age_seconds(),
                "total_requests": connection.metrics.total_requests,
                "success_rate": connection.metrics.get_success_rate(),
                "average_response_time": connection.metrics.average_response_time,
                "consecutive_failures": connection.consecutive_failures,
                "last_error": connection.metrics.last_error,
                "reconnection_count": connection.metrics.reconnection_count
            }
        
        return {
            "initialized": self.is_initialized,
            "shutting_down": self.is_shutting_down,
            "pool_metrics": self.pool_metrics,
            "connections": connections_status,
            "load_balancing_strategy": self.load_balancer.strategy,
            "config": {
                "min_connections": self.min_connections,
                "max_connections": self.max_connections,
                "health_check_interval": self.health_check_interval,
                "max_consecutive_failures": self.max_consecutive_failures
            }
        }
    
    async def get_connection_by_id(self, connection_id: str) -> Optional[PooledConnection]:
        """Get a specific connection by ID."""
        return self.connections.get(connection_id)
    
    async def force_reconnect_connection(self, connection_id: str) -> bool:
        """Force reconnection of a specific connection."""
        if connection_id not in self.connections:
            return False
        
        connection = self.connections[connection_id]
        
        try:
            logger.info("Forcing reconnection", connection_id=connection_id)
            
            connection.status = ConnectionStatus.RECONNECTING
            
            # Stop and restart session
            await connection.session.stop_session()
            
            if await connection.session.start_session():
                connection.status = ConnectionStatus.AVAILABLE
                connection.consecutive_failures = 0
                connection.metrics.reconnection_count += 1
                
                logger.info("Forced reconnection successful", connection_id=connection_id)
                return True
            else:
                connection.status = ConnectionStatus.FAILED
                logger.error("Forced reconnection failed", connection_id=connection_id)
                return False
        
        except Exception as e:
            connection.status = ConnectionStatus.FAILED
            connection.metrics.update_request_failure(str(e))
            logger.error("Error during forced reconnection", 
                        connection_id=connection_id, error=str(e))
            return False
    
    async def scale_pool(self, target_size: int) -> bool:
        """Scale the pool to target size."""
        if target_size < self.min_connections:
            target_size = self.min_connections
        elif target_size > self.max_connections:
            target_size = self.max_connections
        
        current_size = len(self.connections)
        
        if target_size == current_size:
            return True
        
        logger.info("Scaling connection pool", 
                   current=current_size, target=target_size)
        
        async with self.connection_lock:
            if target_size > current_size:
                # Scale up
                for _ in range(target_size - current_size):
                    connection = await self._create_connection()
                    if connection:
                        self.connections[connection.id] = connection
                        await connection.start_health_monitoring(self.health_check_interval)
                    else:
                        logger.error("Failed to create connection during scale up")
                        return False
            
            else:
                # Scale down
                connections_to_remove = list(self.connections.values())[target_size:]
                
                for connection in connections_to_remove:
                    if connection.status != ConnectionStatus.IN_USE:
                        await self._destroy_connection(connection)
        
        logger.info("Pool scaling completed", 
                   new_size=len(self.connections))
        
        return True
    
    async def health_check_all_connections(self) -> Dict[str, bool]:
        """Perform health check on all connections."""
        results = {}
        
        for conn_id, connection in self.connections.items():
            try:
                await connection._perform_health_check()
                results[conn_id] = connection.is_healthy()
            except Exception as e:
                logger.error("Health check failed", 
                           connection_id=conn_id, error=str(e))
                results[conn_id] = False
        
        return results
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get detailed pool statistics."""
        return {
            "pool_uptime_seconds": (datetime.utcnow() - self.pool_metrics["pool_created_at"]).total_seconds(),
            "total_connections_created": self.pool_metrics["total_connections_created"],
            "total_connections_destroyed": self.pool_metrics["total_connections_destroyed"],
            "current_connections": len(self.connections),
            "healthy_connections": len([c for c in self.connections.values() if c.is_healthy()]),
            "available_connections": len([c for c in self.connections.values() if c.is_available()]),
            "in_use_connections": len([c for c in self.connections.values() if c.status == ConnectionStatus.IN_USE]),
            "failed_connections": len([c for c in self.connections.values() if c.status == ConnectionStatus.FAILED]),
            "total_requests": self.pool_metrics.get("total_requests", 0),
            "total_failures": self.pool_metrics.get("total_failures", 0),
            "success_rate": self.pool_metrics.get("success_rate", 100.0),
            "average_response_time": self.pool_metrics.get("average_response_time", 0.0),
            "load_balancing_strategy": self.load_balancer.strategy
        }