#!/usr/bin/env python3
"""
AURA Debug Tools
Debugging utilities and profiling tools for development
"""

import asyncio
import sys
import time
import traceback
import psutil
import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
import cProfile
import pstats
from functools import wraps
import logging

# Add core modules to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core_modules.system_manager import get_system_manager
from core_modules.service_monitor import get_service_monitor
from core_modules.error_handler import get_error_handler

class PerformanceProfiler:
    """Performance profiling utilities"""
    
    def __init__(self):
        self.profiles: Dict[str, cProfile.Profile] = {}
        self.timings: Dict[str, List[float]] = {}
    
    def start_profile(self, name: str):
        """Start profiling a section of code"""
        profile = cProfile.Profile()
        profile.enable()
        self.profiles[name] = profile
        return profile
    
    def stop_profile(self, name: str) -> Optional[pstats.Stats]:
        """Stop profiling and return stats"""
        if name not in self.profiles:
            return None
        
        profile = self.profiles[name]
        profile.disable()
        
        stats = pstats.Stats(profile)
        return stats
    
    def save_profile(self, name: str, filename: str):
        """Save profile to file"""
        if name not in self.profiles:
            return False
        
        stats = self.stop_profile(name)
        if stats:
            stats.dump_stats(filename)
            return True
        return False
    
    def time_function(self, func_name: str = None):
        """Decorator to time function execution"""
        def decorator(func):
            name = func_name or func.__name__
            
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = await func(*args, **kwargs)
                    return result
                finally:
                    duration = time.time() - start_time
                    self.record_timing(name, duration)
            
            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = func(*args, **kwargs)
                    return result
                finally:
                    duration = time.time() - start_time
                    self.record_timing(name, duration)
            
            return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
        return decorator
    
    def record_timing(self, name: str, duration: float):
        """Record timing for a named operation"""
        if name not in self.timings:
            self.timings[name] = []
        self.timings[name].append(duration)
    
    def get_timing_stats(self, name: str) -> Dict[str, float]:
        """Get timing statistics for a named operation"""
        if name not in self.timings or not self.timings[name]:
            return {}
        
        timings = self.timings[name]
        return {
            "count": len(timings),
            "total": sum(timings),
            "average": sum(timings) / len(timings),
            "min": min(timings),
            "max": max(timings),
            "last": timings[-1]
        }
    
    def get_all_timing_stats(self) -> Dict[str, Dict[str, float]]:
        """Get timing statistics for all operations"""
        return {name: self.get_timing_stats(name) for name in self.timings}

