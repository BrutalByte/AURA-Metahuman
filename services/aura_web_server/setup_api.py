"""
AURA Setup Wizard API
Provides backend endpoints for the setup wizard
"""

import asyncio
import subprocess
import os
import json
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
import aiohttp

from core_modules.configuration_manager import get_configuration_manager
from core_modules.structured_logging import get_structured_logger


# Request/Response Models
class EnvironmentCheckRequest(BaseModel):
    check_docker: bool = True
    check_gpu: bool = True
    check_network: bool = True


class ConfigurationRequest(BaseModel):
    template: str = "development"
    brave_api_key: Optional[str] = None
    hf_token: Optional[str] = None
    neo4j_password: Optional[str] = None
    enable_gpu: bool = False
    enable_voice: bool = True
    enable_search: bool = False


class ServiceInitRequest(BaseModel):
    configuration: Dict[str, Any]
    start_services: bool = True


class ValidationRequest(BaseModel):
    service: str
    key: str


# Setup API Router
setup_router = APIRouter(prefix="/api/v1/setup", tags=["setup"])
logger = get_structured_logger("setup_api", "aura_web_server")


@setup_router.get("/templates")
async def get_configuration_templates():
    """Get available configuration templates"""
    try:
        config_manager = get_configuration_manager()
        templates = config_manager.list_templates()
        
        return {
            "templates": templates,
            "default": "development"
        }
    except Exception as e:
        logger.error("Failed to get configuration templates", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to get templates")


@setup_router.post("/environment/check")
async def check_environment(request: EnvironmentCheckRequest):
    """Check system environment and requirements"""
    try:
        results = {}
        
        # Check Docker
        if request.check_docker:
            results["docker"] = await _check_docker()
        
        # Check GPU
        if request.check_gpu:
            results["gpu"] = await _check_gpu()
        
        # Check network connectivity
        if request.check_network:
            results["network"] = await _check_network()
        
        # Check system resources
        results["system"] = await _check_system_resources()
        
        # Check Python environment
        results["python"] = await _check_python_environment()
        
        return {
            "checks": results,
            "overall_status": _get_overall_status(results),
            "timestamp": asyncio.get_event_loop().time()
        }
        
    except Exception as e:
        logger.error("Environment check failed", error=str(e))
        raise HTTPException(status_code=500, detail="Environment check failed")


@setup_router.post("/config/validate")
async def validate_api_key(request: ValidationRequest):
    """Validate API keys"""
    try:
        if request.service == "brave":
            return await _validate_brave_api_key(request.key)
        elif request.service == "huggingface":
            return await _validate_huggingface_token(request.key)
        else:
            raise HTTPException(status_code=400, detail="Unsupported service")
            
    except Exception as e:
        logger.error("API key validation failed", 
                    service=request.service, error=str(e))
        raise HTTPException(status_code=500, detail="Validation failed")


@setup_router.post("/config/generate")
async def generate_configuration(request: ConfigurationRequest):
    """Generate configuration from template and user inputs"""
    try:
        config_manager = get_configuration_manager()
        
        # Generate base configuration from template
        base_config = config_manager.generate_config_from_template(request.template)
        
        # Apply user overrides
        overrides = {}
        
        # API keys
        if request.brave_api_key:
            overrides.setdefault("services", {}).setdefault("search_service", {})["brave_api_key"] = request.brave_api_key
            overrides["services"]["search_service"]["enabled"] = True
        
        if request.hf_token:
            overrides.setdefault("services", {}).setdefault("llm_service", {})["hf_token"] = request.hf_token
        
        if request.neo4j_password:
            overrides.setdefault("services", {}).setdefault("knowledge_service", {})["neo4j_password"] = request.neo4j_password
        
        # Feature flags
        if request.enable_gpu:
            overrides.setdefault("services", {}).setdefault("llm_service", {})["device"] = "cuda"
            overrides.setdefault("services", {}).setdefault("speech_service", {})["device"] = "cuda"
        
        if not request.enable_voice:
            overrides.setdefault("services", {}).setdefault("speech_service", {})["enabled"] = False
        
        if not request.enable_search:
            overrides.setdefault("services", {}).setdefault("search_service", {})["enabled"] = False
        
        # Merge configurations
        final_config = config_manager._deep_merge(base_config, overrides)
        
        # Validate configuration
        validation_result = config_manager.validate_configuration(final_config)
        
        # Generate environment file
        env_content = config_manager.generate_env_file(final_config, request.template)
        
        return {
            "configuration": final_config,
            "validation": {
                "is_valid": validation_result.is_valid,
                "errors": validation_result.errors,
                "warnings": validation_result.warnings,
                "suggestions": validation_result.suggestions
            },
            "env_file": env_content
        }
        
    except Exception as e:
        logger.error("Configuration generation failed", error=str(e))
        raise HTTPException(status_code=500, detail="Configuration generation failed")


@setup_router.post("/services/initialize")
async def initialize_services(request: ServiceInitRequest, background_tasks: BackgroundTasks):
    """Initialize AURA services"""
    try:
        config_manager = get_configuration_manager()
        
        # Save configuration
        config_saved = config_manager.save_config(
            request.configuration, 
            "aura_config.yaml"
        )
        
        if not config_saved:
            raise HTTPException(status_code=500, detail="Failed to save configuration")
        
        # Generate and save .env file
        env_content = config_manager.generate_env_file(request.configuration)
        env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
        
        try:
            with open(env_path, 'w') as f:
                f.write(env_content)
        except Exception as e:
            logger.warning("Failed to write .env file", error=str(e))
        
        if request.start_services:
            # Start services in background
            background_tasks.add_task(_start_docker_services)
        
        return {
            "status": "success",
            "message": "Services initialization started",
            "config_saved": True,
            "services_starting": request.start_services
        }
        
    except Exception as e:
        logger.error("Service initialization failed", error=str(e))
        raise HTTPException(status_code=500, detail="Service initialization failed")


@setup_router.get("/services/status")
async def get_services_status():
    """Get current status of AURA services"""
    try:
        # Check Docker services
        docker_status = await _get_docker_services_status()
        
        # Check service health
        health_status = await _get_services_health()
        
        return {
            "docker": docker_status,
            "health": health_status,
            "timestamp": asyncio.get_event_loop().time()
        }
        
    except Exception as e:
        logger.error("Failed to get services status", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to get services status")


@setup_router.post("/test/system")
async def test_system():
    """Run comprehensive system tests"""
    try:
        # Import and run the deployment validator
        from scripts.validate_deployment import DeploymentValidator
        
        async with DeploymentValidator() as validator:
            results = await validator.validate_all()
            
            return {
                "results": [
                    {
                        "name": r.name,
                        "status": r.status,
                        "message": r.message,
                        "duration": r.duration
                    }
                    for r in results
                ],
                "summary": {
                    "total": len(results),
                    "passed": sum(1 for r in results if r.status == "pass"),
                    "failed": sum(1 for r in results if r.status == "fail"),
                    "warnings": sum(1 for r in results if r.status == "warning")
                }
            }
            
    except Exception as e:
        logger.error("System test failed", error=str(e))
        raise HTTPException(status_code=500, detail="System test failed")


# Helper functions

async def _check_docker():
    """Check Docker installation and status"""
    try:
        # Check if Docker is installed
        result = subprocess.run(["docker", "--version"], 
                              capture_output=True, text=True)
        
        if result.returncode != 0:
            return {
                "status": "fail",
                "message": "Docker is not installed or not accessible",
                "suggestion": "Install Docker Desktop or Docker Engine"
            }
        
        # Check if Docker is running
        result = subprocess.run(["docker", "info"], 
                              capture_output=True, text=True)
        
        if result.returncode != 0:
            return {
                "status": "fail",
                "message": "Docker is installed but not running",
                "suggestion": "Start Docker Desktop or Docker daemon"
            }
        
        # Check Docker Compose
        result = subprocess.run(["docker-compose", "--version"], 
                              capture_output=True, text=True)
        
        if result.returncode != 0:
            return {
                "status": "warning",
                "message": "Docker Compose not found",
                "suggestion": "Install Docker Compose for easier service management"
            }
        
        return {
            "status": "pass",
            "message": "Docker is installed and running",
            "version": result.stdout.strip()
        }
        
    except Exception as e:
        return {
            "status": "fail",
            "message": f"Docker check failed: {str(e)}",
            "suggestion": "Ensure Docker is properly installed"
        }


async def _check_gpu():
    """Check GPU availability"""
    try:
        # Check NVIDIA GPU
        result = subprocess.run(["nvidia-smi"], 
                              capture_output=True, text=True)
        
        if result.returncode == 0:
            # Parse GPU info
            gpu_info = result.stdout
            return {
                "status": "pass",
                "message": "NVIDIA GPU detected",
                "details": gpu_info.split('\n')[8:12] if len(gpu_info.split('\n')) > 12 else ["GPU available"]
            }
        else:
            return {
                "status": "warning",
                "message": "No NVIDIA GPU detected",
                "suggestion": "GPU acceleration will not be available"
            }
            
    except FileNotFoundError:
        return {
            "status": "warning",
            "message": "nvidia-smi not found",
            "suggestion": "Install NVIDIA drivers for GPU acceleration"
        }
    except Exception as e:
        return {
            "status": "warning",
            "message": f"GPU check failed: {str(e)}",
            "suggestion": "GPU acceleration may not be available"
        }


async def _check_network():
    """Check network connectivity"""
    try:
        # Test internet connectivity
        async with aiohttp.ClientSession() as session:
            async with session.get("https://www.google.com", timeout=5) as response:
                if response.status == 200:
                    internet_status = {
                        "status": "pass",
                        "message": "Internet connectivity available"
                    }
                else:
                    internet_status = {
                        "status": "warning",
                        "message": "Limited internet connectivity"
                    }
    except:
        internet_status = {
            "status": "fail",
            "message": "No internet connectivity",
            "suggestion": "Check your network connection"
        }
    
    # Test local services
    local_services = {}
    test_ports = [8090, 8097, 7687, 19530]  # Web server, health monitor, Neo4j, Milvus
    
    for port in test_ports:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"http://localhost:{port}", timeout=2) as response:
                    local_services[f"port_{port}"] = "available"
        except:
            local_services[f"port_{port}"] = "unavailable"
    
    return {
        "internet": internet_status,
        "local_services": local_services
    }


async def _check_system_resources():
    """Check system resources"""
    try:
        import psutil
        
        # Memory
        memory = psutil.virtual_memory()
        memory_gb = memory.total / (1024**3)
        
        # CPU
        cpu_count = psutil.cpu_count()
        
        # Disk space
        disk = psutil.disk_usage('/')
        disk_free_gb = disk.free / (1024**3)
        
        status = "pass"
        warnings = []
        
        if memory_gb < 8:
            status = "warning"
            warnings.append("Less than 8GB RAM available")
        
        if cpu_count < 4:
            status = "warning"
            warnings.append("Less than 4 CPU cores available")
        
        if disk_free_gb < 20:
            status = "warning"
            warnings.append("Less than 20GB disk space available")
        
        return {
            "status": status,
            "memory_gb": round(memory_gb, 1),
            "cpu_cores": cpu_count,
            "disk_free_gb": round(disk_free_gb, 1),
            "warnings": warnings
        }
        
    except Exception as e:
        return {
            "status": "warning",
            "message": f"Resource check failed: {str(e)}"
        }


async def _check_python_environment():
    """Check Python environment"""
    try:
        import sys
        
        python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        
        # Check if we're in a virtual environment
        in_venv = hasattr(sys, 'real_prefix') or (
            hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix
        )
        
        status = "pass"
        warnings = []
        
        if sys.version_info < (3, 10):
            status = "warning"
            warnings.append("Python 3.10+ recommended")
        
        if not in_venv:
            warnings.append("Not running in virtual environment")
        
        return {
            "status": status,
            "version": python_version,
            "virtual_env": in_venv,
            "warnings": warnings
        }
        
    except Exception as e:
        return {
            "status": "warning",
            "message": f"Python check failed: {str(e)}"
        }


def _get_overall_status(results: Dict[str, Any]) -> str:
    """Get overall status from check results"""
    statuses = []
    
    for check_result in results.values():
        if isinstance(check_result, dict):
            if "status" in check_result:
                statuses.append(check_result["status"])
            else:
                # Handle nested results
                for nested_result in check_result.values():
                    if isinstance(nested_result, dict) and "status" in nested_result:
                        statuses.append(nested_result["status"])
    
    if "fail" in statuses:
        return "fail"
    elif "warning" in statuses:
        return "warning"
    else:
        return "pass"


async def _validate_brave_api_key(api_key: str) -> Dict[str, Any]:
    """Validate Brave Search API key"""
    try:
        async with aiohttp.ClientSession() as session:
            headers = {
                "Accept": "application/json",
                "X-Subscription-Token": api_key
            }
            
            async with session.get(
                "https://api.search.brave.com/res/v1/web/search",
                params={"q": "test", "count": 1},
                headers=headers,
                timeout=10
            ) as response:
                
                if response.status == 200:
                    return {
                        "valid": True,
                        "message": "Brave API key is valid"
                    }
                elif response.status == 401:
                    return {
                        "valid": False,
                        "error": "Invalid API key"
                    }
                else:
                    return {
                        "valid": False,
                        "error": f"API returned status {response.status}"
                    }
                    
    except Exception as e:
        return {
            "valid": False,
            "error": f"Validation failed: {str(e)}"
        }


async def _validate_huggingface_token(token: str) -> Dict[str, Any]:
    """Validate Hugging Face token"""
    try:
        async with aiohttp.ClientSession() as session:
            headers = {
                "Authorization": f"Bearer {token}"
            }
            
            async with session.get(
                "https://huggingface.co/api/whoami",
                headers=headers,
                timeout=10
            ) as response:
                
                if response.status == 200:
                    data = await response.json()
                    return {
                        "valid": True,
                        "message": f"Valid token for user: {data.get('name', 'unknown')}"
                    }
                elif response.status == 401:
                    return {
                        "valid": False,
                        "error": "Invalid token"
                    }
                else:
                    return {
                        "valid": False,
                        "error": f"API returned status {response.status}"
                    }
                    
    except Exception as e:
        return {
            "valid": False,
            "error": f"Validation failed: {str(e)}"
        }


async def _start_docker_services():
    """Start Docker services in background"""
    try:
        logger.info("Starting Docker services")
        
        # Change to project root directory
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        
        # Start services
        result = subprocess.run(
            ["docker-compose", "up", "-d"],
            cwd=project_root,
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            logger.info("Docker services started successfully")
        else:
            logger.error("Failed to start Docker services", 
                        error=result.stderr)
            
    except Exception as e:
        logger.error("Error starting Docker services", error=str(e))


async def _get_docker_services_status():
    """Get Docker services status"""
    try:
        result = subprocess.run(
            ["docker-compose", "ps", "--format", "json"],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            # Parse JSON output
            services = []
            for line in result.stdout.strip().split('\n'):
                if line:
                    try:
                        service_info = json.loads(line)
                        services.append({
                            "name": service_info.get("Service"),
                            "status": service_info.get("State"),
                            "ports": service_info.get("Publishers", [])
                        })
                    except json.JSONDecodeError:
                        continue
            
            return {
                "status": "success",
                "services": services
            }
        else:
            return {
                "status": "error",
                "message": result.stderr
            }
            
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


async def _get_services_health():
    """Get services health status"""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get("http://localhost:8097/api/v1/health/status") as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        "status": "success",
                        "data": data
                    }
                else:
                    return {
                        "status": "error",
                        "message": f"Health service returned {response.status}"
                    }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }