# Design Document

## Overview

This document outlines the design for integrating Docker Desktop's MCP (Model Context Protocol) Server with AURA's containerized microservices architecture. The integration will enable AURA to gain self-awareness of its own containerized services and manage Docker resources from within its container environment.

## Architecture

### High-Level Architecture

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
        subgraph "New Components"
            DMI[Docker MCP Integration Service]
            DMA[Docker MCP Adapter]
        end
        
        subgraph "Existing AURA Services"
            WS[Web Server]
            LLM[LLM Service]
            KG[Knowledge Service]
            MEM[Memory Service]
        end
        
        DMI --> DMA
        DMA -.->|MCP Protocol| MCP
        DMI -.->|Docker Socket| DS
        
        WS --> DMI
        LLM --> DMI
        KG --> DMI
        MEM --> DMI
    end
    
    subgraph "Configuration"
        ENV[Environment Variables]
        VOL[Docker Volumes]
        NET[Docker Networks]
    end
    
    ENV --> DMI
    VOL --> DMI
    NET --> DMI
```

### Component Architecture

```mermaid
graph LR
    subgraph "Docker MCP Integration Service"
        API[REST API Layer]
        CORE[Core Integration Logic]
        DISC[Discovery Engine]
        CONN[Connection Manager]
        CACHE[Response Cache]
        
        API --> CORE
        CORE --> DISC
        CORE --> CONN
        CORE --> CACHE
    end
    
    subgraph "External Interfaces"
        MCP_IF[MCP Server Interface]
        DOCKER_IF[Docker Socket Interface]
        GRPC_IF[gRPC Interface]
    end
    
    CONN --> MCP_IF
    CONN --> DOCKER_IF
    API --> GRPC_IF
```

## Components and Interfaces

### 1. Docker MCP Integration Service

**Purpose**: Central service that manages Docker MCP Server connections and provides Docker information to other AURA services.

**Key Responsibilities**:
- Discover and connect to Docker Desktop's MCP Server
- Maintain persistent connections with fallback mechanisms
- Provide REST and gRPC APIs for Docker operations
- Cache frequently accessed Docker information
- Handle authentication and security for container-to-host communication

**Interfaces**:
- REST API: `/v1/docker/containers`, `/v1/docker/images`, `/v1/docker/networks`
- gRPC API: `DockerMCPService` with methods for container management
- Internal API: Integration with AURA's existing service mesh

### 2. Docker MCP Adapter

**Purpose**: Protocol adapter that translates between AURA's internal APIs and Docker's MCP Server protocol.

**Key Responsibilities**:
- Handle MCP protocol communication
- Translate Docker API responses to AURA's data models
- Manage MCP session lifecycle and reconnection logic
- Implement rate limiting and error handling for MCP calls

**Interfaces**:
- MCP Client Interface: Connects to Docker Desktop's MCP Server
- Internal Adapter Interface: Used by Docker MCP Integration Service

### 3. Discovery Engine

**Purpose**: Automatically discovers Docker Desktop installations and MCP Server availability.

**Key Responsibilities**:
- Detect Docker socket availability from within containers
- Probe for MCP Server endpoints and capabilities
- Validate Docker Desktop version compatibility
- Monitor Docker environment changes

### 4. Connection Manager

**Purpose**: Manages connections to Docker services with resilience and security.

**Key Responsibilities**:
- Establish secure connections to MCP Server from containers
- Handle Docker socket mounting and permissions
- Implement connection pooling and retry logic
- Monitor connection health and automatic reconnection

## Data Models

### Container Information Model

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

interface ResourceMetrics {
  cpuPercent: number;
  memoryUsage: number;
  memoryLimit: number;
  networkIO: NetworkIO;
  diskIO: DiskIO;
}

interface NetworkInfo {
  name: string;
  ipAddress: string;
  gateway: string;
  subnet: string;
}
```

### MCP Response Model

```typescript
interface MCPResponse<T> {
  success: boolean;
  data?: T;
  error?: MCPError;
  timestamp: Date;
  requestId: string;
}

interface MCPError {
  code: string;
  message: string;
  details?: Record<string, any>;
}
```

## Error Handling

### Error Categories

1. **Connection Errors**
   - Docker socket not available
   - MCP Server unreachable
   - Authentication failures

