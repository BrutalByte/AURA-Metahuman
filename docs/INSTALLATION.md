# AURA Installation Guide

This comprehensive guide will help you install and set up AURA (Advanced Unified Responsive Assistant) on your system. AURA is a privacy-first AI assistant that runs entirely on your local machine.

## Table of Contents

- [System Requirements](#system-requirements)
- [Quick Installation](#quick-installation)
- [Platform-Specific Installation](#platform-specific-installation)
- [Manual Installation](#manual-installation)
- [Docker Setup](#docker-setup)
- [Configuration](#configuration)
- [Verification](#verification)
- [Troubleshooting](#troubleshooting)
- [Next Steps](#next-steps)

## System Requirements

### Minimum Requirements

- **Operating System**: Windows 10+, macOS 10.15+, or Ubuntu 20.04+
- **RAM**: 16GB (8GB minimum, but 16GB+ recommended)
- **Storage**: 50GB free disk space
- **CPU**: 4+ cores recommended
- **Internet**: Required for initial setup and optional web search features

### Recommended Requirements

- **RAM**: 32GB for optimal performance
- **Storage**: 100GB+ free disk space (SSD recommended)
- **GPU**: NVIDIA GPU with 8GB+ VRAM for GPU acceleration
- **CPU**: 8+ cores for better performance

### Required Software

- **Python**: 3.10 or higher
- **Node.js**: 18 or higher
- **Docker**: Latest version with Docker Compose
- **Git**: For cloning the repository

## Quick Installation

> ⚠️ **Important for Windows Users**: Before installation, configure antivirus exclusions to prevent interference with development tools. See [Antivirus Exclusions Guide](ANTIVIRUS_EXCLUSIONS.md) or run the automated setup script after cloning.

The fastest way to get AURA running is using our enhanced setup scripts:

### Windows

```cmd
# Clone the repository
git clone https://github.com/your-org/aura.git
cd aura

# RECOMMENDED: Set up antivirus exclusions (run as Administrator)
scripts\setup_antivirus_exclusions.bat

# Run the enhanced setup script
scripts\enhanced_setup.bat
```

### Linux/macOS

```bash
# Clone the repository
git clone https://github.com/your-org/aura.git
cd aura

# Make the script executable and run it
chmod +x scripts/enhanced_setup.sh
./scripts/enhanced_setup.sh
```

### Python-based Setup (All Platforms)

```bash
# Clone the repository
git clone https://github.com/your-org/aura.git
cd aura

# Run the Python setup script
python scripts/enhanced_setup.py
```

The enhanced setup scripts will:
- ✅ Validate system requirements
- ✅ Check and install dependencies
- ✅ Set up Python and Node.js environments
- ✅ Build the web interface
- ✅ Configure Docker services
- ✅ Create configuration files
- ✅ Run validation tests
- ✅ Optionally start services

## Platform-Specific Installation

### Windows Installation

#### Prerequisites

1. **Install Python 3.10+**
   - Download from [python.org](https://www.python.org/downloads/)
   - During installation, check "Add Python to PATH"
   - Verify: `python --version`

2. **Install Node.js 18+**
   - Download from [nodejs.org](https://nodejs.org/)
   - Verify: `node --version` and `npm --version`

3. **Install Docker Desktop**
   - Download from [docker.com](https://www.docker.com/products/docker-desktop)
   - Start Docker Desktop and ensure it's running
   - Verify: `docker --version` and `docker-compose --version`

4. **Install Git**
   - Download from [git-scm.com](https://git-scm.com/)
   - Verify: `git --version`

#### Installation Steps

```cmd
# 1. Clone the repository
git clone https://github.com/your-org/aura.git
cd aura

# 2. Run the Windows setup script
scripts\enhanced_setup.bat

# 3. Follow the prompts and wait for completion
# The script will guide you through each step

# 4. Edit configuration (optional)
notepad .env

# 5. Access AURA
# Web interface: http://localhost:8090
# Health monitoring: http://localhost:8097
```

### macOS Installation

#### Prerequisites

1. **Install Homebrew** (recommended package manager)
   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```

2. **Install Python 3.10+**
   ```bash
   brew install python@3.10
   python3 --version
   ```

3. **Install Node.js 18+**
   ```bash
   brew install node@18
   node --version && npm --version
   ```

4. **Install Docker Desktop**
   - Download from [docker.com](https://www.docker.com/products/docker-desktop)
   - Or install via Homebrew: `brew install --cask docker`
   - Start Docker Desktop
   - Verify: `docker --version`

5. **Install Git**
   ```bash
   brew install git
   git --version
   ```

#### Installation Steps

```bash
# 1. Clone the repository
git clone https://github.com/your-org/aura.git
cd aura

# 2. Run the setup script
chmod +x scripts/enhanced_setup.sh
./scripts/enhanced_setup.sh

# 3. Edit configuration (optional)
nano .env

# 4. Access AURA
# Web interface: http://localhost:8090
# Health monitoring: http://localhost:8097
```

### Linux Installation (Ubuntu/Debian)

#### Prerequisites

```bash
# Update package list
sudo apt update

# Install Python 3.10+
sudo apt install python3.10 python3.10-venv python3-pip

# Install Node.js 18+
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt-get install -y nodejs

# Install Docker
sudo apt-get install ca-certificates curl gnupg lsb-release
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install docker-ce docker-ce-cli containerd.io docker-compose-plugin

# Add user to docker group
sudo usermod -aG docker $USER
newgrp docker

# Install Git
sudo apt install git

# Verify installations
python3 --version
node --version
docker --version
git --version
```

#### Installation Steps

```bash
# 1. Clone the repository
git clone https://github.com/your-org/aura.git
cd aura

# 2. Run the setup script
chmod +x scripts/enhanced_setup.sh
./scripts/enhanced_setup.sh

# 3. Edit configuration (optional)
nano .env

# 4. Access AURA
# Web interface: http://localhost:8090
# Health monitoring: http://localhost:8097
```

## Manual Installation

If you prefer to install manually or the automated scripts don't work for your environment:

### Step 1: Clone Repository

```bash
git clone https://github.com/your-org/aura.git
cd aura
```

### Step 2: Set Up Python Environment

```bash
# Create virtual environment
python -m venv .venv_aura

# Activate virtual environment
# Windows:
.venv_aura\Scripts\activate
# Linux/macOS:
source .venv_aura/bin/activate

# Install Python dependencies
pip install --upgrade pip
pip install -r requirements-desktop.txt
```

### Step 3: Set Up Node.js Environment

```bash
# Navigate to web UI directory
cd aura_web_ui

# Install Node.js dependencies
npm install

# Build the web interface
npm run build

# Return to project root
cd ..
```

### Step 4: Generate gRPC Code (Optional)

```bash
# Linux/macOS:
bash scripts/generate_grpc.sh

# Windows (if you have bash):
bash scripts/generate_grpc.sh
```

### Step 5: Configure Environment

```bash
# Copy example environment file
cp .env.example .env

# Edit configuration file
# Add your API keys and configuration
nano .env  # or use your preferred editor
```

### Step 6: Set Up Docker Services

```bash
# Validate Docker Compose configuration
docker-compose config

# Build Docker images
docker-compose build

# Start services
docker-compose up -d
```

### Step 7: Verify Installation

```bash
# Check service status
docker-compose ps

# Run validation tests (JSON output for programmatic use)
python scripts/validate_deployment.py --json

# For human-readable output, use:
# python scripts/validate_deployment.py

# Access web interface
# Open http://localhost:8090 in your browser
```

## Docker Setup

AURA uses Docker Compose to orchestrate multiple services. Here's what gets deployed:

### Core Services

- **aura_web_server** (Port 8090): Main web server and API gateway
- **llm_service** (Port 8091): Language model inference service
- **speech_service** (Port 8092): Speech recognition and synthesis
- **memory_service** (Port 8093): Vector-based semantic memory
- **knowledge_service** (Port 8094): Knowledge graph operations
- **search_service** (Port 8095): Web search integration
- **avatar_service** (Port 8096): Avatar and visual representation
- **health_monitoring_service** (Port 8097): Health monitoring and recovery

### Data Services

- **neo4j** (Port 7687): Graph database for knowledge storage
- **milvus-standalone** (Port 19530): Vector database for semantic search
- **etcd** (Port 2379): Configuration and coordination service
- **minio** (Port 9000): Object storage for models and data

### Docker Commands

```bash
# Start all services
docker-compose up -d

# View service status
docker-compose ps

# View logs
docker-compose logs -f [service_name]

# Stop all services
docker-compose down

# Rebuild and restart services
docker-compose up -d --build

# Scale a service
docker-compose up -d --scale llm_service=2

# Remove all containers and volumes
docker-compose down -v
```

## Configuration

### Environment Variables

Edit the `.env` file to configure AURA:

```bash
# Required: Neo4j Database Password
NEO4J_PASSWORD=your_secure_password_here

# Optional: API Keys for enhanced functionality
BRAVE_API_KEY=your_brave_search_api_key_here
HF_TOKEN=your_huggingface_token_here

# GPU Configuration
AURA_DEVICE=cpu  # or 'cuda' for GPU acceleration

# Model Configuration
VLLM_MODEL=microsoft/DialoGPT-medium
LOG_LEVEL=INFO

# Optional: Advanced Configuration
VLLM_GPU_UTILIZATION=0.8
SPEECH_MODEL=openai/whisper-base
MEMORY_BACKEND=chromadb
```

### API Keys Setup

#### Brave Search API Key (Optional)
1. Visit [Brave Search API](https://api.search.brave.com/)
2. Sign up for an account
3. Generate an API key
4. Add to `.env`: `BRAVE_API_KEY=your_key_here`

#### Hugging Face Token (Optional)
1. Visit [Hugging Face](https://huggingface.co/)
2. Create an account and go to Settings → Access Tokens
3. Generate a new token
4. Add to `.env`: `HF_TOKEN=your_token_here`

### GPU Configuration

If you have an NVIDIA GPU with CUDA support:

1. Install [NVIDIA Docker runtime](https://github.com/NVIDIA/nvidia-docker)
2. Set `AURA_DEVICE=cuda` in `.env`
3. Restart services: `docker-compose restart`

### Advanced Configuration

For advanced users, you can modify service-specific configuration files in the `config/` directory:

- `llm_config.yaml`: LLM service settings
- `speech_config.yaml`: Speech service configuration
- `memory_config.yaml`: Memory service parameters
- `knowledge_config.yaml`: Knowledge service setup

## Verification

### Quick Health Check

```bash
# Check if all services are running
docker-compose ps

# Verify web interface is accessible
curl http://localhost:8090

# Check health monitoring endpoint
curl http://localhost:8097/api/v1/health/status
```

### Comprehensive Validation

```bash
# Run the deployment validator with structured JSON output (recommended for automation)
python scripts/validate_deployment.py --json

# Run the deployment validator with human-readable output
python scripts/validate_deployment.py

# Run system health check
python scripts/health_check.py

# Check comprehensive system health
curl http://localhost:8097/api/v1/health/status | python -m json.tool

# Validate configuration
curl http://localhost:8097/api/v1/diagnostics/config | python -m json.tool
```

### Web Interface Test

1. Open your browser and navigate to `http://localhost:8090`
2. You should see the AURA web interface
3. Check the service status in the interface
4. Try sending a test message: "Hello, AURA!"

### Service Management Test

1. Navigate to the Service Management tab
2. View service status and metrics
3. Try restarting a service (e.g., llm_service)
4. Check logs for any service

## Troubleshooting

### Common Issues

#### Services Won't Start

```bash
# Check Docker is running
docker info

# Check for port conflicts
netstat -tulpn | grep :8090

# View service logs
docker-compose logs [service_name]

# Restart services
docker-compose restart
```

#### Out of Memory Errors

```bash
# Check system memory
free -h  # Linux
# or check Task Manager on Windows

# Reduce GPU utilization
# Edit .env: VLLM_GPU_UTILIZATION=0.5

# Use smaller models
# Edit .env: VLLM_MODEL=microsoft/DialoGPT-small
```

#### Permission Errors

```bash
# Linux/macOS: Fix file permissions
sudo chown -R $USER:$USER .
chmod +x scripts/*.sh

# Windows: Run as Administrator
# Right-click Command Prompt → "Run as administrator"
```

#### Network Issues

```bash
# Check if ports are available
netstat -an | findstr :8090  # Windows
netstat -an | grep :8090     # Linux/macOS

# Reset Docker networks
docker-compose down
docker network prune
docker-compose up -d
```

### Getting Help

If you encounter issues:

1. Check the [Deployment Validation Guide](DEPLOYMENT_VALIDATION.md) - comprehensive validation system documentation
2. Check the [Troubleshooting Guide](TROUBLESHOOTING.md) - includes comprehensive diagnostic tools
3. Review the [FAQ](FAQ.md)
4. Run comprehensive diagnostics: `python scripts/validate_deployment.py --json` (structured output) or `python scripts/validate_deployment.py` (human-readable)
5. Check service logs: `docker-compose logs -f`
6. Analyze system health: `python scripts/health_check.py`
7. Open an issue on [GitHub](https://github.com/your-org/aura/issues) with diagnostic information

## Next Steps

After successful installation:

1. **Configure API Keys**: Edit `.env` with your API keys for enhanced functionality
2. **Explore the Interface**: Navigate to `http://localhost:8090` and explore AURA's features
3. **Read the User Guide**: Check out [QUICK_START.md](QUICK_START.md) for usage instructions
4. **Join the Community**: Connect with other users on [Discord](https://discord.gg/aura-ai)
5. **Customize AURA**: Learn about [Plugin Development](PLUGIN_DEVELOPMENT.md)

### Recommended First Steps

1. **Test Basic Functionality**
   - Send a simple message: "What can you do?"
   - Try voice interaction (if speech service is enabled)
   - Explore the knowledge graph visualization

2. **Configure for Your Needs**
   - Enable GPU acceleration if available
   - Add API keys for web search functionality
   - Adjust model settings based on your hardware

3. **Monitor System Health**
   - Check the health monitoring dashboard
   - Review service metrics and performance
   - Set up any necessary alerts

4. **Backup Your Configuration**
   - Save your `.env` file
   - Export any custom configurations
   - Document your setup for future reference

---

**Welcome to AURA!** 🎉

You now have a powerful, privacy-first AI assistant running entirely on your local machine. Enjoy exploring its capabilities and remember that your data never leaves your control.

For support and updates, visit our [GitHub repository](https://github.com/your-org/aura) or join our [community Discord](https://discord.gg/aura-ai).