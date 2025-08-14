@echo off
REM AURA Enhanced Setup Script for Windows
REM Provides comprehensive setup with progress reporting and error handling

setlocal enabledelayedexpansion

REM Configuration
set "SCRIPT_DIR=%~dp0"
set "PROJECT_ROOT=%SCRIPT_DIR%.."
set "PYTHON_MIN_VERSION=3.10"
set "NODE_MIN_VERSION=18"
set "LOG_FILE=%PROJECT_ROOT%\setup.log"

REM Initialize log file
echo AURA Enhanced Setup - %date% %time% > "%LOG_FILE%"

REM Functions (using labels)
goto :main

:log_info
echo [INFO] %~1
echo [INFO] %~1 >> "%LOG_FILE%"
goto :eof

:log_success
echo [SUCCESS] %~1
echo [SUCCESS] %~1 >> "%LOG_FILE%"
goto :eof

:log_warning
echo [WARNING] %~1
echo [WARNING] %~1 >> "%LOG_FILE%"
goto :eof

:log_error
echo [ERROR] %~1
echo [ERROR] %~1 >> "%LOG_FILE%"
goto :eof

:check_command
where "%~1" >nul 2>&1
if %errorlevel% equ 0 (
    exit /b 0
) else (
    exit /b 1
)

:check_python_version
call :check_command python
if %errorlevel% neq 0 (
    call :log_error "Python not found"
    exit /b 1
)

REM Check Python version
for /f "tokens=*" %%i in ('python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"') do set "PYTHON_VERSION=%%i"

python -c "import sys; exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if %errorlevel% equ 0 (
    call :log_success "Python %PYTHON_VERSION% found (>= %PYTHON_MIN_VERSION% required)"
    exit /b 0
) else (
    call :log_error "Python %PYTHON_VERSION% found, but %PYTHON_MIN_VERSION%+ required"
    exit /b 1
)

:check_node_version
call :check_command node
if %errorlevel% neq 0 (
    call :log_error "Node.js not found"
    exit /b 1
)

for /f "tokens=*" %%i in ('node --version') do set "NODE_VERSION=%%i"
set "NODE_VERSION=%NODE_VERSION:v=%"

REM Extract major version
for /f "tokens=1 delims=." %%i in ("%NODE_VERSION%") do set "NODE_MAJOR=%%i"

if %NODE_MAJOR% geq %NODE_MIN_VERSION% (
    call :log_success "Node.js %NODE_VERSION% found (>= %NODE_MIN_VERSION% required)"
    exit /b 0
) else (
    call :log_warning "Node.js %NODE_VERSION% found, but %NODE_MIN_VERSION%+ recommended"
    exit /b 0
)

:check_docker
call :check_command docker
if %errorlevel% neq 0 (
    call :log_error "Docker not found. Please install Docker Desktop."
    exit /b 1
)

docker info >nul 2>&1
if %errorlevel% equ 0 (
    for /f "tokens=*" %%i in ('docker --version') do set "DOCKER_VERSION=%%i"
    call :log_success "Docker found and running: !DOCKER_VERSION!"
    exit /b 0
) else (
    call :log_error "Docker found but not running. Please start Docker Desktop."
    exit /b 1
)

:check_docker_compose
call :check_command docker-compose
if %errorlevel% equ 0 (
    for /f "tokens=*" %%i in ('docker-compose --version') do set "COMPOSE_VERSION=%%i"
    call :log_success "Docker Compose found: !COMPOSE_VERSION!"
    exit /b 0
) else (
    docker compose version >nul 2>&1
    if %errorlevel% equ 0 (
        for /f "tokens=*" %%i in ('docker compose version') do set "COMPOSE_VERSION=%%i"
        call :log_success "Docker Compose (plugin) found: !COMPOSE_VERSION!"
        exit /b 0
    ) else (
        call :log_error "Docker Compose not found"
        exit /b 1
    )
)

:setup_python_env
call :log_info "Setting up Python virtual environment..."

set "VENV_PATH=%PROJECT_ROOT%\.venv_aura"

if exist "%VENV_PATH%" (
    call :log_info "Virtual environment already exists"
) else (
    python -m venv "%VENV_PATH%"
    if %errorlevel% equ 0 (
        call :log_success "Virtual environment created at %VENV_PATH%"
    ) else (
        call :log_error "Failed to create virtual environment"
        exit /b 1
    )
)

