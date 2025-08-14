"""Enhanced unit tests for Docker socket integration functionality."""

import pytest
import asyncio
import json
import socket
import stat
from unittest.mock import AsyncMock, MagicMock, patch, mock_open
from pathlib import Path
from datetime import datetime, timedelta

from ..core.docker_socket_client import (
    DockerSocketClient, DockerSocketConfig, 
    DockerSocketConnectionError, DockerSocketPermissionError
)
from ..core.docker_socket_manager import (
    DockerSocketManager, SocketSecurityPolicy, SocketAccessLevel
)
from ..core.secure_docker_client import SecureDockerClient
from ..core.docker_api_client import DockerAPIClient
from ..core.docker_mcp_adapter import DockerAPIRequest, DockerOperation


class TestDockerSocketClientEnhanced:
    """Enhanced tests for Docker socket client functionality."""
    
    @pytest.fixture
    def socket_config(self):
        """Create comprehensive socket config for testing."""
        return DockerSocketConfig(
            socket_path="/var/run/docker.sock",
            api_version="v1.41",
            timeout=5.0,
            max_retries=3,
            retry_delay=1.0,
            verify_ssl=True,
            ca_cert_path=None,
            client_cert_path=None,
            client_key_path=None
        )
    
    @pytest.fixture
    def socket_client(self, socket_config):
        """Create socket client for testing."""
        return DockerSocketClient(socket_config)
    
    @pytest.mark.asyncio
    async def test_socket_discovery_multiple_paths(self, socket_client):
        """Test Docker socket discovery across multiple potential paths."""
        
        socket_paths = [
            "/var/run/docker.sock",
            "/var/run/docker.sock.raw",
            "//./pipe/docker_engine",  # Windows named pipe
            "/run/user/1000/docker.sock"  # User socket
        ]
        
        with patch('pathlib.Path.exists') as mock_exists, \
             patch('pathlib.Path.stat') as mock_stat, \
             patch('stat.S_ISSOCK', return_value=True), \
             patch('os.access', return_value=True):
            
            # Mock first path doesn't exist, second does
            mock_exists.side_effect = lambda: socket_client.config.socket_path == "/var/run/docker.sock.raw"
            mock_stat.return_value.st_mode = 0o140000  # Socket mode
            
            discovered_path = await socket_client._discover_docker_socket(socket_paths)
            
            assert discovered_path == "/var/run/docker.sock.raw"
    
    @pytest.mark.asyncio
    async def test_socket_permission_validation_comprehensive(self, socket_client):
        """Test comprehensive socket permission validation."""
        
        with patch('pathlib.Path.exists', return_value=True), \
             patch('pathlib.Path.stat') as mock_stat, \
             patch('stat.S_ISSOCK', return_value=True), \
             patch('os.access') as mock_access, \
             patch('socket.socket') as mock_socket_class, \
             patch('pwd.getpwuid') as mock_getpwuid, \
             patch('grp.getgrgid') as mock_getgrgid:
            
            # Mock file stats
            mock_stat.return_value.st_mode = 0o140660  # Socket with specific permissions
            mock_stat.return_value.st_uid = 0  # root
            mock_stat.return_value.st_gid = 999  # docker group
            
            # Mock user/group info
            mock_getpwuid.return_value.pw_name = "root"
            mock_getgrgid.return_value.gr_name = "docker"
            
            # Mock access checks
            mock_access.return_value = True
            
            # Mock socket connection
            mock_socket = MagicMock()
            mock_socket_class.return_value = mock_socket
            
            permissions = await socket_client._validate_socket_permissions_detailed()
            
            assert permissions["accessible"] is True
            assert permissions["owner"] == "root"
            assert permissions["group"] == "docker"
            assert permissions["permissions"] == "660"
            assert permissions["socket_type"] == "unix"
    
    @pytest.mark.asyncio
    async def test_docker_api_version_negotiation(self, socket_client):
        """Test Docker API version negotiation."""
        
        socket_client.is_connected = True
        socket_client.session = AsyncMock()
        
        # Mock version response
        version_response = AsyncMock()
        version_response.status = 200
        version_response.json.return_value = {
            "Version": "20.10.17",
            "ApiVersion": "1.41",
            "MinAPIVersion": "1.12",
            "GitCommit": "100c701",
            "GoVersion": "go1.17.11"
        }
        
        socket_client.session.request.return_value.__aenter__.return_value = version_response
        
        negotiated_version = await socket_client._negotiate_api_version()
        
        assert negotiated_version == "1.41"
        assert socket_client.api_version == "1.41"
    
    @pytest.mark.asyncio
    async def test_docker_api_version_downgrade(self, socket_client):
        """Test Docker API version downgrade for compatibility."""
        
        socket_client.is_connected = True
        socket_client.session = AsyncMock()
        
        # Mock version response with older API
        version_response = AsyncMock()
        version_response.status = 200
        version_response.json.return_value = {
            "Version": "19.03.12",
            "ApiVersion": "1.40",
            "MinAPIVersion": "1.12"
        }
        
        socket_client.session.request.return_value.__aenter__.return_value = version_response
        
        # Client configured for newer API
        socket_client.config.api_version = "v1.41"
        
        negotiated_version = await socket_client._negotiate_api_version()
        
        assert negotiated_version == "1.40"
        assert socket_client.api_version == "1.40"
    
    @pytest.mark.asyncio
    async def test_container_operations_with_filters(self, socket_client):
        """Test container operations with complex filters."""
        
        socket_client.is_connected = True
        
        complex_filters = {
            "status": ["running", "paused"],
            "label": ["app=web", "env=production"],
            "name": "^/web-",
            "ancestor": "nginx:latest",
            "health": "healthy",
            "volume": "/data"
        }
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {"status": 200, "data": []}
            
            await socket_client.list_containers(filters=complex_filters)
            
            # Verify complex filters were properly encoded
            call_args = mock_request.call_args
            params = call_args[1]["params"]
            
            assert "filters" in params
            filter_data = json.loads(params["filters"])
            
            assert filter_data["status"] == ["running", "paused"]
            assert filter_data["label"] == ["app=web", "env=production"]
            assert filter_data["name"] == ["^/web-"]
            assert filter_data["ancestor"] == ["nginx:latest"]
    
    @pytest.mark.asyncio
    async def test_container_stats_streaming(self, socket_client):
        """Test streaming container statistics."""
        
        socket_client.is_connected = True
        socket_client.session = AsyncMock()
        
        # Mock streaming stats response
        stats_data = [
            {"cpu_stats": {"cpu_usage": {"total_usage": 1000000}}, "memory_stats": {"usage": 50000000}},
            {"cpu_stats": {"cpu_usage": {"total_usage": 1100000}}, "memory_stats": {"usage": 52000000}},
            {"cpu_stats": {"cpu_usage": {"total_usage": 1200000}}, "memory_stats": {"usage": 54000000}}
        ]
        
        async def mock_stream_response():
            for stats in stats_data:
                yield json.dumps(stats).encode() + b'\n'
        
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.content.iter_chunked.return_value = mock_stream_response()
        
        socket_client.session.request.return_value.__aenter__.return_value = mock_response
        
        stats_stream = []
        async for stats in socket_client.get_container_stats_stream("container123"):
            stats_stream.append(stats)
            if len(stats_stream) >= 3:
                break
        
        assert len(stats_stream) == 3
        assert stats_stream[0]["cpu_stats"]["cpu_usage"]["total_usage"] == 1000000
        assert stats_stream[1]["memory_stats"]["usage"] == 52000000
    
    @pytest.mark.asyncio
    async def test_container_exec_with_tty(self, socket_client):
        """Test container exec with TTY and interactive mode."""
        
        socket_client.is_connected = True
        
        exec_config = {
            "AttachStdin": True,
            "AttachStdout": True,
            "AttachStderr": True,
            "Tty": True,
            "Cmd": ["/bin/bash"],
            "Env": ["PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"],
            "WorkingDir": "/app"
        }
        
        with patch.object(socket_client, '_make_request') as mock_request:
            # Mock exec create response
            mock_request.return_value = {
                "status": 201,
                "data": {"Id": "exec123"}
            }
            
            exec_id = await socket_client.create_container_exec("container123", exec_config)
            
            assert exec_id == "exec123"
            
            # Verify exec config was sent correctly
            call_args = mock_request.call_args
            sent_config = call_args[1]["json"]
            
            assert sent_config["Tty"] is True
            assert sent_config["Cmd"] == ["/bin/bash"]
            assert "PATH=" in sent_config["Env"][0]
    
    @pytest.mark.asyncio
    async def test_image_build_with_context(self, socket_client):
        """Test image building with build context."""
        
        socket_client.is_connected = True
        
        build_context = b"FROM nginx:alpine\nCOPY . /usr/share/nginx/html"
        build_args = {
            "dockerfile": "Dockerfile",
            "t": "my-app:latest",
            "buildargs": {"NODE_ENV": "production"},
            "labels": {"version": "1.0.0", "maintainer": "team@example.com"}
        }
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {
                "status": 200,
                "data": {"stream": "Successfully built abc123\n"}
            }
            
            result = await socket_client.build_image(build_context, **build_args)
            
            assert "Successfully built" in result["stream"]
            
            # Verify build parameters
            call_args = mock_request.call_args
            params = call_args[1]["params"]
            
            assert params["t"] == "my-app:latest"
            assert json.loads(params["buildargs"])["NODE_ENV"] == "production"
            assert json.loads(params["labels"])["version"] == "1.0.0"
    
    @pytest.mark.asyncio
    async def test_network_operations_comprehensive(self, socket_client):
        """Test comprehensive network operations."""
        
        socket_client.is_connected = True
        
        # Test network creation with advanced options
        network_config = {
            "Name": "my-network",
            "Driver": "bridge",
            "IPAM": {
                "Config": [{"Subnet": "172.20.0.0/16", "Gateway": "172.20.0.1"}]
            },
            "Options": {
                "com.docker.network.bridge.enable_icc": "true",
                "com.docker.network.bridge.enable_ip_masquerade": "true"
            },
            "Labels": {"environment": "test"}
        }
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {
                "status": 201,
                "data": {"Id": "network123", "Warning": ""}
            }
            
            network_id = await socket_client.create_network(network_config)
            
            assert network_id == "network123"
            
            # Verify network config
            call_args = mock_request.call_args
            sent_config = call_args[1]["json"]
            
            assert sent_config["Name"] == "my-network"
            assert sent_config["IPAM"]["Config"][0]["Subnet"] == "172.20.0.0/16"
    
    @pytest.mark.asyncio
    async def test_volume_operations_with_drivers(self, socket_client):
        """Test volume operations with different drivers."""
        
        socket_client.is_connected = True
        
        # Test volume creation with NFS driver
        volume_config = {
            "Name": "nfs-volume",
            "Driver": "nfs",
            "DriverOpts": {
                "device": "nfs-server:/path/to/share",
                "o": "addr=nfs-server,rw"
            },
            "Labels": {"backup": "daily"}
        }
        
        with patch.object(socket_client, '_make_request') as mock_request:
            mock_request.return_value = {
                "status": 201,
                "data": {
                    "Name": "nfs-volume",
                    "Driver": "nfs",
                    "Mountpoint": "/var/lib/docker/volumes/nfs-volume/_data"
                }
            }
            
            volume = await socket_client.create_volume(volume_config)
            
            assert volume["Name"] == "nfs-volume"
            assert volume["Driver"] == "nfs"
            
            # Verify volume config
            call_args = mock_request.call_args
            sent_config = call_args[1]["json"]
            
            assert sent_config["Driver"] == "nfs"
            assert "nfs-server" in sent_config["DriverOpts"]["device"]
    
    @pytest.mark.asyncio
    async def test_error_handling_with_retry_logic(self, socket_client):
        """Test error handling with retry logic."""
        
        socket_client.is_connected = True
        socket_client.session = AsyncMock()
        
        # Mock transient error followed by success
        error_response = AsyncMock()
        error_response.status = 500
        error_response.json.return_value = {"message": "Internal server error"}
        
        success_response = AsyncMock()
        success_response.status = 200
        success_response.json.return_value = [{"Id": "container123"}]
        
        socket_client.session.request.return_value.__aenter__.side_effect = [
            error_response,  # First attempt fails
            success_response  # Second attempt succeeds
        ]
        
        with patch('asyncio.sleep'):  # Speed up test
            result = await socket_client._make_request_with_retry("GET", "/containers/json")
            
            assert result["status"] == 200
            assert result["data"][0]["Id"] == "container123"
            
            # Verify retry was attempted
            assert socket_client.session.request.call_count == 2
    
    @pytest.mark.asyncio
    async def test_connection_pooling_and_reuse(self, socket_client):
        """Test connection pooling and reuse."""
        
        with patch('aiohttp.UnixConnector') as mock_connector, \
             patch('aiohttp.ClientSession') as mock_session:
            
            mock_connector_instance = MagicMock()
            mock_connector.return_value = mock_connector_instance
            
            mock_session_instance = AsyncMock()
            mock_session.return_value = mock_session_instance
            
            # First connection
            await socket_client.connect()
            first_session = socket_client.session
            
            # Second connection should reuse
            await socket_client.connect()
            second_session = socket_client.session
            
            assert first_session is second_session
            
            # Verify connector was configured for connection pooling
            connector_kwargs = mock_connector.call_args[1]
            assert connector_kwargs.get("limit", 0) > 0
            assert connector_kwargs.get("limit_per_host", 0) > 0