class SystemDebugger:
    """System debugging utilities"""
    
    def __init__(self):
        self.system_manager = get_system_manager()
        self.service_monitor = get_service_monitor()
        self.error_handler = get_error_handler()
        self.profiler = PerformanceProfiler()
    
    async def debug_system_state(self) -> Dict[str, Any]:
        """Get comprehensive system debug information"""
        debug_info = {
            "timestamp": datetime.now().isoformat(),
            "system_status": {},
            "service_health": {},
            "error_summary": {},
            "performance_stats": {},
            "resource_usage": {},
            "process_info": {}
        }
        
        try:
            # System status
            debug_info["system_status"] = self.system_manager.get_system_status()
            
            # Service health
            debug_info["service_health"] = {
                name: {
                    "status": health.status.value,
                    "response_time": health.response_time,
                    "error_count": health.error_count,
                    "last_error": health.last_error
                }
                for name, health in self.service_monitor.get_all_status().items()
            }
            
            # Error summary
            error_stats = self.error_handler.get_error_stats()
            recent_errors = self.error_handler.get_recent_errors(5)
            debug_info["error_summary"] = {
                "stats": error_stats,
                "recent_errors": [
                    {
                        "id": error.error_id,
                        "message": error.message,
                        "severity": error.context.severity.value,
                        "category": error.context.category.value
                    }
                    for error in recent_errors
                ]
            }
            
            # Performance stats
            debug_info["performance_stats"] = self.profiler.get_all_timing_stats()
            
            # Resource usage
            debug_info["resource_usage"] = self.get_resource_usage()
            
            # Process info
            debug_info["process_info"] = self.get_process_info()
            
        except Exception as e:
            debug_info["debug_error"] = str(e)
            debug_info["debug_traceback"] = traceback.format_exc()
        
        return debug_info
    
    def get_resource_usage(self) -> Dict[str, Any]:
        """Get system resource usage"""
        try:
            process = psutil.Process()
            
            return {
                "cpu_percent": process.cpu_percent(),
                "memory_info": {
                    "rss": process.memory_info().rss,
                    "vms": process.memory_info().vms,
                    "percent": process.memory_percent()
                },
                "open_files": len(process.open_files()),
                "connections": len(process.connections()),
                "threads": process.num_threads(),
                "system": {
                    "cpu_count": psutil.cpu_count(),
                    "memory_total": psutil.virtual_memory().total,
                    "memory_available": psutil.virtual_memory().available,
                    "disk_usage": {
                        "total": psutil.disk_usage('/').total,
                        "used": psutil.disk_usage('/').used,
                        "free": psutil.disk_usage('/').free
                    }
                }
            }
        except Exception as e:
            return {"error": str(e)}
    
    def get_process_info(self) -> Dict[str, Any]:
        """Get process information"""
        try:
            process = psutil.Process()
            
            return {
                "pid": process.pid,
                "ppid": process.ppid(),
                "name": process.name(),
                "status": process.status(),
                "create_time": process.create_time(),
                "cwd": process.cwd(),
                "cmdline": process.cmdline(),
                "environ": dict(process.environ()),
                "children": [
                    {
                        "pid": child.pid,
                        "name": child.name(),
                        "status": child.status()
                    }
                    for child in process.children(recursive=True)
                ]
            }
        except Exception as e:
            return {"error": str(e)}
    
    async def debug_service(self, service_name: str) -> Dict[str, Any]:
        """Debug a specific service"""
        debug_info = {
            "service_name": service_name,
            "timestamp": datetime.now().isoformat()
        }
        
        try:
            # Service health
            health = self.service_monitor.get_service_status(service_name)
            if health:
                debug_info["health"] = {
                    "status": health.status.value,
                    "last_check": health.last_check.isoformat(),
                    "response_time": health.response_time,
                    "error_count": health.error_count,
                    "success_count": health.success_count,
                    "last_error": health.last_error,
                    "metadata": health.metadata
                }
            
            # Circuit breaker status
            cb_status = self.service_monitor.get_circuit_breaker_status()
            if service_name in cb_status:
                debug_info["circuit_breaker"] = cb_status[service_name]
            
            # Try to get service-specific debug info
            debug_info["service_debug"] = await self.get_service_debug_info(service_name)
            
        except Exception as e:
            debug_info["error"] = str(e)
            debug_info["traceback"] = traceback.format_exc()
        
        return debug_info
    
    async def get_service_debug_info(self, service_name: str) -> Dict[str, Any]:
        """Get service-specific debug information"""
        try:
            # Try to call service debug endpoint
            service_config = self.service_monitor.services.get(service_name)
            if not service_config:
                return {"error": "Service not found"}
            
            import aiohttp
            async with aiohttp.ClientSession() as session:
                debug_url = f"{service_config['url']}/debug"
                async with session.get(debug_url, timeout=5) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        return {"error": f"Debug endpoint returned {response.status}"}
        
        except Exception as e:
            return {"error": str(e)}
    
    def trace_function_calls(self, func: Callable):
        """Decorator to trace function calls"""
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            func_name = f"{func.__module__}.{func.__name__}"
            print(f"🔍 TRACE: Entering {func_name}")
            start_time = time.time()
            
            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time
                print(f"✅ TRACE: Exiting {func_name} (took {duration:.3f}s)")
                return result
            except Exception as e:
                duration = time.time() - start_time
                print(f"❌ TRACE: Exception in {func_name} after {duration:.3f}s: {e}")
                raise
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            func_name = f"{func.__module__}.{func.__name__}"
            print(f"🔍 TRACE: Entering {func_name}")
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                print(f"✅ TRACE: Exiting {func_name} (took {duration:.3f}s)")
                return result
            except Exception as e:
                duration = time.time() - start_time
                print(f"❌ TRACE: Exception in {func_name} after {duration:.3f}s: {e}")
                raise
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper

