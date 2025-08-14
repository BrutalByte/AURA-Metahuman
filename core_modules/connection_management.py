"""
AURA Connection Management System
Provides connection pooling, health monitoring, and automatic reconnection for all service communications
"""

import asyncio
import time
import threading
from typing import Dict, Any, Optional, List, Union, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from abc import ABC, abstractmethod

from .structured_logging import get_structured_logger


class ConnectionType(Enum):
    HTTP = "http"
    GRPC = "grpc"
    DATABASE = "database"
    WEBSOCKET = "websocket"
    CUSTOM = "custom"


class ConnectionStatus(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    DISCONNECTED = "disconnected"


@dataclass
class ConnectionConfig:
    """Configuration for connection pools"""
    min_connections: int = 2
    max_connections: int = 20
    max_idle_connections: int = 10
    connection_timeout: float = 30.0
    idle_timeout: float = 300.0
    health_check_interval: float = 60.0
    max_retries: int = 3
    retry_delay: float = 1.0
    enable_health_checks: bool = True


@dataclass
class ConnectionStats:
    """Connection statistics"""
    total_connections: int = 0
    active_connections: int = 0
    idle_connections: int = 0
    total_uses: int = 0
    total_errors: int = 0
    average_response_time: float = 0.0
    last_health_check: Optional[datetime] = None
    status: ConnectionStatus = ConnectionStatus.HEALTHY


class Connection(ABC):
    """Abstract base class for connections"""
    
    def __init__(self, connection_id: str, target: str, config: ConnectionConfig):
        self.connection_id = connection_id
        self.target = target
        self.config = config
        self.created_at = datetime.now()
        self.last_used = datetime.now()
        self.use_count = 0
        self.error_count = 0
        self.status = ConnectionStatus.HEALTHY
        self.logger = get_structured_logger("connection", "connection_management")
    
    @abstractmethod
    async def connect(self) -> bool:
        """Establish connection"""
        pass
    
    @abstractmethod
    async def disconnect(self) -> bool:
        """Close connection"""
        pass
    
    @abstractmethod
    async def is_healthy(self) -> bool:
        """Check if connection is healthy"""
        pass
    
    @abstractmethod
    async def execute(self, operation: Any) -> Any:
        """Execute operation using this connection"""
        pass
    
    def mark_used(self):
        """Mark connection as used"""
        self.last_used = datetime.now()
        self.use_count += 1
    
    def mark_error(self):
        """Mark connection as having an error"""
        self.error_count += 1
        if self.error_count > 3:
            self.status = ConnectionStatus.UNHEALTHY
    
    def is_idle(self) -> bool:
        """Check if connection is idle"""
        idle_time = datetime.now() - self.last_used
        return idle_time.total_seconds() > self.config.idle_timeout


class HTTPConnection(Connection):
    """HTTP connection implementation"""
    
    def __init__(self, connection_id: str, target: str, config: ConnectionConfig):
        super().__init__(connection_id, target, config)
        self.session = None
    
    async def connect(self) -> bool:
        """Establish HTTP connection"""
        try:
            import httpx
            self.session = httpx.AsyncClient(
                timeout=self.config.connection_timeout,
                limits=httpx.Limits(max_connections=1)
            )
            self.status = ConnectionStatus.HEALTHY
            return True
        except Exception as e:
            self.logger.error("HTTP connection failed", 
                            connection_id=self.connection_id,
                            target=self.target,
                            error=str(e))
            self.status = ConnectionStatus.UNHEALTHY
            return False
    
    async def disconnect(self) -> bool:
        """Close HTTP connection"""
        try:
            if self.session:
                await self.session.aclose()
                self.session = None
            self.status = ConnectionStatus.DISCONNECTED
            return True
        except Exception as e:
            self.logger.error("HTTP disconnect failed", 
                            connection_id=self.connection_id,
                            error=str(e))
            return False
    
    async def is_healthy(self) -> bool:
        """Check HTTP connection health"""
        if not self.session or self.status == ConnectionStatus.UNHEALTHY:
            return False
        
        try:
            # Simple health check - could be customized per service
            response = await self.session.get(f"{self.target}/health", timeout=5.0)
            return response.status_code == 200
        except Exception:
            return False
    
    async def execute(self, operation: Dict[str, Any]) -> Any:
        """Execute HTTP operation"""
        if not self.session:
            await self.connect()
        
        try:
            method = operation.get("method", "GET").upper()
            url = f"{self.target}{operation.get('path', '/')}"
            
            start_time = time.time()
            
            if method == "GET":
                response = await self.session.get(url, params=operation.get("params"))
            elif method == "POST":
                response = await self.session.post(url, json=operation.get("data"))
            elif method == "PUT":
                response = await self.session.put(url, json=operation.get("data"))
            elif method == "DELETE":
                response = await self.session.delete(url)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            
            response_time = time.time() - start_time
            self.mark_used()
            
            return {
                "status_code": response.status_code,
                "data": response.json() if response.headers.get("content-type", "").startswith("application/json") else response.text,
                "response_time": response_time
            }
            
        except Exception as e:
            self.mark_error()
            self.logger.error("HTTP operation failed", 
                            connection_id=self.connection_id,
                            operation=operation,
                            error=str(e))
            raise


class GRPCConnection(Connection):
    """gRPC connection implementation"""
    
    def __init__(self, connection_id: str, target: str, config: ConnectionConfig):
        super().__init__(connection_id, target, config)
        self.channel = None
    
    async def connect(self) -> bool:
        """Establish gRPC connection"""
        try:
            import grpc
            self.channel = grpc.aio.insecure_channel(
                self.target,
                options=[
                    ('grpc.keepalive_time_ms', 30000),
                    ('grpc.keepalive_timeout_ms', 5000),
                    ('grpc.keepalive_permit_without_calls', True),
                    ('grpc.http2.max_pings_without_data', 0),
                    ('grpc.http2.min_time_between_pings_ms', 10000),
                    ('grpc.http2.min_ping_interval_without_data_ms', 300000)
                ]
            )
            self.status = ConnectionStatus.HEALTHY
            return True
        except Exception as e:
            self.logger.error("gRPC connection failed", 
                            connection_id=self.connection_id,
                            target=self.target,
                            error=str(e))
            self.status = ConnectionStatus.UNHEALTHY
            return False
    
    async def disconnect(self) -> bool:
        """Close gRPC connection"""
        try:
            if self.channel:
                await self.channel.close()
                self.channel = None
            self.status = ConnectionStatus.DISCONNECTED
            return True
        except Exception as e:
            self.logger.error("gRPC disconnect failed", 
                            connection_id=self.connection_id,
                            error=str(e))
            return False
    
    async def is_healthy(self) -> bool:
        """Check gRPC connection health"""
        if not self.channel or self.status == ConnectionStatus.UNHEALTHY:
            return False
        
        try:
            import grpc
            # Check channel connectivity
            state = self.channel.get_state(try_to_connect=False)
            return state == grpc.ChannelConnectivity.READY
        except Exception:
            return False
    
    async def execute(self, operation: Dict[str, Any]) -> Any:
        """Execute gRPC operation"""
        if not self.channel:
            await self.connect()
        
        try:
            # This would be implemented based on specific gRPC service needs
            # For now, we'll return a placeholder
            start_time = time.time()
            
            # Placeholder for actual gRPC call
            await asyncio.sleep(0.01)  # Simulate operation
            
            response_time = time.time() - start_time
            self.mark_used()
            
            return {
                "success": True,
                "response_time": response_time
            }
            
        except Exception as e:
            self.mark_error()
            self.logger.error("gRPC operation failed", 
                            connection_id=self.connection_id,
                            operation=operation,
                            error=str(e))
            raise


class ConnectionPool:
    """Connection pool for managing multiple connections"""
    
    def __init__(self, pool_id: str, target: str, connection_type: ConnectionType, config: ConnectionConfig):
        self.pool_id = pool_id
        self.target = target
        self.connection_type = connection_type
        self.config = config
        self.connections: List[Connection] = []
        self.stats = ConnectionStats()
        self.logger = get_structured_logger("connection_pool", "connection_management")
        self._lock = asyncio.Lock()
        self._health_check_task: Optional[asyncio.Task] = None
        
        # Start health check task
        if config.enable_health_checks:
            self._health_check_task = asyncio.create_task(self._health_check_loop())
    
    async def initialize(self):
        """Initialize the connection pool"""
        async with self._lock:
            # Create minimum connections
            for i in range(self.config.min_connections):
                connection = await self._create_connection(f"{self.pool_id}_{i}")
                if connection:
                    self.connections.append(connection)
            
            self.stats.total_connections = len(self.connections)
            self.logger.info("Connection pool initialized", 
                           pool_id=self.pool_id,
                           total_connections=self.stats.total_connections)
    
    async def _create_connection(self, connection_id: str) -> Optional[Connection]:
        """Create a new connection"""
        try:
            if self.connection_type == ConnectionType.HTTP:
                connection = HTTPConnection(connection_id, self.target, self.config)
            elif self.connection_type == ConnectionType.GRPC:
                connection = GRPCConnection(connection_id, self.target, self.config)
            else:
                self.logger.error("Unsupported connection type", 
                                connection_type=self.connection_type.value)
                return None
            
            if await connection.connect():
                return connection
            else:
                return None
                
        except Exception as e:
            self.logger.error("Connection creation failed", 
                            connection_id=connection_id,
                            error=str(e))
            return None
    
    async def get_connection(self) -> Optional[Connection]:
        """Get an available connection from the pool"""
        async with self._lock:
            # Find an idle healthy connection
            for connection in self.connections:
                if (connection.status == ConnectionStatus.HEALTHY and 
                    not connection.is_idle()):
                    self.stats.active_connections += 1
                    return connection
            
            # If no idle connection and we can create more
            if len(self.connections) < self.config.max_connections:
                connection_id = f"{self.pool_id}_{len(self.connections)}"
                connection = await self._create_connection(connection_id)
                if connection:
                    self.connections.append(connection)
                    self.stats.total_connections += 1
                    self.stats.active_connections += 1
                    return connection
            
            # Return the least recently used healthy connection
            healthy_connections = [c for c in self.connections if c.status == ConnectionStatus.HEALTHY]
            if healthy_connections:
                connection = min(healthy_connections, key=lambda c: c.last_used)
                self.stats.active_connections += 1
                return connection
            
            return None
    
    async def return_connection(self, connection: Connection):
        """Return a connection to the pool"""
        async with self._lock:
            if connection in self.connections:
                self.stats.active_connections = max(0, self.stats.active_connections - 1)
                self.stats.idle_connections = len(self.connections) - self.stats.active_connections
    
    async def execute_operation(self, operation: Dict[str, Any]) -> Any:
        """Execute an operation using a connection from the pool"""
        connection = await self.get_connection()
        if not connection:
            raise RuntimeError(f"No available connections in pool {self.pool_id}")
        
        try:
            start_time = time.time()
            result = await connection.execute(operation)
            response_time = time.time() - start_time
            
            # Update statistics
            self.stats.total_uses += 1
            self.stats.average_response_time = (
                (self.stats.average_response_time * (self.stats.total_uses - 1) + response_time) / 
                self.stats.total_uses
            )
            
            return result
            
        except Exception as e:
            self.stats.total_errors += 1
            raise
        finally:
            await self.return_connection(connection)
    
    async def _health_check_loop(self):
        """Periodic health check for all connections"""
        while True:
            try:
                await asyncio.sleep(self.config.health_check_interval)
                await self._perform_health_checks()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Health check loop error", 
                                pool_id=self.pool_id,
                                error=str(e))
    
    async def _perform_health_checks(self):
        """Perform health checks on all connections"""
        async with self._lock:
            unhealthy_connections = []
            
            for connection in self.connections:
                try:
                    if not await connection.is_healthy():
                        connection.status = ConnectionStatus.UNHEALTHY
                        unhealthy_connections.append(connection)
                except Exception as e:
                    self.logger.warning("Health check failed", 
                                      connection_id=connection.connection_id,
                                      error=str(e))
                    connection.status = ConnectionStatus.UNHEALTHY
                    unhealthy_connections.append(connection)
            
            # Remove unhealthy connections and create new ones
            for connection in unhealthy_connections:
                await connection.disconnect()
                self.connections.remove(connection)
                self.stats.total_connections -= 1
                
                # Create replacement connection if below minimum
                if len(self.connections) < self.config.min_connections:
                    new_connection = await self._create_connection(
                        f"{self.pool_id}_{len(self.connections)}"
                    )
                    if new_connection:
                        self.connections.append(new_connection)
                        self.stats.total_connections += 1
            
            self.stats.last_health_check = datetime.now()
            
            if unhealthy_connections:
                self.logger.info("Health check completed", 
                               pool_id=self.pool_id,
                               removed_unhealthy=len(unhealthy_connections),
                               total_connections=self.stats.total_connections)
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get connection pool statistics"""
        return {
            "pool_id": self.pool_id,
            "target": self.target,
            "connection_type": self.connection_type.value,
            "total_connections": self.stats.total_connections,
            "active_connections": self.stats.active_connections,
            "idle_connections": self.stats.idle_connections,
            "total_uses": self.stats.total_uses,
            "total_errors": self.stats.total_errors,
            "average_response_time": self.stats.average_response_time,
            "error_rate": self.stats.total_errors / max(self.stats.total_uses, 1),
            "last_health_check": self.stats.last_health_check.isoformat() if self.stats.last_health_check else None,
            "status": self.stats.status.value
        }
    
    async def close(self):
        """Close all connections in the pool"""
        if self._health_check_task and not self._health_check_task.done():
            self._health_check_task.cancel()
        
        async with self._lock:
            for connection in self.connections:
                await connection.disconnect()
            self.connections.clear()
            self.stats = ConnectionStats()
            
        self.logger.info("Connection pool closed", pool_id=self.pool_id)


class ConnectionManager:
    """Central connection manager for all AURA services"""
    
    def __init__(self):
        self.logger = get_structured_logger("connection_manager", "connection_management")
        self.pools: Dict[str, ConnectionPool] = {}
        self._lock = asyncio.Lock()
    
    async def create_pool(self, 
                         pool_id: str, 
                         target: str, 
                         connection_type: ConnectionType,
                         config: Optional[ConnectionConfig] = None) -> ConnectionPool:
        """Create a new connection pool"""
        if config is None:
            config = ConnectionConfig()
        
        async with self._lock:
            if pool_id in self.pools:
                raise ValueError(f"Pool with ID '{pool_id}' already exists")
            
            pool = ConnectionPool(pool_id, target, connection_type, config)
            await pool.initialize()
            
            self.pools[pool_id] = pool
            
            self.logger.info("Connection pool created", 
                           pool_id=pool_id,
                           target=target,
                           connection_type=connection_type.value)
            
            return pool
    
    async def get_pool(self, pool_id: str) -> Optional[ConnectionPool]:
        """Get connection pool by ID"""
        return self.pools.get(pool_id)
    
    async def execute_operation(self, pool_id: str, operation: Dict[str, Any]) -> Any:
        """Execute operation using specified connection pool"""
        pool = await self.get_pool(pool_id)
        if not pool:
            raise ValueError(f"Pool '{pool_id}' not found")
        
        return await pool.execute_operation(operation)
    
    async def get_connection(self, pool_id: str) -> Optional[Connection]:
        """Get connection from specified pool"""
        pool = await self.get_pool(pool_id)
        if not pool:
            return None
        
        return await pool.get_connection()
    
    def get_all_statistics(self) -> Dict[str, Any]:
        """Get statistics for all connection pools"""
        return {
            "total_pools": len(self.pools),
            "pools": {
                pool_id: pool.get_statistics()
                for pool_id, pool in self.pools.items()
            },
            "timestamp": datetime.now().isoformat()
        }
    
    async def close_pool(self, pool_id: str) -> bool:
        """Close and remove a connection pool"""
        async with self._lock:
            pool = self.pools.pop(pool_id, None)
            if pool:
                await pool.close()
                self.logger.info("Connection pool closed", pool_id=pool_id)
                return True
            return False
    
    async def close_all(self):
        """Close all connection pools"""
        async with self._lock:
            for pool in self.pools.values():
                await pool.close()
            self.pools.clear()
            self.logger.info("All connection pools closed")


# Global connection manager instance
_global_connection_manager: Optional[ConnectionManager] = None


def get_connection_manager() -> ConnectionManager:
    """Get global connection manager instance"""
    global _global_connection_manager
    if _global_connection_manager is None:
        _global_connection_manager = ConnectionManager()
    return _global_connection_manager


# Context manager for connection usage
class connection_context:
    """Context manager for using connections"""
    
    def __init__(self, pool_id: str):
        self.pool_id = pool_id
        self.connection = None
        self.manager = get_connection_manager()
    
    async def __aenter__(self) -> Connection:
        self.connection = await self.manager.get_connection(self.pool_id)
        if not self.connection:
            raise RuntimeError(f"No available connections in pool {self.pool_id}")
        return self.connection
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.connection:
            pool = await self.manager.get_pool(self.pool_id)
            if pool:
                await pool.return_connection(self.connection)


# Decorator for automatic connection management
def with_connection_pool(pool_id: str, target: str, connection_type: ConnectionType):
    """Decorator to automatically manage connections for a function"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            manager = get_connection_manager()
            
            # Ensure pool exists
            pool = await manager.get_pool(pool_id)
            if not pool:
                await manager.create_pool(pool_id, target, connection_type)
            
            # Execute function with connection context
            async with connection_context(pool_id) as connection:
                return await func(connection, *args, **kwargs)
        
        def sync_wrapper(*args, **kwargs):
            # For sync functions, we can't easily manage async connections
            return func(*args, **kwargs)
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator