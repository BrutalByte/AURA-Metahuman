#!/bin/bash
# Setup Docker MCP Integration volumes and directories

set -e

echo "Setting up Docker MCP Integration volumes..."

# Create volume directories
VOLUME_BASE="./volumes/docker_mcp"
mkdir -p "${VOLUME_BASE}/cache"
mkdir -p "${VOLUME_BASE}/config"
mkdir -p "${VOLUME_BASE}/logs"

# Set appropriate permissions
chmod 755 "${VOLUME_BASE}"
chmod 755 "${VOLUME_BASE}/cache"
chmod 755 "${VOLUME_BASE}/config"
chmod 755 "${VOLUME_BASE}/logs"

# Create cache subdirectories
mkdir -p "${VOLUME_BASE}/cache/mcp_responses"
mkdir -p "${VOLUME_BASE}/cache/docker_info"
mkdir -p "${VOLUME_BASE}/cache/metrics"

# Create log subdirectories
mkdir -p "${VOLUME_BASE}/logs/service"
mkdir -p "${VOLUME_BASE}/logs/audit"
mkdir -p "${VOLUME_BASE}/logs/metrics"

# Create config directory structure
mkdir -p "${VOLUME_BASE}/config/environments"

# Copy default configuration if it doesn't exist
if [ ! -f "${VOLUME_BASE}/config/docker_mcp_config.yaml" ]; then
    if [ -f "./config/docker_mcp_config.yaml" ]; then
        cp "./config/docker_mcp_config.yaml" "${VOLUME_BASE}/config/"
        echo "Copied default configuration to volume"
    fi
fi

# Create environment-specific configs
for env in development testing production; do
    if [ ! -f "${VOLUME_BASE}/config/environments/${env}.yaml" ]; then
        cat > "${VOLUME_BASE}/config/environments/${env}.yaml" << EOF
# Docker MCP Integration - ${env} environment configuration
# This file overrides the base configuration for ${env}

service:
  environment: "${env}"
  debug: $([ "$env" = "development" ] && echo "true" || echo "false")

monitoring:
  log_level: $([ "$env" = "development" ] && echo "DEBUG" || echo "INFO")

security:
  verify_certificates: $([ "$env" = "production" ] && echo "true" || echo "false")
  rate_limiting:
    requests_per_minute: $([ "$env" = "production" ] && echo "200" || echo "100")

cache:
  ttl: $([ "$env" = "production" ] && echo "600" || echo "300")
  max_size: $([ "$env" = "production" ] && echo "5000" || echo "1000")
EOF
        echo "Created ${env} environment configuration"
    fi
done

# Create .gitkeep files to ensure directories are tracked
touch "${VOLUME_BASE}/cache/.gitkeep"
touch "${VOLUME_BASE}/logs/.gitkeep"

# Create a README for the volumes
cat > "${VOLUME_BASE}/README.md" << 'EOF'
# Docker MCP Integration Volumes

This directory contains persistent data for the Docker MCP Integration service.

## Directory Structure

- `cache/` - Cached MCP responses and Docker information
  - `mcp_responses/` - Cached MCP server responses
  - `docker_info/` - Cached Docker container/image information
  - `metrics/` - Cached metrics data
- `config/` - Configuration files
  - `environments/` - Environment-specific configuration overrides
- `logs/` - Service logs
  - `service/` - Main service logs
  - `audit/` - Security audit logs
  - `metrics/` - Metrics collection logs

## Permissions

The service runs as root to access the Docker socket, so ensure appropriate
permissions are set on these directories.

## Cleanup

Cache files are automatically cleaned up based on TTL settings. Log files
should be rotated using logrotate or similar tools in production.
EOF

echo "Docker MCP Integration volumes setup complete!"
echo "Volume base directory: ${VOLUME_BASE}"
echo ""
echo "Directory structure:"
find "${VOLUME_BASE}" -type d | sort