class DebugCLI:
    """Command line interface for debug tools"""
    
    def __init__(self):
        self.debugger = SystemDebugger()
    
    async def run_command(self, command: str, args: List[str] = None):
        """Run a debug command"""
        args = args or []
        
        if command == "system":
            await self.debug_system(args)
        elif command == "service":
            await self.debug_service(args)
        elif command == "profile":
            await self.profile_system(args)
        elif command == "trace":
            await self.trace_calls(args)
        elif command == "monitor":
            await self.monitor_system(args)
        else:
            self.show_help()
    
    async def debug_system(self, args: List[str]):
        """Debug system state"""
        print("🔍 Collecting system debug information...")
        
        debug_info = await self.debugger.debug_system_state()
        
        if args and args[0] == "--json":
            print(json.dumps(debug_info, indent=2))
        else:
            self.print_debug_summary(debug_info)
        
        # Save to file
        debug_file = f"debug_system_{int(time.time())}.json"
        with open(debug_file, 'w') as f:
            json.dump(debug_info, f, indent=2)
        print(f"\n📄 Full debug info saved to: {debug_file}")
    
    async def debug_service(self, args: List[str]):
        """Debug specific service"""
        if not args:
            print("❌ Please specify a service name")
            return
        
        service_name = args[0]
        print(f"🔍 Debugging service: {service_name}")
        
        debug_info = await self.debugger.debug_service(service_name)
        
        if len(args) > 1 and args[1] == "--json":
            print(json.dumps(debug_info, indent=2))
        else:
            self.print_service_debug(debug_info)
    
    async def profile_system(self, args: List[str]):
        """Profile system performance"""
        duration = int(args[0]) if args else 30
        print(f"⚡ Profiling system for {duration} seconds...")
        
        profiler = self.debugger.profiler
        profiler.start_profile("system")
        
        # Run system operations for profiling
        start_time = time.time()
        while time.time() - start_time < duration:
            await self.debugger.system_manager.health_check()
            await asyncio.sleep(1)
        
        stats = profiler.stop_profile("system")
        if stats:
            stats.sort_stats('cumulative')
            stats.print_stats(20)  # Top 20 functions
            
            # Save profile
            profile_file = f"profile_{int(time.time())}.prof"
            stats.dump_stats(profile_file)
            print(f"\n📄 Profile saved to: {profile_file}")
    
    async def trace_calls(self, args: List[str]):
        """Trace function calls"""
        print("🔍 Function call tracing enabled")
        print("This would enable detailed function call tracing...")
        # Implementation would involve monkey-patching or using sys.settrace
    
    async def monitor_system(self, args: List[str]):
        """Monitor system in real-time"""
        interval = int(args[0]) if args else 5
        print(f"📊 Monitoring system (interval: {interval}s, Ctrl+C to stop)")
        
        try:
            while True:
                debug_info = await self.debugger.debug_system_state()
                
                # Clear screen
                print("\033[2J\033[H")
                
                # Print monitoring info
                print("=" * 60)
                print(f"AURA System Monitor - {datetime.now().strftime('%H:%M:%S')}")
                print("=" * 60)
                
                self.print_monitoring_summary(debug_info)
                
                await asyncio.sleep(interval)
        
        except KeyboardInterrupt:
            print("\n👋 Monitoring stopped")
    
    def print_debug_summary(self, debug_info: Dict[str, Any]):
        """Print debug information summary"""
        print("\n" + "=" * 60)
        print("           SYSTEM DEBUG SUMMARY")
        print("=" * 60)
        
        # System status
        if "system_status" in debug_info:
            status = debug_info["system_status"]
            print(f"System Running: {status.get('running', 'Unknown')}")
            print(f"Startup Complete: {status.get('startup_complete', 'Unknown')}")
            print(f"System Capability: {status.get('system_capability', 'Unknown')}")
        
        # Service health
        if "service_health" in debug_info:
            healthy_count = sum(1 for s in debug_info["service_health"].values() 
                              if s.get("status") == "healthy")
            total_count = len(debug_info["service_health"])
            print(f"Services: {healthy_count}/{total_count} healthy")
        
        # Errors
        if "error_summary" in debug_info:
            error_stats = debug_info["error_summary"].get("stats", {})
            total_errors = error_stats.get("total_errors", 0)
            print(f"Total Errors: {total_errors}")
        
        # Resource usage
        if "resource_usage" in debug_info:
            resources = debug_info["resource_usage"]
            if "memory_info" in resources:
                memory_mb = resources["memory_info"]["rss"] / 1024 / 1024
                print(f"Memory Usage: {memory_mb:.1f} MB")
        
        print("=" * 60)
    
    def print_service_debug(self, debug_info: Dict[str, Any]):
        """Print service debug information"""
        print(f"\n🔧 Service Debug: {debug_info.get('service_name', 'Unknown')}")
        print("-" * 40)
        
        if "health" in debug_info:
            health = debug_info["health"]
            print(f"Status: {health.get('status', 'Unknown')}")
            print(f"Response Time: {health.get('response_time', 'N/A')}")
            print(f"Error Count: {health.get('error_count', 0)}")
            if health.get('last_error'):
                print(f"Last Error: {health['last_error']}")
        
        if "circuit_breaker" in debug_info:
            cb = debug_info["circuit_breaker"]
            print(f"Circuit Breaker: {cb.get('state', 'Unknown')}")
            print(f"Failure Count: {cb.get('failure_count', 0)}")
    
    def print_monitoring_summary(self, debug_info: Dict[str, Any]):
        """Print real-time monitoring summary"""
        # System health indicator
        system_healthy = debug_info.get("system_status", {}).get("running", False)
        health_icon = "✅" if system_healthy else "❌"
        print(f"{health_icon} System Status: {'Healthy' if system_healthy else 'Unhealthy'}")
        
        # Service status
        if "service_health" in debug_info:
            print("\n🔧 Services:")
            for name, health in debug_info["service_health"].items():
                status = health.get("status", "unknown")
                icon = "✅" if status == "healthy" else "❌"
                response_time = health.get("response_time")
                rt_str = f" ({response_time*1000:.0f}ms)" if response_time else ""
                print(f"  {icon} {name:<20} {status}{rt_str}")
        
        # Resource usage
        if "resource_usage" in debug_info:
            resources = debug_info["resource_usage"]
            if "memory_info" in resources:
                memory_mb = resources["memory_info"]["rss"] / 1024 / 1024
                memory_percent = resources["memory_info"]["percent"]
                print(f"\n💾 Memory: {memory_mb:.1f} MB ({memory_percent:.1f}%)")
            
            cpu_percent = resources.get("cpu_percent", 0)
            print(f"🖥️  CPU: {cpu_percent:.1f}%")
    
    def show_help(self):
        """Show help information"""
        print("""
AURA Debug Tools

Commands:
  system [--json]           Debug system state
  service <name> [--json]   Debug specific service
  profile [duration]        Profile system performance
  trace                     Enable function call tracing
  monitor [interval]        Real-time system monitoring

Examples:
  python scripts/debug_tools.py system
  python scripts/debug_tools.py service llm_service
  python scripts/debug_tools.py profile 60
  python scripts/debug_tools.py monitor 10
        """)

async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="AURA Debug Tools")
    parser.add_argument("command", nargs="?", default="system",
                       help="Debug command to run")
    parser.add_argument("args", nargs="*", help="Additional arguments")
    
    args = parser.parse_args()
    
    cli = DebugCLI()
    
    try:
        await cli.run_command(args.command, args.args)
    except KeyboardInterrupt:
        print("\n👋 Debug session interrupted")
    except Exception as e:
        print(f"❌ Debug error: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())