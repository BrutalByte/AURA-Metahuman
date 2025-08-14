# Docker MCP Integration Service

The Docker MCP Integration Service enables AURA to gain self-awareness of its containerized environment and manage Docker resources through Docker Desktop's Model Context Protocol (MCP) Server. This service provides container lifecycle management, resource monitoring, and intelligent caching capabilities.

## Overview

The Docker MCP Integration Service bridges AURA's containerized microservices with Docker Desktop's MCP Server, enabling:

- **Container Self-Awareness**: AURA can discover and monitor its own containerized services
- **Resource Management**: Monitor and manage Docker containers, images, and networks
- **Intelligent Caching**: High-performance caching with event-based invalidation
- **Dual Protocol Support**: Both MCP Server integration and direct Docker socket access
- **Performance Monitoring**: Comprehensive metrics collection for Docker operations

## Architecture

```mermaid
graph TB
    subgraph "Host System"
        DD[Docker Desktop]
        MCP[MCP Server]
        DS[Docker Socket]
        DD --> MCP
        DD --> DS
    end
    
    subgraph "AURA Container Network"
        subgraph "Docker MCP Integration Service"
            API[REST API Layer]
            GRPC[gRPC Service]
            CORE[Core Integration Logic]
            DISC[Discovery Engine]
            CONN[Connection Manager]
            CACHE[Intelligent Cache]
            METRICS[Performance Monitor]
        end
        
        subgraph "Other AURA Services"
            WS[Web Server]
            LLM[LLM Service]
            HEALTH[Health Monitor]
        end
        
        API --> CORE
        GRPC --> CORE
        CORE --> DISC
        CORE --> CONN
        CORE --> CACHE
        CORE --> METRICS
        
        CONN -.->|MCP Protocol| MCP
        CONN -.->|Docker Socket| DS
        
        WS --> API
        LLM --> GRPC
        HEALTH --> API
    end
```

## Implementation Status

> **Current Development Focus**: Monitoring and observability implementation (Task 11) is now the primary focus, with comprehensive testing suite completed and production deployment preparation underway.

### Phase 1: Core Infrastructure ✅ Complete

#### Task 1: Project Structure and Interfaces ✅
- ✅ Directory structure for Docker MCP integration service
- ✅ Core interfaces and data models for Docker container information
- ✅ Basic service configuration and environment handling

#### Task 2: Docker Environment Discovery ✅
- ✅ **Docker Socket Detection**: Automatic detection from within containers
- ✅ **Docker Daemon Compatibility**: Version detection and validation
- ✅ **MCP Server Discovery**: Endpoint discovery logic for Docker Desktop
- ✅ **Health Checks**: MCP Server availability and capability detection

#### Task 3: MCP Protocol Adapter ✅
- ✅ **MCP Client Handler**: Full protocol client implementation
- ✅ **Message Serialization**: MCP message handling and deserialization
- ✅ **Session Management**: Authentication and connection lifecycle
- ✅ **Translation Layer**: Docker API to MCP protocol translation
- ✅ **Error Mapping**: Comprehensive error handling between protocols

#### Task 4: Connection Management ✅
- ✅ **Connection Pooling**: Efficient MCP Server connection management
- ✅ **Resilience**: Automatic reconnection with exponential backoff
- ✅ **Health Monitoring**: Connection health checks and failover
- ✅ **Docker Socket Integration**: Secure fallback communication

#### Task 5: Core Service Implementation ✅
- ✅ **REST API Endpoints**: Complete container, image, and network APIs
- ✅ **gRPC Service Interface**: Docker container management methods
- ✅ **Service Integration**: Ready for AURA service consumption

#### Task 6: Performance Optimization ✅
- ✅ **Intelligent Caching**: Event-based cache invalidation
- ✅ **Performance Monitoring**: MCP communication latency tracking
- ✅ **Resource Monitoring**: Docker API success rates and metrics
- 🚧 **Cache Persistence**: Recovery mechanisms (partial implementation)

#### Task 10: Comprehensive Testing Suite ✅
- ✅ **Unit Tests**: Core component testing for MCP protocol adapter
- ✅ **Integration Tests**: End-to-end MCP Server communication testing
- ✅ **Docker Socket Tests**: Connection management and resilience testing
- ✅ **Security Tests**: Container isolation and permission validation
- ✅ **Performance Tests**: MCP Server communication latency benchmarks
- ✅ **Load Tests**: Concurrent Docker operations stress testing

