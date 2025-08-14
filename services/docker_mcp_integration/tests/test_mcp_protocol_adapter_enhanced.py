"""Enhanced unit tests for MCP protocol adapter functionality."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime
from typing import Dict, Any

from ..core.docker_mcp_adapter import (
    DockerMCPAdapter, DockerAPIRequest, DockerAPIResponse, 
    DockerOperation, MCPToolMapping
)
from ..core.mcp_session import MCPSessionManager, MCPSessionConfig
from ..core.mcp_client import MCPMessage
from ..core.exceptions import MCPConnectionError, MCPProtocolError


class TestDockerMCPAdapterProtocol:
    """Test MCP protocol-specific functionality of Docker MCP adapter."""
    
    @pytest.fixture
    def mock_session_manager(self):
        """Create mock MCP session manager with protocol capabilities."""
        session = AsyncMock(spec=MCPSessionManager)
        session.is_active.return_value = True
        session.get_session_info.return_value = {
            "protocol_version": "2024-11-05",
            "server_name": "docker-desktop-mcp",
            "server_version": "1.0.0"
        }
        return session
    
    @pytest.fixture
    def adapter(self, mock_session_manager):
        """Create DockerMCPAdapter instance with protocol setup."""
        adapter = DockerMCPAdapter(mock_session_manager)
        # Pre-populate with some tool mappings for testing
        adapter.tool_mappings[DockerOperation.CONTAINER_LIST] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_LIST,
            mcp_tool_name="docker_ps",
            parameter_mapping={"all": "all", "filters": "filters"}
        )
        return adapter
    
    @pytest.mark.asyncio
    async def test_protocol_version_negotiation(self, adapter, mock_session_manager):
        """Test MCP protocol version negotiation."""
        
        # Mock protocol negotiation response
        negotiation_response = MCPMessage(
            id=1,
            result={
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {"listChanged": True},
                    "resources": {"subscribe": True, "listChanged": True}
                },
                "serverInfo": {
                    "name": "docker-desktop-mcp",
                    "version": "1.0.0"
                }
            }
        )
        
        mock_session_manager.send_request.return_value = negotiation_response
        
        result = await adapter._negotiate_protocol_version()
        
        assert result is True
        assert adapter.protocol_version == "2024-11-05"
        assert adapter.server_capabilities["tools"]["listChanged"] is True
        
        mock_session_manager.send_request.assert_called_with(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "roots": {"listChanged": True},
                    "sampling": {}
                },
                "clientInfo": {
                    "name": "aura-docker-mcp-integration",
                    "version": "1.0.0"
                }
            }
        )
    
    @pytest.mark.asyncio
    async def test_protocol_version_mismatch(self, adapter, mock_session_manager):
        """Test handling of protocol version mismatch."""
        
        # Mock unsupported protocol version
        negotiation_response = MCPMessage(
            id=1,
            error={
                "code": -32602,
                "message": "Unsupported protocol version",
                "data": {"supported_versions": ["2024-10-07"]}
            }
        )
        
        mock_session_manager.send_request.return_value = negotiation_response
        
        result = await adapter._negotiate_protocol_version()
        
        assert result is False
        assert adapter.protocol_version is None
    
    @pytest.mark.asyncio
    async def test_tool_discovery_with_capabilities(self, adapter, mock_session_manager):
        """Test tool discovery with server capabilities."""
        
        # Mock tools/list response with detailed capabilities
        tools_response = MCPMessage(
            id=1,
            result={
                "tools": [
                    {
                        "name": "docker_ps",
                        "description": "List Docker containers",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "all": {"type": "boolean", "description": "Show all containers"},
                                "filters": {"type": "object", "description": "Filter containers"}
                            }
                        }
                    },
                    {
                        "name": "docker_inspect",
                        "description": "Inspect Docker container",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "container": {"type": "string", "description": "Container ID or name"}
                            },
                            "required": ["container"]
                        }
                    }
                ]
            }
        )
        
        mock_session_manager.send_request.return_value = tools_response
        
        await adapter._discover_available_tools()
        
        assert len(adapter.available_tools) == 2
        assert "docker_ps" in adapter.available_tools
        assert "docker_inspect" in adapter.available_tools
        
        # Verify tool schemas were stored
        assert "docker_ps" in adapter.tool_schemas
        assert adapter.tool_schemas["docker_ps"]["inputSchema"]["properties"]["all"]["type"] == "boolean"
    
    @pytest.mark.asyncio
    async def test_parameter_validation_against_schema(self, adapter):
        """Test parameter validation against MCP tool schema."""
        
        # Set up tool schema
        adapter.tool_schemas["docker_ps"] = {
            "inputSchema": {
                "type": "object",
                "properties": {
                    "all": {"type": "boolean"},
                    "filters": {"type": "object"}
                }
            }
        }
        
        mapping = adapter.tool_mappings[DockerOperation.CONTAINER_LIST]
        
        # Valid parameters
        valid_request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={"all": True},
            filters={"status": ["running"]}
        )
        
        mcp_params = await adapter._translate_parameters(valid_request, mapping)
        validation_result = await adapter._validate_parameters_against_schema(
            "docker_ps", mcp_params
        )
        
        assert validation_result["valid"] is True
        
        # Invalid parameters
        invalid_request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={"all": "invalid_boolean"},  # Should be boolean
            filters={"status": ["running"]}
        )
        
        mcp_params = await adapter._translate_parameters(invalid_request, mapping)
        validation_result = await adapter._validate_parameters_against_schema(
            "docker_ps", mcp_params
        )
        
        assert validation_result["valid"] is False
        assert "type" in validation_result["errors"][0]
    
    @pytest.mark.asyncio
    async def test_mcp_message_serialization(self, adapter, mock_session_manager):
        """Test MCP message serialization and deserialization."""
        
        # Test request serialization
        request_data = {
            "name": "docker_ps",
            "arguments": {"all": True, "filters": {"status": ["running"]}}
        }
        
        serialized = await adapter._serialize_mcp_request("tools/call", request_data)
        
        assert serialized["method"] == "tools/call"
        assert serialized["params"] == request_data
        assert "id" in serialized
        
        # Test response deserialization
        mcp_response = {
            "id": 1,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": '[{"Id": "container123", "Names": ["/test"]}]'
                    }
                ]
            }
        }
        
        deserialized = await adapter._deserialize_mcp_response(mcp_response)
        
        assert deserialized["success"] is True
        assert "container123" in deserialized["data"][0]["Id"]
    
    @pytest.mark.asyncio
    async def test_streaming_response_handling(self, adapter, mock_session_manager):
        """Test handling of streaming MCP responses."""
        
        # Mock streaming logs response
        streaming_responses = [
            MCPMessage(id=1, result={"content": [{"type": "text", "text": "Log line 1\n"}]}),
            MCPMessage(id=1, result={"content": [{"type": "text", "text": "Log line 2\n"}]}),
            MCPMessage(id=1, result={"content": [{"type": "text", "text": "Log line 3\n"}]})
        ]
        
        mock_session_manager.send_streaming_request.return_value = streaming_responses
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LOGS,
            parameters={"container_id": "test123", "follow": True}
        )
        
        # Add logs mapping
        adapter.tool_mappings[DockerOperation.CONTAINER_LOGS] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_LOGS,
            mcp_tool_name="docker_logs",
            parameter_mapping={"container_id": "container", "follow": "follow"}
        )
        
        response = await adapter.execute_docker_operation_streaming(request)
        
        assert response.success is True
        assert len(response.data) == 3
        assert response.data[0] == "Log line 1\n"
        assert response.data[1] == "Log line 2\n"
        assert response.data[2] == "Log line 3\n"
    
    @pytest.mark.asyncio
    async def test_mcp_error_code_mapping_comprehensive(self, adapter):
        """Test comprehensive MCP error code mapping."""
        
        test_cases = [
            # JSON-RPC standard errors
            (-32700, "Parse error", "PARSE_ERROR"),
            (-32600, "Invalid Request", "INVALID_REQUEST"),
            (-32601, "Method not found", "METHOD_NOT_FOUND"),
            (-32602, "Invalid params", "INVALID_PARAMS"),
            (-32603, "Internal error", "INTERNAL_ERROR"),
            
            # Docker-specific errors
            (404, "Container not found", "CONTAINER_NOT_FOUND"),
            (404, "Image not found", "IMAGE_NOT_FOUND"),
            (404, "Network not found", "NETWORK_NOT_FOUND"),
            (404, "Volume not found", "VOLUME_NOT_FOUND"),
            (403, "Permission denied", "PERMISSION_DENIED"),
            (409, "Container already running", "CONFLICT_ERROR"),
            (500, "Docker daemon error", "DOCKER_DAEMON_ERROR"),
            
            # Connection and timeout errors
            ("TIMEOUT", "Operation timed out", "TIMEOUT_ERROR"),
            ("CONNECTION_ERROR", "Connection failed", "CONNECTION_ERROR"),
            ("UNKNOWN", "Unknown error", "DOCKER_API_ERROR")
        ]
        
        for mcp_code, mcp_message, expected_docker_code in test_cases:
            docker_code = adapter._map_mcp_error_code(mcp_code, mcp_message)
            assert docker_code == expected_docker_code, f"Failed for {mcp_code}: {mcp_message}"
    
    @pytest.mark.asyncio
    async def test_resource_subscription_handling(self, adapter, mock_session_manager):
        """Test MCP resource subscription for real-time updates."""
        
        # Mock resource subscription
        subscription_response = MCPMessage(
            id=1,
            result={"subscribed": True}
        )
        
        mock_session_manager.send_request.return_value = subscription_response
        
        result = await adapter.subscribe_to_docker_events()
        
        assert result is True
        
        mock_session_manager.send_request.assert_called_with(
            "resources/subscribe",
            {"uri": "docker://events"}
        )
        
        # Mock resource update notification
        update_notification = {
            "method": "notifications/resources/updated",
            "params": {
                "uri": "docker://events",
                "content": [
                    {
                        "type": "text",
                        "text": '{"Type": "container", "Action": "start", "Actor": {"ID": "container123"}}'
                    }
                ]
            }
        }
        
        processed_event = await adapter._process_resource_update(update_notification)
        
        assert processed_event["type"] == "container"
        assert processed_event["action"] == "start"
        assert processed_event["container_id"] == "container123"
    
    @pytest.mark.asyncio
    async def test_batch_operation_support(self, adapter, mock_session_manager):
        """Test batch operation support for multiple Docker operations."""
        
        # Mock batch response
        batch_response = MCPMessage(
            id=1,
            result={
                "results": [
                    {"success": True, "data": [{"Id": "container1"}]},
                    {"success": True, "data": [{"Id": "container2"}]},
                    {"success": False, "error": "Container not found"}
                ]
            }
        )
        
        mock_session_manager.send_request.return_value = batch_response
        
        batch_requests = [
            DockerAPIRequest(
                operation=DockerOperation.CONTAINER_INSPECT,
                parameters={"container_id": "container1"}
            ),
            DockerAPIRequest(
                operation=DockerOperation.CONTAINER_INSPECT,
                parameters={"container_id": "container2"}
            ),
            DockerAPIRequest(
                operation=DockerOperation.CONTAINER_INSPECT,
                parameters={"container_id": "nonexistent"}
            )
        ]
        
        # Add inspect mapping
        adapter.tool_mappings[DockerOperation.CONTAINER_INSPECT] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_INSPECT,
            mcp_tool_name="docker_inspect",
            parameter_mapping={"container_id": "container"}
        )
        
        responses = await adapter.execute_batch_operations(batch_requests)
        
        assert len(responses) == 3
        assert responses[0].success is True
        assert responses[1].success is True
        assert responses[2].success is False
        assert responses[0].data[0]["Id"] == "container1"
        assert responses[1].data[0]["Id"] == "container2"
    
    @pytest.mark.asyncio
    async def test_connection_recovery_handling(self, adapter, mock_session_manager):
        """Test connection recovery and reconnection handling."""
        
        # Simulate connection loss
        mock_session_manager.is_active.return_value = False
        mock_session_manager.send_request.side_effect = MCPConnectionError("Connection lost")
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={}
        )
        
        # First attempt should fail
        response = await adapter.execute_docker_operation(request)
        
        assert response.success is False
        assert response.error_code == "CONNECTION_ERROR"
        
        # Simulate successful reconnection
        mock_session_manager.is_active.return_value = True
        mock_session_manager.send_request.side_effect = None
        mock_session_manager.send_request.return_value = MCPMessage(
            id=1,
            result={"containers": []}
        )
        
        # Should trigger reconnection and succeed
        with patch.object(adapter, '_handle_connection_recovery', return_value=True):
            response = await adapter.execute_docker_operation(request)
            
            assert response.success is True
    
    @pytest.mark.asyncio
    async def test_protocol_capability_detection(self, adapter, mock_session_manager):
        """Test detection and utilization of server protocol capabilities."""
        
        # Mock server with limited capabilities
        adapter.server_capabilities = {
            "tools": {"listChanged": False},
            "resources": {"subscribe": False, "listChanged": False}
        }
        
        # Test capability-aware behavior
        supports_tool_changes = adapter._supports_capability("tools", "listChanged")
        supports_resource_subscription = adapter._supports_capability("resources", "subscribe")
        
        assert supports_tool_changes is False
        assert supports_resource_subscription is False
        
        # Verify adapter adapts behavior based on capabilities
        result = await adapter.subscribe_to_docker_events()
        assert result is False  # Should fail gracefully when not supported
    
    @pytest.mark.asyncio
    async def test_mcp_session_lifecycle_management(self, adapter, mock_session_manager):
        """Test MCP session lifecycle management."""
        
        # Test session initialization
        mock_session_manager.initialize.return_value = True
        
        result = await adapter._initialize_mcp_session()
        
        assert result is True
        mock_session_manager.initialize.assert_called_once()
        
        # Test session health monitoring
        mock_session_manager.get_health_status.return_value = {
            "connected": True,
            "last_ping": datetime.utcnow(),
            "message_count": 42
        }
        
        health = await adapter.get_session_health()
        
        assert health["connected"] is True
        assert health["message_count"] == 42
        
        # Test session cleanup
        await adapter._cleanup_mcp_session()
        
        mock_session_manager.close.assert_called_once()
    
    def test_adapter_metrics_collection(self, adapter):
        """Test adapter metrics collection and reporting."""
        
        # Simulate some operations
        adapter.metrics.total_requests = 100
        adapter.metrics.successful_requests = 85
        adapter.metrics.failed_requests = 15
        adapter.metrics.average_response_time = 0.25
        
        metrics = adapter.get_adapter_metrics()
        
        assert metrics["total_requests"] == 100
        assert metrics["success_rate"] == 0.85
        assert metrics["failure_rate"] == 0.15
        assert metrics["average_response_time"] == 0.25
        
        # Test metrics reset
        adapter.reset_metrics()
        
        reset_metrics = adapter.get_adapter_metrics()
        assert reset_metrics["total_requests"] == 0
        assert reset_metrics["successful_requests"] == 0