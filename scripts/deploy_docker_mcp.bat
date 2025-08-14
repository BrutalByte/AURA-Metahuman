@echo off
REM Docker MCP Integration deployment script for Windows

setlocal enabledelayedexpansion

REM Default values
set ENVIRONMENT=development
set ACTION=up
set BUILD=false
set DETACH=true
set SETUP_VOLUMES=false

REM Parse command line arguments
:parse_args
if "%~1"=="" goto :args_done
if "%~1"=="-e" (
    set ENVIRONMENT=%~2
    shift
    shift
    goto :parse_args
)
if "%~1"=="--environment" (
    set ENVIRONMENT=%~2
    shift
    shift
    goto :parse_args
)
if "%~1"=="-a" (
    set ACTION=%~2
    shift
    shift
    goto :parse_args
)
if "%~1"=="--action" (
    set ACTION=%~2
    shift
    shift
    goto :parse_args
)
if "%~1"=="-b" (
    set BUILD=true
    shift
    goto :parse_args
)
if "%~1"=="--build" (
    set BUILD=true
    shift
    goto :parse_args
)
if "%~1"=="-f" (
    set DETACH=false
    shift
    goto :parse_args
)
if "%~1"=="--foreground" (
    set DETACH=false
    shift
    goto :parse_args
)
if "%~1"=="-s" (
    set SETUP_VOLUMES=true
    shift
    goto :parse_args
)
if "%~1"=="--setup-volumes" (
    set SETUP_VOLUMES=true
    shift
    goto :parse_args
)
if "%~1"=="-h" goto :show_help
if "%~1"=="--help" goto :show_help

echo Unknown option: %~1
goto :show_help

:args_done

REM Validate environment
if "%ENVIRONMENT%"=="development" goto :env_valid
if "%ENVIRONMENT%"=="testing" goto :env_valid
if "%ENVIRONMENT%"=="production" goto :env_valid
echo Invalid environment: %ENVIRONMENT%
echo Valid environments: development, testing, production
exit /b 1

:env_valid

REM Validate action
if "%ACTION%"=="up" goto :action_valid
if "%ACTION%"=="down" goto :action_valid
if "%ACTION%"=="restart" goto :action_valid
if "%ACTION%"=="logs" goto :action_valid
if "%ACTION%"=="ps" goto :action_valid
if "%ACTION%"=="build" goto :action_valid
if "%ACTION%"=="pull" goto :action_valid
echo Invalid action: %ACTION%
echo Valid actions: up, down, restart, logs, ps, build, pull
exit /b 1

:action_valid

echo === Docker MCP Integration Deployment ===
echo Environment: %ENVIRONMENT%
echo Action: %ACTION%

REM Setup volumes if requested
if "%SETUP_VOLUMES%"=="true" (
    echo Setting up volumes...
    if exist ".\scripts\setup_docker_mcp_volumes.bat" (
        call .\scripts\setup_docker_mcp_volumes.bat
    ) else (
        echo Volume setup script not found, skipping...
    )
)

REM Determine compose files based on environment
set COMPOSE_FILES=-f docker-compose.yml

if "%ENVIRONMENT%"=="development" (
    if exist "docker-compose.override.yml" (
        set COMPOSE_FILES=!COMPOSE_FILES! -f docker-compose.override.yml
    )
)
if "%ENVIRONMENT%"=="testing" (
    if exist "docker-compose.test.yml" (
        set COMPOSE_FILES=!COMPOSE_FILES! -f docker-compose.test.yml
    )
)
if "%ENVIRONMENT%"=="production" (
    if exist "docker-compose.prod.yml" (
        set COMPOSE_FILES=!COMPOSE_FILES! -f docker-compose.prod.yml
    )
)

echo Using compose files: %COMPOSE_FILES%

REM Set environment variables
set DOCKER_BUILDKIT=1
set COMPOSE_DOCKER_CLI_BUILD=1

REM Build additional arguments
set COMPOSE_ARGS=
if "%BUILD%"=="true" (
    set COMPOSE_ARGS=!COMPOSE_ARGS! --build
)

if "%ACTION%"=="up" (
    if "%DETACH%"=="true" (
        set COMPOSE_ARGS=!COMPOSE_ARGS! -d
    )
)

