#!/usr/bin/env python3
"""
CLI tool to test Docker MCP adapter functionality.
This can be run to verify the Docker API to MCP translation layer works correctly.
"""

import asyncio
import json
import sys
from pathlib import Path

# Add the service to the path
sys.path.insert(0, str(Path(__file__).parent))

from core.mcp_session import MCPSessionManager, MCPSessionConfig
from core.docker_mcp_adapter import DockerMCPAdapter, DockerAPIRequest, DockerOperation
from core.docker_api_client import DockerAPIClient


async def test_docker_mcp_adapter():
    """Test Docker MCP adapter functionality."""
    print("🔧 Testing Docker MCP Adapter")
    print("-" * 40)
    
    # Test endpoints
    test_endpoints = [
        ("http://localhost:3000", "http"),
        ("http://host.docker.internal:3000", "http"),
        ("ws://localhost:3000", "websocket"),
    ]
    
    for endpoint, transport_type in test_endpoints:
        print(f"\n🔍 Testing {transport_type.upper()} endpoint: {endpoint}")
        
        try:
            # Create session config
            config = MCPSessionConfig(
                endpoint_url=endpoint,
                transport_type=transport_type,
                connection_timeout=5.0,
                request_timeout=10.0
            )
            
            # Create session manager
            session = MCPSessionManager(config)
            
            print("   Connecting to MCP server...")
            if not await session.start_session():
                print("   ❌ Failed to connect to MCP server")
                continue
            
            print("   ✅ Connected to MCP server")
            
            # Create adapter
            adapter = DockerMCPAdapter(session)
            
            print("   Initializing adapter...")
            if not await adapter.initialize():
                print("   ❌ Failed to initialize adapter")
                await session.stop_session()
                continue
            
            print("   ✅ Adapter initialized successfully")
            
            # Get adapter status
            status = await adapter.get_adapter_status()
            print(f"   Available tools: {status['available_tools']}")
            print(f"   Supported operations: {status['supported_operations']}")
            print(f"   Operations: {', '.join(status['operations'])}")
            
            # Test Docker operations
            await test_docker_operations(adapter)
            
            # Stop session
            await session.stop_session()
            print("   Session stopped")
            
        except Exception as e:
            print(f"   ❌ Error: {e}")


