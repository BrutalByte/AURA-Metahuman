#!/usr/bin/env python3
"""
AURA System Status Dashboard
Real-time system status monitoring and reporting
"""

import asyncio
import sys
import os
import json
from datetime import datetime
from pathlib import Path

# Add core modules to path
sys.path.append(str(Path(__file__).parent.parent))

try:
    from core_modules.system_manager import get_system_manager
    from core_modules.service_monitor import get_service_monitor
    from core_modules.graceful_degradation import get_degradation_manager
    from core_modules.error_handler import get_error_handler
except ImportError as e:
    print(f"❌ Error importing core modules: {e}")
    print("Make sure you're running this from the AURA root directory")
    sys.exit(1)

class SystemStatusDashboard:
    """Interactive system status dashboard"""
    
    def __init__(self):
        self.system_manager = get_system_manager()
        self.service_monitor = get_service_monitor()
        self.degradation_manager = get_degradation_manager()
        self.error_handler = get_error_handler()
    
    def clear_screen(self):
        """Clear terminal screen"""
        os.system('cls' if os.name == 'nt' else 'clear')
    
    def print_header(self):
        """Print dashboard header"""
        print("=" * 80)
        print("                    AURA System Status Dashboard")
        print("=" * 80)
        print(f"Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print()
    
    def print_system_overview(self, status):
        """Print system overview"""
        print("🖥️  SYSTEM OVERVIEW")
        print("-" * 40)
        
        # System health indicator
        if status['running'] and status['startup_complete']:
            if self.system_manager.is_healthy():
                print("✅ System Status: HEALTHY")
            else:
                print("⚠️  System Status: DEGRADED")
        else:
            print("❌ System Status: OFFLINE")
        
        print(f"   Startup Time: {status.get('startup_time', 'Unknown')}")
        print(f"   Capability Level: {status['system_capability'].upper()}")
        print()
    
    def print_service_status(self, status):
        """Print service status"""
        print("🔧 SERVICE STATUS")
        print("-" * 40)
        
        services = status['services']
        healthy_count = sum(1 for s in services.values() if s['status'] == 'healthy')
        total_count = len(services)
        
        print(f"Services: {healthy_count}/{total_count} healthy")
        print()
        
        for name, service in services.items():
            status_icon = "✅" if service['status'] == 'healthy' else "❌"
            response_time = f"{service['response_time']*1000:.0f}ms" if service['response_time'] else "N/A"
            
            print(f"{status_icon} {name:<20} {service['status']:<10} {response_time}")
            
            if service['last_error']:
                print(f"   └─ Error: {service['last_error']}")
        print()
    
    def print_feature_status(self, status):
        """Print feature status"""
        print("🎯 FEATURE STATUS")
        print("-" * 40)
        
        features = status['features']
        available_count = sum(1 for level in features.values() if level != 'offline')
        total_count = len(features)
        
        print(f"Features: {available_count}/{total_count} available")
        print()
        
        for name, level in features.items():
            if level == 'full':
                icon = "✅"
            elif level == 'reduced':
                icon = "⚠️ "
            elif level == 'minimal':
                icon = "🔶"
            else:
                icon = "❌"
            
            print(f"{icon} {name:<20} {level.upper()}")
        print()
    
    def print_error_statistics(self, status):
        """Print error statistics"""
        print("📊 ERROR STATISTICS")
        print("-" * 40)
        
        error_stats = status['error_statistics']
        print(f"Total Errors: {error_stats['total_errors']}")
        
        if error_stats['total_errors'] > 0:
            print("By Severity:")
            for severity, count in error_stats['by_severity'].items():
                if count > 0:
                    print(f"  {severity}: {count}")
            
            print("By Category:")
            for category, count in error_stats['by_category'].items():
                if count > 0:
                    print(f"  {category}: {count}")
        print()
    
    def print_user_notifications(self, status):
        """Print user notifications"""
        notifications = status.get('user_notifications', [])
        
        if notifications:
            print("📢 USER NOTIFICATIONS")
            print("-" * 40)
            for notification in notifications:
                print(f"⚠️  {notification}")
            print()
    
    def print_quick_actions(self):
        """Print available quick actions"""
        print("🚀 QUICK ACTIONS")
        print("-" * 40)
        print("  h - Full health check")
        print("  r - Restart monitoring")
        print("  e - Export reports")
        print("  c - Clear error history")
        print("  q - Quit dashboard")
        print()
    
    async def display_status(self):
        """Display current system status"""
        try:
            # Get comprehensive status
            status = await self.system_manager.health_check()
            
            # Clear screen and display
            self.clear_screen()
            self.print_header()
            self.print_system_overview(status)
            self.print_service_status(status)
            self.print_feature_status(status)
            self.print_error_statistics(status)
            self.print_user_notifications(status)
            self.print_quick_actions()
            
        except Exception as e:
            print(f"❌ Error getting system status: {e}")
    
    async def run_health_check(self):
        """Run comprehensive health check"""
        print("🔍 Running comprehensive health check...")
        
        try:
            # Check all services
            await self.service_monitor.check_all_services()
            
            # Update system capabilities
            await self.degradation_manager._evaluate_system_capabilities()
            
            print("✅ Health check complete")
            
        except Exception as e:
            print(f"❌ Health check failed: {e}")
        
        input("\nPress Enter to continue...")
    
    async def restart_monitoring(self):
        """Restart service monitoring"""
        print("🔄 Restarting service monitoring...")
        
        try:
            await self.service_monitor.stop_monitoring()
            await asyncio.sleep(1)
            await self.service_monitor.start_monitoring()
            
            print("✅ Monitoring restarted")
            
        except Exception as e:
            print(f"❌ Failed to restart monitoring: {e}")
        
        input("\nPress Enter to continue...")
    
    async def export_reports(self):
        """Export system reports"""
        print("📄 Exporting system reports...")
        
        try:
            # Create reports directory
            reports_dir = Path("reports")
            reports_dir.mkdir(exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Export health report
            health_report = self.service_monitor.export_health_report()
            health_file = reports_dir / f"health_report_{timestamp}.json"
            with open(health_file, 'w') as f:
                json.dump(health_report, f, indent=2)
            
            # Export capability report
            capability_report = self.degradation_manager.export_capability_report()
            capability_file = reports_dir / f"capability_report_{timestamp}.json"
            with open(capability_file, 'w') as f:
                json.dump(capability_report, f, indent=2)
            
            # Export system status
            system_status = self.system_manager.get_system_status()
            status_file = reports_dir / f"system_status_{timestamp}.json"
            with open(status_file, 'w') as f:
                json.dump(system_status, f, indent=2)
            
            print(f"✅ Reports exported to {reports_dir}")
            print(f"   - {health_file.name}")
            print(f"   - {capability_file.name}")
            print(f"   - {status_file.name}")
            
        except Exception as e:
            print(f"❌ Failed to export reports: {e}")
        
        input("\nPress Enter to continue...")
    
    def clear_error_history(self):
        """Clear error history"""
        print("🗑️  Clearing error history...")
        
        try:
            self.error_handler.clear_error_history()
            print("✅ Error history cleared")
            
        except Exception as e:
            print(f"❌ Failed to clear error history: {e}")
        
        input("\nPress Enter to continue...")
    
    async def interactive_mode(self):
        """Run interactive dashboard"""
        print("Starting AURA System Status Dashboard...")
        print("Press Ctrl+C to exit")
        
        try:
            while True:
                await self.display_status()
                
                # Get user input (with timeout)
                try:
                    print("Enter command (or wait 10s for auto-refresh): ", end='', flush=True)
                    
                    # Simple input with timeout simulation
                    import select
                    import sys
                    
                    if sys.platform != 'win32':
                        # Unix-like systems
                        ready, _, _ = select.select([sys.stdin], [], [], 10)
                        if ready:
                            command = sys.stdin.readline().strip().lower()
                        else:
                            command = ''
                    else:
                        # Windows - just use regular input for now
                        command = input().strip().lower()
                    
                    if command == 'q':
                        break
                    elif command == 'h':
                        await self.run_health_check()
                    elif command == 'r':
                        await self.restart_monitoring()
                    elif command == 'e':
                        await self.export_reports()
                    elif command == 'c':
                        self.clear_error_history()
                    # Auto-refresh on empty command or timeout
                    
                except KeyboardInterrupt:
                    break
                except Exception as e:
                    print(f"Error: {e}")
                    await asyncio.sleep(1)
        
        except KeyboardInterrupt:
            pass
        
        print("\nExiting dashboard...")
    
    async def single_status_check(self):
        """Single status check (non-interactive)"""
        await self.display_status()

async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="AURA System Status Dashboard")
    parser.add_argument('--interactive', '-i', action='store_true',
                       help='Run in interactive mode')
    parser.add_argument('--json', '-j', action='store_true',
                       help='Output status as JSON')
    parser.add_argument('--export', '-e', action='store_true',
                       help='Export reports and exit')
    
    args = parser.parse_args()
    
    dashboard = SystemStatusDashboard()
    
    try:
        if args.json:
            # JSON output mode
            status = await dashboard.system_manager.health_check()
            print(json.dumps(status, indent=2))
        
        elif args.export:
            # Export reports mode
            await dashboard.export_reports()
        
        elif args.interactive:
            # Interactive mode
            await dashboard.interactive_mode()
        
        else:
            # Single status check
            await dashboard.single_status_check()
    
    except Exception as e:
        print(f"❌ Dashboard error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())