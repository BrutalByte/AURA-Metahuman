"""
AURA Connection Manager
Provides connection pooling and management for HTTP, gRPC, and database connections
"""

import asyncio
import time
import weakref
from typing import Dict, Any, Optional, List, Union, Callable, AsyncContextManager
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
import logging
from abc import ABC, abstractmethod

# HTTP client imports
try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False
    httpx = None

# gRPC imports
try:
    import grpc
    import grpc.aio
    GRPC_AVAILABLE = True
except ImportError:
    GRPC_AVAILABLE = False
    grpc = None

# Database imports
try:
    import asyncpg
    ASYNCPG_AVAILABLE = True
except ImportError:
    ASYNCPG_AVAILABLE = False
    asyncpg = None

from .structured_logging import get_structured_logger
from .error_handler import handle_error, ErrorSeverity, ErrorCategory
from .recovery_system import RetryConfig, RetryMechanism, RetryStrategy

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
    CLOSED = "closed"
    CONNECTING = "connecting"

@dataclass
class ConnectionConfig:
    """Configuration for connection pools"""
    connection_type: ConnectionType
    max_connections: int = 10
    min_connections: int = 1
    max_idle_time: float = 300.0  # 5 minutes
    connection_timeout: float = 30.0
    read_timeout: float = 60.0
    write_timeout: float = 60.0
    keepalive_interval: float = 30.0
    health_check_interval: float = 60.0
    max_retries: int = 3
    retry_delay: float = 1.0
    enable_health_checks: bool = True
    custom_params: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ConnectionMetrics:
    """Metrics for connection monitoring"""
    total_connections: int = 0
    active_connections: int = 0
    idle_connections: int = 0
    failed_connections: int = 0
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    average_response_time: float = 0.0
    last_health_check: Optional[datetime] = None
    health_check_failures: int = 0
@d
ataclass
class ConnectionInfo:
    """Information about a connection"""
    connection_id: str
    connection_type: ConnectionType
    target: str  # URL, address, etc.
    status: ConnectionStatus
    created_at: datetime
    last_used: datetime
    use_count: int = 0
    error_count: int = 0
    last_error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

class BaseConnection(ABC):
    """Base class for all connection types"""
    
    def __init__(self, connection_id: str, target: str, config: ConnectionConfig):
        self.connection_id = connection_id
        self.target = target
        self.config = config
        self.status = ConnectionStatus.CLOSED
        self.created_at = datetime.now()
        self.last_used = datetime.now()
        self.use_count = 0
        self.error_count = 0
        self.last_error = None
        self.metadata = {}
        self._connection = None
        self.logger = get_structured_logger(f"connection_{connection_id}", "connection_manager")
    
    @abstractmethod
    async def connect(self) -> bool:
        """Establish connection"""
        pass
    
    @abstractmethod
    async def disconnect(self):
        """Close connection"""
        pass
    
    @abstractmethod
    async def is_healthy(self) -> bool:
        """Check if connection is healthy"""
        pass
    
    @abstractmethod
    async def execute_request(self, request_data: Any) -> Any:
        """Execute a request using this connection"""
        pass
    
    def get_info(self) -> ConnectionInfo:
        """Get connection information"""
        return ConnectionInfo(
            connection_id=self.connection_id,
            connection_type=self.config.connection_type,
            target=self.target,
            status=self.status,
            created_at=self.created_at,
            last_used=self.last_used,
            use_count=self.use_count,
            error_count=self.error_count,
            last_error=self.last_error,
            metadata=self.metadata.copy()
        )
    
    def is_idle(self) -> bool:
        """Check if connection has been idle too long"""
        idle_time = (datetime.now() - self.last_used).total_seconds()
        return idle_time > self.config.max_idle_time
    
    def record_use(self):
        """Record connection usage"""
        self.use_count += 1
        self.last_used = datetime.now()
    
    def record_error(self, error: str):
        """Record connection error"""
        self.error_count += 1
        self.last_error = error
        self.status = ConnectionStatus.UNHEALTHY

