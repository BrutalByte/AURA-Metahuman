#!/usr/bin/env python3
"""
AURA Environment Validation Script
Checks system requirements and service health
"""

import sys
import os
import subprocess
import requests
import json
import time
from pathlib import Path

# Colors for output
class Colors:
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    BLUE = '\033[0;34m'
    NC = '\033[0m'  # No Color

def log_info(message):
    print(f"{Colors.BLUE}[INFO]{Colors.NC} {message}")

def log_success(message):
    print(f"{Colors.GREEN}[SUCCESS]{Colors.NC} {message}")

def log_warning(message):
    print(f"{Colors.YELLOW}[WARNING]{Colors.NC} {message}")

def log_error(message):
    print(f"{Colors.RED}[ERROR]{Colors.NC} {message}")

def check_command(command, min_version=None):
    """Check if a command exists and optionally verify minimum version"""
    try:
        result = subprocess.run([command, '--version'], 
                              capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            version_output = result.stdout.strip()
            log_success(f"{command} found: {version_output.split()[0] if version_output else 'Unknown version'}")
            return True
        else:
            log_error(f"{command} not found or not working")
            return False
    except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError):
        log_error(f"{command} not found")
        return False

def check_python_version():
    """Check Python version"""
    version = sys.version_info
    if version.major == 3 and version.minor >= 10:
        log_success(f"Python {version.major}.{version.minor}.{version.micro} ✓")
        return True
    else:
        log_error(f"Python 3.10+ required, found {version.major}.{version.minor}.{version.micro}")
        return False

def check_docker_services():
    """Check if Docker services are running"""
    try:
        # Check if docker-compose is available
        compose_cmd = None
        if check_command('docker-compose', silent=True):
            compose_cmd = ['docker-compose']
        elif subprocess.run(['docker', 'compose', 'version'], 
                           capture_output=True).returncode == 0:
            compose_cmd = ['docker', 'compose']
        
        if not compose_cmd:
            log_error("Docker Compose not found")
            return False
        
        # Check service status
        result = subprocess.run(compose_cmd + ['ps', '--format', 'json'], 
                              capture_output=True, text=True)
        
        if result.returncode != 0:
            log_warning("Docker services not running or docker-compose.yml not found")
            return False
        
        # Parse service status
        try:
            services = json.loads(result.stdout) if result.stdout.strip() else []
            if not services:
                log_warning("No Docker services found")
                return False
            
            running_services = 0
            for service in services:
                service_name = service.get('Service', service.get('Name', 'Unknown'))
                state = service.get('State', 'Unknown')
                
                if 'running' in state.lower():
                    log_success(f"Service {service_name}: {state}")
                    running_services += 1
                else:
                    log_warning(f"Service {service_name}: {state}")
            
            log_info(f"Docker services: {running_services}/{len(services)} running")
            return running_services > 0
            
        except json.JSONDecodeError:
            # Fallback to simple ps command
            result = subprocess.run(compose_cmd + ['ps'], capture_output=True, text=True)
            if 'Up' in result.stdout:
                log_success("Some Docker services are running")
                return True
            else:
                log_warning("Docker services may not be running")
                return False
                
    except Exception as e:
        log_error(f"Error checking Docker services: {e}")
        return False

def check_service_health(service_name, port, endpoint='/health', timeout=5):
    """Check if a service is responding to health checks"""
    try:
        url = f"http://localhost:{port}{endpoint}"
        response = requests.get(url, timeout=timeout)
        
        if response.status_code == 200:
            log_success(f"{service_name} service (:{port}) is healthy")
            return True
        else:
            log_warning(f"{service_name} service (:{port}) returned status {response.status_code}")
            return False
            
    except requests.exceptions.ConnectionError:
        log_warning(f"{service_name} service (:{port}) is not responding")
        return False
    except requests.exceptions.Timeout:
        log_warning(f"{service_name} service (:{port}) timed out")
        return False
    except Exception as e:
        log_error(f"Error checking {service_name} service: {e}")
        return False