REM Activate virtual environment
call "%VENV_PATH%\Scripts\activate.bat"

REM Upgrade pip
call :log_info "Upgrading pip..."
pip install --upgrade pip

REM Install requirements
if exist "%PROJECT_ROOT%\requirements-desktop.txt" (
    call :log_info "Installing Python dependencies..."
    pip install -r "%PROJECT_ROOT%\requirements-desktop.txt"
    if %errorlevel% equ 0 (
        call :log_success "Python dependencies installed"
    ) else (
        call :log_error "Failed to install Python dependencies"
        exit /b 1
    )
) else (
    call :log_warning "requirements-desktop.txt not found"
)

exit /b 0

:setup_node_env
call :log_info "Setting up Node.js environment..."

set "WEB_UI_PATH=%PROJECT_ROOT%\aura_web_ui"

if not exist "%WEB_UI_PATH%" (
    call :log_error "aura_web_ui directory not found"
    exit /b 1
)

cd /d "%WEB_UI_PATH%"

if exist "package.json" (
    call :log_info "Installing Node.js dependencies..."
    npm install
    if %errorlevel% equ 0 (
        call :log_success "Node.js dependencies installed"
    ) else (
        call :log_error "Failed to install Node.js dependencies"
        exit /b 1
    )
    
    call :log_info "Building web UI..."
    npm run build
    if %errorlevel% equ 0 (
        call :log_success "Web UI built successfully"
    ) else (
        call :log_error "Failed to build web UI"
        exit /b 1
    )
) else (
    call :log_error "package.json not found in aura_web_ui"
    exit /b 1
)

cd /d "%PROJECT_ROOT%"
exit /b 0

:setup_configuration
call :log_info "Setting up configuration..."

REM Create config directory
if not exist "%PROJECT_ROOT%\config" mkdir "%PROJECT_ROOT%\config"

REM Create .env file if it doesn't exist
if not exist "%PROJECT_ROOT%\.env" (
    if exist "%PROJECT_ROOT%\.env.example" (
        copy "%PROJECT_ROOT%\.env.example" "%PROJECT_ROOT%\.env" >nul
        call :log_success "Created .env file from .env.example"
        call :log_warning "Please edit .env file with your configuration"
    ) else (
        REM Create basic .env file
        (
            echo # AURA Configuration Environment Variables
            echo # Edit these values according to your setup
            echo.
            echo # Required: Neo4j Database Password
            echo NEO4J_PASSWORD=aura_secure_password
            echo.
            echo # Optional: API Keys for enhanced functionality
            echo # BRAVE_API_KEY=your_brave_search_api_key_here
            echo # HF_TOKEN=your_huggingface_token_here
            echo.
            echo # Optional: GPU Configuration
            echo AURA_DEVICE=cpu
            echo # AURA_DEVICE=cuda
            echo.
            echo # Optional: Model Configuration
            echo VLLM_MODEL=microsoft/DialoGPT-medium
            echo LOG_LEVEL=INFO
        ) > "%PROJECT_ROOT%\.env"
        call :log_success "Created basic .env file"
        call :log_warning "Please edit .env file with your API keys and configuration"
    )
) else (
    call :log_info ".env file already exists"
)

REM Create data directories
if not exist "%PROJECT_ROOT%\data\memory" mkdir "%PROJECT_ROOT%\data\memory"
if not exist "%PROJECT_ROOT%\data\knowledge" mkdir "%PROJECT_ROOT%\data\knowledge"
if not exist "%PROJECT_ROOT%\logs" mkdir "%PROJECT_ROOT%\logs"
if not exist "%PROJECT_ROOT%\models" mkdir "%PROJECT_ROOT%\models"

call :log_success "Configuration and data directories set up"
exit /b 0

:validate_docker_setup
call :log_info "Validating Docker setup..."

REM Check for Docker Compose file
set "COMPOSE_FILE="
for %%f in (docker-compose.yml docker-compose.yaml compose.yml) do (
    if exist "%PROJECT_ROOT%\%%f" (
        set "COMPOSE_FILE=%%f"
        goto :found_compose
    )
)

:found_compose
if "%COMPOSE_FILE%"=="" (
    call :log_error "Docker Compose file not found"
    exit /b 1
)

call :log_info "Found Docker Compose file: %COMPOSE_FILE%"

