#!/usr/bin/env python3
"""
CLI tool to test MCP server discovery and validation functionality.
This can be run to verify MCP discovery works in the current environment.
"""

import asyncio
import json
import sys
from pathlib import Path

# Add the service to the path
sys.path.insert(0, str(Path(__file__).parent))

from core.mcp_integration import MCPIntegrationManager


async def main():
    """Main CLI function."""
    print("🔌 Docker MCP Integration - MCP Server Discovery Test")
    print("=" * 60)
    
    try:
        # Create integration manager
        manager = MCPIntegrationManager()
        
        print("🔍 Initializing MCP integration (discovery + health monitoring)...")
        status = await manager.initialize()
        
        print(f"\n✅ Initialization complete!")
        print(f"🏥 Docker MCP Available: {'✅ Yes' if status.docker_mcp_available else '❌ No'}")
        print(f"📡 Discovery Completed: {'✅ Yes' if status.discovery_completed else '❌ No'}")
        print(f"💓 Monitoring Active: {'✅ Yes' if status.monitoring_active else '❌ No'}")
        
        # Docker MCP Server info
        print(f"\n🐳 Docker MCP Server:")
        if status.docker_mcp_server:
            server = status.docker_mcp_server
            print(f"   Name: {server.name}")
            print(f"   Version: {server.version}")
            print(f"   Protocol: {server.protocol_version}")
            print(f"   Endpoint: {server.endpoint_url}")
            print(f"   Transport: {server.transport_type.value}")
            print(f"   Available: {'✅ Yes' if server.is_available else '❌ No'}")
            print(f"   Response Time: {server.response_time_ms:.1f}ms" if server.response_time_ms else "   Response Time: N/A")
            
            if server.capabilities:
                print(f"   Capabilities: {[cap.value for cap in server.capabilities]}")
            
            if not server.is_available and server.error_message:
                print(f"   Error: {server.error_message}")
        else:
            print("   No Docker MCP server found")
        
        # Docker MCP Capabilities
        if status.docker_mcp_capabilities:
            print(f"\n🛠️  Docker MCP Capabilities:")
            caps = status.docker_mcp_capabilities
            print(f"   Docker Version: {caps.docker_version or 'Unknown'}")
            print(f"   Supports Containers: {'✅ Yes' if caps.supports_containers else '❌ No'}")
            print(f"   Supports Images: {'✅ Yes' if caps.supports_images else '❌ No'}")
            print(f"   Supports Networks: {'✅ Yes' if caps.supports_networks else '❌ No'}")
            print(f"   Supports Volumes: {'✅ Yes' if caps.supports_volumes else '❌ No'}")
            print(f"   Supports Compose: {'✅ Yes' if caps.supports_compose else '❌ No'}")
            
            if caps.available_tools:
                print(f"   Available Tools ({len(caps.available_tools)}):")
                for tool in caps.available_tools[:5]:  # Show first 5
                    print(f"     - {tool}")
                if len(caps.available_tools) > 5:
                    print(f"     ... and {len(caps.available_tools) - 5} more")
            
            if caps.available_resources:
                print(f"   Available Resources: {caps.available_resources}")
        
        # Docker MCP Health
        if status.docker_mcp_health:
            print(f"\n💓 Docker MCP Health:")
            health = status.docker_mcp_health
            print(f"   Overall Status: {health.overall_status.value.upper()}")
            print(f"   Last Check: {health.last_check.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"   Consecutive Failures: {health.consecutive_failures}")
            print(f"   Availability: {health.availability_percentage:.1f}%")
            print(f"   Error Count: {health.error_count}")
            print(f"   Warning Count: {health.warning_count}")
            
            if health.checks:
                print(f"   Recent Checks:")
                for check in health.checks[-3:]:  # Show last 3 checks
                    status_icon = {"healthy": "✅", "degraded": "⚠️", "unhealthy": "❌", "unknown": "❓"}
                    icon = status_icon.get(check.status.value, "❓")
                    print(f"     {icon} {check.name}: {check.message}")
        
        # All discovered servers
        print(f"\n🌐 All Discovered MCP Servers ({len(status.all_servers)}):")
        if status.all_servers:
            for i, (name, server) in enumerate(status.all_servers.items(), 1):
                status_icon = "✅" if server.is_available else "❌"
                print(f"   {i}. {status_icon} {name}")
                print(f"      Endpoint: {server.endpoint_url}")
                print(f"      Transport: {server.transport_type.value}")
                print(f"      Version: {server.version}")
                if server.response_time_ms:
                    print(f"      Response: {server.response_time_ms:.1f}ms")
                if not server.is_available and server.error_message:
                    print(f"      Error: {server.error_message}")
        else:
            print("   No MCP servers discovered")
        
        # Server health summary
        if status.server_health:
            print(f"\n📊 Server Health Summary:")
            healthy_count = sum(1 for h in status.server_health.values() if h.overall_status.value == "healthy")
            degraded_count = sum(1 for h in status.server_health.values() if h.overall_status.value == "degraded")
            unhealthy_count = sum(1 for h in status.server_health.values() if h.overall_status.value == "unhealthy")
            
            print(f"   ✅ Healthy: {healthy_count}")
            print(f"   ⚠️  Degraded: {degraded_count}")
            print(f"   ❌ Unhealthy: {unhealthy_count}")
        
        # Integration errors
        if status.integration_errors:
            print(f"\n⚠️  Integration Errors:")
            for error in status.integration_errors:
                print(f"   - {error}")
        
        # Recommendations
        if status.recommendations:
            print(f"\n💡 Recommendations:")
            for rec in status.recommendations:
                print(f"   - {rec}")
        
        # Interactive mode
        print(f"\n🎮 Interactive Commands:")
        print("   1. Rediscover MCP servers")
        print("   2. Validate Docker MCP server")
        print("   3. Force health check")
        print("   4. Show detailed server info")
        print("   5. Export status as JSON")
        print("   6. Start auto-discovery")
        print("   7. Exit")
        
        while True:
            try:
                choice = input("\nEnter choice (1-7): ").strip()
                
                if choice == "1":
                    # Rediscover servers
                    print("🔍 Rediscovering MCP servers...")
                    servers = await manager.rediscover_servers()
                    print(f"✅ Discovery complete! Found {len(servers)} servers")
                    for name, server in servers.items():
                        status_icon = "✅" if server.is_available else "❌"
                        print(f"   {status_icon} {name} - {server.endpoint_url}")
                
                elif choice == "2":
                    # Validate Docker MCP
                    print("🔍 Validating Docker MCP server...")
                    is_valid, error_msg = await manager.validate_docker_mcp()
                    if is_valid:
                        print("✅ Docker MCP server validation successful!")
                    else:
                        print(f"❌ Docker MCP server validation failed: {error_msg}")
                
                elif choice == "3":
                    # Force health check
                    print("💓 Forcing health check on all servers...")
                    results = await manager.force_health_check()
                    print(f"✅ Health check complete!")
                    for server_name, checks in results.items():
                        print(f"\n   {server_name}:")
                        for check in checks:
                            status_icon = {"healthy": "✅", "degraded": "⚠️", "unhealthy": "❌", "unknown": "❓"}
                            icon = status_icon.get(check.status.value, "❓")
                            print(f"     {icon} {check.name}: {check.message}")
                
                elif choice == "4":
                    # Show detailed server info
                    current_status = await manager.get_status()
                    if current_status.all_servers:
                        print("\nSelect server for detailed info:")
                        servers_list = list(current_status.all_servers.items())
                        for i, (name, _) in enumerate(servers_list, 1):
                            print(f"   {i}. {name}")
                        
                        try:
                            server_choice = int(input("Select server (number): ")) - 1
                            if 0 <= server_choice < len(servers_list):
                                name, server = servers_list[server_choice]
                                print(f"\n📋 Detailed info for {name}:")
                                print(f"   Name: {server.name}")
                                print(f"   Version: {server.version}")
                                print(f"   Protocol Version: {server.protocol_version}")
                                print(f"   Endpoint: {server.endpoint_url}")
                                print(f"   Transport: {server.transport_type.value}")
                                print(f"   Available: {'✅ Yes' if server.is_available else '❌ No'}")
                                print(f"   Capabilities: {[cap.value for cap in server.capabilities]}")
                                if server.response_time_ms:
                                    print(f"   Response Time: {server.response_time_ms:.1f}ms")
                                if server.last_check:
                                    print(f"   Last Check: {server.last_check.strftime('%Y-%m-%d %H:%M:%S')}")
                                if server.server_info:
                                    print(f"   Server Info: {json.dumps(server.server_info, indent=4)}")
                                
                                # Show health info if available
                                health = manager.get_server_health(name)
                                if health:
                                    print(f"\n   Health Status: {health.overall_status.value.upper()}")
                                    print(f"   Consecutive Failures: {health.consecutive_failures}")
                                    print(f"   Availability: {health.availability_percentage:.1f}%")
                            else:
                                print("Invalid choice")
                        except (ValueError, IndexError):
                            print("Invalid input")
                    else:
                        print("No servers available")
                
                elif choice == "5":
                    # Export status as JSON
                    current_status = await manager.get_status()
                    status_dict = {
                        "docker_mcp_available": current_status.docker_mcp_available,
                        "discovery_completed": current_status.discovery_completed,
                        "monitoring_active": current_status.monitoring_active,
                        "server_count": len(current_status.all_servers),
                        "healthy_servers": len([h for h in current_status.server_health.values() if h.overall_status.value == "healthy"]),
                        "integration_errors": current_status.integration_errors,
                        "last_discovery": current_status.last_discovery.isoformat() if current_status.last_discovery else None,
                        "last_health_check": current_status.last_health_check.isoformat() if current_status.last_health_check else None
                    }
                    print("\n📄 Status JSON:")
                    print(json.dumps(status_dict, indent=2))
                
                elif choice == "6":
                    # Start auto-discovery
                    if not manager.is_auto_discovering:
                        print("🔄 Starting automatic discovery...")
                        await manager.start_auto_discovery()
                        print("✅ Auto-discovery started!")
                        print("   Servers will be rediscovered every 5 minutes")
                        print("   Use Ctrl+C to stop")
                        
                        try:
                            # Wait for user to stop
                            while True:
                                await asyncio.sleep(1)
                        except KeyboardInterrupt:
                            print("\n🛑 Stopping auto-discovery...")
                            await manager.stop_auto_discovery()
                            print("✅ Auto-discovery stopped")
                    else:
                        print("⚠️  Auto-discovery is already running")
                
                elif choice == "7":
                    break
                
                else:
                    print("Invalid choice. Please enter 1-7.")
                    
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}")
        
        print("\n🛑 Shutting down...")
        await manager.shutdown()
        print("👋 Goodbye!")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())