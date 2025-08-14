#!/bin/bash

# AURA Startup Script
# Comprehensive startup with health checks and monitoring

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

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

# Configuration
COMPOSE_CMD=""
STARTUP_TIMEOUT=300  # 5 minutes
HEALTH_CHECK_INTERVAL=5
DESKTOP_APP_DELAY=10

# Detect Docker Compose command
detect_compose_command() {
    if command -v docker-compose >/dev/null 2>&1; then
        COMPOSE_CMD="docker-compose"
    elif docker compose version >/dev/null 2>&1; then
        COMPOSE_CMD="docker compose"
    else
        log_error "Docker Compose not found"
        exit 1
    fi
    
    log_info "Using Docker Compose command: $COMPOSE_CMD"
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check if we're in the right directory
    if [ ! -f "docker-compose.yml" ]; then
        log_error "docker-compose.yml not found. Please run this script from the AURA root directory."
        exit 1
    fi
    
    # Check if .env exists
    if [ ! -f ".env" ]; then
        log_error ".env file not found. Please copy .env.example to .env and configure it."
        exit 1
    fi
    
    # Check if Docker is running
    if ! docker info >/dev/null 2>&1; then
        log_error "Docker is not running. Please start Docker and try again."
        exit 1
    fi
    
    # Check if virtual environment exists
    if [ ! -d ".venv_aura" ]; then
        log_warning "Python virtual environment not found. Creating it now..."
        python -m venv .venv_aura
        source .venv_aura/bin/activate
        pip install -r requirements-desktop.txt
    fi
    
    log_success "Prerequisites check passed"
}

# Start Docker services
start_docker_services() {
    log_info "Starting Docker services..."
    
    # Pull latest images if needed
    log_info "Pulling latest images..."
    $COMPOSE_CMD pull --quiet || log_warning "Failed to pull some images"
    
    # Start services
    log_info "Starting all services..."
    $COMPOSE_CMD up -d
    
    if [ $? -eq 0 ]; then
        log_success "Docker services started"
    else
        log_error "Failed to start Docker services"
        exit 1
    fi
}

