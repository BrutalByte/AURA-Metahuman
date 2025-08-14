@echo off
REM AURA One-Click Setup Script for Windows
REM This script automates the entire AURA setup process on Windows

setlocal enabledelayedexpansion

REM Colors (limited support in Windows CMD)
set "INFO=[INFO]"
set "SUCCESS=[SUCCESS]"
set "WARNING=[WARNING]"
set "ERROR=[ERROR]"

echo ==================================================
echo          AURA One-Click Setup Script
echo ==================================================
echo.

REM Check if we're in the right directory
if not exist docker-compose.yml (
    echo %ERROR% docker-compose.yml not found. Please run this script from the AURA root directory.
    pause
    exit /b 1
)

echo %INFO% Starting AURA setup process...

REM Check prerequisites
echo %INFO% Checking prerequisites...

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo %ERROR% Python not found. Please install Python 3.10+ and add it to PATH.
    pause
    exit /b 1
) else (
    echo %SUCCESS% Python found
)

REM Check Node.js
node --version >nul 2>&1
if errorlevel 1 (
    echo %ERROR% Node.js not found. Please install Node.js 18+ and add it to PATH.
    pause
    exit /b 1
) else (
    echo %SUCCESS% Node.js found
)

REM Check Docker
docker --version >nul 2>&1
if errorlevel 1 (
    echo %ERROR% Docker not found. Please install Docker Desktop and ensure it's running.
    pause
    exit /b 1
) else (
    echo %SUCCESS% Docker found
)

REM Check Docker Compose
docker-compose --version >nul 2>&1
if errorlevel 1 (
    docker compose version >nul 2>&1
    if errorlevel 1 (
        echo %ERROR% Docker Compose not found.
        pause
        exit /b 1
    ) else (
        echo %SUCCESS% Docker Compose found
        set "COMPOSE_CMD=docker compose"
    )
) else (
    echo %SUCCESS% Docker Compose found
    set "COMPOSE_CMD=docker-compose"
)

echo %SUCCESS% All prerequisites met!

REM Setup environment file
echo %INFO% Setting up environment configuration...

if not exist .env (
    if exist .env.example (
        copy .env.example .env >nul
        echo %SUCCESS% Created .env from .env.example
    ) else (
        REM Create basic .env file
        (
            echo # Required API Keys - PLEASE UPDATE THESE!
            echo BRAVE_API_KEY=YOUR_BRAVE_API_KEY_HERE
            echo NEO4J_PASSWORD=aura_secure_password_%RANDOM%
            echo HF_TOKEN=YOUR_HUGGINGFACE_TOKEN_HERE
            echo.
            echo # Model Configuration
            echo VLLM_MODEL=mistralai/Mistral-7B-Instruct-v0.1
            echo ASR_MODEL_ID=distil-whisper/distil-large-v2
            echo.
            echo # Device Configuration
            echo AURA_DEVICE=cuda
            echo.
            echo # Logging
            echo LOG_LEVEL=INFO
            echo.
            echo # Service Ports
            echo LLM_SERVICE_PORT=8080
            echo SPEECH_SERVICE_GRPC_PORT=50051
            echo SPEECH_SERVICE_HTTP_PORT=50052
            echo MEMORY_SERVICE_EXT_PORT=8001
            echo KNOWLEDGE_SERVICE_PORT=8092
            echo SEARCH_SERVICE_PORT=8091
            echo AVATAR_SERVICE_PORT=8095
            echo AURA_WEB_SERVER_PORT=8090
        ) > .env
        echo %SUCCESS% Created basic .env file
    )
    
    echo %WARNING% IMPORTANT: Please edit .env file and add your API keys:
    echo %WARNING%   - BRAVE_API_KEY: Get from https://api.search.brave.com/
    echo %WARNING%   - HF_TOKEN: Get from https://huggingface.co/settings/tokens
    echo.
    set /p "continue=Press Enter after updating .env file, or 'c' to continue with demo keys: "
    if /i not "!continue!"=="c" (
        echo %INFO% Please update .env and run the script again
        pause
        exit /b 0
    )
) else (
    echo %SUCCESS% .env file already exists
)

REM Setup Python environment
echo %INFO% Setting up Python virtual environment...

if not exist .venv_aura (
    python -m venv .venv_aura
    echo %SUCCESS% Created virtual environment
) else (
    echo %INFO% Virtual environment already exists
)

