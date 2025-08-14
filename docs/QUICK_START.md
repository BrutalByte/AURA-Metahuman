# AURA Quick Start Guide

Welcome to AURA! This guide will get you up and running in under 30 minutes.

## Development Status Notice ✅

**AURA has completed comprehensive system testing and validation.** The system is now in **Phase 4: Final Polish and Validation** with all critical components operational:

- ✅ **System Integration Testing**: Complete end-to-end testing scenarios validated
- ✅ **Performance Testing**: Load testing, stress testing, and resource optimization completed
- ✅ **Production Readiness**: Security, backup, and monitoring systems validated
- ✅ **Security Components**: Advanced authentication, middleware, and validation systems operational
- 🚧 **Documentation Finalization**: User guides and API documentation being updated
- 🚧 **Release Preparation**: Final polish and deployment materials in progress

The system is production-ready with ongoing documentation updates. For current development status, see [Development Status](DEVELOPMENT_STATUS.md).

## Prerequisites Check

Before starting, ensure you have:

### Required Software
- **Python 3.10+** (`python --version`)
- **Node.js 18+** (`node --version`) 
- **Docker & Docker Compose** (`docker --version && docker-compose --version`)
- **Git with LFS** (`git lfs version`)

### Hardware Requirements
- **Minimum**: 16GB RAM, 50GB free disk space
- **Recommended**: 32GB RAM, 100GB free disk space, NVIDIA GPU with 8GB+ VRAM
- **CPU-only mode**: Supported but slower