def check_file_structure():
    """Check if required files and directories exist"""
    required_files = [
        'docker-compose.yml',
        'requirements-desktop.txt',
        '.env',
        'desktop_app.py'
    ]
    
    required_dirs = [
        'services',
        'aura_web_ui',
        'config',
        'docs'
    ]
    
    missing_files = []
    missing_dirs = []
    
    for file_path in required_files:
        if not Path(file_path).exists():
            missing_files.append(file_path)
        else:
            log_success(f"Found {file_path}")
    
    for dir_path in required_dirs:
        if not Path(dir_path).exists():
            missing_dirs.append(dir_path)
        else:
            log_success(f"Found {dir_path}/")
    
    if missing_files:
        log_error(f"Missing files: {', '.join(missing_files)}")
    
    if missing_dirs:
        log_error(f"Missing directories: {', '.join(missing_dirs)}")
    
    return len(missing_files) == 0 and len(missing_dirs) == 0

def check_environment_variables():
    """Check if required environment variables are set"""
    env_file = Path('.env')
    if not env_file.exists():
        log_error(".env file not found")
        return False
    
    required_vars = [
        'BRAVE_API_KEY',
        'NEO4J_PASSWORD',
        'HF_TOKEN'
    ]
    
    # Read .env file
    env_vars = {}
    try:
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    env_vars[key.strip()] = value.strip()
    except Exception as e:
        log_error(f"Error reading .env file: {e}")
        return False
    
    missing_vars = []
    placeholder_vars = []
    
    for var in required_vars:
        if var not in env_vars:
            missing_vars.append(var)
        elif env_vars[var] in ['', 'YOUR_API_KEY_HERE', 'YOUR_BRAVE_API_KEY_HERE', 
                               'YOUR_HUGGINGFACE_TOKEN_HERE', 'your_strong_neo4j_password']:
            placeholder_vars.append(var)
        else:
            log_success(f"{var} is set")
    
    if missing_vars:
        log_error(f"Missing environment variables: {', '.join(missing_vars)}")
    
    if placeholder_vars:
        log_warning(f"Environment variables with placeholder values: {', '.join(placeholder_vars)}")
    
    return len(missing_vars) == 0

def check_command(command, silent=False):
    """Check if a command exists"""
    try:
        subprocess.run([command, '--version'], 
                      capture_output=True, timeout=5)
        if not silent:
            log_success(f"{command} is available")
        return True
    except:
        if not silent:
            log_error(f"{command} not found")
        return False

def main():
    """Main validation function"""
    print("=" * 50)
    print("         AURA Environment Validation")
    print("=" * 50)
    print()
    
    # Track overall status
    checks_passed = 0
    total_checks = 0
    
    # Check system requirements
    log_info("Checking system requirements...")
    total_checks += 1
    if check_python_version():
        checks_passed += 1
    
    total_checks += 1
    if check_command('node'):
        checks_passed += 1
    
    total_checks += 1
    if check_command('docker'):
        checks_passed += 1
    
    total_checks += 1
    if check_command('docker-compose') or check_command('docker', silent=True):
        checks_passed += 1
    
    print()
    
    # Check file structure
    log_info("Checking file structure...")
    total_checks += 1
    if check_file_structure():
        checks_passed += 1
    
    print()
    
    # Check environment variables
    log_info("Checking environment configuration...")
    total_checks += 1
    if check_environment_variables():
        checks_passed += 1
    
    print()
    
    # Check Docker services
    log_info("Checking Docker services...")
    total_checks += 1
    if check_docker_services():
        checks_passed += 1
    
    print()
    
    # Check service health
    log_info("Checking service health...")
    services_to_check = [
        ('Web Server', 8090),
        ('LLM Service', 8080),
        ('Speech Service', 50052),
        ('Memory Service', 8001),
        ('Knowledge Service', 8092),
        ('Search Service', 8091),
        ('Avatar Service', 8095)
    ]
    
    healthy_services = 0
    for service_name, port in services_to_check:
        if check_service_health(service_name, port):
            healthy_services += 1
    
    print()
    
    # Summary
    print("=" * 50)
    log_info("Validation Summary:")
    print(f"  System checks: {checks_passed}/{total_checks} passed")
    print(f"  Healthy services: {healthy_services}/{len(services_to_check)}")
    
    if checks_passed == total_checks and healthy_services >= len(services_to_check) // 2:
        log_success("AURA environment is ready!")
        return 0
    elif checks_passed >= total_checks - 2:
        log_warning("AURA environment has minor issues but should work")
        return 0
    else:
        log_error("AURA environment has significant issues")
        log_info("Please check the troubleshooting guide: docs/TROUBLESHOOTING.md")
        return 1

if __name__ == '__main__':
    sys.exit(main())