REM Execute docker-compose command
echo Executing: docker-compose %COMPOSE_FILES% %ACTION% docker_mcp_integration %COMPOSE_ARGS%

if "%ACTION%"=="up" (
    docker-compose %COMPOSE_FILES% %ACTION% docker_mcp_integration %COMPOSE_ARGS%
    if "%DETACH%"=="true" (
        echo Service started in background
        echo Check status with: docker-compose %COMPOSE_FILES% ps docker_mcp_integration
        echo View logs with: docker-compose %COMPOSE_FILES% logs -f docker_mcp_integration
    )
) else if "%ACTION%"=="down" (
    docker-compose %COMPOSE_FILES% %ACTION%
    echo Service stopped
) else if "%ACTION%"=="restart" (
    docker-compose %COMPOSE_FILES% restart docker_mcp_integration
    echo Service restarted
) else if "%ACTION%"=="logs" (
    if "%DETACH%"=="false" (
        docker-compose %COMPOSE_FILES% logs -f docker_mcp_integration
    ) else (
        docker-compose %COMPOSE_FILES% logs docker_mcp_integration
    )
) else if "%ACTION%"=="ps" (
    docker-compose %COMPOSE_FILES% ps docker_mcp_integration
) else if "%ACTION%"=="build" (
    docker-compose %COMPOSE_FILES% build docker_mcp_integration
    echo Service built
) else if "%ACTION%"=="pull" (
    docker-compose %COMPOSE_FILES% pull docker_mcp_integration
    echo Images pulled
)

REM Show service information after successful deployment
if "%ACTION%"=="up" (
    if %ERRORLEVEL% equ 0 (
        echo === Deployment Summary ===
        
        REM Wait a moment for service to start
        timeout /t 2 /nobreak >nul
        
        REM Show service status
        echo Service Status:
        docker-compose %COMPOSE_FILES% ps docker_mcp_integration
        
        REM Show service URLs based on environment
        if "%ENVIRONMENT%"=="development" (
            echo Service URLs:
            echo   HTTP API: http://localhost:8096
            echo   gRPC: localhost:50056
            echo   Metrics: http://localhost:9090/metrics
            echo   Health: http://localhost:8096/health
        ) else if "%ENVIRONMENT%"=="testing" (
            echo Testing Service URLs:
            echo   HTTP API: http://localhost:8097
            echo   gRPC: localhost:50057
            echo   Metrics: http://localhost:9091/metrics
            echo   Health: http://localhost:8097/health
        ) else if "%ENVIRONMENT%"=="production" (
            echo Production Service URLs:
            echo   HTTP API: http://localhost:8096
            echo   gRPC: localhost:50056
            echo   Metrics: http://localhost:9090/metrics
            echo   Health: http://localhost:8096/health
        )
        
        echo Configuration validation:
        docker-compose %COMPOSE_FILES% exec -T docker_mcp_integration python validate_config.py --summary >nul 2>&1
        if %ERRORLEVEL% equ 0 (
            echo ✅ Configuration is valid
        ) else (
            echo ⚠️  Configuration validation failed - check logs
        )
    )
)

echo === Deployment Complete ===
goto :eof

:show_help
echo Usage: %0 [OPTIONS]
echo.
echo Deploy Docker MCP Integration service in different environments.
echo.
echo OPTIONS:
echo     -e, --environment ENV    Environment to deploy (development^|testing^|production) [default: development]
echo     -a, --action ACTION      Docker Compose action (up^|down^|restart^|logs^|ps) [default: up]
echo     -b, --build             Force rebuild of images
echo     -f, --foreground        Run in foreground (don't detach)
echo     -s, --setup-volumes     Setup volume directories before deployment
echo     -h, --help              Show this help message
echo.
echo EXAMPLES:
echo     %0                                          # Deploy in development mode
echo     %0 -e production -b                         # Deploy in production with rebuild
echo     %0 -e testing -a down                       # Stop testing environment
echo     %0 -e development -a logs -f                # Show development logs in foreground
echo     %0 -s -e production                         # Setup volumes and deploy in production
echo.
echo ENVIRONMENTS:
echo     development    - Local development with hot reload and debug logging
echo     testing        - Testing environment with mock services and coverage
echo     production     - Production environment with security hardening and resource limits
exit /b 0