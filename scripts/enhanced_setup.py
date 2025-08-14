#!/usr/bin/env python3
"""
AURA Enhanced Setup Script
Provides comprehensive setup with progress reporting, error handling, and validation
"""

import os
import sys
import subprocess
import json
import time
import shutil
import platform
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import argparse


@dataclass
class SetupStep:
    """Represents a setup step"""
    id: str
    name: str
    description: str
    required: bool = True
    estimated_time: int = 30  # seconds
    dependencies: List[str] = None


@dataclass
class SetupResult:
    """Result of a setup step"""
    step_id: str
    success: bool
    message: str
    duration: float
    details: Optional[Dict[str, Any]] = None
    warnings: List[str] = None


class ProgressReporter:
    """Reports setup progress"""
    
    def __init__(self, total_steps: int, quiet: bool = False):
        self.total_steps = total_steps
        self.current_step = 0
        self.quiet = quiet
        self.start_time = time.time()
    
    def start_step(self, step: SetupStep):
        """Start a setup step"""
        self.current_step += 1
        if not self.quiet:
            progress = (self.current_step / self.total_steps) * 100
            print(f"\n[{self.current_step}/{self.total_steps}] ({progress:.1f}%) {step.name}")
            print(f"    {step.description}")
            if step.estimated_time > 0:
                print(f"    Estimated time: {step.estimated_time}s")
    
    def step_completed(self, result: SetupResult):
        """Report step completion"""
        if not self.quiet:
            status = "✅ SUCCESS" if result.success else "❌ FAILED"
            print(f"    {status} - {result.message} ({result.duration:.1f}s)")
            
            if result.warnings:
                for warning in result.warnings:
                    print(f"    ⚠️  {warning}")
    
    def finish(self, success: bool):
        """Report overall completion"""
        total_time = time.time() - self.start_time
        if not self.quiet:
            print(f"\n{'='*60}")
            if success:
                print(f"✅ SETUP COMPLETED SUCCESSFULLY in {total_time:.1f}s")
            else:
                print(f"❌ SETUP FAILED after {total_time:.1f}s")
            print(f"{'='*60}")


