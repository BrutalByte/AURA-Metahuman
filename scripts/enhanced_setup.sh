#!/bin/bash
# AURA Enhanced Setup Script for Linux/macOS
# Provides comprehensive setup with progress reporting and error handling

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
PYTHON_MIN_VERSION="3.10"
NODE_MIN_VERSION="18"

# Logging
LOG_FILE="$PROJECT_ROOT/setup.log"
exec 1> >(tee -a "$LOG_FILE")
exec 2> >(tee -a "$LOG_FILE" >&2)

# Functions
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

check_command() {
    if command -v "$1" >/dev/null 2>&1; then
        return 0
    else
        return 1
    fi
}

check_python_version() {
    if check_command python3; then
        local version=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
        if python3 -c "import sys; exit(0 if sys.version_info >= (3, 10) else 1)"; then
            log_success "Python $version found (>= $PYTHON_MIN_VERSION required)"
            return 0
        else
            log_error "Python $version found, but $PYTHON_MIN_VERSION+ required"
            return 1
        fi
    else
        log_error "Python 3 not found"
        return 1
    fi
}

check_node_version() {
    if check_command node; then
        local version=$(node --version | sed 's/v//')
        local major_version=$(echo "$version" | cut -d. -f1)
        if [ "$major_version" -ge "$NODE_MIN_VERSION" ]; then
            log_success "Node.js $version found (>= $NODE_MIN_VERSION required)"
            return 0
        else
            log_warning "Node.js $version found, but $NODE_MIN_VERSION+ recommended"
            return 0  # Allow older versions with warning
        fi
    else
        log_error "Node.js not found"
        return 1
    fi
}

check_docker() {
    if check_command docker; then
        if docker info >/dev/null 2>&1; then
            local version=$(docker --version)
            log_success "Docker found and running: $version"
            return 0
        else
            log_error "Docker found but not running. Please start Docker."
            return 1
        fi
    else
        log_error "Docker not found. Please install Docker."
        return 1
    fi
}

check_docker_compose() {
    if check_command docker-compose; then
        local version=$(docker-compose --version)
        log_success "Docker Compose found: $version"
        return 0
    elif docker compose version >/dev/null 2>&1; then
        local version=$(docker compose version)
        log_success "Docker Compose (plugin) found: $version"
        return 0
    else
        log_error "Docker Compose not found"
        return 1
    fi
}

setup_python_env() {
    log_info "Setting up Python virtual environment..."
    
    local venv_path="$PROJECT_ROOT/.venv_aura"
    
    if [ -d "$venv_path" ]; then
        log_info "Virtual environment already exists"
    else
        python3 -m venv "$venv_path"
        log_success "Virtual environment created at $venv_path"
    fi
    
    # Activate virtual environment
    source "$venv_path/bin/activate"
    
    # Upgrade pip
    log_info "Upgrading pip..."
    pip install --upgrade pip
    
    # Install requirements
    if [ -f "$PROJECT_ROOT/requirements-desktop.txt" ]; then
        log_info "Installing Python dependencies..."
        pip install -r "$PROJECT_ROOT/requirements-desktop.txt"
        log_success "Python dependencies installed"
    else
        log_warning "requirements-desktop.txt not found"
    fi
}

setup_node_env() {
    log_info "Setting up Node.js environment..."
    
    local web_ui_path="$PROJECT_ROOT/aura_web_ui"
    
    if [ ! -d "$web_ui_path" ]; then
        log_error "aura_web_ui directory not found"
        return 1
    fi
    
    cd "$web_ui_path"
    
    if [ -f "package.json" ]; then
        log_info "Installing Node.js dependencies..."
        npm install
        log_success "Node.js dependencies installed"
        
        log_info "Building web UI..."
        npm run build
        log_success "Web UI built successfully"
    else
        log_error "package.json not found in aura_web_ui"
        return 1
    fi
    
    cd "$PROJECT_ROOT"
}

generate_grpc_code() {
    log_info "Generating gRPC code..."
    
    local grpc_script="$PROJECT_ROOT/scripts/generate_grpc.sh"
    
    if [ -f "$grpc_script" ]; then
        bash "$grpc_script"
        log_success "gRPC code generated"
    else
        log_warning "gRPC generation script not found - skipping"
    fi
}

setup_configuration() {
    log_info "Setting up configuration..."
    
    # Create config directory
    mkdir -p "$PROJECT_ROOT/config"
    
    # Create .env file if it doesn't exist
    if [ ! -f "$PROJECT_ROOT/.env" ]; then
        if [ -f "$PROJECT_ROOT/.env.example" ]; then
            cp "$PROJECT_ROOT/.env.example" "$PROJECT_ROOT/.env"
            log_success "Created .env file from .env.example"
            log_warning "Please edit .env file with your configuration"
        else
            # Create basic .env file
            cat > "$PROJECT_ROOT/.env" << EOF
# AURA Configuration Environment Variables
# Edit these values according to your setup

# Required: Neo4j Database Password
NEO4J_PASSWORD=aura_secure_password

# Optional: API Keys for enhanced functionality
# BRAVE_API_KEY=your_brave_search_api_key_here
# HF_TOKEN=your_huggingface_token_here

# Optional: GPU Configuration
AURA_DEVICE=cpu
# AURA_DEVICE=cuda

# Optional: Model Configuration
VLLM_MODEL=microsoft/DialoGPT-medium
LOG_LEVEL=INFO
EOF
            log_success "Created basic .env file"
            log_warning "Please edit .env file with your API keys and configuration"
        fi
    else
        log_info ".env file already exists"
    fi
    
    # Create data directories
    mkdir -p "$PROJECT_ROOT/data/memory"
    mkdir -p "$PROJECT_ROOT/data/knowledge"
    mkdir -p "$PROJECT_ROOT/logs"
    mkdir -p "$PROJECT_ROOT/models"
    
    log_success "Configuration and data directories set up"
}