2. **Protocol Errors**
   - MCP protocol version mismatch
   - Invalid MCP requests/responses
   - Timeout errors

3. **Permission Errors**
   - Insufficient Docker permissions
   - Container isolation violations
   - Security policy violations

### Error Handling Strategy

```mermaid
graph TD
    ERR[Error Occurs] --> TYPE{Error Type}
    
    TYPE -->|Connection| CONN_HANDLE[Connection Handler]
    TYPE -->|Protocol| PROT_HANDLE[Protocol Handler]
    TYPE -->|Permission| PERM_HANDLE[Permission Handler]
    
    CONN_HANDLE --> RETRY[Retry with Backoff]
    CONN_HANDLE --> FALLBACK[Use Docker Socket Fallback]
    
    PROT_HANDLE --> VALIDATE[Validate Request]
    PROT_HANDLE --> DOWNGRADE[Protocol Downgrade]
    
    PERM_HANDLE --> LOG[Log Security Event]
    PERM_HANDLE --> DEGRADE[Graceful Degradation]
    
    RETRY --> SUCCESS{Success?}
    FALLBACK --> SUCCESS
    VALIDATE --> SUCCESS
    DOWNGRADE --> SUCCESS
    DEGRADE --> SUCCESS
    
    SUCCESS -->|Yes| CONTINUE[Continue Operation]
    SUCCESS -->|No| ALERT[Alert User]
```

## Testing Strategy

### Unit Tests
- Docker MCP Adapter protocol handling
- Connection Manager resilience
- Discovery Engine detection logic
- Data model serialization/deserialization

### Integration Tests
- End-to-end MCP Server communication
- Docker socket integration from containers
- AURA service integration
- Error handling and recovery scenarios

### Container Tests
- Docker-in-Docker test scenarios
- Container networking validation
- Volume mounting and permissions
- Multi-container orchestration tests

### Security Tests
- Container escape prevention
- Authentication and authorization
- Network isolation validation
- Privilege escalation prevention

## Security Considerations

### Container Security
- Run Docker MCP Integration Service with minimal privileges
- Use read-only root filesystem where possible
- Implement proper secret management for MCP authentication
- Validate all Docker socket operations

### Network Security
- Encrypt MCP Server communications
- Implement proper firewall rules for container-to-host communication
- Use Docker's built-in network isolation
- Monitor and log all Docker API calls

### Data Security
- Encrypt sensitive Docker information at rest
- Implement proper access controls for Docker data
- Sanitize Docker logs before storage
- Secure handling of container secrets and environment variables

## Deployment Architecture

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

### Configuration Management

```yaml
# docker_mcp_config.yaml
docker_mcp:
  server:
    url: "http://host.docker.internal:3000"
    timeout: 30
    retry_attempts: 3
    retry_delay: 5
  
  discovery:
    enabled: true
    interval: 60
    docker_socket_paths:
      - "/var/run/docker.sock"
      - "/var/run/docker.sock.raw"
  
  cache:
    enabled: true
    ttl: 300
    max_size: 1000
  
  security:
    enable_tls: true
    verify_certificates: true
    max_connections: 10
```

## Performance Considerations

### Caching Strategy
- Cache frequently accessed container information
- Implement intelligent cache invalidation
- Use Redis for distributed caching across AURA services
- Cache MCP Server responses with appropriate TTL

### Connection Optimization
- Use connection pooling for MCP Server connections
- Implement request batching for bulk operations
- Use WebSocket connections for real-time updates
- Optimize Docker socket communication

### Resource Management
- Monitor memory usage of cached Docker data
- Implement resource limits for Docker MCP Integration Service
- Use streaming for large Docker log responses
- Optimize container discovery frequency

## Monitoring and Observability

### Metrics
- MCP Server connection status and latency
- Docker API call success/failure rates
- Container discovery and update frequencies
- Cache hit/miss ratios
- Resource usage of Docker MCP Integration Service

### Logging
- All MCP Server interactions
- Docker socket operations
- Container lifecycle events
- Security-related events
- Performance metrics and alerts

### Health Checks
- MCP Server connectivity
- Docker socket availability
- Container service health
- Integration service responsiveness

---

This design provides a comprehensive approach to integrating Docker Desktop's MCP Server with AURA's containerized architecture while maintaining security, performance, and reliability.