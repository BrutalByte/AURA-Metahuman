#!/usr/bin/env python3
"""
CLI tool to test MCP client protocol handler functionality.
This can be run to verify MCP client works with real MCP servers.
"""

import asyncio
import json
import sys
from pathlib import Path

# Add the service to the path
sys.path.insert(0, str(Path(__file__).parent))

from core.mcp_client import MCPClient, MCPHTTPTransport, MCPWebSocketTransport, MCPConnectionState
from core.mcp_session import MCPSessionManager, MCPSessionConfig, MCPAuthConfig, MCPSessionState


async def test_basic_mcp_client():
    """Test basic MCP client functionality."""
    print("🔌 Testing Basic MCP Client")
    print("-" * 40)
    
    # Test endpoints
    test_endpoints = [
        ("http://localhost:3000", "http"),
        ("http://127.0.0.1:3000", "http"),
        ("http://host.docker.internal:3000", "http"),
        ("ws://localhost:3000", "websocket"),
        ("ws://127.0.0.1:3000", "websocket"),
        ("ws://host.docker.internal:3000", "websocket"),
    ]
    
    for endpoint, transport_type in test_endpoints:
        print(f"\n🔍 Testing {transport_type.upper()} endpoint: {endpoint}")
        
        try:
            # Create transport
            if transport_type == "websocket":
                transport = MCPWebSocketTransport(endpoint, timeout=5.0)
            else:
                transport = MCPHTTPTransport(endpoint, timeout=5.0)
            
            # Create client
            client = MCPClient(
                transport=transport,
                client_name="test-mcp-client",
                client_version="1.0.0"
            )
            
            # Add connection state handler
            def on_state_change(state):
                print(f"   Connection state: {state.value}")
            
            client.add_connection_handler(on_state_change)
            
            # Try to connect
            print("   Connecting...")
            if await client.connect():
                print("   ✅ Connected successfully!")
                
                # Get server info
                server_info = client.get_server_info()
                if server_info:
                    print(f"   Server: {server_info.get('name', 'Unknown')} v{server_info.get('version', 'Unknown')}")
                
                # Get capabilities
                capabilities = client.get_server_capabilities()
                if capabilities:
                    caps = []
                    if capabilities.tools: caps.append("tools")
                    if capabilities.resources: caps.append("resources")
                    if capabilities.prompts: caps.append("prompts")
                    if capabilities.logging: caps.append("logging")
                    print(f"   Capabilities: {caps}")
                
                # Test ping
                print("   Testing ping...")
                ping_response = await client.send_request("ping", {}, timeout=5.0)
                if ping_response:
                    if ping_response.error:
                        print(f"   ⚠️  Ping returned error: {ping_response.error}")
                    else:
                        print("   ✅ Ping successful!")
                else:
                    print("   ❌ Ping failed")
                
                # Test tools/list if supported
                if capabilities and capabilities.tools:
                    print("   Testing tools/list...")
                    tools_response = await client.send_request("tools/list", {}, timeout=10.0)
                    if tools_response and not tools_response.error:
                        tools = tools_response.result.get("tools", []) if tools_response.result else []
                        print(f"   Available tools: {len(tools)}")
                        for tool in tools[:3]:  # Show first 3
                            print(f"     - {tool.get('name', 'Unknown')}: {tool.get('description', 'No description')}")
                        if len(tools) > 3:
                            print(f"     ... and {len(tools) - 3} more")
                    else:
                        error_msg = tools_response.error.get("message", "Unknown error") if tools_response and tools_response.error else "No response"
                        print(f"   ⚠️  Tools list failed: {error_msg}")
                
                # Test resources/list if supported
                if capabilities and capabilities.resources:
                    print("   Testing resources/list...")
                    resources_response = await client.send_request("resources/list", {}, timeout=10.0)
                    if resources_response and not resources_response.error:
                        resources = resources_response.result.get("resources", []) if resources_response.result else []
                        print(f"   Available resources: {len(resources)}")
                        for resource in resources[:3]:  # Show first 3
                            print(f"     - {resource.get('uri', 'Unknown')}: {resource.get('name', 'No name')}")
                        if len(resources) > 3:
                            print(f"     ... and {len(resources) - 3} more")
                    else:
                        error_msg = resources_response.error.get("message", "Unknown error") if resources_response and resources_response.error else "No response"
                        print(f"   ⚠️  Resources list failed: {error_msg}")
                
                # Disconnect
                await client.disconnect()
                print("   Disconnected")
                
            else:
                print("   ❌ Connection failed")
        
        except Exception as e:
            print(f"   ❌ Error: {e}")


