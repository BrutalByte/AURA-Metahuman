#!/bin/bash

# Production Deployment Script for Docker MCP Integration
# This script handles the complete deployment process including security hardening

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENVIRONMENT="${ENVIRONMENT:-production}"
VERSION="${VERSION:-latest}"
REGISTRY="${REGISTRY:-aura}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Error handling
error_exit() {
    log_error "$1"
    exit 1
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check Docker
    if ! command -v docker &> /dev/null; then
        error_exit "Docker is not installed or not in PATH"
    fi
    
    # Check Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        error_exit "Docker Compose is not installed or not in PATH"
    fi
    
    # Check Docker daemon
    if ! docker info &> /dev/null; then
        error_exit "Docker daemon is not running"
    fi
    
    # Check required environment variables
    if [[ -z "${JWT_SECRET:-}" ]]; then
        error_exit "JWT_SECRET environment variable is required"
    fi
    
    if [[ -z "${API_KEY:-}" ]]; then
        error_exit "API_KEY environment variable is required"
    fi
    
    log_success "Prerequisites check passed"
}

# Build Docker image
build_image() {
    log_info "Building Docker image..."
    
    cd "$PROJECT_ROOT"
    
    # Build with security scanning
    docker build \
        --build-arg VERSION="$VERSION" \
        --build-arg BUILD_DATE="$(date -u +'%Y-%m-%dT%H:%M:%SZ')" \
        --build-arg VCS_REF="$(git rev-parse --short HEAD 2>/dev/null || echo 'unknown')" \
        --tag "$REGISTRY/docker-mcp-integration:$VERSION" \
        --tag "$REGISTRY/docker-mcp-integration:latest" \
        .
    
    # Security scan (if available)
    if command -v docker scan &> /dev/null; then
        log_info "Running security scan..."
        docker scan "$REGISTRY/docker-mcp-integration:$VERSION" || log_warning "Security scan failed or found vulnerabilities"
    fi
    
    log_success "Docker image built successfully"
}

# Setup secrets
setup_secrets() {
    log_info "Setting up secrets..."
    
    # Create secrets directory if it doesn't exist
    mkdir -p "$PROJECT_ROOT/secrets"
    
    # Generate JWT secret if not provided
    if [[ -z "${JWT_SECRET:-}" ]]; then
        JWT_SECRET=$(openssl rand -base64 32)
        export JWT_SECRET
        log_info "Generated JWT secret"
    fi
    
    # Generate API key if not provided
    if [[ -z "${API_KEY:-}" ]]; then
        API_KEY=$(openssl rand -hex 32)
        export API_KEY
        log_info "Generated API key"
    fi
    
    # Create Docker secrets (if using Docker Swarm)
    if docker info --format '{{.Swarm.LocalNodeState}}' 2>/dev/null | grep -q active; then
        echo "$JWT_SECRET" | docker secret create jwt_secret - 2>/dev/null || true
        echo "$API_KEY" | docker secret create api_key - 2>/dev/null || true
        log_info "Docker secrets created"
    fi
    
    log_success "Secrets setup completed"
}

# Setup SSL certificates
setup_ssl() {
    log_info "Setting up SSL certificates..."
    
    SSL_DIR="$PROJECT_ROOT/ssl"
    mkdir -p "$SSL_DIR"
    
    # Check if certificates exist
    if [[ ! -f "$SSL_DIR/aura.crt" ]] || [[ ! -f "$SSL_DIR/aura.key" ]]; then
        log_warning "SSL certificates not found, generating self-signed certificates..."
        
        # Generate self-signed certificate
        openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
            -keyout "$SSL_DIR/aura.key" \
            -out "$SSL_DIR/aura.crt" \
            -subj "/C=US/ST=State/L=City/O=Organization/CN=aura.local"
        
        log_warning "Self-signed certificates generated. Replace with proper certificates for production."
    fi
    
    # Set proper permissions
    chmod 600 "$SSL_DIR/aura.key"
    chmod 644 "$SSL_DIR/aura.crt"
    
    log_success "SSL certificates setup completed"
}

