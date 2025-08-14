"""Tests for MCP server discovery functionality."""

import pytest
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from ..core.mcp_discovery import (
    MCPServerDiscovery, 
    MCPServerInfo, 
    DockerMCPServerInfo,
    MCPTransportType,
    MCPCapability
)


class TestMCPServerDiscovery:
    """Test MCP server discovery functionality."""
    
    @pytest.fixture
    def discovery(self):
        """Create MCPServerDiscovery instance."""
        return MCPServerDiscovery()
    
    @pytest.mark.asyncio
    async def test_discover_mcp_servers_no_servers(self, discovery):
        """Test discovery when no servers are available."""
        
        # Mock all endpoint tests to return None
        with patch.object(discovery, '_test_http_endpoint', return_value=None), \
             patch.object(discovery, '_test_websocket_endpoint', return_value=None):
            
            servers = await discovery.discover_mcp_servers()
            
            assert len(servers) == 0
            assert discovery.docker_mcp_server is None
    
    @pytest.mark.asyncio
    async def test_discover_mcp_servers_http_server(self, discovery):
        """Test discovery of HTTP MCP server."""
        
        mock_server_info = MCPServerInfo(
            name="test-mcp-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS, MCPCapability.RESOURCES],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True,
            response_time_ms=100.0
        )
        
        async def mock_test_http(endpoint):
            if endpoint == "http://localhost:3000":
                return mock_server_info
            return None
        
        with patch.object(discovery, '_test_http_endpoint', side_effect=mock_test_http), \
             patch.object(discovery, '_test_websocket_endpoint', return_value=None), \
             patch.object(discovery, '_identify_docker_mcp_server'):
            
            servers = await discovery.discover_mcp_servers()
            
            assert len(servers) == 1
            assert "test-mcp-server" in servers
            assert servers["test-mcp-server"].endpoint_url == "http://localhost:3000"
    
    @pytest.mark.asyncio
    async def test_discover_mcp_servers_websocket_server(self, discovery):
        """Test discovery of WebSocket MCP server."""
        
        mock_server_info = MCPServerInfo(
            name="test-ws-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS],
            transport_type=MCPTransportType.WEBSOCKET,
            endpoint_url="ws://localhost:3000",
            is_available=True,
            response_time_ms=50.0
        )
        
        async def mock_test_websocket(endpoint):
            if endpoint == "ws://localhost:3000":
                return mock_server_info
            return None
        
        with patch.object(discovery, '_test_http_endpoint', return_value=None), \
             patch.object(discovery, '_test_websocket_endpoint', side_effect=mock_test_websocket), \
             patch.object(discovery, '_identify_docker_mcp_server'):
            
            servers = await discovery.discover_mcp_servers()
            
            assert len(servers) == 1
            assert "test-ws-server" in servers
    
    @pytest.mark.asyncio
    async def test_parse_mcp_response(self, discovery):
        """Test parsing MCP initialization response."""
        
        mcp_response = {
            "serverInfo": {
                "name": "docker-mcp-server",
                "version": "2.0.0"
            },
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "tools": {},
                "resources": {},
                "logging": {}
            }
        }
        
        server_info = await discovery._parse_mcp_response(
            "http://localhost:3000",
            MCPTransportType.HTTP,
            mcp_response,
            150.0
        )
        
        assert server_info.name == "docker-mcp-server"
        assert server_info.version == "2.0.0"
        assert server_info.protocol_version == "2024-11-05"
        assert server_info.transport_type == MCPTransportType.HTTP
        assert server_info.endpoint_url == "http://localhost:3000"
        assert server_info.response_time_ms == 150.0
        assert server_info.is_available is True
        
        # Check capabilities
        expected_capabilities = [MCPCapability.TOOLS, MCPCapability.RESOURCES, MCPCapability.LOGGING]
        assert all(cap in server_info.capabilities for cap in expected_capabilities)
    
    @pytest.mark.asyncio
    async def test_is_docker_mcp_server_by_name(self, discovery):
        """Test Docker MCP server identification by name."""
        
        server_info = MCPServerInfo(
            name="docker-desktop-mcp",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True
        )
        
        result = await discovery._is_docker_mcp_server(server_info)
        assert result is True
    
    @pytest.mark.asyncio
    async def test_is_docker_mcp_server_by_tools(self, discovery):
        """Test Docker MCP server identification by tools."""
        
        server_info = MCPServerInfo(
            name="generic-mcp-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True
        )
        
        # Mock get_server_tools to return Docker tools
        with patch.object(discovery, '_get_server_tools', return_value=["docker_ps", "docker_container_list"]):
            result = await discovery._is_docker_mcp_server(server_info)
            assert result is True
    
    @pytest.mark.asyncio
    async def test_is_docker_mcp_server_by_resources(self, discovery):
        """Test Docker MCP server identification by resources."""
        
        server_info = MCPServerInfo(
            name="generic-mcp-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.RESOURCES],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True
        )
        
        # Mock methods to return Docker resources
        with patch.object(discovery, '_get_server_tools', return_value=[]), \
             patch.object(discovery, '_get_server_resources', return_value=["containers", "images"]):
            
            result = await discovery._is_docker_mcp_server(server_info)
            assert result is True
    
    @pytest.mark.asyncio
    async def test_is_not_docker_mcp_server(self, discovery):
        """Test non-Docker MCP server identification."""
        
        server_info = MCPServerInfo(
            name="generic-mcp-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True
        )
        
        # Mock methods to return non-Docker tools/resources
        with patch.object(discovery, '_get_server_tools', return_value=["generic_tool"]), \
             patch.object(discovery, '_get_server_resources', return_value=["generic_resource"]):
            
            result = await discovery._is_docker_mcp_server(server_info)
            assert result is False
    
    @pytest.mark.asyncio
    async def test_get_docker_mcp_capabilities(self, discovery):
        """Test getting Docker MCP capabilities."""
        
        server_info = MCPServerInfo(
            name="docker-mcp-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS, MCPCapability.RESOURCES],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True,
            server_info={"dockerVersion": "20.10.17"}
        )
        
        # Mock tools and resources
        docker_tools = [
            "docker_container_list",
            "docker_image_list",
            "docker_network_list",
            "docker_volume_list",
            "docker_compose_up"
        ]
        docker_resources = ["containers", "images", "networks"]
        
        with patch.object(discovery, '_get_server_tools', return_value=docker_tools), \
             patch.object(discovery, '_get_server_resources', return_value=docker_resources):
            
            capabilities = await discovery._get_docker_mcp_capabilities(server_info)
            
            assert capabilities.docker_version == "20.10.17"
            assert capabilities.supports_containers is True
            assert capabilities.supports_images is True
            assert capabilities.supports_networks is True
            assert capabilities.supports_volumes is True
            assert capabilities.supports_compose is True
            assert capabilities.available_tools == docker_tools
            assert capabilities.available_resources == docker_resources
    
    @pytest.mark.asyncio
    async def test_validate_docker_mcp_server_success(self, discovery):
        """Test successful Docker MCP server validation."""
        
        # Set up mock Docker MCP server
        mock_server = MCPServerInfo(
            name="docker-mcp-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True
        )
        
        discovery.docker_mcp_server = mock_server
        
        # Mock validation methods
        with patch.object(discovery, '_test_mcp_connectivity', return_value=True), \
             patch.object(discovery, '_test_docker_functionality', return_value=True):
            
            is_valid, error_msg = await discovery.validate_docker_mcp_server()
            
            assert is_valid is True
            assert "successful" in error_msg
    
    @pytest.mark.asyncio
    async def test_validate_docker_mcp_server_not_found(self, discovery):
        """Test Docker MCP server validation when server not found."""
        
        discovery.docker_mcp_server = None
        
        is_valid, error_msg = await discovery.validate_docker_mcp_server()
        
        assert is_valid is False
        assert "not found" in error_msg
    
    @pytest.mark.asyncio
    async def test_validate_docker_mcp_server_not_available(self, discovery):
        """Test Docker MCP server validation when server not available."""
        
        mock_server = MCPServerInfo(
            name="docker-mcp-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=False,
            error_message="Connection refused"
        )
        
        discovery.docker_mcp_server = mock_server
        
        is_valid, error_msg = await discovery.validate_docker_mcp_server()
        
        assert is_valid is False
        assert "not available" in error_msg
        assert "Connection refused" in error_msg
    
    @pytest.mark.asyncio
    async def test_validate_docker_mcp_server_connectivity_failed(self, discovery):
        """Test Docker MCP server validation when connectivity test fails."""
        
        mock_server = MCPServerInfo(
            name="docker-mcp-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True
        )
        
        discovery.docker_mcp_server = mock_server
        
        # Mock connectivity test to fail
        with patch.object(discovery, '_test_mcp_connectivity', return_value=False):
            
            is_valid, error_msg = await discovery.validate_docker_mcp_server()
            
            assert is_valid is False
            assert "Failed to connect" in error_msg
    
    @pytest.mark.asyncio
    async def test_validate_docker_mcp_server_functionality_failed(self, discovery):
        """Test Docker MCP server validation when functionality test fails."""
        
        mock_server = MCPServerInfo(
            name="docker-mcp-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True
        )
        
        discovery.docker_mcp_server = mock_server
        
        # Mock tests
        with patch.object(discovery, '_test_mcp_connectivity', return_value=True), \
             patch.object(discovery, '_test_docker_functionality', return_value=False):
            
            is_valid, error_msg = await discovery.validate_docker_mcp_server()
            
            assert is_valid is False
            assert "lacks required Docker functionality" in error_msg
    
    @pytest.mark.asyncio
    async def test_get_mcp_server_health(self, discovery):
        """Test getting MCP server health."""
        
        mock_server = MCPServerInfo(
            name="test-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True
        )
        
        discovery.discovered_servers["test-server"] = mock_server
        
        # Mock connectivity test
        with patch.object(discovery, '_test_mcp_connectivity', return_value=True):
            
            health = await discovery.get_mcp_server_health("test-server")
            
            assert health["available"] is True
            assert "response_time_ms" in health
            assert "last_check" in health
            assert health["endpoint"] == "http://localhost:3000"
            assert health["transport"] == "http"
            assert health["version"] == "1.0.0"
    
    @pytest.mark.asyncio
    async def test_get_mcp_server_health_not_found(self, discovery):
        """Test getting health for non-existent server."""
        
        health = await discovery.get_mcp_server_health("non-existent")
        
        assert health["available"] is False
        assert "not found" in health["error"]
    
    @pytest.mark.asyncio
    async def test_get_mcp_server_health_connectivity_failed(self, discovery):
        """Test getting health when connectivity fails."""
        
        mock_server = MCPServerInfo(
            name="test-server",
            version="1.0.0",
            protocol_version="2024-11-05",
            capabilities=[MCPCapability.TOOLS],
            transport_type=MCPTransportType.HTTP,
            endpoint_url="http://localhost:3000",
            is_available=True
        )
        
        discovery.discovered_servers["test-server"] = mock_server
        
        # Mock connectivity test to fail
        with patch.object(discovery, '_test_mcp_connectivity', side_effect=Exception("Connection failed")):
            
            health = await discovery.get_mcp_server_health("test-server")
            
            assert health["available"] is False
            assert "Connection failed" in health["error"]