REM Activate virtual environment
call .venv_aura\Scripts\activate.bat

REM Upgrade pip
python -m pip install --upgrade pip

REM Install requirements
if exist requirements-desktop.txt (
    echo %INFO% Installing Python dependencies...
    pip install -r requirements-desktop.txt
    echo %SUCCESS% Python dependencies installed
) else (
    echo %ERROR% requirements-desktop.txt not found
    pause
    exit /b 1
)

REM Install gRPC tools
echo %INFO% Installing gRPC tools...
pip install grpcio-tools
echo %SUCCESS% gRPC tools installed

REM Generate gRPC code
echo %INFO% Generating gRPC code...

if exist scripts\generate_grpc.sh (
    REM Try to run bash script if available (Git Bash, WSL)
    bash scripts/generate_grpc.sh 2>nul
    if errorlevel 1 (
        echo %WARNING% Bash script failed, attempting manual generation...
        goto manual_grpc
    ) else (
        echo %SUCCESS% gRPC code generated
        goto grpc_done
    )
) else (
    echo %WARNING% gRPC generation script not found, attempting manual generation...
)

:manual_grpc
REM Manual gRPC generation
if not exist services\speech_service\grpc_generated mkdir services\speech_service\grpc_generated
if not exist services\llm_service\grpc_generated mkdir services\llm_service\grpc_generated

if exist protos\speech.proto (
    python -m grpc_tools.protoc --proto_path=protos --python_out=services\speech_service\grpc_generated --grpc_python_out=services\speech_service\grpc_generated protos\speech.proto
)

echo %SUCCESS% Manual gRPC generation completed

:grpc_done

REM Setup Node.js and build UI
echo %INFO% Setting up web UI...

if exist aura_web_ui (
    cd aura_web_ui
    
    echo %INFO% Installing Node.js dependencies...
    npm install
    echo %SUCCESS% Node.js dependencies installed
    
    echo %INFO% Building web UI...
    npm run build
    echo %SUCCESS% Web UI built successfully
    
    cd ..
) else (
    echo %WARNING% aura_web_ui directory not found, skipping UI build
)

REM Build Docker services
echo %INFO% Building Docker services...

REM Check if Docker is running
docker info >nul 2>&1
if errorlevel 1 (
    echo %ERROR% Docker is not running. Please start Docker Desktop and try again.
    pause
    exit /b 1
)

REM Build testing sandbox first (if it exists)
if exist services\testing_sandbox (
    echo %INFO% Building testing sandbox...
    docker build -t aura-testing-sandbox:latest ./services/testing_sandbox
    echo %SUCCESS% Testing sandbox built
)

REM Build all services
echo %INFO% Building all services (this may take 10-15 minutes)...
%COMPOSE_CMD% build
echo %SUCCESS% All Docker services built

REM Start services
echo %INFO% Starting backend services...
%COMPOSE_CMD% up -d
echo %SUCCESS% Services started

echo %INFO% Waiting for services to initialize (this may take 2-3 minutes)...

REM Wait for services to be ready
set /a attempt=0
set /a max_attempts=60

:wait_loop
if !attempt! geq !max_attempts! goto wait_done

REM Check if web server is responding
curl -s http://localhost:8090/health >nul 2>&1
if not errorlevel 1 (
    echo %SUCCESS% Services are ready!
    goto wait_done
)

timeout /t 5 /nobreak >nul
set /a attempt+=1
echo|set /p="."
goto wait_loop

:wait_done
if !attempt! geq !max_attempts! (
    echo %WARNING% Services may still be starting. Check with: %COMPOSE_CMD% ps
)

REM Validate installation
echo %INFO% Validating installation...

if exist scripts\validate_environment.py (
    python scripts\validate_environment.py
) else (
    echo %INFO% Running basic validation...
    %COMPOSE_CMD% ps
)

echo.
echo ==================================================
echo %SUCCESS% AURA setup completed successfully!
echo ==================================================
echo.
echo %INFO% Next steps:
echo   1. Activate Python environment: .venv_aura\Scripts\activate.bat
echo   2. Start desktop app: python desktop_app.py
echo   3. Or access web interface: http://localhost:8090
echo   4. Check service status: %COMPOSE_CMD% ps
echo.
echo %INFO% For troubleshooting, see: docs\TROUBLESHOOTING.md
echo %INFO% For usage guide, see: docs\QUICK_START.md
echo.

pause