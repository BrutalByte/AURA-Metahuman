@echo off
REM Setup Docker MCP Integration volumes and directories

echo Setting up Docker MCP Integration volumes...

REM Create volume directories
set VOLUME_BASE=.\volumes\docker_mcp
mkdir "%VOLUME_BASE%\cache" 2>nul
mkdir "%VOLUME_BASE%\config" 2>nul
mkdir "%VOLUME_BASE%\logs" 2>nul

REM Create cache subdirectories
mkdir "%VOLUME_BASE%\cache\mcp_responses" 2>nul
mkdir "%VOLUME_BASE%\cache\docker_info" 2>nul
mkdir "%VOLUME_BASE%\cache\metrics" 2>nul

REM Create log subdirectories
mkdir "%VOLUME_BASE%\logs\service" 2>nul
mkdir "%VOLUME_BASE%\logs\audit" 2>nul
mkdir "%VOLUME_BASE%\logs\metrics" 2>nul

REM Create config directory structure
mkdir "%VOLUME_BASE%\config\environments" 2>nul

REM Copy default configuration if it doesn't exist
if not exist "%VOLUME_BASE%\config\docker_mcp_config.yaml" (
    if exist ".\config\docker_mcp_config.yaml" (
        copy ".\config\docker_mcp_config.yaml" "%VOLUME_BASE%\config\" >nul
        echo Copied default configuration to volume
    )
)

REM Create environment-specific configs
for %%e in (development testing production) do (
    if not exist "%VOLUME_BASE%\config\environments\%%e.yaml" (
        (
            echo # Docker MCP Integration - %%e environment configuration
            echo # This file overrides the base configuration for %%e
            echo.
            echo service:
            echo   environment: "%%e"
            if "%%e"=="development" (
                echo   debug: true
            ) else (
                echo   debug: false
            )
            echo.
            echo monitoring:
            if "%%e"=="development" (
                echo   log_level: DEBUG
            ) else (
                echo   log_level: INFO
            )
            echo.
            echo security:
            if "%%e"=="production" (
                echo   verify_certificates: true
            ) else (
                echo   verify_certificates: false
            )
            echo   rate_limiting:
            if "%%e"=="production" (
                echo     requests_per_minute: 200
            ) else (
                echo     requests_per_minute: 100
            )
            echo.
            echo cache:
            if "%%e"=="production" (
                echo   ttl: 600
                echo   max_size: 5000
            ) else (
                echo   ttl: 300
                echo   max_size: 1000
            )
        ) > "%VOLUME_BASE%\config\environments\%%e.yaml"
        echo Created %%e environment configuration
    )
)

REM Create .gitkeep files to ensure directories are tracked
echo. > "%VOLUME_BASE%\cache\.gitkeep"
echo. > "%VOLUME_BASE%\logs\.gitkeep"

REM Create a README for the volumes
(
    echo # Docker MCP Integration Volumes
    echo.
    echo This directory contains persistent data for the Docker MCP Integration service.
    echo.
    echo ## Directory Structure
    echo.
    echo - `cache/` - Cached MCP responses and Docker information
    echo   - `mcp_responses/` - Cached MCP server responses
    echo   - `docker_info/` - Cached Docker container/image information
    echo   - `metrics/` - Cached metrics data
    echo - `config/` - Configuration files
    echo   - `environments/` - Environment-specific configuration overrides
    echo - `logs/` - Service logs
    echo   - `service/` - Main service logs
    echo   - `audit/` - Security audit logs
    echo   - `metrics/` - Metrics collection logs
    echo.
    echo ## Permissions
    echo.
    echo The service runs as root to access the Docker socket, so ensure appropriate
    echo permissions are set on these directories.
    echo.
    echo ## Cleanup
    echo.
    echo Cache files are automatically cleaned up based on TTL settings. Log files
    echo should be rotated using logrotate or similar tools in production.
) > "%VOLUME_BASE%\README.md"

echo Docker MCP Integration volumes setup complete!
echo Volume base directory: %VOLUME_BASE%
echo.
echo Directory structure created successfully.

pause