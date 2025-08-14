# AURA Installation Guide

## Overview

This guide provides detailed installation instructions for AURA on different platforms and deployment scenarios.

## Quick Start

For most users, the one-click installation is recommended:

```bash
git clone https://github.com/aura/aura.git
cd aura
./scripts/one_click_setup.sh  # Linux/macOS
# or
scripts\one_click_setup.bat   # Windows
```

## Platform-Specific Installation

### Windows Installation

#### Prerequisites

1. **Windows 10 or later** (Windows 11 recommended)
2. **PowerShell 5.1+** or **PowerShell Core 7+**
3. **Git for Windows**
4. **Docker Desktop** (optional but recommended)

#### Method 1: One-Click Setup (Recommended)

1. **Open PowerShell as Administrator**
2. **Clone the repository**:
   ```powershell
   git clone https://github.com/aura/aura.git
   cd aura
   ```
3. **Run the setup script**:
   ```powershell
   .\scripts\one_click_setup.bat
   ```
4. **Start AURA**:
   ```powershell
   .\scripts\start_aura.bat
   ```

#### Method 2: Manual Installation

1. **Install Python 3.10+**:
   - Download from [python.org](https://python.org)
   - Ensure "Add to PATH" is checked during installation

2. **Install Node.js 18+**:
   - Download from [nodejs.org](https://nodejs.org)

3. **Install Docker Desktop**:
   - Download from [docker.com](https://docker.com)
   - Enable WSL 2 backend if prompted

4. **Clone and setup**:
   ```powershell
   git clone https://github.com/aura/aura.git
   cd aura
   
   # Create virtual environment
   python -m venv .venv_aura
   .venv_aura\Scripts\activate.bat
   
   # Install Python dependencies
   pip install -r requirements-desktop.txt
   
   # Install Node.js dependencies
   cd aura_web_ui
   npm install
   cd ..
   
   # Setup environment
   copy .env.example .env
   # Edit .env with your settings
   
   # Start services
   docker-compose up -d
   
   # Start AURA
   python desktop_app.py
   ```

#### Windows-Specific Configuration

```powershell
# Set environment variables
$env:AURA_DEVICE = "cuda"  # or "cpu"
$env:AURA_LOG_LEVEL = "INFO"
$env:PYTHONPATH = "$PWD"

# For GPU support, install CUDA toolkit
# Download from: https://developer.nvidia.com/cuda-downloads
```

### macOS Installation

#### Prerequisites

1. **macOS 10.15+** (macOS 12+ recommended)
2. **Homebrew** package manager
3. **Xcode Command Line Tools**

#### Method 1: One-Click Setup (Recommended)

1. **Install Homebrew** (if not already installed):
   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```

2. **Clone and setup**:
   ```bash
   git clone https://github.com/aura/aura.git
   cd aura
   ./scripts/one_click_setup.sh
   ```

3. **Start AURA**:
   ```bash
   ./scripts/start_aura.sh
   ```

#### Method 2: Manual Installation

1. **Install dependencies**:
   ```bash
   # Install Python, Node.js, and Docker
   brew install python@3.10 node docker
   
   # Start Docker
   open -a Docker
   ```

2. **Clone and setup**:
   ```bash
   git clone https://github.com/aura/aura.git
   cd aura
   
   # Create virtual environment
   python3 -m venv .venv_aura
   source .venv_aura/bin/activate
   
   # Install Python dependencies
   pip install -r requirements-desktop.txt
   
   # Install Node.js dependencies
   cd aura_web_ui
   npm install
   cd ..
   
   # Setup environment
   cp .env.example .env
   # Edit .env with your settings
   
   # Start services
   docker-compose up -d
   
   # Start AURA
   python desktop_app.py
   ```

#### macOS-Specific Configuration

```bash
# For Apple Silicon Macs
export DOCKER_DEFAULT_PLATFORM=linux/amd64

# For GPU support (Apple Silicon)
export PYTORCH_ENABLE_MPS_FALLBACK=1

# Increase file descriptor limits
ulimit -n 4096
```

### Linux Installation

#### Prerequisites

**Ubuntu/Debian**:
```bash
sudo apt update
sudo apt install -y python3.10 python3.10-venv python3-pip nodejs npm docker.io docker-compose git curl
```

**CentOS/RHEL/Fedora**:
```bash
sudo dnf install -y python3.10 python3-pip nodejs npm docker docker-compose git curl
# or for older versions:
sudo yum install -y python3 python3-pip nodejs npm docker docker-compose git curl
```

**Arch Linux**:
```bash
sudo pacman -S python nodejs npm docker docker-compose git curl
```

#### Method 1: One-Click Setup (Recommended)

```bash
git clone https://github.com/aura/aura.git
cd aura
./scripts/one_click_setup.sh
```

#### Method 2: Manual Installation

```bash
# Clone repository
git clone https://github.com/aura/aura.git
cd aura

# Create virtual environment
python3 -m venv .venv_aura
source .venv_aura/bin/activate

# Install Python dependencies
pip install -r requirements-desktop.txt

# Install Node.js dependencies
cd aura_web_ui
npm install
cd ..

# Setup environment
cp .env.example .env
# Edit .env with your settings

# Start Docker services
sudo systemctl start docker
sudo systemctl enable docker
sudo usermod -aG docker $USER
# Log out and back in for group changes to take effect

# Start services
docker-compose up -d

# Start AURA
python desktop_app.py
```

#### Linux-Specific Configuration

```bash
# For NVIDIA GPU support
# Install NVIDIA Docker runtime
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | sudo tee /etc/apt/sources.list.d/nvidia-docker.list

sudo apt-get update && sudo apt-get install -y nvidia-docker2
sudo systemctl restart docker

# Test GPU access
docker run --rm --gpus all nvidia/cuda:11.0-base nvidia-smi
```

## Docker Installation

### Prerequisites

- **Docker 20.10+**
- **Docker Compose 2.0+**
- **8GB+ RAM**
- **20GB+ free disk space**

### Standard Docker Setup

1. **Clone repository**:
   ```bash
   git clone https://github.com/aura/aura.git
   cd aura
   ```

2. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

3. **Start services**:
   ```bash
   docker-compose up -d
   ```

4. **Verify installation**:
   ```bash
   docker-compose ps
   curl http://localhost:8000/health
   ```

### Docker with GPU Support

1. **Install NVIDIA Container Toolkit** (Linux only):
   ```bash
   # Ubuntu/Debian
   distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
   curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
   curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | sudo tee /etc/apt/sources.list.d/nvidia-docker.list
   sudo apt-get update && sudo apt-get install -y nvidia-docker2
   sudo systemctl restart docker
   ```

2. **Use GPU-enabled compose file**:
   ```bash
   docker-compose -f docker-compose.gpu.yml up -d
   ```

### Docker Production Setup

```bash
# Use production configuration
docker-compose -f docker-compose.prod.yml up -d

# With custom configuration
docker-compose -f docker-compose.prod.yml --env-file .env.production up -d
```

## Cloud Deployment

### AWS Deployment

#### EC2 Instance Setup

1. **Launch EC2 instance**:
   - **Instance type**: `g4dn.xlarge` (for GPU) or `m5.2xlarge` (CPU only)
   - **AMI**: Ubuntu 20.04 LTS
   - **Storage**: 50GB+ EBS volume
   - **Security group**: Allow ports 22, 80, 443, 8000

2. **Connect and install**:
   ```bash
   ssh -i your-key.pem ubuntu@your-instance-ip
   
   # Update system
   sudo apt update && sudo apt upgrade -y
   
   # Install Docker
   curl -fsSL https://get.docker.com -o get-docker.sh
   sudo sh get-docker.sh
   sudo usermod -aG docker ubuntu
   
   # Install Docker Compose
   sudo curl -L "https://github.com/docker/compose/releases/download/v2.12.2/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
   sudo chmod +x /usr/local/bin/docker-compose
   
   # Clone and setup AURA
   git clone https://github.com/aura/aura.git
   cd aura
   ./scripts/one_click_setup.sh
   ```

3. **Configure for production**:
   ```bash
   # Edit environment for production
   cp .env.example .env.production
   # Set production values
   
   # Start with production config
   docker-compose -f docker-compose.prod.yml --env-file .env.production up -d
   ```

#### ECS Deployment

```yaml
# ecs-task-definition.json
{
  "family": "aura-task",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "2048",
  "memory": "4096",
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
          "name": "AURA_ENVIRONMENT",
          "value": "production"
        }
      ]
    }
  ]
}
```

### Google Cloud Platform

#### Compute Engine Setup

```bash
# Create instance
gcloud compute instances create aura-instance \
    --zone=us-central1-a \
    --machine-type=n1-standard-4 \
    --image-family=ubuntu-2004-lts \
    --image-project=ubuntu-os-cloud \
    --boot-disk-size=50GB \
    --tags=aura-server

