# AURA Production Deployment Guide

## Overview

This guide covers deploying AURA in production environments with high availability, security, and performance considerations.

## Pre-deployment Checklist

### Infrastructure Requirements

- [ ] **Hardware**: Minimum 16GB RAM, 8-core CPU, 50GB storage
- [ ] **GPU**: NVIDIA GPU with 8GB+ VRAM (recommended)
- [ ] **Network**: Stable internet connection for initial setup
- [ ] **Backup**: Backup storage solution configured
- [ ] **Monitoring**: Monitoring infrastructure in place
- [ ] **Security**: Firewall and security policies configured

### Software Requirements

- [ ] **Docker**: Version 20.10+ installed and configured
- [ ] **Docker Compose**: Version 2.0+ installed
- [ ] **SSL Certificates**: Valid SSL certificates for HTTPS
- [ ] **Domain**: Domain name configured with DNS
- [ ] **Load Balancer**: Load balancer configured (if using multiple instances)

## Production Configuration

### Environment Variables

Create a production environment file:

```bash
# .env.production
AURA_ENVIRONMENT=production
AURA_LOG_LEVEL=INFO
AURA_DEBUG=false

# Security
JWT_SECRET=your_very_secure_jwt_secret_key_here
ENCRYPTION_KEY=your_32_character_encryption_key
NEO4J_PASSWORD=your_secure_neo4j_password

# Performance
AURA_DEVICE=cuda
WORKERS=4
MAX_REQUESTS=1000

# Networking
AURA_HOST=0.0.0.0
AURA_PORT=8000
ENABLE_HTTPS=true
SSL_CERT_PATH=/etc/ssl/certs/aura.crt
SSL_KEY_PATH=/etc/ssl/private/aura.key

# Database
NEO4J_HOST=neo4j
NEO4J_PORT=7687
MILVUS_HOST=milvus
MILVUS_PORT=19530
REDIS_HOST=redis
REDIS_PORT=6379

# Monitoring
PROMETHEUS_ENABLED=true
GRAFANA_ENABLED=true
LOG_AGGREGATION=true

# Backup
BACKUP_ENABLED=true
BACKUP_SCHEDULE="0 2 * * *"  # Daily at 2 AM
BACKUP_RETENTION_DAYS=30
```

### Docker Compose Production Configuration

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  aura-web-server:
    image: aura/web-server:latest
    restart: unless-stopped
    ports:
      - "80:8000"
      - "443:8443"
    environment:
      - AURA_ENVIRONMENT=production
    env_file:
      - .env.production
    volumes:
      - ./config:/app/config:ro
      - ./ssl:/etc/ssl:ro
      - ./logs:/app/logs
    depends_on:
      - redis
      - neo4j
      - milvus
    deploy:
      resources:
        limits:
          memory: 2G
          cpus: '1.0'
        reservations:
          memory: 1G
          cpus: '0.5'
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s

  aura-llm-service:
    image: aura/llm-service:latest
    restart: unless-stopped
    environment:
      - AURA_DEVICE=cuda
    env_file:
      - .env.production
    volumes:
      - ./models:/app/models:ro
      - ./logs:/app/logs
    deploy:
      resources:
        limits:
          memory: 16G
          cpus: '4.0'
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
    healthcheck:
      test: ["CMD", "python", "-c", "import requests; requests.get('http://localhost:8001/health')"]
      interval: 60s
      timeout: 30s
      retries: 3

  aura-speech-service:
    image: aura/speech-service:latest
    restart: unless-stopped
    env_file:
      - .env.production
    volumes:
      - ./models:/app/models:ro
      - ./logs:/app/logs
    deploy:
      resources:
        limits:
          memory: 4G
          cpus: '2.0'

  aura-memory-service:
    image: aura/memory-service:latest
    restart: unless-stopped
    env_file:
      - .env.production
    volumes:
      - ./logs:/app/logs
    depends_on:
      - milvus
    deploy:
      resources:
        limits:
          memory: 2G
          cpus: '1.0'

  aura-knowledge-service:
    image: aura/knowledge-service:latest
    restart: unless-stopped
    env_file:
      - .env.production
    volumes:
      - ./logs:/app/logs
    depends_on:
      - neo4j
    deploy:
      resources:
        limits:
          memory: 2G
          cpus: '1.0'

  aura-search-service:
    image: aura/search-service:latest
    restart: unless-stopped
    env_file:
      - .env.production
    volumes:
      - ./logs:/app/logs
    deploy:
      resources:
        limits:
          memory: 1G
          cpus: '0.5'

  # Databases
  neo4j:
    image: neo4j:5.0
    restart: unless-stopped
    environment:
      - NEO4J_AUTH=neo4j/${NEO4J_PASSWORD}
      - NEO4J_dbms_memory_heap_initial__size=2G
      - NEO4J_dbms_memory_heap_max__size=4G
      - NEO4J_dbms_memory_pagecache_size=2G
    volumes:
      - neo4j_data:/data
      - neo4j_logs:/logs
    deploy:
      resources:
        limits:
          memory: 6G
          cpus: '2.0'

  milvus:
    image: milvusdb/milvus:latest
    restart: unless-stopped
    environment:
      - ETCD_ENDPOINTS=etcd:2379
      - MINIO_ADDRESS=minio:9000
    volumes:
      - milvus_data:/var/lib/milvus
    depends_on:
      - etcd
      - minio
    deploy:
      resources:
        limits:
          memory: 4G
          cpus: '2.0'

  redis:
    image: redis:7-alpine
    restart: unless-stopped
    command: redis-server --appendonly yes --maxmemory 1gb --maxmemory-policy allkeys-lru
    volumes:
      - redis_data:/data
    deploy:
      resources:
        limits:
          memory: 1G
          cpus: '0.5'

  # Supporting services for Milvus
  etcd:
    image: quay.io/coreos/etcd:v3.5.0
    restart: unless-stopped
    environment:
      - ETCD_AUTO_COMPACTION_MODE=revision
      - ETCD_AUTO_COMPACTION_RETENTION=1000
      - ETCD_QUOTA_BACKEND_BYTES=4294967296
    volumes:
      - etcd_data:/etcd
    command: etcd -advertise-client-urls=http://127.0.0.1:2379 -listen-client-urls http://0.0.0.0:2379 --data-dir /etcd

  minio:
    image: minio/minio:latest
    restart: unless-stopped
    environment:
      - MINIO_ACCESS_KEY=minioadmin
      - MINIO_SECRET_KEY=minioadmin
    volumes:
      - minio_data:/data
    command: minio server /data
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9000/minio/health/live"]
      interval: 30s
      timeout: 20s
      retries: 3

  # Monitoring
  prometheus:
    image: prom/prometheus:latest
    restart: unless-stopped
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus_data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
      - '--web.console.libraries=/etc/prometheus/console_libraries'
      - '--web.console.templates=/etc/prometheus/consoles'

  grafana:
    image: grafana/grafana:latest
    restart: unless-stopped
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - grafana_data:/var/lib/grafana
      - ./monitoring/grafana/dashboards:/etc/grafana/provisioning/dashboards:ro
      - ./monitoring/grafana/datasources:/etc/grafana/provisioning/datasources:ro

