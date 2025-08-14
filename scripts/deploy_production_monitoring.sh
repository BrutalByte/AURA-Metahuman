#!/bin/bash

# Production Deployment Script for Dependency Manager Enhanced Monitoring
# This script deploys the enhanced monitoring and observability components to production

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
DEPLOYMENT_ENV="${DEPLOYMENT_ENV:-production}"
DEPLOYMENT_VERSION="${DEPLOYMENT_VERSION:-2.0.0}"
BACKUP_ENABLED="${BACKUP_ENABLED:-true}"
ROLLBACK_ENABLED="${ROLLBACK_ENABLED:-true}"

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

# Cleanup function
cleanup() {
    log_info "Cleaning up temporary files..."
    rm -f /tmp/deployment_*.log
    rm -f /tmp/backup_*.sql
}

# Set up error handling
trap cleanup EXIT
trap 'error_exit "Deployment failed at line $LINENO"' ERR

# Check prerequisites
check_prerequisites() {
    log_info "Checking deployment prerequisites..."
    
    # Check if running as root or with sudo
    if [[ $EUID -ne 0 ]]; then
        error_exit "This script must be run as root or with sudo"
    fi
    
    # Check required commands
    local required_commands=("docker" "docker-compose" "systemctl" "nginx" "psql" "redis-cli")
    for cmd in "${required_commands[@]}"; do
        if ! command -v "$cmd" &> /dev/null; then
            error_exit "Required command '$cmd' is not installed"
        fi
    done
    
    # Check Docker daemon
    if ! docker info &> /dev/null; then
        error_exit "Docker daemon is not running"
    fi
    
    # Check available disk space (minimum 10GB)
    local available_space=$(df / | awk 'NR==2 {print $4}')
    if [[ $available_space -lt 10485760 ]]; then  # 10GB in KB
        error_exit "Insufficient disk space. At least 10GB required"
    fi
    
    # Check memory (minimum 4GB)
    local available_memory=$(free -m | awk 'NR==2{print $7}')
    if [[ $available_memory -lt 4096 ]]; then
        log_warning "Less than 4GB memory available. Performance may be affected"
    fi
    
    log_success "Prerequisites check completed"
}

# Create backup
create_backup() {
    if [[ "$BACKUP_ENABLED" != "true" ]]; then
        log_info "Backup disabled, skipping..."
        return 0
    fi
    
    log_info "Creating backup before deployment..."
    
    local backup_dir="/var/backups/aura/$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$backup_dir"
    
    # Backup database
    if systemctl is-active --quiet postgresql; then
        log_info "Backing up PostgreSQL database..."
        sudo -u postgres pg_dump aura_dependency_manager > "$backup_dir/database.sql"
    fi
    
    # Backup Redis data
    if systemctl is-active --quiet redis; then
        log_info "Backing up Redis data..."
        cp /var/lib/redis/dump.rdb "$backup_dir/redis_dump.rdb" 2>/dev/null || true
    fi
    
    # Backup configuration files
    log_info "Backing up configuration files..."
    cp -r /etc/aura "$backup_dir/config" 2>/dev/null || true
    cp -r "$PROJECT_ROOT/config" "$backup_dir/project_config"
    
    # Backup logs
    log_info "Backing up logs..."
    cp -r /var/log/aura "$backup_dir/logs" 2>/dev/null || true
    
    # Create backup manifest
    cat > "$backup_dir/manifest.txt" << EOF
Backup created: $(date)
Environment: $DEPLOYMENT_ENV
Version: $DEPLOYMENT_VERSION
Backup directory: $backup_dir
EOF
    
    log_success "Backup created at $backup_dir"
    echo "$backup_dir" > /tmp/backup_location.txt
}

# Stop services
stop_services() {
    log_info "Stopping existing services..."
    
    # Stop AURA services
    systemctl stop aura-dependency-manager 2>/dev/null || true
    systemctl stop aura-web-server 2>/dev/null || true
    systemctl stop aura-monitoring 2>/dev/null || true
    
    # Stop Docker containers
    cd "$PROJECT_ROOT"
    docker-compose down --remove-orphans 2>/dev/null || true
    
    log_success "Services stopped"
}

