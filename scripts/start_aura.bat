@echo off
REM AURA Startup Script for Windows
REM Comprehensive startup with health checks and monitoring

setlocal enabledelayedexpansion

REM Colors (limited support in Windows CMD)
set "INFO=[INFO]"
set "SUCCESS=[SUCCESS]"
set "WARNING=[WARNING]"
set "ERROR=[ERROR]"

REM Configuration
set "STARTUP_TIMEOUT=300"
set "HEALTH_CHECK_INTERVAL=5"
set "DESKTOP_APP_DELAY=10"
set "COMPOSE_CMD="

echo ==================================================
echo              AURA Startup Script
echo ==================================================
echo.

REM Parse command line arguments
set "SKIP_DESKTOP=false"
set "BACKGROUND_MODE=false"

:parse_args
if "%~1"=="" goto args_done
if "%~1"=="--no-desktop" (
    set "SKIP_DESKTOP=true"
    shift
    goto parse_args
)
if "%~1"=="--background" (
    set "BACKGROUND_MODE=true"
    set "SKIP_DESKTOP=true"
    shift
    goto parse_args
)
if "%~1"=="--help" goto show_help
if "%~1"=="-h" goto show_help
echo %ERROR% Unknown option: %~1
exit /b 1

:show_help
echo Usage: %0 [OPTIONS]
echo Options:
echo   --no-desktop    Skip desktop application startup
echo   --background    Run in background mode (no desktop app)
echo   --help, -h      Show this help message
exit /b 0

:args_done

REM Detect Docker Compose command
echo %INFO% Detecting Docker Compose command...
docker-compose --version >nul 2>&1
if not errorlevel 1 (
    set "COMPOSE_CMD=docker-compose"
    echo %SUCCESS% Using docker-compose
) else (
    docker compose version >nul 2>&1
    if not errorlevel 1 (
        set "COMPOSE_CMD=docker compose"
        echo %SUCCESS% Using docker compose
    ) else (
        echo %ERROR% Docker Compose not found
        pause
        exit /b 1
    )
)

REM Check prerequisites
echo %INFO% Checking prerequisites...

REM Check if we're in the right directory
if not exist docker-compose.yml (
    echo %ERROR% docker-compose.yml not found. Please run this script from the AURA root directory.
    pause
    exit /b 1
)

REM Check if .env exists
if not exist .env (
    echo %ERROR% .env file not found. Please copy .env.example to .env and configure it.
    pause
    exit /b 1
)

REM Check if Docker is running
docker info >nul 2>&1
if errorlevel 1 (
    echo %ERROR% Docker is not running. Please start Docker Desktop and try again.
    pause
    exit /b 1
)

REM Check if virtual environment exists
if not exist .venv_aura (
    echo %WARNING% Python virtual environment not found. Creating it now...
    python -m venv .venv_aura
    call .venv_aura\Scripts\activate.bat
    pip install -r requirements-desktop.txt
)

echo %SUCCESS% Prerequisites check passed

REM Start Docker services
echo %INFO% Starting Docker services...

echo %INFO% Pulling latest images...
%COMPOSE_CMD% pull --quiet 2>nul || echo %WARNING% Failed to pull some images

echo %INFO% Starting all services...
%COMPOSE_CMD% up -d
if errorlevel 1 (
    echo %ERROR% Failed to start Docker services
    pause
    exit /b 1
)

echo %SUCCESS% Docker services started

REM Wait for services to be healthy
echo %INFO% Waiting for services to become healthy...

set /a "start_time=%time:~0,2%*3600 + %time:~3,2%*60 + %time:~6,2%"
set /a "healthy_services=0"
set /a "total_services=7"

:wait_loop
set /a "current_time=%time:~0,2%*3600 + %time:~3,2%*60 + %time:~6,2%"
set /a "elapsed=current_time - start_time"

if !elapsed! gtr %STARTUP_TIMEOUT% (
    echo %ERROR% Timeout waiting for services to start
    echo %INFO% Check service logs with: %COMPOSE_CMD% logs -f
    pause
    exit /b 1
)

set /a "healthy_services=0"

REM Check each service
curl -s http://localhost:8090/health >nul 2>&1
if not errorlevel 1 set /a "healthy_services+=1"

curl -s http://localhost:8080/health >nul 2>&1
if not errorlevel 1 set /a "healthy_services+=1"

curl -s http://localhost:50052/health >nul 2>&1
if not errorlevel 1 set /a "healthy_services+=1"

curl -s http://localhost:8001/health >nul 2>&1
if not errorlevel 1 set /a "healthy_services+=1"

curl -s http://localhost:8092/health >nul 2>&1
if not errorlevel 1 set /a "healthy_services+=1"

curl -s http://localhost:8091/health >nul 2>&1
if not errorlevel 1 set /a "healthy_services+=1"

