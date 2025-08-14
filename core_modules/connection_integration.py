"""
AURA Connection Integration
Provides easy integration of connection pooling for AURA services
"""

import asyncio
from typing import Dict, Any, Optional, List, Union
from contextlib import asynccontextmanager
from dataclasses import dataclass

from .connection_manager import (
    get_connection_manager,
    ConnectionManager,
    ConnectionPool,
    ConnectionConfig,
    ConnectionType,
    create_http_pool,
    create_grpc_pool,
    create_database_pool
)
from .structured_logging import get_structured_logger
from .recovery_system import RetryConfig, RetryStrategy

@dataclass
class ServiceConnectionConfig:
    """Configuration for service connections"""
    service_name: str
    connections: Dict[str, Dict[str, Any]]  # connection_name -> config

class ServiceConnectionManager:
    """Manages connections for a specific service"""
    
    def __init__(self, service_name: str):
        self.service_name = service_name
        self.connection_manager = get_connection_manager()
        self.logger = get_structured_logger(f"service_connections_{service_name}", "connection_integration")
        self.pools: Dict[str, ConnectionPool] = {}
    
    async def initialize_connections(self, config: ServiceConnectionConfig):
        """Initialize all connections for the service"""
        self.logger.info("Initializing service connections", 
                        service_name=self.service_name,
                        connection_count=len(config.connections))
        
        for conn_name, conn_config in config.connections.items():
            try:
                await self._create_connection_pool(conn_name, conn_config)
            except Exception as e:
                self.logger.error("Failed to create connection pool", 
                                connection_name=conn_name,
                                error=str(e))
                raise
        
        self.logger.info("Service connections initialized", 
                        service_name=self.service_name,
                        initialized_connections=len(self.pools))
    
    async def _create_connection_pool(self, conn_name: str, conn_config: Dict[str, Any]):
        """Create a connection pool from configuration"""
        pool_id = f"{self.service_name}_{conn_name}"
        
        connection_type = ConnectionType(conn_config["type"])
        target = conn_config["target"]
        
        # Create connection config
        config = ConnectionConfig(
            connection_type=connection_type,
            max_connections=conn_config.get("max_connections", 10),
            min_connections=conn_config.get("min_connections", 1),
            max_idle_time=conn_config.get("max_idle_time", 300.0),
            connection_timeout=conn_config.get("connection_timeout", 30.0),
            read_timeout=conn_config.get("read_timeout", 60.0),
            write_timeout=conn_config.get("write_timeout", 60.0),
            keepalive_interval=conn_config.get("keepalive_interval", 30.0),
            health_check_interval=conn_config.get("health_check_interval", 60.0),
            max_retries=conn_config.get("max_retries", 3),
            retry_delay=conn_config.get("retry_delay", 1.0),
            enable_health_checks=conn_config.get("enable_health_checks", True),
            custom_params=conn_config.get("custom_params", {})
        )
        
        pool = await self.connection_manager.create_pool(pool_id, connection_type, target, config)
        self.pools[conn_name] = pool
        
        self.logger.info("Connection pool created", 
                        connection_name=conn_name,
                        pool_id=pool_id,
                        connection_type=connection_type.value,
                        target=target)
    
    async def get_connection_pool(self, connection_name: str) -> Optional[ConnectionPool]:
        """Get a connection pool by name"""
        return self.pools.get(connection_name)
    
    @asynccontextmanager
    async def get_connection(self, connection_name: str):
        """Get a connection from a named pool"""
        pool = self.pools.get(connection_name)
        if not pool:
            raise ValueError(f"Connection pool '{connection_name}' not found")
        
        async with pool.get_connection() as connection:
            yield connection
    
    async def execute_http_request(self, 
                                 connection_name: str,
                                 method: str = "GET",
                                 path: str = "/",
                                 headers: Optional[Dict[str, str]] = None,
                                 params: Optional[Dict[str, Any]] = None,
                                 json: Optional[Dict[str, Any]] = None,
                                 data: Optional[Any] = None,
                                 retry_config: Optional[RetryConfig] = None):
        """Execute HTTP request using named connection"""
        pool = self.pools.get(connection_name)
        if not pool:
            raise ValueError(f"Connection pool '{connection_name}' not found")
        
        if pool.connection_type != ConnectionType.HTTP:
            raise ValueError(f"Connection '{connection_name}' is not HTTP type")
        
        request_data = {
            "method": method,
            "path": path,
            "headers": headers or {},
            "params": params or {},
            "json": json,
            "data": data
        }
        
        if retry_config:
            return await self.connection_manager.execute_request_with_retry(
                f"{self.service_name}_{connection_name}",
                request_data,
                retry_config
            )
        else:
            return await pool.execute_request(request_data)
    
    async def execute_grpc_request(self,
                                 connection_name: str,
                                 stub_class: Any,
                                 method_name: str,
                                 request_obj: Any,
                                 retry_config: Optional[RetryConfig] = None):
        """Execute gRPC request using named connection"""
        pool = self.pools.get(connection_name)
        if not pool:
            raise ValueError(f"Connection pool '{connection_name}' not found")
        
        if pool.connection_type != ConnectionType.GRPC:
            raise ValueError(f"Connection '{connection_name}' is not gRPC type")
        
        request_data = {
            "stub_class": stub_class,
            "method": method_name,
            "request": request_obj
        }
        
        if retry_config:
            return await self.connection_manager.execute_request_with_retry(
                f"{self.service_name}_{connection_name}",
                request_data,
                retry_config
            )
        else:
            return await pool.execute_request(request_data)
    
    async def execute_database_query(self,
                                   connection_name: str,
                                   query: str,
                                   params: Optional[List[Any]] = None,
                                   operation: str = "fetch",
                                   retry_config: Optional[RetryConfig] = None):
        """Execute database query using named connection"""
        pool = self.pools.get(connection_name)
        if not pool:
            raise ValueError(f"Connection pool '{connection_name}' not found")
        
        if pool.connection_type != ConnectionType.DATABASE:
            raise ValueError(f"Connection '{connection_name}' is not database type")
        
        request_data = {
            "query": query,
            "params": params or [],
            "operation": operation
        }
        
        if retry_config:
            return await self.connection_manager.execute_request_with_retry(
                f"{self.service_name}_{connection_name}",
                request_data,
                retry_config
            )
        else:
            return await pool.execute_request(request_data)
    
    async def shutdown(self):
        """Shutdown all connections for this service"""
        for conn_name, pool in self.pools.items():
            pool_id = f"{self.service_name}_{conn_name}"
            await self.connection_manager.remove_pool(pool_id)
        
        self.pools.clear()
        self.logger.info("Service connections shutdown", service_name=self.service_name)
    
    def get_connection_status(self) -> Dict[str, Any]:
        """Get status of all connections"""
        status = {}
        
        for conn_name, pool in self.pools.items():
            metrics = pool.get_metrics()
            connection_info = pool.get_connection_info()
            
            status[conn_name] = {
                "connection_type": pool.connection_type.value,
                "target": getattr(pool, 'target', 'unknown'),
                "total_connections": metrics.total_connections,
                "active_connections": metrics.active_connections,
                "idle_connections": metrics.idle_connections,
                "failed_connections": metrics.failed_connections,
                "total_requests": metrics.total_requests,
                "successful_requests": metrics.successful_requests,
                "failed_requests": metrics.failed_requests,
                "average_response_time": metrics.average_response_time,
                "last_health_check": metrics.last_health_check.isoformat() if metrics.last_health_check else None,
                "health_check_failures": metrics.health_check_failures,
                "connections": [
                    {
                        "connection_id": info.connection_id,
                        "status": info.status.value,
                        "created_at": info.created_at.isoformat(),
                        "last_used": info.last_used.isoformat(),
                        "use_count": info.use_count,
                        "error_count": info.error_count,
                        "last_error": info.last_error
                    }
                    for info in connection_info
                ]
            }
        
        return status

