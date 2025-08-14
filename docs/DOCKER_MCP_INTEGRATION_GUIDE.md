# AURA Docker MCP Integration - Complete Guide

## Overview

The AURA Docker MCP Integration provides seamless container management capabilities through the Model Context Protocol (MCP). This integration allows AURA to interact with Docker containers, manage services, and provide intelligent container orchestration through both direct Docker API access and MCP server communication.

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Installation and Setup](#installation-and-setup)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [Web UI Components](#web-ui-components)
- [Chat Integration](#chat-integration)
- [Troubleshooting](#troubleshooting)
- [Development Guide](#development-guide)

## Architecture Overview

### System Components

```
┌─────────────────────────────────────────────────────────────┐
│                    AURA Web Interface                       │
│  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────┐ │
│  │ Docker Dashboard│  │ Container Mgmt  │  │ Chat Commands│ │
│  └─────────────────┘  └─────────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│                Docker MCP Integration Service               │
│  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────┐ │
│  │ MCP Protocol    │  │ Docker API      │  │ Health       │ │
│  │ Adapter         │  │ Client          │  │ Monitoring   │ │
│  └─────────────────┘  └─────────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│                    External Services                        │
│  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────┐ │
│  │ Docker Desktop  │  │ Docker Engine   │  │ MCP Server   │ │
│  │ MCP Server      │  │                 │  │              │ │
│  └─────────────────┘  └─────────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

### Key Features

- **Dual Access Mode**: Direct Docker API and MCP server communication
- **Real-time Monitoring**: WebSocket-based container status updates
- **Intelligent Caching**: Performance optimization with cache invalidation
- **Health Integration**: Integration with AURA's health monitoring system
- **Chat Commands**: Natural language Docker commands through chat interface
- **Web Dashboard**: Comprehensive container management UI

## Installation and Setup

### Prerequisites

- Docker Engine 20.10+ or Docker Desktop
- Python 3.10+
- Node.js 16+ (for web UI)
- AURA Health Monitoring Service

### Docker MCP Server Setup

1. **Install Docker Desktop with MCP Support**:
```bash
# Ensure Docker Desktop is running with MCP server enabled
docker --version
```

2. **Verify MCP Server Availability**:
```bash
# Check if MCP server is accessible
curl -X POST http://localhost:3000/mcp/ping
```

### Service Installation

1. **Install Python Dependencies**:
```bash
cd services/docker_mcp_integration
pip install -r requirements.txt
```

2. **Configure Environment**:
```bash
cp .env.example .env
# Edit .env with your configuration
```

3. **Start the Service**:
```bash
python main.py
```

### Docker Compose Setup

Add to your `docker-compose.yml`:

```yaml
services:
  docker-mcp-integration:
    build: ./services/docker_mcp_integration
    container_name: aura-docker-mcp-integration
    ports:
      - "8099:8099"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
    environment:
      - DOCKER_HOST=unix:///var/run/docker.sock
      - MCP_SERVER_URL=http://host.docker.internal:3000
      - HEALTH_MONITORING_URL=http://health-monitoring:8096
    depends_on:
      - health-monitoring
    networks:
      - aura-network
```

## Configuration

### Environment Variables

```bash
# Docker Configuration
DOCKER_HOST=unix:///var/run/docker.sock
DOCKER_API_VERSION=1.41

# MCP Server Configuration
MCP_SERVER_URL=http://localhost:3000
MCP_SERVER_TIMEOUT=30
MCP_RECONNECT_INTERVAL=5

# Service Configuration
SERVICE_PORT=8099
SERVICE_HOST=0.0.0.0
DEBUG_MODE=false

# Health Monitoring Integration
HEALTH_MONITORING_URL=http://localhost:8096
HEALTH_CHECK_INTERVAL=30

# Caching Configuration
CACHE_TTL=300
CACHE_MAX_SIZE=1000

# WebSocket Configuration
WEBSOCKET_PORT=8100
WEBSOCKET_HEARTBEAT_INTERVAL=30
```

### Configuration File

Create `config/docker_mcp_config.yaml`:

```yaml
docker:
  host: "unix:///var/run/docker.sock"
  api_version: "1.41"
  timeout: 30
  
mcp:
  server_url: "http://localhost:3000"
  timeout: 30
  reconnect_interval: 5
  max_retries: 3
  
service:
  port: 8099
  host: "0.0.0.0"
  debug: false
  
health_monitoring:
  url: "http://localhost:8096"
  check_interval: 30
  
caching:
  enabled: true
  ttl: 300
  max_size: 1000
  
websocket:
  port: 8100
  heartbeat_interval: 30
  max_connections: 100
  
logging:
  level: "INFO"
  format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
  file: "logs/docker_mcp_integration.log"
```

## API Reference

### Container Management

#### GET /v1/docker/containers

Get list of all containers.

**Response:**
```json
{
  "containers": [
    {
      "id": "container123",
      "name": "aura-llm-service",
      "image": "aura/llm-service:latest",
      "status": "running",
      "ports": [
        {
          "private_port": 8080,
          "public_port": 8080,
          "type": "tcp"
        }
      ],
      "networks": ["aura-network"],
      "is_aura_service": true,
      "service_type": "llm",
      "created_at": "2024-01-20T10:00:00Z",
      "started_at": "2024-01-20T10:01:00Z",
      "resource_usage": {
        "cpu_percent": 25.5,
        "memory_usage": 134217728,
        "memory_limit": 268435456
      }
    }
  ],
  "total_count": 5,
  "running_count": 3,
  "aura_services_count": 2
}
```

#### POST /v1/docker/containers/{container_id}/start

Start a container.

**Response:**
```json
{
  "success": true,
  "message": "Container started successfully",
  "container_id": "container123"
}
```

#### POST /v1/docker/containers/{container_id}/stop

Stop a container.

#### POST /v1/docker/containers/{container_id}/restart

Restart a container.

#### GET /v1/docker/containers/{container_id}/logs

Get container logs.

**Query Parameters:**
- `tail`: Number of lines to return (default: 100)
- `since`: Timestamp to start from
- `follow`: Stream logs (boolean)

**Response:**
```json
{
  "logs": [
    {
      "timestamp": "2024-01-20T10:05:00Z",
      "message": "Service started successfully",
      "stream": "stdout"
    }
  ]
}
```

### MCP Integration

#### GET /v1/mcp/connection

Get MCP server connection status.

**Response:**
```json
{
  "status": "connected",
  "server_url": "http://localhost:3000",
  "server_version": "1.0.0",
  "connection_time": "2024-01-20T10:00:00Z",
  "last_heartbeat": "2024-01-20T10:05:00Z",
  "capabilities": ["containers", "images", "networks"]
}
```

#### POST /v1/mcp/reconnect

Reconnect to MCP server.

**Response:**
```json
{
  "success": true,
  "message": "Reconnected to MCP server",
  "connection_time": "2024-01-20T10:06:00Z"
}
```

### Discovery and Health

#### GET /v1/discovery/status

Get Docker environment discovery status.

**Response:**
```json
{
  "docker_available": true,
  "docker_version": "24.0.7",
  "docker_socket_path": "/var/run/docker.sock",
  "mcp_server_available": true,
  "mcp_server_url": "http://localhost:3000",
  "last_discovery": "2024-01-20T10:00:00Z",
  "discovery_interval": 60
}
```

#### POST /v1/discovery/refresh

Refresh discovery status.

### WebSocket Events

Connect to `ws://localhost:8100/ws` for real-time updates.

**Event Types:**

1. **container_status_update**:
```json
{
  "type": "container_status_update",
  "container_id": "container123",
  "status": "running",
  "timestamp": "2024-01-20T10:05:00Z"
}
```

2. **mcp_connection_update**:
```json
{
  "type": "mcp_connection_update",
  "connected": true,
  "timestamp": "2024-01-20T10:05:00Z"
}
```

3. **health_status_update**:
```json
{
  "type": "health_status_update",
  "service": "docker-mcp-integration",
  "status": "healthy",
  "timestamp": "2024-01-20T10:05:00Z"
}
```

## Web UI Components

### Docker Dashboard

The main Docker management interface provides:

- **Container Overview**: Visual grid of all containers
- **Resource Monitoring**: Real-time CPU, memory, and network usage
- **MCP Connection Status**: Live connection monitoring
- **Quick Actions**: Start, stop, restart containers
- **Log Viewing**: Container log inspection

**Usage:**
```typescript
import DockerDashboard from './components/docker/DockerDashboard';

<DockerDashboard refreshInterval={10000} />
```

### Container Manager

Detailed container management with health monitoring integration:

- **Service Health**: Integration with AURA health monitoring
- **Recovery Status**: Display recovery operations in progress
- **Dependency Tracking**: Show service dependencies
- **Performance Metrics**: Detailed resource usage

**Usage:**
```typescript
import ContainerManager from './components/ContainerManager';

<ContainerManager />
```

### Docker Status Integration

Real-time status widget for main interface:

- **System Status**: Docker and MCP availability
- **Alert System**: Automatic problem detection
- **Compact Mode**: Space-efficient display
- **WebSocket Updates**: Real-time status changes

**Usage:**
```typescript
import DockerStatusIntegration from './components/docker/DockerStatusIntegration';

<DockerStatusIntegration 
  refreshInterval={30000} 
  showAlerts={true} 
  compact={false} 
/>
```

## Chat Integration

### Natural Language Commands

The Docker MCP Integration supports natural language commands through AURA's chat interface:

**Container Management:**
- "Show me all containers"
- "Start the LLM service"
- "Stop container aura-memory-service"
- "Restart all AURA services"
- "What's the status of the knowledge service?"

**System Information:**
- "Docker system status"
- "Show container resource usage"
- "List all Docker images"
- "Check MCP connection"

**Troubleshooting:**
- "Why is the LLM service not responding?"
- "Show logs for the memory service"
- "Restart failed containers"
- "Clean up unused Docker resources"

### Chat Integration Component

```typescript
import DockerChatIntegration from './components/docker/DockerChatIntegration';

<DockerChatIntegration 
  onSendMessage={(message) => sendToChat(message)}
  onCommandExecuted={(command, result) => handleResult(command, result)}
/>
```

### Command Categories

1. **Container Commands**: Start, stop, restart, status
2. **Image Commands**: List, pull, remove images
3. **Network Commands**: List, create networks
4. **System Commands**: Status, cleanup, information

## Troubleshooting

### Common Issues

#### 1. Docker Socket Permission Denied

**Error**: `Permission denied while trying to connect to Docker daemon socket`

**Solution**:
```bash
# Add user to docker group
sudo usermod -aG docker $USER

# Or run with appropriate permissions
sudo chmod 666 /var/run/docker.sock
```

#### 2. MCP Server Connection Failed

**Error**: `Failed to connect to MCP server`

**Solutions**:
1. Verify Docker Desktop is running with MCP enabled
2. Check MCP server URL configuration
3. Ensure network connectivity:
```bash
curl -X POST http://localhost:3000/mcp/ping
```

#### 3. Container Not Found

**Error**: `Container not found or not accessible`

**Solutions**:
1. Verify container exists: `docker ps -a`
2. Check container permissions
3. Refresh discovery: `POST /v1/discovery/refresh`

#### 4. WebSocket Connection Issues

**Error**: `WebSocket connection failed`

**Solutions**:
1. Check WebSocket port configuration
2. Verify firewall settings
3. Check browser WebSocket support

### Debug Mode

Enable debug mode for detailed logging:

```bash
export DEBUG_MODE=true
export LOG_LEVEL=DEBUG
```

### Health Check Endpoints

Monitor service health:

```bash
# Service health
curl http://localhost:8099/health

# Detailed health information
curl http://localhost:8099/health/detailed

# MCP connection health
curl http://localhost:8099/v1/mcp/connection
```

### Log Analysis

Check logs for issues:

```bash
# Service logs
tail -f logs/docker_mcp_integration.log

# Docker container logs
docker logs aura-docker-mcp-integration

# Filter for errors
grep ERROR logs/docker_mcp_integration.log
```

## Development Guide

### Project Structure

```
services/docker_mcp_integration/
├── main.py                 # Service entry point
├── requirements.txt        # Python dependencies
├── Dockerfile             # Container definition
├── config/
│   └── docker_mcp_config.yaml
├── src/
│   ├── mcp_client.py      # MCP protocol client
│   ├── docker_client.py   # Docker API client
│   ├── health_monitor.py  # Health monitoring
│   ├── websocket_server.py # WebSocket server
│   └── api/
│       ├── containers.py  # Container endpoints
│       ├── mcp.py        # MCP endpoints
│       └── discovery.py  # Discovery endpoints
├── tests/
│   ├── test_mcp_client.py
│   ├── test_docker_client.py
│   └── test_integration.py
└── docs/
    └── API.md
```

### Adding New Features

1. **New API Endpoint**:
```python
from fastapi import APIRouter

router = APIRouter(prefix="/v1/docker")

@router.get("/new-endpoint")
async def new_endpoint():
    return {"message": "New endpoint"}
```

2. **New MCP Command**:
```python
async def execute_mcp_command(command: str, params: dict):
    """Execute MCP command with parameters."""
    return await mcp_client.send_command(command, params)
```

3. **New WebSocket Event**:
```python
async def broadcast_event(event_type: str, data: dict):
    """Broadcast event to all connected clients."""
    await websocket_manager.broadcast({
        "type": event_type,
        "data": data,
        "timestamp": datetime.now().isoformat()
    })
```

### Testing

Run the test suite:

```bash
# Unit tests
python -m pytest tests/unit/

# Integration tests
python -m pytest tests/integration/

# All tests with coverage
python -m pytest --cov=src tests/
```

### Performance Optimization

1. **Caching Strategy**:
```python
from functools import lru_cache

@lru_cache(maxsize=128)
async def get_container_info(container_id: str):
    """Cached container information retrieval."""
    return await docker_client.get_container(container_id)
```

2. **Connection Pooling**:
```python
import aiohttp

async with aiohttp.ClientSession() as session:
    async with session.get(url) as response:
        return await response.json()
```

3. **Async Processing**:
```python
import asyncio

async def process_containers_concurrently(container_ids):
    """Process multiple containers concurrently."""
    tasks = [process_container(cid) for cid in container_ids]
    return await asyncio.gather(*tasks)
```

### Security Considerations

1. **Docker Socket Security**:
   - Use read-only mounts when possible
   - Implement proper access controls
   - Monitor socket access

2. **MCP Authentication**:
   - Implement token-based authentication
   - Use secure communication channels
   - Validate all MCP responses

3. **API Security**:
   - Implement rate limiting
   - Validate all inputs
   - Use HTTPS in production

### Monitoring and Metrics

1. **Performance Metrics**:
```python
import time
from prometheus_client import Counter, Histogram

REQUEST_COUNT = Counter('docker_mcp_requests_total', 'Total requests')
REQUEST_DURATION = Histogram('docker_mcp_request_duration_seconds', 'Request duration')

@REQUEST_DURATION.time()
async def timed_operation():
    REQUEST_COUNT.inc()
    # Operation code here
```

2. **Health Metrics**:
```python
async def collect_health_metrics():
    """Collect health metrics for monitoring."""
    return {
        "docker_available": await check_docker_availability(),
        "mcp_connected": await check_mcp_connection(),
        "container_count": await get_container_count(),
        "response_time": await measure_response_time()
    }
```

### Contributing

1. **Code Style**: Follow PEP 8 and use Black for formatting
2. **Testing**: Maintain >90% test coverage
3. **Documentation**: Update docs for all new features
4. **Performance**: Profile and optimize critical paths

### Deployment

1. **Production Configuration**:
```yaml
# docker-compose.prod.yml
services:
  docker-mcp-integration:
    image: aura/docker-mcp-integration:latest
    environment:
      - DEBUG_MODE=false
      - LOG_LEVEL=WARNING
    deploy:
      replicas: 2
      resources:
        limits:
          memory: 512M
          cpus: '0.5'
```

2. **Health Checks**:
```yaml
healthcheck:
  test: ["CMD", "curl", "-f", "http://localhost:8099/health"]
  interval: 30s
  timeout: 10s
  retries: 3
```

This comprehensive guide provides everything needed to understand, deploy, and extend the AURA Docker MCP Integration. For additional support, refer to the API documentation or contact the development team.