async def test_docker_operations(adapter: DockerMCPAdapter):
    """Test various Docker operations through the adapter."""
    
    print("\n   🐳 Testing Docker Operations:")
    
    # Test container list
    if adapter.is_operation_supported(DockerOperation.CONTAINER_LIST):
        print("     Testing container list...")
        try:
            request = DockerAPIRequest(
                operation=DockerOperation.CONTAINER_LIST,
                parameters={"all": True}
            )
            
            response = await adapter.execute_docker_operation(request)
            
            if response.success:
                containers = response.data or []
                print(f"     ✅ Found {len(containers)} containers")
                
                # Show first few containers
                for i, container in enumerate(containers[:3]):
                    name = container.get("Names", ["Unknown"])[0].lstrip("/")
                    image = container.get("Image", "Unknown")
                    status = container.get("Status", "Unknown")
                    print(f"       {i+1}. {name} ({image}) - {status}")
                
                if len(containers) > 3:
                    print(f"       ... and {len(containers) - 3} more")
            else:
                print(f"     ❌ Container list failed: {response.error}")
        
        except Exception as e:
            print(f"     ❌ Container list error: {e}")
    else:
        print("     ⚠️  Container list not supported")
    
    # Test image list
    if adapter.is_operation_supported(DockerOperation.IMAGE_LIST):
        print("     Testing image list...")
        try:
            request = DockerAPIRequest(
                operation=DockerOperation.IMAGE_LIST,
                parameters={"all": False}
            )
            
            response = await adapter.execute_docker_operation(request)
            
            if response.success:
                images = response.data or []
                print(f"     ✅ Found {len(images)} images")
                
                # Show first few images
                for i, image in enumerate(images[:3]):
                    repo_tags = image.get("RepoTags", ["<none>"])
                    tag = repo_tags[0] if repo_tags else "<none>"
                    size = image.get("Size", 0)
                    size_mb = size / (1024 * 1024) if size else 0
                    print(f"       {i+1}. {tag} ({size_mb:.1f} MB)")
                
                if len(images) > 3:
                    print(f"       ... and {len(images) - 3} more")
            else:
                print(f"     ❌ Image list failed: {response.error}")
        
        except Exception as e:
            print(f"     ❌ Image list error: {e}")
    else:
        print("     ⚠️  Image list not supported")
    
    # Test system info
    if adapter.is_operation_supported(DockerOperation.SYSTEM_INFO):
        print("     Testing system info...")
        try:
            request = DockerAPIRequest(
                operation=DockerOperation.SYSTEM_INFO,
                parameters={}
            )
            
            response = await adapter.execute_docker_operation(request)
            
            if response.success:
                info = response.data or {}
                print("     ✅ System info retrieved:")
                print(f"       Docker ID: {info.get('ID', 'Unknown')[:12]}...")
                print(f"       Containers: {info.get('Containers', 0)}")
                print(f"       Images: {info.get('Images', 0)}")
                print(f"       OS: {info.get('OperatingSystem', 'Unknown')}")
                print(f"       Architecture: {info.get('Architecture', 'Unknown')}")
                print(f"       CPUs: {info.get('NCPU', 0)}")
                mem_total = info.get('MemTotal', 0)
                mem_gb = mem_total / (1024**3) if mem_total else 0
                print(f"       Memory: {mem_gb:.1f} GB")
            else:
                print(f"     ❌ System info failed: {response.error}")
        
        except Exception as e:
            print(f"     ❌ System info error: {e}")
    else:
        print("     ⚠️  System info not supported")
    
    # Test network list
    if adapter.is_operation_supported(DockerOperation.NETWORK_LIST):
        print("     Testing network list...")
        try:
            request = DockerAPIRequest(
                operation=DockerOperation.NETWORK_LIST,
                parameters={}
            )
            
            response = await adapter.execute_docker_operation(request)
            
            if response.success:
                networks = response.data or []
                print(f"     ✅ Found {len(networks)} networks")
                
                for i, network in enumerate(networks[:3]):
                    name = network.get("Name", "Unknown")
                    driver = network.get("Driver", "Unknown")
                    scope = network.get("Scope", "Unknown")
                    print(f"       {i+1}. {name} ({driver}, {scope})")
                
                if len(networks) > 3:
                    print(f"       ... and {len(networks) - 3} more")
            else:
                print(f"     ❌ Network list failed: {response.error}")
        
        except Exception as e:
            print(f"     ❌ Network list error: {e}")
    else:
        print("     ⚠️  Network list not supported")
    
    # Test volume list
    if adapter.is_operation_supported(DockerOperation.VOLUME_LIST):
        print("     Testing volume list...")
        try:
            request = DockerAPIRequest(
                operation=DockerOperation.VOLUME_LIST,
                parameters={}
            )
            
            response = await adapter.execute_docker_operation(request)
            
            if response.success:
                volume_data = response.data or {}
                volumes = volume_data.get("Volumes", [])
                print(f"     ✅ Found {len(volumes)} volumes")
                
                for i, volume in enumerate(volumes[:3]):
                    name = volume.get("Name", "Unknown")
                    driver = volume.get("Driver", "Unknown")
                    print(f"       {i+1}. {name} ({driver})")
                
                if len(volumes) > 3:
                    print(f"       ... and {len(volumes) - 3} more")
            else:
                print(f"     ❌ Volume list failed: {response.error}")
        
        except Exception as e:
            print(f"     ❌ Volume list error: {e}")
    else:
        print("     ⚠️  Volume list not supported")


async def test_docker_api_client():
    """Test Docker API client functionality."""
    print("\n🐳 Testing Docker API Client")
    print("-" * 40)
    
    # Test endpoints
    test_endpoints = [
        ("http://localhost:3000", "http"),
        ("http://host.docker.internal:3000", "http"),
    ]
    
    for endpoint, transport_type in test_endpoints:
        print(f"\n🔍 Testing {transport_type.upper()} endpoint: {endpoint}")
        
        try:
            # Create session config
            config = MCPSessionConfig(
                endpoint_url=endpoint,
                transport_type=transport_type,
                connection_timeout=5.0,
                request_timeout=10.0
            )
            
            # Create session manager
            session = MCPSessionManager(config)
            
            print("   Connecting to MCP server...")
            if not await session.start_session():
                print("   ❌ Failed to connect to MCP server")
                continue
            
            # Create adapter and client
            adapter = DockerMCPAdapter(session)
            client = DockerAPIClient(adapter)
            
            print("   Initializing Docker API client...")
            if not await client.initialize():
                print("   ❌ Failed to initialize Docker API client")
                await session.stop_session()
                continue
            
            print("   ✅ Docker API client initialized successfully")
            
            # Get client status
            status = await client.get_client_status()
            print(f"   Supported operations: {len(status['available_operations'])}")
            
            # Test high-level operations
            await test_high_level_operations(client)
            
            # Stop session
            await session.stop_session()
            print("   Session stopped")
            
        except Exception as e:
            print(f"   ❌ Error: {e}")


