# AURA Production Deployment Guide

*Last updated: 2025-01-30*

## Overview

This guide covers deploying AURA in production environments. AURA has completed comprehensive system testing and validation phases and is production-ready with all critical components operational.

## Production Readiness Status ✅

AURA has successfully completed:
- ✅ **System Integration Testing**: Complete end-to-end testing scenarios validated
- ✅ **Performance Testing**: Load testing, stress testing, and resource optimization completed
- ✅ **Security Validation**: Advanced security framework fully integrated and tested
- ✅ **Production Readiness**: Security configurations, backup procedures, and monitoring systems validated

## Deployment Options

### 1. Single Server Deployment (Recommended)

Suitable for most production workloads with up to 100 concurrent users.

#### Hardware Requirements
- **CPU**: 8+ cores (16+ recommended)
- **RAM**: 32GB (64GB recommended)
- **Storage**: 200GB SSD (500GB recommended)
- **GPU**: NVIDIA with 16GB+ VRAM (optional but recommended)
- **Network**: 1Gbps connection

#### Software Requirements
- **OS**: Ubuntu 20.04+ LTS, CentOS 8+, or RHEL 8+
- **Docker**: 20.10+
- **Docker Compose**: 2.0+
- **Python**: 3.10+
- **Node.js**: 18+

### 2. Multi-Server Deployment

For high-availability and scalability requirements.

#### Architecture
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Load Balancer │    │   App Server 1  │    │   App Server 2  │
│    (HAProxy)    │────│     (AURA)      │    │     (AURA)      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │                        │
                       ┌─────────────────┐    ┌─────────────────┐
                       │   Database      │    │   Shared        │
                       │   Cluster       │    │   Storage       │
                       └─────────────────┘    └─────────────────┘
```

## Pre-Deployment Checklist

### System Preparation
- [ ] Server meets hardware requirements
- [ ] Operating system is updated and secured
- [ ] Docker and Docker Compose are installed
- [ ] Firewall rules are configured
- [ ] SSL certificates are obtained (if using HTTPS)
- [ ] Backup storage is configured
- [ ] Monitoring infrastructure is prepared

### Security Configuration
- [ ] API keys are generated and secured
- [ ] Database passwords are set
- [ ] JWT secrets are configured
- [ ] Network security groups are configured
- [ ] User accounts and permissions are set up
- [ ] Audit logging is enabled

### Resource Planning
- [ ] Storage requirements are calculated
- [ ] Network bandwidth is planned
- [ ] Backup strategy is defined
- [ ] Disaster recovery plan is prepared
- [ ] Monitoring and alerting are configured

## Installation Steps

### Step 1: System Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install required packages
sudo apt install -y curl wget git python3 python3-pip nodejs npm

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Logout and login to apply Docker group membership
```

### Step 2: AURA Installation

```bash
# Clone repository
git clone <repository-url> /opt/aura
cd /opt/aura

# Set proper ownership
sudo chown -R $USER:$USER /opt/aura

# Copy and configure environment
cp .env.example .env
```

### Step 3: Production Configuration

Edit `/opt/aura/.env` with production settings:

```env
# Environment
ENVIRONMENT=production
DEBUG=false

# API Keys (Required)
BRAVE_API_KEY=your_production_brave_api_key
HF_TOKEN=your_production_huggingface_token

# Database Configuration
NEO4J_PASSWORD=your_secure_neo4j_password
POSTGRES_PASSWORD=your_secure_postgres_password

# Security Configuration
JWT_SECRET=your_secure_jwt_secret_32_chars_minimum
ENCRYPTION_KEY_FILE=/opt/aura/config/production/encryption.key

# Performance Configuration
VLLM_GPU_UTILIZATION=0.8
REDIS_MAX_MEMORY=4gb
CACHE_TTL=3600

# Monitoring Configuration
PROMETHEUS_ENABLED=true
GRAFANA_ENABLED=true
HEALTH_CHECK_INTERVAL=30

# Network Configuration
WEB_SERVER_HOST=0.0.0.0
WEB_SERVER_PORT=8090
HEALTH_MONITOR_PORT=8097

# SSL Configuration (if using HTTPS)
SSL_ENABLED=true
SSL_CERT_PATH=/opt/aura/ssl/cert.pem
SSL_KEY_PATH=/opt/aura/ssl/key.pem
```

### Step 4: Security Setup

```bash
# Create production configuration directory
sudo mkdir -p /opt/aura/config/production
sudo chmod 700 /opt/aura/config/production

# Generate encryption key
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())" | sudo tee /opt/aura/config/production/encryption.key
sudo chmod 600 /opt/aura/config/production/encryption.key

# Set up SSL certificates (if using HTTPS)
sudo mkdir -p /opt/aura/ssl
# Copy your SSL certificates to /opt/aura/ssl/
sudo chmod 600 /opt/aura/ssl/*
```