volumes:
  neo4j_data:
  neo4j_logs:
  milvus_data:
  redis_data:
  etcd_data:
  minio_data:
  prometheus_data:
  grafana_data:

networks:
  default:
    driver: bridge
    ipam:
      config:
        - subnet: 172.20.0.0/16
```

## SSL/TLS Configuration

### Generate SSL Certificates

```bash
# Using Let's Encrypt (recommended)
sudo apt install certbot
sudo certbot certonly --standalone -d your-domain.com

# Copy certificates
sudo cp /etc/letsencrypt/live/your-domain.com/fullchain.pem ./ssl/aura.crt
sudo cp /etc/letsencrypt/live/your-domain.com/privkey.pem ./ssl/aura.key
sudo chown $USER:$USER ./ssl/*
```

### Nginx Reverse Proxy (Optional)

```nginx
# /etc/nginx/sites-available/aura
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/ssl/certs/aura.crt;
    ssl_certificate_key /etc/ssl/private/aura.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket support
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
}
```

## Deployment Process

### 1. Prepare the Environment

```bash
# Create deployment directory
mkdir -p /opt/aura
cd /opt/aura

# Clone repository
git clone https://github.com/aura/aura.git .

# Create necessary directories
mkdir -p {ssl,logs,config,models,monitoring}
```

### 2. Configure Environment

```bash
# Copy and edit production environment
cp .env.example .env.production
nano .env.production

# Set secure passwords and keys
openssl rand -hex 32  # For JWT_SECRET
openssl rand -hex 16  # For ENCRYPTION_KEY
```

### 3. Download Models

```bash
# Download required models
python scripts/download_models.py --production

# Verify model integrity
python scripts/verify_models.py
```

### 4. Configure Monitoring

```bash
# Create Prometheus configuration
cat > monitoring/prometheus.yml << EOF
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'aura-services'
    static_configs:
      - targets: ['aura-web-server:8000', 'aura-llm-service:8001']
    metrics_path: /metrics
    scrape_interval: 30s
EOF

# Create Grafana datasource
mkdir -p monitoring/grafana/datasources
cat > monitoring/grafana/datasources/prometheus.yml << EOF
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    url: http://prometheus:9090
    isDefault: true
EOF
```

### 5. Deploy Services

```bash
# Pull latest images
docker-compose -f docker-compose.prod.yml pull

# Start services
docker-compose -f docker-compose.prod.yml up -d

# Verify deployment
docker-compose -f docker-compose.prod.yml ps
```

### 6. Post-deployment Validation

```bash
# Run health checks
python scripts/health_check.py --production

# Run integration tests
python scripts/integration_tests.py --production

# Verify SSL configuration
curl -I https://your-domain.com/health
```

## High Availability Setup

### Load Balancer Configuration

```yaml
# docker-compose.ha.yml (additional to prod)
services:
  nginx-lb:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./ssl:/etc/ssl:ro
    depends_on:
      - aura-web-server-1
      - aura-web-server-2

  aura-web-server-1:
    extends:
      file: docker-compose.prod.yml
      service: aura-web-server
    ports: []  # Remove direct port exposure

  aura-web-server-2:
    extends:
      file: docker-compose.prod.yml
      service: aura-web-server
    ports: []  # Remove direct port exposure
```

### Nginx Load Balancer Configuration

```nginx
# nginx/nginx.conf
upstream aura_backend {
    least_conn;
    server aura-web-server-1:8000 max_fails=3 fail_timeout=30s;
    server aura-web-server-2:8000 max_fails=3 fail_timeout=30s;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/ssl/aura.crt;
    ssl_certificate_key /etc/ssl/aura.key;

    location / {
        proxy_pass http://aura_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Health check
        proxy_next_upstream error timeout invalid_header http_500 http_502 http_503 http_504;
    }
}
```

## Backup and Recovery

### Automated Backup Script

```bash
#!/bin/bash
# scripts/backup_production.sh

BACKUP_DIR="/opt/backups/aura"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="aura_backup_${DATE}.tar.gz"

# Create backup directory
mkdir -p $BACKUP_DIR

# Stop services for consistent backup
docker-compose -f docker-compose.prod.yml stop

# Backup data volumes
docker run --rm -v aura_neo4j_data:/data -v $BACKUP_DIR:/backup alpine tar czf /backup/neo4j_${DATE}.tar.gz -C /data .
docker run --rm -v aura_milvus_data:/data -v $BACKUP_DIR:/backup alpine tar czf /backup/milvus_${DATE}.tar.gz -C /data .
docker run --rm -v aura_redis_data:/data -v $BACKUP_DIR:/backup alpine tar czf /backup/redis_${DATE}.tar.gz -C /data .

# Backup configuration
tar czf $BACKUP_DIR/config_${DATE}.tar.gz config/ .env.production

# Restart services
docker-compose -f docker-compose.prod.yml start

# Create combined backup
cd $BACKUP_DIR
tar czf $BACKUP_FILE neo4j_${DATE}.tar.gz milvus_${DATE}.tar.gz redis_${DATE}.tar.gz config_${DATE}.tar.gz

# Cleanup individual files
rm neo4j_${DATE}.tar.gz milvus_${DATE}.tar.gz redis_${DATE}.tar.gz config_${DATE}.tar.gz

# Upload to remote storage (optional)
# aws s3 cp $BACKUP_FILE s3://your-backup-bucket/

# Cleanup old backups (keep last 30 days)
find $BACKUP_DIR -name "aura_backup_*.tar.gz" -mtime +30 -delete

echo "Backup completed: $BACKUP_FILE"
```

### Recovery Script

```bash
#!/bin/bash
# scripts/restore_production.sh

if [ $# -eq 0 ]; then
    echo "Usage: $0 <backup_file>"
    exit 1
fi

BACKUP_FILE=$1
RESTORE_DIR="/tmp/aura_restore"

# Stop services
docker-compose -f docker-compose.prod.yml down

# Extract backup
mkdir -p $RESTORE_DIR
tar xzf $BACKUP_FILE -C $RESTORE_DIR

# Restore data volumes
docker volume create aura_neo4j_data
docker volume create aura_milvus_data
docker volume create aura_redis_data

docker run --rm -v aura_neo4j_data:/data -v $RESTORE_DIR:/backup alpine tar xzf /backup/neo4j_*.tar.gz -C /data
docker run --rm -v aura_milvus_data:/data -v $RESTORE_DIR:/backup alpine tar xzf /backup/milvus_*.tar.gz -C /data
docker run --rm -v aura_redis_data:/data -v $RESTORE_DIR:/backup alpine tar xzf /backup/redis_*.tar.gz -C /data

# Restore configuration
tar xzf $RESTORE_DIR/config_*.tar.gz

# Start services
docker-compose -f docker-compose.prod.yml up -d

# Cleanup
rm -rf $RESTORE_DIR

echo "Restore completed from: $BACKUP_FILE"
```

## Monitoring and Alerting

### Prometheus Alerts

```yaml
# monitoring/alerts.yml
groups:
  - name: aura_alerts
    rules:
      - alert: ServiceDown
        expr: up == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "AURA service is down"
          description: "{{ $labels.instance }} has been down for more than 1 minute"

      - alert: HighMemoryUsage
        expr: (node_memory_MemTotal_bytes - node_memory_MemAvailable_bytes) / node_memory_MemTotal_bytes > 0.9
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High memory usage"
          description: "Memory usage is above 90% for more than 5 minutes"

      - alert: HighCPUUsage
        expr: 100 - (avg by(instance) (irate(node_cpu_seconds_total{mode="idle"}[5m])) * 100) > 80
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High CPU usage"
          description: "CPU usage is above 80% for more than 5 minutes"
```

### Log Aggregation

```yaml
# docker-compose.logging.yml
services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.5.0
    environment:
      - discovery.type=single-node
      - xpack.security.enabled=false
    volumes:
      - elasticsearch_data:/usr/share/elasticsearch/data

  logstash:
    image: docker.elastic.co/logstash/logstash:8.5.0
    volumes:
      - ./monitoring/logstash.conf:/usr/share/logstash/pipeline/logstash.conf:ro
    depends_on:
      - elasticsearch

  kibana:
    image: docker.elastic.co/kibana/kibana:8.5.0
    ports:
      - "5601:5601"
    environment:
      - ELASTICSEARCH_HOSTS=http://elasticsearch:9200
    depends_on:
      - elasticsearch

volumes:
  elasticsearch_data:
```

## Security Hardening

### Firewall Configuration

```bash
# UFW firewall rules
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow from 10.0.0.0/8 to any port 3000  # Grafana (internal only)
sudo ufw allow from 10.0.0.0/8 to any port 9090  # Prometheus (internal only)
sudo ufw enable
```

### Docker Security

```bash
# Create non-root user for containers
sudo groupadd -g 1001 aura
sudo useradd -u 1001 -g aura -s /bin/false aura

# Set proper file permissions
sudo chown -R aura:aura /opt/aura
sudo chmod -R 750 /opt/aura
sudo chmod 600 /opt/aura/.env.production
sudo chmod 600 /opt/aura/ssl/*
```

### Regular Security Updates

```bash
#!/bin/bash
# scripts/security_update.sh

# Update system packages
sudo apt update && sudo apt upgrade -y

# Update Docker images
docker-compose -f docker-compose.prod.yml pull

# Restart services with new images
docker-compose -f docker-compose.prod.yml up -d

# Run security scan
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
  aquasec/trivy image aura/web-server:latest

echo "Security update completed"
```

## Performance Optimization

### Resource Limits

```yaml
# Optimized resource limits for production
deploy:
  resources:
    limits:
      memory: 16G      # LLM service
      cpus: '4.0'
    reservations:
      memory: 8G
      cpus: '2.0'
      devices:
        - driver: nvidia
          count: 1
          capabilities: [gpu]
```

### Database Optimization

```bash
# Neo4j optimization
echo 'dbms.memory.heap.initial_size=4G' >> config/neo4j.conf
echo 'dbms.memory.heap.max_size=8G' >> config/neo4j.conf
echo 'dbms.memory.pagecache_size=4G' >> config/neo4j.conf

# Milvus optimization
echo 'cache.cache_size: 4GB' >> config/milvus.yaml
echo 'cache.insert_buffer_size: 1GB' >> config/milvus.yaml
```

## Troubleshooting

### Common Issues

1. **Service Won't Start**
   ```bash
   # Check logs
   docker-compose -f docker-compose.prod.yml logs service-name
   
   # Check resource usage
   docker stats
   ```

2. **SSL Certificate Issues**
   ```bash
   # Verify certificate
   openssl x509 -in ssl/aura.crt -text -noout
   
   # Test SSL connection
   openssl s_client -connect your-domain.com:443
   ```

3. **Database Connection Issues**
   ```bash
   # Test Neo4j connection
   docker exec -it aura_neo4j_1 cypher-shell -u neo4j -p password
   
   # Test Milvus connection
   docker exec -it aura_milvus_1 milvus_cli
   ```

### Health Check Script

```bash
#!/bin/bash
# scripts/production_health_check.sh

echo "AURA Production Health Check"
echo "=========================="

# Check service status
echo "Service Status:"
docker-compose -f docker-compose.prod.yml ps

# Check endpoints
echo -e "\nEndpoint Health:"
curl -s -o /dev/null -w "%{http_code}" https://your-domain.com/health
echo " - Main API"

curl -s -o /dev/null -w "%{http_code}" http://localhost:9090/-/healthy
echo " - Prometheus"

curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/api/health
echo " - Grafana"

# Check disk space
echo -e "\nDisk Usage:"
df -h /opt/aura

# Check memory usage
echo -e "\nMemory Usage:"
free -h

echo -e "\nHealth check completed"
```

This production deployment guide provides a comprehensive approach to deploying AURA in production environments with proper security, monitoring, and high availability considerations.