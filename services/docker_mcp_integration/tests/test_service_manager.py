"""Tests for service manager."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from ..core.service_manager import ServiceManager
from ..config import Settings
from ..models.container import ContainerListRequest
from ..models.mcp import MCPConnectionStatus


class TestServiceManager:
    """Test ServiceManager functionality."""
    
    @pytest.fixture
    def settings(self):
        """Create test settings."""
        return Settings()
    
    @pytest.fixture
    def service_manager(self, settings):
        """Create ServiceManager instance."""
        return ServiceManager(settings)
    
    @pytest.mark.asyncio
    async def test_initialization(self, service_manager):
        """Test service manager initialization."""
        assert not service_manager._initialized
        assert not service_manager._running
        
        await service_manager.initialize()
        
        assert service_manager._initialized
        assert not service_manager._running
    
    @pytest.mark.asyncio
    async def test_start_stop_lifecycle(self, service_manager):
        """Test service manager start/stop lifecycle."""
        await service_manager.initialize()
        
        # Test start
        await service_manager.start()
        assert service_manager._running
        
        # Test stop
        await service_manager.stop()
        assert not service_manager._running
    
    @pytest.mark.asyncio
    async def test_health_check_uninitialized(self, service_manager):
        """Test health check when uninitialized."""
        health = await service_manager.health_check()
        
        assert health["overall"] is False
        assert health["initialized"] is False
        assert health["running"] is False
    
    @pytest.mark.asyncio
    async def test_health_check_initialized(self, service_manager):
        """Test health check when initialized and running."""
        await service_manager.initialize()
        await service_manager.start()
        
        health = await service_manager.health_check()
        
        assert health["initialized"] is True
        assert health["running"] is True
        # Overall health depends on component health (currently placeholder)
        assert "docker_client" in health
        assert "mcp_client" in health
    
    @pytest.mark.asyncio
    async def test_get_metrics(self, service_manager):
        """Test metrics retrieval."""
        metrics = await service_manager.get_metrics()
        
        assert "service" in metrics
        assert "uptime" in metrics
        assert "timestamp" in metrics
        assert metrics["service"] == "docker-mcp-integration"
    
    @pytest.mark.asyncio
    async def test_get_status(self, service_manager):
        """Test status retrieval."""
        status = await service_manager.get_status()
        
        assert "service" in status
        assert "version" in status
        assert "initialized" in status
        assert "running" in status
        assert "configuration" in status
        assert "health" in status
        assert "timestamp" in status
    
    @pytest.mark.asyncio
    async def test_list_containers_placeholder(self, service_manager):
        """Test list containers placeholder implementation."""
        request = ContainerListRequest(all=True)
        containers = await service_manager.list_containers(request)
        
        # Currently returns empty list (placeholder)
        assert isinstance(containers, list)
        assert len(containers) == 0
    
    @pytest.mark.asyncio
    async def test_get_container_placeholder(self, service_manager):
        """Test get container placeholder implementation."""
        container = await service_manager.get_container("test-container")
        
        # Currently returns None (placeholder)
        assert container is None
    
    @pytest.mark.asyncio
    async def test_container_operations_placeholder(self, service_manager):
        """Test container operations placeholder implementations."""
        from ..models.container import ContainerOperationRequest
        
        request = ContainerOperationRequest(container_id="test-container")
        
        # All operations currently return False (placeholder)
        assert await service_manager.start_container(request) is False
        assert await service_manager.stop_container(request) is False
        assert await service_manager.restart_container(request) is False
    
    @pytest.mark.asyncio
    async def test_mcp_operations_placeholder(self, service_manager):
        """Test MCP operations placeholder implementations."""
        # MCP connection state
        state = await service_manager.get_mcp_connection_state()
        assert state.status == MCPConnectionStatus.DISCONNECTED
        
        # MCP server info
        info = await service_manager.get_mcp_server_info()
        assert info is None
        
        # MCP reconnect
        result = await service_manager.reconnect_mcp()
        assert result is False
    
    @pytest.mark.asyncio
    async def test_discovery_operations_placeholder(self, service_manager):
        """Test discovery operations placeholder implementations."""
        # Discovery status
        status = await service_manager.get_discovery_status()
        assert "enabled" in status
        assert "docker_detected" in status
        assert "mcp_detected" in status
        
        # Refresh discovery
        result = await service_manager.refresh_discovery()
        assert "success" in result
        assert "timestamp" in result