class HTTPConnection(BaseConnection):
    """HTTP connection implementation"""
    
    def __init__(self, connection_id: str, target: str, config: ConnectionConfig):
        super().__init__(connection_id, target, config)
        if not HTTPX_AVAILABLE:
            raise ImportError("httpx is required for HTTP connections")
        self._client = None
    
    async def connect(self) -> bool:
        """Establish HTTP client connection"""
        try:
            self.status = ConnectionStatus.CONNECTING
            
            # Create httpx client with connection pooling
            limits = httpx.Limits(
                max_connections=self.config.max_connections,
                max_keepalive_connections=self.config.min_connections
            )
            
            timeout = httpx.Timeout(
                connect=self.config.connection_timeout,
                read=self.config.read_timeout,
                write=self.config.write_timeout
            )
            
            self._client = httpx.AsyncClient(
                base_url=self.target,
                limits=limits,
                timeout=timeout,
                **self.config.custom_params
            )
            
            # Test connection with a simple request
            response = await self._client.get("/health", timeout=5.0)
            if response.status_code < 500:
                self.status = ConnectionStatus.HEALTHY
                self.logger.info("HTTP connection established", target=self.target)
                return True
            else:
                self.status = ConnectionStatus.DEGRADED
                self.logger.warning("HTTP connection degraded", 
                                  target=self.target, 
                                  status_code=response.status_code)
                return True
                
        except Exception as e:
            self.status = ConnectionStatus.UNHEALTHY
            self.record_error(str(e))
            self.logger.error("Failed to establish HTTP connection", 
                            target=self.target, 
                            error=str(e))
            return False
    
    async def disconnect(self):
        """Close HTTP client"""
        if self._client:
            await self._client.aclose()
            self._client = None
        self.status = ConnectionStatus.CLOSED
        self.logger.info("HTTP connection closed", target=self.target)
    
    async def is_healthy(self) -> bool:
        """Check HTTP connection health"""
        if not self._client or self.status == ConnectionStatus.CLOSED:
            return False
        
        try:
            response = await self._client.get("/health", timeout=5.0)
            healthy = response.status_code < 500
            
            if healthy and self.status == ConnectionStatus.UNHEALTHY:
                self.status = ConnectionStatus.HEALTHY
                self.logger.info("HTTP connection recovered", target=self.target)
            elif not healthy and self.status == ConnectionStatus.HEALTHY:
                self.status = ConnectionStatus.DEGRADED
                self.logger.warning("HTTP connection degraded", target=self.target)
            
            return healthy
            
        except Exception as e:
            self.status = ConnectionStatus.UNHEALTHY
            self.record_error(str(e))
            return False
    
    async def execute_request(self, request_data: Dict[str, Any]) -> httpx.Response:
        """Execute HTTP request"""
        if not self._client:
            raise RuntimeError("HTTP client not connected")
        
        self.record_use()
        
        method = request_data.get("method", "GET")
        path = request_data.get("path", "/")
        headers = request_data.get("headers", {})
        params = request_data.get("params", {})
        json_data = request_data.get("json")
        data = request_data.get("data")
        
        try:
            response = await self._client.request(
                method=method,
                url=path,
                headers=headers,
                params=params,
                json=json_data,
                data=data
            )
            return response
            
        except Exception as e:
            self.record_error(str(e))
            raise

