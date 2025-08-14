#!/usr/bin/env python3
"""
CLI tool to test Docker socket detection functionality.
This can be run to verify Docker detection works in the current environment.
"""

import asyncio
import json
import sys
from pathlib import Path

# Add the service to the path
sys.path.insert(0, str(Path(__file__).parent))

from core.docker_environment import DockerEnvironmentManager
from core.docker_fallback import FallbackStrategy


async def main():
    """Main CLI function."""
    print("🐳 Docker MCP Integration - Socket Detection Test")
    print("=" * 60)
    
    try:
        # Create environment manager
        manager = DockerEnvironmentManager()
        
        print("📡 Initializing Docker environment detection...")
        status = await manager.initialize()
        
        print(f"\n✅ Initialization complete!")
        print(f"🏥 Health Status: {'✅ Healthy' if status.is_healthy else '❌ Unhealthy'}")
        print(f"🔧 Active Strategy: {status.active_strategy.value if status.active_strategy else 'None'}")
        
        # Primary environment info
        print(f"\n🎯 Primary Docker Environment:")
        if status.primary_environment:
            env = status.primary_environment
            print(f"   Socket Path: {env.socket_path}")
            print(f"   Socket Type: {env.socket_type.value}")
            print(f"   Available: {'✅ Yes' if env.is_available else '❌ No'}")
            if env.is_available:
                print(f"   Docker Version: {env.docker_version}")
                print(f"   API Version: {env.api_version}")
                print(f"   Platform: {env.platform}")
                print(f"   Architecture: {env.architecture}")
                print(f"   Swarm Mode: {'✅ Active' if env.is_swarm_mode else '❌ Inactive'}")
            else:
                print(f"   Error: {env.error_message}")
        else:
            print("   No primary environment detected")
        
        # Fallback environment info
        if status.fallback_environment and status.fallback_environment != status.primary_environment:
            print(f"\n🔄 Fallback Environment:")
            env = status.fallback_environment
            print(f"   Socket Path: {env.socket_path}")
            print(f"   Available: {'✅ Yes' if env.is_available else '❌ No'}")
            if not env.is_available:
                print(f"   Error: {env.error_message}")
        
        # Available fallback options
        print(f"\n🛠️  Available Fallback Options:")
        for i, option in enumerate(status.available_fallbacks, 1):
            status_icon = "✅" if option.is_available else "❌"
            print(f"   {i}. {status_icon} {option.strategy.value}")
            print(f"      Description: {option.description}")
            print(f"      Socket: {option.socket_path}")
            if not option.is_available and option.error_message:
                print(f"      Error: {option.error_message}")
        
        # Container context
        if status.container_context:
            print(f"\n📦 Container Context:")
            ctx = status.container_context
            print(f"   Running in Container: {'✅ Yes' if ctx.get('running_in_container') else '❌ No'}")
            if ctx.get('container_id'):
                print(f"   Container ID: {ctx['container_id']}")
            if ctx.get('container_name'):
                print(f"   Container Name: {ctx['container_name']}")
            if ctx.get('is_aura_service'):
                print(f"   AURA Service: {'✅ Yes' if ctx['is_aura_service'] else '❌ No'}")
            if ctx.get('aura_network'):
                print(f"   AURA Network: {ctx['aura_network']}")
            
            # Show mounted volumes
            volumes = ctx.get('mounted_volumes', [])
            if volumes:
                print(f"   Mounted Volumes: {len(volumes)}")
                for vol in volumes[:3]:  # Show first 3
                    print(f"     - {vol.get('source', 'N/A')} -> {vol.get('destination', 'N/A')}")
                if len(volumes) > 3:
                    print(f"     ... and {len(volumes) - 3} more")
        
        # Compatibility info
        if status.compatibility_info:
            print(f"\n🔍 Compatibility Information:")
            comp = status.compatibility_info
            if 'compatible' in comp:
                print(f"   Compatible: {'✅ Yes' if comp['compatible'] else '❌ No'}")
                if 'minimum_required' in comp:
                    print(f"   Minimum Required: {comp['minimum_required']}")
                if 'version' in comp:
                    print(f"   Current Version: {comp['version']}")
                
                # Show supported features
                features = comp.get('supported_features', {})
                if features:
                    print(f"   Supported Features:")
                    for feature, supported in features.items():
                        icon = "✅" if supported else "❌"
                        print(f"     {icon} {feature}")
        
        # Test connection
        print(f"\n🔌 Testing Connection...")
        test_result = await manager.test_connection()
        if test_result['success']:
            print(f"   ✅ Connection successful!")
            print(f"   Socket: {test_result.get('socket_path', 'N/A')}")
            print(f"   Version: {test_result.get('docker_version', 'N/A')}")
        else:
            print(f"   ❌ Connection failed: {test_result.get('error', 'Unknown error')}")
        
        # Show troubleshooting steps if not healthy
        if not status.is_healthy and status.troubleshooting_steps:
            print(f"\n🔧 Troubleshooting Steps:")
            for i, step in enumerate(status.troubleshooting_steps[:10], 1):  # Show first 10
                print(f"   {i}. {step}")
            if len(status.troubleshooting_steps) > 10:
                print(f"   ... and {len(status.troubleshooting_steps) - 10} more steps")
        
        # Show errors if any
        if status.error_messages:
            print(f"\n⚠️  Errors:")
            for error in status.error_messages:
                print(f"   - {error}")
        
        # Interactive mode
        print(f"\n🎮 Interactive Commands:")
        print("   1. Test different strategy")
        print("   2. Show setup instructions")
        print("   3. Export status as JSON")
        print("   4. Exit")
        
        while True:
            try:
                choice = input("\nEnter choice (1-4): ").strip()
                
                if choice == "1":
                    # Test different strategy
                    print("\nAvailable strategies:")
                    available_strategies = [opt for opt in status.available_fallbacks if opt.is_available]
                    for i, opt in enumerate(available_strategies, 1):
                        print(f"   {i}. {opt.strategy.value} - {opt.description}")
                    
                    try:
                        strategy_choice = int(input("Select strategy (number): ")) - 1
                        if 0 <= strategy_choice < len(available_strategies):
                            selected_strategy = available_strategies[strategy_choice].strategy
                            print(f"Switching to {selected_strategy.value}...")
                            success = await manager.switch_strategy(selected_strategy)
                            if success:
                                print("✅ Strategy switched successfully!")
                                # Test connection with new strategy
                                test_result = await manager.test_connection()
                                if test_result['success']:
                                    print("✅ New strategy working!")
                                else:
                                    print(f"❌ New strategy failed: {test_result.get('error')}")
                            else:
                                print("❌ Failed to switch strategy")
                        else:
                            print("Invalid choice")
                    except (ValueError, IndexError):
                        print("Invalid input")
                
                elif choice == "2":
                    # Show setup instructions
                    instructions = await manager.get_setup_instructions()
                    print("\n📋 Setup Instructions:")
                    for instruction in instructions:
                        print(f"   {instruction}")
                
                elif choice == "3":
                    # Export status as JSON
                    status_dict = {
                        "is_healthy": status.is_healthy,
                        "active_strategy": status.active_strategy.value if status.active_strategy else None,
                        "primary_available": status.primary_environment.is_available if status.primary_environment else False,
                        "fallback_count": len(status.available_fallbacks),
                        "available_fallbacks": len([opt for opt in status.available_fallbacks if opt.is_available]),
                        "container_context": status.container_context,
                        "compatibility_info": status.compatibility_info,
                        "error_count": len(status.error_messages),
                        "last_updated": status.last_updated.isoformat()
                    }
                    print("\n📄 Status JSON:")
                    print(json.dumps(status_dict, indent=2))
                
                elif choice == "4":
                    break
                
                else:
                    print("Invalid choice. Please enter 1-4.")
                    
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}")
        
        print("\n👋 Goodbye!")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())