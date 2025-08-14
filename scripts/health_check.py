#!/usr/bin/env python3
"""
Enhanced AURA Health Check Script
Uses the new comprehensive health monitoring system
"""

import asyncio
import sys
import json
import argparse
from pathlib import Path

# Add the core modules to the path
sys.path.insert(0, str(Path(__file__).parent.parent / "core_modules"))

from health_monitor.integration import HealthMonitorIntegration
from health_monitor.health_monitor import HealthMonitor
from health_monitor.models import HealthStatus

async def run_health_check(continuous: bool = False, interval: int = 30, json_output: bool = False):
    """Run health check using the new health monitoring system."""
    
    if continuous:
        print(f"Starting continuous AURA health monitoring (interval: {interval}s)")
        print("Press Ctrl+C to stop")
        print()
        
        try:
            # Set up health monitoring
            health_monitor = await HealthMonitorIntegration.setup_health_monitoring()
            
            # Run continuous monitoring
            while True:
                await asyncio.sleep(interval)
                
                # Clear screen and show current status
                print("\033[2J\033[H")
                summary = HealthMonitorIntegration.get_service_health_summary(health_monitor)
                print_health_summary(summary, json_output=False)
                
        except KeyboardInterrupt:
            print("\nHealth monitoring stopped.")
            await health_monitor.stop()
        
    else:
        # Single health check
        print("Running AURA health check...")
        
        # Validate service endpoints
        validation_results = await HealthMonitorIntegration.validate_service_endpoints()
        
        if json_output:
            output = {
                "timestamp": asyncio.get_event_loop().time(),
                "validation_results": validation_results,
                "accessible_services": sum(validation_results.values()),
                "total_services": len(validation_results)
            }
            print(json.dumps(output, indent=2))
        else:
            print_validation_results(validation_results)
        
        # Exit with error code if any services are inaccessible
        if not all(validation_results.values()):
            sys.exit(1)

def print_validation_results(results: dict):
    """Print service validation results in a formatted way."""
    print("=" * 60)
    print("           AURA Service Health Check")
    print("=" * 60)
    print()
    
    accessible_count = sum(results.values())
    total_count = len(results)
    
    print(f"Service Accessibility: {accessible_count}/{total_count} services accessible")
    print()
    
    print("Service Status:")
    print("-" * 40)
    
    for service_name, accessible in sorted(results.items()):
        status_icon = "✅" if accessible else "❌"
        status_text = "ACCESSIBLE" if accessible else "INACCESSIBLE"
        print(f"{status_icon} {service_name:<25} {status_text}")
    
    print()
    
    if accessible_count == total_count:
        print("✅ All services are accessible! AURA is ready to use.")
    else:
        inaccessible_services = [name for name, accessible in results.items() if not accessible]
        print("❌ Issues found:")
        for service in inaccessible_services:
            print(f"  • {service}: Service not responding")
        
        print("\nTroubleshooting steps:")
        print("  1. Check if Docker services are running: docker-compose ps")
        print("  2. View service logs: docker-compose logs <service_name>")
        print("  3. Restart services: docker-compose restart")
        print("  4. Check system resources: docker stats")
        print("  5. Verify service URLs in environment variables")
    
    print()
    print(f"Health check completed")

def print_health_summary(summary: dict, json_output: bool = False):
    """Print health monitoring summary."""
    if json_output:
        print(json.dumps(summary, indent=2))
        return
    
    print("=" * 60)
    print("           AURA System Health Monitor")
    print("=" * 60)
    print()
    
    # Overall status
    status_icon = {
        "healthy": "✅",
        "degraded": "⚠️",
        "unhealthy": "❌",
        "unknown": "❓"
    }.get(summary["status"], "❓")
    
    print(f"Overall Status: {status_icon} {summary['status'].upper()}")
    print(f"Last Updated: {summary.get('timestamp', 'Unknown')}")
    print()
    
    # Service summary
    print(f"Services: {summary['healthy']} healthy, {summary['degraded']} degraded, {summary['unhealthy']} unhealthy")
    print()
    
    # Individual services
    print("Service Details:")
    print("-" * 50)
    
    for service_name, service_info in summary.get("services", {}).items():
        status = service_info["status"]
        status_icon = {
            "healthy": "✅",
            "degraded": "⚠️", 
            "unhealthy": "❌",
            "unknown": "❓"
        }.get(status, "❓")
        
        response_time = service_info.get("response_time")
        response_str = f"{response_time:.0f}ms" if response_time else "N/A"
        
        print(f"{status_icon} {service_name:<25} {status:<10} {response_str}")
        
        if service_info.get("error_count", 0) > 0:
            print(f"   Errors: {service_info['error_count']}")

async def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="AURA Enhanced Health Check")
    parser.add_argument("--continuous", "-c", action="store_true",
                       help="Run continuous monitoring")
    parser.add_argument("--interval", "-i", type=int, default=30,
                       help="Monitoring interval in seconds (default: 30)")
    parser.add_argument("--json", "-j", action="store_true",
                       help="Output results in JSON format")
    parser.add_argument("--validate-only", "-v", action="store_true",
                       help="Only validate service endpoints, don't start monitoring")
    
    args = parser.parse_args()
    
    try:
        if args.validate_only:
            # Just validate endpoints
            validation_results = await HealthMonitorIntegration.validate_service_endpoints()
            
            if args.json:
                print(json.dumps(validation_results, indent=2))
            else:
                print_validation_results(validation_results)
            
            # Exit with error if any services are inaccessible
            if not all(validation_results.values()):
                sys.exit(1)
        else:
            # Run full health check
            await run_health_check(args.continuous, args.interval, args.json)
            
    except KeyboardInterrupt:
        print("\nHealth check interrupted.")
        sys.exit(1)
    except Exception as e:
        print(f"Error running health check: {e}")
        if not args.json:
            import traceback
            traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())