#!/usr/bin/env python3
"""
AURA Development Server
Hot-reload development environment with debugging tools
"""

import asyncio
import os
import sys
import signal
import time
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Set
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import logging
import json
from datetime import datetime

# Add core modules to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core_modules.system_manager import get_system_manager
from core_modules.service_monitor import get_service_monitor
from core_modules.error_handler import get_error_handler

class AuraFileWatcher(FileSystemEventHandler):
    """File system watcher for hot-reload functionality"""
    
    def __init__(self, dev_server):
        self.dev_server = dev_server
        self.last_reload = 0
        self.reload_delay = 1.0  # Minimum delay between reloads
        
    def on_modified(self, event):
        """Handle file modification events"""
        if event.is_directory:
            return
        
        # Check if file should trigger reload
        if self.should_reload(event.src_path):
            current_time = time.time()
            if current_time - self.last_reload > self.reload_delay:
                self.last_reload = current_time
                asyncio.create_task(self.dev_server.handle_file_change(event.src_path))
    
    def should_reload(self, file_path: str) -> bool:
        """Check if file change should trigger reload"""
        file_path = Path(file_path)
        
        # Python files in core modules
        if file_path.suffix == '.py' and 'core_modules' in file_path.parts:
            return True
        
        # Configuration files
        if file_path.name in ['.env', 'docker-compose.yml'] or file_path.suffix in ['.yaml', '.yml']:
            return True
        
        # Web UI files
        if 'aura_web_ui/src' in str(file_path) and file_path.suffix in ['.ts', '.tsx', '.js', '.jsx', '.css']:
            return True
        
        return False

