"""Tests for MCP client protocol handler."""

import pytest
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from ..core.mcp_client import (
    MCPClient, MCPHTTPTransport, MCPWebSocketTransport,
    MCPMessage, MCPConnectionState, MCPMethod,
    MCPClientInfo, MCPServerCapabilities, MCPInitializeParams
)


class TestMCPMessage:
    """Test MCP message handling."""
    
    def test_mcp_message_to_dict(self):
        """Test MCPMessage to_dict conversion."""
        message = MCPMessage(
            id=1,
            method="test_method",
            params={"key": "value"}
        )
        
        result = message.to_dict()
        
        assert result["jsonrpc"] == "2.0"
        assert result["id"] == 1
        assert result["method"] == "test_method"
        assert result["params"] == {"key": "value"}
        assert "result" not in result  # None values excluded
        assert "error" not in result
    
    def test_mcp_message_from_dict(self):
        """Test MCPMessage from_dict creation."""
        data = {
            "jsonrpc": "2.0",
            "id": 2,
            "result": {"success": True},
            "extra_field": "ignored"  # Should be ignored
        }
        
        message = MCPMessage.from_dict(data)
        
        assert message.jsonrpc == "2.0"
        assert message.id == 2
        assert message.result == {"success": True}
        assert message.method is None
        assert message.params is None


class TestMCPHTTPTransport:
    """Test HTTP transport implementation."""
    
    @pytest.fixture
    def http_transport(self):
        """Create HTTP transport instance."""
        return MCPHTTPTransport("http://localhost:3000", timeout=5.0)
    
    @pytest.mark.asyncio
    async def test_http_transport_connect(self, http_transport):
        """Test HTTP transport connection."""
        with patch('aiohttp.ClientSession') as mock_session_class:
            mock_session = AsyncMock()
            mock_session_class.return_value = mock_session
            
            result = await http_transport.connect()
            
            assert result is True
            assert http_transport.is_connected() is True
            mock_session_class.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_http_transport_disconnect(self, http_transport):
        """Test HTTP transport disconnection."""
        # Set up connected state
        http_transport.session = AsyncMock()
        http_transport._connected = True
        
        await http_transport.disconnect()
        
        assert http_transport.is_connected() is False
        http_transport.session.close.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_http_transport_send_and_receive_success(self, http_transport):
        """Test successful HTTP send and receive."""
        # Set up mock session
        mock_session = AsyncMock()
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json.return_value = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"success": True}
        }
        
        mock_session.post.return_value.__aenter__.return_value = mock_response
        http_transport.session = mock_session
        
        message = MCPMessage(id=1, method="test", params={})
        
        response = await http_transport.send_and_receive(message)
        
        assert response is not None
        assert response.id == 1
        assert response.result == {"success": True}
        
        # Verify request was made correctly
        mock_session.post.assert_called_once()
        call_args = mock_session.post.call_args
        assert call_args[0][0] == "http://localhost:3000"
        assert "json" in call_args[1]
    
    @pytest.mark.asyncio
    async def test_http_transport_send_and_receive_error(self, http_transport):
        """Test HTTP send and receive with server error."""
        # Set up mock session with error response
        mock_session = AsyncMock()
        mock_response = AsyncMock()
        mock_response.status = 500
        
        mock_session.post.return_value.__aenter__.return_value = mock_response
        http_transport.session = mock_session
        
        message = MCPMessage(id=1, method="test", params={})
        
        response = await http_transport.send_and_receive(message)
        
        assert response is None