# SSH into instance
gcloud compute ssh aura-instance --zone=us-central1-a

# Install and setup AURA
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
git clone https://github.com/aura/aura.git
cd aura
./scripts/one_click_setup.sh
```

#### Google Kubernetes Engine

```yaml
# k8s-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: aura-deployment
spec:
  replicas: 3
  selector:
    matchLabels:
      app: aura
  template:
    metadata:
      labels:
        app: aura
    spec:
      containers:
      - name: aura-web-server
        image: aura/web-server:latest
        ports:
        - containerPort: 8000
        env:
        - name: AURA_ENVIRONMENT
          value: "production"
---
apiVersion: v1
kind: Service
metadata:
  name: aura-service
spec:
  selector:
    app: aura
  ports:
  - port: 80
    targetPort: 8000
  type: LoadBalancer
```

### Azure Deployment

#### Container Instances

```bash
# Create resource group
az group create --name aura-rg --location eastus

# Create container instance
az container create \
    --resource-group aura-rg \
    --name aura-container \
    --image aura/web-server:latest \
    --cpu 2 \
    --memory 4 \
    --ports 8000 \
    --environment-variables AURA_ENVIRONMENT=production
```

## Kubernetes Deployment

### Prerequisites

- **Kubernetes 1.20+**
- **kubectl** configured
- **Helm 3.0+** (optional)

### Basic Kubernetes Setup

1. **Create namespace**:
   ```bash
   kubectl create namespace aura
   ```

2. **Apply configurations**:
   ```bash
   kubectl apply -f k8s/ -n aura
   ```

3. **Verify deployment**:
   ```bash
   kubectl get pods -n aura
   kubectl get services -n aura
   ```

### Helm Chart Installation

```bash
# Add AURA Helm repository
helm repo add aura https://charts.aura.ai
helm repo update