async def test_high_level_operations(client: DockerAPIClient):
    """Test high-level Docker API client operations."""
    
    print("\n   🔧 Testing High-Level Operations:")
    
    # Test list containers
    try:
        print("     Testing list containers...")
        containers = await client.list_containers(all=True)
        print(f"     ✅ Found {len(containers)} containers")
        
        # Show container details
        for i, container in enumerate(containers[:3]):
            print(f"       {i+1}. {container.name} ({container.image})")
            print(f"          Status: {container.status}")
            print(f"          State: {container.state}")
        
        if len(containers) > 3:
            print(f"       ... and {len(containers) - 3} more")
    
    except Exception as e:
        print(f"     ❌ List containers error: {e}")
    
    # Test get AURA containers
    try:
        print("     Testing get AURA containers...")
        aura_containers = await client.get_aura_containers()
        print(f"     ✅ Found {len(aura_containers)} AURA containers")
        
        for container in aura_containers:
            print(f"       - {container.name} ({container.image}) - {container.status}")
    
    except Exception as e:
        print(f"     ❌ Get AURA containers error: {e}")
    
    # Test list images
    try:
        print("     Testing list images...")
        images = await client.list_images()
        print(f"     ✅ Found {len(images)} images")
        
        for i, image in enumerate(images[:3]):
            tags = image.repo_tags
            tag = tags[0] if tags else "<none>"
            size_mb = image.size / (1024 * 1024) if image.size else 0
            print(f"       {i+1}. {tag} ({size_mb:.1f} MB)")
        
        if len(images) > 3:
            print(f"       ... and {len(images) - 3} more")
    
    except Exception as e:
        print(f"     ❌ List images error: {e}")
    
    # Test system info
    try:
        print("     Testing system info...")
        info = await client.get_system_info()
        print("     ✅ System info retrieved:")
        print(f"       Containers: {info.get('Containers', 0)}")
        print(f"       Images: {info.get('Images', 0)}")
        print(f"       OS: {info.get('OperatingSystem', 'Unknown')}")
    
    except Exception as e:
        print(f"     ❌ System info error: {e}")
    
    # Test container stats summary
    try:
        print("     Testing container stats summary...")
        stats = await client.get_container_stats_summary()
        print("     ✅ Container stats:")
        print(f"       Total: {stats['total']}")
        print(f"       Running: {stats['running']}")
        print(f"       Stopped: {stats['stopped']}")
        print(f"       AURA containers: {stats['aura_containers']}")
    
    except Exception as e:
        print(f"     ❌ Container stats error: {e}")
    
    # Test ping
    try:
        print("     Testing Docker ping...")
        ping_result = await client.ping()
        print(f"     {'✅ Ping successful' if ping_result else '❌ Ping failed'}")
    
    except Exception as e:
        print(f"     ❌ Ping error: {e}")