curl -s http://localhost:8095/health >nul 2>&1
if not errorlevel 1 set /a "healthy_services+=1"

set /a "progress=healthy_services * 100 / total_services"
echo|set /p="%INFO% Services ready: !healthy_services!/!total_services! (!progress!%%)"

if !healthy_services! lss !total_services! (
    timeout /t %HEALTH_CHECK_INTERVAL% /nobreak >nul
    goto wait_loop
)

echo.
echo %SUCCESS% All services are healthy!

REM Show service status
echo %INFO% Service Status:
echo ----------------------------------------

REM Check Web Server
curl -s http://localhost:8090/health >nul 2>&1
if not errorlevel 1 (
    echo   ✅ Web Server (http://localhost:8090)
) else (
    echo   ❌ Web Server (http://localhost:8090)
)

REM Check LLM Service
curl -s http://localhost:8080/health >nul 2>&1
if not errorlevel 1 (
    echo   ✅ LLM Service (http://localhost:8080)
) else (
    echo   ❌ LLM Service (http://localhost:8080)
)

REM Check Speech Service
curl -s http://localhost:50052/health >nul 2>&1
if not errorlevel 1 (
    echo   ✅ Speech Service (http://localhost:50052)
) else (
    echo   ❌ Speech Service (http://localhost:50052)
)

REM Check Memory Service
curl -s http://localhost:8001/health >nul 2>&1
if not errorlevel 1 (
    echo   ✅ Memory Service (http://localhost:8001)
) else (
    echo   ❌ Memory Service (http://localhost:8001)
)

REM Check Knowledge Service
curl -s http://localhost:8092/health >nul 2>&1
if not errorlevel 1 (
    echo   ✅ Knowledge Service (http://localhost:8092)
) else (
    echo   ❌ Knowledge Service (http://localhost:8092)
)

REM Check Search Service
curl -s http://localhost:8091/health >nul 2>&1
if not errorlevel 1 (
    echo   ✅ Search Service (http://localhost:8091)
) else (
    echo   ❌ Search Service (http://localhost:8091)
)

REM Check Avatar Service
curl -s http://localhost:8095/health >nul 2>&1
if not errorlevel 1 (
    echo   ✅ Avatar Service (http://localhost:8095)
) else (
    echo   ❌ Avatar Service (http://localhost:8095)
)

REM Check Neo4j Browser
curl -s http://localhost:7474/ >nul 2>&1
if not errorlevel 1 (
    echo   ✅ Neo4j Browser (http://localhost:7474)
) else (
    echo   ❌ Neo4j Browser (http://localhost:7474)
)

echo ----------------------------------------

REM Start desktop application if requested
if "%SKIP_DESKTOP%"=="true" goto skip_desktop

echo %INFO% Starting desktop application in %DESKTOP_APP_DELAY% seconds...
echo %INFO% Press Ctrl+C to skip desktop app startup

REM Countdown
for /l %%i in (%DESKTOP_APP_DELAY%,-1,1) do (
    echo|set /p="Starting in %%i seconds... "
    timeout /t 1 /nobreak >nul
)
echo.

echo %INFO% Activating Python virtual environment...
call .venv_aura\Scripts\activate.bat

echo %INFO% Starting AURA desktop application...
start /b python desktop_app.py
echo %SUCCESS% Desktop application started

:skip_desktop

REM Show usage information
echo.
echo ==================================================
echo %SUCCESS% AURA is now running!
echo ==================================================
echo.
echo %INFO% Access AURA:
echo   🖥️  Desktop App: Should open automatically
echo   🌐 Web Interface: http://localhost:8090
echo   📊 Neo4j Browser: http://localhost:7474
echo       (Username: neo4j, Password: from .env file)
echo.
echo %INFO% Useful Commands:
echo   📋 Check status: %COMPOSE_CMD% ps
echo   📜 View logs: %COMPOSE_CMD% logs -f [service_name]
echo   🔄 Restart service: %COMPOSE_CMD% restart [service_name]
echo   🛑 Stop AURA: %COMPOSE_CMD% down
echo   🔍 Health check: python scripts\health_check.py
echo.
echo %INFO% Documentation:
echo   📖 Quick Start: docs\QUICK_START.md
echo   🔧 Troubleshooting: docs\TROUBLESHOOTING.md
echo   ❓ FAQ: docs\FAQ.md
echo.

if "%BACKGROUND_MODE%"=="true" (
    echo %INFO% AURA is running in background mode
    echo %INFO% Use '%COMPOSE_CMD% down' to stop services
    exit /b 0
)

echo %INFO% Press any key to stop AURA
pause >nul

echo %INFO% Shutting down AURA...
%COMPOSE_CMD% down
echo %SUCCESS% AURA stopped