# Install AURA
helm install aura aura/aura \
    --namespace aura \
    --create-namespace \
    --set image.tag=latest \
    --set service.type=LoadBalancer
```

## Configuration

### Environment Variables

Create `.env` file with your configuration:

```bash
# Core Configuration
AURA_ENVIRONMENT=production
AURA_LOG_LEVEL=INFO
AURA_DEVICE=cuda  # or 'cpu'

# Database Configuration
NEO4J_PASSWORD=your_secure_password
MILVUS_HOST=localhost
MILVUS_PORT=19530

# Model Configuration
VLLM_MODEL=llama-2-7b-chat
WHISPER_MODEL=base
TTS_VOICE=default

# Security Configuration
JWT_SECRET=your_jwt_secret_key_here
ENCRYPTION_KEY=your_encryption_key_here

# API Keys (optional)
BRAVE_API_KEY=your_brave_search_api_key
HF_TOKEN=your_huggingface_token
```

### Service Configuration

Edit configuration files in `config/` directory:

- `webserver_config.yaml`: Web server settings
- `llm_config.yaml`: Language model configuration
- `speech_config.yaml`: Speech recognition and TTS
- `memory_config.yaml`: Memory system settings
- `knowledge_config.yaml`: Knowledge graph configuration

### Hardware-Specific Configuration

#### GPU Configuration

```yaml
# llm_config.yaml
model:
  device: cuda
  gpu_memory_fraction: 0.8
  tensor_parallel_size: 1
  max_model_len: 4096
  quantization: null  # or 'awq', 'gptq'

# For multiple GPUs
model:
  tensor_parallel_size: 2
  pipeline_parallel_size: 1
```

#### CPU-Only Configuration

```yaml
# llm_config.yaml
model:
  device: cpu
  cpu_threads: 8
  max_model_len: 2048
  
