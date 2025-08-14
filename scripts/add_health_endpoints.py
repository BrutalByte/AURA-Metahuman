#!/usr/bin/env python3
"""
Script to add health check endpoints to existing AURA services.
This script modifies existing service files to include comprehensive health checks.
"""

import os
import sys
from pathlib import Path

# Health check template for FastAPI services
FASTAPI_HEALTH_TEMPLATE = '''
# Health check endpoints
from datetime import datetime
from typing import Dict, Any
import psutil
import asyncio

@app.get("/health")
async def health_check():
    """Comprehensive health check endpoint."""
    health_data = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "{service_name}",
        "version": "1.0.0",
        "uptime_seconds": time.time() - start_time,
        "checks": {},
        "metrics": {},
        "dependencies": {}
    }
    
    try:
        # Basic system checks
        health_data["checks"]["system"] = await check_system_health()
        
        # Service-specific checks
        health_data["checks"]["service"] = await check_service_health()
        
        # Dependency checks
        health_data["dependencies"] = await check_dependencies()
        
        # Performance metrics
        health_data["metrics"] = await get_service_metrics()
        
        # Determine overall status
        overall_healthy = all(
            check.get("healthy", True) 
            for check in health_data["checks"].values()
        ) and all(
            dep.get("healthy", True) 
            for dep in health_data["dependencies"].values()
        )
        
        health_data["status"] = "healthy" if overall_healthy else "unhealthy"
        
    except Exception as e:
        health_data["status"] = "unhealthy"
        health_data["error"] = str(e)
    
    return health_data

@app.get("/health/ready")
async def readiness_check():
    """Readiness check for Kubernetes."""
    try:
        # Check if service is ready to handle requests
        ready = await is_service_ready()
        return {"ready": ready}
    except Exception:
        return {"ready": False}

@app.get("/health/live")
async def liveness_check():
    """Liveness check for Kubernetes."""
    return {"alive": True, "timestamp": datetime.utcnow().isoformat()}

async def check_system_health() -> Dict[str, Any]:
    """Check system-level health."""
    try:
        # Memory usage
        memory = psutil.virtual_memory()
        memory_healthy = memory.percent < 90
        
        # Disk usage
        disk = psutil.disk_usage('/')
        disk_healthy = disk.percent < 90
        
        # CPU usage (average over 1 second)
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_healthy = cpu_percent < 90
        
        return {
            "healthy": memory_healthy and disk_healthy and cpu_healthy,
            "memory_percent": memory.percent,
            "disk_percent": disk.percent,
            "cpu_percent": cpu_percent,
            "details": {
                "memory_available_gb": memory.available / (1024**3),
                "disk_free_gb": disk.free / (1024**3)
            }
        }
    except Exception as e:
        return {
            "healthy": False,
            "error": str(e)
        }

async def check_service_health() -> Dict[str, Any]:
    """Check service-specific health."""
    # This will be customized per service
    return {
        "healthy": True,
        "message": "Service is operational"
    }

async def check_dependencies() -> Dict[str, Any]:
    """Check service dependencies."""
    # This will be customized per service
    return {}

async def get_service_metrics() -> Dict[str, Any]:
    """Get service performance metrics."""
    return {
        "requests_total": getattr(app.state, 'requests_total', 0),
        "requests_failed": getattr(app.state, 'requests_failed', 0),
        "average_response_time": getattr(app.state, 'avg_response_time', 0)
    }

async def is_service_ready() -> bool:
    """Check if service is ready to handle requests."""
    # This will be customized per service
    return True

# Add startup time tracking
start_time = time.time()
'''

def add_health_endpoints_to_service(service_path: Path, service_name: str):
    """Add health endpoints to a service."""
    main_py = service_path / "main.py"
    
    if not main_py.exists():
        print(f"Warning: {main_py} not found, skipping {service_name}")
        return
    
    # Read existing content
    with open(main_py, 'r') as f:
        content = f.read()
    
    # Check if health endpoints already exist
    if "/health" in content:
        print(f"Health endpoints already exist in {service_name}")
        return
    
    # Add imports if needed
    imports_to_add = []
    if "import time" not in content:
        imports_to_add.append("import time")
    if "import psutil" not in content:
        imports_to_add.append("import psutil")
    
    # Find the right place to add health endpoints
    # Look for FastAPI app creation
    if "app = FastAPI(" in content:
        # Add health endpoints after app creation
        app_creation_line = content.find("app = FastAPI(")
        
        # Find the end of the app creation (look for the next blank line)
        insertion_point = content.find("\n\n", app_creation_line)
        if insertion_point == -1:
            insertion_point = len(content)
        
        # Insert health endpoints
        health_code = FASTAPI_HEALTH_TEMPLATE.format(service_name=service_name)
        
        new_content = (
            content[:insertion_point] + 
            "\n" + 
            "\n".join(imports_to_add) + 
            health_code + 
            content[insertion_point:]
        )
        
        # Write back to file
        with open(main_py, 'w') as f:
            f.write(new_content)
        
        print(f"Added health endpoints to {service_name}")
    else:
        print(f"Could not find FastAPI app in {service_name}, skipping")

def main():
    """Main function to add health endpoints to all services."""
    # Get the project root directory
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    services_dir = project_root / "services"
    
    if not services_dir.exists():
        print("Services directory not found!")
        sys.exit(1)
    
    # List of services to update
    services = [
        "llm_service",
        "speech_service", 
        "memory_service",
        "knowledge_service",
        "search_service",
        "avatar_service",
        "aura_web_server",
        "docker_mcp_integration"
    ]
    
    print("Adding health check endpoints to AURA services...")
    
    for service_name in services:
        service_path = services_dir / service_name
        if service_path.exists():
            print(f"Processing {service_name}...")
            add_health_endpoints_to_service(service_path, service_name)
        else:
            print(f"Service directory not found: {service_name}")
    
    print("\nHealth endpoint addition completed!")
    print("\nNext steps:")
    print("1. Review the added health endpoints in each service")
    print("2. Customize the check_service_health() and check_dependencies() functions for each service")
    print("3. Add psutil to requirements.txt for each service if not already present")
    print("4. Test the health endpoints: curl http://localhost:<port>/health")

if __name__ == "__main__":
    main()