class TestMCPWebSocketTransport:
    """Test WebSocket transport implementation."""
    
    @pytest.fixture
    def ws_transport(self):
        """Create WebSocket transport instance."""
        return MCPWebSocketTransport("ws://localhost:3000", timeout=5.0)
    
    @pytest.mark.asyncio
    async def test_ws_transport_connect(self, ws_transport):
        """Test WebSocket transport connection."""
        with patch('websockets.connect') as mock_connect:
            mock_websocket = AsyncMock()
            mock_connect.return_value = mock_websocket
            
            result = await ws_transport.connect()
            
            assert result is True
            assert ws_transport.is_connected() is True
            mock_connect.assert_called_once_with(
                "ws://localhost:3000",
                timeout=5.0,
                ping_interval=20,
                ping_timeout=10
            )
    
    @pytest.mark.asyncio
    async def test_ws_transport_send_message(self, ws_transport):
        """Test WebSocket message sending."""
        # Set up mock websocket
        mock_websocket = AsyncMock()
        ws_transport.websocket = mock_websocket
        ws_transport._connected = True
        
        message = MCPMessage(id=1, method="test", params={"key": "value"})
        
        result = await ws_transport.send_message(message)
        
        assert result is True
        mock_websocket.send.assert_called_once()
        
        # Verify message was serialized correctly
        sent_data = mock_websocket.send.call_args[0][0]
        parsed_data = json.loads(sent_data)
        assert parsed_data["id"] == 1
        assert parsed_data["method"] == "test"
    
    @pytest.mark.asyncio
    async def test_ws_transport_receive_message(self, ws_transport):
        """Test WebSocket message receiving."""
        # Set up receive queue with test message
        test_message_data = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"success": True}
        }
        
        await ws_transport.receive_queue.put(test_message_data)
        
        message = await ws_transport.receive_message()
        
        assert message is not None
        assert message.id == 1
        assert message.result == {"success": True}


