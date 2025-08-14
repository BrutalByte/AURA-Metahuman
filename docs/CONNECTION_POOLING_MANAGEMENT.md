# AURA Connection Pooling and Management System

## Overview

The AURA Connection Pooling and Management System provides comprehensive connection pooling, health monitoring, and automatic reconnection for all inter-service communications. This system ensures efficient resource utilization, improved performance, and reliable service-to-service communication across the AURA ecosystem.

## Key Features

- **Connection Pooling**: Efficient reuse of connections with configurable pool sizes
- **Health Monitoring**: Automatic health checks and connection validation
- **Automatic Reconnection**: Intelligent reconnection with exponential backoff
- **Multiple Connection Types**: Support for HTTP, gRPC, database, and custom connections
- **Metrics and Monitoring**: Comprehensive connection usage statistics
- **Lifecycle Management**: Proper connection creation, reuse, and cleanup
- **Thread-Safe Operations**: Safe concurrent access to connection pools

## Architecture

### Core Components

1. **ConnectionManager**: Central manager for all connection pools
2. **ConnectionPool**: Manages connections to a specific target
3. **Connection**: Wrapper around actual connections with health monitoring
4. **ConnectionFactory**: Abstract factory for creating different connection types
5. **ConnectionConfig**: Configuration for connection pool behavior

### Connection Types

- **HTTP**: HTTP/HTTPS connections using httpx
- **gRPC**: gRPC channel connections
- **Database**: Database connections (extensible)
- **Redis**: Redis connections (extensible)
- **WebSocket**: WebSocket connections (extensible)
- **Custom**: User-defined connection types

## Configuration

### ConnectionConfig

```python
from core_modules.connection_management import ConnectionConfig, RetryConfig, RetryStrategy

config = ConnectionConfig(
    # Pool sizing
    min_connections=1,           # Minimum connections to maintain
    max_connections=10,          # Maximum connections allowed
    max_idle_connections=5,      # Maximum idle connections to keep
    
    # Timeouts
    connection_timeout=30.0,     # Connection establishment timeout
    idle_timeout=300.0,          # How long to keep idle connections
    max_lifetime=3600.0,         # Maximum connection lifetime
    
    # Health checking
    health_check_interval=60.0,  # How often to check connection health
    health_check_timeout=5.0,    # Timeout for health checks
    max_failed_health_checks=3,  # Max failures before marking unhealthy
    
    # Retry configuration
    retry_config=RetryConfig(
        max_attempts=3,
        strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
        base_delay=1.0,
        max_delay=30.0
    ),
    
    # Connection-specific parameters
    connection_params={
        "headers": {"User-Agent": "AURA-Service/1.0"},
        "timeout": 30.0,
        "verify": True
    }
)
```

## Usage Patterns

### 1. Basic Connection Pool Creation

```python
from core_modules.connection_management import (
    get_connection_manager, 
    ConnectionConfig, 
    ConnectionType
)

# Get the global connection manager
manager = get_connection_manager()

# Create an HTTP connection pool
config = ConnectionConfig(max_connections=10)
pool = await manager.create_pool(
    pool_id="api_service_pool",
    target="https://api.example.com",
    connection_type=ConnectionType.HTTP,
    config=config
)
```

### 2. Using Connections

```python
# Method 1: Direct pool usage
async with pool.get_connection() as connection:
    http_client = connection.connection
    response = await http_client.get("/api/data")
    
    # Update connection metrics
    connection.metrics.update_usage(
        response_time=response.elapsed.total_seconds(),
        bytes_sent=len("GET /api/data"),
        bytes_received=len(response.content)
    )

# Method 2: Through connection manager
async with manager.get_connection("api_service_pool") as connection:
    http_client = connection.connection
    response = await http_client.get("/api/data")
```

### 3. Convenience Functions

