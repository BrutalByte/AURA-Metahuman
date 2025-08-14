# AURA Docker Setup Guide

This guide provides comprehensive instructions for setting up AURA using Docker, including advanced configuration options, troubleshooting, and optimization tips.

## Table of Contents

- [Overview](#overview)
- [Prerequisites](#prerequisites)
- [Docker Installation](#docker-installation)
- [AURA Docker Architecture](#aura-docker-architecture)
- [Basic Setup](#basic-setup)
- [Advanced Configuration](#advanced-configuration)
- [GPU Support](#gpu-support)
- [Production Deployment](#production-deployment)
- [Monitoring and Logging](#monitoring-and-logging)
- [Troubleshooting](#troubleshooting)
- [Performance Optimization](#performance-optimization)

## Overview

AURA uses Docker Compose to orchestrate multiple microservices, providing a consistent and isolated environment for all components. This approach ensures:

- **Consistency**: Same environment across different systems
- **Isolation**: Services don't interfere with your host system
- **Scalability**: Easy to scale individual services
- **Maintainability**: Simple updates and rollbacks

## Prerequisites

### System Requirements

- **Docker**: 20.10.0 or higher
- **Docker Compose**: 2.0.0 or higher (or docker-compose 1.29.0+)
- **RAM**: 16GB minimum, 32GB recommended
- **Storage**: 50GB free space minimum
- **CPU**: 4+ cores recommended

### Platform-Specific Requirements

#### Windows
- Windows 10 Pro/Enterprise/Education (Build 19041+) or Windows 11
- WSL 2 enabled (for better performance)
- Hyper-V enabled (for Docker Desktop)

#### macOS
- macOS 10.15 (Catalina) or higher
- Apple Silicon (M1/M2) or Intel processor

#### Linux
- Ubuntu 20.04+, CentOS 8+, or equivalent
- Kernel version 3.10 or higher

## Docker Installation

### Windows

1. **Download Docker Desktop**
   ```
   https://www.docker.com/products/docker-desktop
   ```

2. **Install Docker Desktop**
   - Run the installer as Administrator
   - Enable WSL 2 integration when prompted
   - Restart your computer

3. **Verify Installation**
   ```cmd
   docker --version
   docker-compose --version
   ```

4. **Configure Docker Desktop**
   - Open Docker Desktop settings
   - Go to Resources → Advanced
   - Allocate at least 8GB RAM (16GB+ recommended)
   - Allocate at least 4 CPU cores

### macOS

1. **Download Docker Desktop**
   ```
   https://www.docker.com/products/docker-desktop
   ```

2. **Install Docker Desktop**
   - Drag Docker.app to Applications folder
   - Launch Docker Desktop
   - Complete the setup wizard

3. **Verify Installation**
   ```bash
   docker --version
   docker-compose --version
   ```

4. **Configure Resources**
   - Open Docker Desktop preferences
   - Go to Resources
   - Allocate sufficient RAM and CPU

### Linux (Ubuntu/Debian)

1. **Install Docker Engine**
   ```bash
   # Update package index
   sudo apt-get update
   
   # Install prerequisites
   sudo apt-get install ca-certificates curl gnupg lsb-release
   
   # Add Docker's official GPG key
   curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg
   
   # Set up repository
   echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
   
   # Install Docker Engine
   sudo apt-get update
   sudo apt-get install docker-ce docker-ce-cli containerd.io docker-compose-plugin
   ```

2. **Configure Docker**
   ```bash
   # Add user to docker group
   sudo usermod -aG docker $USER
   
   # Apply group changes
   newgrp docker
   
   # Enable Docker service
   sudo systemctl enable docker
   sudo systemctl start docker
   ```

3. **Install Docker Compose (if not included)**
   ```bash
   sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
   sudo chmod +x /usr/local/bin/docker-compose
   ```

4. **Verify Installation**
   ```bash
   docker --version
   docker-compose --version
   ```

## AURA Docker Architecture

### Service Overview

```mermaid
graph TB
    subgraph "Frontend"
        WEB[Web Interface :8090]
    end
    
    subgraph "Core Services"
        LLM[LLM Service :8091]
        SPEECH[Speech Service :8092]
        MEMORY[Memory Service :8093]
        KNOWLEDGE[Knowledge Service :8094]
        SEARCH[Search Service :8095]
        AVATAR[Avatar Service :8096]
        HEALTH[Health Monitor :8097]
    end
    
    subgraph "Data Layer"
        NEO4J[Neo4j :7687]
        MILVUS[Milvus :19530]
        ETCD[etcd :2379]
        MINIO[MinIO :9000]
    end
    
    WEB --> LLM
    WEB --> SPEECH
    WEB --> MEMORY
    WEB --> KNOWLEDGE
    WEB --> SEARCH
    WEB --> AVATAR
    WEB --> HEALTH
    
    MEMORY --> MILVUS
    KNOWLEDGE --> NEO4J
    MILVUS --> ETCD
    MILVUS --> MINIO
```

### Container Details

| Service | Port | Purpose | Resource Usage |
|---------|------|---------|----------------|
| aura_web_server | 8090 | Web interface and API gateway | Low |
| llm_service | 8091 | Language model inference | High (GPU/CPU) |
| speech_service | 8092 | Speech recognition/synthesis | Medium |
| memory_service | 8093 | Vector-based semantic memory | Medium |
| knowledge_service | 8094 | Knowledge graph operations | Low |
| search_service | 8095 | Web search integration | Low |
| avatar_service | 8096 | Avatar and visual representation | Low |
| health_monitoring_service | 8097 | Health monitoring and recovery | Low |
| neo4j | 7687 | Graph database | Medium |
| milvus-standalone | 19530 | Vector database | Medium |
| etcd | 2379 | Configuration service | Low |
| minio | 9000 | Object storage | Low |

## Basic Setup

### 1. Clone Repository

```bash
git clone https://github.com/your-org/aura.git
cd aura
```

### 2. Configure Environment

```bash
# Copy example environment file
cp .env.example .env

# Edit configuration
nano .env  # or use your preferred editor
```

### 3. Build and Start Services

```bash
# Build all images
docker-compose build

# Start all services
docker-compose up -d

# Check status
docker-compose ps
```

### 4. Verify Setup

```bash
# Check all services are running
docker-compose ps

# View logs
docker-compose logs -f

# Test web interface
curl http://localhost:8090
```

## Advanced Configuration

### Custom Docker Compose Override

Create a `docker-compose.override.yml` file for custom configurations:

```yaml
version: '3.8'

services:
  llm_service:
    environment:
      - CUSTOM_MODEL_PATH=/models/custom
    volumes:
      - ./custom_models:/models/custom
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]

  aura_web_server:
    ports:
      - "80:8090"  # Expose on port 80
    environment:
      - CUSTOM_CONFIG=production

  neo4j:
    environment:
      - NEO4J_dbms_memory_heap_initial__size=2G
      - NEO4J_dbms_memory_heap_max__size=4G
    volumes:
      - neo4j_data:/data
      - neo4j_logs:/logs

volumes:
  neo4j_data:
  neo4j_logs:
```

### Environment-Specific Configurations

#### Development Environment

```yaml
# docker-compose.dev.yml
version: '3.8'

services:
  llm_service:
    environment:
      - DEBUG=true
      - LOG_LEVEL=DEBUG
    volumes:
      - ./src:/app/src  # Mount source for development

  aura_web_server:
    environment:
      - HOT_RELOAD=true
    volumes:
      - ./aura_web_ui/src:/app/src
```

#### Production Environment

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  llm_service:
    environment:
      - LOG_LEVEL=INFO
      - WORKERS=4
    deploy:
      replicas: 2
      resources:
        limits:
          memory: 8G
        reservations:
          memory: 4G

  aura_web_server:
    environment:
      - NODE_ENV=production
    deploy:
      replicas: 3
```

### Using Different Compose Files

```bash
# Development
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d

# Production
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Custom override
docker-compose -f docker-compose.yml -f docker-compose.override.yml up -d
```

## GPU Support

### NVIDIA GPU Setup

1. **Install NVIDIA Docker Runtime**

   **Ubuntu/Debian:**
   ```bash
   # Add NVIDIA package repositories
   distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
   curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
   curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | sudo tee /etc/apt/sources.list.d/nvidia-docker.list
   
   # Install nvidia-docker2
   sudo apt-get update
   sudo apt-get install -y nvidia-docker2
   
   # Restart Docker daemon
   sudo systemctl restart docker
   ```

   **Windows/macOS:**
   - GPU support is automatically available in Docker Desktop with NVIDIA drivers

2. **Configure GPU Access**

   Update your `.env` file:
   ```bash
   AURA_DEVICE=cuda
   VLLM_GPU_UTILIZATION=0.8
   ```

3. **Verify GPU Access**

   ```bash
   # Test GPU access in container
   docker run --rm --gpus all nvidia/cuda:11.8-base-ubuntu20.04 nvidia-smi
   
   # Check AURA GPU usage
   docker-compose exec llm_service nvidia-smi
   ```

### GPU Memory Management

Configure GPU memory usage in `.env`:

```bash
# Use 80% of GPU memory
VLLM_GPU_UTILIZATION=0.8

# Enable memory fraction for multiple GPUs
CUDA_VISIBLE_DEVICES=0,1
VLLM_TENSOR_PARALLEL_SIZE=2
```

## Production Deployment

### Security Considerations

1. **Network Security**
   ```yaml
   # docker-compose.prod.yml
   services:
     aura_web_server:
       ports:
         - "127.0.0.1:8090:8090"  # Bind to localhost only
   ```

2. **Secrets Management**
   ```yaml
   services:
     neo4j:
       environment:
         - NEO4J_AUTH_FILE=/run/secrets/neo4j_auth
       secrets:
         - neo4j_auth
   
   secrets:
     neo4j_auth:
       file: ./secrets/neo4j_auth.txt
   ```

3. **Resource Limits**
   ```yaml
   services:
     llm_service:
       deploy:
         resources:
           limits:
             cpus: '4.0'
             memory: 8G
           reservations:
             cpus: '2.0'
             memory: 4G
   ```

### Health Checks

```yaml
services:
  aura_web_server:
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8090/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s

  llm_service:
    healthcheck:
      test: ["CMD", "python", "-c", "import requests; requests.get('http://localhost:8091/health')"]
      interval: 60s
      timeout: 30s
      retries: 3
```

### Backup and Recovery

1. **Data Backup Script**
   ```bash
   #!/bin/bash
   # backup.sh
   
   BACKUP_DIR="/backups/aura-$(date +%Y%m%d-%H%M%S)"
   mkdir -p "$BACKUP_DIR"
   
   # Backup Neo4j data
   docker-compose exec neo4j neo4j-admin dump --database=neo4j --to=/backups/neo4j-backup.dump
   docker cp aura_neo4j_1:/backups/neo4j-backup.dump "$BACKUP_DIR/"
   
   # Backup Milvus data
   docker-compose exec milvus-standalone cp -r /var/lib/milvus "$BACKUP_DIR/milvus"
   
   # Backup configuration
   cp .env "$BACKUP_DIR/"
   cp -r config/ "$BACKUP_DIR/"
   
   echo "Backup completed: $BACKUP_DIR"
   ```

2. **Automated Backups**
   ```bash
   # Add to crontab
   0 2 * * * /path/to/aura/backup.sh
   ```

## Monitoring and Logging

### Centralized Logging

1. **Configure Log Driver**
   ```yaml
   services:
     llm_service:
       logging:
         driver: "json-file"
         options:
           max-size: "100m"
           max-file: "3"
   ```

2. **ELK Stack Integration**
   ```yaml
   # docker-compose.logging.yml
   services:
     elasticsearch:
       image: docker.elastic.co/elasticsearch/elasticsearch:7.15.0
       environment:
         - discovery.type=single-node
       ports:
         - "9200:9200"
   
     logstash:
       image: docker.elastic.co/logstash/logstash:7.15.0
       volumes:
         - ./logstash.conf:/usr/share/logstash/pipeline/logstash.conf
   
     kibana:
       image: docker.elastic.co/kibana/kibana:7.15.0
       ports:
         - "5601:5601"
   ```

### Prometheus Monitoring

```yaml
# docker-compose.monitoring.yml
services:
  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml

  grafana:
    image: grafana/grafana:latest
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
```

## Troubleshooting

### Common Issues

#### Services Won't Start

```bash
# Check Docker daemon
docker info

# Check compose file syntax
docker-compose config

# View detailed logs
docker-compose logs [service_name]

# Check resource usage
docker stats
```

#### Port Conflicts

```bash
# Find processes using ports
netstat -tulpn | grep :8090  # Linux
netstat -an | findstr :8090  # Windows

# Change ports in docker-compose.yml
services:
  aura_web_server:
    ports:
      - "8080:8090"  # Use port 8080 instead
```

#### Memory Issues

```bash
# Check container memory usage
docker stats

# Increase Docker memory limit
# Docker Desktop → Settings → Resources → Memory

# Reduce service memory usage
# Edit .env:
VLLM_GPU_UTILIZATION=0.5
VLLM_MAX_MODEL_LEN=2048
```

#### GPU Not Detected

```bash
# Verify NVIDIA drivers
nvidia-smi

# Check Docker GPU support
docker run --rm --gpus all nvidia/cuda:11.8-base-ubuntu20.04 nvidia-smi

# Verify container GPU access
docker-compose exec llm_service nvidia-smi
```

### Debugging Commands

```bash
# Enter container shell
docker-compose exec [service_name] /bin/bash

# View container logs
docker-compose logs -f [service_name]

# Check container resource usage
docker stats [container_name]

# Inspect container configuration
docker inspect [container_name]

# View Docker system information
docker system df
docker system info
```

### Log Analysis

```bash
# View all service logs
docker-compose logs

# Follow logs in real-time
docker-compose logs -f

# View logs for specific service
docker-compose logs llm_service

# Search logs for errors
docker-compose logs | grep -i error

# Export logs to file
docker-compose logs > aura_logs.txt
```

## Performance Optimization

### Resource Allocation

1. **CPU Optimization**
   ```yaml
   services:
     llm_service:
       deploy:
         resources:
           limits:
             cpus: '8.0'
       environment:
         - OMP_NUM_THREADS=8
         - VLLM_WORKER_USE_RAY=true
   ```

2. **Memory Optimization**
   ```yaml
   services:
     llm_service:
       deploy:
         resources:
           limits:
             memory: 16G
       environment:
         - VLLM_GPU_MEMORY_UTILIZATION=0.8
   ```

### Network Optimization

```yaml
services:
  aura_web_server:
    networks:
      - aura_network

networks:
  aura_network:
    driver: bridge
    ipam:
      config:
        - subnet: 172.20.0.0/16
```

### Storage Optimization

```yaml
services:
  neo4j:
    volumes:
      - type: volume
        source: neo4j_data
        target: /data
        volume:
          nocopy: true
    tmpfs:
      - /tmp:noexec,nosuid,size=1G

volumes:
  neo4j_data:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /fast/ssd/path/neo4j_data
```

### Scaling Services

```bash
# Scale specific services
docker-compose up -d --scale llm_service=2 --scale memory_service=3

# Load balancing configuration
# Add nginx or traefik for load balancing
```

### Performance Monitoring

```bash
# Monitor resource usage
docker stats

# Check service performance
curl http://localhost:8097/api/v1/metrics

# Benchmark performance
docker-compose exec llm_service python benchmark.py
```

---

This Docker setup guide provides comprehensive instructions for deploying AURA in various environments. For additional help, consult the [main installation guide](INSTALLATION.md) or reach out to the community on [Discord](https://discord.gg/aura-ai).