# Update system packages
update_system() {
    log_info "Updating system packages..."
    
    # Update package lists
    apt-get update -qq
    
    # Install/update required packages
    apt-get install -y \
        curl \
        wget \
        unzip \
        jq \
        htop \
        iotop \
        netstat-nat \
        tcpdump \
        strace \
        lsof \
        tree \
        vim \
        git \
        build-essential \
        python3-dev \
        python3-pip \
        python3-venv \
        nodejs \
        npm \
        nginx \
        postgresql-client \
        redis-tools \
        logrotate \
        cron \
        supervisor
    
    log_success "System packages updated"
}

# Setup directories and permissions
setup_directories() {
    log_info "Setting up directories and permissions..."
    
    # Create application directories
    mkdir -p /opt/aura
    mkdir -p /var/log/aura
    mkdir -p /var/lib/aura
    mkdir -p /etc/aura
    mkdir -p /var/backups/aura
    
    # Create user and group
    if ! id "aura" &>/dev/null; then
        useradd -r -s /bin/false -d /opt/aura aura
    fi
    
    # Set ownership and permissions
    chown -R aura:aura /opt/aura
    chown -R aura:aura /var/log/aura
    chown -R aura:aura /var/lib/aura
    chown -R root:aura /etc/aura
    chmod -R 750 /etc/aura
    chmod -R 755 /var/log/aura
    
    log_success "Directories and permissions configured"
}