### Phase 2: Advanced Integration ✅ Core Complete

#### Tasks 7-10: Advanced Features ✅ Complete
- ✅ **Knowledge Graph Integration**: Store container topology in Neo4j
- ✅ **Memory Service Integration**: Vector storage for container events
- ✅ **LLM Integration**: Natural language Docker command processing
- ✅ **Security & Access Control**: TLS encryption, authentication, and audit logging
- ✅ **Configuration Management**: Environment-specific settings and validation
- ✅ **Comprehensive Testing**: Unit, integration, security, and performance tests

#### Tasks 11-13: Monitoring and Production 🚧 In Progress
- 🚧 **Monitoring & Observability**: Health checks, structured logging, and debugging tools (in progress)
- ⏳ **Web UI Integration**: React components for container management
- ⏳ **Production Deployment**: Hardened configuration and automation

## API Reference

### REST API Endpoints

#### Container Operations
```http
GET /v1/docker/containers
GET /v1/docker/containers/{id}
POST /v1/docker/containers/{id}/start
POST /v1/docker/containers/{id}/stop
POST /v1/docker/containers/{id}/restart
DELETE /v1/docker/containers/{id}
```

#### Image Operations
```http
GET /v1/docker/images
GET /v1/docker/images/{id}
DELETE /v1/docker/images/{id}
POST /v1/docker/images/pull
```

#### Network Operations
```http
GET /v1/docker/networks
GET /v1/docker/networks/{id}
POST /v1/docker/networks
DELETE /v1/docker/networks/{id}
```

#### Health and Metrics
```http
GET /health
GET /metrics
GET /v1/docker/stats
```

### gRPC Service Interface

```protobuf
service DockerMCPService {
  rpc ListContainers(ListContainersRequest) returns (ListContainersResponse);
  rpc GetContainer(GetContainerRequest) returns (GetContainerResponse);
  rpc StartContainer(StartContainerRequest) returns (StartContainerResponse);
  rpc StopContainer(StopContainerRequest) returns (StopContainerResponse);
  rpc RestartContainer(RestartContainerRequest) returns (RestartContainerResponse);
  rpc GetContainerLogs(GetContainerLogsRequest) returns (stream LogEntry);
  rpc GetContainerStats(GetContainerStatsRequest) returns (stream ContainerStats);
}
```

## Data Models

### Container Information
```typescript
interface ContainerInfo {
  id: string;
  name: string;
  image: string;
  status: 'running' | 'stopped' | 'paused' | 'restarting';
  ports: PortMapping[];
  networks: NetworkInfo[];
  volumes: VolumeMount[];
  labels: Record<string, string>;
  createdAt: Date;
  startedAt?: Date;
  isAuraService: boolean;
  serviceType?: 'llm' | 'speech' | 'memory' | 'knowledge' | 'search' | 'avatar' | 'web';
  resourceUsage: ResourceMetrics;
}
```

### Resource Metrics
```typescript
interface ResourceMetrics {
  cpuPercent: number;
  memoryUsage: number;
  memoryLimit: number;
  networkIO: NetworkIO;
  diskIO: DiskIO;
  timestamp: Date;
}
```

## Configuration

### Environment Variables
```bash
# MCP Server Configuration
MCP_SERVER_URL=http://host.docker.internal:3000
MCP_SERVER_TIMEOUT=30
MCP_SERVER_RETRY_ATTEMPTS=3

# Docker Socket Configuration
DOCKER_SOCKET_PATH=/var/run/docker.sock
DOCKER_API_VERSION=1.41

# Service Configuration
DOCKER_MCP_SERVICE_PORT=8096
DOCKER_MCP_CACHE_TTL=300
DOCKER_MCP_CACHE_SIZE=1000

# Logging
LOG_LEVEL=INFO
ENABLE_DEBUG_LOGGING=false
```

### Docker Compose Integration
```yaml
services:
  docker-mcp-integration:
    build: ./services/docker_mcp_integration
    ports:
      - "${DOCKER_MCP_PORT:-8096}:8096"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - docker_mcp_cache:/app/cache
    environment:
      - DOCKER_MCP_SERVICE_PORT=8096
      - MCP_SERVER_URL=${MCP_SERVER_URL:-http://host.docker.internal:3000}
      - DOCKER_SOCKET_PATH=/var/run/docker.sock
      - LOG_LEVEL=${LOG_LEVEL:-INFO}
    depends_on:
      - aura_web_server
    networks:
      - aura_internal
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp
```

## Usage Examples

### Python Client Example
```python
import requests
import json

# Get all containers
response = requests.get('http://localhost:8096/v1/docker/containers')
containers = response.json()

# Filter AURA services
aura_services = [c for c in containers if c.get('isAuraService', False)]

# Start a stopped container
container_id = "abc123"
requests.post(f'http://localhost:8096/v1/docker/containers/{container_id}/start')
```

### gRPC Client Example
```python
import grpc
from protos import docker_pb2, docker_pb2_grpc

# Create gRPC channel
channel = grpc.insecure_channel('localhost:8096')
stub = docker_pb2_grpc.DockerMCPServiceStub(channel)

# List containers
request = docker_pb2.ListContainersRequest()
response = stub.ListContainers(request)

for container in response.containers:
    print(f"Container: {container.name} - Status: {container.status}")
```

## Performance Features

### Intelligent Caching
- **Event-Based Invalidation**: Cache automatically updates on Docker events
- **Selective Caching**: Frequently accessed data cached with appropriate TTL
- **Memory Management**: Configurable cache size limits and cleanup
- **Cache Metrics**: Hit/miss ratios and performance monitoring

### Connection Management
- **Connection Pooling**: Efficient reuse of MCP Server connections
- **Health Monitoring**: Automatic detection of connection issues
- **Failover Support**: Seamless fallback to Docker socket when MCP unavailable
- **Retry Logic**: Exponential backoff for transient failures

### Performance Monitoring
- **Latency Tracking**: MCP Server communication response times
- **Success Rates**: Docker API call success/failure statistics
- **Resource Usage**: Service memory and CPU utilization
- **Cache Performance**: Cache hit rates and invalidation frequency

## Security Considerations

### Container Security
- **Minimal Privileges**: Service runs with read-only Docker socket access
- **Network Isolation**: Proper Docker network segmentation
- **Secret Management**: Secure handling of MCP authentication
- **Input Validation**: All Docker API inputs validated and sanitized

### Communication Security
- **TLS Support**: Encrypted MCP Server communications (Phase 2)
- **Authentication**: Proper MCP Server authentication handling
- **Audit Logging**: All Docker operations logged for security review
- **Access Control**: Role-based access to Docker operations (Phase 2)

## Troubleshooting

### Common Issues

#### MCP Server Connection Failed
```bash
# Check MCP Server availability
curl http://host.docker.internal:3000/health

# Verify Docker Desktop is running
docker version

# Check service logs
docker-compose logs docker-mcp-integration
```

#### Docker Socket Permission Denied
```bash
# Verify socket mounting
docker-compose exec docker-mcp-integration ls -la /var/run/docker.sock

# Check Docker daemon status
systemctl status docker
```

#### Cache Performance Issues
```bash
# Monitor cache metrics
curl http://localhost:8096/metrics | grep cache

# Clear cache if needed
curl -X POST http://localhost:8096/v1/docker/cache/clear
```

### Debug Mode
Enable debug logging for detailed troubleshooting:
```bash
export LOG_LEVEL=DEBUG
export ENABLE_DEBUG_LOGGING=true
docker-compose restart docker-mcp-integration
```

## Development

### Local Development Setup
```bash
# Clone and setup
git clone <repo-url>
cd services/docker_mcp_integration

# Install dependencies
pip install -r requirements.txt

# Run tests
pytest tests/

# Start development server
python main.py --dev
```

### Testing
```bash
# Unit tests
pytest tests/unit/

# Integration tests (requires Docker)
pytest tests/integration/

# Performance tests
pytest tests/performance/
```

## Roadmap

### Phase 2 Features (In Progress)
- **Monitoring & Observability**: Health check endpoints, structured logging, debugging tools (in progress)
- **Web UI Components**: React-based container management interface (planned)
- **Production Hardening**: Security scanning, deployment automation (planned)

### Future Enhancements
- **Multi-Host Support**: Manage containers across multiple Docker hosts
- **Kubernetes Integration**: Extend support to Kubernetes clusters
- **Advanced Analytics**: Container performance analysis and optimization
- **Auto-Scaling**: Intelligent container scaling based on metrics

---

The Docker MCP Integration Service represents a significant step toward AURA's self-awareness and autonomous operation capabilities. Phase 1 provides a solid foundation for container management, while Phase 2 will add advanced AI-driven features and production-ready security.