validate_docker_setup() {
    log_info "Validating Docker setup..."
    
    # Check for Docker Compose file
    local compose_file=""
    for file in docker-compose.yml docker-compose.yaml compose.yml; do
        if [ -f "$PROJECT_ROOT/$file" ]; then
            compose_file="$file"
            break
        fi
    done
    
    if [ -z "$compose_file" ]; then
        log_error "Docker Compose file not found"
        return 1
    fi
    
    log_info "Found Docker Compose file: $compose_file"
    
    # Validate Docker Compose file
    cd "$PROJECT_ROOT"
    if docker-compose -f "$compose_file" config >/dev/null 2>&1; then
        log_success "Docker Compose file is valid"
    else
        log_warning "Docker Compose file validation failed - continuing anyway"
    fi
}

build_docker_images() {
    log_info "Building Docker images..."
    
    cd "$PROJECT_ROOT"
    
    # Build images
    if docker-compose build; then
        log_success "Docker images built successfully"
    else
        log_error "Failed to build Docker images"
        return 1
    fi
}

run_validation_tests() {
    log_info "Running validation tests..."
    
    # Run configuration validation if available
    local validation_script="$PROJECT_ROOT/scripts/validate_configuration.py"
    if [ -f "$validation_script" ]; then
        local venv_path="$PROJECT_ROOT/.venv_aura"
        if [ -f "$venv_path/bin/python" ]; then
            if "$venv_path/bin/python" "$validation_script" --environment-only; then
                log_success "Configuration validation passed"
            else
                log_warning "Configuration validation failed - check your setup"
            fi
        fi
    fi
}

start_services() {
    log_info "Starting AURA services..."
    
    cd "$PROJECT_ROOT"
    
    if docker-compose up -d; then
        log_success "Services started successfully"
        
        # Wait for services to be ready
        log_info "Waiting for services to be ready..."
        sleep 10
        
        # Check service status
        docker-compose ps
        
        log_info "Services status:"
        docker-compose ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
        
    else
        log_error "Failed to start services"
        return 1
    fi
}

print_next_steps() {
    echo ""
    echo "🎉 AURA Setup Complete!"
    echo ""
    echo "Next steps:"
    echo "1. Edit .env file with your API keys and configuration"
    echo "2. Access AURA web interface at: http://localhost:8090"
    echo "3. Check service health at: http://localhost:8097/api/v1/health/status"
    echo "4. View logs with: docker-compose logs -f"
    echo "5. Stop services with: docker-compose down"
    echo ""
    echo "For help and documentation, visit: https://github.com/your-org/aura"
    echo ""
}

# Main setup process
main() {
    echo "🚀 Starting AURA Enhanced Setup"
    echo "Platform: $(uname -s) $(uname -r)"
    echo "Project root: $PROJECT_ROOT"
    echo "Log file: $LOG_FILE"
    echo ""
    
    # Check system requirements
    log_info "Checking system requirements..."
    
    if ! check_python_version; then
        log_error "Python version check failed"
        exit 1
    fi
    
    if ! check_node_version; then
        log_error "Node.js version check failed"
        exit 1
    fi
    
    if ! check_docker; then
        log_error "Docker check failed"
        exit 1
    fi
    
    if ! check_docker_compose; then
        log_error "Docker Compose check failed"
        exit 1
    fi
    
    log_success "System requirements check passed"
    echo ""
    
    # Setup steps
    setup_python_env || { log_error "Python environment setup failed"; exit 1; }
    echo ""
    
    setup_node_env || { log_error "Node.js environment setup failed"; exit 1; }
    echo ""
    
    generate_grpc_code
    echo ""
    
    setup_configuration || { log_error "Configuration setup failed"; exit 1; }
    echo ""
    
    validate_docker_setup || { log_error "Docker validation failed"; exit 1; }
    echo ""
    
    build_docker_images || { log_error "Docker image build failed"; exit 1; }
    echo ""
    
    run_validation_tests
    echo ""
    
    # Ask user if they want to start services
    read -p "Start AURA services now? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        start_services || { log_error "Service startup failed"; exit 1; }
    else
        log_info "Skipping service startup. Run 'docker-compose up -d' when ready."
    fi
    
    print_next_steps
    
    log_success "Setup completed successfully!"
}

# Handle interruption
trap 'echo -e "\n${YELLOW}Setup interrupted by user${NC}"; exit 1' INT

# Run main function
main "$@"