# Deploy application code
deploy_application() {
    log_info "Deploying application code..."
    
    # Copy application files
    cp -r "$PROJECT_ROOT/services" /opt/aura/
    cp -r "$PROJECT_ROOT/core_modules" /opt/aura/
    cp -r "$PROJECT_ROOT/aura_web_ui" /opt/aura/
    cp -r "$PROJECT_ROOT/config" /opt/aura/
    cp -r "$PROJECT_ROOT/scripts" /opt/aura/
    cp "$PROJECT_ROOT/docker-compose.yml" /opt/aura/
    cp "$PROJECT_ROOT/requirements-desktop.txt" /opt/aura/
    
    # Set ownership
    chown -R aura:aura /opt/aura
    
    # Make scripts executable
    chmod +x /opt/aura/scripts/*.sh
    
    log_success "Application code deployed"
}

# Setup Python environment
setup_python_environment() {
    log_info "Setting up Python environment..."
    
    cd /opt/aura
    
    # Create virtual environment
    sudo -u aura python3 -m venv .venv_aura
    
    # Activate virtual environment and install dependencies
    sudo -u aura bash -c "
        source .venv_aura/bin/activate
        pip install --upgrade pip
        pip install -r requirements-desktop.txt
        pip install gunicorn uvicorn[standard] supervisor
    "
    
    log_success "Python environment configured"
}

# Setup Node.js environment
setup_nodejs_environment() {
    log_info "Setting up Node.js environment..."
    
    cd /opt/aura/aura_web_ui
    
    # Install Node.js dependencies
    sudo -u aura npm install
    
    # Build production assets
    sudo -u aura npm run build
    
    log_success "Node.js environment configured"
}

# Configure databases
configure_databases() {
    log_info "Configuring databases..."
    
    # PostgreSQL configuration
    if systemctl is-active --quiet postgresql; then
        log_info "Configuring PostgreSQL..."
        
        # Create database and user if they don't exist
        sudo -u postgres psql -c "CREATE DATABASE aura_dependency_manager;" 2>/dev/null || true
        sudo -u postgres psql -c "CREATE USER aura WITH PASSWORD '${DB_PASSWORD:-aura123}';" 2>/dev/null || true
        sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE aura_dependency_manager TO aura;" 2>/dev/null || true
        
        # Run migrations
        cd /opt/aura
        sudo -u aura bash -c "
            source .venv_aura/bin/activate
            python scripts/migrations/001_create_enhanced_dependency_schema.py
        "
    else
        log_warning "PostgreSQL is not running. Database configuration skipped."
    fi
    
    # Redis configuration
    if systemctl is-active --quiet redis; then
        log_info "Redis is running and configured"
    else
        log_warning "Redis is not running. Cache functionality may be limited."
    fi
    
    log_success "Database configuration completed"
}

# Configure monitoring
configure_monitoring() {
    log_info "Configuring monitoring and observability..."
    
    # Copy monitoring configuration
    cp "$PROJECT_ROOT/config/production/monitoring_config.yaml" /etc/aura/
    
    # Setup Prometheus configuration
    mkdir -p /etc/prometheus
    cat > /etc/prometheus/prometheus.yml << EOF
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - "/etc/prometheus/rules/*.yml"

scrape_configs:
  - job_name: 'aura-dependency-manager'
    static_configs:
      - targets: ['localhost:9090']
    scrape_interval: 15s
    metrics_path: /metrics
    
  - job_name: 'node-exporter'
    static_configs:
      - targets: ['localhost:9100']
    scrape_interval: 15s
    
  - job_name: 'postgres-exporter'
    static_configs:
      - targets: ['localhost:9187']
    scrape_interval: 30s
    
  - job_name: 'redis-exporter'
    static_configs:
      - targets: ['localhost:9121']
    scrape_interval: 30s

alerting:
  alertmanagers:
    - static_configs:
        - targets:
          - localhost:9093
EOF
    
    # Setup Grafana dashboards
    mkdir -p /etc/grafana/provisioning/dashboards
    mkdir -p /etc/grafana/provisioning/datasources
    
    # Grafana datasource configuration
    cat > /etc/grafana/provisioning/datasources/prometheus.yml << EOF
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://localhost:9090
    isDefault: true
    editable: true
EOF
    
    log_success "Monitoring configuration completed"
}

# Configure web server
configure_web_server() {
    log_info "Configuring web server..."
    
    # Nginx configuration
    cat > /etc/nginx/sites-available/aura-dependency-manager << EOF
server {
    listen 80;
    server_name ${SERVER_NAME:-localhost};
    
    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    
    # Main application
    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 30s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
    
    # Monitoring dashboard
    location /monitoring/ {
        proxy_pass http://127.0.0.1:8099/;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
    
    # Metrics endpoint
    location /metrics {
        proxy_pass http://127.0.0.1:9090/metrics;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        
        # Restrict access to metrics
        allow 127.0.0.1;
        allow 10.0.0.0/8;
        allow 172.16.0.0/12;
        allow 192.168.0.0/16;
        deny all;
    }
    
    # Health check endpoint
    location /health {
        proxy_pass http://127.0.0.1:8098/health;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        access_log off;
    }
    
    # Static files
    location /static/ {
        alias /opt/aura/aura_web_ui/dist/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
    
    # Logs
    access_log /var/log/nginx/aura-access.log;
    error_log /var/log/nginx/aura-error.log;
}
EOF
    
    # Enable site
    ln -sf /etc/nginx/sites-available/aura-dependency-manager /etc/nginx/sites-enabled/
    
    # Test nginx configuration
    nginx -t
    
    log_success "Web server configuration completed"
}

# Setup systemd services
setup_systemd_services() {
    log_info "Setting up systemd services..."
    
    # Main application service
    cat > /etc/systemd/system/aura-dependency-manager.service << EOF
[Unit]
Description=AURA Dependency Manager Enhanced
After=network.target postgresql.service redis.service
Wants=postgresql.service redis.service

[Service]
Type=forking
User=aura
Group=aura
WorkingDirectory=/opt/aura
Environment=PATH=/opt/aura/.venv_aura/bin
Environment=PYTHONPATH=/opt/aura
ExecStart=/opt/aura/.venv_aura/bin/gunicorn --daemon --bind 127.0.0.1:8080 --workers 4 --worker-class uvicorn.workers.UvicornWorker services.aura_web_server.main:app
ExecReload=/bin/kill -s HUP \$MAINPID
KillMode=mixed
TimeoutStopSec=5
PrivateTmp=true
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
    
    # Monitoring service
    cat > /etc/systemd/system/aura-monitoring.service << EOF
[Unit]
Description=AURA Monitoring and Observability Dashboard
After=network.target aura-dependency-manager.service
Wants=aura-dependency-manager.service

[Service]
Type=simple
User=aura
Group=aura
WorkingDirectory=/opt/aura
Environment=PATH=/opt/aura/.venv_aura/bin
Environment=PYTHONPATH=/opt/aura
ExecStart=/opt/aura/.venv_aura/bin/python -m services.health_monitoring.monitoring.observability_dashboard
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF
    
    # Health monitoring service
    cat > /etc/systemd/system/aura-health-monitor.service << EOF
[Unit]
Description=AURA Health Monitor
After=network.target

[Service]
Type=simple
User=aura
Group=aura
WorkingDirectory=/opt/aura
Environment=PATH=/opt/aura/.venv_aura/bin
Environment=PYTHONPATH=/opt/aura
ExecStart=/opt/aura/.venv_aura/bin/python -m services.health_monitoring.monitoring.metrics_collector
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF
    
    # Reload systemd
    systemctl daemon-reload
    
    log_success "Systemd services configured"
}

# Setup log rotation
setup_log_rotation() {
    log_info "Setting up log rotation..."
    
    cat > /etc/logrotate.d/aura << EOF
/var/log/aura/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 aura aura
    postrotate
        systemctl reload aura-dependency-manager 2>/dev/null || true
        systemctl reload aura-monitoring 2>/dev/null || true
    endscript
}

/var/log/aura/*.json {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 aura aura
}
EOF
    
    log_success "Log rotation configured"
}

# Setup monitoring and alerting
setup_monitoring_alerting() {
    log_info "Setting up monitoring and alerting..."
    
    # Install and configure Prometheus
    if ! command -v prometheus &> /dev/null; then
        log_info "Installing Prometheus..."
        cd /tmp
        wget -q https://github.com/prometheus/prometheus/releases/download/v2.40.0/prometheus-2.40.0.linux-amd64.tar.gz
        tar xzf prometheus-2.40.0.linux-amd64.tar.gz
        cp prometheus-2.40.0.linux-amd64/prometheus /usr/local/bin/
        cp prometheus-2.40.0.linux-amd64/promtool /usr/local/bin/
        rm -rf prometheus-2.40.0.linux-amd64*
        
        # Create Prometheus user and directories
        useradd -r -s /bin/false prometheus 2>/dev/null || true
        mkdir -p /etc/prometheus /var/lib/prometheus
        chown prometheus:prometheus /etc/prometheus /var/lib/prometheus
        
        # Create Prometheus systemd service
        cat > /etc/systemd/system/prometheus.service << EOF
[Unit]
Description=Prometheus
After=network.target

[Service]
User=prometheus
Group=prometheus
Type=simple
ExecStart=/usr/local/bin/prometheus \\
    --config.file /etc/prometheus/prometheus.yml \\
    --storage.tsdb.path /var/lib/prometheus/ \\
    --web.console.templates=/etc/prometheus/consoles \\
    --web.console.libraries=/etc/prometheus/console_libraries \\
    --web.listen-address=0.0.0.0:9090 \\
    --web.enable-lifecycle
Restart=always

[Install]
WantedBy=multi-user.target
EOF
        
        systemctl daemon-reload
        systemctl enable prometheus
    fi
    
    # Install and configure Node Exporter
    if ! command -v node_exporter &> /dev/null; then
        log_info "Installing Node Exporter..."
        cd /tmp
        wget -q https://github.com/prometheus/node_exporter/releases/download/v1.4.0/node_exporter-1.4.0.linux-amd64.tar.gz
        tar xzf node_exporter-1.4.0.linux-amd64.tar.gz
        cp node_exporter-1.4.0.linux-amd64/node_exporter /usr/local/bin/
        rm -rf node_exporter-1.4.0.linux-amd64*
        
        # Create Node Exporter systemd service
        cat > /etc/systemd/system/node_exporter.service << EOF
[Unit]
Description=Node Exporter
After=network.target

[Service]
User=nobody
Group=nobody
Type=simple
ExecStart=/usr/local/bin/node_exporter
Restart=always

[Install]
WantedBy=multi-user.target
EOF
        
        systemctl daemon-reload
        systemctl enable node_exporter
    fi
    
    log_success "Monitoring and alerting configured"
}

# Start services
start_services() {
    log_info "Starting services..."
    
    # Start system services
    systemctl start postgresql 2>/dev/null || true
    systemctl start redis 2>/dev/null || true
    systemctl start prometheus 2>/dev/null || true
    systemctl start node_exporter 2>/dev/null || true
    
    # Start AURA services
    systemctl enable aura-dependency-manager
    systemctl enable aura-monitoring
    systemctl enable aura-health-monitor
    
    systemctl start aura-health-monitor
    sleep 5
    systemctl start aura-dependency-manager
    sleep 10
    systemctl start aura-monitoring
    
    # Start web server
    systemctl reload nginx
    systemctl start nginx
    
    log_success "Services started"
}

# Verify deployment
verify_deployment() {
    log_info "Verifying deployment..."
    
    local failed_checks=0
    
    # Check service status
    local services=("aura-dependency-manager" "aura-monitoring" "aura-health-monitor" "nginx" "postgresql" "redis")
    for service in "${services[@]}"; do
        if systemctl is-active --quiet "$service"; then
            log_success "$service is running"
        else
            log_error "$service is not running"
            ((failed_checks++))
        fi
    done
    
    # Check HTTP endpoints
    local endpoints=(
        "http://localhost:8080/health:Main application health"
        "http://localhost:8099/api/health:Monitoring dashboard health"
        "http://localhost:8098/health:Health monitor"
        "http://localhost:9090/-/healthy:Prometheus health"
    )
    
    for endpoint_info in "${endpoints[@]}"; do
        local endpoint="${endpoint_info%%:*}"
        local description="${endpoint_info##*:}"
        
        if curl -sf "$endpoint" > /dev/null 2>&1; then
            log_success "$description is accessible"
        else
            log_error "$description is not accessible at $endpoint"
            ((failed_checks++))
        fi
    done
    
    # Check database connectivity
    if sudo -u aura psql -h localhost -U aura -d aura_dependency_manager -c "SELECT 1;" > /dev/null 2>&1; then
        log_success "Database connectivity verified"
    else
        log_error "Database connectivity failed"
        ((failed_checks++))
    fi
    
    # Check Redis connectivity
    if redis-cli ping > /dev/null 2>&1; then
        log_success "Redis connectivity verified"
    else
        log_error "Redis connectivity failed"
        ((failed_checks++))
    fi
    
    # Check log files
    if [[ -f /var/log/aura/dependency-manager-enhanced.log ]]; then
        log_success "Application logs are being written"
    else
        log_warning "Application log file not found"
    fi
    
    if [[ $failed_checks -eq 0 ]]; then
        log_success "All deployment verification checks passed"
        return 0
    else
        log_error "$failed_checks verification checks failed"
        return 1
    fi
}

# Create rollback script
create_rollback_script() {
    if [[ "$ROLLBACK_ENABLED" != "true" ]]; then
        return 0
    fi
    
    log_info "Creating rollback script..."
    
    local backup_location
    if [[ -f /tmp/backup_location.txt ]]; then
        backup_location=$(cat /tmp/backup_location.txt)
    else
        backup_location="/var/backups/aura/latest"
    fi
    
    cat > /opt/aura/rollback.sh << EOF
#!/bin/bash
# Rollback script for AURA Dependency Manager deployment
# Generated on: $(date)
# Backup location: $backup_location

set -euo pipefail

echo "Starting rollback process..."

# Stop services
systemctl stop aura-dependency-manager aura-monitoring aura-health-monitor

# Restore database
if [[ -f "$backup_location/database.sql" ]]; then
    echo "Restoring database..."
    sudo -u postgres psql aura_dependency_manager < "$backup_location/database.sql"
fi

# Restore Redis data
if [[ -f "$backup_location/redis_dump.rdb" ]]; then
    echo "Restoring Redis data..."
    systemctl stop redis
    cp "$backup_location/redis_dump.rdb" /var/lib/redis/dump.rdb
    chown redis:redis /var/lib/redis/dump.rdb
    systemctl start redis
fi

# Restore configuration
if [[ -d "$backup_location/config" ]]; then
    echo "Restoring configuration..."
    cp -r "$backup_location/config"/* /etc/aura/
fi

# Start services
systemctl start aura-dependency-manager aura-monitoring aura-health-monitor

echo "Rollback completed successfully"
EOF
    
    chmod +x /opt/aura/rollback.sh
    chown aura:aura /opt/aura/rollback.sh
    
    log_success "Rollback script created at /opt/aura/rollback.sh"
}

# Generate deployment report
generate_deployment_report() {
    log_info "Generating deployment report..."
    
    local report_file="/var/log/aura/deployment_$(date +%Y%m%d_%H%M%S).log"
    
    cat > "$report_file" << EOF
AURA Dependency Manager Enhanced - Deployment Report
==================================================

Deployment Date: $(date)
Environment: $DEPLOYMENT_ENV
Version: $DEPLOYMENT_VERSION
Deployed by: $(whoami)
Server: $(hostname)

System Information:
- OS: $(lsb_release -d | cut -f2)
- Kernel: $(uname -r)
- Architecture: $(uname -m)
- CPU Cores: $(nproc)
- Memory: $(free -h | awk 'NR==2{print $2}')
- Disk Space: $(df -h / | awk 'NR==2{print $2}')

Services Status:
$(systemctl is-active aura-dependency-manager aura-monitoring aura-health-monitor nginx postgresql redis prometheus node_exporter 2>/dev/null | paste <(echo -e "aura-dependency-manager\naura-monitoring\naura-health-monitor\nnginx\npostgresql\nredis\nprometheus\nnode_exporter") -)

Network Endpoints:
- Main Application: http://$(hostname):80
- Monitoring Dashboard: http://$(hostname):80/monitoring/
- Health Check: http://$(hostname):80/health
- Metrics: http://$(hostname):80/metrics
- Prometheus: http://$(hostname):9090

Configuration Files:
- Main Config: /etc/aura/monitoring_config.yaml
- Nginx Config: /etc/nginx/sites-available/aura-dependency-manager
- Systemd Services: /etc/systemd/system/aura-*.service

Log Files:
- Application Logs: /var/log/aura/
- Nginx Logs: /var/log/nginx/aura-*.log
- System Logs: journalctl -u aura-*

Backup Location: $(cat /tmp/backup_location.txt 2>/dev/null || echo "No backup created")
Rollback Script: /opt/aura/rollback.sh

Deployment Status: $(if verify_deployment &>/dev/null; then echo "SUCCESS"; else echo "FAILED"; fi)

EOF
    
    log_success "Deployment report generated: $report_file"
}

# Main deployment function
main() {
    log_info "Starting AURA Dependency Manager Enhanced deployment..."
    log_info "Environment: $DEPLOYMENT_ENV"
    log_info "Version: $DEPLOYMENT_VERSION"
    
    # Deployment steps
    check_prerequisites
    create_backup
    stop_services
    update_system
    setup_directories
    deploy_application
    setup_python_environment
    setup_nodejs_environment
    configure_databases
    configure_monitoring
    configure_web_server
    setup_systemd_services
    setup_log_rotation
    setup_monitoring_alerting
    start_services
    
    # Wait for services to stabilize
    log_info "Waiting for services to stabilize..."
    sleep 30
    
    # Verify deployment
    if verify_deployment; then
        create_rollback_script
        generate_deployment_report
        
        log_success "Deployment completed successfully!"
        log_info "Access the application at: http://$(hostname)"
        log_info "Access the monitoring dashboard at: http://$(hostname)/monitoring/"
        log_info "View logs with: journalctl -u aura-dependency-manager -f"
        
        if [[ "$ROLLBACK_ENABLED" == "true" ]]; then
            log_info "Rollback script available at: /opt/aura/rollback.sh"
        fi
    else
        log_error "Deployment verification failed!"
        log_info "Check logs for details: journalctl -u aura-* --since '10 minutes ago'"
        
        if [[ "$ROLLBACK_ENABLED" == "true" ]]; then
            log_info "Consider running rollback: /opt/aura/rollback.sh"
        fi
        
        exit 1
    fi
}

# Script entry point
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi