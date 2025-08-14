#!/usr/bin/env python3
"""
AURA System Information Script
Collects and displays system information for debugging and support
"""

import sys
import os
import platform
import subprocess
import json
import psutil
from pathlib import Path
import pkg_resources

def get_system_info():
    """Collect basic system information"""
    info = {
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "architecture": platform.architecture(),
        },
        "python": {
            "version": sys.version,
            "executable": sys.executable,
            "path": sys.path[:3],  # First 3 paths only
        },
        "memory": {
            "total": f"{psutil.virtual_memory().total / (1024**3):.1f} GB",
            "available": f"{psutil.virtual_memory().available / (1024**3):.1f} GB",
            "percent_used": f"{psutil.virtual_memory().percent}%",
        },
        "disk": {
            "total": f"{psutil.disk_usage('/').total / (1024**3):.1f} GB",
            "free": f"{psutil.disk_usage('/').free / (1024**3):.1f} GB",
            "percent_used": f"{psutil.disk_usage('/').percent}%",
        },
        "cpu": {
            "cores": psutil.cpu_count(),
            "logical_cores": psutil.cpu_count(logical=True),
            "current_freq": f"{psutil.cpu_freq().current:.0f} MHz" if psutil.cpu_freq() else "Unknown",
        }
    }
    
    return info

def get_gpu_info():
    """Get GPU information if available"""
    gpu_info = {"available": False}
    
    try:
        # Try nvidia-smi
        result = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total,memory.used,temperature.gpu', 
                               '--format=csv,noheader,nounits'], 
                              capture_output=True, text=True, timeout=10)
        
        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')
            gpus = []
            for line in lines:
                if line.strip():
                    parts = [p.strip() for p in line.split(',')]
                    if len(parts) >= 4:
                        gpus.append({
                            "name": parts[0],
                            "memory_total": f"{parts[1]} MB",
                            "memory_used": f"{parts[2]} MB",
                            "temperature": f"{parts[3]}°C"
                        })
            
            gpu_info = {
                "available": True,
                "driver_version": "Unknown",
                "gpus": gpus
            }
            
            # Get driver version
            try:
                driver_result = subprocess.run(['nvidia-smi', '--query-gpu=driver_version', 
                                              '--format=csv,noheader'], 
                                            capture_output=True, text=True, timeout=5)
                if driver_result.returncode == 0:
                    gpu_info["driver_version"] = driver_result.stdout.strip().split('\n')[0]
            except:
                pass
                
    except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError):
        pass
    
    return gpu_info

def get_docker_info():
    """Get Docker information"""
    docker_info = {"available": False}
    
    try:
        # Check Docker version
        result = subprocess.run(['docker', '--version'], 
                              capture_output=True, text=True, timeout=10)
        
        if result.returncode == 0:
            docker_info["available"] = True
            docker_info["version"] = result.stdout.strip()
            
            # Check if Docker is running
            try:
                info_result = subprocess.run(['docker', 'info', '--format', 'json'], 
                                           capture_output=True, text=True, timeout=10)
                if info_result.returncode == 0:
                    docker_data = json.loads(info_result.stdout)
                    docker_info["running"] = True
                    docker_info["containers"] = docker_data.get("Containers", 0)
                    docker_info["images"] = docker_data.get("Images", 0)
                    docker_info["server_version"] = docker_data.get("ServerVersion", "Unknown")
                else:
                    docker_info["running"] = False
                    docker_info["error"] = "Docker daemon not running"
            except:
                docker_info["running"] = False
                docker_info["error"] = "Cannot connect to Docker daemon"
                
        # Check Docker Compose
        try:
            compose_result = subprocess.run(['docker-compose', '--version'], 
                                          capture_output=True, text=True, timeout=5)
            if compose_result.returncode == 0:
                docker_info["compose_version"] = compose_result.stdout.strip()
            else:
                # Try docker compose (newer syntax)
                compose_result = subprocess.run(['docker', 'compose', 'version'], 
                                              capture_output=True, text=True, timeout=5)
                if compose_result.returncode == 0:
                    docker_info["compose_version"] = compose_result.stdout.strip()
        except:
            pass
            
    except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError):
        pass
    
    return docker_info

def get_node_info():
    """Get Node.js information"""
    node_info = {"available": False}
    
    try:
        # Check Node.js version
        result = subprocess.run(['node', '--version'], 
                              capture_output=True, text=True, timeout=5)
        
        if result.returncode == 0:
            node_info["available"] = True
            node_info["version"] = result.stdout.strip()
            
            # Check npm version
            npm_result = subprocess.run(['npm', '--version'], 
                                      capture_output=True, text=True, timeout=5)
            if npm_result.returncode == 0:
                node_info["npm_version"] = npm_result.stdout.strip()
                
    except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError):
        pass
    
    return node_info

def get_python_packages():
    """Get installed Python packages relevant to AURA"""
    important_packages = [
        'PyQt6', 'requests', 'fastapi', 'uvicorn', 'grpcio', 'grpcio-tools',
        'torch', 'transformers', 'sentence-transformers', 'chromadb',
        'neo4j', 'pydantic', 'numpy', 'pandas', 'aiohttp'
    ]
    
    installed_packages = {}
    
    for package in important_packages:
        try:
            version = pkg_resources.get_distribution(package).version
            installed_packages[package] = version
        except pkg_resources.DistributionNotFound:
            installed_packages[package] = "Not installed"
    
    return installed_packages

def get_aura_info():
    """Get AURA-specific information"""
    aura_info = {}
    
    # Check if we're in AURA directory
    if Path('docker-compose.yml').exists():
        aura_info["in_aura_directory"] = True
        
        # Check .env file
        if Path('.env').exists():
            aura_info["env_file_exists"] = True
            # Count non-empty, non-comment lines
            with open('.env', 'r') as f:
                lines = [line.strip() for line in f if line.strip() and not line.strip().startswith('#')]
                aura_info["env_variables_count"] = len(lines)
        else:
            aura_info["env_file_exists"] = False
        
        # Check virtual environment
        if Path('.venv_aura').exists():
            aura_info["venv_exists"] = True
        else:
            aura_info["venv_exists"] = False
        
        # Check web UI build
        if Path('aura_web_ui/dist').exists():
            aura_info["web_ui_built"] = True
        else:
            aura_info["web_ui_built"] = False
        
        # Check services directory
        if Path('services').exists():
            services = [d.name for d in Path('services').iterdir() if d.is_dir() and not d.name.startswith('.')]
            aura_info["services_found"] = services
        
    else:
        aura_info["in_aura_directory"] = False
    
    return aura_info

def print_section(title, data, indent=0):
    """Print a section of information"""
    prefix = "  " * indent
    print(f"{prefix}{title}:")
    
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, dict):
                print_section(key, value, indent + 1)
            elif isinstance(value, list):
                print(f"{prefix}  {key}:")
                for item in value:
                    print(f"{prefix}    - {item}")
            else:
                print(f"{prefix}  {key}: {value}")
    else:
        print(f"{prefix}  {data}")

def main():
    """Main function to collect and display system information"""
    print("=" * 60)
    print("           AURA System Information")
    print("=" * 60)
    print()
    
    # Collect all information
    system_info = get_system_info()
    gpu_info = get_gpu_info()
    docker_info = get_docker_info()
    node_info = get_node_info()
    python_packages = get_python_packages()
    aura_info = get_aura_info()
    
    # Display information
    print_section("System Information", system_info)
    print()
    
    print_section("GPU Information", gpu_info)
    print()
    
    print_section("Docker Information", docker_info)
    print()
    
    print_section("Node.js Information", node_info)
    print()
    
    print_section("Python Packages", python_packages)
    print()
    
    print_section("AURA Project Information", aura_info)
    print()
    
    # Summary and recommendations
    print("=" * 60)
    print("           Summary & Recommendations")
    print("=" * 60)
    
    issues = []
    recommendations = []
    
    # Check for common issues
    if not gpu_info["available"]:
        issues.append("No GPU detected - AURA will run in CPU mode (slower)")
        recommendations.append("Install NVIDIA drivers and nvidia-docker for GPU acceleration")
    
    if not docker_info["available"]:
        issues.append("Docker not found")
        recommendations.append("Install Docker Desktop")
    elif not docker_info.get("running", False):
        issues.append("Docker not running")
        recommendations.append("Start Docker Desktop")
    
    if not node_info["available"]:
        issues.append("Node.js not found")
        recommendations.append("Install Node.js 18+ for web UI development")
    
    if not aura_info.get("in_aura_directory", False):
        issues.append("Not in AURA project directory")
        recommendations.append("Run this script from the AURA root directory")
    
    if not aura_info.get("env_file_exists", False):
        issues.append(".env file missing")
        recommendations.append("Copy .env.example to .env and configure API keys")
    
    if not aura_info.get("venv_exists", False):
        issues.append("Python virtual environment not found")
        recommendations.append("Create virtual environment: python -m venv .venv_aura")
    
    if not aura_info.get("web_ui_built", False):
        issues.append("Web UI not built")
        recommendations.append("Build web UI: cd aura_web_ui && npm install && npm run build")
    
    # Display issues and recommendations
    if issues:
        print("\nIssues Found:")
        for i, issue in enumerate(issues, 1):
            print(f"  {i}. {issue}")
    
    if recommendations:
        print("\nRecommendations:")
        for i, rec in enumerate(recommendations, 1):
            print(f"  {i}. {rec}")
    
    if not issues:
        print("\n✅ No major issues detected! Your system looks ready for AURA.")
    
    print(f"\nFor more help, see: docs/TROUBLESHOOTING.md")
    print(f"Generated on: {platform.node()} at {__import__('datetime').datetime.now()}")

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nSystem information collection interrupted.")
        sys.exit(1)
    except Exception as e:
        print(f"\nError collecting system information: {e}")
        sys.exit(1)