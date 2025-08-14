"""Tests for Docker discovery functionality."""

import pytest
import asyncio
import os
import tempfile
from unittest.mock import AsyncMock, MagicMock, patch, mock_open
from pathlib import Path

from ..core.docker_discovery import (
    DockerSocketDetector, 
    DockerEnvironment, 
    DockerSocketType
)


class TestDockerSocketDetector:
    """Test Docker socket detection functionality."""
    
    @pytest.fixture
    def detector(self):
        """Create a DockerSocketDetector instance."""
        return DockerSocketDetector()
    
    def test_determine_socket_type(self, detector):
        """Test socket type determination."""
        # Unix socket
        assert detector._determine_socket_type("/var/run/docker.sock") == DockerSocketType.UNIX_SOCKET
        assert detector._determine_socket_type("/tmp/docker.sock") == DockerSocketType.UNIX_SOCKET
        
        # TCP socket
        assert detector._determine_socket_type("tcp://localhost:2376") == DockerSocketType.TCP_SOCKET
        assert detector._determine_socket_type("http://localhost:2375") == DockerSocketType.TCP_SOCKET
        assert detector._determine_socket_type("https://localhost:2376") == DockerSocketType.TCP_SOCKET
        
        # Named pipe (Windows)
        assert detector._determine_socket_type("npipe://./pipe/docker_engine") == DockerSocketType.NAMED_PIPE
        assert detector._determine_socket_type("//./pipe/docker_engine") == DockerSocketType.NAMED_PIPE
        
        # SSH
        assert detector._determine_socket_type("ssh://user@host") == DockerSocketType.SSH
    
    def test_get_socket_from_env(self, detector):
        """Test getting socket path from environment variables."""
        # Test DOCKER_HOST with unix:// prefix
        with patch.dict(os.environ, {"DOCKER_HOST": "unix:///var/run/docker.sock"}):
            assert detector._get_socket_from_env() == "/var/run/docker.sock"
        
        # Test DOCKER_HOST with tcp:// prefix
        with patch.dict(os.environ, {"DOCKER_HOST": "tcp://localhost:2376"}):
            assert detector._get_socket_from_env() == "tcp://localhost:2376"
        
        # Test DOCKER_SOCKET_PATH
        with patch.dict(os.environ, {"DOCKER_SOCKET_PATH": "/custom/docker.sock"}):
            assert detector._get_socket_from_env() == "/custom/docker.sock"
        
        # Test no environment variables
        with patch.dict(os.environ, {}, clear=True):
            assert detector._get_socket_from_env() is None
    
    @pytest.mark.asyncio
    async def test_check_unix_socket_not_exists(self, detector):
        """Test checking Unix socket that doesn't exist."""
        result = await detector._check_unix_socket("/nonexistent/socket")
        assert result is False
    
    @pytest.mark.asyncio
    async def test_check_unix_socket_not_socket(self, detector):
        """Test checking path that exists but is not a socket."""
        with tempfile.NamedTemporaryFile() as temp_file:
            result = await detector._check_unix_socket(temp_file.name)
            assert result is False
    
    @pytest.mark.asyncio
    @patch('socket.socket')
    async def test_check_unix_socket_connection_success(self, mock_socket_class, detector):
        """Test successful Unix socket connection."""
        # Mock socket instance
        mock_socket = MagicMock()
        mock_socket_class.return_value = mock_socket
        
        # Mock Path.exists() and Path.stat()
        with patch('pathlib.Path.exists', return_value=True), \
             patch('pathlib.Path.stat') as mock_stat, \
             patch('stat.S_ISSOCK', return_value=True):
            
            mock_stat.return_value.st_mode = 0o140000  # Socket mode
            
            result = await detector._check_unix_socket("/var/run/docker.sock")
            
            # Verify socket was configured and connected
            mock_socket.settimeout.assert_called_once_with(5.0)
            mock_socket.close.assert_called_once()
            assert result is True
    
    @pytest.mark.asyncio
    @patch('socket.socket')
    async def test_check_unix_socket_connection_failure(self, mock_socket_class, detector):
        """Test Unix socket connection failure."""
        # Mock socket instance that raises exception on connect
        mock_socket = MagicMock()
        mock_socket.connect.side_effect = OSError("Connection refused")
        mock_socket_class.return_value = mock_socket
        
        # Mock Path.exists() and Path.stat()
        with patch('pathlib.Path.exists', return_value=True), \
             patch('pathlib.Path.stat') as mock_stat, \
             patch('stat.S_ISSOCK', return_value=True):
            
            mock_stat.return_value.st_mode = 0o140000  # Socket mode
            
            result = await detector._check_unix_socket("/var/run/docker.sock")
            
            mock_socket.close.assert_called_once()
            assert result is False
    
    @pytest.mark.asyncio
    @patch('docker.DockerClient')
    async def test_create_docker_client_unix_socket(self, mock_docker_client, detector):
        """Test creating Docker client for Unix socket."""
        mock_client = MagicMock()
        mock_docker_client.return_value = mock_client
        
        client = await detector._create_docker_client("/var/run/docker.sock")
        
        mock_docker_client.assert_called_once_with(
            base_url="unix:///var/run/docker.sock",
            timeout=10,
            version="auto"
        )
        assert client == mock_client
    
    @pytest.mark.asyncio
    @patch('docker.DockerClient')
    async def test_create_docker_client_tcp_socket(self, mock_docker_client, detector):
        """Test creating Docker client for TCP socket."""
        mock_client = MagicMock()
        mock_docker_client.return_value = mock_client
        
        client = await detector._create_docker_client("tcp://localhost:2376")
        
        mock_docker_client.assert_called_once_with(
            base_url="tcp://localhost:2376",
            timeout=10,
            version="auto"
        )
        assert client == mock_client
    
    @pytest.mark.asyncio
    @patch('docker.DockerClient')
    async def test_create_docker_client_failure(self, mock_docker_client, detector):
        """Test Docker client creation failure."""
        mock_docker_client.side_effect = Exception("Connection failed")
        
        client = await detector._create_docker_client("/var/run/docker.sock")
        
        assert client is None
    
    @pytest.mark.asyncio
    async def test_validate_docker_socket_success(self, detector):
        """Test successful Docker socket validation."""
        mock_client = MagicMock()
        mock_info = {
            "OSType": "linux",
            "Architecture": "x86_64",
            "Swarm": {"LocalNodeState": "inactive"}
        }
        mock_version = {
            "Version": "20.10.17",
            "ApiVersion": "1.41"
        }
        
        with patch.object(detector, '_check_unix_socket', return_value=True), \
             patch.object(detector, '_create_docker_client', return_value=mock_client), \
             patch('asyncio.get_event_loop') as mock_loop:
            
            # Mock executor calls
            mock_executor = MagicMock()
            mock_loop.return_value.run_in_executor = mock_executor
            mock_executor.side_effect = [mock_info, mock_version]
            
            env = await detector._validate_docker_socket("/var/run/docker.sock")
            
            assert env.is_available is True
            assert env.socket_path == "/var/run/docker.sock"
            assert env.socket_type == DockerSocketType.UNIX_SOCKET
            assert env.docker_version == "20.10.17"
            assert env.api_version == "1.41"
            assert env.platform == "linux"
            assert env.architecture == "x86_64"
            assert env.is_swarm_mode is False
            assert env.permissions_valid is True
            
            mock_client.close.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_validate_docker_socket_swarm_mode(self, detector):
        """Test Docker socket validation with Swarm mode active."""
        mock_client = MagicMock()
        mock_info = {
            "OSType": "linux",
            "Architecture": "x86_64",
            "Swarm": {
                "LocalNodeState": "active",
                "NodeID": "test-node-id"
            }
        }
        mock_version = {
            "Version": "20.10.17",
            "ApiVersion": "1.41"
        }
        
        with patch.object(detector, '_check_unix_socket', return_value=True), \
             patch.object(detector, '_create_docker_client', return_value=mock_client), \
             patch('asyncio.get_event_loop') as mock_loop:
            
            # Mock executor calls
            mock_executor = MagicMock()
            mock_loop.return_value.run_in_executor = mock_executor
            mock_executor.side_effect = [mock_info, mock_version]
            
            env = await detector._validate_docker_socket("/var/run/docker.sock")
            
            assert env.is_swarm_mode is True
            assert env.swarm_node_id == "test-node-id"
    
    @pytest.mark.asyncio
    async def test_validate_docker_socket_not_accessible(self, detector):
        """Test Docker socket validation when socket is not accessible."""
        with patch.object(detector, '_check_unix_socket', return_value=False):
            env = await detector._validate_docker_socket("/var/run/docker.sock")
            
            assert env.is_available is False
            assert "not accessible" in env.error_message
    
    @pytest.mark.asyncio
    async def test_detect_docker_environment_from_env(self, detector):
        """Test Docker environment detection from environment variables."""
        with patch.dict(os.environ, {"DOCKER_HOST": "unix:///var/run/docker.sock"}), \
             patch.object(detector, '_validate_docker_socket') as mock_validate:
            
            mock_env = DockerEnvironment(
                socket_path="/var/run/docker.sock",
                socket_type=DockerSocketType.UNIX_SOCKET,
                is_available=True
            )
            mock_validate.return_value = mock_env
            
            result = await detector.detect_docker_environment()
            
            mock_validate.assert_called_once_with("/var/run/docker.sock")
            assert result == mock_env
    
    @pytest.mark.asyncio
    async def test_detect_docker_environment_common_paths(self, detector):
        """Test Docker environment detection from common paths."""
        with patch.dict(os.environ, {}, clear=True), \
             patch.object(detector, '_validate_docker_socket') as mock_validate:
            
            # First call returns unavailable, second returns available
            mock_validate.side_effect = [
                DockerEnvironment(
                    socket_path="/var/run/docker.sock",
                    socket_type=DockerSocketType.UNIX_SOCKET,
                    is_available=False
                ),
                DockerEnvironment(
                    socket_path="/var/run/docker.sock.raw",
                    socket_type=DockerSocketType.UNIX_SOCKET,
                    is_available=True
                )
            ]
            
            result = await detector.detect_docker_environment()
            
            assert result.socket_path == "/var/run/docker.sock.raw"
            assert result.is_available is True
    
    @pytest.mark.asyncio
    async def test_detect_docker_environment_not_found(self, detector):
        """Test Docker environment detection when no socket is found."""
        with patch.dict(os.environ, {}, clear=True), \
             patch.object(detector, '_validate_docker_socket') as mock_validate:
            
            # All validation attempts return unavailable
            mock_validate.return_value = DockerEnvironment(
                socket_path="",
                socket_type=DockerSocketType.UNIX_SOCKET,
                is_available=False
            )
            
            result = await detector.detect_docker_environment()
            
            assert result.is_available is False
            assert "No accessible Docker socket found" in result.error_message
    
    @pytest.mark.asyncio
    async def test_get_docker_version_compatibility_compatible(self, detector):
        """Test Docker version compatibility check for compatible version."""
        env = DockerEnvironment(
            socket_path="/var/run/docker.sock",
            socket_type=DockerSocketType.UNIX_SOCKET,
            is_available=True,
            docker_version="20.10.17",
            api_version="1.41",
            platform="linux",
            architecture="x86_64"
        )
        
        result = await detector.get_docker_version_compatibility(env)
        
        assert result["compatible"] is True
        assert result["version"] == "20.10.17"
        assert result["api_version"] == "1.41"
        assert result["minimum_required"] == "20.10"
        assert "supported_features" in result
        assert result["supported_features"]["buildkit"] is True
    
    @pytest.mark.asyncio
    async def test_get_docker_version_compatibility_incompatible(self, detector):
        """Test Docker version compatibility check for incompatible version."""
        env = DockerEnvironment(
            socket_path="/var/run/docker.sock",
            socket_type=DockerSocketType.UNIX_SOCKET,
            is_available=True,
            docker_version="19.03.12",
            api_version="1.40"
        )
        
        result = await detector.get_docker_version_compatibility(env)
        
        assert result["compatible"] is False
    
    @pytest.mark.asyncio
    async def test_get_docker_version_compatibility_unavailable(self, detector):
        """Test Docker version compatibility check when Docker is unavailable."""
        env = DockerEnvironment(
            socket_path="",
            socket_type=DockerSocketType.UNIX_SOCKET,
            is_available=False
        )
        
        result = await detector.get_docker_version_compatibility(env)
        
        assert result["compatible"] is False
        assert "not available" in result["reason"]
    
    @pytest.mark.asyncio
    async def test_get_container_context_not_in_container(self, detector):
        """Test getting container context when not running in container."""
        env = DockerEnvironment(
            socket_path="/var/run/docker.sock",
            socket_type=DockerSocketType.UNIX_SOCKET,
            is_available=True
        )
        
        with patch('pathlib.Path.exists', return_value=False):
            context = await detector.get_container_context(env)
            
            assert context["running_in_container"] is False
            assert context["container_id"] is None
    
    @pytest.mark.asyncio
    async def test_get_container_context_in_container(self, detector):
        """Test getting container context when running in container."""
        env = DockerEnvironment(
            socket_path="/var/run/docker.sock",
            socket_type=DockerSocketType.UNIX_SOCKET,
            is_available=True
        )
        
        cgroup_content = "12:devices:/docker/1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef"
        
        with patch('pathlib.Path.exists', return_value=True), \
             patch('builtins.open', mock_open(read_data=cgroup_content)):
            
            context = await detector.get_container_context(env)
            
            assert context["running_in_container"] is True
            assert context["container_id"] == "1234567890ab"  # First 12 chars
    
    @pytest.mark.asyncio
    async def test_generate_troubleshooting_guide_unavailable(self, detector):
        """Test generating troubleshooting guide for unavailable Docker."""
        env = DockerEnvironment(
            socket_path="/var/run/docker.sock",
            socket_type=DockerSocketType.UNIX_SOCKET,
            is_available=False
        )
        
        steps = await detector.generate_troubleshooting_guide(env)
        
        assert len(steps) > 0
        assert "Docker socket is not accessible" in steps[0]
        assert any("docker-compose.yml" in step for step in steps)
    
    @pytest.mark.asyncio
    async def test_generate_troubleshooting_guide_available(self, detector):
        """Test generating troubleshooting guide for available Docker."""
        env = DockerEnvironment(
            socket_path="/var/run/docker.sock",
            socket_type=DockerSocketType.UNIX_SOCKET,
            is_available=True,
            docker_version="20.10.17",
            api_version="1.41",
            platform="linux"
        )
        
        steps = await detector.generate_troubleshooting_guide(env)
        
        assert len(steps) > 0
        assert "Docker environment detected successfully!" in steps[0]
        assert any("20.10.17" in step for step in steps)