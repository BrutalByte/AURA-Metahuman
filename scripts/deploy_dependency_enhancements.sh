#!/bin/bash

# AURA Dependency Manager Enhancements Deployment Script
# This script deploys the enhanced dependency management system

set -euo pipefail

# Script configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DEPLOYMENT_ENV="${DEPLOYMENT_ENV:-production}"
DRY_RUN="${DRY_RUN:-false}"
SKIP_BACKUP="${SKIP_BACKUP:-false}"
SKIP_TESTS="${SKIP_TESTS:-false}"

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

# Check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Validate environment
validate_environment() {
    log_info "Validating deployment environment..."
    
    # Check required commands
    local required_commands=("docker" "docker-compose" "python3" "pip" "npm")
    for cmd in "${required_commands[@]}"; do
        if ! command_exists "$cmd"; then
            error_exit "Required command '$cmd' not found. Please install it first."
        fi
    done
    
    # Check Python version
    local python_version=$(python3 --version | cut -d' ' -f2)
    local required_version="3.10"
    if ! python3 -c "import sys; exit(0 if sys.version_info >= (3, 10) else 1)"; then
        error_exit "Python 3.10+ is required. Found: $python_version"
    fi
    
    # Check Node.js version
    local node_version=$(node --version | cut -d'v' -f2)
    local required_node_version="16"
    if ! node -e "process.exit(parseInt(process.version.slice(1)) >= 16 ? 0 : 1)"; then
        error_exit "Node.js 16+ is required. Found: $node_version"
    fi
    
    # Check environment variables
    local required_env_vars=("NEO4J_URI" "NEO4J_USER" "NEO4J_PASSWORD")
    for var in "${required_env_vars[@]}"; do
        if [[ -z "${!var:-}" ]]; then
            error_exit "Required environment variable '$var' is not set"
        fi
    done
    
    log_success "Environment validation passed"
}

# Load configuration
load_configuration() {
    log_info "Loading configuration for environment: $DEPLOYMENT_ENV"
    
    # Load environment-specific configuration
    local config_file="$PROJECT_ROOT/config/environments/$DEPLOYMENT_ENV.env"
    if [[ -f "$config_file" ]]; then
        set -a
        source "$config_file"
        set +a
        log_success "Loaded configuration from $config_file"
    else
        log_warning "No environment-specific configuration found at $config_file"
    fi
    
    # Validate critical configuration
    if [[ -z "${HEALTH_MONITORING_SERVICE_URL:-}" ]]; then
        export HEALTH_MONITORING_SERVICE_URL="http://localhost:8097"
        log_warning "HEALTH_MONITORING_SERVICE_URL not set, using default: $HEALTH_MONITORING_SERVICE_URL"
    fi
}

# Create backup
create_backup() {
    if [[ "$SKIP_BACKUP" == "true" ]]; then
        log_warning "Skipping backup as requested"
        return
    fi
    
    log_info "Creating backup before deployment..."
    
    local backup_dir="$PROJECT_ROOT/backups/$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$backup_dir"
    
    # Backup database
    if command_exists "neo4j-admin"; then
        log_info "Backing up Neo4j database..."
        neo4j-admin dump --database=neo4j --to="$backup_dir/neo4j_backup.dump" || log_warning "Neo4j backup failed"
    else
        log_warning "neo4j-admin not found, skipping database backup"
    fi
    
    # Backup configuration
    log_info "Backing up configuration files..."
    cp -r "$PROJECT_ROOT/config" "$backup_dir/" || log_warning "Configuration backup failed"
    
    # Backup current models (if they exist)
    if [[ -d "$PROJECT_ROOT/models" ]]; then
        log_info "Backing up ML models..."
        cp -r "$PROJECT_ROOT/models" "$backup_dir/" || log_warning "Models backup failed"
    fi
    
    log_success "Backup created at $backup_dir"
    export BACKUP_DIR="$backup_dir"
}

