# AURA Deployment Guide

## Overview

This guide covers deploying AURA in various environments, from development to production, including cloud deployments and enterprise configurations.

## Table of Contents

1. [Development Deployment](#development-deployment)
2. [Production Deployment](#production-deployment)
3. [Cloud Deployment](#cloud-deployment)
4. [Enterprise Deployment](#enterprise-deployment)
5. [High Availability Setup](#high-availability-setup)
6. [Security Hardening](#security-hardening)
7. [Monitoring and Maintenance](#monitoring-and-maintenance)

## Development Deployment

### Quick Start

```bash
# Clone repository
git clone https://github.com/aura/aura.git
cd aura

# Run development setup
./scripts/dev_setup.sh

# Start development environment
docker-compose -f docker-compose.dev.yml up -d
```

### Development Configuration

```yaml
# docker-compose.dev.yml
version: '3.8'

services:
  aura-web-server:
    build: 
      context: ./services/aura_web_server
      dockerfile: Dockerfile.dev
    ports:
      - "8000:8000"
    volumes:
      - ./services/aura_web_server:/app
      - ./config:/app/config
    environment:
      - ENVIRONMENT=development
      - DEBUG=true
      - LOG_LEVEL=DEBUG
      - HOT_RELOAD=true
    depends_on:
      - redis
      - neo4j

  aura-llm-service:
    build:
      context: ./services/llm_service
      dockerfile: Dockerfile.dev
    volumes:
      - ./services/llm_service:/app
      - ./models:/app/models
    environment:
      - ENVIRONMENT=development
      - MODEL_CACHE_DIR=/app/models
      - GPU_ENABLED=false  # Set to true if GPU available

  # Development databases with persistent volumes
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_dev_data:/data

  neo4j:
    image: neo4j:5.0
    ports:
      - "7474:7474"
      - "7687:7687"
    environment:
      - NEO4J_AUTH=neo4j/devpassword
      - NEO4J_PLUGINS=["apoc"]
    volumes:
      - neo4j_dev_data:/data

volumes:
  redis_dev_data:
  neo4j_dev_data:

networks:
  default:
    name: aura-dev
```

## Production Deployment

### Prerequisites

- **Server Requirements**:
  - Ubuntu 20.04+ or CentOS 8+
  - 16GB+ RAM (32GB+ recommended)
  - 100GB+ SSD storage
  - Docker 20.10+
  - Docker Compose 2.0+

### Production Setup

```bash
# 1. System preparation
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl wget git htop

# 2. Install Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER

# 3. Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# 4. Clone and setup AURA
git clone https://github.com/aura/aura.git
cd aura
./scripts/production_setup.sh
```

### Production Configuration

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  # Reverse proxy
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf
      - ./nginx/ssl:/etc/nginx/ssl
      - ./logs/nginx:/var/log/nginx
    depends_on:
      - aura-web-server
    restart: unless-stopped

  aura-web-server:
    image: aura/web-server:latest
    expose:
      - "8000"
    environment:
      - ENVIRONMENT=production
      - DEBUG=false
      - LOG_LEVEL=INFO
      - WORKERS=4
    volumes:
      - ./config/production:/app/config
      - ./logs/web-server:/app/logs
    depends_on:
      - redis
      - neo4j
    restart: unless-stopped
    deploy:
      resources:
        limits:
          memory: 2G
          cpus: '1.0'
        reservations:
          memory: 1G
          cpus: '0.5'

  aura-llm-service:
    image: aura/llm-service:latest
    environment:
      - ENVIRONMENT=production
      - MODEL_CACHE_DIR=/models
      - GPU_ENABLED=true
    volumes:
      - ./models:/models:ro
      - ./logs/llm-service:/app/logs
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

  # Production databases
  redis:
    image: redis:7-alpine
    command: redis-server --appendonly yes --requirepass ${REDIS_PASSWORD}
    volumes:
      - redis_prod_data:/data
      - ./config/redis.conf:/usr/local/etc/redis/redis.conf
    restart: unless-stopped

  neo4j:
    image: neo4j:5.0-enterprise
    environment:
      - NEO4J_AUTH=neo4j/${NEO4J_PASSWORD}
      - NEO4J_ACCEPT_LICENSE_AGREEMENT=yes
      - NEO4J_dbms_memory_heap_initial__size=2G
      - NEO4J_dbms_memory_heap_max__size=4G
    volumes:
      - neo4j_prod_data:/data
      - neo4j_prod_logs:/logs
    restart: unless-stopped

volumes:
  redis_prod_data:
  neo4j_prod_data:
  neo4j_prod_logs:

networks:
  default:
    name: aura-prod
    driver: bridge
```

## Cloud Deployment

### AWS Deployment

#### EC2 Instance Setup

```bash
# Launch EC2 instance
# Recommended: c5.2xlarge or larger
# AMI: Ubuntu 20.04 LTS
# Storage: 100GB+ EBS GP3
# Security Group: Allow ports 22, 80, 443

# Connect and setup
ssh -i your-key.pem ubuntu@your-ec2-ip

# Install AURA
curl -fsSL https://get.aura.ai/aws-install.sh | bash
```

#### ECS Deployment

```json
{
  "family": "aura-production",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "2048",
  "memory": "8192",
  "executionRoleArn": "arn:aws:iam::account:role/ecsTaskExecutionRole",
  "containerDefinitions": [
    {
      "name": "aura-web-server",
      "image": "aura/web-server:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "ENVIRONMENT",
          "value": "production"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/aura-production",
          "awslogs-region": "us-west-2"
        }
      }
    }
  ]
}
```

### Google Cloud Platform (GCP)

#### GKE Deployment

```yaml
# kubernetes/aura-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: aura-web-server
  namespace: aura-production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: aura-web-server
  template:
    metadata:
      labels:
        app: aura-web-server
    spec:
      containers:
      - name: web-server
        image: gcr.io/your-project/aura-web-server:latest
        ports:
        - containerPort: 8000
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10

---
apiVersion: v1
kind: Service
metadata:
  name: aura-web-server-service
spec:
  selector:
    app: aura-web-server
  ports:
  - port: 80
    targetPort: 8000
  type: LoadBalancer
```

## Enterprise Deployment

### Multi-Node Cluster Setup

```yaml
# docker-compose.cluster.yml
version: '3.8'

services:
  # Load balancer
  haproxy:
    image: haproxy:2.4
    ports:
      - "80:80"
      - "443:443"
      - "8404:8404"  # Stats page
    volumes:
      - ./haproxy/haproxy.cfg:/usr/local/etc/haproxy/haproxy.cfg
    depends_on:
      - aura-web-server-1
      - aura-web-server-2
      - aura-web-server-3

  # Web server cluster
  aura-web-server-1:
    image: aura/web-server:latest
    environment:
      - NODE_ID=web-1
      - CLUSTER_MODE=true
    networks:
      - aura-cluster

  aura-web-server-2:
    image: aura/web-server:latest
    environment:
      - NODE_ID=web-2
      - CLUSTER_MODE=true
    networks:
      - aura-cluster

  aura-web-server-3:
    image: aura/web-server:latest
    environment:
      - NODE_ID=web-3
      - CLUSTER_MODE=true
    networks:
      - aura-cluster

networks:
  aura-cluster:
    driver: overlay
    attachable: true
```

## Security Hardening

### Container Security

```dockerfile
# Dockerfile.secure
FROM python:3.10-slim

# Create non-root user
RUN groupadd -r aura && useradd -r -g aura aura

# Install security updates
RUN apt-get update && \
    apt-get upgrade -y && \
    rm -rf /var/lib/apt/lists/*

# Set up application directory
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY --chown=aura:aura . .

# Switch to non-root user
USER aura

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

EXPOSE 8000
CMD ["python", "main.py"]
```

### Network Security

```yaml
# docker-compose.secure.yml
version: '3.8'

services:
  aura-web-server:
    image: aura/web-server:latest
    networks:
      - frontend
      - backend
    ports:
      - "127.0.0.1:8000:8000"  # Bind to localhost only
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE

networks:
  frontend:
    driver: bridge
    internal: false
  backend:
    driver: bridge
    internal: true
```

## Monitoring and Maintenance

### Automated Monitoring

```yaml
# monitoring/docker-compose.monitoring.yml
version: '3.8'

services:
  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
      - prometheus_data:/prometheus

  grafana:
    image: grafana/grafana:latest
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_PASSWORD}
    volumes:
      - grafana_data:/var/lib/grafana

volumes:
  prometheus_data:
  grafana_data:
```

### Backup and Recovery

```bash
#!/bin/bash
# scripts/backup.sh

set -e

BACKUP_DIR="/backups/$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

echo "Starting AURA backup..."

# Backup Neo4j
docker exec aura_neo4j_1 neo4j-admin backup \
    --backup-dir=/backups \
    --name=neo4j-backup-$(date +%Y%m%d_%H%M%S)

# Backup Redis
docker exec aura_redis_1 redis-cli BGSAVE
docker cp aura_redis_1:/data/dump.rdb "$BACKUP_DIR/redis-dump.rdb"

# Backup configuration
tar -czf "$BACKUP_DIR/config-backup.tar.gz" config/

# Backup models
tar -czf "$BACKUP_DIR/models-backup.tar.gz" models/

echo "Backup completed: $BACKUP_DIR"
```

### Maintenance Scripts

```bash
#!/bin/bash
# scripts/maintenance.sh

set -e

echo "Starting AURA maintenance..."

# Update system packages
sudo apt update && sudo apt upgrade -y

# Update Docker images
docker-compose pull

# Cleanup unused Docker resources
docker system prune -f

# Rotate logs
find logs/ -name "*.log" -size +100M -exec gzip {} \;

# Check service health
curl -f http://localhost:8000/health || echo "WARNING: Health check failed"

echo "Maintenance completed successfully"
```

## Troubleshooting Deployment Issues

### Common Problems

1. **Port Conflicts**
   ```bash
   # Check what's using ports
   sudo netstat -tlnp | grep :8000
   
   # Kill conflicting processes
   sudo kill -9 <PID>
   ```

2. **Docker Permission Issues**
   ```bash
   # Add user to docker group
   sudo usermod -aG docker $USER
   newgrp docker
   ```

3. **Insufficient Resources**
   ```bash
   # Check system resources
   free -h
   df -h
   
   # Monitor resource usage
   htop
   docker stats
   ```

### Deployment Validation

```bash
#!/bin/bash
# scripts/validate_deployment.sh

set -e

echo "Validating AURA deployment..."

# Check if all services are running
docker-compose ps

# Test health endpoints
services=("aura-web-server" "aura-llm-service" "aura-speech-service")
for service in "${services[@]}"; do
    if curl -f "http://localhost:8000/api/v1/${service}/health"; then
        echo "✓ $service is healthy"
    else
        echo "✗ $service health check failed"
        exit 1
    fi
done

# Test AI model loading
response=$(curl -s -X POST http://localhost:8000/api/v1/llm/chat \
    -H "Content-Type: application/json" \
    -d '{"messages": [{"role": "user", "content": "Hello"}]}')

if echo "$response" | grep -q "response"; then
    echo "✓ AI model is responding"
else
    echo "✗ AI model test failed"
    exit 1
fi

echo "✓ All deployment validation checks passed"
```

---

This comprehensive deployment guide covers everything from development setup to enterprise-grade production deployments. Choose the deployment method that best fits your needs and scale requirements.