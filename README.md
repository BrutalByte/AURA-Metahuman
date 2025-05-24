# Project overview, setup instructions, and documentation entry point.

# AURA - Advanced Unified Responsive Assistant

AURA (Advanced Unified Responsive Assistant) is a sophisticated, modular desktop assistant featuring:
- Voice Interaction (ASR/TTS) with Voice Cloning & Modification (XTTSv2 Backend)
- Local LLM Integration (via vLLM/Llama.cpp Wrapper Service) with Adaptive Context Management (Summarization, Selective RAG) and Tool Use (Function Calling)
- Knowledge Graph Backend (Neo4j + APOC) with Schema Enforcement and UI Visualization/Querying
- Web Search Integration (Brave Search API)
- Plugin System for Extensibility (with Tool Calling)
- Autonomous Self-Improvement Capabilities (Planning, Research, Coding, Testing w/ Sandbox, Deployment) including Reflection (Log/Goal/Feedback based) and Replanning (with failure context).
- Service Development System (Generates Boilerplate & Builds Images for New Services)
- Dual Access: Native Desktop App (PyQt + WebEngine) & Web Browser (via Web Server)
- Adaptive Features (Playback Buffering, Backend Selection)
- Management UI (Profiles, Models, Voices, Plugins, Goals, Service Status)
- Basic Theming (Light/Dark/System)

## Architecture Overview

AURA employs a modular, microservice-based architecture orchestrated primarily via Docker Compose (for local development) or potentially Kubernetes (for scalable deployments).

-   **Desktop Application (`aura_desktop`):** Native frontend (PyQt6 + QWebEngineView), UI host, system tray, native audio I/O, service interaction client, runs core Python logic (Orchestrator, PluginManager, ProfileManager, Agents, Tool Executor).
-   **Web UI (`aura_web_ui`):** Single-page application (React, TypeScript, Vite, Zustand, Tailwind) providing visual elements for Desktop or Browser.
-   **Web Server (`aura_web_server`):** FastAPI service serving static UI, acting as API Gateway/Proxy for browser clients, managing WebSockets.
-   **Backend Services (`services/*`):** Containerized services:
    -   `llm_service`: Wraps vLLM/Llama.cpp, handles MCP, Tool Use endpoint, hardware adaptation.
    -   `speech_service`: ASR (VAD+Transformers), TTS (XTTSv2), Cloning, Modification (gRPC + REST).
    -   `memory_service`: Vector memory (ChromaDB).
    *   `search_service`: Web search (Brave API).
    *   `knowledge_service`: Graph database interaction (Neo4j + APOC) with schema.
    *   `avatar_service`: Viseme generation (Phonemizer+Heuristic) via WebSocket.
    *   `neo4j`: Neo4j database instance.
    *   `testing_sandbox`: Base Docker image used by TestingAgent.
-   **Core Modules (`core_modules/*`):** Shared Python logic: Plugin System, Self-Improvement, Service Development, Tool Use Library.
-   **Docker Compose (`docker-compose.yml`):** Orchestrates backend services.
-   **Configuration (`config/`, `.env`):** Manages settings and secrets.
-   **Data (`data/`):** Persistent storage (KG, Vectors, Goals, Profiles, Cache, Feedback Log).
-   **Plugins (`plugins/`):** Dynamically loaded extensions.
-   **Tests (`tests/`):** Automated tests (pytest).
-   **Docs (`docs/`):** Detailed documentation placeholders.

*(Consider adding the Mermaid diagram image/code here)*

## Setup (Local Development)

**Prerequisites:**
- Git LFS
- Python 3.10+ (`python`, `pip`)
- Node.js (Latest LTS recommended) with `npm` or `yarn`
- Docker & Docker Compose
- **GPU Users:** NVIDIA Drivers, CUDA Toolkit (e.g., 12.1), `nvidia-container-toolkit`.
- **System Build Tools:** `build-essential`, `python3-dev`, `cargo` (for Rust/tiktoken), `espeak-ng`, `ffmpeg`, `libsndfile1`, `libsamplerate0`, `rubberband-cli` (install via `apt-get` or platform equivalent).
- `nmap` command-line tool (for DiscoveryAgent).

**Steps:**

1.  **Clone Repository:** `git clone <your-repo-url> aura` (Or manually create structure based on blueprint)
2.  **Configure Secrets (`aura/.env`):** Create this file manually in the `aura/` root:
    ```env
    # Required
    BRAVE_API_KEY=YOUR_BRAVE_API_KEY_HERE
    NEO4J_PASSWORD=your_strong_neo4j_password # IMPORTANT: Change this!

    # Optional (Defaults provided)
    # AURA_DOCKER_REGISTRY=your-registry.example.com/your-user
    # AURA_IMAGE_PREFIX=aura-
    # AURA_LLM_BACKEND_PREFERENCE=vllm # Or llama_cpp
    # LLAMA_CPP_MODEL_PATH=/models/your_model.gguf # If using llama_cpp
    # VLLM_MODEL=mistralai/Mistral-7B-Instruct-v0.1 # Default LLM if not set above
    # AURA_AVAILABLE_LLM_MODELS=mistralai/Mistral-7B-Instruct-v0.1 # Comma-separated list for UI
    # ASR_MODEL_ID=distil-whisper/distil-large-v2 # Default ASR
    # AURA_LOCAL_REPO_PATH=/mnt/aura_repo # For offline provisioning
    # AURA_SSH_KEY_PATH=~/.ssh/id_rsa
    # AURA_SSH_USER=$(whoami)
    # AURA_SSH_PASSWORD=your_ssh_password # Use keys instead!
    # LOG_LEVEL=INFO # Or DEBUG
    # AURA_DEVICE=cuda # Or cpu
    # Add service port overrides if needed, e.g.:
    # LLM_SERVICE_PORT=8080
    # SPEECH_SERVICE_GRPC_PORT=50051
    # SPEECH_SERVICE_HTTP_PORT=50052
    # MEMORY_SERVICE_EXT_PORT=8001 # External port mapped to memory service
    # KNOWLEDGE_SERVICE_PORT=8092
    # SEARCH_SERVICE_PORT=8091
    # AVATAR_SERVICE_PORT=8095
    # AURA_WEB_SERVER_PORT=8090
    ```
    *Add `.env` to your global gitignore if not already done.*