class GRPCConnection(BaseConnection):
    """gRPC connection implementation"""
    
    def __init__(self, connection_id: str, target: str, config: ConnectionConfig):
        super().__init__(connection_id, target, config)
        if not GRPC_AVAILABLE:
            raise ImportError("grpcio is required for gRPC connections")
        self._channel = None
    
    async def connect(self) -> bool:
        """Establish gRPC channel"""
        try:
            self.status = ConnectionStatus.CONNECTING
            
            # Create gRPC channel options
            options = [
                ('grpc.keepalive_time_ms', int(self.config.keepalive_interval * 1000)),
                ('grpc.keepalive_timeout_ms', int(self.config.connection_timeout * 1000)),
                ('grpc.keepalive_permit_without_calls', True),
                ('grpc.http2.max_pings_without_data', 0),
                ('grpc.http2.min_time_between_pings_ms', 10000),
                ('grpc.http2.min_ping_interval_without_data_ms', 300000),
                ('grpc.max_connection_idle_ms', int(self.config.max_idle_time * 1000)),
            ]
            
            # Add custom options
            if 'grpc_options' in self.config.custom_params:
                options.extend(self.config.custom_params['grpc_options'])
            
            # Create channel
            if self.config.custom_params.get('secure', False):
                credentials = self.config.custom_params.get('credentials')
                self._channel = grpc.aio.secure_channel(self.target, credentials, options=options)
            else:
                self._channel = grpc.aio.insecure_channel(self.target, options=options)
            
            # Test connection
            await self._channel.channel_ready()
            
            self.status = ConnectionStatus.HEALTHY
            self.logger.info("gRPC connection established", target=self.target)
            return True
            
        except Exception as e:
            self.status = ConnectionStatus.UNHEALTHY
            self.record_error(str(e))
            self.logger.error("Failed to establish gRPC connection", 
                            target=self.target, 
                            error=str(e))
            return False
    
    async def disconnect(self):
        """Close gRPC channel"""
        if self._channel:
            await self._channel.close()
            self._channel = None
        self.status = ConnectionStatus.CLOSED
        self.logger.info("gRPC connection closed", target=self.target)
    
    async def is_healthy(self) -> bool:
        """Check gRPC connection health"""
        if not self._channel or self.status == ConnectionStatus.CLOSED:
            return False
        
        try:
            # Check channel state
            state = self._channel.get_state()
            
            if state == grpc.ChannelConnectivity.READY:
                if self.status != ConnectionStatus.HEALTHY:
                    self.status = ConnectionStatus.HEALTHY
                    self.logger.info("gRPC connection healthy", target=self.target)
                return True
            elif state in [grpc.ChannelConnectivity.IDLE, grpc.ChannelConnectivity.CONNECTING]:
                self.status = ConnectionStatus.DEGRADED
                return True
            else:
                self.status = ConnectionStatus.UNHEALTHY
                return False
                
        except Exception as e:
            self.status = ConnectionStatus.UNHEALTHY
            self.record_error(str(e))
            return False
    
    async def execute_request(self, request_data: Dict[str, Any]) -> Any:
        """Execute gRPC request"""
        if not self._channel:
            raise RuntimeError("gRPC channel not connected")
        
        self.record_use()
        
        # This is a simplified interface - in practice, you'd need to handle
        # specific gRPC stub creation and method calls
        stub_class = request_data.get("stub_class")
        method_name = request_data.get("method")
        request_obj = request_data.get("request")
        
        if not all([stub_class, method_name, request_obj]):
            raise ValueError("gRPC request requires stub_class, method, and request")
        
        try:
            stub = stub_class(self._channel)
            method = getattr(stub, method_name)
            response = await method(request_obj)
            return response
            
        except Exception as e:
            self.record_error(str(e))
            raise

