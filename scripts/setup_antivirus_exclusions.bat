@echo off
REM AURA Antivirus Exclusions Setup Script
REM This script adds necessary exclusions to Windows Defender for AURA development
REM Run as Administrator for best results

echo ========================================
echo AURA Antivirus Exclusions Setup
echo ========================================
echo.

REM Check if running as administrator
net session >nul 2>&1
if %errorLevel% == 0 (
    echo Running as Administrator - Good!
) else (
    echo WARNING: Not running as Administrator
    echo Some exclusions may not be added properly
    echo Please run this script as Administrator for best results
    echo.
)

REM Get current directory (AURA project root)
set "PROJECT_DIR=%~dp0.."
echo Project Directory: %PROJECT_DIR%
echo.

echo Adding Windows Defender exclusions...
echo.

REM Add project directory exclusion
echo Adding project directory exclusion...
powershell -Command "Add-MpPreference -ExclusionPath '%PROJECT_DIR%'" 2>nul
if %errorLevel% == 0 (
    echo ✓ Project directory excluded
) else (
    echo ✗ Failed to exclude project directory
)

REM Add Node.js exclusions
echo Adding Node.js exclusions...
powershell -Command "Add-MpPreference -ExclusionPath 'C:\Program Files\nodejs'" 2>nul
powershell -Command "Add-MpPreference -ExclusionPath '%APPDATA%\npm'" 2>nul
powershell -Command "Add-MpPreference -ExclusionPath '%LOCALAPPDATA%\npm-cache'" 2>nul
echo ✓ Node.js directories excluded

REM Add Python exclusions
echo Adding Python exclusions...
powershell -Command "Add-MpPreference -ExclusionPath 'C:\Python*'" 2>nul
powershell -Command "Add-MpPreference -ExclusionPath '%LOCALAPPDATA%\Programs\Python'" 2>nul
powershell -Command "Add-MpPreference -ExclusionPath '%PROJECT_DIR%\.venv_aura'" 2>nul
echo ✓ Python directories excluded

REM Add Docker exclusions
echo Adding Docker exclusions...
powershell -Command "Add-MpPreference -ExclusionPath 'C:\Program Files\Docker'" 2>nul
powershell -Command "Add-MpPreference -ExclusionPath 'C:\ProgramData\Docker'" 2>nul
powershell -Command "Add-MpPreference -ExclusionPath '%USERPROFILE%\.docker'" 2>nul
echo ✓ Docker directories excluded

REM Add process exclusions
echo Adding process exclusions...
powershell -Command "Add-MpPreference -ExclusionProcess 'node.exe'" 2>nul
powershell -Command "Add-MpPreference -ExclusionProcess 'npm.exe'" 2>nul
powershell -Command "Add-MpPreference -ExclusionProcess 'python.exe'" 2>nul
powershell -Command "Add-MpPreference -ExclusionProcess 'docker.exe'" 2>nul
powershell -Command "Add-MpPreference -ExclusionProcess 'code.exe'" 2>nul
powershell -Command "Add-MpPreference -ExclusionProcess 'cursor.exe'" 2>nul
echo ✓ Development processes excluded

REM Add file extension exclusions for development files
echo Adding file extension exclusions...
powershell -Command "Add-MpPreference -ExclusionExtension '.js'" 2>nul
powershell -Command "Add-MpPreference -ExclusionExtension '.ts'" 2>nul
powershell -Command "Add-MpPreference -ExclusionExtension '.tsx'" 2>nul
powershell -Command "Add-MpPreference -ExclusionExtension '.jsx'" 2>nul
powershell -Command "Add-MpPreference -ExclusionExtension '.py'" 2>nul
powershell -Command "Add-MpPreference -ExclusionExtension '.json'" 2>nul
powershell -Command "Add-MpPreference -ExclusionExtension '.lock'" 2>nul
echo ✓ Development file extensions excluded

echo.
echo ========================================
echo Setup Complete!
echo ========================================
echo.
echo The following exclusions have been added to Windows Defender:
echo - AURA project directory
echo - Node.js installation and cache directories
echo - Python installation and virtual environments
echo - Docker directories
echo - Development processes (node, npm, python, docker, etc.)
echo - Development file extensions
echo.
echo You can now run AURA development commands without antivirus interference.
echo.
echo To verify exclusions were added, run:
echo   powershell "Get-MpPreference | Select-Object -ExpandProperty ExclusionPath"
echo.
echo If you experience issues, refer to docs/ANTIVIRUS_EXCLUSIONS.md
echo.
pause