3.  **Install Desktop App & Dev Dependencies:**
    ```bash
    cd aura
    # Optional: Create & activate venv: python -m venv venv && source venv/bin/activate
    pip install -r aura_desktop/requirements.txt
    # Install tools needed by agents/core modules running in this process
    pip install PyYAML docker
    # Install test dependencies
    pip install pytest pytest-asyncio pytest-mock httpx respx pytest-cov
    ```
4.  **Install gRPC Build Tools:** `pip install grpcio-tools`
5.  **Generate gRPC Code:** `bash scripts/generate_grpc.sh` (Use Git Bash or WSL on Windows)
6.  **Manual UI Population:** Copy TypeScript code from original source (e.g., chat history) into `aura/aura_web_ui/src/` files.
7.  **Install & Build Web UI:** `cd aura_web_ui && npm install && npm run build && cd ..`
8.  **Setup Neo4j & APOC:** Ensure Neo4j will run with APOC enabled (see `docker-compose.yml` comments or Neo4j Desktop plugin install).
9.  **Build Sandbox & Service Images:**
    ```bash
    cd aura
    docker build -t aura-testing-sandbox:latest ./services/testing_sandbox
    docker-compose build # Builds all services
    ```
    *(This will take significant time on first run).*
10. **Run Backend Services:**
    ```bash
    docker-compose up -d
    ```
    *Monitor logs (`docker-compose logs -f`) for startup completion and errors.*
11. **Run Desktop App:**
    ```bash
    # Activate venv if used
    python aura_desktop/main.py
    ```

## Configuration

See `docs/configuration.md` (once populated) for details on environment variables and `config/*.yaml` files. Key variables are set in `.env`.

## Usage

- Interact via text or voice.
- Use sidebar panels (in Advanced UI mode) for management (Profiles, Models, Voices, Plugins, Goals, Status).
- Trigger self-improvement via Goals panel.
- Explore knowledge graph via KG panel.

## Developing Plugins

See `docs/plugin_development.md` (once populated). Create a directory in `plugins/`, implement `AuraPlugin` in `__init__.py`. Use `get_command_schema()` with Pydantic models for arguments. Dependencies for manually developed plugins must be installed in the `aura_desktop` environment.

## Self-Improvement System

See `docs/self_improvement.md` (once populated). Driven by goals (user or reflection), uses Plan->Code->Test->Deploy cycle. Employs agents, tool use, sandbox testing (dynamic deps, security hardening), failure analysis, and replanning (with failure context).

## Debugging

- Check terminal output for `aura_desktop/main.py`.
- Use `docker-compose logs -f <service_name>` (e.g., `llm_service`, `speech_service`).
- Enable Qt WebEngine remote debugging by setting environment variable `QTWEBENGINE_REMOTE_DEBUGGING=9223` *before* running `aura_desktop/main.py`, then open `http://localhost:9223` in a Chromium-based browser.
- Access Neo4j Browser UI at `http://localhost:7474` (user `neo4j`, password from `.env`).

## Known Limitations

*(Updated)*
- Browser mode functionality (Profile/Goal/Plugin management API calls, Web Audio robustness) needs completion/testing.
- Voice cloning/modification from Desktop UI needs bridge implementation.
- Avatar lip-sync timing uses heuristics; requires precise TTS timing integration or V2F model for full realism. Blendshape mapping requires manual configuration per VRM model.
- Autonomous Testing Sandbox security needs ongoing refinement (seccomp tuning, dependency vulnerability checks). Test generation quality depends heavily on LLM.
- Orchestrator replanning effectiveness depends on LLM's ability to utilize failure context. Advanced error handling/prioritization needed.
- Service Development only generates/builds boilerplate/image; deployment requires manual compose merge/run.
- Knowledge Graph schema/ontology is basic; complex reasoning/validation needed.
- Reflection data sources primarily rely on logs; need integration of metrics/feedback DB.
- Comprehensive automated test coverage is minimal.
- Authentication/Authorization not implemented.

## Future Work

*(Updated based on remaining checklist items)*
- Service Deployment Automation (Compose/K8s API integration)
- Advanced KG Reasoning & Ontology
- Precise Avatar Timing / Voice2Face
- Advanced MCP Strategies
- Deeper Sandbox Security / Dependency Analysis
- Richer Reflection Data Sources (Metrics, Feedback DB)
- Full UI Polish & Theming Application
- Comprehensive Test Suite & CI/CD
- Security Audit & Hardening
- Performance Optimization & Monitoring
- Packaging & Distribution (Installer, Helm)
- Multimodal Vision Support
- Authentication/Authorization