```python
from core_modules.connection_management import (
    create_http_pool,
    get_http_connection,
    create_grpc_pool,
    get_grpc_connection
)

# Create HTTP pool
await create_http_pool("my_api", "https://api.example.com")

# Use HTTP connection
async with get_http_connection("my_api") as http_client:
    response = await http_client.get("/data")

# Create gRPC pool
await create_grpc_pool("my_grpc", "localhost:50051")

# Use gRPC connection
async with get_grpc_connection("my_grpc") as grpc_channel:
    stub = MyServiceStub(grpc_channel)
    response = await stub.GetData(request)
```

### 4. Decorator Pattern

```python
from core_modules.connection_management import with_connection_pool

@with_connection_pool("database_pool", "postgresql://localhost:5432", ConnectionType.DATABASE)
async def fetch_user_data(connection, user_id: int):
    # Connection is automatically provided as first argument
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    return cursor.fetchone()

# Usage
user_data = await fetch_user_data(user_id=123)
```

### 5. Service Integration

```python
from core_modules.service_integration import get_service_integration
from core_modules.connection_management import ConnectionConfig

class MyService:
    def __init__(self):
        self.integration = get_service_integration("my_service")
        self.connection_manager = get_connection_manager()
    
    async def initialize(self):
        # Create connection pools during service startup
        await self.connection_manager.create_pool(
            pool_id="external_api",
            target="https://external-api.com",
            connection_type=ConnectionType.HTTP,
            config=ConnectionConfig(
                max_connections=20,
                health_check_interval=30.0
            )
        )
    
    @integration.service_endpoint()
    async def fetch_external_data(self, resource_id: str):
        async with self.connection_manager.get_connection("external_api") as conn:
            http_client = conn.connection
            response = await http_client.get(f"/api/resource/{resource_id}")
            return response.json()
```

## Connection Factories

### Built-in Factories

#### HTTP Factory
```python
from core_modules.connection_management import HTTPConnectionFactory

factory = HTTPConnectionFactory()
# Creates httpx.AsyncClient instances with connection pooling
```

#### gRPC Factory
```python
from core_modules.connection_management import GRPCConnectionFactory

factory = GRPCConnectionFactory()
# Creates grpc.aio.Channel instances
```

### Custom Factories

```python
from core_modules.connection_management import ConnectionFactory, ConnectionType

class DatabaseConnectionFactory(ConnectionFactory):
    async def create_connection(self, target: str, config: ConnectionConfig):
        # Create database connection
        import asyncpg
        return await asyncpg.connect(target)
    
    async def validate_connection(self, connection):
        # Check if connection is still valid
        try:
            await connection.execute("SELECT 1")
            return True
        except:
            return False
    
    async def health_check(self, connection):
        # Perform health check
        return await self.validate_connection(connection)
    
    def get_connection_type(self) -> ConnectionType:
        return ConnectionType.DATABASE

# Register custom factory
manager = get_connection_manager()
manager.register_factory(ConnectionType.DATABASE, DatabaseConnectionFactory())
```

## Health Monitoring

### Automatic Health Checks

Connection pools automatically perform health checks at configured intervals:

```python
config = ConnectionConfig(
    health_check_interval=60.0,      # Check every 60 seconds
    health_check_timeout=5.0,        # 5 second timeout for checks
    max_failed_health_checks=3       # Remove after 3 failed checks
)
```

### Connection Metrics

Each connection tracks detailed metrics:

```python
# Access connection metrics
async with pool.get_connection() as connection:
    metrics = connection.metrics
    
    print(f"Total uses: {metrics.total_uses}")
    print(f"Total errors: {metrics.total_errors}")
    print(f"Average response time: {metrics.average_response_time}")
    print(f"Last used: {metrics.last_used}")
    print(f"Failed health checks: {metrics.failed_health_checks}")
```

### Pool Statistics

```python
# Get pool statistics
stats = pool.get_statistics()

print(f"Total connections: {stats['total_connections']}")
print(f"Active connections: {stats['active_connections']}")
print(f"Idle connections: {stats['idle_connections']}")
print(f"Total uses: {stats['total_uses']}")
print(f"Total errors: {stats['total_errors']}")
print(f"Average response time: {stats['average_response_time']}")

# Get all pool statistics
all_stats = manager.get_all_statistics()
print(f"Total pools: {all_stats['total_pools']}")
```

