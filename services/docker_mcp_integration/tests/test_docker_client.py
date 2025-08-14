"""Tests for Docker client implementation."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from ..core.docker_client import DockerClient
from ..config import DockerConfig
from ..models.container import ContainerListRequest, ContainerOperationRequest, ContainerStatus, AuraServiceType


class TestDockerClient:
    """Test DockerClient functionality."""
    
    @pytest.fixture
    def docker_config(self):
        """Create test Docker configuration."""
        return DockerConfig(
            socket_path="/var/run/docker.sock",
            timeout=10
        )
    
    @pytest.fixture
    def docker_client(self, docker_config):
        """Create DockerClient instance."""
        return DockerClient(docker_config)
    
    def test_aura_service_detection(self, docker_client):
        """Test AURA service detection logic."""
        # Test service detection by name
        is_aura, service_type = docker_client._detect_aura_service("llm_service", {})
        assert is_aura is True
        assert service_type == AuraServiceType.LLM
        
        is_aura, service_type = docker_client._detect_aura_service("speech-service", {})
        assert is_aura is True
        assert service_type == AuraServiceType.SPEECH
        
        # Test service detection by label
        is_aura, service_type = docker_client._detect_aura_service("custom-name", {"aura.service.type": "memory"})
        assert is_aura is True
        assert service_type == AuraServiceType.MEMORY
        
        # Test non-AURA service
        is_aura, service_type = docker_client._detect_aura_service("nginx", {})
        assert is_aura is False
        assert service_type is None
    
    def test_container_status_conversion(self, docker_client):
        """Test Docker status to ContainerStatus conversion."""
        assert docker_client._convert_container_status("running") == ContainerStatus.RUNNING
        assert docker_client._convert_container_status("stopped") == ContainerStatus.STOPPED
        assert docker_client._convert_container_status("exited") == ContainerStatus.EXITED
        assert docker_client._convert_container_status("paused") == ContainerStatus.PAUSED
        assert docker_client._convert_container_status("unknown") == ContainerStatus.EXITED  # Default
    
    def test_port_mapping_extraction(self, docker_client):
        """Test port mapping extraction from Docker data."""
        docker_ports = {
            "8080/tcp": [{"HostIp": "0.0.0.0", "HostPort": "8080"}],
            "9090/udp": [{"HostIp": "127.0.0.1", "HostPort": "9090"}],
            "3000/tcp": None  # No host binding
        }
        
        port_mappings = docker_client._extract_port_mappings(docker_ports)
        
        assert len(port_mappings) == 2
        
        # Check first mapping
        assert port_mappings[0].container_port == 8080
        assert port_mappings[0].host_port == 8080
        assert port_mappings[0].protocol == "tcp"
        assert port_mappings[0].host_ip == "0.0.0.0"
        
        # Check second mapping
        assert port_mappings[1].container_port == 9090
        assert port_mappings[1].host_port == 9090
        assert port_mappings[1].protocol == "udp"
        assert port_mappings[1].host_ip == "127.0.0.1"
    
    def test_network_info_extraction(self, docker_client):
        """Test network information extraction from Docker data."""
        docker_networks = {
            "bridge": {
                "IPAddress": "172.17.0.2",
                "Gateway": "172.17.0.1",
                "IPPrefixLen": "16",
                "MacAddress": "02:42:ac:11:00:02"
            },
            "custom_network": {
                "IPAddress": "192.168.1.10",
                "Gateway": "192.168.1.1",
                "IPPrefixLen": "24"
            }
        }
        
        network_info = docker_client._extract_network_info(docker_networks)
        
        assert len(network_info) == 2
        
        # Check bridge network
        bridge_net = next(n for n in network_info if n.name == "bridge")
        assert bridge_net.ip_address == "172.17.0.2"
        assert bridge_net.gateway == "172.17.0.1"
        assert bridge_net.mac_address == "02:42:ac:11:00:02"
        
        # Check custom network
        custom_net = next(n for n in network_info if n.name == "custom_network")
        assert custom_net.ip_address == "192.168.1.10"
        assert custom_net.gateway == "192.168.1.1"
    
    def test_volume_mount_extraction(self, docker_client):
        """Test volume mount extraction from Docker data."""
        docker_mounts = [
            {
                "Source": "/host/path",
                "Destination": "/container/path",
                "Mode": "rw",
                "Type": "bind"
            },
            {
                "Source": "volume_name",
                "Destination": "/data",
                "Mode": "ro",
                "Type": "volume"
            }
        ]
        
        volume_mounts = docker_client._extract_volume_mounts(docker_mounts)
        
        assert len(volume_mounts) == 2
        
        # Check bind mount
        bind_mount = volume_mounts[0]
        assert bind_mount.source == "/host/path"
        assert bind_mount.destination == "/container/path"
        assert bind_mount.mode == "rw"
        assert bind_mount.type == "bind"
        
        # Check volume mount
        vol_mount = volume_mounts[1]
        assert vol_mount.source == "volume_name"
        assert vol_mount.destination == "/data"
        assert vol_mount.mode == "ro"
        assert vol_mount.type == "volume"
    
    @pytest.mark.asyncio
    async def test_is_available_not_initialized(self, docker_client):
        """Test is_available when client is not initialized."""
        available = await docker_client.is_available()
        assert available is False
    
    @pytest.mark.asyncio
    @patch('os.path.exists')
    @patch('os.access')
    @patch('socket.socket')
    async def test_check_docker_socket_success(self, mock_socket, mock_access, mock_exists, docker_client):
        """Test successful Docker socket check."""
        # Mock file system checks
        mock_exists.return_value = True
        mock_access.return_value = True
        
        # Mock socket connection
        mock_sock = MagicMock()
        mock_socket.return_value = mock_sock
        
        result = await docker_client._check_docker_socket()
        
        assert result is True
        mock_exists.assert_called_once_with("/var/run/docker.sock")
        mock_access.assert_called_once_with("/var/run/docker.sock", os.R_OK)
        mock_sock.connect.assert_called_once_with("/var/run/docker.sock")
        mock_sock.close.assert_called_once()
    
    @pytest.mark.asyncio
    @patch('os.path.exists')
    async def test_check_docker_socket_not_exists(self, mock_exists, docker_client):
        """Test Docker socket check when socket doesn't exist."""
        mock_exists.return_value = False
        
        result = await docker_client._check_docker_socket()
        
        assert result is False
        mock_exists.assert_called_once_with("/var/run/docker.sock")
    
    @pytest.mark.asyncio
    async def test_container_operations_not_available(self, docker_client):
        """Test container operations when Docker client is not available."""
        request = ContainerOperationRequest(container_id="test-container")
        
        with pytest.raises(RuntimeError, match="Docker client not available"):
            await docker_client.start_container(request)
        
        with pytest.raises(RuntimeError, match="Docker client not available"):
            await docker_client.stop_container(request)
        
        with pytest.raises(RuntimeError, match="Docker client not available"):
            await docker_client.restart_container(request)
    
    @pytest.mark.asyncio
    async def test_list_containers_not_available(self, docker_client):
        """Test list containers when Docker client is not available."""
        request = ContainerListRequest()
        
        with pytest.raises(RuntimeError, match="Docker client not available"):
            await docker_client.list_containers(request)