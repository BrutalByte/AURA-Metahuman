# Docker MCP Integration Service

This service provides integration between AURA and Docker Desktop's MCP (Model Context Protocol) Server, enabling AURA to gain self-awareness of its containerized environment and manage Docker resources through natural language interactions.

## Features

- **Docker Environment Discovery**: Automatically detects Docker Desktop and validates MCP Server availability
- **Container Self-Awareness**: Provides real-time information about AURA's own containerized services
- **MCP Protocol Integration**: Communicates with Docker Desktop's MCP Server for enhanced container management
- **Resource Management**: Enables starting, stopping, and monitoring of containers through AI interactions
- **Security**: Implements proper container-to-host communication with encryption and audit logging
- **AURA Integration**: Seamlessly integrates with existing AURA services (Knowledge Graph, Memory, LLM)

## Architecture

The service consists of several key components:

- **Service Manager**: Central orchestrator for all operations
- **Discovery Engine**: Automatically discovers Docker and MCP resources
- **MCP Adapter**: Handles MCP protocol communication
- **Connection Manager**: Manages Docker socket and MCP server connections
- **Cache Layer**: Provides intelligent caching for frequently accessed data
- **Integration Layer**: Connects with other AURA services

## Configuration

The service is configured through environment variables and configuration files:

### Environment Variables

- `DOCKER_MCP_SERVICE_PORT`: Service port (default: 8096)
- `DOCKER_SOCKET_PATH`: Docker socket path (default: /var/run/docker.sock)
- `MCP_SERVER_URL`: MCP server URL (default: http://host.docker.internal:3000)
- `MCP_AUTH_TOKEN`: MCP authentication token (optional)
- `LOG_LEVEL`: Logging level (default: INFO)

### Docker Compose Integration

```yaml
services:
  docker-mcp-integration:
    build: ./services/docker_mcp_integration
    ports:
      - "8096:8096"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
    environment:
      - DOCKER_MCP_SERVICE_PORT=8096
      - MCP_SERVER_URL=http://host.docker.internal:3000
      - LOG_LEVEL=INFO
    depends_on:
      - aura_web_server
    networks:
      - aura_internal
```

## API Endpoints

### Container Management

- `GET /v1/docker/containers` - List containers
- `GET /v1/docker/containers/{id}` - Get container details
- `POST /v1/docker/containers/{id}/start` - Start container
- `POST /v1/docker/containers/{id}/stop` - Stop container
- `POST /v1/docker/containers/{id}/restart` - Restart container
- `GET /v1/docker/containers/{id}/logs` - Get container logs
- `GET /v1/docker/containers/{id}/stats` - Get container statistics

### MCP Integration

- `GET /v1/mcp/connection` - Get MCP connection state
- `GET /v1/mcp/server` - Get MCP server information
- `POST /v1/mcp/reconnect` - Reconnect to MCP server

### Discovery

- `GET /v1/discovery/status` - Get discovery status
- `POST /v1/discovery/refresh` - Refresh discovery

### Health and Monitoring

- `GET /health` - Health check
- `GET /metrics` - Prometheus metrics
- `GET /status` - Detailed service status

## Development

### Prerequisites

- Python 3.11+
- Docker and Docker Desktop
- Access to Docker socket from containers

### Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your configuration
```

3. Run the service:
```bash
python main.py
```

### Testing

```bash
pytest tests/
```

## Security Considerations

- The service requires read-only access to the Docker socket
- All MCP communications are encrypted when TLS is enabled
- Container operations are logged for audit purposes
- Proper container isolation is maintained
- Authentication tokens are securely handled

## Monitoring

The service provides comprehensive monitoring through:

- Health check endpoints
- Prometheus metrics
- Structured logging
- Connection state monitoring
- Performance metrics

## Integration with AURA

This service integrates with other AURA components:

- **Knowledge Service**: Updates container topology in Neo4j
- **Memory Service**: Stores container events and metrics
- **LLM Service**: Enables natural language container management
- **Web Server**: Provides UI integration for container management

## Troubleshooting

### Common Issues

1. **Docker socket not accessible**
   - Ensure Docker socket is mounted: `-v /var/run/docker.sock:/var/run/docker.sock:ro`
   - Check container permissions

2. **MCP Server not found**
   - Verify Docker Desktop is running
   - Check MCP Server is enabled in Docker Desktop settings
   - Validate network connectivity from container to host

3. **Connection timeouts**
   - Increase timeout values in configuration
   - Check firewall settings
   - Verify container networking configuration

### Logs

Check service logs for detailed error information:
```bash
docker logs docker-mcp-integration
```

## Contributing

1. Follow the existing code structure and patterns
2. Add comprehensive tests for new features
3. Update documentation for API changes
4. Ensure security best practices are followed