# Wait for services to be healthy
wait_for_services() {
    log_info "Waiting for services to become healthy..."
    
    local services=(
        "web_server:8090"
        "llm_service:8080"
        "speech_service:50052"
        "memory_service:8001"
        "knowledge_service:8092"
        "search_service:8091"
        "avatar_service:8095"
    )
    
    local start_time=$(date +%s)
    local healthy_services=0
    local total_services=${#services[@]}
    
    while [ $healthy_services -lt $total_services ]; do
        local current_time=$(date +%s)
        local elapsed=$((current_time - start_time))
        
        if [ $elapsed -gt $STARTUP_TIMEOUT ]; then
            log_error "Timeout waiting for services to start"
            log_info "Check service logs with: $COMPOSE_CMD logs -f"
            exit 1
        fi
        
        healthy_services=0
        
        for service_port in "${services[@]}"; do
            local service_name=$(echo $service_port | cut -d':' -f1)
            local port=$(echo $service_port | cut -d':' -f2)
            
            if curl -s "http://localhost:$port/health" >/dev/null 2>&1; then
                healthy_services=$((healthy_services + 1))
            fi
        done
        
        local progress=$((healthy_services * 100 / total_services))
        echo -ne "\r${BLUE}[INFO]${NC} Services ready: $healthy_services/$total_services ($progress%)"
        
        if [ $healthy_services -lt $total_services ]; then
            sleep $HEALTH_CHECK_INTERVAL
        fi
    done
    
    echo  # New line after progress indicator
    log_success "All services are healthy!"
}

# Show service status
show_service_status() {
    log_info "Service Status:"
    echo "----------------------------------------"
    
    local services=(
        "Web Server:8090"
        "LLM Service:8080"
        "Speech Service:50052"
        "Memory Service:8001"
        "Knowledge Service:8092"
        "Search Service:8091"
        "Avatar Service:8095"
        "Neo4j Browser:7474"
    )
    
    for service_port in "${services[@]}"; do
        local service_name=$(echo $service_port | cut -d':' -f1)
        local port=$(echo $service_port | cut -d':' -f2)
        
        if curl -s "http://localhost:$port/health" >/dev/null 2>&1 || curl -s "http://localhost:$port/" >/dev/null 2>&1; then
            echo -e "  ✅ $service_name (http://localhost:$port)"
        else
            echo -e "  ❌ $service_name (http://localhost:$port)"
        fi
    done
    
    echo "----------------------------------------"
}

# Start desktop application
start_desktop_app() {
    log_info "Starting desktop application in $DESKTOP_APP_DELAY seconds..."
    log_info "Press Ctrl+C to skip desktop app startup"
    
    # Countdown
    for i in $(seq $DESKTOP_APP_DELAY -1 1); do
        echo -ne "\rStarting in $i seconds... "
        sleep 1
    done
    echo
    
    # Activate virtual environment and start desktop app
    log_info "Activating Python virtual environment..."
    source .venv_aura/bin/activate
    
    log_info "Starting AURA desktop application..."
    python desktop_app.py &
    
    local desktop_pid=$!
    log_success "Desktop application started (PID: $desktop_pid)"
    
    return $desktop_pid
}

# Show usage information
show_usage_info() {
    echo
    echo "=================================================="
    log_success "AURA is now running!"
    echo "=================================================="
    echo
    log_info "Access AURA:"
    echo "  🖥️  Desktop App: Should open automatically"
    echo "  🌐 Web Interface: http://localhost:8090"
    echo "  📊 Neo4j Browser: http://localhost:7474"
    echo "      (Username: neo4j, Password: from .env file)"
    echo
    log_info "Useful Commands:"
    echo "  📋 Check status: $COMPOSE_CMD ps"
    echo "  📜 View logs: $COMPOSE_CMD logs -f [service_name]"
    echo "  🔄 Restart service: $COMPOSE_CMD restart [service_name]"
    echo "  🛑 Stop AURA: $COMPOSE_CMD down"
    echo "  🔍 Health check: python scripts/health_check.py"
    echo
    log_info "Documentation:"
    echo "  📖 Quick Start: docs/QUICK_START.md"
    echo "  🔧 Troubleshooting: docs/TROUBLESHOOTING.md"
    echo "  ❓ FAQ: docs/FAQ.md"
    echo
}

# Cleanup function
cleanup() {
    log_info "Shutting down AURA..."
    
    # Stop desktop app if running
    if [ -n "$DESKTOP_PID" ]; then
        kill $DESKTOP_PID 2>/dev/null || true
    fi
    
    # Stop Docker services
    $COMPOSE_CMD down
    
    log_success "AURA stopped"
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM

# Main function
main() {
    echo "=================================================="
    echo "              AURA Startup Script"
    echo "=================================================="
    echo
    
    # Parse command line arguments
    local skip_desktop=false
    local background_mode=false
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --no-desktop)
                skip_desktop=true
                shift
                ;;
            --background)
                background_mode=true
                skip_desktop=true
                shift
                ;;
            --help|-h)
                echo "Usage: $0 [OPTIONS]"
                echo "Options:"
                echo "  --no-desktop    Skip desktop application startup"
                echo "  --background    Run in background mode (no desktop app)"
                echo "  --help, -h      Show this help message"
                exit 0
                ;;
            *)
                log_error "Unknown option: $1"
                exit 1
                ;;
        esac
    done
    
    # Run startup sequence
    detect_compose_command
    check_prerequisites
    start_docker_services
    wait_for_services
    show_service_status
    
    if [ "$skip_desktop" = false ]; then
        start_desktop_app
        DESKTOP_PID=$?
    fi
    
    show_usage_info
    
    if [ "$background_mode" = false ]; then
        log_info "Press Ctrl+C to stop AURA"
        
        # Wait for user interrupt
        while true; do
            sleep 1
        done
    else
        log_info "AURA is running in background mode"
        log_info "Use '$COMPOSE_CMD down' to stop services"
    fi
}

# Run main function
main "$@"