class TestMCPClient:
    """Test MCP client functionality."""
    
    @pytest.fixture
    def mock_transport(self):
        """Create mock transport."""
        transport = AsyncMock(spec=MCPHTTPTransport)
        transport.connect.return_value = True
        transport.is_connected.return_value = True
        return transport
    
    @pytest.fixture
    def mcp_client(self, mock_transport):
        """Create MCP client with mock transport."""
        return MCPClient(
            transport=mock_transport,
            client_name="test-client",
            client_version="1.0.0"
        )
    
    @pytest.mark.asyncio
    async def test_mcp_client_connect_success(self, mcp_client, mock_transport):
        """Test successful MCP client connection."""
        # Mock successful initialization response
        init_response = MCPMessage(
            id=1,
            result={
                "serverInfo": {
                    "name": "test-server",
                    "version": "1.0.0"
                },
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {},
                    "resources": {}
                }
            }
        )
        
        # Mock transport methods
        mock_transport.send_and_receive.return_value = init_response
        
        result = await mcp_client.connect()
        
        assert result is True
        assert mcp_client.state == MCPConnectionState.INITIALIZED
        assert mcp_client.server_info["name"] == "test-server"
        assert mcp_client.server_capabilities is not None
        
        # Verify initialization sequence
        mock_transport.connect.assert_called_once()
        mock_transport.send_and_receive.assert_called()
    
    @pytest.mark.asyncio
    async def test_mcp_client_connect_transport_failure(self, mcp_client, mock_transport):
        """Test MCP client connection with transport failure."""
        mock_transport.connect.return_value = False
        
        result = await mcp_client.connect()
        
        assert result is False
        assert mcp_client.state == MCPConnectionState.ERROR
    
    @pytest.mark.asyncio
    async def test_mcp_client_connect_initialization_failure(self, mcp_client, mock_transport):
        """Test MCP client connection with initialization failure."""
        # Mock initialization error response
        init_response = MCPMessage(
            id=1,
            error={
                "code": -1,
                "message": "Initialization failed"
            }
        )
        
        mock_transport.send_and_receive.return_value = init_response
        
        result = await mcp_client.connect()
        
        assert result is False
        assert mcp_client.state == MCPConnectionState.ERROR
    
    @pytest.mark.asyncio
    async def test_mcp_client_send_request_http(self, mcp_client, mock_transport):
        """Test sending request via HTTP transport."""
        # Set up initialized client
        mcp_client.state = MCPConnectionState.INITIALIZED
        
        # Mock response
        response = MCPMessage(
            id=2,
            result={"data": "test"}
        )
        mock_transport.send_and_receive.return_value = response
        
        result = await mcp_client.send_request("test_method", {"param": "value"})
        
        assert result is not None
        assert result.result == {"data": "test"}
        
        # Verify request was sent correctly
        mock_transport.send_and_receive.assert_called()
        sent_message = mock_transport.send_and_receive.call_args[0][0]
        assert sent_message.method == "test_method"
        assert sent_message.params == {"param": "value"}
    
    @pytest.mark.asyncio
    async def test_mcp_client_send_request_not_initialized(self, mcp_client, mock_transport):
        """Test sending request when client not initialized."""
        # Client not initialized
        mcp_client.state = MCPConnectionState.CONNECTED
        
        result = await mcp_client.send_request("test_method", {})
        
        assert result is None
        mock_transport.send_and_receive.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_mcp_client_send_notification(self, mcp_client, mock_transport):
        """Test sending notification."""
        mcp_client.state = MCPConnectionState.INITIALIZED
        
        await mcp_client.send_notification("test_notification", {"data": "test"})
        
        mock_transport.send_message.assert_called_once()
        sent_message = mock_transport.send_message.call_args[0][0]
        assert sent_message.method == "test_notification"
        assert sent_message.params == {"data": "test"}
        assert sent_message.id is None  # Notifications don't have IDs
    
    @pytest.mark.asyncio
    async def test_mcp_client_disconnect(self, mcp_client, mock_transport):
        """Test MCP client disconnection."""
        # Set up connected state
        mcp_client.state = MCPConnectionState.INITIALIZED
        
        await mcp_client.disconnect()
        
        assert mcp_client.state == MCPConnectionState.DISCONNECTED
        mock_transport.disconnect.assert_called_once()
    
    def test_mcp_client_add_notification_handler(self, mcp_client):
        """Test adding notification handler."""
        handler_called = False
        
        def test_handler(params):
            nonlocal handler_called
            handler_called = True
        
        mcp_client.add_notification_handler("test_notification", test_handler)
        
        assert "test_notification" in mcp_client.notification_handlers
        assert test_handler in mcp_client.notification_handlers["test_notification"]
    
    def test_mcp_client_add_connection_handler(self, mcp_client):
        """Test adding connection state handler."""
        handler_called = False
        
        def test_handler(state):
            nonlocal handler_called
            handler_called = True
        
        mcp_client.add_connection_handler(test_handler)
        
        assert test_handler in mcp_client.connection_handlers
    
    @pytest.mark.asyncio
    async def test_mcp_client_websocket_message_handling(self):
        """Test WebSocket message handling."""
        # Create WebSocket transport
        ws_transport = AsyncMock(spec=MCPWebSocketTransport)
        ws_transport.connect.return_value = True
        ws_transport.is_connected.return_value = True
        
        client = MCPClient(ws_transport)
        
        # Mock initialization
        init_response = MCPMessage(
            id=1,
            result={
                "serverInfo": {"name": "test"},
                "protocolVersion": "2024-11-05",
                "capabilities": {}
            }
        )
        
        # Set up message queue simulation
        message_queue = asyncio.Queue()
        
        async def mock_receive():
            return await message_queue.get()
        
        ws_transport.receive_message = mock_receive
        
        # Start connection (this would normally start the message handler)
        client.state = MCPConnectionState.INITIALIZED
        
        # Test notification handling
        notification_received = False
        
        def notification_handler(params):
            nonlocal notification_received
            notification_received = True
        
        client.add_notification_handler("test_notification", notification_handler)
        
        # Simulate receiving a notification
        notification = MCPMessage(method="test_notification", params={"data": "test"})
        await client._handle_message(notification)
        
        assert notification_received is True