async def interactive_docker_client():
    """Interactive Docker API client for manual testing."""
    print("\n🎮 Interactive Docker API Client")
    print("-" * 40)
    
    # Get endpoint from user
    endpoint = input("Enter MCP server endpoint (default: http://localhost:3000): ").strip()
    if not endpoint:
        endpoint = "http://localhost:3000"
    
    transport_type = "websocket" if endpoint.startswith("ws") else "http"
    
    try:
        # Create session and client
        config = MCPSessionConfig(
            endpoint_url=endpoint,
            transport_type=transport_type,
            connection_timeout=10.0,
            request_timeout=30.0
        )
        
        session = MCPSessionManager(config)
        
        print("🔌 Connecting...")
        if not await session.start_session():
            print("❌ Failed to connect")
            return
        
        adapter = DockerMCPAdapter(session)
        client = DockerAPIClient(adapter)
        
        if not await client.initialize():
            print("❌ Failed to initialize client")
            await session.stop_session()
            return
        
        print("✅ Connected! Available commands:")
        print("  containers - List all containers")
        print("  aura - List AURA containers")
        print("  images - List images")
        print("  networks - List networks")
        print("  volumes - List volumes")
        print("  info - Show system info")
        print("  stats - Show container stats")
        print("  inspect <container> - Inspect container")
        print("  logs <container> - Get container logs")
        print("  ping - Ping Docker daemon")
        print("  status - Show client status")
        print("  quit - Exit")
        
        while True:
            try:
                command = input("\n> ").strip().lower()
                
                if command == "quit":
                    break
                
                elif command == "containers":
                    containers = await client.list_containers(all=True)
                    print(f"Found {len(containers)} containers:")
                    for i, container in enumerate(containers, 1):
                        print(f"  {i}. {container.name} ({container.image})")
                        print(f"     Status: {container.status}")
                        print(f"     State: {container.state}")
                
                elif command == "aura":
                    containers = await client.get_aura_containers()
                    print(f"Found {len(containers)} AURA containers:")
                    for container in containers:
                        print(f"  - {container.name} ({container.image}) - {container.status}")
                
                elif command == "images":
                    images = await client.list_images()
                    print(f"Found {len(images)} images:")
                    for i, image in enumerate(images, 1):
                        tags = image.repo_tags
                        tag = tags[0] if tags else "<none>"
                        size_mb = image.size / (1024 * 1024) if image.size else 0
                        print(f"  {i}. {tag} ({size_mb:.1f} MB)")
                
                elif command == "networks":
                    networks = await client.list_networks()
                    print(f"Found {len(networks)} networks:")
                    for network in networks:
                        print(f"  - {network.name} ({network.driver}, {network.scope})")
                
                elif command == "volumes":
                    volumes = await client.list_volumes()
                    print(f"Found {len(volumes)} volumes:")
                    for volume in volumes:
                        print(f"  - {volume.name} ({volume.driver})")
                
                elif command == "info":
                    info = await client.get_system_info()
                    print("Docker System Info:")
                    print(f"  Containers: {info.get('Containers', 0)}")
                    print(f"  Images: {info.get('Images', 0)}")
                    print(f"  OS: {info.get('OperatingSystem', 'Unknown')}")
                    print(f"  Architecture: {info.get('Architecture', 'Unknown')}")
                    print(f"  CPUs: {info.get('NCPU', 0)}")
                    mem_total = info.get('MemTotal', 0)
                    mem_gb = mem_total / (1024**3) if mem_total else 0
                    print(f"  Memory: {mem_gb:.1f} GB")
                
                elif command == "stats":
                    stats = await client.get_container_stats_summary()
                    print("Container Statistics:")
                    print(f"  Total: {stats['total']}")
                    print(f"  Running: {stats['running']}")
                    print(f"  Stopped: {stats['stopped']}")
                    print(f"  AURA containers: {stats['aura_containers']}")
                
                elif command.startswith("inspect "):
                    container_name = command[8:].strip()
                    if container_name:
                        container = await client.get_container_by_name(container_name)
                        if container:
                            details = await client.get_container(container.id)
                            if details:
                                print(f"Container: {container_name}")
                                print(json.dumps(details, indent=2, default=str))
                            else:
                                print("Failed to get container details")
                        else:
                            print(f"Container '{container_name}' not found")
                    else:
                        print("Please specify a container name")
                
                elif command.startswith("logs "):
                    container_name = command[5:].strip()
                    if container_name:
                        container = await client.get_container_by_name(container_name)
                        if container:
                            logs = await client.get_container_logs(container.id, tail=50)
                            print(f"Logs for {container_name}:")
                            print(logs)
                        else:
                            print(f"Container '{container_name}' not found")
                    else:
                        print("Please specify a container name")
                
                elif command == "ping":
                    result = await client.ping()
                    print(f"Docker ping: {'✅ Success' if result else '❌ Failed'}")
                
                elif command == "status":
                    status = await client.get_client_status()
                    print("Client Status:")
                    print(f"  Initialized: {status['initialized']}")
                    print(f"  Session Active: {status['session_active']}")
                    print(f"  Supported Operations: {status['supported_operations']}")
                    print(f"  Available Operations: {', '.join(status['available_operations'])}")
                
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
    print("🔧 Docker MCP Adapter Test")
    print("=" * 50)
    
    try:
        # Test adapter functionality
        await test_docker_mcp_adapter()
        
        # Test API client
        await test_docker_api_client()
        
        # Interactive mode
        print("\n" + "=" * 50)
        choice = input("Enter interactive mode? (y/N): ").strip().lower()
        if choice in ['y', 'yes']:
            await interactive_docker_client()
    
    except KeyboardInterrupt:
        print("\n👋 Interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())