async def test_mcp_session_manager():
    """Test MCP session manager functionality."""
    print("\n🔧 Testing MCP Session Manager")
    print("-" * 40)
    
    # Test configurations
    test_configs = [
        {
            "name": "HTTP Local",
            "endpoint": "http://localhost:3000",
            "transport": "http"
        },
        {
            "name": "WebSocket Local",
            "endpoint": "ws://localhost:3000",
            "transport": "websocket"
        },
        {
            "name": "HTTP Docker Internal",
            "endpoint": "http://host.docker.internal:3000",
            "transport": "http"
        }
    ]
    
    for test_config in test_configs:
        print(f"\n🔍 Testing {test_config['name']}: {test_config['endpoint']}")
        
        try:
            # Create session config
            config = MCPSessionConfig(
                endpoint_url=test_config["endpoint"],
                transport_type=test_config["transport"],
                connection_timeout=5.0,
                request_timeout=10.0,
                auto_reconnect=True,
                max_reconnect_attempts=2
            )
            
            # Create session manager
            session = MCPSessionManager(config)
            
            # Add state change handler
            def on_state_change(state):
                print(f"   Session state: {state.value}")
            
            session.add_state_change_handler(on_state_change)
            
            # Start session
            print("   Starting session...")
            if await session.start_session():
                print("   ✅ Session started successfully!")
                
                # Get server info
                server_info = session.get_server_info()
                if server_info:
                    print(f"   Server: {server_info.get('name', 'Unknown')} v{server_info.get('version', 'Unknown')}")
                
                # Test health check
                print("   Performing health check...")
                health = await session.health_check()
                print(f"   Health: {'✅ Healthy' if health['session_active'] else '❌ Unhealthy'}")
                print(f"   Ping: {'✅ OK' if health.get('ping_successful', False) else '❌ Failed'}")
                if health.get('ping_time_ms'):
                    print(f"   Ping time: {health['ping_time_ms']:.1f}ms")
                
                # Test request
                print("   Testing request...")
                response = await session.send_request("ping", {}, timeout=5.0)
                if response:
                    if response.error:
                        print(f"   ⚠️  Request returned error: {response.error}")
                    else:
                        print("   ✅ Request successful!")
                else:
                    print("   ❌ Request failed")
                
                # Get session stats
                stats = session.get_stats()
                print(f"   Stats: {stats.total_requests_sent} requests, {stats.total_errors} errors")
                if stats.average_response_time > 0:
                    print(f"   Average response time: {stats.average_response_time:.1f}ms")
                
                # Stop session
                await session.stop_session()
                print("   Session stopped")
                
            else:
                print("   ❌ Session start failed")
        
        except Exception as e:
            print(f"   ❌ Error: {e}")