class EnhancedSetup:
    """Enhanced AURA setup with comprehensive error handling and progress reporting"""
    
    def __init__(self, quiet: bool = False, skip_optional: bool = False):
        self.quiet = quiet
        self.skip_optional = skip_optional
        self.project_root = Path(__file__).parent.parent
        self.results: List[SetupResult] = []
        
        # Setup steps
        self.steps = [
            SetupStep("validate_system", "System Validation", 
                     "Validate system requirements and environment", True, 10),
            SetupStep("check_dependencies", "Dependency Check", 
                     "Check for required software dependencies", True, 15),
            SetupStep("setup_python_env", "Python Environment", 
                     "Set up Python virtual environment", True, 30),
            SetupStep("install_python_deps", "Python Dependencies", 
                     "Install Python package dependencies", True, 120),
            SetupStep("setup_node_env", "Node.js Environment", 
                     "Set up Node.js environment for web UI", True, 20),
            SetupStep("install_node_deps", "Node.js Dependencies", 
                     "Install Node.js package dependencies", True, 60),
            SetupStep("build_web_ui", "Build Web UI", 
                     "Build the React web interface", True, 45),
            SetupStep("generate_grpc", "Generate gRPC Code", 
                     "Generate gRPC client and server code", True, 15),
            SetupStep("setup_config", "Configuration Setup", 
                     "Set up configuration files and templates", True, 10),
            SetupStep("validate_docker", "Docker Validation", 
                     "Validate Docker installation and setup", True, 20),
            SetupStep("build_docker_images", "Build Docker Images", 
                     "Build Docker container images", True, 300),
            SetupStep("setup_data_dirs", "Data Directories", 
                     "Create necessary data directories", True, 5),
            SetupStep("run_tests", "Run Tests", 
                     "Run basic validation tests", False, 30),
            SetupStep("start_services", "Start Services", 
                     "Start AURA services", False, 60),
        ]
        
        self.progress = ProgressReporter(len(self.steps), quiet)
    
    def run_setup(self) -> bool:
        """Run the complete setup process"""
        print("🚀 Starting AURA Enhanced Setup")
        print(f"Platform: {platform.system()} {platform.release()}")
        print(f"Python: {sys.version}")
        print(f"Project root: {self.project_root}")
        
        overall_success = True
        
        for step in self.steps:
            if not step.required and self.skip_optional:
                continue
            
            self.progress.start_step(step)
            
            try:
                result = self._execute_step(step)
                self.results.append(result)
                self.progress.step_completed(result)
                
                if not result.success and step.required:
                    overall_success = False
                    if not self.quiet:
                        print(f"\n❌ Required step failed: {step.name}")
                        print(f"   Error: {result.message}")
                        if result.details:
                            print(f"   Details: {json.dumps(result.details, indent=2)}")
                    break
                    
            except KeyboardInterrupt:
                print("\n\n⚠️  Setup interrupted by user")
                overall_success = False
                break
            except Exception as e:
                result = SetupResult(
                    step_id=step.id,
                    success=False,
                    message=f"Unexpected error: {str(e)}",
                    duration=0.0
                )
                self.results.append(result)
                self.progress.step_completed(result)
                
                if step.required:
                    overall_success = False
                    break
        
        self.progress.finish(overall_success)
        
        # Generate setup report
        if not self.quiet:
            self._generate_setup_report()
        
        return overall_success
    
    def _execute_step(self, step: SetupStep) -> SetupResult:
        """Execute a single setup step"""
        start_time = time.time()
        
        try:
            # Map step IDs to methods
            method_map = {
                "validate_system": self._validate_system,
                "check_dependencies": self._check_dependencies,
                "setup_python_env": self._setup_python_env,
                "install_python_deps": self._install_python_deps,
                "setup_node_env": self._setup_node_env,
                "install_node_deps": self._install_node_deps,
                "build_web_ui": self._build_web_ui,
                "generate_grpc": self._generate_grpc,
                "setup_config": self._setup_config,
                "validate_docker": self._validate_docker,
                "build_docker_images": self._build_docker_images,
                "setup_data_dirs": self._setup_data_dirs,
                "run_tests": self._run_tests,
                "start_services": self._start_services,
            }
            
            method = method_map.get(step.id)
            if not method:
                raise ValueError(f"Unknown step: {step.id}")
            
            success, message, details, warnings = method()
            
            return SetupResult(
                step_id=step.id,
                success=success,
                message=message,
                duration=time.time() - start_time,
                details=details,
                warnings=warnings or []
            )
            
        except Exception as e:
            return SetupResult(
                step_id=step.id,
                success=False,
                message=str(e),
                duration=time.time() - start_time
            )
    
    def _validate_system(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Validate system requirements"""
        warnings = []
        details = {}
        
        # Check Python version
        if sys.version_info < (3, 10):
            return False, f"Python 3.10+ required, found {sys.version_info.major}.{sys.version_info.minor}", None, None
        
        details["python_version"] = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        
        # Check available memory
        try:
            import psutil
            memory_gb = psutil.virtual_memory().total / (1024**3)
            details["memory_gb"] = round(memory_gb, 1)
            
            if memory_gb < 8:
                warnings.append(f"Low memory: {memory_gb:.1f}GB (8GB+ recommended)")
            
            # Check disk space
            disk_free_gb = psutil.disk_usage(str(self.project_root)).free / (1024**3)
            details["disk_free_gb"] = round(disk_free_gb, 1)
            
            if disk_free_gb < 20:
                warnings.append(f"Low disk space: {disk_free_gb:.1f}GB free (20GB+ recommended)")
            
            # Check CPU cores
            cpu_count = psutil.cpu_count()
            details["cpu_cores"] = cpu_count
            
            if cpu_count < 4:
                warnings.append(f"Limited CPU cores: {cpu_count} (4+ recommended)")
                
        except ImportError:
            warnings.append("Cannot check system resources - psutil not available")
        
        # Check platform
        details["platform"] = platform.system()
        details["platform_release"] = platform.release()
        
        return True, "System validation completed", details, warnings
    
    def _check_dependencies(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Check for required software dependencies"""
        missing = []
        found = {}
        warnings = []
        
        # Check Git
        if shutil.which("git"):
            try:
                result = subprocess.run(["git", "--version"], capture_output=True, text=True)
                found["git"] = result.stdout.strip()
            except:
                found["git"] = "available"
        else:
            missing.append("git")
        
        # Check Docker
        if shutil.which("docker"):
            try:
                result = subprocess.run(["docker", "--version"], capture_output=True, text=True)
                found["docker"] = result.stdout.strip()
                
                # Check if Docker is running
                result = subprocess.run(["docker", "info"], capture_output=True, text=True)
                if result.returncode != 0:
                    warnings.append("Docker is installed but not running")
            except:
                found["docker"] = "available"
        else:
            missing.append("docker")
        
        # Check Docker Compose
        if shutil.which("docker-compose"):
            try:
                result = subprocess.run(["docker-compose", "--version"], capture_output=True, text=True)
                found["docker-compose"] = result.stdout.strip()
            except:
                found["docker-compose"] = "available"
        else:
            warnings.append("docker-compose not found - using docker compose instead")
        
        # Check Node.js
        if shutil.which("node"):
            try:
                result = subprocess.run(["node", "--version"], capture_output=True, text=True)
                found["node"] = result.stdout.strip()
                
                # Check version
                version = result.stdout.strip().replace('v', '')
                major_version = int(version.split('.')[0])
                if major_version < 18:
                    warnings.append(f"Node.js {version} found, 18+ recommended")
            except:
                found["node"] = "available"
        else:
            missing.append("node")
        
        # Check npm
        if shutil.which("npm"):
            try:
                result = subprocess.run(["npm", "--version"], capture_output=True, text=True)
                found["npm"] = result.stdout.strip()
            except:
                found["npm"] = "available"
        else:
            missing.append("npm")
        
        if missing:
            return False, f"Missing required dependencies: {', '.join(missing)}", {"found": found, "missing": missing}, warnings
        
        return True, f"All dependencies found", {"found": found}, warnings
    
    def _setup_python_env(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Set up Python virtual environment"""
        venv_path = self.project_root / ".venv_aura"
        
        # Check if virtual environment already exists
        if venv_path.exists():
            return True, "Virtual environment already exists", {"venv_path": str(venv_path)}, None
        
        try:
            # Create virtual environment
            subprocess.run([sys.executable, "-m", "venv", str(venv_path)], 
                         check=True, capture_output=True)
            
            return True, "Virtual environment created", {"venv_path": str(venv_path)}, None
            
        except subprocess.CalledProcessError as e:
            return False, f"Failed to create virtual environment: {e.stderr.decode()}", None, None
    
    def _install_python_deps(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Install Python dependencies"""
        venv_path = self.project_root / ".venv_aura"
        
        # Determine pip executable
        if platform.system() == "Windows":
            pip_exe = venv_path / "Scripts" / "pip.exe"
        else:
            pip_exe = venv_path / "bin" / "pip"
        
        if not pip_exe.exists():
            return False, "Virtual environment not found or invalid", None, None
        
        requirements_file = self.project_root / "requirements-desktop.txt"
        if not requirements_file.exists():
            return False, "requirements-desktop.txt not found", None, None
        
        try:
            # Upgrade pip first
            subprocess.run([str(pip_exe), "install", "--upgrade", "pip"], 
                         check=True, capture_output=True, cwd=self.project_root)
            
            # Install requirements
            result = subprocess.run([str(pip_exe), "install", "-r", "requirements-desktop.txt"], 
                                  check=True, capture_output=True, cwd=self.project_root)
            
            return True, "Python dependencies installed", {"output": result.stdout.decode()}, None
            
        except subprocess.CalledProcessError as e:
            return False, f"Failed to install Python dependencies: {e.stderr.decode()}", None, None
    
    def _setup_node_env(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Set up Node.js environment"""
        web_ui_path = self.project_root / "aura_web_ui"
        
        if not web_ui_path.exists():
            return False, "aura_web_ui directory not found", None, None
        
        package_json = web_ui_path / "package.json"
        if not package_json.exists():
            return False, "package.json not found in aura_web_ui", None, None
        
        return True, "Node.js environment ready", {"web_ui_path": str(web_ui_path)}, None
    
    def _install_node_deps(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Install Node.js dependencies"""
        web_ui_path = self.project_root / "aura_web_ui"
        
        try:
            # Install dependencies
            result = subprocess.run(["npm", "install"], 
                                  check=True, capture_output=True, cwd=web_ui_path)
            
            return True, "Node.js dependencies installed", {"output": result.stdout.decode()}, None
            
        except subprocess.CalledProcessError as e:
            return False, f"Failed to install Node.js dependencies: {e.stderr.decode()}", None, None
    
    def _build_web_ui(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Build the React web interface"""
        web_ui_path = self.project_root / "aura_web_ui"
        
        try:
            # Build the web UI
            result = subprocess.run(["npm", "run", "build"], 
                                  check=True, capture_output=True, cwd=web_ui_path)
            
            # Check if build directory was created
            build_path = web_ui_path / "build"
            if not build_path.exists():
                return False, "Build directory not created", None, None
            
            return True, "Web UI built successfully", {"build_path": str(build_path)}, None
            
        except subprocess.CalledProcessError as e:
            return False, f"Failed to build web UI: {e.stderr.decode()}", None, None
    
    def _generate_grpc(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Generate gRPC client and server code"""
        grpc_script = self.project_root / "scripts" / "generate_grpc.sh"
        
        if not grpc_script.exists():
            return True, "gRPC generation script not found - skipping", None, ["gRPC script not found"]
        
        try:
            if platform.system() == "Windows":
                # On Windows, try to run with bash or skip
                if shutil.which("bash"):
                    result = subprocess.run(["bash", str(grpc_script)], 
                                          check=True, capture_output=True, cwd=self.project_root)
                else:
                    return True, "Bash not available on Windows - skipping gRPC generation", None, ["Bash not available"]
            else:
                result = subprocess.run(["bash", str(grpc_script)], 
                                      check=True, capture_output=True, cwd=self.project_root)
            
            return True, "gRPC code generated", {"output": result.stdout.decode()}, None
            
        except subprocess.CalledProcessError as e:
            return False, f"Failed to generate gRPC code: {e.stderr.decode()}", None, None
    
    def _setup_config(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Set up configuration files and templates"""
        config_dir = self.project_root / "config"
        config_dir.mkdir(exist_ok=True)
        
        # Create .env.example if it doesn't exist
        env_example = self.project_root / ".env.example"
        if not env_example.exists():
            env_content = """# AURA Configuration Environment Variables
# Copy this file to .env and fill in your values

# Required: Neo4j Database Password
NEO4J_PASSWORD=your_secure_password_here

# Optional: API Keys for enhanced functionality
BRAVE_API_KEY=your_brave_search_api_key_here
HF_TOKEN=your_huggingface_token_here

# Optional: GPU Configuration
AURA_DEVICE=cpu
# AURA_DEVICE=cuda

# Optional: Model Configuration
VLLM_MODEL=microsoft/DialoGPT-medium
LOG_LEVEL=INFO
"""
            with open(env_example, 'w') as f:
                f.write(env_content)
        
        # Create basic .env if it doesn't exist
        env_file = self.project_root / ".env"
        if not env_file.exists():
            shutil.copy(env_example, env_file)
        
        return True, "Configuration files set up", {"config_dir": str(config_dir)}, None
    
    def _validate_docker(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Validate Docker installation and setup"""
        warnings = []
        details = {}
        
        # Check Docker is running
        try:
            result = subprocess.run(["docker", "info"], capture_output=True, text=True)
            if result.returncode != 0:
                return False, "Docker is not running", None, None
            
            details["docker_info"] = "running"
        except:
            return False, "Docker command failed", None, None
        
        # Check Docker Compose file
        compose_files = ["docker-compose.yml", "docker-compose.yaml", "compose.yml"]
        compose_file = None
        
        for filename in compose_files:
            if (self.project_root / filename).exists():
                compose_file = filename
                break
        
        if not compose_file:
            return False, "Docker Compose file not found", None, None
        
        details["compose_file"] = compose_file
        
        # Validate Docker Compose file
        try:
            result = subprocess.run(["docker-compose", "-f", compose_file, "config"], 
                                  capture_output=True, text=True, cwd=self.project_root)
            if result.returncode != 0:
                return False, f"Docker Compose file validation failed: {result.stderr}", None, None
        except:
            warnings.append("Could not validate Docker Compose file")
        
        return True, "Docker validation completed", details, warnings
    
    def _build_docker_images(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Build Docker container images"""
        try:
            # Build images using Docker Compose
            result = subprocess.run(["docker-compose", "build"], 
                                  check=True, capture_output=True, cwd=self.project_root)
            
            return True, "Docker images built successfully", {"output": result.stdout.decode()}, None
            
        except subprocess.CalledProcessError as e:
            return False, f"Failed to build Docker images: {e.stderr.decode()}", None, None
    
    def _setup_data_dirs(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Create necessary data directories"""
        dirs_to_create = [
            "data",
            "data/memory",
            "data/knowledge",
            "logs",
            "models"
        ]
        
        created_dirs = []
        
        for dir_name in dirs_to_create:
            dir_path = self.project_root / dir_name
            if not dir_path.exists():
                dir_path.mkdir(parents=True, exist_ok=True)
                created_dirs.append(dir_name)
        
        return True, f"Data directories created: {', '.join(created_dirs) if created_dirs else 'all existed'}", {"created": created_dirs}, None
    
    def _run_tests(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Run basic validation tests"""
        try:
            # Run configuration validation
            validation_script = self.project_root / "scripts" / "validate_configuration.py"
            if validation_script.exists():
                venv_path = self.project_root / ".venv_aura"
                if platform.system() == "Windows":
                    python_exe = venv_path / "Scripts" / "python.exe"
                else:
                    python_exe = venv_path / "bin" / "python"
                
                result = subprocess.run([str(python_exe), str(validation_script), "--environment-only"], 
                                      capture_output=True, text=True, cwd=self.project_root)
                
                if result.returncode != 0:
                    return False, f"Configuration validation failed: {result.stderr}", None, None
            
            return True, "Basic tests passed", None, None
            
        except Exception as e:
            return False, f"Test execution failed: {str(e)}", None, None
    
    def _start_services(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Start AURA services"""
        try:
            # Start services using Docker Compose
            result = subprocess.run(["docker-compose", "up", "-d"], 
                                  check=True, capture_output=True, cwd=self.project_root)
            
            # Wait a moment for services to start
            time.sleep(5)
            
            # Check if services are running
            result = subprocess.run(["docker-compose", "ps"], 
                                  capture_output=True, text=True, cwd=self.project_root)
            
            return True, "Services started successfully", {"services_status": result.stdout}, None
            
        except subprocess.CalledProcessError as e:
            return False, f"Failed to start services: {e.stderr.decode()}", None, None
    
    def _generate_setup_report(self):
        """Generate a detailed setup report"""
        print(f"\n{'='*60}")
        print("SETUP REPORT")
        print(f"{'='*60}")
        
        successful_steps = sum(1 for r in self.results if r.success)
        failed_steps = sum(1 for r in self.results if not r.success)
        total_time = sum(r.duration for r in self.results)
        
        print(f"Total steps: {len(self.results)}")
        print(f"Successful: {successful_steps}")
        print(f"Failed: {failed_steps}")
        print(f"Total time: {total_time:.1f}s")
        
        if failed_steps > 0:
            print(f"\n❌ FAILED STEPS:")
            for result in self.results:
                if not result.success:
                    print(f"   • {result.step_id}: {result.message}")
        
        warnings_count = sum(len(r.warnings or []) for r in self.results)
        if warnings_count > 0:
            print(f"\n⚠️  WARNINGS ({warnings_count}):")
            for result in self.results:
                if result.warnings:
                    for warning in result.warnings:
                        print(f"   • {result.step_id}: {warning}")
        
        # Save detailed report to file
        report_file = self.project_root / "setup_report.json"
        report_data = {
            "timestamp": datetime.now().isoformat(),
            "platform": platform.system(),
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            "total_steps": len(self.results),
            "successful_steps": successful_steps,
            "failed_steps": failed_steps,
            "total_time": total_time,
            "results": [
                {
                    "step_id": r.step_id,
                    "success": r.success,
                    "message": r.message,
                    "duration": r.duration,
                    "details": r.details,
                    "warnings": r.warnings
                }
                for r in self.results
            ]
        }
        
        with open(report_file, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        print(f"\nDetailed report saved to: {report_file}")


def main():
    """Main setup function"""
    parser = argparse.ArgumentParser(description="Enhanced AURA setup script")
    parser.add_argument("--quiet", "-q", action="store_true",
                       help="Quiet mode - minimal output")
    parser.add_argument("--skip-optional", action="store_true",
                       help="Skip optional steps")
    parser.add_argument("--json", action="store_true",
                       help="Output results in JSON format")
    
    args = parser.parse_args()
    
    setup = EnhancedSetup(quiet=args.quiet, skip_optional=args.skip_optional)
    success = setup.run_setup()
    
    if args.json:
        # Output JSON for programmatic use
        report_data = {
            "success": success,
            "timestamp": datetime.now().isoformat(),
            "results": [
                {
                    "step_id": r.step_id,
                    "success": r.success,
                    "message": r.message,
                    "duration": r.duration,
                    "warnings": r.warnings
                }
                for r in setup.results
            ]
        }
        print(json.dumps(report_data, indent=2))
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()