class AuraDevServer:
    """Development server with hot-reload and debugging tools"""
    
    def __init__(self):
        self.root_dir = Path(__file__).parent.parent
        self.system_manager = get_system_manager()
        self.service_monitor = get_service_monitor()
        self.error_handler = get_error_handler()
        
        # Development state
        self.running = False
        self.file_watcher = None
        self.observer = None
        self.reload_count = 0
        self.start_time = None
        
        # Process tracking
        self.processes: Dict[str, subprocess.Popen] = {}
        
        # Setup logging
        self.setup_logging()
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
    
    def setup_logging(self):
        """Setup development logging"""
        logging.basicConfig(
            level=logging.DEBUG,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler('dev_server.log')
            ]
        )
        self.logger = logging.getLogger("dev_server")
    
    def signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        self.logger.info(f"Received signal {signum}, shutting down...")
        asyncio.create_task(self.shutdown())
    
    async def start(self):
        """Start the development server"""
        self.logger.info("🚀 Starting AURA Development Server")
        self.start_time = datetime.now()
        self.running = True
        
        try:
            # Start file watching
            await self.start_file_watching()
            
            # Start web UI development server
            await self.start_web_ui_dev_server()
            
            # Start backend services
            await self.start_backend_services()
            
            # Start system monitoring
            await self.start_system_monitoring()
            
            self.logger.info("✅ Development server started successfully")
            self.print_dev_info()
            
            # Keep running
            while self.running:
                await asyncio.sleep(1)
                
        except Exception as e:
            self.logger.error(f"Failed to start development server: {e}")
            raise
    
    async def start_file_watching(self):
        """Start file system watching for hot-reload"""
        self.logger.info("👀 Starting file watcher...")
        
        self.file_watcher = AuraFileWatcher(self)
        self.observer = Observer()
        
        # Watch directories
        watch_dirs = [
            self.root_dir / "core_modules",
            self.root_dir / "aura_web_ui" / "src",
            self.root_dir / "config",
            self.root_dir  # For .env and docker-compose.yml
        ]
        
        for watch_dir in watch_dirs:
            if watch_dir.exists():
                self.observer.schedule(self.file_watcher, str(watch_dir), recursive=True)
                self.logger.debug(f"Watching: {watch_dir}")
        
        self.observer.start()
        self.logger.info("✅ File watcher started")
    
    async def start_web_ui_dev_server(self):
        """Start web UI development server with hot-reload"""
        web_ui_dir = self.root_dir / "aura_web_ui"
        
        if not web_ui_dir.exists():
            self.logger.warning("Web UI directory not found, skipping dev server")
            return
        
        self.logger.info("🌐 Starting Web UI development server...")
        
        try:
            # Check if npm is available
            subprocess.run(["npm", "--version"], check=True, capture_output=True)
            
            # Start Vite dev server
            process = subprocess.Popen(
                ["npm", "run", "dev"],
                cwd=web_ui_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            self.processes["web_ui_dev"] = process
            self.logger.info("✅ Web UI dev server started on http://localhost:5173")
            
        except subprocess.CalledProcessError:
            self.logger.error("Failed to start Web UI dev server - npm not available")
        except Exception as e:
            self.logger.error(f"Failed to start Web UI dev server: {e}")
    
    async def start_backend_services(self):
        """Start backend services in development mode"""
        self.logger.info("🔧 Starting backend services...")
        
        try:
            # Check if Docker is available
            subprocess.run(["docker", "--version"], check=True, capture_output=True)
            
            # Start services with development overrides
            env = os.environ.copy()
            env["COMPOSE_FILE"] = "docker-compose.yml:docker-compose.dev.yml"
            
            process = subprocess.Popen(
                ["docker-compose", "up", "-d"],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            # Wait for services to start
            await asyncio.sleep(5)
            
            self.logger.info("✅ Backend services started")
            
        except subprocess.CalledProcessError:
            self.logger.error("Failed to start backend services - Docker not available")
        except Exception as e:
            self.logger.error(f"Failed to start backend services: {e}")
    
    async def start_system_monitoring(self):
        """Start system monitoring"""
        self.logger.info("📊 Starting system monitoring...")
        
        try:
            await self.system_manager.startup()
            self.logger.info("✅ System monitoring started")
        except Exception as e:
            self.logger.error(f"Failed to start system monitoring: {e}")
    
    async def handle_file_change(self, file_path: str):
        """Handle file change events"""
        self.reload_count += 1
        file_path = Path(file_path)
        
        self.logger.info(f"🔄 File changed: {file_path.name} (reload #{self.reload_count})")
        
        try:
            if file_path.suffix == '.py':
                await self.handle_python_change(file_path)
            elif file_path.name in ['.env', 'docker-compose.yml']:
                await self.handle_config_change(file_path)
            elif 'aura_web_ui' in str(file_path):
                await self.handle_web_ui_change(file_path)
            
        except Exception as e:
            self.logger.error(f"Error handling file change: {e}")
    
    async def handle_python_change(self, file_path: Path):
        """Handle Python file changes"""
        self.logger.info(f"🐍 Reloading Python module: {file_path}")
        
        # For now, just log the change
        # In a full implementation, you might:
        # 1. Reload the specific module
        # 2. Restart affected services
        # 3. Run tests on the changed module
        
        # Run quick syntax check
        try:
            subprocess.run(
                ["python", "-m", "py_compile", str(file_path)],
                check=True,
                capture_output=True
            )
            self.logger.info("✅ Python syntax check passed")
        except subprocess.CalledProcessError as e:
            self.logger.error(f"❌ Python syntax error: {e}")
    
    async def handle_config_change(self, file_path: Path):
        """Handle configuration file changes"""
        self.logger.info(f"⚙️ Configuration changed: {file_path.name}")
        
        if file_path.name == '.env':
            self.logger.info("Environment variables changed - restart may be needed")
        elif file_path.name == 'docker-compose.yml':
            self.logger.info("Docker Compose configuration changed")
            # Could automatically restart services here
    
    async def handle_web_ui_change(self, file_path: Path):
        """Handle web UI file changes"""
        self.logger.info(f"🌐 Web UI file changed: {file_path.name}")
        # Vite handles hot-reload automatically
    
    def print_dev_info(self):
        """Print development server information"""
        print("\n" + "=" * 60)
        print("           AURA Development Server")
        print("=" * 60)
        print(f"Started: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Root Directory: {self.root_dir}")
        print()
        print("🌐 Web Interfaces:")
        print("  • Web UI (Dev):     http://localhost:5173")
        print("  • Web UI (Prod):    http://localhost:8090")
        print("  • Neo4j Browser:    http://localhost:7474")
        print()
        print("🔧 Development Tools:")
        print("  • Hot Reload:       ✅ Active")
        print("  • File Watching:    ✅ Active")
        print("  • System Monitor:   ✅ Active")
        print()
        print("📊 Monitoring:")
        print("  • Health Check:     python scripts/health_check.py")
        print("  • System Status:    python scripts/system_status.py")
        print("  • Run Tests:        python scripts/run_tests.py")
        print()
        print("🔥 Hot Commands:")
        print("  • Ctrl+C:           Shutdown")
        print("  • View Logs:        tail -f dev_server.log")
        print("=" * 60)
        print()
    
    async def shutdown(self):
        """Shutdown the development server"""
        self.logger.info("🛑 Shutting down development server...")
        self.running = False
        
        try:
            # Stop file watcher
            if self.observer:
                self.observer.stop()
                self.observer.join()
            
            # Stop processes
            for name, process in self.processes.items():
                self.logger.info(f"Stopping {name}...")
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
            
            # Stop system manager
            await self.system_manager.shutdown()
            
            # Stop Docker services
            try:
                subprocess.run(
                    ["docker-compose", "down"],
                    cwd=self.root_dir,
                    timeout=30
                )
            except Exception as e:
                self.logger.error(f"Error stopping Docker services: {e}")
            
            self.logger.info("✅ Development server shutdown complete")
            
        except Exception as e:
            self.logger.error(f"Error during shutdown: {e}")

class DevServerCLI:
    """Command line interface for development server"""
    
    def __init__(self):
        self.dev_server = AuraDevServer()
    
    async def run_command(self, command: str, args: List[str] = None):
        """Run a development command"""
        args = args or []
        
        if command == "start":
            await self.dev_server.start()
        
        elif command == "test":
            await self.run_tests(args)
        
        elif command == "lint":
            await self.run_linting()
        
        elif command == "format":
            await self.format_code()
        
        elif command == "health":
            await self.check_health()
        
        elif command == "logs":
            await self.show_logs(args)
        
        else:
            print(f"Unknown command: {command}")
            self.show_help()
    
    async def run_tests(self, args: List[str]):
        """Run tests"""
        cmd = ["python", "scripts/run_tests.py"] + args
        process = subprocess.Popen(cmd, cwd=self.dev_server.root_dir)
        process.wait()
    
    async def run_linting(self):
        """Run code linting"""
        cmd = ["python", "scripts/run_tests.py", "--lint"]
        process = subprocess.Popen(cmd, cwd=self.dev_server.root_dir)
        process.wait()
    
    async def format_code(self):
        """Format code"""
        cmd = ["python", "scripts/run_tests.py", "--format-code"]
        process = subprocess.Popen(cmd, cwd=self.dev_server.root_dir)
        process.wait()
    
    async def check_health(self):
        """Check system health"""
        cmd = ["python", "scripts/health_check.py"]
        process = subprocess.Popen(cmd, cwd=self.dev_server.root_dir)
        process.wait()
    
    async def show_logs(self, args: List[str]):
        """Show logs"""
        if args and args[0] in ["docker", "services"]:
            cmd = ["docker-compose", "logs", "-f"]
            if len(args) > 1:
                cmd.append(args[1])
        else:
            cmd = ["tail", "-f", "dev_server.log"]
        
        process = subprocess.Popen(cmd, cwd=self.dev_server.root_dir)
        try:
            process.wait()
        except KeyboardInterrupt:
            process.terminate()
    
    def show_help(self):
        """Show help information"""
        print("""
AURA Development Server

Commands:
  start                 Start development server with hot-reload
  test [args]          Run tests with optional arguments
  lint                 Run code linting
  format               Format code with black
  health               Check system health
  logs [docker|file]   Show logs (docker services or dev server)

Examples:
  python scripts/dev_server.py start
  python scripts/dev_server.py test --unit
  python scripts/dev_server.py logs docker llm_service
        """)

async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="AURA Development Server")
    parser.add_argument("command", nargs="?", default="start",
                       help="Command to run (start, test, lint, format, health, logs)")
    parser.add_argument("args", nargs="*", help="Additional arguments")
    
    args = parser.parse_args()
    
    cli = DevServerCLI()
    
    try:
        await cli.run_command(args.command, args.args)
    except KeyboardInterrupt:
        print("\n👋 Development server interrupted")
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    # Install required packages if not available
    try:
        import watchdog
    except ImportError:
        print("Installing watchdog for file watching...")
        subprocess.run([sys.executable, "-m", "pip", "install", "watchdog"])
        import watchdog
    
    asyncio.run(main())