async def interactive_mcp_client():
    """Interactive MCP client for manual testing."""
    print("\n🎮 Interactive MCP Client")
    print("-" * 40)
    
    # Get endpoint from user
    endpoint = input("Enter MCP server endpoint (default: http://localhost:3000): ").strip()
    if not endpoint:
        endpoint = "http://localhost:3000"
    
    # Determine transport type
    transport_type = "websocket" if endpoint.startswith("ws") else "http"
    
    print(f"Using {transport_type.upper()} transport for {endpoint}")
    
    try:
        # Create session config
        config = MCPSessionConfig(
            endpoint_url=endpoint,
            transport_type=transport_type,
            connection_timeout=10.0,
            request_timeout=30.0,
            auto_reconnect=True
        )
        
        # Create session manager
        session = MCPSessionManager(config)
        
        # Add handlers
        def on_state_change(state):
            print(f"📡 Session state: {state.value}")
        
        def on_error(error):
            print(f"❌ Session error: {error}")
        
        session.add_state_change_handler(on_state_change)
        session.add_error_handler(on_error)
        
        # Start session
        print("🔌 Connecting...")
        if not await session.start_session():
            print("❌ Failed to start session")
            return
        
        print("✅ Connected! Available commands:")
        print("  ping - Test server connectivity")
        print("  tools - List available tools")
        print("  resources - List available resources")
        print("  call <tool_name> - Call a tool")
        print("  health - Show session health")
        print("  stats - Show session statistics")
        print("  info - Show server information")
        print("  quit - Exit")
        
        while True:
            try:
                command = input("\n> ").strip().lower()
                
                if command == "quit":
                    break
                
                elif command == "ping":
                    print("🏓 Pinging server...")
                    response = await session.send_request("ping", {})
                    if response:
                        if response.error:
                            print(f"❌ Ping failed: {response.error}")
                        else:
                            print("✅ Pong!")
                    else:
                        print("❌ No response")
                
                elif command == "tools":
                    print("🛠️  Listing tools...")
                    response = await session.send_request("tools/list", {})
                    if response and not response.error:
                        tools = response.result.get("tools", []) if response.result else []
                        if tools:
                            print(f"Found {len(tools)} tools:")
                            for tool in tools:
                                name = tool.get("name", "Unknown")
                                desc = tool.get("description", "No description")
                                print(f"  - {name}: {desc}")
                        else:
                            print("No tools available")
                    else:
                        error_msg = response.error.get("message", "Unknown error") if response and response.error else "No response"
                        print(f"❌ Failed to list tools: {error_msg}")
                
                elif command == "resources":
                    print("📁 Listing resources...")
                    response = await session.send_request("resources/list", {})
                    if response and not response.error:
                        resources = response.result.get("resources", []) if response.result else []
                        if resources:
                            print(f"Found {len(resources)} resources:")
                            for resource in resources:
                                uri = resource.get("uri", "Unknown")
                                name = resource.get("name", "No name")
                                print(f"  - {uri}: {name}")
                        else:
                            print("No resources available")
                    else:
                        error_msg = response.error.get("message", "Unknown error") if response and response.error else "No response"
                        print(f"❌ Failed to list resources: {error_msg}")
                
                elif command.startswith("call "):
                    tool_name = command[5:].strip()
                    if tool_name:
                        print(f"🔧 Calling tool: {tool_name}")
                        response = await session.send_request("tools/call", {
                            "name": tool_name,
                            "arguments": {}
                        })
                        if response:
                            if response.error:
                                print(f"❌ Tool call failed: {response.error}")
                            else:
                                print("✅ Tool call result:")
                                print(json.dumps(response.result, indent=2))
                        else:
                            print("❌ No response")
                    else:
                        print("❌ Please specify a tool name")
                
                elif command == "health":
                    print("💓 Checking session health...")
                    health = await session.health_check()
                    print(f"Session Active: {'✅' if health['session_active'] else '❌'}")
                    print(f"State: {health['state']}")
                    print(f"Requests: {health['total_requests']}")
                    print(f"Responses: {health['total_responses']}")
                    print(f"Errors: {health['total_errors']}")
                    print(f"Error Rate: {health['error_rate']:.1f}%")
                    print(f"Avg Response Time: {health['average_response_time']:.1f}ms")
                    print(f"Ping: {'✅' if health.get('ping_successful') else '❌'}")
                    if health.get('ping_time_ms'):
                        print(f"Ping Time: {health['ping_time_ms']:.1f}ms")
                
                elif command == "stats":
                    print("📊 Session statistics:")
                    stats = session.get_stats()
                    print(f"Requests Sent: {stats.total_requests_sent}")
                    print(f"Responses Received: {stats.total_responses_received}")
                    print(f"Notifications Sent: {stats.total_notifications_sent}")
                    print(f"Errors: {stats.total_errors}")
                    print(f"Reconnections: {stats.reconnection_count}")
                    print(f"Average Response Time: {stats.average_response_time:.1f}ms")
                    if stats.last_activity:
                        print(f"Last Activity: {stats.last_activity.strftime('%H:%M:%S')}")
                
                elif command == "info":
                    print("ℹ️  Server information:")
                    server_info = session.get_server_info()
                    if server_info:
                        print(json.dumps(server_info, indent=2))
                    else:
                        print("No server information available")
                    
                    capabilities = session.get_server_capabilities()
                    if capabilities:
                        print("\nCapabilities:")
                        if capabilities.tools: print("  ✅ Tools")
                        if capabilities.resources: print("  ✅ Resources")
                        if capabilities.prompts: print("  ✅ Prompts")
                        if capabilities.logging: print("  ✅ Logging")
                        if capabilities.sampling: print("  ✅ Sampling")
                
                else:
                    print("❓ Unknown command. Type 'quit' to exit.")
            
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"❌ Error: {e}")
        
        print("\n🛑 Stopping session...")
        await session.stop_session()
        print("👋 Goodbye!")
    
    except Exception as e:
        print(f"❌ Error: {e}")


async def main():
    """Main function."""
    print("🔌 MCP Client Protocol Handler Test")
    print("=" * 50)
    
    try:
        # Test basic client functionality
        await test_basic_mcp_client()
        
        # Test session manager
        await test_mcp_session_manager()
        
        # Interactive mode
        print("\n" + "=" * 50)
        choice = input("Enter interactive mode? (y/N): ").strip().lower()
        if choice in ['y', 'yes']:
            await interactive_mcp_client()
    
    except KeyboardInterrupt:
        print("\n👋 Interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())