class DatabaseConnection(BaseConnection):
    """Database connection implementation (PostgreSQL with asyncpg)"""
    
    def __init__(self, connection_id: str, target: str, config: ConnectionConfig):
        super().__init__(connection_id, target, config)
        if not ASYNCPG_AVAILABLE:
            raise ImportError("asyncpg is required for database connections")
        self._pool = None
    
    async def connect(self) -> bool:
        """Establish database connection pool"""
        try:
            self.status = ConnectionStatus.CONNECTING
            
            # Create connection pool
            self._pool = await asyncpg.create_pool(
                self.target,
                min_size=self.config.min_connections,
                max_size=self.config.max_connections,
                max_inactive_connection_lifetime=self.config.max_idle_time,
                command_timeout=self.config.read_timeout,
                **self.config.custom_params
            )
            
            # Test connection
            async with self._pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            
            self.status = ConnectionStatus.HEALTHY
            self.logger.info("Database connection pool established", target=self.target)
            return True
            
        except Exception as e:
            self.status = ConnectionStatus.UNHEALTHY
            self.record_error(str(e))
            self.logger.error("Failed to establish database connection", 
                            target=self.target, 
                            error=str(e))
            return False
    
    async def disconnect(self):
        """Close database connection pool"""
        if self._pool:
            await self._pool.close()
            self._pool = None
        self.status = ConnectionStatus.CLOSED
        self.logger.info("Database connection pool closed", target=self.target)
    
    async def is_healthy(self) -> bool:
        """Check database connection health"""
        if not self._pool or self.status == ConnectionStatus.CLOSED:
            return False
        
        try:
            async with self._pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            
            if self.status != ConnectionStatus.HEALTHY:
                self.status = ConnectionStatus.HEALTHY
                self.logger.info("Database connection healthy", target=self.target)
            
            return True
            
        except Exception as e:
            self.status = ConnectionStatus.UNHEALTHY
            self.record_error(str(e))
            return False
    
    async def execute_request(self, request_data: Dict[str, Any]) -> Any:
        """Execute database query"""
        if not self._pool:
            raise RuntimeError("Database pool not connected")
        
        self.record_use()
        
        query = request_data.get("query")
        params = request_data.get("params", [])
        operation = request_data.get("operation", "fetch")  # fetch, fetchrow, fetchval, execute
        
        if not query:
            raise ValueError("Database request requires query")
        
        try:
            async with self._pool.acquire() as conn:
                if operation == "fetch":
                    result = await conn.fetch(query, *params)
                elif operation == "fetchrow":
                    result = await conn.fetchrow(query, *params)
                elif operation == "fetchval":
                    result = await conn.fetchval(query, *params)
                elif operation == "execute":
                    result = await conn.execute(query, *params)
                else:
                    raise ValueError(f"Unknown operation: {operation}")
                
                return result
                
        except Exception as e:
            self.record_error(str(e))
            raiseclass 