# Run database migrations
run_migrations() {
    log_info "Running database migrations..."
    
    cd "$PROJECT_ROOT"
    
    # Activate virtual environment if it exists
    if [[ -d ".venv_aura" ]]; then
        source .venv_aura/bin/activate
    fi
    
    # Install migration dependencies
    pip install neo4j asyncio python-dotenv
    
    # Run migrations
    local migration_dir="$PROJECT_ROOT/scripts/migrations"
    for migration_file in "$migration_dir"/*.py; do
        if [[ -f "$migration_file" ]]; then
            log_info "Running migration: $(basename "$migration_file")"
            if [[ "$DRY_RUN" == "true" ]]; then
                log_info "DRY RUN: Would execute $migration_file"
            else
                python3 "$migration_file" || error_exit "Migration failed: $migration_file"
            fi
        fi
    done
    
    log_success "Database migrations completed"
}

# Install backend dependencies
install_backend_dependencies() {
    log_info "Installing backend dependencies..."
    
    cd "$PROJECT_ROOT"
    
    # Create virtual environment if it doesn't exist
    if [[ ! -d ".venv_aura" ]]; then
        python3 -m venv .venv_aura
    fi
    
    # Activate virtual environment
    source .venv_aura/bin/activate
    
    # Upgrade pip
    pip install --upgrade pip
    
    # Install dependencies
    if [[ -f "requirements-desktop.txt" ]]; then
        pip install -r requirements-desktop.txt
    else
        error_exit "requirements-desktop.txt not found"
    fi
    
    # Install additional dependencies for enhanced features
    pip install scikit-learn numpy pandas matplotlib seaborn plotly
    
    log_success "Backend dependencies installed"
}

# Install frontend dependencies
install_frontend_dependencies() {
    log_info "Installing frontend dependencies..."
    
    cd "$PROJECT_ROOT/aura_web_ui"
    
    # Install npm dependencies
    npm ci --production=false
    
    log_success "Frontend dependencies installed"
}

# Build frontend
build_frontend() {
    log_info "Building frontend application..."
    
    cd "$PROJECT_ROOT/aura_web_ui"
    
    # Build the application
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "DRY RUN: Would build frontend application"
    else
        npm run build
    fi
    
    log_success "Frontend build completed"
}

# Deploy configuration
deploy_configuration() {
    log_info "Deploying configuration files..."
    
    # Copy enhanced configuration
    local config_source="$PROJECT_ROOT/config/dependency_manager_enhanced.yaml"
    local config_target="$PROJECT_ROOT/config/dependency_manager.yaml"
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "DRY RUN: Would copy $config_source to $config_target"
    else
        cp "$config_source" "$config_target"
        log_success "Configuration deployed"
    fi
    
    # Validate configuration
    python3 -c "
import yaml
import sys
try:
    with open('$config_target', 'r') as f:
        config = yaml.safe_load(f)
    print('Configuration validation passed')
except Exception as e:
    print(f'Configuration validation failed: {e}')
    sys.exit(1)
    " || error_exit "Configuration validation failed"
}

# Start services
start_services() {
    log_info "Starting services..."
    
    cd "$PROJECT_ROOT"
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "DRY RUN: Would start services with docker-compose"
        return
    fi
    
    # Start infrastructure services
    docker-compose up -d neo4j redis milvus
    
    # Wait for services to be ready
    log_info "Waiting for services to be ready..."
    sleep 30
    
    # Start AURA services
    docker-compose up -d
    
    log_success "Services started"
}

# Run health checks
run_health_checks() {
    log_info "Running health checks..."
    
    local max_attempts=30
    local attempt=1
    
    while [[ $attempt -le $max_attempts ]]; do
        log_info "Health check attempt $attempt/$max_attempts"
        
        # Check health monitoring service
        if curl -f -s "${HEALTH_MONITORING_SERVICE_URL}/health" >/dev/null 2>&1; then
            log_success "Health monitoring service is healthy"
            break
        fi
        
        if [[ $attempt -eq $max_attempts ]]; then
            error_exit "Health checks failed after $max_attempts attempts"
        fi
        
        sleep 10
        ((attempt++))
    done
    
    # Run comprehensive health check
    if [[ "$DRY_RUN" != "true" ]]; then
        python3 "$PROJECT_ROOT/scripts/health_check.py" --comprehensive || error_exit "Comprehensive health check failed"
    fi
    
    log_success "Health checks passed"
}

# Run tests
run_tests() {
    if [[ "$SKIP_TESTS" == "true" ]]; then
        log_warning "Skipping tests as requested"
        return
    fi
    
    log_info "Running tests..."
    
    cd "$PROJECT_ROOT"
    
    # Activate virtual environment
    if [[ -d ".venv_aura" ]]; then
        source .venv_aura/bin/activate
    fi
    
    if [[ "$DRY_RUN" == "true" ]]; then
        log_info "DRY RUN: Would run test suite"
        return
    fi
    
    # Run backend tests
    python3 scripts/run_tests.py --unit --integration || error_exit "Backend tests failed"
    
    # Run frontend tests
    cd "$PROJECT_ROOT/aura_web_ui"
    npm test -- --watchAll=false || error_exit "Frontend tests failed"
    
    log_success "All tests passed"
}

# Verify deployment
verify_deployment() {
    log_info "Verifying deployment..."
    
    # Check API endpoints
    local endpoints=(
        "/api/v1/dependencies/graph"
        "/api/v1/dependencies/predictions"
        "/api/v1/dependencies/simulations"
        "/api/v1/dependencies/suggestions"
    )
    
    for endpoint in "${endpoints[@]}"; do
        local url="${HEALTH_MONITORING_SERVICE_URL}${endpoint}"
        if curl -f -s "$url" >/dev/null 2>&1; then
            log_success "Endpoint $endpoint is accessible"
        else
            log_warning "Endpoint $endpoint is not accessible"
        fi
    done
    
    # Check frontend
    local frontend_url="${FRONTEND_URL:-http://localhost:3000}"
    if curl -f -s "$frontend_url" >/dev/null 2>&1; then
        log_success "Frontend is accessible at $frontend_url"
    else
        log_warning "Frontend is not accessible at $frontend_url"
    fi
    
    log_success "Deployment verification completed"
}

# Cleanup function
cleanup() {
    log_info "Performing cleanup..."
    
    # Deactivate virtual environment if active
    if [[ -n "${VIRTUAL_ENV:-}" ]]; then
        deactivate || true
    fi
    
    log_success "Cleanup completed"
}

# Rollback function
rollback() {
    log_error "Deployment failed. Starting rollback..."
    
    if [[ -n "${BACKUP_DIR:-}" && -d "$BACKUP_DIR" ]]; then
        log_info "Restoring from backup: $BACKUP_DIR"
        
        # Restore configuration
        if [[ -d "$BACKUP_DIR/config" ]]; then
            cp -r "$BACKUP_DIR/config/"* "$PROJECT_ROOT/config/"
            log_success "Configuration restored"
        fi
        
        # Restore database (if backup exists)
        if [[ -f "$BACKUP_DIR/neo4j_backup.dump" ]]; then
            log_info "Database restore requires manual intervention"
            log_info "Backup location: $BACKUP_DIR/neo4j_backup.dump"
        fi
        
        # Restart services
        docker-compose restart
        
        log_success "Rollback completed"
    else
        log_error "No backup available for rollback"
    fi
}

# Main deployment function
main() {
    log_info "Starting AURA Dependency Manager Enhancements deployment"
    log_info "Environment: $DEPLOYMENT_ENV"
    log_info "Dry run: $DRY_RUN"
    
    # Set up error handling
    trap 'rollback' ERR
    trap 'cleanup' EXIT
    
    # Deployment steps
    validate_environment
    load_configuration
    create_backup
    install_backend_dependencies
    install_frontend_dependencies
    run_migrations
    deploy_configuration
    build_frontend
    start_services
    run_health_checks
    run_tests
    verify_deployment
    
    log_success "Deployment completed successfully!"
    log_info "Enhanced dependency management features are now available"
    
    # Print access information
    echo ""
    echo "Access Information:"
    echo "  Health Monitoring API: ${HEALTH_MONITORING_SERVICE_URL}"
    echo "  Frontend: ${FRONTEND_URL:-http://localhost:3000}"
    echo "  Documentation: ${PROJECT_ROOT}/docs/"
    echo ""
    echo "Next Steps:"
    echo "  1. Review the deployment logs"
    echo "  2. Test the enhanced features"
    echo "  3. Configure monitoring and alerting"
    echo "  4. Train prediction models with historical data"
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --env)
            DEPLOYMENT_ENV="$2"
            shift 2
            ;;
        --dry-run)
            DRY_RUN="true"
            shift
            ;;
        --skip-backup)
            SKIP_BACKUP="true"
            shift
            ;;
        --skip-tests)
            SKIP_TESTS="true"
            shift
            ;;
        --help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --env ENV          Deployment environment (default: production)"
            echo "  --dry-run          Perform a dry run without making changes"
            echo "  --skip-backup      Skip backup creation"
            echo "  --skip-tests       Skip test execution"
            echo "  --help             Show this help message"
            exit 0
            ;;
        *)
            error_exit "Unknown option: $1"
            ;;
    esac
done

# Run main function
main "$@"