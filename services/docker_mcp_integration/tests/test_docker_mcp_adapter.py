"""Tests for Docker MCP adapter functionality."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from ..core.docker_mcp_adapter import (
    DockerMCPAdapter, DockerAPIRequest, DockerAPIResponse, 
    DockerOperation, MCPToolMapping
)
from ..core.mcp_session import MCPSessionManager
from ..core.mcp_client import MCPMessage


class TestDockerMCPAdapter:
    """Test Docker MCP adapter functionality."""
    
    @pytest.fixture
    def mock_session_manager(self):
        """Create mock MCP session manager."""
        session = AsyncMock(spec=MCPSessionManager)
        session.is_active.return_value = True
        return session
    
    @pytest.fixture
    def adapter(self, mock_session_manager):
        """Create DockerMCPAdapter instance."""
        return DockerMCPAdapter(mock_session_manager)
    
    @pytest.mark.asyncio
    async def test_adapter_initialization_success(self, adapter, mock_session_manager):
        """Test successful adapter initialization."""
        
        # Mock tools/list response
        tools_response = MCPMessage(
            id=1,
            result={
                "tools": [
                    {"name": "docker_ps", "description": "List containers"},
                    {"name": "docker_images", "description": "List images"},
                    {"name": "docker_info", "description": "System info"}
                ]
            }
        )
        
        mock_session_manager.send_request.return_value = tools_response
        
        result = await adapter.initialize()
        
        assert result is True
        assert len(adapter.available_tools) == 3
        assert "docker_ps" in adapter.available_tools
        assert "docker_images" in adapter.available_tools
        assert "docker_info" in adapter.available_tools
        
        # Verify tool mappings were updated
        assert DockerOperation.CONTAINER_LIST in adapter.tool_mappings
        assert DockerOperation.IMAGE_LIST in adapter.tool_mappings
        assert DockerOperation.SYSTEM_INFO in adapter.tool_mappings
    
    @pytest.mark.asyncio
    async def test_adapter_initialization_session_not_active(self, adapter, mock_session_manager):
        """Test adapter initialization when session not active."""
        
        mock_session_manager.is_active.return_value = False
        
        result = await adapter.initialize()
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_adapter_initialization_tools_discovery_failed(self, adapter, mock_session_manager):
        """Test adapter initialization when tools discovery fails."""
        
        # Mock failed tools/list response
        tools_response = MCPMessage(
            id=1,
            error={"code": -1, "message": "Tools list failed"}
        )
        
        mock_session_manager.send_request.return_value = tools_response
        
        result = await adapter.initialize()
        
        # Should still succeed but with no tools
        assert result is True
        assert len(adapter.available_tools) == 0
    
    @pytest.mark.asyncio
    async def test_execute_docker_operation_success(self, adapter, mock_session_manager):
        """Test successful Docker operation execution."""
        
        # Set up adapter with tool mapping
        adapter.tool_mappings[DockerOperation.CONTAINER_LIST] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_LIST,
            mcp_tool_name="docker_ps",
            parameter_mapping={"all": "all"}
        )
        
        # Mock MCP tool call response
        mcp_response = MCPMessage(
            id=1,
            result={
                "containers": [
                    {
                        "id": "container123",
                        "names": ["/test-container"],
                        "image": "nginx:latest",
                        "status": "Up 5 minutes",
                        "state": "running"
                    }
                ]
            }
        )
        
        mock_session_manager.send_request.return_value = mcp_response
        
        # Execute operation
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={"all": True}
        )
        
        response = await adapter.execute_docker_operation(request)
        
        assert response.success is True
        assert response.data is not None
        assert len(response.data) == 1
        assert response.data[0]["Id"] == "container123"
        assert response.data[0]["Names"] == ["/test-container"]
        
        # Verify MCP call was made correctly
        mock_session_manager.send_request.assert_called_once_with(
            "tools/call",
            {
                "name": "docker_ps",
                "arguments": {"all": True}
            }
        )
    
    @pytest.mark.asyncio
    async def test_execute_docker_operation_unsupported(self, adapter):
        """Test executing unsupported Docker operation."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={}
        )
        
        # No tool mapping exists
        response = await adapter.execute_docker_operation(request)
        
        assert response.success is False
        assert "not supported" in response.error
        assert response.error_code == "OPERATION_NOT_SUPPORTED"
    
    @pytest.mark.asyncio
    async def test_execute_docker_operation_mcp_error(self, adapter, mock_session_manager):
        """Test Docker operation execution with MCP error."""
        
        # Set up adapter with tool mapping
        adapter.tool_mappings[DockerOperation.CONTAINER_INSPECT] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_INSPECT,
            mcp_tool_name="docker_inspect",
            parameter_mapping={"container_id": "container"}
        )
        
        # Mock MCP error response
        mcp_response = MCPMessage(
            id=1,
            error={
                "code": -1,
                "message": "Container not found",
                "data": {"container_id": "nonexistent"}
            }
        )
        
        mock_session_manager.send_request.return_value = mcp_response
        
        # Execute operation
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_INSPECT,
            parameters={"container_id": "nonexistent"}
        )
        
        response = await adapter.execute_docker_operation(request)
        
        assert response.success is False
        assert "not found" in response.error.lower()
        assert response.error_code == "CONTAINER_NOT_FOUND"
        assert response.metadata["mcp_error_code"] == -1
    
    @pytest.mark.asyncio
    async def test_execute_docker_operation_no_response(self, adapter, mock_session_manager):
        """Test Docker operation execution with no MCP response."""
        
        # Set up adapter with tool mapping
        adapter.tool_mappings[DockerOperation.SYSTEM_PING] = MCPToolMapping(
            docker_operation=DockerOperation.SYSTEM_PING,
            mcp_tool_name="docker_ping",
            parameter_mapping={}
        )
        
        # Mock no response
        mock_session_manager.send_request.return_value = None
        
        # Execute operation
        request = DockerAPIRequest(
            operation=DockerOperation.SYSTEM_PING,
            parameters={}
        )
        
        response = await adapter.execute_docker_operation(request)
        
        assert response.success is False
        assert "No response from MCP server" in response.error
        assert response.error_code == "MCP_NO_RESPONSE"
    
    @pytest.mark.asyncio
    async def test_translate_parameters(self, adapter):
        """Test parameter translation."""
        
        mapping = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_LOGS,
            mcp_tool_name="docker_logs",
            parameter_mapping={
                "container_id": "container",
                "follow": "follow",
                "tail": "tail"
            }
        )
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LOGS,
            parameters={
                "container_id": "test123",
                "follow": True,
                "tail": 100,
                "extra_param": "value"
            },
            filters={"since": "2023-01-01"},
            options={"timeout": 30}
        )
        
        mcp_params = await adapter._translate_parameters(request, mapping)
        
        # Verify parameter mapping
        assert mcp_params["container"] == "test123"
        assert mcp_params["follow"] is True
        assert mcp_params["tail"] == 100
        assert mcp_params["extra_param"] == "value"  # Unmapped params included
        assert mcp_params["filters"] == {"since": "2023-01-01"}
        assert mcp_params["timeout"] == 30  # From options
    
    def test_map_mcp_error_code(self, adapter):
        """Test MCP error code mapping."""
        
        # Test numeric error codes
        assert adapter._map_mcp_error_code(-32601, "Method not found") == "METHOD_NOT_FOUND"
        assert adapter._map_mcp_error_code(-32602, "Invalid params") == "INVALID_PARAMS"
        
        # Test message-based mapping
        assert adapter._map_mcp_error_code("UNKNOWN", "Container not found") == "CONTAINER_NOT_FOUND"
        assert adapter._map_mcp_error_code("UNKNOWN", "Image not found") == "IMAGE_NOT_FOUND"
        assert adapter._map_mcp_error_code("UNKNOWN", "Permission denied") == "PERMISSION_DENIED"
        assert adapter._map_mcp_error_code("UNKNOWN", "Connection timeout") == "TIMEOUT_ERROR"
        
        # Test unknown error
        assert adapter._map_mcp_error_code("UNKNOWN", "Some unknown error") == "DOCKER_API_ERROR"
    
    @pytest.mark.asyncio
    async def test_transform_container_list(self, adapter):
        """Test container list response transformation."""
        
        mcp_result = {
            "containers": [
                {
                    "id": "abc123",
                    "names": ["/test-container"],
                    "image": "nginx:latest",
                    "status": "Up 5 minutes",
                    "state": "running",
                    "created": 1640995200,
                    "ports": [{"PrivatePort": 80, "Type": "tcp"}],
                    "labels": {"app": "test"}
                }
            ]
        }
        
        result = await adapter._transform_container_list(mcp_result)
        
        assert len(result) == 1
        container = result[0]
        assert container["Id"] == "abc123"
        assert container["Names"] == ["/test-container"]
        assert container["Image"] == "nginx:latest"
        assert container["Status"] == "Up 5 minutes"
        assert container["State"] == "running"
        assert container["Created"] == 1640995200
        assert container["Ports"] == [{"PrivatePort": 80, "Type": "tcp"}]
        assert container["Labels"] == {"app": "test"}
    
    @pytest.mark.asyncio
    async def test_transform_container_list_direct_array(self, adapter):
        """Test container list transformation with direct array input."""
        
        mcp_result = [
            {
                "id": "def456",
                "names": ["/another-container"],
                "image": "redis:alpine",
                "status": "Up 1 hour",
                "state": "running"
            }
        ]
        
        result = await adapter._transform_container_list(mcp_result)
        
        assert len(result) == 1
        container = result[0]
        assert container["Id"] == "def456"
        assert container["Names"] == ["/another-container"]
        assert container["Image"] == "redis:alpine"
    
    @pytest.mark.asyncio
    async def test_transform_system_info(self, adapter):
        """Test system info response transformation."""
        
        mcp_result = {
            "id": "ABCD:1234:5678",
            "containers": 5,
            "containers_running": 3,
            "containers_paused": 0,
            "containers_stopped": 2,
            "images": 10,
            "driver": "overlay2",
            "kernel_version": "5.4.0-74-generic",
            "operating_system": "Ubuntu 20.04.2 LTS",
            "architecture": "x86_64",
            "ncpu": 4,
            "mem_total": 8589934592
        }
        
        result = await adapter._transform_system_info(mcp_result)
        
        # Verify standard Docker info fields
        assert result["ID"] == "ABCD:1234:5678"
        assert result["Containers"] == 5
        assert result["ContainersRunning"] == 3
        assert result["ContainersPaused"] == 0
        assert result["ContainersStopped"] == 2
        assert result["Images"] == 10
        assert result["Driver"] == "overlay2"
        assert result["KernelVersion"] == "5.4.0-74-generic"
        assert result["OperatingSystem"] == "Ubuntu 20.04.2 LTS"
        assert result["Architecture"] == "x86_64"
        assert result["NCPU"] == 4
        assert result["MemTotal"] == 8589934592
    
    @pytest.mark.asyncio
    async def test_transform_volume_list(self, adapter):
        """Test volume list response transformation."""
        
        mcp_result = {
            "volumes": [
                {
                    "name": "test-volume",
                    "driver": "local",
                    "mountpoint": "/var/lib/docker/volumes/test-volume/_data",
                    "created_at": "2023-01-01T00:00:00Z",
                    "labels": {"app": "test"},
                    "options": {},
                    "scope": "local"
                }
            ]
        }
        
        result = await adapter._transform_volume_list(mcp_result)
        
        assert "Volumes" in result
        assert "Warnings" in result
        assert len(result["Volumes"]) == 1
        
        volume = result["Volumes"][0]
        assert volume["Name"] == "test-volume"
        assert volume["Driver"] == "local"
        assert volume["Mountpoint"] == "/var/lib/docker/volumes/test-volume/_data"
        assert volume["CreatedAt"] == "2023-01-01T00:00:00Z"
        assert volume["Labels"] == {"app": "test"}
        assert volume["Scope"] == "local"
    
    def test_get_supported_operations(self, adapter):
        """Test getting supported operations."""
        
        # Add some tool mappings
        adapter.tool_mappings[DockerOperation.CONTAINER_LIST] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_LIST,
            mcp_tool_name="docker_ps",
            parameter_mapping={}
        )
        adapter.tool_mappings[DockerOperation.IMAGE_LIST] = MCPToolMapping(
            docker_operation=DockerOperation.IMAGE_LIST,
            mcp_tool_name="docker_images",
            parameter_mapping={}
        )
        
        operations = adapter.get_supported_operations()
        
        assert DockerOperation.CONTAINER_LIST in operations
        assert DockerOperation.IMAGE_LIST in operations
        assert len(operations) == 2
    
    def test_is_operation_supported(self, adapter):
        """Test checking if operation is supported."""
        
        # Add tool mapping
        adapter.tool_mappings[DockerOperation.CONTAINER_LIST] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_LIST,
            mcp_tool_name="docker_ps",
            parameter_mapping={}
        )
        
        assert adapter.is_operation_supported(DockerOperation.CONTAINER_LIST) is True
        assert adapter.is_operation_supported(DockerOperation.IMAGE_LIST) is False
    
    @pytest.mark.asyncio
    async def test_get_adapter_status(self, adapter, mock_session_manager):
        """Test getting adapter status."""
        
        # Set up some state
        adapter.available_tools = ["docker_ps", "docker_images"]
        adapter.tool_mappings[DockerOperation.CONTAINER_LIST] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_LIST,
            mcp_tool_name="docker_ps",
            parameter_mapping={}
        )
        
        status = await adapter.get_adapter_status()
        
        assert status["initialized"] is True
        assert status["session_active"] is True
        assert status["available_tools"] == 2
        assert status["supported_operations"] == 1
        assert "container_list" in status["operations"]
        assert status["tool_mappings"]["container_list"] == "docker_ps"
    
    @pytest.mark.asyncio
    async def test_discover_additional_mappings(self, adapter):
        """Test discovering additional tool mappings."""
        
        # Set available tools
        adapter.available_tools = [
            "docker_container_list",
            "docker_container_inspect", 
            "docker_image_ls",
            "docker_network_list",
            "unknown_tool"
        ]
        
        # Clear existing mappings
        adapter.tool_mappings.clear()
        
        await adapter._discover_additional_mappings()
        
        # Verify mappings were discovered
        assert DockerOperation.CONTAINER_LIST in adapter.tool_mappings
        assert adapter.tool_mappings[DockerOperation.CONTAINER_LIST].mcp_tool_name == "docker_container_list"
        
        assert DockerOperation.CONTAINER_INSPECT in adapter.tool_mappings
        assert adapter.tool_mappings[DockerOperation.CONTAINER_INSPECT].mcp_tool_name == "docker_container_inspect"
        
        assert DockerOperation.IMAGE_LIST in adapter.tool_mappings
        assert adapter.tool_mappings[DockerOperation.IMAGE_LIST].mcp_tool_name == "docker_image_ls"
        
        assert DockerOperation.NETWORK_LIST in adapter.tool_mappings
        assert adapter.tool_mappings[DockerOperation.NETWORK_LIST].mcp_tool_name == "docker_network_list"