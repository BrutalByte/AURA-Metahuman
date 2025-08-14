# AURA - Advanced Unified Responsive Assistant

<div align="center">

![AURA Logo](docs/assets/logo.png)

**A comprehensive, privacy-first AI assistant that runs entirely on your machine**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-required-blue.svg)](https://www.docker.com/)
[![GPU Accelerated](https://img.shields.io/badge/GPU-accelerated-green.svg)](https://developer.nvidia.com/cuda-downloads)

[Quick Start](#quick-start) • [Features](#features) • [Documentation](#documentation) • [Community](#community)

</div>

## What is AURA?

AURA is a **modular, privacy-first AI assistant** that combines the power of modern AI with complete local control. Unlike cloud-based assistants, AURA runs entirely on your machine, ensuring your conversations and data never leave your control.

### Key Capabilities

🧠 **Local AI Intelligence**
- Large Language Models (vLLM/Llama.cpp)
- Function calling and tool use
- Adaptive context management

🗣️ **Advanced Voice Features**
- Real-time speech recognition
- Natural text-to-speech
- Voice cloning and modification
- Multi-speaker support

🧩 **Knowledge Management**
- Persistent vector memory
- Knowledge graph (Neo4j)
- Web search integration
- Structured data relationships

🔧 **Extensible Platform**
- Plugin system for custom features
- Autonomous self-improvement
- Comprehensive health monitoring with intelligent recovery
- Service development tools
- Multiple interface options

🎯 **Privacy & Control**
- 100% local processing
- No data sent to external servers
- Open source and auditable
- Full customization control

## Quick Start

> ⚠️ **Important for Windows Users**: If you have antivirus software enabled, please add the AURA project directory to your antivirus exclusions to prevent development issues. See [Antivirus Exclusions Guide](docs/ANTIVIRUS_EXCLUSIONS.md) or run `scripts\setup_antivirus_exclusions.bat` as Administrator.

### Option 1: One-Click Setup (Recommended)

```bash
git clone <your-repo-url> aura
cd aura

# Ensure perfect startup
python scripts/ensure_startup.py

# Run comprehensive tests
python scripts/run_comprehensive_tests.py

# Alternative: Original setup script
./scripts/one_click_setup.sh    # Linux/macOS
# or
scripts\one_click_setup.bat     # Windows
```

### Option 2: Manual Setup

1. **Prerequisites**: Python 3.10+, Node.js 18+, Docker, Git
2. **Clone & Configure**:
   ```bash
   git clone <your-repo-url> aura
   cd aura
   cp .env.example .env
   # Edit .env with your API keys
   ```
3. **Install & Build**:
   ```bash
   python -m venv .venv_aura
   source .venv_aura/bin/activate  # Windows: .venv_aura\Scripts\activate
   pip install -r requirements-desktop.txt
   cd aura_web_ui && npm install && npm run build && cd ..
   docker-compose build
   ```
4. **Start AURA**:
   ```bash
   docker-compose up -d
   python desktop_app.py
   ```

### Health Monitoring

AURA includes a comprehensive health monitoring system that automatically:
- **Monitors all services** continuously with configurable intervals and intelligent recovery strategies
- **Detects failures** within 60 seconds using standardized health endpoints  
- **Recovers services** automatically using intelligent strategies (restart, scaling, graceful degradation, migration, failover)
- **Manages service dependencies** with enhanced relationship modeling, complete visualization (Mermaid & D3.js), complete predictive analysis engine with failure prediction algorithms, full simulation engine with detailed reporting, adaptive learning suggestion system, and comprehensive performance testing with benchmarks (85% complete - core visualization and prediction fully operational)
- **Collects comprehensive metrics** with advanced real-time aggregation, multi-tier storage (hot/warm/cold), statistical analysis, anomaly detection, predictive insights, and enhanced error handling with circuit breakers (fully implemented)
- **Optimizes performance** through multi-level caching, connection pooling, and query optimization (core infrastructure complete)
- **Provides real-time status** through REST API and WebSocket updates

**Current Status**: Core health monitoring infrastructure is complete and operational. The system is currently in **Phase 4: Final Polish and Validation** of the program freeze with comprehensive system testing completed and documentation finalization in progress:

- ✅ **System Integration Testing**: Complete end-to-end testing scenarios and workflow validation
- ✅ **Performance Testing**: Extended load testing, stress testing, and resource optimization validation
- ✅ **Production Readiness**: Security configurations, backup procedures, and monitoring systems validated
- ✅ **Advanced Security Components**: Multi-method authentication, security middleware, input validation, and database security
- ✅ **Configuration Management**: Dynamic config management with hot-reloading and validation
- ✅ **Test Framework**: Comprehensive test suite with full coverage and validation
- ✅ **User Interface Improvements**: Enhanced web interface with responsive design, error handling, setup wizard, and service management
- 🚧 **Documentation Finalization**: User documentation, API references, and guides being finalized
- 🚧 **Release Preparation**: Release notes, deployment guides, and migration procedures in progress

The system has successfully completed comprehensive testing and validation phases and is now focused on final documentation updates and release preparation.

Access health monitoring:
- **Health Status**: http://localhost:8097/api/v1/health/status
- **Recovery Status**: http://localhost:8097/api/v1/recovery/status
- **Service Health**: http://localhost:8097/health

### First Steps

1. **Wait for services** to start (2-3 minutes)
2. **Check service status** in the desktop app
3. **Try a simple query**: "Hello, what can you do?"
4. **Access web interface**: http://localhost:8090

> 📖 **Need help?** See our [Quick Start Guide](docs/QUICK_START.md) for detailed instructions.

## Features

### 🤖 AI Capabilities
- **Multiple LLM Backends**: vLLM, Llama.cpp support
- **Function Calling**: Tools and external API integration
- **Context Management**: Intelligent conversation memory
- **Model Flexibility**: Switch between different AI models
- **Self-Healing**: Comprehensive health monitoring with automated service recovery and intelligent failure detection (currently undergoing critical security enhancements)
- **Dependency Intelligence**: Advanced dependency management with complete visualization (Mermaid & D3.js), complete predictive analysis engine with failure prediction algorithms, full simulation engine operational, and adaptive learning suggestion system (85% complete - core features operational, security integration in progress)
- **Interactive Visualization**: Frontend dependency graph component with D3.js complete ✅, suggestion review UI complete ✅, dependency configuration UI in progress 🚧
- **Metrics Intelligence**: Complete metrics collection system with real-time aggregation, multi-tier storage architecture (hot/warm/cold), statistical analysis, anomaly detection, trend analysis, predictive insights, and comprehensive error handling with circuit breakers and retry logic (fully implemented, security validation in progress)
- **Performance Optimization**: Multi-level caching system (in-memory, Redis, database), connection pooling, query optimization, and comprehensive performance monitoring (core infrastructure complete, security integration and test framework fixes in progress)

### 🎙️ Voice & Audio
- **Real-time ASR**: Whisper-based speech recognition
- **Natural TTS**: High-quality text-to-speech
- **Voice Cloning**: Create custom voices with XTTSv2
- **Multi-speaker**: Support for different voice profiles

### 🧠 Memory & Knowledge
- **Vector Memory**: Semantic search through ChromaDB/Milvus
- **Knowledge Graph**: Structured data with Neo4j
- **Web Search**: Real-time information via Brave API
- **Persistent Storage**: Conversations and data retention

### 🔧 Extensibility
- **Plugin System**: Easy-to-develop extensions
- **Service Architecture**: Modular, scalable design
- **API Access**: REST and gRPC interfaces
- **Custom Models**: Bring your own AI models

### 🖥️ Interfaces
- **Desktop App**: Native PyQt6 application with system integration
- **Web Interface**: Modern React 18+ with TypeScript and Tailwind CSS optimized for AI code generation
- **Setup Wizard**: Guided configuration interface for new users
- **Service Management**: Real-time service monitoring and control interface
- **Voice Control**: Hands-free interaction with visual feedback
- **API Access**: Programmatic integration with comprehensive endpoints

### 🎨 Frontend Technology Stack
- **Framework**: React 18+ with TypeScript for type safety and modern development
- **Styling**: Tailwind CSS with shadcn/ui components for rapid UI development
- **State Management**: Zustand for simple, scalable state management
- **Build Tool**: Vite for fast development and hot reload
- **API Communication**: Fetch API with WebSocket for real-time features
- **Testing**: Vitest for unit tests, Playwright for E2E testing
- **Development**: Optimized for AI-powered code generation with test-driven, incremental implementation
- **AI Tools**: Designed for v0, Cursor, Bolt.new with prompt-driven development workflow
- **Current Status**: Foundation phase - Task 2 (responsive layout with sidebar navigation) in progress ⚠️

## System Requirements

### Minimum (CPU Mode)
- **OS**: Windows 10+, macOS 10.15+, Ubuntu 20.04+
- **RAM**: 16GB
- **Storage**: 50GB free space
- **CPU**: 4+ cores recommended

### Recommended (GPU Mode)
- **GPU**: NVIDIA with 8GB+ VRAM
- **RAM**: 32GB
- **Storage**: 100GB free space (SSD recommended)
- **CUDA**: Compatible drivers installed

### Required Software
- Python 3.10+
- Node.js 18+
- Docker & Docker Compose
- Git with LFS support

## Architecture

AURA uses a **microservices architecture** with Docker orchestration:

```
┌─────────────────┐    ┌─────────────────┐
│   Desktop App   │    │   Web Browser   │
│    (PyQt6)      │    │    (React)      │
└─────────┬───────┘    └─────────┬───────┘
          │                      │
          └──────────┬───────────┘
                     │
            ┌────────▼────────┐
            │   Web Server    │
            │   (FastAPI)     │
            └─────────┬───────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
   ┌────▼───┐   ┌────▼───┐   ┌────▼───┐
   │  LLM   │   │Speech  │   │Memory  │
   │Service │   │Service │   │Service │
   └────────┘   └────────┘   └────────┘
        │             │             │
   ┌────▼───┐   ┌────▼───┐   ┌────▼───┐
   │Knowledge│   │Search  │   │Avatar  │
   │Service │   │Service │   │Service │
   └────────┘   └────────┘   └────────┘
```

**Core Services:**
- **LLM Service**: Language model inference (vLLM/Llama.cpp)
- **Speech Service**: ASR/TTS with voice cloning
- **Memory Service**: Vector-based semantic memory
- **Knowledge Service**: Graph database (Neo4j)
- **Search Service**: Web search integration
- **Avatar Service**: Visual representation and lip-sync
- **Health Monitoring Service**: Comprehensive service health monitoring with intelligent recovery strategies and advanced metrics collection system (core infrastructure complete, critical security and test framework improvements in progress)
- **Performance Optimization Service**: Multi-level caching system, connection pooling, query optimization, and performance monitoring (core infrastructure complete, security integration and database migration in progress)
- **Docker MCP Integration**: Container self-awareness and management (Phase 1 complete - core infrastructure, protocol adapter, REST/gRPC APIs, intelligent caching, AURA service integration, security implementation, and comprehensive testing suite operational; Phase 2 monitoring and observability in progress with health check endpoints and structured logging implementation)

> 📚 **Learn more**: [Architecture Documentation](docs/ARCHITECTURE.md)

## Documentation

### Getting Started
- 📖 [Quick Start Guide](docs/QUICK_START.md) - Get AURA running in 30 minutes
- 🔧 [Installation Guide](docs/INSTALLATION.md) - Complete installation instructions
- ✅ [Deployment Validation](docs/DEPLOYMENT_VALIDATION.md) - Comprehensive deployment validation and health checking
- 🔧 [Troubleshooting Guide](docs/TROUBLESHOOTING.md) - Comprehensive troubleshooting with diagnostic tools
- ❓ [FAQ](docs/FAQ.md) - Frequently asked questions

### Development
- ✅ [Development Status](docs/DEVELOPMENT_STATUS.md) - Production-ready system in final documentation phase
- 🏗️ [Architecture Overview](docs/ARCHITECTURE.md) - System design and components
- 🎨 [Frontend Development](docs/FRONTEND_DEVELOPMENT.md) - Modern React development with AI tools
- 🤖 [AI Frontend Development](docs/AI_FRONTEND_DEVELOPMENT.md) - Test-driven development with code generation LLMs (Task 2 in progress) ⚠️
- 🔌 [Plugin Development](docs/PLUGIN_DEVELOPMENT.md) - Create custom extensions
- 📡 [API Reference](docs/API_REFERENCE.md) - Service APIs and endpoints
- 🏥 [Health Monitoring](docs/HEALTH_MONITORING.md) - Service health monitoring and recovery
- 📊 [Health Monitoring Web Interface Status](HEALTH_MONITORING_WEB_INTERFACE_STATUS.md) - Current development status of web dashboard components
- 🛡️ [Graceful Degradation](docs/GRACEFUL_DEGRADATION.md) - System resilience and fallback mechanisms
- 📊 [Metrics Collection](docs/METRICS_COLLECTION.md) - Complete metrics collection system with real-time aggregation, multi-tier storage architecture, statistical analysis, anomaly detection, trend analysis, and comprehensive error handling (fully implemented)
- 📈 [Metrics Collection Status](METRICS_COLLECTION_STATUS.md) - Implementation status and production readiness overview
- 🔄 [Dependency Management](docs/DEPENDENCY_MANAGEMENT.md) - Advanced service dependency management with visualization and adaptive learning (85% complete)
- 📋 [Dependency Manager Enhancements Status](DEPENDENCY_MANAGER_ENHANCEMENTS_STATUS.md) - Current implementation progress and roadmap (Phase 1 complete, Phase 2 85% complete)
- 🐳 [Docker MCP Integration](docs/DOCKER_MCP_INTEGRATION.md) - Container self-awareness and management service (Phase 1 complete with comprehensive testing, AURA service integration, and security implementation; Phase 2 monitoring and observability in progress)
- 📋 [Docker MCP Implementation Status](DOCKER_MCP_IMPLEMENTATION_STATUS.md) - Current development progress and milestones
- ⚡ [Performance Optimization](docs/PERFORMANCE_OPTIMIZATION.md) - Multi-level caching, connection pooling, query optimization, and performance monitoring (core infrastructure complete, integration optimization in progress)

### Advanced
- ⚙️ [Configuration Guide](docs/CONFIGURATION.md) - Customize AURA behavior
- 🧪 [Testing Guide](docs/TESTING.md) - Run and write tests
- 🚀 [Deployment Guide](docs/DEPLOYMENT_GUIDE.md) - Production deployment guide
- 📋 [Release Notes](RELEASE_NOTES.md) - Version 1.0.0-rc1 release information

## Community

### Getting Help
- 💬 **Discord**: [Join our community](https://discord.gg/aura-ai)
- 🐛 **Issues**: [Report bugs](https://github.com/your-org/aura/issues)
- 💡 **Discussions**: [Feature requests & ideas](https://github.com/your-org/aura/discussions)
- 📧 **Email**: support@aura-ai.dev

### Contributing
We welcome contributions! See our [Contributing Guide](CONTRIBUTING.md) for:
- Code contributions
- Documentation improvements
- Plugin development
- Bug reports and feature requests

### Roadmap
Check our [Project Roadmap](https://github.com/your-org/aura/projects) to see:
- Upcoming features
- Current development status
- How to get involved

## License

AURA is released under the [MIT License](LICENSE). This means you can:
- ✅ Use commercially
- ✅ Modify and distribute
- ✅ Use privately
- ✅ Include in proprietary software

## Acknowledgments

AURA builds upon amazing open-source projects:
- [vLLM](https://github.com/vllm-project/vllm) - Fast LLM inference
- [XTTSv2](https://github.com/coqui-ai/TTS) - Voice cloning technology
- [Neo4j](https://neo4j.com/) - Graph database
- [ChromaDB](https://www.trychroma.com/) - Vector database
- [React](https://reactjs.org/) - Web interface
- [PyQt6](https://www.riverbankcomputing.com/software/pyqt/) - Desktop interface

---

<div align="center">

**Made with ❤️ by the AURA community**

[⭐ Star us on GitHub](https://github.com/your-org/aura) • [🐦 Follow on Twitter](https://twitter.com/aura_ai) • [📧 Newsletter](https://aura-ai.dev/newsletter)

</div>