## Connection Lifecycle

### Connection States

- **IDLE**: Connection is available for use
- **ACTIVE**: Connection is currently being used
- **CONNECTING**: Connection is being established
- **DISCONNECTED**: Connection lost, attempting reconnection
- **FAILED**: Connection failed and marked for removal
- **CLOSED**: Connection has been closed

### Lifecycle Management

```python
# Connections are automatically managed
async with pool.get_connection() as connection:
    # Connection state: ACTIVE
    # Use connection here
    pass
# Connection state: IDLE (returned to pool)

# Pool cleanup
await pool.close()  # Closes all connections
```

## Error Handling and Recovery

### Automatic Reconnection

```python
# Connections automatically reconnect on failure
config = ConnectionConfig(
    retry_config=RetryConfig(
        max_attempts=5,
        strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
        base_delay=1.0,
        max_delay=60.0
    )
)
```

### Error Handling

```python
try:
    async with pool.get_connection() as connection:
        # Use connection
        result = await some_operation(connection.connection)
except ConnectionError as e:
    # Handle connection-specific errors
    logger.error(f"Connection error: {e}")
except Exception as e:
    # Handle other errors
    logger.error(f"Operation error: {e}")
```

## Performance Optimization

### Pool Sizing

```python
# Optimize pool size based on usage patterns
config = ConnectionConfig(
    min_connections=2,        # Always keep 2 connections ready
    max_connections=50,       # Allow up to 50 concurrent connections
    max_idle_connections=10   # Keep up to 10 idle connections
)
```

### Connection Reuse

```python
# Connections are automatically reused
for i in range(100):
    async with pool.get_connection() as connection:
        # Same connection may be reused across iterations
        await perform_operation(connection.connection)
```

### Timeout Configuration

```python
config = ConnectionConfig(
    connection_timeout=10.0,  # Fast connection establishment
    idle_timeout=300.0,       # Keep connections for 5 minutes
    max_lifetime=3600.0       # Replace connections after 1 hour
)
```

## Monitoring and Observability

### Health Check Endpoint

```python
from fastapi import FastAPI

app = FastAPI()

@app.get("/health/connections")
async def connection_health():
    manager = get_connection_manager()
    stats = manager.get_all_statistics()
    
    health_status = {
        "healthy": True,
        "pools": {}
    }
    
    for pool_id, pool_stats in stats["pools"].items():
        pool_healthy = (
            pool_stats["total_connections"] > 0 and
            pool_stats["total_errors"] / max(pool_stats["total_uses"], 1) < 0.1
        )
        
        health_status["pools"][pool_id] = {
            "healthy": pool_healthy,
            "connections": pool_stats["total_connections"],
            "error_rate": pool_stats["total_errors"] / max(pool_stats["total_uses"], 1)
        }
        
        if not pool_healthy:
            health_status["healthy"] = False
    
    return health_status
```

### Metrics Collection

```python
# Collect metrics for monitoring systems
def collect_connection_metrics():
    manager = get_connection_manager()
    stats = manager.get_all_statistics()
    
    metrics = []
    for pool_id, pool_stats in stats["pools"].items():
        metrics.extend([
            f"connection_pool_total_connections{{pool=\"{pool_id}\"}} {pool_stats['total_connections']}",
            f"connection_pool_active_connections{{pool=\"{pool_id}\"}} {pool_stats['active_connections']}",
            f"connection_pool_idle_connections{{pool=\"{pool_id}\"}} {pool_stats['idle_connections']}",
            f"connection_pool_total_uses{{pool=\"{pool_id}\"}} {pool_stats['total_uses']}",
            f"connection_pool_total_errors{{pool=\"{pool_id}\"}} {pool_stats['total_errors']}",
            f"connection_pool_avg_response_time{{pool=\"{pool_id}\"}} {pool_stats['average_response_time']}"
        ])
    
    return "\n".join(metrics)
```

