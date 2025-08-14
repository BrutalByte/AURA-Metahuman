#!/bin/bash

# AURA One-Click Setup Script
# This script automates the entire AURA setup process

set -e  # Exit on any error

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

# Check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    local missing_deps=()
    
    # Check Python
    if command_exists python3; then
        PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
        if [[ $(echo "$PYTHON_VERSION >= 3.10" | bc -l) -eq 1 ]] 2>/dev/null || [[ "$PYTHON_VERSION" == "3.10" ]] || [[ "$PYTHON_VERSION" > "3.10" ]]; then
            log_success "Python $PYTHON_VERSION found"
        else
            log_error "Python 3.10+ required, found $PYTHON_VERSION"
            missing_deps+=("python3.10+")
        fi
    else
        log_error "Python 3 not found"
        missing_deps+=("python3")
    fi
    
    # Check Node.js
    if command_exists node; then
        NODE_VERSION=$(node --version | cut -d'v' -f2 | cut -d'.' -f1)
        if [[ $NODE_VERSION -ge 18 ]]; then
            log_success "Node.js v$NODE_VERSION found"
        else
            log_error "Node.js 18+ required, found v$NODE_VERSION"
            missing_deps+=("nodejs18+")
        fi
    else
        log_error "Node.js not found"
        missing_deps+=("nodejs")
    fi
    
    # Check Docker
    if command_exists docker; then
        if docker --version >/dev/null 2>&1; then
            log_success "Docker found"
        else
            log_error "Docker not running"
            missing_deps+=("docker-running")
        fi
    else
        log_error "Docker not found"
        missing_deps+=("docker")
    fi
    
    # Check Docker Compose
    if command_exists docker-compose || docker compose version >/dev/null 2>&1; then
        log_success "Docker Compose found"
    else
        log_error "Docker Compose not found"
        missing_deps+=("docker-compose")
    fi
    
    # Check Git LFS
    if command_exists git && git lfs version >/dev/null 2>&1; then
        log_success "Git LFS found"
    else
        log_warning "Git LFS not found - some model downloads may fail"
    fi
    
    if [[ ${#missing_deps[@]} -gt 0 ]]; then
        log_error "Missing dependencies: ${missing_deps[*]}"
        log_info "Please install missing dependencies and run this script again"
        exit 1
    fi
    
    log_success "All prerequisites met!"
}

# Setup environment file
setup_environment() {
    log_info "Setting up environment configuration..."
    
    if [[ ! -f .env ]]; then
        if [[ -f .env.example ]]; then
            cp .env.example .env
            log_success "Created .env from .env.example"
        else
            # Create basic .env file
            cat > .env << EOF
# Required API Keys - PLEASE UPDATE THESE!
BRAVE_API_KEY=YOUR_BRAVE_API_KEY_HERE
NEO4J_PASSWORD=aura_secure_password_$(date +%s)
HF_TOKEN=YOUR_HUGGINGFACE_TOKEN_HERE

# Model Configuration
VLLM_MODEL=mistralai/Mistral-7B-Instruct-v0.1
ASR_MODEL_ID=distil-whisper/distil-large-v2

# Device Configuration (auto-detect GPU)
AURA_DEVICE=cuda

# Logging
LOG_LEVEL=INFO

# Service Ports (defaults)
LLM_SERVICE_PORT=8080
SPEECH_SERVICE_GRPC_PORT=50051
SPEECH_SERVICE_HTTP_PORT=50052
MEMORY_SERVICE_EXT_PORT=8001
KNOWLEDGE_SERVICE_PORT=8092
SEARCH_SERVICE_PORT=8091
AVATAR_SERVICE_PORT=8095
AURA_WEB_SERVER_PORT=8090
EOF
            log_success "Created basic .env file"
        fi
        
        log_warning "IMPORTANT: Please edit .env file and add your API keys:"
        log_warning "  - BRAVE_API_KEY: Get from https://api.search.brave.com/"
        log_warning "  - HF_TOKEN: Get from https://huggingface.co/settings/tokens"
        
        read -p "Press Enter after updating .env file, or 'c' to continue with demo keys: " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Cc]$ ]]; then
            log_info "Please update .env and run the script again"
            exit 0
        fi
    else
        log_success ".env file already exists"
    fi
}

# Setup Python environment
setup_python_environment() {
    log_info "Setting up Python virtual environment..."
    
    # Create virtual environment
    if [[ ! -d .venv_aura ]]; then
        python3 -m venv .venv_aura
        log_success "Created virtual environment"
    else
        log_info "Virtual environment already exists"
    fi
    
    # Activate virtual environment
    source .venv_aura/bin/activate
    
    # Upgrade pip
    pip install --upgrade pip
    
    # Install requirements
    if [[ -f requirements-desktop.txt ]]; then
        log_info "Installing Python dependencies..."
        pip install -r requirements-desktop.txt
        log_success "Python dependencies installed"
    else
        log_error "requirements-desktop.txt not found"
        exit 1
    fi
    
    # Install gRPC tools
    log_info "Installing gRPC tools..."
    pip install grpcio-tools
    log_success "gRPC tools installed"
}

