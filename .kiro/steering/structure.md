# AURA Project Structure

## Root Directory Organization

```
AURA/
├── services/                 # Microservices (core architecture)
├── aura_web_ui/             # React-based web interface
├── core_modules/            # Shared Python modules
├── config/                  # Service configuration files
├── scripts/                 # Development and deployment scripts
├── protos/                  # gRPC protocol definitions
├── tests/                   # Test suites
├── docs/                    # Documentation
├── models/                  # AI model storage
├── docker-compose.yml       # Service orchestration
└── desktop_app.py          # Desktop application entry point
```

## Services Architecture

Each service follows a consistent structure:
```
services/[service_name]/
├── main.py                  # Service entry point
├── Dockerfile              # Container definition
├── requirements.txt        # Python dependencies
├── README.md               # Service documentation
└── test_[service_name].py  # Service-specific tests
```

### Core Services
- **aura_web_server**: FastAPI gateway and web UI host
- **llm_service**: Language model inference (vLLM/Llama.cpp)
- **speech_service**: ASR/TTS with voice cloning
- **memory_service**: Vector-based semantic memory
- **knowledge_service**: Graph database operations (Neo4j)
- **search_service**: Web search integration
- **avatar_service**: Visual representation and lip-sync
- **auth_service**: Authentication and authorization
- **docker_mcp_integration**: Docker MCP server integration
- **testing_sandbox**: Isolated testing environment

## Core Modules Structure

```
core_modules/
├── error_handler.py         # Centralized error handling
├── graceful_degradation.py # Service resilience
├── system_manager.py       # System-wide coordination
├── service_monitor.py      # Health monitoring
├── health_monitor/         # Health check implementations
├── self_improvement/       # Autonomous improvement
├── service_monitor/        # Service monitoring tools
└── tool_use/              # Tool integration framework
```

## Configuration Management

```
config/
├── llm_config.yaml         # LLM service configuration
├── speech_config.yaml      # Speech service settings
├── memory_config.yaml      # Memory service parameters
├── knowledge_config.yaml   # Knowledge service setup
├── search_config.yaml      # Search service config
├── webserver_config.yaml   # Web server settings
├── avatar_config.yaml      # Avatar service config
└── desktop_config.yaml     # Desktop app settings
```

## Protocol Definitions

```
protos/
├── llm.proto              # LLM service interface
├── speech.proto           # Speech service interface
├── memory.proto           # Memory service interface
├── knowledge.proto        # Knowledge service interface
├── search.proto           # Search service interface
├── avatar.proto           # Avatar service interface
├── auth.proto             # Authentication interface
└── [service]_pb2*.py      # Generated Python code
```

## Web UI Structure

```
aura_web_ui/
├── src/                   # React source code
├── dist/                  # Built static files
├── package.json           # Node.js dependencies
├── tsconfig.json          # TypeScript configuration
├── vite.config.ts         # Build tool configuration
└── index.html             # Entry HTML file
```

## Development Scripts

```
scripts/
├── one_click_setup.sh/.bat    # Complete environment setup
├── start_aura.sh/.bat         # Service startup with health checks
├── run_tests.py               # Comprehensive test runner
├── health_check.py            # System health validation
├── generate_grpc.sh           # gRPC code generation
├── validate_environment.py    # Environment validation
└── system_status.py           # System status reporting
```

## Naming Conventions

### Files and Directories
- **Snake_case**: Python files, directories, and modules
- **kebab-case**: Docker services, configuration files
- **PascalCase**: React components, TypeScript interfaces
- **UPPERCASE**: Environment variables, constants

### Services
- Service names end with `_service` (e.g., `llm_service`)
- Docker container names use hyphens (e.g., `aura-llm-service`)
- gRPC service definitions use PascalCase (e.g., `LLMService`)

### Code Organization
- **main.py**: Service entry points
- **test_*.py**: Test files matching module names
- **config.py**: Service-specific configuration
- **README.md**: Documentation for each service/module

## Data Storage Patterns

### Persistent Data
- **Neo4j**: Graph data in named Docker volumes
- **Milvus**: Vector embeddings in named volumes
- **Models**: Local filesystem under `models/` directory
- **Logs**: Service logs in `logs/` directory

### Temporary Data
- **Cache**: Service-specific `.cache/` directories
- **Build artifacts**: `dist/`, `__pycache__/`, `.pytest_cache/`
- **Docker volumes**: Ephemeral data in container tmpfs

## Environment Management

### Virtual Environments
- **Python**: `.venv_aura/` for desktop dependencies
- **Node.js**: `node_modules/` for web UI dependencies
- **Docker**: Isolated container environments per service

### Configuration Hierarchy
1. Environment variables (highest priority)
2. `.env` file settings
3. YAML configuration files
4. Service defaults (lowest priority)

## Testing Structure

```
tests/
├── conftest.py            # Pytest configuration
├── test_*.py              # Unit tests
└── integration/           # Integration test suites
```

### Test Categories
- **Unit tests**: Fast, isolated component tests
- **Integration tests**: Service interaction tests
- **Smoke tests**: Basic functionality validation
- **Performance tests**: Benchmark and load tests