class TestDockerSocketManagerEnhanced:
    """Enhanced tests for Docker socket manager functionality."""
    
    @pytest.fixture
    def advanced_security_policy(self):
        """Create advanced security policy for testing."""
        return SocketSecurityPolicy(
            allowed_operations=[
                DockerOperation.CONTAINER_LIST,
                DockerOperation.CONTAINER_INSPECT,
                DockerOperation.CONTAINER_LOGS,
                DockerOperation.SYSTEM_INFO
            ],
            access_level=SocketAccessLevel.READ_ONLY,
            max_concurrent_operations=5,
            rate_limit_per_minute=60,
            allowed_containers=["^aura-.*", "^test-.*"],
            blocked_containers=[".*-sensitive$"],
            audit_all_operations=True,
            require_authentication=True
        )
    
    @pytest.fixture
    def socket_manager(self, socket_config, advanced_security_policy):
        """Create socket manager with advanced security."""
        return DockerSocketManager(socket_config, advanced_security_policy)
    
    @pytest.mark.asyncio
    async def test_container_access_control(self, socket_manager):
        """Test container-level access control."""
        
        socket_manager.is_initialized = True
        socket_manager.client = AsyncMock()
        
        # Test allowed container
        allowed_request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_INSPECT,
            parameters={"container_id": "aura-web-server"}
        )
        
        validation = await socket_manager._validate_container_access(allowed_request)
        assert validation["allowed"] is True
        
        # Test blocked container
        blocked_request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_INSPECT,
            parameters={"container_id": "database-sensitive"}
        )
        
        validation = await socket_manager._validate_container_access(blocked_request)
        assert validation["allowed"] is False
        assert "blocked" in validation["reason"]
        
        # Test non-matching container
        unknown_request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_INSPECT,
            parameters={"container_id": "unknown-container"}
        )
        
        validation = await socket_manager._validate_container_access(unknown_request)
        assert validation["allowed"] is False
        assert "not in allowed list" in validation["reason"]
    
    @pytest.mark.asyncio
    async def test_rate_limiting_enforcement(self, socket_manager):
        """Test rate limiting enforcement."""
        
        socket_manager.is_initialized = True
        socket_manager.client = AsyncMock()
        socket_manager.client.list_containers.return_value = []
        
        # Simulate rapid requests
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={}
        )
        
        # Fill up rate limit
        for i in range(60):  # rate_limit_per_minute = 60
            socket_manager._record_operation_for_rate_limiting()
        
        with patch.object(socket_manager, '_validate_operation_security', 
                         return_value={"allowed": True}):
            
            response = await socket_manager.execute_operation(request)
            
            assert response.success is False
            assert response.error_code == "RATE_LIMITED"
    
    @pytest.mark.asyncio
    async def test_audit_logging_comprehensive(self, socket_manager):
        """Test comprehensive audit logging."""
        
        socket_manager.is_initialized = True
        socket_manager.client = AsyncMock()
        socket_manager.client.inspect_container.return_value = {"Id": "container123"}
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_INSPECT,
            parameters={"container_id": "aura-web-server"}
        )
        
        with patch.object(socket_manager, '_validate_operation_security', 
                         return_value={"allowed": True}), \
             patch.object(socket_manager, '_validate_container_access',
                         return_value={"allowed": True}), \
             patch.object(socket_manager, 'audit_logger') as mock_audit:
            
            response = await socket_manager.execute_operation(request)
            
            # Verify audit log was created
            mock_audit.info.assert_called()
            audit_call = mock_audit.info.call_args[1]
            
            assert audit_call["operation"] == "container_inspect"
            assert audit_call["container_id"] == "aura-web-server"
            assert audit_call["success"] is True
            assert "execution_time" in audit_call
    
    @pytest.mark.asyncio
    async def test_security_monitoring_alerts(self, socket_manager):
        """Test security monitoring and alerting."""
        
        socket_manager.is_initialized = True
        
        # Test security violation detection
        suspicious_request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_START,  # Not allowed
            parameters={"container_id": "database-sensitive"}  # Blocked container
        )
        
        with patch.object(socket_manager, 'security_monitor') as mock_monitor:
            
            response = await socket_manager.execute_operation(suspicious_request)
            
            assert response.success is False
            
            # Verify security alert was triggered
            mock_monitor.record_security_violation.assert_called()
            violation_call = mock_monitor.record_security_violation.call_args[1]
            
            assert violation_call["violation_type"] == "unauthorized_operation"
            assert violation_call["operation"] == "container_start"
            assert violation_call["container_id"] == "database-sensitive"
    
    @pytest.mark.asyncio
    async def test_health_monitoring_with_metrics(self, socket_manager):
        """Test health monitoring with detailed metrics."""
        
        socket_manager.is_initialized = True
        socket_manager.client = AsyncMock()
        
        # Mock health check responses
        socket_manager.client.ping.return_value = True
        socket_manager.client.get_version.return_value = {"Version": "20.10.17"}
        socket_manager.client.list_containers.return_value = [{"Id": "test"}]
        
        # Simulate some operations for metrics
        socket_manager.successful_operations = 95
        socket_manager.failed_operations = 5
        socket_manager.total_operations = 100
        socket_manager.average_response_time = 0.15
        
        health_status = await socket_manager.get_detailed_health_status()
        
        assert health_status["overall_health"] == "healthy"
        assert health_status["docker_connectivity"]["connected"] is True
        assert health_status["performance_metrics"]["success_rate"] == 0.95
        assert health_status["performance_metrics"]["average_response_time"] == 0.15
        assert health_status["security_status"]["violations_count"] >= 0
    
    @pytest.mark.asyncio
    async def test_failover_to_mcp_on_socket_failure(self, socket_manager):
        """Test failover to MCP when socket operations fail."""
        
        socket_manager.is_initialized = True
        socket_manager.client = AsyncMock()
        
        # Mock socket failure
        socket_manager.client.list_containers.side_effect = DockerSocketConnectionError("Socket unavailable")
        
        # Mock MCP fallback
        mock_mcp_adapter = AsyncMock()
        mock_mcp_adapter.execute_docker_operation.return_value = DockerAPIResponse(
            success=True,
            data=[{"Id": "container123"}],
            metadata={"source": "mcp_fallback"}
        )
        
        socket_manager.mcp_fallback = mock_mcp_adapter
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={}
        )
        
        with patch.object(socket_manager, '_validate_operation_security', 
                         return_value={"allowed": True}):
            
            response = await socket_manager.execute_operation(request)
            
            assert response.success is True
            assert response.metadata["source"] == "mcp_fallback"
            
            # Verify MCP fallback was used
            mock_mcp_adapter.execute_docker_operation.assert_called_once_with(request)
    
    def test_security_policy_validation(self, socket_manager):
        """Test security policy validation and enforcement."""
        
        policy = socket_manager.security_policy
        
        # Test operation validation
        assert policy.is_operation_allowed(DockerOperation.CONTAINER_LIST) is True
        assert policy.is_operation_allowed(DockerOperation.CONTAINER_START) is False
        
        # Test container pattern matching
        assert policy.is_container_allowed("aura-web-server") is True
        assert policy.is_container_allowed("test-container") is True
        assert policy.is_container_allowed("database-sensitive") is False
        assert policy.is_container_allowed("unknown-container") is False
        
        # Test access level validation
        assert policy.allows_read_operations() is True
        assert policy.allows_write_operations() is False
        assert policy.allows_admin_operations() is False