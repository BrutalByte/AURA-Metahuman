# Docker MCP Integration - Deployment Guide

This guide covers the deployment of the Docker MCP Integration service in different environments.

## Quick Start

### Prerequisites

- Docker and Docker Compose installed
- Docker Desktop with MCP Server enabled (for MCP integration)
- Access to Docker socket (for container introspection)

### Basic Deployment

```bash
# Setup volumes and deploy in development mode
./scripts/deploy_docker_mcp.sh -s

# Or on Windows
scripts\deploy_docker_mcp.bat -s
```

## Environment Configuration

### Development Environment

**Features:**
- Hot reload for code changes
- Debug logging enabled
- Relaxed security settings
- Source code mounted as volume

**Deployment:**
```bash
./scripts/deploy_docker_mcp.sh -e development -s
```

**Access:**
- HTTP API: http://localhost:8096
- gRPC: localhost:50056
- Metrics: http://localhost:9090/metrics
- Health: http://localhost:8096/health

### Testing Environment

**Features:**
- Mock MCP server included
- Coverage reporting enabled
- Isolated test network
- Different ports to avoid conflicts

**Deployment:**
```bash
./scripts/deploy_docker_mcp.sh -e testing -b
```

**Access:**
- HTTP API: http://localhost:8097
- gRPC: localhost:50057
- Metrics: http://localhost:9091/metrics
- Health: http://localhost:8097/health

### Production Environment

**Features:**
- Security hardening enabled
- Resource limits enforced
- TLS verification required
- Audit logging enabled
- External volume storage

**Deployment:**
```bash
./scripts/deploy_docker_mcp.sh -e production -b -s
```

**Access:**
- HTTP API: http://localhost:8096
- gRPC: localhost:50056
- Metrics: http://localhost:9090/metrics
- Health: http://localhost:8096/health

## Docker Compose Files

### Base Configuration (`docker-compose.yml`)

Contains the main service definition with:
- Docker socket mounting
- Environment variables
- Network configuration
- Volume definitions
- Security settings

### Development Override (`docker-compose.override.yml`)

Automatically loaded in development mode:
- Source code mounting for hot reload
- Debug environment variables
- Relaxed resource limits
- Development-friendly health checks

### Testing Configuration (`docker-compose.test.yml`)

Used for testing environment:
- Mock MCP server
- Different ports
- Testing-specific volumes
- Coverage reporting setup

### Production Configuration (`docker-compose.prod.yml`)

Used for production deployment:
- Security hardening
- Resource limits
- Production logging
- External volume storage

## Volume Management

### Volume Structure

```
volumes/docker_mcp/
├── cache/                  # Cached data
│   ├── mcp_responses/     # MCP server responses
│   ├── docker_info/       # Docker container info
│   └── metrics/           # Metrics data
├── config/                # Configuration files
│   └── environments/      # Environment-specific configs
└── logs/                  # Service logs
    ├── service/           # Main service logs
    ├── audit/             # Security audit logs
    └── metrics/           # Metrics logs
```

### Volume Setup

```bash
# Setup volumes before first deployment
./scripts/setup_docker_mcp_volumes.sh

# Or on Windows
scripts\setup_docker_mcp_volumes.bat
```

## Configuration Management

### Configuration Files

1. **Global Config**: `config/docker_mcp_config.yaml`
   - Base configuration for all environments
   - Default values and structure

2. **Environment Configs**: `volumes/docker_mcp/config/environments/`
   - `development.yaml` - Development overrides
   - `testing.yaml` - Testing overrides
   - `production.yaml` - Production overrides

3. **Environment Variables**: `.env` file
   - Runtime configuration
   - Secrets and sensitive data

### Configuration Validation

```bash
# Validate current configuration
python services/docker_mcp_integration/validate_config.py

# Validate specific config file
python services/docker_mcp_integration/validate_config.py --config path/to/config.yaml

# Show configuration summary
python services/docker_mcp_integration/validate_config.py --summary
```

### Configuration Management CLI

```bash
# List all configuration files
python services/docker_mcp_integration/config_manager.py list

# Show current configuration
python services/docker_mcp_integration/config_manager.py show

# Validate configuration
python services/docker_mcp_integration/config_manager.py validate

# Create configuration template
python services/docker_mcp_integration/config_manager.py template development

# Export configuration
python services/docker_mcp_integration/config_manager.py export config.yaml
```

## Network Configuration

### Default Network

- **Name**: `default`
- **Driver**: `bridge`
- **Purpose**: Communication with other AURA services

### Docker MCP Network

- **Name**: `aura_docker_mcp`
- **Driver**: `bridge`
- **Subnet**: `172.20.0.0/16`
- **Purpose**: Isolated network for Docker MCP operations

### Testing Network

- **Name**: `aura_docker_mcp_test`
- **Driver**: `bridge`
- **Purpose**: Isolated testing environment

## Security Configuration

### Container Security

- **User**: `root` (required for Docker socket access)
- **Security Options**:
  - `no-new-privileges:true`
  - `apparmor:docker-default` (production)