# Global service connection managers
_service_connection_managers: Dict[str, ServiceConnectionManager] = {}

def get_service_connection_manager(service_name: str) -> ServiceConnectionManager:
    """Get or create service connection manager"""
    if service_name not in _service_connection_managers:
        _service_connection_managers[service_name] = ServiceConnectionManager(service_name)
    return _service_connection_managers[service_name]

# Convenience functions for common connection patterns
async def setup_service_connections(service_name: str, connections_config: Dict[str, Dict[str, Any]]):
    """Setup connections for a service"""
    manager = get_service_connection_manager(service_name)
    config = ServiceConnectionConfig(service_name=service_name, connections=connections_config)
    await manager.initialize_connections(config)
    return manager

async def setup_standard_service_connections(service_name: str, 
                                           llm_service_url: Optional[str] = None,
                                           database_dsn: Optional[str] = None,
                                           redis_url: Optional[str] = None) -> ServiceConnectionManager:
    """Setup standard AURA service connections"""
    connections = {}
    
    # LLM service connection
    if llm_service_url:
        connections["llm_service"] = {
            "type": "http",
            "target": llm_service_url,
            "max_connections": 5,
            "min_connections": 1,
            "connection_timeout": 30.0,
            "read_timeout": 120.0  # LLM requests can be slow
        }
    
    # Database connection
    if database_dsn:
        connections["database"] = {
            "type": "database",
            "target": database_dsn,
            "max_connections": 10,
            "min_connections": 2,
            "max_idle_time": 600.0,  # 10 minutes
            "connection_timeout": 10.0
        }
    
    # Redis connection (if we add Redis support later)
    if redis_url:
        connections["redis"] = {
            "type": "custom",  # Would need custom implementation
            "target": redis_url,
            "max_connections": 5,
            "min_connections": 1
        }
    
    if connections:
        return await setup_service_connections(service_name, connections)
    else:
        # Return empty manager if no connections configured
        return get_service_connection_manager(service_name)