### API Keys (Required)
- **Brave Search API Key**: Get from [Brave Search API](https://api.search.brave.com/)
- **Hugging Face Token**: Get from [Hugging Face](https://huggingface.co/settings/tokens)

### Docker Desktop (Optional)
- **Docker Desktop with MCP Server**: For container self-awareness features (Phase 1 complete ✅)
- **MCP Server enabled**: Check Docker Desktop settings → Features in development → Enable MCP
- **Current Status**: Core infrastructure, protocol adapter, REST/gRPC APIs, intelligent caching, AURA service integration, security implementation, and comprehensive testing suite fully operational
- **Phase 2 Progress**: Monitoring and observability implementation with health check endpoints, structured logging, and debugging tools in active development 🚧

### Model Context Protocol (MCP) Configuration
- **MCP Servers**: AURA supports MCP servers for enhanced tool integration
- **Configuration**: Located at `.kiro/settings/mcp.json` (workspace) and `~/.kiro/settings/mcp.json` (user)
- **Default Server**: Fetch server for web content retrieval is pre-configured
- **Installation**: MCP servers are installed automatically via `uvx` when first accessed
- **Management**: Use command palette "MCP" commands or configure via JSON files

### Health Monitoring & Metrics ✅ Production Ready (🚧 Enhancement In Progress)
- **Comprehensive Service Monitoring**: AURA includes advanced health monitoring with intelligent auto-recovery. Core infrastructure is complete with comprehensive health check system enhancements currently in progress
- **Multiple Recovery Strategies**: Automatic restart, graceful degradation, resource scaling, and failover
- **Production-Ready Metrics Collection**: Complete metrics collection system with real-time aggregation, multi-tier storage architecture (hot/warm/cold), statistical analysis, anomaly detection, trend analysis, and comprehensive error handling (fully implemented)
- **Advanced Dependency Management**: Enhanced service relationship tracking with complete visualization (Mermaid & D3.js), predictive analysis engine, simulation capabilities, and adaptive learning suggestion system (85% complete - core features operational) ✅
- **Dependency Visualization**: Interactive dependency graphs, Mermaid diagrams, and D3.js visualizations available via API endpoints ✅
- **Frontend Visualization**: Interactive dependency graph component complete ✅, suggestion review UI complete ✅, dependency configuration UI in progress 🚧
- **Dependency Configuration**: Web-based interface for viewing and editing dependency relationships (in development)
- **Performance Testing**: Comprehensive performance benchmarks completed for large-scale dependency graphs and simulation scenarios ✅
- **Predictive Analysis**: Complete failure prediction algorithms with confidence levels and recommended actions ✅
- **Simulation Engine**: Core failure scenario testing operational (detailed reporting 75% complete) ✅
- **Performance Optimization**: Multi-level caching, connection pooling, and query optimization (core infrastructure complete)
- **Integration Testing Complete**: Phase 2 validation includes comprehensive end-to-end testing, load testing, and Docker integration validation ✅
- **Prometheus Metrics**: Full metrics collection for all services with distributed tracing ✅
- **No additional setup required**: Health monitoring and metrics collection start automatically
- **Real-time Monitoring**: Access health status at http://localhost:8097/api/v1/health/status
- **Dependency Management API**: Full REST API available at http://localhost:8097/api/v1/dependencies/*
- **Current Enhancement**: Phase 1 complete with core features operational; Phase 2 advanced capabilities in development including enhanced monitoring, observability, and ML features

## Installation Methods

### Method 1: One-Click Setup (Recommended)
```bash
git clone <your-repo-url> aura
cd aura
chmod +x scripts/one_click_setup.sh
./scripts/one_click_setup.sh
```

### Method 2: Manual Setup
If the one-click setup fails, follow these steps:

#### Step 1: Clone and Configure
```bash
git clone <your-repo-url> aura
cd aura
cp .env.example .env
```

#### Step 2: Edit Configuration
Edit `.env` file with your API keys:
```env
BRAVE_API_KEY=your_brave_api_key_here
NEO4J_PASSWORD=your_secure_password_here
HF_TOKEN=your_huggingface_token_here

# Optional: Docker MCP Integration (for container self-awareness)
MCP_SERVER_URL=http://host.docker.internal:3000
MCP_AUTH_TOKEN=your_mcp_token_here
```

#### Step 3: Install Dependencies
```bash
# Create virtual environment
python -m venv .venv_aura
source .venv_aura/bin/activate  # On Windows: .venv_aura\Scripts\activate

# Install Python dependencies
pip install -r requirements-desktop.txt

# Install Node.js dependencies and build UI
cd aura_web_ui
npm install  # Installs React 18+, TypeScript, Tailwind CSS, Vite optimized for AI development
npm run build  # Builds optimized production bundle with code splitting and performance optimization
cd ..
```

#### Step 4: Generate gRPC Code
```bash
pip install grpcio-tools
bash scripts/generate_grpc.sh
```

#### Step 5: Build Docker Services
```bash
docker-compose build
```

## Running AURA

### Start Backend Services
```bash
docker-compose up -d
```

### Verify Services Are Running
```bash
# Check service status
docker-compose ps

# View logs if needed
docker-compose logs -f
```

### Start Desktop Application
```bash
# Activate virtual environment if not already active
source .venv_aura/bin/activate  # On Windows: .venv_aura\Scripts\activate

# Run desktop app
python desktop_app.py
```

## First Steps

1. **Wait for services to start** (2-3 minutes on first run)
2. **Check service status** in the desktop app bottom bar or web interface
3. **Use the setup wizard** - New users will see a guided setup wizard for easy configuration
4. **Monitor service health** - AURA automatically monitors and recovers failed services with intelligent strategies
   - Health monitoring service runs on port 8097
   - Check health status: `curl http://localhost:8097/api/v1/health/status`
   - View recovery status: `curl http://localhost:8097/api/v1/recovery/status`
   - View dependency graph: `curl http://localhost:8097/api/v1/dependencies/graph`
   - Get Mermaid diagram: `curl http://localhost:8097/api/v1/dependencies/graph/mermaid`
   - Get D3.js visualization data: `curl http://localhost:8097/api/v1/dependencies/graph/d3`
   - View failure predictions: `curl http://localhost:8097/api/v1/dependencies/predictions`
   - Run failure simulation: `curl -X POST http://localhost:8097/api/v1/dependencies/simulate -H "Content-Type: application/json" -d '{"failed_services": ["memory-service"]}'`
   - Access metrics data: `curl http://localhost:8097/api/v1/metrics/current/llm_service`
   - View metric summaries: `curl http://localhost:8097/api/v1/metrics/llm_service/cpu_usage/summary`
   - Check trend analysis: `curl http://localhost:8097/api/v1/metrics/llm_service/response_time/trends?lookback_hours=24`
   - **Graceful degradation**: System continues with reduced functionality if services fail
   - Check degradation status: `curl http://localhost:8090/api/v1/degradation/report`
   - **Performance monitoring**: Real-time system performance tracking and optimization
4. **Try a simple query**: "Hello, what can you do?"
5. **Explore the knowledge graph** in the right panel
6. **Access web interface** at http://localhost:8090 
   - ⚠️ **Note**: Web interface responsive layout (Task 2) is currently in progress
   - Basic functionality available, responsive sidebar navigation being implemented
7. **Use service management** - Monitor and control services through the web interface
8. **View real-time status** - Service status indicators update automatically

## Quick Validation

Run these commands to validate your setup:
```bash
# Validate environment and dependencies
python scripts/validate_environment.py

# Run system health check
python scripts/health_check.py

# Check comprehensive system health
curl http://localhost:8097/api/v1/health/status | python -m json.tool

# Validate configuration
curl http://localhost:8097/api/v1/diagnostics/config | python -m json.tool
```

## Diagnostic Tools

AURA includes comprehensive diagnostic tools for troubleshooting:

```bash
# Run deployment validator with structured JSON output (default, recommended for automation)
python scripts/validate_deployment.py --json > system_info.json

# Run deployment validator with human-readable output
python scripts/validate_deployment.py

# Collect all service logs
docker-compose logs > aura_logs.txt

# Monitor system resources
docker stats --no-stream > docker_stats.txt

# Analyze error patterns
docker-compose logs | grep -i "error\|exception\|failed"
```

## Common Issues

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for comprehensive troubleshooting with diagnostic tools.

### Quick Fixes
- **Services won't start**: Check Docker is running and ports aren't in use
- **GPU not detected**: Ensure nvidia-docker is installed
- **Permission errors**: Check file permissions and Docker group membership
- **Out of memory**: Reduce VLLM_GPU_UTILIZATION in .env to 0.5
- **Need detailed diagnostics**: Run `python scripts/validate_deployment.py --json` (structured) or `python scripts/validate_deployment.py` (readable)

## Next Steps

- Read [ARCHITECTURE.md](ARCHITECTURE.md) to understand the system
- Check [PLUGIN_DEVELOPMENT.md](PLUGIN_DEVELOPMENT.md) to create plugins
- See [API_REFERENCE.md](API_REFERENCE.md) for service APIs

## Getting Help

- Check [Deployment Validation Guide](DEPLOYMENT_VALIDATION.md) - Comprehensive validation system documentation
- Check [Troubleshooting Guide](TROUBLESHOOTING.md) - Comprehensive guide with diagnostic tools
- Review [FAQ](FAQ.md)
- Run diagnostic tools: `python scripts/validate_deployment.py --json` (structured) or `python scripts/validate_deployment.py` (readable)
- Open an issue on GitHub with diagnostic information
- Join our Discord community

---
*Setup time: ~15-30 minutes | Last updated: 2025-01-28*