### Step 5: Build and Deploy

```bash
# Install Python dependencies
python3 -m venv .venv_aura
source .venv_aura/bin/activate
pip install -r requirements-desktop.txt

# Build web interface
cd aura_web_ui
npm install
npm run build
cd ..

# Generate gRPC code
bash scripts/generate_grpc.sh

# Build Docker images
docker-compose -f docker-compose.prod.yml build

# Start services
docker-compose -f docker-compose.prod.yml up -d
```

### Step 6: Validation

```bash
# Run deployment validation
python scripts/validate_deployment.py --production

# Check service health
curl http://localhost:8097/api/v1/health/status

# Verify all services are running
docker-compose -f docker-compose.prod.yml ps

# Test basic functionality
curl http://localhost:8090/api/v1/health
```

## Production Configuration

### Docker Compose Production Override

Create `docker-compose.prod.yml`:

```yaml
version: '3.8'

services:
  aura-web-server:
    restart: unless-stopped
    environment:
      - ENVIRONMENT=production
      - DEBUG=false
    volumes:
      - /opt/aura/logs:/app/logs
      - /opt/aura/config/production:/app/config/production:ro
    deploy:
      resources:
        limits:
          memory: 2G
        reservations:
          memory: 1G

  aura-llm-service:
    restart: unless-stopped
    deploy:
      resources:
        limits:
          memory: 16G
        reservations:
          memory: 8G
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]

  neo4j:
    restart: unless-stopped
    environment:
      - NEO4J_AUTH=neo4j/${NEO4J_PASSWORD}
      - NEO4J_dbms_memory_heap_initial__size=2G
      - NEO4J_dbms_memory_heap_max__size=4G
    volumes:
      - neo4j_data:/data
      - neo4j_logs:/logs
      - /opt/aura/backups/neo4j:/backups

  milvus-standalone:
    restart: unless-stopped
    volumes:
      - milvus_data:/var/lib/milvus
      - /opt/aura/backups/milvus:/backups

volumes:
  neo4j_data:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /opt/aura/data/neo4j
  milvus_data:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /opt/aura/data/milvus
```

### Nginx Reverse Proxy (Optional)

Create `/etc/nginx/sites-available/aura`:

```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /opt/aura/ssl/cert.pem;
    ssl_certificate_key /opt/aura/ssl/key.pem;

    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains";

    # Main application
    location / {
        proxy_pass http://localhost:8090;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket support
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    # Health monitoring
    location /health/ {
        proxy_pass http://localhost:8097/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## Monitoring and Observability

### Health Monitoring

AURA includes comprehensive health monitoring:

```bash
# Check overall system health
curl http://localhost:8097/api/v1/health/status

# Check specific service health
curl http://localhost:8097/api/v1/health/service/llm-service

# View recovery status
curl http://localhost:8097/api/v1/recovery/status

# Check dependency graph
curl http://localhost:8097/api/v1/dependencies/graph
```

### Metrics Collection

Access metrics through the API:

```bash
# Current metrics
curl http://localhost:8097/api/v1/metrics/current/llm_service

# Metric summaries
curl http://localhost:8097/api/v1/metrics/llm_service/cpu_usage/summary

# Trend analysis
curl http://localhost:8097/api/v1/metrics/llm_service/response_time/trends?lookback_hours=24
```

### Log Management

Configure centralized logging:

```bash
# Create log directories
sudo mkdir -p /opt/aura/logs/{web-server,llm-service,speech-service,memory-service}
sudo chown -R $USER:$USER /opt/aura/logs

