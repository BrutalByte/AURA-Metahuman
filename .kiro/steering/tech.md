# AURA Technology Stack

## Core Technologies

### Backend Services
- **Python 3.10+**: Primary backend language
- **FastAPI**: Web framework for REST APIs
- **gRPC**: Inter-service communication protocol
- **Docker & Docker Compose**: Containerization and orchestration
- **PyQt6**: Desktop application framework

### AI & ML Stack
- **vLLM**: High-performance LLM inference server
- **Llama.cpp**: Alternative LLM backend for CPU/smaller models
- **Whisper/Distil-Whisper**: Speech recognition (ASR)
- **XTTSv2**: Text-to-speech and voice cloning
- **Sentence Transformers**: Text embeddings for semantic search

### Data Storage
- **Neo4j**: Graph database for knowledge management
- **Milvus**: Vector database for semantic memory
- **ChromaDB**: Alternative vector storage
- **MinIO**: Object storage for models and media

### Frontend
- **React 18**: Web UI framework
- **TypeScript**: Type-safe JavaScript
- **Vite**: Build tool and dev server
- **Zustand**: State management
- **gRPC-Web**: Browser-to-service communication

### Development Tools
- **pytest**: Testing framework with asyncio support
- **Black**: Code formatting
- **Flake8**: Code linting
- **MyPy**: Static type checking
- **Bandit**: Security scanning

## Build System

### Environment Setup
```bash
# Create virtual environment
python -m venv .venv_aura
source .venv_aura/bin/activate  # Linux/macOS
.venv_aura\Scripts\activate.bat  # Windows

# Install dependencies
pip install -r requirements-desktop.txt
```

### Web UI Build
```bash
cd aura_web_ui
npm install
npm run build
cd ..
```

### Docker Services
```bash
# Build all services
docker-compose build

# Start services
docker-compose up -d

# Check status
docker-compose ps
```

### Common Commands

#### Development
- **One-click setup**: `./scripts/one_click_setup.sh` (Linux/macOS) or `scripts\one_click_setup.bat` (Windows)
- **Start AURA**: `./scripts/start_aura.sh` or `python desktop_app.py`
- **Generate gRPC code**: `bash scripts/generate_grpc.sh`

#### Testing
- **Run all tests**: `python scripts/run_tests.py --all`
- **Unit tests**: `python scripts/run_tests.py --unit`
- **Integration tests**: `python scripts/run_tests.py --integration`
- **Quality check**: `python scripts/run_tests.py --quality`

#### Service Management
- **Health check**: `python scripts/health_check.py`
- **View logs**: `docker-compose logs -f [service_name]`
- **Restart service**: `docker-compose restart [service_name]`
- **Stop all**: `docker-compose down`

## Configuration

### Environment Variables
- Configuration primarily through `.env` file (copy from `.env.example`)
- Service-specific YAML configs in `config/` directory
- Docker Compose environment variable injection

### Key Environment Variables
- `AURA_DEVICE`: GPU/CPU selection (cuda/cpu)
- `VLLM_MODEL`: Default LLM model
- `BRAVE_API_KEY`: Web search API key
- `HF_TOKEN`: Hugging Face authentication
- `NEO4J_PASSWORD`: Graph database password

## Platform Support
- **Primary**: Linux (Ubuntu 20.04+)
- **Supported**: Windows 10+, macOS 10.15+
- **GPU**: NVIDIA CUDA support (8GB+ VRAM recommended)
- **CPU**: Fallback mode available for all platforms