## Best Practices

### 1. Pool Configuration

- Set appropriate pool sizes based on expected load
- Use health checks for long-lived connections
- Configure timeouts based on service characteristics
- Monitor pool statistics regularly

### 2. Connection Usage

- Always use context managers (`async with`) for connections
- Update connection metrics for monitoring
- Handle connection errors gracefully
- Don't hold connections longer than necessary

### 3. Service Integration

- Create pools during service initialization
- Close pools during service shutdown
- Use service-specific pool configurations
- Integrate with service health checks

### 4. Error Handling

- Implement retry logic for transient failures
- Log connection errors with context
- Monitor error rates and patterns
- Have fallback strategies for connection failures

### 5. Performance

- Reuse connections when possible
- Monitor connection pool efficiency
- Adjust pool sizes based on usage patterns
- Use appropriate timeout values

## Testing

### Unit Testing

```python
import pytest
from core_modules.connection_management import ConnectionConfig, get_connection_manager

@pytest.mark.asyncio
async def test_connection_pool():
    manager = get_connection_manager()
    
    # Create test pool
    pool = await manager.create_pool(
        "test_pool",
        "http://httpbin.org",
        ConnectionType.HTTP,
        ConnectionConfig(max_connections=2)
    )
    
    # Test connection acquisition
    async with pool.get_connection() as connection:
        assert connection is not None
        assert connection.state.value == "active"
    
    # Cleanup
    await manager.close_pool("test_pool")
```

### Integration Testing

Use the provided test script:
```bash
cd tests
python test_connection_management.py
```

### Load Testing

```python
async def load_test_connections():
    """Test connection pool under load"""
    manager = get_connection_manager()
    pool = await manager.create_pool(
        "load_test_pool",
        "http://httpbin.org",
        ConnectionType.HTTP,
        ConnectionConfig(max_connections=10)
    )
    
    async def make_request():
        async with pool.get_connection() as connection:
            # Simulate work
            await asyncio.sleep(0.1)
            return True
    
    # Run 100 concurrent requests
    tasks = [make_request() for _ in range(100)]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    successful = sum(1 for r in results if r is True)
    print(f"Successful requests: {successful}/100")
    
    await manager.close_pool("load_test_pool")
```

## Troubleshooting

### Common Issues

1. **Connection Pool Exhaustion**
   - Increase `max_connections`
   - Check for connection leaks
   - Monitor connection usage patterns

2. **High Connection Errors**
   - Check target service health
   - Adjust timeout values
   - Review retry configuration

3. **Poor Performance**
   - Optimize pool sizes
   - Check connection reuse
   - Monitor response times

4. **Memory Usage**
   - Monitor idle connections
   - Adjust `max_idle_connections`
   - Check connection cleanup

### Debug Mode

Enable debug logging for detailed connection information:

```python
import logging
logging.getLogger("connection_management").setLevel(logging.DEBUG)
```

### Statistics Monitoring

Regularly monitor connection statistics:

```python
# Monitor pool health
stats = manager.get_all_statistics()
for pool_id, pool_stats in stats["pools"].items():
    error_rate = pool_stats["total_errors"] / max(pool_stats["total_uses"], 1)
    if error_rate > 0.1:  # More than 10% errors
        print(f"High error rate in pool {pool_id}: {error_rate:.2%}")
```

## Future Enhancements

1. **Advanced Load Balancing**: Multiple target support with load balancing
2. **Circuit Breaker Integration**: Automatic circuit breaking for failing services
3. **Connection Warming**: Pre-warm connections based on usage patterns
4. **Dynamic Scaling**: Automatic pool size adjustment based on load
5. **Distributed Coordination**: Coordinate connection pools across service instances

## Conclusion

The AURA Connection Pooling and Management System provides a robust foundation for efficient and reliable inter-service communication. By implementing proper connection pooling, health monitoring, and automatic recovery, services can achieve better performance, reliability, and resource utilization while maintaining comprehensive observability into connection usage patterns.