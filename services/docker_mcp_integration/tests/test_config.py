"""Tests for configuration management."""

import pytest
import os
from unittest.mock import patch
from ..config import Settings, DockerConfig, MCPConfig, get_settings


class TestConfiguration:
    """Test configuration management."""
    
    def test_docker_config_defaults(self):
        """Test DockerConfig default values."""
        config = DockerConfig()
        
        assert config.socket_path == "/var/run/docker.sock"
        assert config.api_version == "auto"
        assert config.timeout == 30
        assert config.tls_verify is False
    
    def test_mcp_config_defaults(self):
        """Test MCPConfig default values."""
        config = MCPConfig()
        
        assert config.server_url == "http://host.docker.internal:3000"
        assert config.timeout == 30
        assert config.retry_attempts == 3
        assert config.retry_delay == 5
        assert config.enable_tls is True
        assert config.verify_certificates is True
        assert config.max_connections == 10
    
    def test_settings_defaults(self):
        """Test Settings default values."""
        settings = Settings()
        
        assert settings.service_name == "docker-mcp-integration"
        assert settings.service_port == 8096
        assert settings.host == "0.0.0.0"
        assert settings.environment == "development"
        assert settings.debug is False
    
    @patch.dict(os.environ, {
        "DOCKER_MCP_SERVICE_PORT": "9000",
        "MCP_SERVER_URL": "http://custom-mcp:4000",
        "LOG_LEVEL": "DEBUG"
    })
    def test_settings_from_environment(self):
        """Test Settings loading from environment variables."""
        settings = Settings()
        
        assert settings.service_port == 9000
        assert settings.mcp.server_url == "http://custom-mcp:4000"
        assert settings.monitoring.log_level == "DEBUG"
    
    def test_get_settings_singleton(self):
        """Test get_settings returns consistent instance."""
        settings1 = get_settings()
        settings2 = get_settings()
        
        # Should be the same configuration
        assert settings1.service_name == settings2.service_name
        assert settings1.service_port == settings2.service_port
    
    def test_aura_integration_urls(self):
        """Test AURA service integration URLs."""
        settings = Settings()
        
        assert settings.aura_web_server_url == "http://aura_web_server:8090"
        assert settings.aura_llm_service_url == "http://llm_service:8080"
        assert settings.aura_knowledge_service_url == "http://knowledge_service:8092"
        assert settings.aura_memory_service_url == "http://memory_service:8000"