REM Validate Docker Compose file
cd /d "%PROJECT_ROOT%"
docker-compose -f "%COMPOSE_FILE%" config >nul 2>&1
if %errorlevel% equ 0 (
    call :log_success "Docker Compose file is valid"
) else (
    call :log_warning "Docker Compose file validation failed - continuing anyway"
)

exit /b 0

:build_docker_images
call :log_info "Building Docker images..."

cd /d "%PROJECT_ROOT%"

docker-compose build
if %errorlevel% equ 0 (
    call :log_success "Docker images built successfully"
    exit /b 0
) else (
    call :log_error "Failed to build Docker images"
    exit /b 1
)

:run_validation_tests
call :log_info "Running validation tests..."

REM Run configuration validation if available
set "VALIDATION_SCRIPT=%PROJECT_ROOT%\scripts\validate_configuration.py"
if exist "%VALIDATION_SCRIPT%" (
    set "VENV_PYTHON=%PROJECT_ROOT%\.venv_aura\Scripts\python.exe"
    if exist "!VENV_PYTHON!" (
        "!VENV_PYTHON!" "%VALIDATION_SCRIPT%" --environment-only >nul 2>&1
        if %errorlevel% equ 0 (
            call :log_success "Configuration validation passed"
        ) else (
            call :log_warning "Configuration validation failed - check your setup"
        )
    )
)

exit /b 0

:start_services
call :log_info "Starting AURA services..."

cd /d "%PROJECT_ROOT%"

docker-compose up -d
if %errorlevel% equ 0 (
    call :log_success "Services started successfully"
    
    call :log_info "Waiting for services to be ready..."
    timeout /t 10 /nobreak >nul
    
    call :log_info "Services status:"
    docker-compose ps
    
    exit /b 0
) else (
    call :log_error "Failed to start services"
    exit /b 1
)

:print_next_steps
echo.
echo 🎉 AURA Setup Complete!
echo.
echo Next steps:
echo 1. Edit .env file with your API keys and configuration
echo 2. Access AURA web interface at: http://localhost:8090
echo 3. Check service health at: http://localhost:8097/api/v1/health/status
echo 4. View logs with: docker-compose logs -f
echo 5. Stop services with: docker-compose down
echo.
echo For help and documentation, visit: https://github.com/your-org/aura
echo.
goto :eof

:main
echo 🚀 Starting AURA Enhanced Setup
echo Platform: Windows %OS%
echo Project root: %PROJECT_ROOT%
echo Log file: %LOG_FILE%
echo.

REM Check system requirements
call :log_info "Checking system requirements..."

call :check_python_version
if %errorlevel% neq 0 (
    call :log_error "Python version check failed"
    pause
    exit /b 1
)

call :check_node_version
if %errorlevel% neq 0 (
    call :log_error "Node.js version check failed"
    pause
    exit /b 1
)

call :check_docker
if %errorlevel% neq 0 (
    call :log_error "Docker check failed"
    pause
    exit /b 1
)

call :check_docker_compose
if %errorlevel% neq 0 (
    call :log_error "Docker Compose check failed"
    pause
    exit /b 1
)

call :log_success "System requirements check passed"
echo.

REM Setup steps
call :setup_python_env
if %errorlevel% neq 0 (
    call :log_error "Python environment setup failed"
    pause
    exit /b 1
)
echo.

call :setup_node_env
if %errorlevel% neq 0 (
    call :log_error "Node.js environment setup failed"
    pause
    exit /b 1
)
echo.

call :setup_configuration
if %errorlevel% neq 0 (
    call :log_error "Configuration setup failed"
    pause
    exit /b 1
)
echo.

call :validate_docker_setup
if %errorlevel% neq 0 (
    call :log_error "Docker validation failed"
    pause
    exit /b 1
)
echo.

call :build_docker_images
if %errorlevel% neq 0 (
    call :log_error "Docker image build failed"
    pause
    exit /b 1
)
echo.

call :run_validation_tests
echo.

REM Ask user if they want to start services
set /p "START_SERVICES=Start AURA services now? (y/N): "
if /i "%START_SERVICES%"=="y" (
    call :start_services
    if %errorlevel% neq 0 (
        call :log_error "Service startup failed"
        pause
        exit /b 1
    )
) else (
    call :log_info "Skipping service startup. Run 'docker-compose up -d' when ready."
)

call :print_next_steps

call :log_success "Setup completed successfully!"
pause
exit /b 0