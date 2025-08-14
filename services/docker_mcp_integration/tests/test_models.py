"""Tests for data models."""

import pytest
from datetime import datetime
from ..models.container import ContainerInfo, ContainerStatus, AuraServiceType, ResourceMetrics
from ..models.mcp import MCPRequest, MCPResponse, MCPError, MCPErrorCode


class TestContainerModels:
    """Test container data models."""
    
    def test_container_info_creation(self):
        """Test ContainerInfo model creation."""
        container = ContainerInfo(
            id="test-container-id",
            name="test-container",
            image="test-image:latest",
            image_id="sha256:test",
            status=ContainerStatus.RUNNING,
            state="running",
            created_at=datetime.utcnow(),
            is_aura_service=True,
            service_type=AuraServiceType.LLM
        )
        
        assert container.id == "test-container-id"
        assert container.name == "test-container"
        assert container.status == ContainerStatus.RUNNING
        assert container.is_aura_service is True
        assert container.service_type == AuraServiceType.LLM
    
    def test_resource_metrics_defaults(self):
        """Test ResourceMetrics default values."""
        metrics = ResourceMetrics()
        
        assert metrics.cpu_percent == 0.0
        assert metrics.memory_usage == 0
        assert metrics.memory_limit == 0
        assert metrics.memory_percent == 0.0
        assert metrics.pids == 0
    
    def test_container_status_enum(self):
        """Test ContainerStatus enum values."""
        assert ContainerStatus.RUNNING == "running"
        assert ContainerStatus.STOPPED == "stopped"
        assert ContainerStatus.PAUSED == "paused"
    
    def test_aura_service_type_enum(self):
        """Test AuraServiceType enum values."""
        assert AuraServiceType.LLM == "llm"
        assert AuraServiceType.SPEECH == "speech"
        assert AuraServiceType.MEMORY == "memory"


class TestMCPModels:
    """Test MCP protocol models."""
    
    def test_mcp_request_creation(self):
        """Test MCPRequest model creation."""
        request = MCPRequest(
            id="test-request-id",
            method="docker.containers.list",
            params={"all": True}
        )
        
        assert request.id == "test-request-id"
        assert request.method == "docker.containers.list"
        assert request.params == {"all": True}
        assert isinstance(request.timestamp, datetime)
    
    def test_mcp_response_success(self):
        """Test successful MCPResponse."""
        response = MCPResponse(
            id="test-request-id",
            success=True,
            result={"containers": []}
        )
        
        assert response.id == "test-request-id"
        assert response.success is True
        assert response.result == {"containers": []}
        assert response.error is None
    
    def test_mcp_response_error(self):
        """Test error MCPResponse."""
        error = MCPError(
            code=MCPErrorCode.INTERNAL_ERROR,
            message="Test error message"
        )
        
        response = MCPResponse(
            id="test-request-id",
            success=False,
            error=error
        )
        
        assert response.id == "test-request-id"
        assert response.success is False
        assert response.result is None
        assert response.error.code == MCPErrorCode.INTERNAL_ERROR
        assert response.error.message == "Test error message"
    
    def test_mcp_error_codes(self):
        """Test MCPErrorCode enum values."""
        assert MCPErrorCode.PARSE_ERROR == "parse_error"
        assert MCPErrorCode.INVALID_REQUEST == "invalid_request"
        assert MCPErrorCode.METHOD_NOT_FOUND == "method_not_found"
        assert MCPErrorCode.INTERNAL_ERROR == "internal_error"