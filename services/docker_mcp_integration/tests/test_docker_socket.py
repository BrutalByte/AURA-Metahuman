"""Tests for Docker socket integration functionality."""

import pytest
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch, mock_open
from pathlib import Path

from ..core.docker_socket_client import (
    DockerSocketClient, DockerSocketConfig, 
    DockerSocketConnectionError, DockerSocketPermissionError
)
from ..core.docker_socket_manager import (
    DockerSocketManager, SocketSecurityPolicy, SocketAccessLevel
)
from ..core.docker_mcp_adapter import DockerAPIRequest, DockerOperation


class TestDockerSocketClient:
    """Test Docker socket client functionality."""
    
    @pytest.fixture
    def socket_config(self):
        """Create socket config for testing."""
        return DockerSocketConfig(
            socket_path="/var/run/docker.sock",
            api_version="v1.41",
            timeout=5.0
        )
    
    @pytest.fixture
    def socket_client(self, socket_config):
        """Create socket client for testing."""
        return DockerSocketClient(socket_config)
    
    @pytest.mark.asyncio
    async def test_socket_client_connect_success(self, socket_client):
        """Test successful socket connection."""
        
        with patch.object(socket_client, '_verify_socket_permissions'), \
             patch('aiohttp.UnixConnector') as mock_connector, \
             patch('aiohttp.ClientSession') as mock_session, \
             patch.object(socket_client, '_test_connection', return_value=True):
            
            mock_connector_instance = MagicMock()
            mock_connector.return_value = mock_connector_instance
            
            mock_session_instance = AsyncMock()
            mock_session.return_value = mock_session_instance
            
            result = await socket_client.connect()
            
            assert result is True
            assert socket_client.is_connected is True
            assert socket_client.connector is not None
            assert socket_client.session is not None
    
    @pytest.mark.asyncio
    async def test_socket_client_connect_permission_error(self, socket_client):
        """Test socket connection with permission error."""
        
        with patch.object(socket_client, '_verify_socket_permissions', 
                         side_effect=DockerSocketPermissionError("Permission denied")):
            
            result = await socket_client.connect()
            
            assert result is False
            assert socket_client.is_connected is False
    
    @pytest.mark.asyncio
    async def test_socket_client_connect_test_failure(self, socket_client):
        """Test socket connection with test failure."""
        
        with patch.object(socket_client, '_verify_socket_permissions'), \
             patch('aiohttp.UnixConnector'), \
             patch('aiohttp.ClientSession'), \
             patch.object(socket_client, '_test_connection', return_value=False):
            
            result = await socket_client.connect()
            
            assert result is False
            assert socket_client.is_connected is False
    
    @pytest.mark.asyncio
    async def test_verify_socket_permissions_success(self, socket_client):
        """Test successful socket permission verification."""
        
        with patch('pathlib.Path.exists', return_value=True), \
             patch('pathlib.Path.stat') as mock_stat, \
             patch('stat.S_ISSOCK', return_value=True), \
             patch('os.access', return_value=True), \
             patch('socket.socket') as mock_socket_class:
            
            # Mock socket stat
            mock_stat.return_value.st_mode = 0o140000  # Socket mode
            
            # Mock socket connection
            mock_socket = MagicMock()
            mock_socket_class.return_value = mock_socket
            
            # Should not raise exception
            await socket_client._verify_socket_permissions()
            
            mock_socket.connect.assert_called_once_with(socket_client.config.socket_path)
            mock_socket.close.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_verify_socket_permissions_not_exists(self, socket_client):
        """Test socket permission verification when socket doesn't exist."""
        
        with patch('pathlib.Path.exists', return_value=False):
            
            with pytest.raises(DockerSocketPermissionError, match="not found"):
                await socket_client._verify_socket_permissions()
    
    @pytest.mark.asyncio
    async def test_verify_socket_permissions_not_socket(self, socket_client):
        """Test socket permission verification when path is not a socket."""
        
        with patch('pathlib.Path.exists', return_value=True), \
             patch('pathlib.Path.stat') as mock_stat, \
             patch('stat.S_ISSOCK', return_value=False):
            
            mock_stat.return_value.st_mode = 0o100000  # Regular file mode
            
            with pytest.raises(DockerSocketPermissionError, match="not a socket"):
                await socket_client._verify_socket_permissions()
    
    @pytest.mark.asyncio
    async def test_verify_socket_permissions_no_access(self, socket_client):
        """Test socket permission verification with insufficient permissions."""
        
        with patch('pathlib.Path.exists', return_value=True), \
             patch('pathlib.Path.stat') as mock_stat, \
             patch('stat.S_ISSOCK', return_value=True), \
             patch('os.access', return_value=False):
            
            mock_stat.return_value.st_mode = 0o140000  # Socket mode
            
            with pytest.raises(DockerSocketPermissionError, match="Insufficient permissions"):
                await socket_client._verify_socket_permissions()
    
    @pytest.mark.asyncio
    async def test_make_request_success(self, socket_client):
        """Test successful API request."""
        
        # Set up connected client
        socket_client.is_connected = True
        socket_client.session = AsyncMock()
        
        # Mock response
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.headers = {"Content-Type": "application/json"}
        mock_response.json.return_value = {"test": "data"}
        
        socket_client.session.request.return_value.__aenter__.return_value = mock_response
        
        result = await socket_client._make_request("GET", "/test")
        
        assert result["status"] == 200
        assert result["data"] == {"test": "data"}
        
        socket_client.session.request.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_make_request_not_connected(self, socket_client):
        """Test API request when not connected."""
        
        socket_client.is_connected = False
        
        with pytest.raises(DockerSocketConnectionError, match="Not connected"):
            await socket_client._make_request("GET", "/test")
    
    @pytest.mark.asyncio
    async def test_list_containers(self, socket_client):
        """Test listing containers."""
        
        socket_client.is_connected = True
        
        mock_containers = [
            {"Id": "container1", "Names": ["/test1"]},
            {"Id": "container2", "Names": ["/test2"]}
        ]
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {
                "status": 200,
                "data": mock_containers
            }
            
            result = await socket_client.list_containers(all=True)
            
            assert result == mock_containers
            mock_request.assert_called_once_with(
                "GET", "/containers/json", 
                params={"all": "true"}
            )
    
    @pytest.mark.asyncio
    async def test_list_containers_with_filters(self, socket_client):
        """Test listing containers with filters."""
        
        socket_client.is_connected = True
        
        filters = {"status": ["running"], "name": "test"}
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {"status": 200, "data": []}
            
            await socket_client.list_containers(filters=filters)
            
            # Verify filters were properly formatted
            call_args = mock_request.call_args
            params = call_args[1]["params"]
            
            assert "filters" in params
            filter_data = json.loads(params["filters"])
            assert filter_data["status"] == ["running"]
            assert filter_data["name"] == ["test"]
    
    @pytest.mark.asyncio
    async def test_inspect_container_success(self, socket_client):
        """Test successful container inspection."""
        
        socket_client.is_connected = True
        
        mock_container = {"Id": "container123", "Name": "/test"}
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {
                "status": 200,
                "data": mock_container
            }
            
            result = await socket_client.inspect_container("container123")
            
            assert result == mock_container
            mock_request.assert_called_once_with("GET", "/containers/container123/json")
    
    @pytest.mark.asyncio
    async def test_inspect_container_not_found(self, socket_client):
        """Test container inspection when container not found."""
        
        socket_client.is_connected = True
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {"status": 404, "data": {}}
            
            with pytest.raises(DockerSocketConnectionError, match="not found"):
                await socket_client.inspect_container("nonexistent")
    
    @pytest.mark.asyncio
    async def test_start_container_success(self, socket_client):
        """Test successful container start."""
        
        socket_client.is_connected = True
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {"status": 204, "data": {}}
            
            result = await socket_client.start_container("container123")
            
            assert result is True
            mock_request.assert_called_once_with("POST", "/containers/container123/start")
    
    @pytest.mark.asyncio
    async def test_start_container_already_started(self, socket_client):
        """Test starting container that's already started."""
        
        socket_client.is_connected = True
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {"status": 304, "data": {}}  # Not modified
            
            result = await socket_client.start_container("container123")
            
            assert result is True  # Should still return True
    
    @pytest.mark.asyncio
    async def test_get_container_logs(self, socket_client):
        """Test getting container logs."""
        
        socket_client.is_connected = True
        
        mock_logs = "Log line 1\nLog line 2\n"
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {
                "status": 200,
                "data": {"text": mock_logs}
            }
            
            result = await socket_client.get_container_logs(
                "container123", 
                tail=100, 
                timestamps=True
            )
            
            assert result == mock_logs
            
            # Verify parameters
            call_args = mock_request.call_args
            params = call_args[1]["params"]
            assert params["tail"] == "100"
            assert params["timestamps"] == "true"
    
    @pytest.mark.asyncio
    async def test_health_check(self, socket_client):
        """Test health check functionality."""
        
        socket_client.is_connected = True
        
        with patch.object(socket_client, 'ping', return_value=True), \
             patch.object(socket_client, 'get_version', return_value={"Version": "20.10.17"}), \
             patch.object(socket_client, 'list_containers', return_value=[{"Id": "test"}]):
            
            health = await socket_client.health_check()
            
            assert health["connected"] is True
            assert health["ping_successful"] is True
            assert health["docker_version"] == "20.10.17"
            assert health["containers_accessible"] is True
            assert health["container_count"] == 1


