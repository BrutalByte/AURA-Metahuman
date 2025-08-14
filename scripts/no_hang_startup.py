#!/usr/bin/env python3
"""
AURA No-Hang Startup Script
Guaranteed not to hang - uses timeouts on everything
"""

import subprocess
import sys
import os
import time
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
os.chdir(project_root)

def print_status(message, status="INFO"):
    """Print colored status message"""
    colors = {
        "INFO": "\033[94m",
        "SUCCESS": "\033[92m", 
        "WARNING": "\033[93m",
        "ERROR": "\033[91m",
        "RESET": "\033[0m"
    }
    print(f"{colors.get(status, '')}{message}{colors['RESET']}")
    sys.stdout.flush()

def run_with_timeout(command, description, timeout=30):
    """Run command with guaranteed timeout"""
    print_status(f"🔧 {description}...", "INFO")
    
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        
        if result.returncode == 0:
            print_status(f"✅ {description} completed", "SUCCESS")
            return True
        else:
            print_status(f"⚠️ {description} had issues: {result.stderr[:100]}", "WARNING")
            return False
            
    except subprocess.TimeoutExpired:
        print_status(f"⏰ {description} timed out after {timeout}s", "WARNING")
        return False
    except Exception as e:
        print_status(f"❌ {description} failed: {e}", "ERROR")
        return False

def main():
    """Main startup with guaranteed no hanging"""
    print_status("🎯 AURA No-Hang Startup", "INFO")
    print("="*50)
    
    # Step 1: Quick Docker check
    if not run_with_timeout("docker --version", "Docker check", 5):
        print_status("❌ Docker not available", "ERROR")
        return 1
    
    # Step 2: Create directories
    directories = [
        "volumes/docker_mcp/cache",
        "volumes/docker_mcp/config", 
        "volumes/docker_mcp/logs",
        "logs",
        "models"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    print_status("✅ Created directories", "SUCCESS")
    
    # Step 3: Quick cleanup (with timeout)
    run_with_timeout("docker-compose down", "Cleanup", 15)
    
    # Step 4: Start services with short timeout
    print_status("🚀 Starting services (will timeout if hanging)...", "INFO")
    
    # Try to start with very short timeout to avoid hanging
    success = run_with_timeout("docker-compose up -d", "Service startup", 60)
    
    if success:
        print_status("✅ Services started successfully", "SUCCESS")
    else:
        print_status("⚠️ Service startup timed out or failed", "WARNING")
        print_status("🔧 You can try manual startup with: docker-compose up -d", "INFO")
    
    # Step 5: Create simple startup scripts
    print_status("📝 Creating startup scripts...", "INFO")
    
    # Windows batch file
    with open("start_aura_simple.bat", "w") as f:
        f.write("""@echo off
echo Starting AURA...
docker-compose down
docker-compose up -d
echo.
echo AURA startup initiated!
echo Web interface: http://localhost:8090
echo Check status: docker-compose ps
pause
""")
    
    # Linux/Mac shell script
    with open("start_aura_simple.sh", "w") as f:
        f.write("""#!/bin/bash
echo "Starting AURA..."
docker-compose down
docker-compose up -d
echo
echo "AURA startup initiated!"
echo "Web interface: http://localhost:8090"
echo "Check status: docker-compose ps"
""")
    
    try:
        os.chmod("start_aura_simple.sh", 0o755)
    except:
        pass
    
    print_status("✅ Created startup scripts", "SUCCESS")
    
    # Final status
    print("\n" + "="*50)
    print_status("🎉 AURA Setup Complete!", "SUCCESS")
    print_status("🚀 To start AURA manually:", "INFO")
    print_status("   Windows: start_aura_simple.bat", "INFO")
    print_status("   Linux/Mac: ./start_aura_simple.sh", "INFO")
    print_status("   Direct: docker-compose up -d", "INFO")
    print_status("🌐 Web interface: http://localhost:8090", "INFO")
    print_status("📊 Check status: docker-compose ps", "INFO")
    print("="*50)
    
    return 0

if __name__ == "__main__":
    sys.exit(main())