- **Read-only**: Disabled (needs write access for cache/logs)
- **Tmpfs**: `/tmp` with security restrictions

### Network Security

- **TLS**: Enabled by default
- **Certificate Verification**: Environment-dependent
- **Rate Limiting**: Configurable per environment
- **Audit Logging**: Enabled in production

### Docker Socket Security

- **Mount**: Read-only access to `/var/run/docker.sock`
- **Fallback Paths**: Multiple socket paths supported
- **Permissions**: Validated at runtime

## Monitoring and Observability

### Health Checks

- **Endpoint**: `/health`
- **Interval**: Environment-dependent (15s dev, 60s prod)
- **Timeout**: Environment-dependent (5s dev, 15s prod)
- **Retries**: 3 attempts

### Metrics

- **Endpoint**: `/metrics` (Prometheus format)
- **Port**: 9090 (9091 in testing)
- **Collection**: Configurable interval (15s default)

### Logging

- **Format**: JSON (structured logging)
- **Level**: Environment-dependent (DEBUG dev, INFO prod)
- **Rotation**: Configured in production
- **Audit**: Security events logged separately

## Deployment Commands

### Basic Operations

```bash
# Deploy service
./scripts/deploy_docker_mcp.sh

# Deploy with rebuild
./scripts/deploy_docker_mcp.sh -b

# Deploy in production
./scripts/deploy_docker_mcp.sh -e production -b -s

# Stop service
./scripts/deploy_docker_mcp.sh -a down

# Restart service
./scripts/deploy_docker_mcp.sh -a restart

# View logs
./scripts/deploy_docker_mcp.sh -a logs -f

# Check status
./scripts/deploy_docker_mcp.sh -a ps
```

### Manual Docker Compose

```bash
# Development
docker-compose up -d docker_mcp_integration

# Testing
docker-compose -f docker-compose.yml -f docker-compose.test.yml up -d

# Production
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

## Troubleshooting

### Common Issues

1. **Docker Socket Access**
   ```bash
   # Check socket permissions
   ls -la /var/run/docker.sock
   
   # Verify container can access socket
   docker-compose exec docker_mcp_integration ls -la /var/run/docker.sock
   ```

2. **MCP Server Connection**
   ```bash
   # Test MCP server connectivity
   curl http://host.docker.internal:3000/health
   
   # Check service logs
   docker-compose logs docker_mcp_integration
   ```

3. **Configuration Issues**
   ```bash
   # Validate configuration
   docker-compose exec docker_mcp_integration python validate_config.py
   
   # Check environment variables
   docker-compose exec docker_mcp_integration env | grep -E "(DOCKER_|MCP_|AURA_)"
   ```

4. **Volume Permissions**
   ```bash
   # Check volume mounts
   docker-compose exec docker_mcp_integration ls -la /app/cache /app/logs
   
   # Fix permissions if needed
   sudo chown -R root:root volumes/docker_mcp/
   ```

### Debug Mode

```bash
# Enable debug logging
export DEBUG=true
export LOG_LEVEL=DEBUG

# Deploy with debug settings
./scripts/deploy_docker_mcp.sh -e development
```

### Service Validation

```bash
# Health check
curl http://localhost:8096/health

# Configuration validation
curl http://localhost:8096/api/v1/config/validate

# Service status
curl http://localhost:8096/api/v1/status
```

## Production Considerations

### Resource Requirements

- **Memory**: 512MB minimum, 1GB recommended
- **CPU**: 0.25 cores minimum, 0.5 cores recommended
- **Disk**: 1GB for cache and logs
- **Network**: Access to Docker socket and MCP server

### Security Hardening

1. **TLS Configuration**
   - Enable TLS for all connections
   - Verify certificates in production
   - Use strong cipher suites

2. **Access Control**
   - Limit allowed Docker operations
   - Enable audit logging
   - Configure rate limiting

3. **Network Security**
   - Use dedicated networks
   - Implement firewall rules
   - Monitor network traffic

### Backup and Recovery

1. **Configuration Backup**
   ```bash
   # Backup configuration
   tar -czf docker_mcp_config_backup.tar.gz config/ volumes/docker_mcp/config/
   ```

2. **Cache Recovery**
   - Cache is ephemeral and can be rebuilt
   - No backup required for cache data

3. **Log Archival**
   ```bash
   # Archive logs
   tar -czf docker_mcp_logs_$(date +%Y%m%d).tar.gz volumes/docker_mcp/logs/
   ```

## Integration with AURA

### Service Discovery

The Docker MCP Integration service is automatically discovered by other AURA services through:
- Environment variables in docker-compose.yml
- Service names in Docker network
- Health check endpoints

### API Integration

- **HTTP API**: Available at `/api/v1/docker/*`
- **gRPC API**: Available on port 50056
- **WebSocket**: Real-time container events

### Data Flow

1. **Container Information** → Knowledge Service (Neo4j)
2. **Container Events** → Memory Service (Vector DB)
3. **Container Metrics** → Health Monitoring Service
4. **Container Logs** → LLM Service (for analysis)

This completes the deployment guide for the Docker MCP Integration service.