# Generate gRPC code
generate_grpc_code() {
    log_info "Generating gRPC code..."
    
    if [[ -f scripts/generate_grpc.sh ]]; then
        chmod +x scripts/generate_grpc.sh
        bash scripts/generate_grpc.sh
        log_success "gRPC code generated"
    else
        log_warning "gRPC generation script not found, attempting manual generation..."
        
        # Create directories
        mkdir -p services/speech_service/grpc_generated
        mkdir -p services/llm_service/grpc_generated
        
        # Generate for each service (if proto files exist)
        if [[ -f protos/speech.proto ]]; then
            python -m grpc_tools.protoc \
                --proto_path=protos \
                --python_out=services/speech_service/grpc_generated \
                --grpc_python_out=services/speech_service/grpc_generated \
                protos/speech.proto
        fi
        
        log_success "Manual gRPC generation completed"
    fi
}

# Setup Node.js and build UI
setup_web_ui() {
    log_info "Setting up web UI..."
    
    if [[ -d aura_web_ui ]]; then
        cd aura_web_ui
        
        # Install dependencies
        log_info "Installing Node.js dependencies..."
        npm install
        log_success "Node.js dependencies installed"
        
        # Build UI
        log_info "Building web UI..."
        npm run build
        log_success "Web UI built successfully"
        
        cd ..
    else
        log_warning "aura_web_ui directory not found, skipping UI build"
    fi
}

# Build Docker services
build_docker_services() {
    log_info "Building Docker services..."
    
    # Check if Docker is running
    if ! docker info >/dev/null 2>&1; then
        log_error "Docker is not running. Please start Docker and try again."
        exit 1
    fi
    
    # Build testing sandbox first (if it exists)
    if [[ -d services/testing_sandbox ]]; then
        log_info "Building testing sandbox..."
        docker build -t aura-testing-sandbox:latest ./services/testing_sandbox
        log_success "Testing sandbox built"
    fi
    
    # Build all services
    log_info "Building all services (this may take 10-15 minutes)..."
    if command_exists docker-compose; then
        docker-compose build
    else
        docker compose build
    fi
    log_success "All Docker services built"
}

# Start services
start_services() {
    log_info "Starting backend services..."
    
    if command_exists docker-compose; then
        docker-compose up -d
    else
        docker compose up -d
    fi
    
    log_success "Services started"
    log_info "Waiting for services to initialize (this may take 2-3 minutes)..."
    
    # Wait for services to be ready
    local max_attempts=60
    local attempt=0
    
    while [[ $attempt -lt $max_attempts ]]; do
        if curl -s http://localhost:8090/health >/dev/null 2>&1; then
            log_success "Services are ready!"
            break
        fi
        
        sleep 5
        attempt=$((attempt + 1))
        echo -n "."
    done
    
    if [[ $attempt -eq $max_attempts ]]; then
        log_warning "Services may still be starting. Check with: docker-compose ps"
    fi
}

# Validate installation
validate_installation() {
    log_info "Validating installation..."
    
    # Check if validation script exists
    if [[ -f scripts/validate_environment.py ]]; then
        python scripts/validate_environment.py
    else
        # Basic validation
        log_info "Running basic validation..."
        
        # Check Docker services
        if command_exists docker-compose; then
            docker-compose ps
        else
            docker compose ps
        fi
        
        # Check key endpoints
        local services=("8090" "8080" "50052" "8001" "8092" "8091" "8095")
        local service_names=("Web Server" "LLM Service" "Speech Service" "Memory Service" "Knowledge Service" "Search Service" "Avatar Service")
        
        for i in "${!services[@]}"; do
            local port="${services[$i]}"
            local name="${service_names[$i]}"
            
            if curl -s "http://localhost:$port/health" >/dev/null 2>&1; then
                log_success "$name is running"
            else
                log_warning "$name may not be ready yet"
            fi
        done
    fi
}

# Main setup function
main() {
    echo "=================================================="
    echo "         AURA One-Click Setup Script"
    echo "=================================================="
    echo
    
    # Check if we're in the right directory
    if [[ ! -f docker-compose.yml ]]; then
        log_error "docker-compose.yml not found. Please run this script from the AURA root directory."
        exit 1
    fi
    
    log_info "Starting AURA setup process..."
    
    # Run setup steps
    check_prerequisites
    setup_environment
    setup_python_environment
    generate_grpc_code
    setup_web_ui
    build_docker_services
    start_services
    validate_installation
    
    echo
    echo "=================================================="
    log_success "AURA setup completed successfully!"
    echo "=================================================="
    echo
    log_info "Next steps:"
    echo "  1. Activate Python environment: source .venv_aura/bin/activate"
    echo "  2. Start desktop app: python desktop_app.py"
    echo "  3. Or access web interface: http://localhost:8090"
    echo "  4. Check service status: docker-compose ps"
    echo
    log_info "For troubleshooting, see: docs/TROUBLESHOOTING.md"
    log_info "For usage guide, see: docs/QUICK_START.md"
    echo
}

# Run main function
main "$@"