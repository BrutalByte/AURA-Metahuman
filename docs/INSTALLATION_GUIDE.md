# AURA Installation Guide

## Overview

This comprehensive guide will walk you through installing AURA (Advanced Unified Responsive Assistant) on Windows, macOS, and Linux systems. AURA is a privacy-first AI assistant that runs entirely on your local machine.

## Table of Contents

- [System Requirements](#system-requirements)
- [Quick Start](#quick-start)
- [Platform-Specific Installation](#platform-specific-installation)
- [Docker Installation](#docker-installation)
- [Configuration](#configuration)
- [Verification](#verification)
- [Troubleshooting](#troubleshooting)
- [Next Steps](#next-steps)

## System Requirements

### Minimum Requirements

- **CPU**: 4-core processor (Intel i5/AMD Ryzen 5 or equivalent)
- **RAM**: 8GB (16GB recommended for optimal performance)
- **Storage**: 20GB free space (50GB recommended)
- **GPU**: Optional but recommended (NVIDIA GPU with 8GB+ VRAM for best performance)
- **Network**: Internet connection for initial setup and model downloads

### Recommended Requirements

- **CPU**: 8-core processor (Intel i7/AMD Ryzen 7 or equivalent)
- **RAM**: 32GB
- **Storage**: 100GB free space (SSD recommended)
- **GPU**: NVIDIA RTX 3080/4080 or equivalent with 12GB+ VRAM
- **Network**: High-speed internet for faster model downloads

### Software Prerequisites

- **Python**: 3.10 or higher
- **Node.js**: 16.0 or higher
- **Docker**: 20.10 or higher (recommended)
- **Git**: Latest version

## Quick Start

For users who want to get AURA running quickly:

### Option 1: One-Click Setup (Recommended)

```bash
# Download and run the setup script
curl -fsSL https://raw.githubusercontent.com/aura-project/aura/main/scripts/install.sh | bash
```

### Option 2: Docker Compose (Easiest)

```bash
# Clone the repository
git clone https://github.com/aura-project/aura.git
cd aura

# Start with Docker Compose
docker-compose up -d

# Access AURA at http://localhost:8080
```

### Option 3: Manual Installation

Follow the platform-specific instructions below for a customized installation.

## Platform-Specific Installation

### Windows Installation

#### Prerequisites

1. **Install Python 3.10+**:
   - Download from [python.org](https://www.python.org/downloads/)
   - During installation, check "Add Python to PATH"
   - Verify: `python --version`

2. **Install Node.js**:
   - Download from [nodejs.org](https://nodejs.org/)
   - Verify: `node --version` and `npm --version`

3. **Install Git**:
   - Download from [git-scm.com](https://git-scm.com/)
   - Verify: `git --version`

4. **Install Docker Desktop** (Optional but recommended):
   - Download from [docker.com](https://www.docker.com/products/docker-desktop/)
   - Enable WSL 2 integration if using WSL

#### Installation Steps

1. **Clone the Repository**:
```cmd
git clone https://github.com/aura-project/aura.git
cd aura
```

2. **Run Windows Setup Script**:
```cmd
scripts\setup_windows.bat
```

3. **Alternative Manual Setup**:
```cmd
# Create virtual environment
python -m venv .venv_aura
.venv_aura\Scripts\activate.bat

# Install Python dependencies
pip install -r requirements-desktop.txt

# Install Node.js dependencies
cd aura_web_ui
npm install
npm run build
cd ..

# Copy configuration
copy .env.example .env
# Edit .env file with your preferences

# Start AURA
python desktop_app.py
```

#### Windows-Specific Configuration

Edit `.env` file:
```env
# Windows-specific paths
AURA_DATA_DIR=C:\Users\%USERNAME%\AppData\Local\AURA
AURA_MODELS_DIR=C:\Users\%USERNAME%\AppData\Local\AURA\models
AURA_LOGS_DIR=C:\Users\%USERNAME%\AppData\Local\AURA\logs

# GPU Configuration (if available)
AURA_DEVICE=cuda  # or cpu
CUDA_VISIBLE_DEVICES=0
```

### macOS Installation

#### Prerequisites

1. **Install Homebrew**:
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

2. **Install Python 3.10+**:
```bash
brew install python@3.10
python3.10 --version
```

3. **Install Node.js**:
```bash
brew install node
node --version && npm --version
```

4. **Install Git**:
```bash
brew install git
git --version
```

5. **Install Docker Desktop** (Optional):
```bash
brew install --cask docker
```

#### Installation Steps

1. **Clone the Repository**:
```bash
git clone https://github.com/aura-project/aura.git
cd aura
```

2. **Run macOS Setup Script**:
```bash
chmod +x scripts/setup_macos.sh
./scripts/setup_macos.sh
```

3. **Alternative Manual Setup**:
```bash
# Create virtual environment
python3.10 -m venv .venv_aura
source .venv_aura/bin/activate

# Install Python dependencies
pip install -r requirements-desktop.txt

# Install Node.js dependencies
cd aura_web_ui
npm install
npm run build
cd ..

# Copy configuration
cp .env.example .env
# Edit .env file with your preferences

# Start AURA
python desktop_app.py
```

#### macOS-Specific Configuration

Edit `.env` file:
```env
# macOS-specific paths
AURA_DATA_DIR=$HOME/Library/Application Support/AURA
AURA_MODELS_DIR=$HOME/Library/Application Support/AURA/models
AURA_LOGS_DIR=$HOME/Library/Logs/AURA

# GPU Configuration (Apple Silicon)
AURA_DEVICE=mps  # or cpu for Intel Macs
```

### Linux Installation

#### Prerequisites (Ubuntu/Debian)

```bash
# Update package list
sudo apt update

# Install Python 3.10+
sudo apt install python3.10 python3.10-venv python3.10-dev python3-pip

# Install Node.js
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt install nodejs

# Install Git
sudo apt install git

# Install Docker (optional)
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER
```

#### Prerequisites (CentOS/RHEL/Fedora)

```bash
# Install Python 3.10+
sudo dnf install python3.10 python3.10-venv python3.10-devel python3-pip

# Install Node.js
sudo dnf install nodejs npm

# Install Git
sudo dnf install git

# Install Docker (optional)
sudo dnf install docker
sudo systemctl start docker
sudo systemctl enable docker
sudo usermod -aG docker $USER
```

#### Installation Steps

1. **Clone the Repository**:
```bash
git clone https://github.com/aura-project/aura.git
cd aura
```

2. **Run Linux Setup Script**:
```bash
chmod +x scripts/setup_linux.sh
./scripts/setup_linux.sh
```

3. **Alternative Manual Setup**:
```bash
# Create virtual environment
python3.10 -m venv .venv_aura
source .venv_aura/bin/activate

# Install Python dependencies
pip install -r requirements-desktop.txt

# Install Node.js dependencies
cd aura_web_ui
npm install
npm run build
cd ..

# Copy configuration
cp .env.example .env
# Edit .env file with your preferences

# Start AURA
python desktop_app.py
```

#### Linux-Specific Configuration

Edit `.env` file:
```env
# Linux-specific paths
AURA_DATA_DIR=$HOME/.local/share/aura
AURA_MODELS_DIR=$HOME/.local/share/aura/models
AURA_LOGS_DIR=$HOME/.local/share/aura/logs

# GPU Configuration
AURA_DEVICE=cuda  # or cpu
CUDA_VISIBLE_DEVICES=0
```

## Docker Installation

Docker provides the easiest and most consistent installation experience across all platforms.

### Prerequisites

- Docker 20.10+
- Docker Compose 2.0+
- 8GB+ RAM available to Docker

### Quick Docker Setup

1. **Clone Repository**:
```bash
git clone https://github.com/aura-project/aura.git
cd aura
```

2. **Configure Environment**:
```bash
cp .env.example .env
# Edit .env file as needed
```

3. **Start Services**:
```bash
docker-compose up -d
```

4. **Access AURA**:
   - Web Interface: http://localhost:8080
   - API: http://localhost:8080/api
   - Health Check: http://localhost:8080/health

### Docker Configuration Options

#### CPU-Only Setup
```yaml
# docker-compose.override.yml
version: '3.8'
services:
  llm-service:
    environment:
      - AURA_DEVICE=cpu
```

#### GPU Setup (NVIDIA)
```yaml
# docker-compose.override.yml
version: '3.8'
services:
  llm-service:
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
    environment:
      - AURA_DEVICE=cuda
```

#### Development Setup
```yaml
# docker-compose.dev.yml
version: '3.8'
services:
  aura-web-server:
    volumes:
      - ./aura_web_ui:/app/aura_web_ui
    environment:
      - DEBUG=true
      - HOT_RELOAD=true
```

### Docker Management Commands

```bash
# View running services
docker-compose ps

# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Update services
docker-compose pull
docker-compose up -d

# Reset everything
docker-compose down -v
docker-compose up -d
```

## Configuration

### Environment Variables

AURA uses environment variables for configuration. Copy `.env.example` to `.env` and customize:

```env
# Core Configuration
AURA_DEVICE=cuda          # cuda, cpu, or mps (Apple Silicon)
AURA_HOST=0.0.0.0        # Host to bind to
AURA_PORT=8080           # Port for web interface

# Model Configuration
VLLM_MODEL=microsoft/DialoGPT-medium  # Default LLM model
WHISPER_MODEL=base       # Speech recognition model
TTS_MODEL=tts_models/en/ljspeech/tacotron2-DDC  # Text-to-speech model

# API Keys (optional)
BRAVE_API_KEY=your_brave_api_key_here
HF_TOKEN=your_huggingface_token_here

# Database Configuration
NEO4J_PASSWORD=your_neo4j_password
MILVUS_PASSWORD=your_milvus_password

# Security
JWT_SECRET=your_jwt_secret_here
API_KEY=your_api_key_here

# Paths
AURA_DATA_DIR=./data
AURA_MODELS_DIR=./models
AURA_LOGS_DIR=./logs
```

### Service Configuration

Individual services can be configured via YAML files in the `config/` directory:

- `llm_config.yaml` - Language model settings
- `speech_config.yaml` - Speech recognition and synthesis
- `memory_config.yaml` - Vector memory configuration
- `knowledge_config.yaml` - Knowledge graph settings

### Hardware Optimization

#### GPU Configuration

For NVIDIA GPUs:
```env
AURA_DEVICE=cuda
CUDA_VISIBLE_DEVICES=0,1  # Use specific GPUs
VLLM_GPU_MEMORY_UTILIZATION=0.8  # GPU memory usage
```

For Apple Silicon:
```env
AURA_DEVICE=mps
PYTORCH_ENABLE_MPS_FALLBACK=1
```

#### CPU Configuration

For CPU-only setups:
```env
AURA_DEVICE=cpu
OMP_NUM_THREADS=8  # Number of CPU threads
PYTORCH_NUM_THREADS=8
```

#### Memory Configuration

```env
# Python memory settings
PYTHONMALLOC=malloc
MALLOC_ARENA_MAX=2

# Service memory limits
VLLM_MAX_MODEL_LEN=2048
WHISPER_MAX_AUDIO_LENGTH=30
```

## Verification

### Health Check

After installation, verify AURA is working:

1. **Web Interface**: Open http://localhost:8080
2. **API Health**: Check http://localhost:8080/health
3. **Service Status**: Run `python scripts/health_check.py`

### Test Commands

```bash
# Test LLM service
curl -X POST http://localhost:8080/api/llm/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello, how are you?", "max_tokens": 50}'

# Test speech service
curl -X POST http://localhost:8080/api/speech/synthesize \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello world", "voice": "default"}'

# Test memory service
curl http://localhost:8080/api/memory/status
```

### Performance Benchmarks

Run performance tests:

```bash
# Basic performance test
python scripts/benchmark.py

# Load test
python scripts/load_test.py --concurrent-users 10 --duration 60

# Memory usage test
python scripts/memory_test.py
```

## Troubleshooting

### Common Issues

#### 1. Python Version Issues

**Problem**: `python: command not found` or wrong Python version

**Solution**:
```bash
# Linux/macOS
which python3.10
python3.10 --version

# Windows
where python
python --version
```

#### 2. Permission Denied (Linux/macOS)

**Problem**: Permission denied when running scripts

**Solution**:
```bash
chmod +x scripts/*.sh
sudo chown -R $USER:$USER ~/.local/share/aura
```

#### 3. Docker Issues

**Problem**: Docker containers not starting

**Solution**:
```bash
# Check Docker daemon
docker info

# Check logs
docker-compose logs

# Reset Docker
docker-compose down -v
docker system prune -f
docker-compose up -d
```

#### 4. GPU Not Detected

**Problem**: CUDA/GPU not available

**Solution**:
```bash
# Check NVIDIA drivers
nvidia-smi

# Check CUDA installation
nvcc --version

# Check PyTorch GPU support
python -c "import torch; print(torch.cuda.is_available())"
```

#### 5. Out of Memory

**Problem**: System runs out of memory

**Solution**:
- Reduce model sizes in configuration
- Increase system swap space
- Use CPU-only mode
- Close other applications

#### 6. Port Already in Use

**Problem**: Port 8080 already in use

**Solution**:
```bash
# Find process using port
lsof -i :8080  # Linux/macOS
netstat -ano | findstr :8080  # Windows

# Kill process or change port in .env
AURA_PORT=8081
```

### Log Analysis

Check logs for issues:

```bash
# Application logs
tail -f logs/aura.log

# Service-specific logs
tail -f logs/llm_service.log
tail -f logs/speech_service.log

# Docker logs
docker-compose logs -f llm-service
```

### Getting Help

1. **Documentation**: Check the [docs](./README.md) directory
2. **GitHub Issues**: Report bugs and request features
3. **Community**: Join our Discord/Slack community
4. **Support**: Email support@aura-project.org

## Next Steps

After successful installation:

1. **Configuration**: Customize AURA for your needs
2. **Models**: Download additional AI models
3. **Integration**: Set up integrations with other tools
4. **Customization**: Modify AURA's behavior and appearance
5. **Development**: Contribute to the project

### Recommended First Steps

1. **Complete Setup Wizard**: Run the web-based setup wizard
2. **Download Models**: Use the model manager to download AI models
3. **Test Features**: Try voice commands, chat, and knowledge queries
4. **Configure Preferences**: Set up your preferred AI personality
5. **Explore APIs**: Check out the API documentation

### Advanced Configuration

- **Custom Models**: Learn how to use your own AI models
- **Plugin Development**: Create custom plugins and extensions
- **API Integration**: Integrate AURA with external services
- **Performance Tuning**: Optimize for your specific hardware
- **Security Hardening**: Secure your AURA installation

For detailed information on these topics, see the [Advanced Configuration Guide](./ADVANCED_CONFIGURATION.md).

## Support

If you encounter issues during installation:

1. Check the [Troubleshooting Guide](./TROUBLESHOOTING.md)
2. Search existing [GitHub Issues](https://github.com/aura-project/aura/issues)
3. Create a new issue with detailed information
4. Join our community for help and discussion

Welcome to AURA! 🚀