# Decorator for automatic connection management
def with_connection_pool(connection_name: str, retry_config: Optional[RetryConfig] = None):
    """Decorator for automatic connection pool usage"""
    def decorator(func):
        async def wrapper(self, *args, **kwargs):
            # Assume self has a connection_manager attribute
            if not hasattr(self, 'connection_manager'):
                raise AttributeError("Object must have connection_manager attribute")
            
            # Add connection context to kwargs
            kwargs['_connection_name'] = connection_name
            kwargs['_retry_config'] = retry_config
            
            return await func(self, *args, **kwargs)
        
        return wrapper
    return decorator

# Example usage patterns
class ExampleServiceWithConnections:
    """Example service demonstrating connection pool usage"""
    
    def __init__(self, service_name: str):
        self.service_name = service_name
        self.connection_manager = get_service_connection_manager(service_name)
    
    async def initialize(self):
        """Initialize service connections"""
        connections_config = {
            "llm_service": {
                "type": "http",
                "target": "http://llm_service:8080",
                "max_connections": 5,
                "min_connections": 1
            },
            "database": {
                "type": "database", 
                "target": "postgresql://user:pass@db:5432/aura",
                "max_connections": 10,
                "min_connections": 2
            }
        }
        
        config = ServiceConnectionConfig(
            service_name=self.service_name,
            connections=connections_config
        )
        
        await self.connection_manager.initialize_connections(config)
    
    async def call_llm_service(self, prompt: str) -> Dict[str, Any]:
        """Call LLM service using connection pool"""
        retry_config = RetryConfig(
            max_attempts=3,
            strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
            base_delay=1.0
        )
        
        response = await self.connection_manager.execute_http_request(
            connection_name="llm_service",
            method="POST",
            path="/v1/chat/completions",
            json={"messages": [{"role": "user", "content": prompt}]},
            retry_config=retry_config
        )
        
        return response.json()
    
    async def query_database(self, query: str, params: Optional[List[Any]] = None) -> List[Any]:
        """Query database using connection pool"""
        retry_config = RetryConfig(
            max_attempts=2,
            strategy=RetryStrategy.FIXED_DELAY,
            base_delay=0.5
        )
        
        return await self.connection_manager.execute_database_query(
            connection_name="database",
            query=query,
            params=params,
            operation="fetch",
            retry_config=retry_config
        )
    
    async def shutdown(self):
        """Shutdown service connections"""
        await self.connection_manager.shutdown()
    
    def get_status(self) -> Dict[str, Any]:
        """Get connection status"""
        return {
            "service_name": self.service_name,
            "connections": self.connection_manager.get_connection_status()
        }