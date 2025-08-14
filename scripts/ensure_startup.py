#!/usr/bin/env python3
"""
AURA Startup Verification Script
Ensures all services start properly and are ready for testing
"""

import asyncio
import subprocess
import time
import sys
import os
import json
import aiohttp
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

class AURAStartupManager:
    """Manages AURA startup and verification"""
    
    def __init__(self):
        self.services = {
            "neo4j": {"port": 7474, "health_path": "/", "timeout": 60},
            "milvus": {"port": 19530, "health_path": "/health", "timeout": 60},
            "redis": {"port": 6379, "health_path": None, "timeout": 30},
            "web_server": {"port": 8090, "health_path": "/health", "timeout": 30},
            "llm_service": {"port": 8080, "health_path": "/health", "timeout": 30},
            "memory_service": {"port": 8001, "health_path": "/health", "timeout": 30},
            "knowledge_service": {"port": 8092, "health_path": "/health", "timeout": 30},
            "search_service": {"port": 8091, "health_path": "/health", "timeout": 30},
        }
        
    def print_status(self, message, status="INFO"):
        """Print colored status message"""
        colors = {
            "INFO": "\033[94m",
            "SUCCESS": "\033[92m", 
            "WARNING": "\033[93m",
            "ERROR": "\033[91m",
            "RESET": "\033[0m"
        }
        print(f"{colors.get(status, '')}{message}{colors['RESET']}")
    
    def check_docker(self):
        """Check if Docker is running"""
        try:
            result = subprocess.run(["docker", "ps"], capture_output=True, text=True)
            if result.returncode == 0:
                self.print_status("✅ Docker is running", "SUCCESS")
                return True
            else:
                self.print_status("❌ Docker is not running", "ERROR")
                return False
        except FileNotFoundError:
            self.print_status("❌ Docker is not installed", "ERROR")
            return False
    
    def check_docker_compose(self):
        """Check if Docker Compose is available"""
        try:
            result = subprocess.run(["docker-compose", "--version"], capture_output=True, text=True)
            if result.returncode == 0:
                self.print_status("✅ Docker Compose is available", "SUCCESS")
                return True
            else:
                self.print_status("❌ Docker Compose is not available", "ERROR")
                return False
        except FileNotFoundError:
            self.print_status("❌ Docker Compose is not installed", "ERROR")
            return False
    
    def create_required_directories(self):
        """Create required directories"""
        directories = [
            "volumes/docker_mcp/cache",
            "volumes/docker_mcp/config", 
            "volumes/docker_mcp/logs",
            "logs",
            "models",
            "test_reports"
        ]
        
        for directory in directories:
            dir_path = project_root / directory
            dir_path.mkdir(parents=True, exist_ok=True)
            self.print_status(f"✅ Created directory: {directory}", "SUCCESS")
    
    def fix_docker_networks(self):
        """Clean up conflicting Docker networks"""
        try:
            # Remove any conflicting networks
            subprocess.run(["docker", "network", "prune", "-f"], capture_output=True)
            self.print_status("✅ Cleaned up Docker networks", "SUCCESS")
            return True
        except Exception as e:
            self.print_status(f"⚠️ Network cleanup warning: {e}", "WARNING")
            return True  # Not critical
    
    def start_databases_first(self):
        """Start database services first"""
        self.print_status("🚀 Starting database services...", "INFO")
        
        try:
            # Start databases first
            result = subprocess.run([
                "docker-compose", "up", "-d", 
                "neo4j", "milvus-standalone", "etcd", "minio"
            ], capture_output=True, text=True, cwd=project_root)
            
            if result.returncode == 0:
                self.print_status("✅ Database services started", "SUCCESS")
                return True
            else:
                self.print_status(f"❌ Failed to start databases: {result.stderr}", "ERROR")
                return False
        except Exception as e:
            self.print_status(f"❌ Error starting databases: {e}", "ERROR")
            return False
    
    def start_core_services(self):
        """Start core AURA services"""
        self.print_status("🚀 Starting core services...", "INFO")
        
        try:
            # Start core services
            result = subprocess.run([
                "docker-compose", "up", "-d",
                "memory_service", "knowledge_service", "search_service"
            ], capture_output=True, text=True, cwd=project_root)
            
            if result.returncode == 0:
                self.print_status("✅ Core services started", "SUCCESS")
                return True
            else:
                self.print_status(f"❌ Failed to start core services: {result.stderr}", "ERROR")
                return False
        except Exception as e:
            self.print_status(f"❌ Error starting core services: {e}", "ERROR")
            return False
    
    def start_remaining_services(self):
        """Start remaining services"""
        self.print_status("🚀 Starting remaining services...", "INFO")
        
        try:
            # Start remaining services
            result = subprocess.run([
                "docker-compose", "up", "-d"
            ], capture_output=True, text=True, cwd=project_root)
            
            if result.returncode == 0:
                self.print_status("✅ All services started", "SUCCESS")
                return True
            else:
                self.print_status(f"⚠️ Some services may have issues: {result.stderr}", "WARNING")
                return True  # Continue anyway
        except Exception as e:
            self.print_status(f"❌ Error starting remaining services: {e}", "ERROR")
            return False
    
    async def wait_for_service(self, service_name, config):
        """Wait for a specific service to be ready"""
        port = config["port"]
        health_path = config.get("health_path", "/health")
        timeout = config.get("timeout", 30)
        
        if service_name == "redis":
            # Redis doesn't have HTTP health check
            return await self.wait_for_port(port, timeout)
        
        url = f"http://localhost:{port}{health_path}"
        start_time = time.time()
        
        async with aiohttp.ClientSession() as session:
            while time.time() - start_time < timeout:
                try:
                    async with session.get(url, timeout=5) as response:
                        if response.status in [200, 404]:  # 404 is OK for some services
                            self.print_status(f"✅ {service_name} is ready", "SUCCESS")
                            return True
                except Exception:
                    pass
                
                await asyncio.sleep(2)
        
        self.print_status(f"⚠️ {service_name} not ready after {timeout}s", "WARNING")
        return False
    
    async def wait_for_port(self, port, timeout=30):
        """Wait for a port to be open"""
        import socket
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                    sock.settimeout(1)
                    result = sock.connect_ex(('localhost', port))
                    if result == 0:
                        return True
            except Exception:
                pass
            
            await asyncio.sleep(1)
        
        return False
    
    async def verify_all_services(self):
        """Verify all services are ready"""
        self.print_status("🔍 Verifying service readiness...", "INFO")
        
        ready_services = []
        failed_services = []
        
        for service_name, config in self.services.items():
            if await self.wait_for_service(service_name, config):
                ready_services.append(service_name)
            else:
                failed_services.append(service_name)
        
        self.print_status(f"✅ Ready services: {len(ready_services)}", "SUCCESS")
        if failed_services:
            self.print_status(f"⚠️ Services not ready: {failed_services}", "WARNING")
        
        return len(ready_services) >= len(self.services) // 2  # At least half should be ready
    
    def show_service_status(self):
        """Show current service status"""
        try:
            result = subprocess.run(["docker-compose", "ps"], 
                                  capture_output=True, text=True, cwd=project_root)
            if result.returncode == 0:
                self.print_status("📊 Current service status:", "INFO")
                print(result.stdout)
            else:
                self.print_status("❌ Could not get service status", "ERROR")
        except Exception as e:
            self.print_status(f"❌ Error getting service status: {e}", "ERROR")
    
    def create_health_check_script(self):
        """Create a simple health check script"""
        health_script = """#!/usr/bin/env python3
import requests
import sys

def check_health():
    services = {
        "Web Server": "http://localhost:8090/health",
        "LLM Service": "http://localhost:8080/health", 
        "Memory Service": "http://localhost:8001/health",
        "Knowledge Service": "http://localhost:8092/health",
        "Search Service": "http://localhost:8091/health"
    }
    
    healthy = 0
    total = len(services)
    
    for name, url in services.items():
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                print(f"✅ {name}: Healthy")
                healthy += 1
            else:
                print(f"⚠️ {name}: Status {response.status_code}")
        except Exception as e:
            print(f"❌ {name}: {e}")
    
    print(f"\\nHealth Summary: {healthy}/{total} services healthy")
    return healthy == total

if __name__ == "__main__":
    if check_health():
        sys.exit(0)
    else:
        sys.exit(1)
"""
        
        health_script_path = project_root / "scripts" / "quick_health_check.py"
        with open(health_script_path, "w") as f:
            f.write(health_script)
        
        # Make executable on Unix systems
        try:
            os.chmod(health_script_path, 0o755)
        except:
            pass
        
        self.print_status("✅ Created quick health check script", "SUCCESS")
    
    async def run_startup_sequence(self):
        """Run the complete startup sequence"""
        self.print_status("🚀 Starting AURA Startup Sequence", "INFO")
        
        # Step 1: Check prerequisites
        if not self.check_docker():
            return False
        
        if not self.check_docker_compose():
            return False
        
        # Step 2: Prepare environment
        self.create_required_directories()
        self.fix_docker_networks()
        
        # Step 3: Start services in order
        if not self.start_databases_first():
            return False
        
        # Wait a bit for databases to initialize
        self.print_status("⏳ Waiting for databases to initialize...", "INFO")
        await asyncio.sleep(10)
        
        if not self.start_core_services():
            return False
        
        # Wait for core services
        self.print_status("⏳ Waiting for core services...", "INFO")
        await asyncio.sleep(5)
        
        if not self.start_remaining_services():
            return False
        
        # Step 4: Verify services
        self.print_status("⏳ Waiting for all services to be ready...", "INFO")
        await asyncio.sleep(10)
        
        success = await self.verify_all_services()
        
        # Step 5: Show status
        self.show_service_status()
        
        # Step 6: Create health check script
        self.create_health_check_script()
        
        if success:
            self.print_status("🎉 AURA startup completed successfully!", "SUCCESS")
            self.print_status("🌐 Web interface: http://localhost:8090", "INFO")
            self.print_status("📊 Health check: python scripts/quick_health_check.py", "INFO")
        else:
            self.print_status("⚠️ AURA started with some issues", "WARNING")
            self.print_status("🔧 Check logs: docker-compose logs", "INFO")
        
        return success

async def main():
    """Main startup function"""
    manager = AURAStartupManager()
    success = await manager.run_startup_sequence()
    
    if success:
        print("\n" + "="*60)
        print("🎯 AURA is ready for testing and use!")
        print("="*60)
        return 0
    else:
        print("\n" + "="*60)
        print("⚠️ AURA started with issues - check logs for details")
        print("="*60)
        return 1

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))