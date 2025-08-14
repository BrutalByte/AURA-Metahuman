#!/bin/bash

# AURA Log Collection Script
# Collects logs from all services for debugging and support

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

# Create logs directory with timestamp
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
LOG_DIR="logs_${TIMESTAMP}"
mkdir -p "$LOG_DIR"

log_info "Collecting AURA logs to: $LOG_DIR"

# Function to collect Docker logs
collect_docker_logs() {
    log_info "Collecting Docker service logs..."
    
    # Check if docker-compose is available
    if command -v docker-compose >/dev/null 2>&1; then
        COMPOSE_CMD="docker-compose"
    elif docker compose version >/dev/null 2>&1; then
        COMPOSE_CMD="docker compose"
    else
        log_error "Docker Compose not found"
        return 1
    fi
    
    # Get list of services
    SERVICES=$($COMPOSE_CMD config --services 2>/dev/null || echo "")
    
    if [ -z "$SERVICES" ]; then
        log_warning "No Docker services found or docker-compose.yml not accessible"
        return 1
    fi
    
    # Collect logs for each service
    for service in $SERVICES; do
        log_info "Collecting logs for service: $service"
        
        # Get recent logs (last 1000 lines)
        $COMPOSE_CMD logs --tail=1000 "$service" > "$LOG_DIR/${service}_docker.log" 2>&1 || {
            log_warning "Failed to collect logs for $service"
            echo "Failed to collect logs for $service" > "$LOG_DIR/${service}_docker.log"
        }
        
        # Get service status
        $COMPOSE_CMD ps "$service" > "$LOG_DIR/${service}_status.txt" 2>&1 || {
            echo "Service not found or not running" > "$LOG_DIR/${service}_status.txt"
        }
    done
    
    # Collect overall Docker info
    log_info "Collecting Docker system information..."
    docker info > "$LOG_DIR/docker_info.txt" 2>&1 || {
        log_warning "Failed to collect Docker info"
        echo "Failed to collect Docker info" > "$LOG_DIR/docker_info.txt"
    }
    
    docker stats --no-stream > "$LOG_DIR/docker_stats.txt" 2>&1 || {
        log_warning "Failed to collect Docker stats"
        echo "Failed to collect Docker stats" > "$LOG_DIR/docker_stats.txt"
    }
    
    $COMPOSE_CMD ps > "$LOG_DIR/docker_compose_status.txt" 2>&1 || {
        echo "Failed to get compose status" > "$LOG_DIR/docker_compose_status.txt"
    }
}

# Function to collect system logs
collect_system_logs() {
    log_info "Collecting system information..."
    
    # System information
    uname -a > "$LOG_DIR/system_info.txt" 2>&1
    
    # Memory and disk usage
    free -h > "$LOG_DIR/memory_usage.txt" 2>&1
    df -h > "$LOG_DIR/disk_usage.txt" 2>&1
    
    # Process information
    ps aux --sort=-%cpu | head -20 > "$LOG_DIR/top_processes_cpu.txt" 2>&1
    ps aux --sort=-%mem | head -20 > "$LOG_DIR/top_processes_memory.txt" 2>&1
    
    # Network information
    netstat -tulpn > "$LOG_DIR/network_ports.txt" 2>&1 || {
        ss -tulpn > "$LOG_DIR/network_ports.txt" 2>&1 || {
            echo "Failed to collect network information" > "$LOG_DIR/network_ports.txt"
        }
    }
    
    # GPU information (if available)
    if command -v nvidia-smi >/dev/null 2>&1; then
        nvidia-smi > "$LOG_DIR/gpu_info.txt" 2>&1
    else
        echo "NVIDIA GPU not available" > "$LOG_DIR/gpu_info.txt"
    fi
}

# Function to collect application logs
collect_app_logs() {
    log_info "Collecting application logs..."
    
    # Desktop application log
    if [ -f "aura_desktop_app.log" ]; then
        cp "aura_desktop_app.log" "$LOG_DIR/"
        log_success "Collected desktop app log"
    else
        echo "Desktop app log not found" > "$LOG_DIR/aura_desktop_app.log"
    fi
    
    # Python logs (if any)
    find . -name "*.log" -type f -not -path "./logs_*/*" -not -path "./.git/*" -exec cp {} "$LOG_DIR/" \; 2>/dev/null || true
    
    # Check for crash dumps or error files
    find . -name "core.*" -o -name "*.crash" -o -name "*.dump" -type f -not -path "./.git/*" -exec cp {} "$LOG_DIR/" \; 2>/dev/null || true
}

# Function to collect configuration
collect_config() {
    log_info "Collecting configuration files..."
    
    # Environment configuration (sanitized)
    if [ -f ".env" ]; then
        # Remove sensitive information
        grep -v -E "(API_KEY|PASSWORD|TOKEN|SECRET)" .env > "$LOG_DIR/env_sanitized.txt" 2>/dev/null || {
            echo "Failed to sanitize .env file" > "$LOG_DIR/env_sanitized.txt"
        }
    else
        echo ".env file not found" > "$LOG_DIR/env_sanitized.txt"
    fi
    
    # Docker compose configuration
    if [ -f "docker-compose.yml" ]; then
        cp "docker-compose.yml" "$LOG_DIR/"
    fi
    
    # Configuration files
    if [ -d "config" ]; then
        cp -r config "$LOG_DIR/" 2>/dev/null || {
            log_warning "Failed to copy config directory"
        }
    fi
    
    # Package information
    if [ -f "requirements-desktop.txt" ]; then
        cp "requirements-desktop.txt" "$LOG_DIR/"
    fi
    
    if [ -f "aura_web_ui/package.json" ]; then
        cp "aura_web_ui/package.json" "$LOG_DIR/web_ui_package.json"
    fi
}

