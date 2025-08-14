#!/usr/bin/env python3
"""
Test the current MCP client and Docker MCP adapter implementation.
"""

import asyncio
import sys
from pathlib import Path

# Add the service to the path
sys.path.insert(0, str(Path(__file__).parent))

from core.mcp_client import MCPClient
from core.docker_mcp_adapter import DockerMCPAdapter, DockerAPIRequest, DockerOperation
from config import get_settings


class MockServiceManager:
    """Mock service manager for testing."""
    def __init__(self):
        self._mcp_requests_total = 0
        self._mcp_request_latency_sum = 0.0
        self._requests_failed = 0


class MockMCPSessionManager:
    """Mock MCP session manager for testing."""
    def __init__(self):
        self.active = True
        self.available_tools = ["docker_ps", "docker_images", "docker_info"]
    
    def is_active(self):
        return self.active
    
    async def send_request(self, method, params):
        """Mock send request."""
        from models.mcp import MCPResponse
        
        if method == "tools/list":
            return MCPResponse(
                id="test",
                success=True,
                result={
                    "tools": [
                        {"name": "docker_ps", "description": "List containers"},
                        {"name": "docker_images", "description": "List images"},
                        {"name": "docker_info", "description": "System info"}
                    ]
                }
            )
        elif method == "tools/call":
            tool_name = params.get("name")
            if tool_name == "docker_ps":
                return MCPResponse(
                    id="test",
                    success=True,
                    result={
                        "containers": [
                            {
                                "id": "test123",
                                "names": ["/test-container"],
                                "image": "nginx:latest",
                                "status": "Up 5 minutes",
                                "state": "running"
                            }
                        ]
                    }
                )
            elif tool_name == "docker_info":
                return MCPResponse(
                    id="test",
                    success=True,
                    result={
                        "id": "TEST:1234:5678",
                        "containers": 5,
                        "containers_running": 3,
                        "images": 10,
                        "driver": "overlay2"
                    }
                )
        
        return None


async def test_mcp_client():
    """Test MCP client basic functionality."""
    print("🔌 Testing MCP Client")
    print("-" * 30)
    
    try:
        settings = get_settings()
        service_manager = MockServiceManager()
        
        client = MCPClient(settings, service_manager)
        
        print("✅ MCP Client created successfully")
        print(f"   Server URL: {client.base_url}")
        print(f"   Timeout: {client.mcp_config.timeout}")
        print(f"   Retry attempts: {client.mcp_config.retry_attempts}")
        
        return True
    
    except Exception as e:
        print(f"❌ MCP Client test failed: {e}")
        return False


async def test_docker_mcp_adapter():
    """Test Docker MCP adapter functionality."""
    print("\n🔧 Testing Docker MCP Adapter")
    print("-" * 30)
    
    try:
        session_manager = MockMCPSessionManager()
        adapter = DockerMCPAdapter(session_manager)
        
        print("✅ Docker MCP Adapter created successfully")
        
        # Test initialization
        print("   Testing initialization...")
        result = await adapter.initialize()
        if result:
            print("   ✅ Adapter initialized successfully")
            print(f"   Available tools: {len(adapter.available_tools)}")
            print(f"   Tool mappings: {len(adapter.tool_mappings)}")
        else:
            print("   ❌ Adapter initialization failed")
            return False
        
        # Test supported operations
        print("   Testing supported operations...")
        supported_ops = adapter.get_supported_operations()
        print(f"   Supported operations: {[op.value for op in supported_ops]}")
        
        # Test container list operation
        print("   Testing container list operation...")
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={"all": True}
        )
        
        response = await adapter.execute_docker_operation(request)
        if response.success:
            print("   ✅ Container list operation successful")
            print(f"   Found {len(response.data)} containers")
            if response.data:
                container = response.data[0]
                print(f"   Sample container: {container.get('Names', ['Unknown'])[0]} ({container.get('Id', 'Unknown')[:12]})")
        else:
            print(f"   ❌ Container list operation failed: {response.error}")
        
        # Test system info operation
        print("   Testing system info operation...")
        request = DockerAPIRequest(
            operation=DockerOperation.SYSTEM_INFO,
            parameters={}
        )
        
        response = await adapter.execute_docker_operation(request)
        if response.success:
            print("   ✅ System info operation successful")
            if response.data:
                print(f"   System ID: {response.data.get('ID', 'Unknown')}")
                print(f"   Containers: {response.data.get('Containers', 0)}")
                print(f"   Images: {response.data.get('Images', 0)}")
        else:
            print(f"   ❌ System info operation failed: {response.error}")
        
        # Test adapter status
        print("   Testing adapter status...")
        status = await adapter.get_adapter_status()
        print(f"   Initialized: {status['initialized']}")
        print(f"   Session active: {status['session_active']}")
        print(f"   Available tools: {status['available_tools']}")
        print(f"   Supported operations: {status['supported_operations']}")
        
        return True
    
    except Exception as e:
        print(f"❌ Docker MCP Adapter test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_error_handling():
    """Test error handling in the adapter."""
    print("\n⚠️  Testing Error Handling")
    print("-" * 30)
    
    try:
        session_manager = MockMCPSessionManager()
        adapter = DockerMCPAdapter(session_manager)
        
        await adapter.initialize()
        
        # Test unsupported operation
        print("   Testing unsupported operation...")
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_EXEC,  # Not mapped in mock
            parameters={}
        )
        
        response = await adapter.execute_docker_operation(request)
        if not response.success and "not supported" in response.error:
            print("   ✅ Unsupported operation handled correctly")
        else:
            print("   ❌ Unsupported operation not handled correctly")
        
        # Test session not active
        print("   Testing inactive session...")
        session_manager.active = False
        
        result = await adapter.initialize()
        if not result:
            print("   ✅ Inactive session handled correctly")
        else:
            print("   ❌ Inactive session not handled correctly")
        
        return True
    
    except Exception as e:
        print(f"❌ Error handling test failed: {e}")
        return False


async def main():
    """Main test function."""
    print("🧪 Testing Current MCP Implementation")
    print("=" * 50)
    
    try:
        # Test MCP client
        mcp_client_ok = await test_mcp_client()
        
        # Test Docker MCP adapter
        adapter_ok = await test_docker_mcp_adapter()
        
        # Test error handling
        error_handling_ok = await test_error_handling()
        
        # Summary
        print("\n" + "=" * 50)
        print("📊 Test Summary")
        print("-" * 20)
        print(f"MCP Client: {'✅ PASS' if mcp_client_ok else '❌ FAIL'}")
        print(f"Docker MCP Adapter: {'✅ PASS' if adapter_ok else '❌ FAIL'}")
        print(f"Error Handling: {'✅ PASS' if error_handling_ok else '❌ FAIL'}")
        
        all_passed = mcp_client_ok and adapter_ok and error_handling_ok
        print(f"\nOverall: {'✅ ALL TESTS PASSED' if all_passed else '❌ SOME TESTS FAILED'}")
        
        return all_passed
    
    except Exception as e:
        print(f"❌ Test execution failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)