ConnectionPool:
    """Manages a pool of connections of a specific type"""
    
    def __init__(self, pool_id: str, connection_type: ConnectionType, config: ConnectionConfig):
        self.pool_id = pool_id
        self.connection_type = connection_type
        self.config = config
        self.connections: Dict[str, BaseConnection] = {}
        self.available_connections: asyncio.Queue = asyncio.Queue()
        self.metrics = ConnectionMetrics()
        self.logger = get_structured_logger(f"connection_pool_{pool_id}", "connection_manager")
        self._health_check_task = None
        self._cleanup_task = None
        self._lock = asyncio.Lock()
        
        # Connection factory mapping
        self._connection_factories = {
            ConnectionType.HTTP: HTTPConnection,
            ConnectionType.GRPC: GRPCConnection,
            ConnectionType.DATABASE: DatabaseConnection,
        }
    
    async def initialize(self, target: str):
        """Initialize the connection pool"""
        self.target = target
        
        # Create initial connections
        for i in range(self.config.min_connections):
            connection = await self._create_connection()
            if connection:
                await self.available_connections.put(connection)
        
        # Start background tasks
        if self.config.enable_health_checks:
            self._health_check_task = asyncio.create_task(self._health_check_loop())
        
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        
        self.logger.info("Connection pool initialized", 
                        pool_id=self.pool_id,
                        target=target,
                        initial_connections=len(self.connections))
    
    async def shutdown(self):
        """Shutdown the connection pool"""
        # Cancel background tasks
        if self._health_check_task:
            self._health_check_task.cancel()
        if self._cleanup_task:
            self._cleanup_task.cancel()
        
        # Close all connections
        async with self._lock:
            for connection in list(self.connections.values()):
                await connection.disconnect()
            
            self.connections.clear()
            
            # Clear the queue
            while not self.available_connections.empty():
                try:
                    self.available_connections.get_nowait()
                except asyncio.QueueEmpty:
                    break
        
        self.logger.info("Connection pool shutdown", pool_id=self.pool_id)
    
    async def _create_connection(self) -> Optional[BaseConnection]:
        """Create a new connection"""
        connection_id = f"{self.pool_id}_{len(self.connections)}"
        
        factory = self._connection_factories.get(self.connection_type)
        if not factory:
            self.logger.error("No factory for connection type", 
                            connection_type=self.connection_type.value)
            return None
        
        try:
            connection = factory(connection_id, self.target, self.config)
            
            if await connection.connect():
                async with self._lock:
                    self.connections[connection_id] = connection
                    self.metrics.total_connections += 1
                
                self.logger.info("Connection created", 
                               connection_id=connection_id,
                               target=self.target)
                return connection
            else:
                self.metrics.failed_connections += 1
                return None
                
        except Exception as e:
            self.logger.error("Failed to create connection", 
                            connection_id=connection_id,
                            error=str(e))
            self.metrics.failed_connections += 1
            return None
    
    @asynccontextmanager
    async def get_connection(self) -> AsyncContextManager[BaseConnection]:
        """Get a connection from the pool"""
        connection = None
        
        try:
            # Try to get an available connection
            try:
                connection = await asyncio.wait_for(
                    self.available_connections.get(), 
                    timeout=self.config.connection_timeout
                )
            except asyncio.TimeoutError:
                # No available connections, try to create a new one if under limit
                async with self._lock:
                    if len(self.connections) < self.config.max_connections:
                        connection = await self._create_connection()
                
                if not connection:
                    raise RuntimeError("No connections available and cannot create new connection")
            
            # Check if connection is still healthy
            if not await connection.is_healthy():
                # Connection is unhealthy, try to reconnect
                if not await connection.connect():
                    # Reconnection failed, create a new connection
                    await connection.disconnect()
                    async with self._lock:
                        self.connections.pop(connection.connection_id, None)
                    
                    connection = await self._create_connection()
                    if not connection:
                        raise RuntimeError("Failed to create replacement connection")
            
            # Update metrics
            self.metrics.active_connections += 1
            self.metrics.idle_connections = max(0, self.metrics.idle_connections - 1)
            
            yield connection
            
        except Exception as e:
            self.logger.error("Error getting connection", error=str(e))
            raise
        finally:
            # Return connection to pool
            if connection:
                self.metrics.active_connections = max(0, self.metrics.active_connections - 1)
                self.metrics.idle_connections += 1
                
                # Only return healthy connections to the pool
                if await connection.is_healthy():
                    await self.available_connections.put(connection)
                else:
                    # Remove unhealthy connection
                    await connection.disconnect()
                    async with self._lock:
                        self.connections.pop(connection.connection_id, None)
                        self.metrics.total_connections = max(0, self.metrics.total_connections - 1)
    
    async def execute_request(self, request_data: Any) -> Any:
        """Execute a request using a connection from the pool"""
        start_time = time.time()
        
        try:
            async with self.get_connection() as connection:
                result = await connection.execute_request(request_data)
                
                # Update metrics
                self.metrics.total_requests += 1
                self.metrics.successful_requests += 1
                
                duration = time.time() - start_time
                self.metrics.average_response_time = (
                    (self.metrics.average_response_time * (self.metrics.successful_requests - 1) + duration) /
                    self.metrics.successful_requests
                )
                
                return result
                
        except Exception as e:
            self.metrics.total_requests += 1
            self.metrics.failed_requests += 1
            
            self.logger.error("Request execution failed", 
                            pool_id=self.pool_id,
                            error=str(e))
            raise
    
    async def _health_check_loop(self):
        """Background task for health checking connections"""
        while True:
            try:
                await asyncio.sleep(self.config.health_check_interval)
                await self._perform_health_checks()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Health check loop error", error=str(e))
    
    async def _perform_health_checks(self):
        """Perform health checks on all connections"""
        self.logger.debug("Performing health checks", pool_id=self.pool_id)
        
        unhealthy_connections = []
        
        async with self._lock:
            for connection in list(self.connections.values()):
                try:
                    if not await connection.is_healthy():
                        unhealthy_connections.append(connection)
                        self.metrics.health_check_failures += 1
                except Exception as e:
                    self.logger.error("Health check failed", 
                                    connection_id=connection.connection_id,
                                    error=str(e))
                    unhealthy_connections.append(connection)
                    self.metrics.health_check_failures += 1
        
        # Remove unhealthy connections
        for connection in unhealthy_connections:
            await connection.disconnect()
            async with self._lock:
                self.connections.pop(connection.connection_id, None)
                self.metrics.total_connections = max(0, self.metrics.total_connections - 1)
        
        # Ensure minimum connections
        async with self._lock:
            current_count = len(self.connections)
            if current_count < self.config.min_connections:
                needed = self.config.min_connections - current_count
                for _ in range(needed):
                    connection = await self._create_connection()
                    if connection:
                        await self.available_connections.put(connection)
        
        self.metrics.last_health_check = datetime.now()
        
        if unhealthy_connections:
            self.logger.warning("Removed unhealthy connections", 
                              pool_id=self.pool_id,
                              removed_count=len(unhealthy_connections))
    
    async def _cleanup_loop(self):
        """Background task for cleaning up idle connections"""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute
                await self._cleanup_idle_connections()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Cleanup loop error", error=str(e))
    
    async def _cleanup_idle_connections(self):
        """Clean up idle connections"""
        idle_connections = []
        
        async with self._lock:
            for connection in list(self.connections.values()):
                if connection.is_idle() and len(self.connections) > self.config.min_connections:
                    idle_connections.append(connection)
        
        # Remove idle connections
        for connection in idle_connections:
            await connection.disconnect()
            async with self._lock:
                self.connections.pop(connection.connection_id, None)
                self.metrics.total_connections = max(0, self.metrics.total_connections - 1)
        
        if idle_connections:
            self.logger.info("Cleaned up idle connections", 
                           pool_id=self.pool_id,
                           cleaned_count=len(idle_connections))
    
    def get_metrics(self) -> ConnectionMetrics:
        """Get current pool metrics"""
        # Update current connection counts
        self.metrics.idle_connections = len([
            c for c in self.connections.values() 
            if c.status in [ConnectionStatus.HEALTHY, ConnectionStatus.DEGRADED]
        ]) - self.metrics.active_connections
        
        return self.metrics
    
    def get_connection_info(self) -> List[ConnectionInfo]:
        """Get information about all connections"""
        return [conn.get_info() for conn in self.connections.values()]

