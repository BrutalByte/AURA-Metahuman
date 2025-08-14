#!/usr/bin/env python3
"""
AURA Instant Setup - No hanging, no waiting
Just creates what you need to start AURA manually
"""

import os
import sys
from pathlib import Path

def print_colored(message, color="blue"):
    colors = {
        "blue": "\033[94m",
        "green": "\033[92m", 
        "yellow": "\033[93m",
        "red": "\033[91m",
        "reset": "\033[0m"
    }
    print(f"{colors.get(color, '')}{message}{colors['reset']}")

def main():
    print_colored("🎯 AURA Instant Setup", "blue")
    print("="*50)
    
    # Create directories
    directories = [
        "volumes/docker_mcp/cache",
        "volumes/docker_mcp/config", 
        "volumes/docker_mcp/logs",
        "logs",
        "models",
        "test_reports"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    print_colored("✅ Created all required directories", "green")
    
    # Create simple startup batch file
    startup_bat = """@echo off
title AURA Startup
echo ========================================
echo           AURA STARTUP
echo ========================================
echo.
echo Stopping any existing containers...
docker-compose down 2>nul
echo.
echo Starting AURA services...
docker-compose up -d
echo.
echo ========================================
echo AURA is starting up!
echo.
echo Web Interface: http://localhost:8090
echo.
echo Commands:
echo   Check status: docker-compose ps
echo   View logs:    docker-compose logs
echo   Stop AURA:    docker-compose down
echo ========================================
echo.
pause
"""
    
    with open("START_AURA.bat", "w", encoding='utf-8') as f:
        f.write(startup_bat)
    
    # Create simple startup shell script
    startup_sh = """#!/bin/bash
echo "========================================"
echo "           AURA STARTUP"
echo "========================================"
echo
echo "Stopping any existing containers..."
docker-compose down 2>/dev/null
echo
echo "Starting AURA services..."
docker-compose up -d
echo
echo "========================================"
echo "AURA is starting up!"
echo
echo "Web Interface: http://localhost:8090"
echo
echo "Commands:"
echo "  Check status: docker-compose ps"
echo "  View logs:    docker-compose logs"
echo "  Stop AURA:    docker-compose down"
echo "========================================"
"""
    
    with open("START_AURA.sh", "w", encoding='utf-8') as f:
        f.write(startup_sh)
    
    try:
        os.chmod("START_AURA.sh", 0o755)
    except:
        pass
    
    print_colored("✅ Created startup scripts", "green")
    
    # Create quick status check
    status_py = """#!/usr/bin/env python3
import subprocess
import sys

def check_status():
    try:
        result = subprocess.run(["docker-compose", "ps"], 
                              capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print("AURA Service Status:")
            print(result.stdout)
        else:
            print("Could not get service status")
    except:
        print("Docker Compose not available")

if __name__ == "__main__":
    check_status()
"""
    
    with open("check_status.py", "w", encoding='utf-8') as f:
        f.write(status_py)
    
    print_colored("✅ Created status checker", "green")
    
    # Final instructions
    print("\n" + "="*50)
    print_colored("🎉 AURA INSTANT SETUP COMPLETE!", "green")
    print()
    print_colored("🚀 TO START AURA:", "blue")
    print_colored("   Windows: Double-click START_AURA.bat", "yellow")
    print_colored("   Linux/Mac: ./START_AURA.sh", "yellow")
    print_colored("   Manual: docker-compose up -d", "yellow")
    print()
    print_colored("🌐 Web Interface: http://localhost:8090", "blue")
    print_colored("📊 Check Status: python check_status.py", "blue")
    print("="*50)
    
    return 0

if __name__ == "__main__":
    sys.exit(main())