# Configure log rotation
sudo tee /etc/logrotate.d/aura << EOF
/opt/aura/logs/*.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    create 644 $USER $USER
}
EOF
```

## Backup and Recovery

### Automated Backup Script

Create `/opt/aura/scripts/backup.sh`:

```bash
#!/bin/bash

BACKUP_DIR="/opt/aura/backups"
DATE=$(date +%Y%m%d_%H%M%S)

# Create backup directory
mkdir -p "$BACKUP_DIR/$DATE"

# Backup Neo4j database
docker exec aura-neo4j-1 neo4j-admin dump --database=neo4j --to=/backups/neo4j_$DATE.dump

# Backup Milvus data
docker exec aura-milvus-standalone-1 tar -czf /backups/milvus_$DATE.tar.gz /var/lib/milvus

# Backup configuration
cp -r /opt/aura/config "$BACKUP_DIR/$DATE/"
cp /opt/aura/.env "$BACKUP_DIR/$DATE/"

# Backup logs
tar -czf "$BACKUP_DIR/$DATE/logs_$DATE.tar.gz" /opt/aura/logs

# Clean old backups (keep 30 days)
find "$BACKUP_DIR" -type d -mtime +30 -exec rm -rf {} +

echo "Backup completed: $BACKUP_DIR/$DATE"
```

### Recovery Procedures

```bash
# Stop services
docker-compose -f docker-compose.prod.yml down

# Restore Neo4j database
docker run --rm -v neo4j_data:/data -v /opt/aura/backups:/backups neo4j:latest \
  neo4j-admin load --from=/backups/neo4j_YYYYMMDD_HHMMSS.dump --database=neo4j --force

# Restore Milvus data
docker run --rm -v milvus_data:/var/lib/milvus -v /opt/aura/backups:/backups alpine \
  tar -xzf /backups/milvus_YYYYMMDD_HHMMSS.tar.gz -C /

# Restore configuration
cp -r /opt/aura/backups/YYYYMMDD_HHMMSS/config/* /opt/aura/config/
cp /opt/aura/backups/YYYYMMDD_HHMMSS/.env /opt/aura/

# Start services
docker-compose -f docker-compose.prod.yml up -d
```

## Performance Tuning

### System Optimization

```bash
# Increase file descriptor limits
echo "* soft nofile 65536" | sudo tee -a /etc/security/limits.conf
echo "* hard nofile 65536" | sudo tee -a /etc/security/limits.conf

# Optimize kernel parameters
sudo tee -a /etc/sysctl.conf << EOF
# Network optimization
net.core.rmem_max = 134217728
net.core.wmem_max = 134217728
net.ipv4.tcp_rmem = 4096 65536 134217728
net.ipv4.tcp_wmem = 4096 65536 134217728

# Memory optimization
vm.swappiness = 10
vm.dirty_ratio = 15
vm.dirty_background_ratio = 5
EOF

sudo sysctl -p
```

### Docker Optimization

```bash
# Configure Docker daemon
sudo tee /etc/docker/daemon.json << EOF
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  },
  "storage-driver": "overlay2",
  "default-ulimits": {
    "nofile": {
      "Name": "nofile",
      "Hard": 65536,
      "Soft": 65536
    }
  }
}
EOF

sudo systemctl restart docker
```

## Security Hardening

### System Security

```bash
# Update system packages
sudo apt update && sudo apt upgrade -y

# Install security updates automatically
sudo apt install -y unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades

# Configure firewall
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

# Disable unused services
sudo systemctl disable bluetooth
sudo systemctl disable cups
sudo systemctl disable avahi-daemon
```

### Application Security

```bash
# Set secure file permissions
sudo chmod 600 /opt/aura/.env
sudo chmod 600 /opt/aura/config/production/*
sudo chmod -R 700 /opt/aura/config/production

# Create dedicated user
sudo useradd -r -s /bin/false aura
sudo chown -R aura:aura /opt/aura/data
sudo chown -R aura:aura /opt/aura/logs
```

## Troubleshooting

### Common Issues

#### Services Won't Start
```bash
# Check Docker status
sudo systemctl status docker

# Check logs
docker-compose -f docker-compose.prod.yml logs

# Validate configuration
python scripts/validate_deployment.py --production
```

#### Performance Issues
```bash
# Check resource usage
docker stats

# Monitor system resources
htop
iotop
nethogs

# Check metrics
curl http://localhost:8097/api/v1/metrics/current/system
```

#### Database Connection Issues
```bash
# Check database status
docker-compose -f docker-compose.prod.yml exec neo4j cypher-shell

# Test connectivity
curl http://localhost:8097/api/v1/health/service/knowledge-service
```

### Diagnostic Tools

```bash
# Comprehensive system check
python scripts/validate_deployment.py --production --verbose

# Health check
python scripts/health_check.py --production

# Performance analysis
python scripts/performance_validation.py --production
```

## Maintenance

### Regular Maintenance Tasks

1. **Daily**:
   - Check service health status
   - Review error logs
   - Monitor resource usage

2. **Weekly**:
   - Run backup verification
   - Update security patches
   - Review performance metrics

3. **Monthly**:
   - Update Docker images
   - Clean up old logs and backups
   - Review and update configurations

### Update Procedures

```bash
# Backup current installation
./scripts/backup.sh

# Pull latest changes
git pull origin main

# Update dependencies
source .venv_aura/bin/activate
pip install -r requirements-desktop.txt

# Rebuild and restart services
docker-compose -f docker-compose.prod.yml build
docker-compose -f docker-compose.prod.yml up -d

# Validate update
python scripts/validate_deployment.py --production
```

## Support and Resources

### Documentation
- [API Reference](API_REFERENCE.md)
- [Troubleshooting Guide](TROUBLESHOOTING.md)
- [Architecture Overview](ARCHITECTURE.md)

### Community Support
- GitHub Issues: Bug reports and feature requests
- Discord Community: Real-time support and discussions
- Email Support: production-support@aura-ai.dev

### Professional Support
For enterprise deployments and professional support, contact: enterprise@aura-ai.dev

---

*This deployment guide covers production deployment of AURA v1.0.0-rc1. For the latest updates and additional resources, visit the official documentation.*