class ConnectionManager:
    """Main connection manager that manages multiple connection pools"""
    
    def __init__(self):
        self.pools: Dict[str, ConnectionPool] = {}
        self.logger = get_structured_logger("connection_manager", "connection_manager")
        self._retry_mechanism = RetryMechanism(RetryConfig(
            max_attempts=3,
            strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
            base_delay=1.0
        ))
    
    async def create_pool(self, 
                         pool_id: str, 
                         connection_type: ConnectionType, 
                         target: str,
                         config: Optional[ConnectionConfig] = None) -> ConnectionPool:
        """Create a new connection pool"""
        
        if pool_id in self.pools:
            raise ValueError(f"Pool {pool_id} already exists")
        
        if config is None:
            config = ConnectionConfig(connection_type=connection_type)
        
        pool = ConnectionPool(pool_id, connection_type, config)
        
        try:
            await pool.initialize(target)
            self.pools[pool_id] = pool
            
            self.logger.info("Connection pool created", 
                           pool_id=pool_id,
                           connection_type=connection_type.value,
                           target=target)
            
            return pool
            
        except Exception as e:
            self.logger.error("Failed to create connection pool", 
                            pool_id=pool_id,
                            error=str(e))
            await pool.shutdown()
            raise
    
    async def get_pool(self, pool_id: str) -> Optional[ConnectionPool]:
        """Get a connection pool by ID"""
        return self.pools.get(pool_id)
    
    async def remove_pool(self, pool_id: str):
        """Remove and shutdown a connection pool"""
        pool = self.pools.pop(pool_id, None)
        if pool:
            await pool.shutdown()
            self.logger.info("Connection pool removed", pool_id=pool_id)
    
    async def shutdown_all(self):
        """Shutdown all connection pools"""
        for pool_id in list(self.pools.keys()):
            await self.remove_pool(pool_id)
        
        self.logger.info("All connection pools shutdown")
    
    async def execute_request_with_retry(self, 
                                       pool_id: str, 
                                       request_data: Any,
                                       retry_config: Optional[RetryConfig] = None) -> Any:
        """Execute a request with retry logic"""
        pool = self.pools.get(pool_id)
        if not pool:
            raise ValueError(f"Pool {pool_id} not found")
        
        retry_mechanism = self._retry_mechanism
        if retry_config:
            retry_mechanism = RetryMechanism(retry_config)
        
        return await retry_mechanism.execute_with_retry(
            pool.execute_request,
            request_data,
            operation_name=f"request_to_{pool_id}"
        )
    
    def get_all_metrics(self) -> Dict[str, ConnectionMetrics]:
        """Get metrics for all pools"""
        return {pool_id: pool.get_metrics() for pool_id, pool in self.pools.items()}
    
    def get_all_connection_info(self) -> Dict[str, List[ConnectionInfo]]:
        """Get connection info for all pools"""
        return {pool_id: pool.get_connection_info() for pool_id, pool in self.pools.items()}
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get overall system status"""
        total_pools = len(self.pools)
        total_connections = sum(len(pool.connections) for pool in self.pools.values())
        healthy_pools = sum(1 for pool in self.pools.values() 
                          if any(c.status == ConnectionStatus.HEALTHY for c in pool.connections.values()))
        
        return {
            "total_pools": total_pools,
            "healthy_pools": healthy_pools,
            "total_connections": total_connections,
            "pools": {
                pool_id: {
                    "connection_type": pool.connection_type.value,
                    "target": getattr(pool, 'target', 'unknown'),
                    "total_connections": len(pool.connections),
                    "healthy_connections": sum(1 for c in pool.connections.values() 
                                             if c.status == ConnectionStatus.HEALTHY),
                    "metrics": pool.get_metrics()
                }
                for pool_id, pool in self.pools.items()
            }
        }

# Global connection manager instance
_global_connection_manager: Optional[ConnectionManager] = None

def get_connection_manager() -> ConnectionManager:
    """Get global connection manager instance"""
    global _global_connection_manager
    if _global_connection_manager is None:
        _global_connection_manager = ConnectionManager()
    return _global_connection_manager

# Convenience functions
async def create_http_pool(pool_id: str, base_url: str, config: Optional[ConnectionConfig] = None) -> ConnectionPool:
    """Create HTTP connection pool"""
    if config is None:
        config = ConnectionConfig(connection_type=ConnectionType.HTTP)
    return await get_connection_manager().create_pool(pool_id, ConnectionType.HTTP, base_url, config)

async def create_grpc_pool(pool_id: str, target: str, config: Optional[ConnectionConfig] = None) -> ConnectionPool:
    """Create gRPC connection pool"""
    if config is None:
        config = ConnectionConfig(connection_type=ConnectionType.GRPC)
    return await get_connection_manager().create_pool(pool_id, ConnectionType.GRPC, target, config)

async def create_database_pool(pool_id: str, dsn: str, config: Optional[ConnectionConfig] = None) -> ConnectionPool:
    """Create database connection pool"""
    if config is None:
        config = ConnectionConfig(connection_type=ConnectionType.DATABASE)
    return await get_connection_manager().create_pool(pool_id, ConnectionType.DATABASE, dsn, config)