# Create configuration files
create_configs() {
    log_info "Creating configuration files..."
    
    CONFIG_DIR="$PROJECT_ROOT/config"
    
    # Create Nginx configuration
    cat > "$CONFIG_DIR/nginx.conf" << 'EOF'
events {
    worker_connections 1024;
}

http {
    upstream docker_mcp_backend {
        server docker-mcp-integration:8099;
    }
    
    server {
        listen 80;
        server_name aura.local;
        return 301 https://$server_name$request_uri;
    }
    
    server {
        listen 443 ssl http2;
        server_name aura.local;
        
        ssl_certificate /etc/nginx/ssl/aura.crt;
        ssl_certificate_key /etc/nginx/ssl/aura.key;
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
        ssl_prefer_server_ciphers off;
        
        location / {
            proxy_pass http://docker_mcp_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
        
        location /ws {
            proxy_pass http://docker-mcp-integration:8100;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
            proxy_set_header Host $host;
        }
        
        location /health {
            proxy_pass http://docker_mcp_backend/health;
            access_log off;
        }
    }
}
EOF
    
    # Create Redis configuration
    cat > "$CONFIG_DIR/redis.conf" << 'EOF'
# Redis production configuration
bind 127.0.0.1
port 6379
timeout 0
keepalive 300
tcp-backlog 511

# Memory management
maxmemory 100mb
maxmemory-policy allkeys-lru

# Persistence
save 900 1
save 300 10
save 60 10000

# Security
requirepass changeme

# Logging
loglevel notice
logfile ""
EOF
    
    log_success "Configuration files created"
}

# Deploy services
deploy_services() {
    log_info "Deploying services..."
    
    cd "$PROJECT_ROOT"
    
    # Export environment variables
    export VERSION
    export JWT_SECRET
    export API_KEY
    export MCP_SERVER_URL="${MCP_SERVER_URL:-http://host.docker.internal:3000}"
    
    # Create networks if they don't exist
    docker network create aura-network 2>/dev/null || true
    docker network create monitoring-network 2>/dev/null || true
    
    # Deploy using Docker Compose
    docker-compose -f docker-compose.prod.yml up -d
    
    log_success "Services deployed"
}

# Wait for services to be healthy
wait_for_health() {
    log_info "Waiting for services to be healthy..."
    
    local max_attempts=30
    local attempt=1
    
    while [[ $attempt -le $max_attempts ]]; do
        if docker-compose -f docker-compose.prod.yml ps | grep -q "Up (healthy)"; then
            log_success "Services are healthy"
            return 0
        fi
        
        log_info "Attempt $attempt/$max_attempts: Waiting for services to be healthy..."
        sleep 10
        ((attempt++))
    done
    
    error_exit "Services failed to become healthy within timeout"
}

# Run security hardening
security_hardening() {
    log_info "Applying security hardening..."
    
    # Set proper file permissions
    find "$PROJECT_ROOT" -type f -name "*.yaml" -exec chmod 644 {} \;
    find "$PROJECT_ROOT" -type f -name "*.yml" -exec chmod 644 {} \;
    find "$PROJECT_ROOT" -type f -name "*.sh" -exec chmod 755 {} \;
    
    # Secure Docker socket (if running on host)
    if [[ -S /var/run/docker.sock ]]; then
        sudo chown root:docker /var/run/docker.sock
        sudo chmod 660 /var/run/docker.sock
    fi
    
    # Remove unnecessary packages from containers (done in Dockerfile)
    
    log_success "Security hardening completed"
}

# Validate deployment
validate_deployment() {
    log_info "Validating deployment..."
    
    # Check service endpoints
    local endpoints=(
        "http://localhost:8099/health"
        "http://localhost:8099/v1/docker/containers"
        "http://localhost:8099/v1/mcp/connection"
    )
    
    for endpoint in "${endpoints[@]}"; do
        if curl -f -s "$endpoint" > /dev/null; then
            log_success "✓ $endpoint is accessible"
        else
            log_error "✗ $endpoint is not accessible"
        fi
    done
    
    # Check WebSocket connection
    if command -v wscat &> /dev/null; then
        if timeout 5 wscat -c ws://localhost:8100/ws --close &> /dev/null; then
            log_success "✓ WebSocket connection is working"
        else
            log_warning "✗ WebSocket connection test failed"
        fi
    fi
    
    # Check Docker integration
    if docker ps &> /dev/null; then
        log_success "✓ Docker integration is working"
    else
        log_error "✗ Docker integration is not working"
    fi
    
    log_success "Deployment validation completed"
}

# Create monitoring setup
setup_monitoring() {
    log_info "Setting up monitoring..."
    
    # Create Prometheus configuration
    cat > "$PROJECT_ROOT/config/prometheus.yml" << 'EOF'
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'docker-mcp-integration'
    static_configs:
      - targets: ['docker-mcp-integration:9090']
    metrics_path: /metrics
    scrape_interval: 30s
EOF
    
    # Create Grafana dashboard configuration
    mkdir -p "$PROJECT_ROOT/config/grafana/dashboards"
    cat > "$PROJECT_ROOT/config/grafana/dashboards/docker-mcp.json" << 'EOF'
{
  "dashboard": {
    "title": "Docker MCP Integration",
    "panels": [
      {
        "title": "Request Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(docker_mcp_requests_total[5m])"
          }
        ]
      },
      {
        "title": "Response Time",
        "type": "graph",
        "targets": [
          {
            "expr": "histogram_quantile(0.95, rate(api_request_duration_seconds_bucket[5m]))"
          }
        ]
      }
    ]
  }
}
EOF
    
    log_success "Monitoring setup completed"
}

# Cleanup old deployments
cleanup() {
    log_info "Cleaning up old deployments..."
    
    # Remove old containers
    docker container prune -f
    
    # Remove old images (keep last 3 versions)
    docker images "$REGISTRY/docker-mcp-integration" --format "table {{.Tag}}\t{{.ID}}" | \
        tail -n +4 | awk '{print $2}' | xargs -r docker rmi
    
    # Remove unused volumes
    docker volume prune -f
    
    log_success "Cleanup completed"
}

# Main deployment function
main() {
    log_info "Starting Docker MCP Integration deployment..."
    log_info "Environment: $ENVIRONMENT"
    log_info "Version: $VERSION"
    
    check_prerequisites
    build_image
    setup_secrets
    setup_ssl
    create_configs
    deploy_services
    wait_for_health
    security_hardening
    validate_deployment
    setup_monitoring
    cleanup
    
    log_success "Deployment completed successfully!"
    log_info "Service is available at: https://aura.local"
    log_info "Health check: https://aura.local/health"
    log_info "Metrics: http://localhost:9090/metrics"
}

# Handle script arguments
case "${1:-deploy}" in
    "deploy")
        main
        ;;
    "build")
        check_prerequisites
        build_image
        ;;
    "validate")
        validate_deployment
        ;;
    "cleanup")
        cleanup
        ;;
    "help")
        echo "Usage: $0 [deploy|build|validate|cleanup|help]"
        echo "  deploy   - Full deployment (default)"
        echo "  build    - Build Docker image only"
        echo "  validate - Validate existing deployment"
        echo "  cleanup  - Clean up old deployments"
        echo "  help     - Show this help message"
        ;;
    *)
        error_exit "Unknown command: $1. Use 'help' for usage information."
        ;;
esac