# Function to run health checks
collect_health_info() {
    log_info "Running health checks..."
    
    # System information script
    if [ -f "scripts/system_info.py" ]; then
        python scripts/system_info.py > "$LOG_DIR/system_health.txt" 2>&1 || {
            log_warning "Failed to run system info script"
            echo "Failed to run system info script" > "$LOG_DIR/system_health.txt"
        }
    fi
    
    # Health check script
    if [ -f "scripts/health_check.py" ]; then
        python scripts/health_check.py --json > "$LOG_DIR/service_health.json" 2>&1 || {
            log_warning "Failed to run health check script"
            echo "Failed to run health check script" > "$LOG_DIR/service_health.json"
        }
    fi
    
    # Environment validation
    if [ -f "scripts/validate_environment.py" ]; then
        python scripts/validate_environment.py > "$LOG_DIR/environment_validation.txt" 2>&1 || {
            log_warning "Failed to run environment validation"
            echo "Failed to run environment validation" > "$LOG_DIR/environment_validation.txt"
        }
    fi
}

# Function to create summary
create_summary() {
    log_info "Creating summary report..."
    
    cat > "$LOG_DIR/SUMMARY.md" << EOF
# AURA Log Collection Summary

**Collection Date:** $(date)
**System:** $(uname -s) $(uname -r)
**User:** $(whoami)
**Directory:** $(pwd)

## Files Collected

### Docker Logs
$(ls -la "$LOG_DIR"/*_docker.log 2>/dev/null | wc -l) service log files

### System Information
- system_info.txt: Basic system information
- memory_usage.txt: Memory usage
- disk_usage.txt: Disk usage
- network_ports.txt: Network port information
- gpu_info.txt: GPU information (if available)

### Application Logs
- aura_desktop_app.log: Desktop application log
- Additional .log files found in project

### Configuration
- env_sanitized.txt: Environment variables (sensitive data removed)
- docker-compose.yml: Docker configuration
- config/: Configuration directory
- requirements-desktop.txt: Python dependencies

### Health Checks
- system_health.txt: System health report
- service_health.json: Service health status
- environment_validation.txt: Environment validation results

## Quick Analysis

### Docker Services Status
$(cat "$LOG_DIR/docker_compose_status.txt" 2>/dev/null || echo "Docker status not available")

### System Resources
**Memory:** $(free -h | grep "Mem:" | awk '{print $3 "/" $2}' 2>/dev/null || echo "N/A")
**Disk:** $(df -h . | tail -1 | awk '{print $3 "/" $2 " (" $5 " used)"}' 2>/dev/null || echo "N/A")

### Recent Errors
$(grep -i "error\|exception\|failed" "$LOG_DIR"/*_docker.log 2>/dev/null | tail -10 || echo "No recent errors found in Docker logs")

## Next Steps

1. Review the SUMMARY.md file (this file)
2. Check service_health.json for service status
3. Look at individual service logs for specific issues
4. Review system_health.txt for system-level problems
5. Check troubleshooting guide: docs/TROUBLESHOOTING.md

## Support Information

When reporting issues, please include:
- This entire log directory
- Steps to reproduce the problem
- Expected vs actual behavior
- Any recent changes to the system

EOF
}

# Main execution
main() {
    echo "=================================================="
    echo "         AURA Log Collection Script"
    echo "=================================================="
    echo
    
    # Check if we're in the right directory
    if [ ! -f "docker-compose.yml" ]; then
        log_error "docker-compose.yml not found. Please run this script from the AURA root directory."
        exit 1
    fi
    
    # Collect all logs
    collect_docker_logs
    collect_system_logs
    collect_app_logs
    collect_config
    collect_health_info
    create_summary
    
    # Create archive
    log_info "Creating archive..."
    tar -czf "${LOG_DIR}.tar.gz" "$LOG_DIR" 2>/dev/null || {
        log_warning "Failed to create archive, logs available in directory: $LOG_DIR"
    }
    
    echo
    echo "=================================================="
    log_success "Log collection completed!"
    echo "=================================================="
    echo
    log_info "Logs collected in: $LOG_DIR"
    if [ -f "${LOG_DIR}.tar.gz" ]; then
        log_info "Archive created: ${LOG_DIR}.tar.gz"
    fi
    echo
    log_info "Next steps:"
    echo "  1. Review $LOG_DIR/SUMMARY.md for overview"
    echo "  2. Check individual log files for specific issues"
    echo "  3. Share ${LOG_DIR}.tar.gz when reporting issues"
    echo
    log_info "For immediate help, see: docs/TROUBLESHOOTING.md"
}

# Run main function
main "$@"