class TestDockerSocketManager:
    """Test Docker socket manager functionality."""
    
    @pytest.fixture
    def socket_config(self):
        """Create socket config for testing."""
        return DockerSocketConfig(socket_path="/var/run/docker.sock")
    
    @pytest.fixture
    def security_policy(self):
        """Create security policy for testing."""
        return SocketSecurityPolicy(
            allowed_operations=[
                DockerOperation.CONTAINER_LIST,
                DockerOperation.CONTAINER_INSPECT,
                DockerOperation.SYSTEM_PING
            ],
            access_level=SocketAccessLevel.READ_ONLY
        )
    
    @pytest.fixture
    def socket_manager(self, socket_config, security_policy):
        """Create socket manager for testing."""
        return DockerSocketManager(socket_config, security_policy)
    
    @pytest.mark.asyncio
    async def test_socket_manager_initialize_success(self, socket_manager):
        """Test successful socket manager initialization."""
        
        with patch.object(socket_manager, '_validate_security_permissions', return_value=True), \
             patch.object(socket_manager, '_start_health_monitoring'):
            
            # Mock client connection
            mock_client = AsyncMock()
            mock_client.connect.return_value = True
            
            with patch('services.docker_mcp_integration.core.docker_socket_manager.DockerSocketClient', 
                      return_value=mock_client):
                
                result = await socket_manager.initialize()
                
                assert result is True
                assert socket_manager.is_initialized is True
                assert socket_manager.client is not None
    
    @pytest.mark.asyncio
    async def test_socket_manager_initialize_connection_failure(self, socket_manager):
        """Test socket manager initialization with connection failure."""
        
        # Mock client connection failure
        mock_client = AsyncMock()
        mock_client.connect.return_value = False
        
        with patch('services.docker_mcp_integration.core.docker_socket_manager.DockerSocketClient', 
                  return_value=mock_client):
            
            result = await socket_manager.initialize()
            
            assert result is False
            assert socket_manager.is_initialized is False
    
    @pytest.mark.asyncio
    async def test_socket_manager_initialize_security_failure(self, socket_manager):
        """Test socket manager initialization with security validation failure."""
        
        with patch.object(socket_manager, '_validate_security_permissions', return_value=False):
            
            # Mock client connection
            mock_client = AsyncMock()
            mock_client.connect.return_value = True
            mock_client.disconnect = AsyncMock()
            
            with patch('services.docker_mcp_integration.core.docker_socket_manager.DockerSocketClient', 
                      return_value=mock_client):
                
                result = await socket_manager.initialize()
                
                assert result is False
                assert socket_manager.is_initialized is False
                mock_client.disconnect.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_validate_operation_security_allowed(self, socket_manager):
        """Test operation security validation for allowed operation."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={}
        )
        
        result = await socket_manager._validate_operation_security(request)
        
        assert result["allowed"] is True
    
    @pytest.mark.asyncio
    async def test_validate_operation_security_not_allowed(self, socket_manager):
        """Test operation security validation for disallowed operation."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_START,  # Not in allowed operations
            parameters={}
        )
        
        result = await socket_manager._validate_operation_security(request)
        
        assert result["allowed"] is False
        assert "not allowed" in result["reason"]
    
    @pytest.mark.asyncio
    async def test_validate_operation_security_write_operation(self, socket_manager):
        """Test operation security validation for write operation with read-only access."""
        
        # Add start operation to allowed operations but keep read-only access
        socket_manager.security_policy.allowed_operations.append(DockerOperation.CONTAINER_START)
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_START,
            parameters={}
        )
        
        result = await socket_manager._validate_operation_security(request)
        
        assert result["allowed"] is False
        assert "requires full access" in result["reason"]
    
    @pytest.mark.asyncio
    async def test_execute_operation_success(self, socket_manager):
        """Test successful operation execution."""
        
        # Initialize manager
        socket_manager.is_initialized = True
        socket_manager.client = AsyncMock()
        socket_manager.client.list_containers.return_value = [{"Id": "test"}]
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={"all": True}
        )
        
        with patch.object(socket_manager, '_validate_operation_security', 
                         return_value={"allowed": True}), \
             patch.object(socket_manager, '_audit_operation'):
            
            response = await socket_manager.execute_operation(request)
            
            assert response.success is True
            assert response.data == [{"Id": "test"}]
            assert response.metadata["source"] == "docker_socket"
    
    @pytest.mark.asyncio
    async def test_execute_operation_security_violation(self, socket_manager):
        """Test operation execution with security violation."""
        
        socket_manager.is_initialized = True
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_START,
            parameters={}
        )
        
        with patch.object(socket_manager, '_validate_operation_security', 
                         return_value={"allowed": False, "reason": "Not allowed"}), \
             patch.object(socket_manager, '_audit_security_violation'):
            
            response = await socket_manager.execute_operation(request)
            
            assert response.success is False
            assert response.error_code == "SECURITY_VIOLATION"
    
    @pytest.mark.asyncio
    async def test_execute_operation_rate_limited(self, socket_manager):
        """Test operation execution with rate limiting."""
        
        socket_manager.is_initialized = True
        socket_manager.active_operations = socket_manager.security_policy.max_concurrent_operations
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={}
        )
        
        with patch.object(socket_manager, '_validate_operation_security', 
                         return_value={"allowed": True}):
            
            response = await socket_manager.execute_operation(request)
            
            assert response.success is False
            assert response.error_code == "RATE_LIMITED"
    
    def test_get_supported_operations(self, socket_manager):
        """Test getting supported operations."""
        
        operations = socket_manager.get_supported_operations()
        
        expected = ["container_list", "container_inspect", "system_ping"]
        assert operations == expected
    
    @pytest.mark.asyncio
    async def test_get_status(self, socket_manager):
        """Test getting manager status."""
        
        socket_manager.is_initialized = True
        socket_manager.consecutive_failures = 2
        socket_manager.active_operations = 1
        
        status = await socket_manager.get_status()
        
        assert status["initialized"] is True
        assert status["consecutive_failures"] == 2
        assert status["active_operations"] == 1
        assert status["security_policy"]["access_level"] == "read_only"
        assert len(status["security_policy"]["allowed_operations"]) == 3