#!/bin/bash
# Docker MCP Integration deployment script

set -e

# Default values
ENVIRONMENT="development"
ACTION="up"
BUILD=false
DETACH=true
SETUP_VOLUMES=false

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
    echo -e "${BLUE}=== $1 ===${NC}"
}

# Function to show usage
show_usage() {
    cat << EOF
Usage: $0 [OPTIONS]

Deploy Docker MCP Integration service in different environments.

OPTIONS:
    -e, --environment ENV    Environment to deploy (development|testing|production) [default: development]
    -a, --action ACTION      Docker Compose action (up|down|restart|logs|ps) [default: up]
    -b, --build             Force rebuild of images
    -f, --foreground        Run in foreground (don't detach)
    -s, --setup-volumes     Setup volume directories before deployment
    -h, --help              Show this help message

EXAMPLES:
    $0                                          # Deploy in development mode
    $0 -e production -b                         # Deploy in production with rebuild
    $0 -e testing -a down                       # Stop testing environment
    $0 -e development -a logs -f                # Show development logs in foreground
    $0 -s -e production                         # Setup volumes and deploy in production

ENVIRONMENTS:
    development    - Local development with hot reload and debug logging
    testing        - Testing environment with mock services and coverage
    production     - Production environment with security hardening and resource limits
EOF
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -e|--environment)
            ENVIRONMENT="$2"
            shift 2
            ;;
        -a|--action)
            ACTION="$2"
            shift 2
            ;;
        -b|--build)
            BUILD=true
            shift
            ;;
        -f|--foreground)
            DETACH=false
            shift
            ;;
        -s|--setup-volumes)
            SETUP_VOLUMES=true
            shift
            ;;
        -h|--help)
            show_usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Validate environment
case $ENVIRONMENT in
    development|testing|production)
        ;;
    *)
        print_error "Invalid environment: $ENVIRONMENT"
        print_error "Valid environments: development, testing, production"
        exit 1
        ;;
esac

# Validate action
case $ACTION in
    up|down|restart|logs|ps|build|pull)
        ;;
    *)
        print_error "Invalid action: $ACTION"
        print_error "Valid actions: up, down, restart, logs, ps, build, pull"
        exit 1
        ;;
esac

print_header "Docker MCP Integration Deployment"
print_status "Environment: $ENVIRONMENT"
print_status "Action: $ACTION"

# Setup volumes if requested
if [ "$SETUP_VOLUMES" = true ]; then
    print_status "Setting up volumes..."
    if [ -f "./scripts/setup_docker_mcp_volumes.sh" ]; then
        bash ./scripts/setup_docker_mcp_volumes.sh
    else
        print_warning "Volume setup script not found, skipping..."
    fi
fi

# Determine compose files based on environment
COMPOSE_FILES="-f docker-compose.yml"

case $ENVIRONMENT in
    development)
        if [ -f "docker-compose.override.yml" ]; then
            COMPOSE_FILES="$COMPOSE_FILES -f docker-compose.override.yml"
        fi
        ;;
    testing)
        if [ -f "docker-compose.test.yml" ]; then
            COMPOSE_FILES="$COMPOSE_FILES -f docker-compose.test.yml"
        fi
        ;;
    production)
        if [ -f "docker-compose.prod.yml" ]; then
            COMPOSE_FILES="$COMPOSE_FILES -f docker-compose.prod.yml"
        fi
        ;;
esac

print_status "Using compose files: $COMPOSE_FILES"

# Set environment variables
export ENVIRONMENT
export DOCKER_BUILDKIT=1
export COMPOSE_DOCKER_CLI_BUILD=1

# Build additional arguments
COMPOSE_ARGS=""
if [ "$BUILD" = true ]; then
    COMPOSE_ARGS="$COMPOSE_ARGS --build"
fi

if [ "$ACTION" = "up" ] && [ "$DETACH" = true ]; then
    COMPOSE_ARGS="$COMPOSE_ARGS -d"
fi

# Execute docker-compose command
print_status "Executing: docker-compose $COMPOSE_FILES $ACTION docker_mcp_integration $COMPOSE_ARGS"

case $ACTION in
    up)
        docker-compose $COMPOSE_FILES $ACTION docker_mcp_integration $COMPOSE_ARGS
        if [ "$DETACH" = true ]; then
            print_status "Service started in background"
            print_status "Check status with: docker-compose $COMPOSE_FILES ps docker_mcp_integration"
            print_status "View logs with: docker-compose $COMPOSE_FILES logs -f docker_mcp_integration"
        fi
        ;;
    down)
        docker-compose $COMPOSE_FILES $ACTION
        print_status "Service stopped"
        ;;
    restart)
        docker-compose $COMPOSE_FILES restart docker_mcp_integration
        print_status "Service restarted"
        ;;
    logs)
        if [ "$DETACH" = false ]; then
            docker-compose $COMPOSE_FILES logs -f docker_mcp_integration
        else
            docker-compose $COMPOSE_FILES logs docker_mcp_integration
        fi
        ;;
    ps)
        docker-compose $COMPOSE_FILES ps docker_mcp_integration
        ;;
    build)
        docker-compose $COMPOSE_FILES build docker_mcp_integration
        print_status "Service built"
        ;;
    pull)
        docker-compose $COMPOSE_FILES pull docker_mcp_integration
        print_status "Images pulled"
        ;;
esac

# Show service information after successful deployment
if [ "$ACTION" = "up" ] && [ $? -eq 0 ]; then
    print_header "Deployment Summary"
    
    # Wait a moment for service to start
    sleep 2
    
    # Show service status
    print_status "Service Status:"
    docker-compose $COMPOSE_FILES ps docker_mcp_integration
    
    # Show service URLs based on environment
    case $ENVIRONMENT in
        development)
            print_status "Service URLs:"
            print_status "  HTTP API: http://localhost:8096"
            print_status "  gRPC: localhost:50056"
            print_status "  Metrics: http://localhost:9090/metrics"
            print_status "  Health: http://localhost:8096/health"
            ;;
        testing)
            print_status "Testing Service URLs:"
            print_status "  HTTP API: http://localhost:8097"
            print_status "  gRPC: localhost:50057"
            print_status "  Metrics: http://localhost:9091/metrics"
            print_status "  Health: http://localhost:8097/health"
            ;;
        production)
            print_status "Production Service URLs:"
            print_status "  HTTP API: http://localhost:8096"
            print_status "  gRPC: localhost:50056"
            print_status "  Metrics: http://localhost:9090/metrics"
            print_status "  Health: http://localhost:8096/health"
            ;;
    esac
    
    print_status "Configuration validation:"
    if docker-compose $COMPOSE_FILES exec -T docker_mcp_integration python validate_config.py --summary > /dev/null 2>&1; then
        print_status "✅ Configuration is valid"
    else
        print_warning "⚠️  Configuration validation failed - check logs"
    fi
fi

print_header "Deployment Complete"