# Use smaller models for CPU
model:
  name: llama-2-7b-chat-q4_0  # Quantized model
```

#### Memory-Constrained Configuration

```yaml
# memory_config.yaml
vector_store:
  collection_size: 5000  # Reduced from default 10000
  embedding_dim: 256     # Reduced from default 384

# llm_config.yaml
model:
  max_model_len: 2048    # Reduced context length
  max_num_seqs: 16       # Reduced batch size
```

## Verification and Testing

### Health Check

```bash
# Check system health
curl http://localhost:8000/health

# Detailed health check
python scripts/health_check.py
```

### Service Tests

```bash
# Test LLM service
curl -X POST http://localhost:8000/api/v1/llm/chat \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "Hello!"}]}'

# Test speech service
curl -X POST http://localhost:8000/api/v1/speech/tts \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello world", "voice": "default"}'

# Test memory service
curl -X POST http://localhost:8000/api/v1/memory/store \
  -H "Content-Type: application/json" \
  -d '{"content": "Test memory", "metadata": {"type": "test"}}'
```

### Performance Tests

```bash
# Run performance validation
python scripts/performance_validation.py

# Run load tests
python scripts/load_test.py --concurrent-users 10 --duration 60
```

## Troubleshooting

### Common Issues

#### Port Already in Use

```bash
# Find process using port 8000
lsof -i :8000  # Linux/macOS
netstat -ano | findstr :8000  # Windows

# Kill process
kill -9 <PID>  # Linux/macOS
taskkill /PID <PID> /F  # Windows
```

#### Docker Issues

```bash
# Check Docker status
docker --version
docker-compose --version

# Restart Docker
sudo systemctl restart docker  # Linux
# Restart Docker Desktop on Windows/macOS

# Clean up Docker
docker system prune -a
docker volume prune
```

#### GPU Not Detected

```bash
# Check NVIDIA drivers
nvidia-smi

# Check CUDA installation
nvcc --version

# Test Docker GPU access
docker run --rm --gpus all nvidia/cuda:11.0-base nvidia-smi
```

#### Memory Issues

```bash
# Check memory usage
free -h  # Linux
vm_stat  # macOS
wmic OS get TotalVisibleMemorySize,FreePhysicalMemory  # Windows

# Increase swap space (Linux)
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### Log Analysis

```bash
# View service logs
docker-compose logs -f aura-web-server
docker-compose logs -f aura-llm-service

# View system logs
tail -f logs/aura.log
tail -f logs/error.log

# Search for specific errors
grep -i "error" logs/aura.log
grep -i "failed" logs/aura.log
```

### Performance Optimization

#### Database Optimization

```bash
# Neo4j optimization
echo 'dbms.memory.heap.initial_size=2G' >> config/neo4j.conf
echo 'dbms.memory.heap.max_size=4G' >> config/neo4j.conf

# Milvus optimization
echo 'cache.cache_size: 2GB' >> config/milvus.yaml
```

#### Model Optimization

```bash
# Use quantized models for better performance
export VLLM_MODEL=llama-2-7b-chat-awq
export WHISPER_MODEL=distil-whisper/distil-large-v2
```

## Maintenance

### Regular Maintenance Tasks

```bash
# Update AURA
git pull origin main
docker-compose pull
docker-compose up -d

# Clean up old data
python scripts/cleanup.py --older-than 30d

# Backup data
python scripts/backup.py --full

# Check disk space
df -h  # Linux/macOS
dir  # Windows
```

### Monitoring

```bash
# Monitor resource usage
docker stats

# Monitor logs
tail -f logs/aura.log | grep -i error

# Check service health
curl http://localhost:8000/health
```

## Support

If you encounter issues during installation:

1. **Check the logs** for error messages
2. **Review this guide** for troubleshooting steps
3. **Search existing issues** on GitHub
4. **Join our Discord** for community support
5. **Create an issue** on GitHub with detailed information

### Information to Include in Support Requests

- Operating system and version
- Hardware specifications (CPU, RAM, GPU)
- Installation method used
- Error messages and logs
- Steps to reproduce the issue

---

Congratulations! You should now have AURA running on your system. Visit `http://localhost:8000` to start using your personal AI assistant! 🎉