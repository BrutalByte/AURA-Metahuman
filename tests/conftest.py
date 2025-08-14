"""
AURA Test Configuration
Pytest fixtures and configuration for AURA testing
"""

import pytest
import asyncio
import tempfile
import shutil
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
import aiohttp
from aiohttp import web
import json
import os
import sys

# Add core modules to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core_modules.error_handler import ErrorHandler
from core_modules.service_monitor import IndividualServiceMonitor as ServiceMonitor
from core_modules.graceful_degradation import GracefulDegradationManager
from core_modules.system_manager import SystemManager

# Test configuration
TEST_CONFIG = {
    "services": {
        "test_llm_service": {
            "url": "http://localhost:18080",
            "health_endpoint": "/health",
            "timeout": 5,
            "critical": True
        },
        "test_speech_service": {
            "url": "http://localhost:15052",
            "health_endpoint": "/health", 
            "timeout": 5,
            "critical": False
        }
    }
}

@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture
def temp_dir():
    """Create a temporary directory for tests"""
    temp_path = tempfile.mkdtemp()
    yield Path(temp_path)
    shutil.rmtree(temp_path)

@pytest.fixture
def mock_env_file(temp_dir):
    """Create a mock .env file for testing"""
    env_content = """
# Test environment file
BRAVE_API_KEY=test_brave_key
NEO4J_PASSWORD=test_password
HF_TOKEN=test_hf_token
VLLM_MODEL=test/model
LOG_LEVEL=DEBUG
"""
    env_file = temp_dir / ".env"
    env_file.write_text(env_content.strip())
    return env_file

@pytest.fixture
def mock_config_dir(temp_dir):
    """Create mock configuration directory"""
    config_dir = temp_dir / "config"
    config_dir.mkdir()
    
    # Create desktop config
    desktop_config = {
        "desktop": {
            "ui_url": "http://localhost:8090"
        },
        "services": TEST_CONFIG["services"],
        "logging": {
            "level": "DEBUG"
        }
    }
    
    with open(config_dir / "desktop_config.yaml", "w") as f:
        import yaml
        yaml.dump(desktop_config, f)
    
    return config_dir

@pytest.fixture
async def mock_http_server():
    """Create a mock HTTP server for testing service calls"""
    app = web.Application()
    
    # Health endpoint
    async def health_handler(request):
        return web.json_response({
            "status": "healthy",
            "timestamp": "2025-01-16T10:30:00Z",
            "service": "mock_service"
        })
    
    # Error endpoint
    async def error_handler(request):
        return web.Response(status=500, text="Internal Server Error")
    
    # Timeout endpoint
    async def timeout_handler(request):
        await asyncio.sleep(10)  # Simulate timeout
        return web.json_response({"status": "ok"})
    
    app.router.add_get("/health", health_handler)
    app.router.add_get("/error", error_handler)
    app.router.add_get("/timeout", timeout_handler)
    
    # Start server
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "localhost", 0)  # Use random port
    await site.start()
    
    # Get the actual port
    port = site._server.sockets[0].getsockname()[1]
    base_url = f"http://localhost:{port}"
    
    yield {
        "app": app,
        "runner": runner,
        "base_url": base_url,
        "port": port
    }
    
    # Cleanup
    await runner.cleanup()

@pytest.fixture
def error_handler():
    """Create a fresh error handler for testing"""
    return ErrorHandler(log_file="test_errors.log")

@pytest.fixture
def service_monitor():
    """Create a fresh service monitor for testing"""
    monitor = ServiceMonitor()
    # Clear default services for testing
    monitor.services.clear()
    monitor.health_status.clear()
    monitor.circuit_breakers.clear()
    return monitor

@pytest.fixture
def degradation_manager():
    """Create a fresh degradation manager for testing"""
    return GracefulDegradationManager()

@pytest.fixture
def system_manager():
    """Create a fresh system manager for testing"""
    return SystemManager()

@pytest.fixture
def mock_aiohttp_session():
    """Create a mock aiohttp session"""
    session = AsyncMock(spec=aiohttp.ClientSession)
    
    # Mock successful response
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value={"status": "healthy"})
    mock_response.text = AsyncMock(return_value="OK")
    
    session.get.return_value.__aenter__.return_value = mock_response
    session.post.return_value.__aenter__.return_value = mock_response
    
    return session

@pytest.fixture
def mock_docker_compose():
    """Mock docker-compose commands"""
    mock = MagicMock()
    mock.return_value.returncode = 0
    mock.return_value.stdout = "service1\nservice2\nservice3"
    mock.return_value.stderr = ""
    return mock

@pytest.fixture
def sample_error_data():
    """Sample error data for testing"""
    return {
        "exception": Exception("Test error"),
        "message": "Test error message",
        "service": "test_service",
        "severity": "medium",
        "category": "service"
    }

@pytest.fixture
def sample_service_health():
    """Sample service health data"""
    from core_modules.service_monitor import ServiceHealth, ServiceStatus
    from datetime import datetime
    
    return ServiceHealth(
        name="test_service",
        status=ServiceStatus.HEALTHY,
        last_check=datetime.now(),
        response_time=0.1,
        error_count=0,
        success_count=5
    )

@pytest.fixture
def mock_plugin():
    """Create a mock plugin for testing"""
    from core_modules.plugin_manager import AuraPlugin
    
    class MockPlugin(AuraPlugin):
        def __init__(self):
            super().__init__()
            self.name = "MockPlugin"
            self.version = "1.0.0"
            self.description = "Mock plugin for testing"
        
        async def initialize(self):
            return True
        
        def get_commands(self):
            return ["test_command"]
        
        async def execute_command(self, command, args):
            if command == "test_command":
                return {"status": "success", "result": "test_result"}
            return {"error": "Unknown command"}
    
    return MockPlugin()

@pytest.fixture(autouse=True)
def setup_test_environment(monkeypatch, temp_dir):
    """Setup test environment variables"""
    # Change to temp directory
    original_cwd = os.getcwd()
    os.chdir(temp_dir)
    
    # Set test environment variables
    monkeypatch.setenv("AURA_TEST_MODE", "true")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("AURA_DATA_DIR", str(temp_dir / "data"))
    
    # Create necessary directories
    (temp_dir / "data").mkdir(exist_ok=True)
    (temp_dir / "logs").mkdir(exist_ok=True)
    (temp_dir / "reports").mkdir(exist_ok=True)
    
    yield
    
    # Cleanup
    os.chdir(original_cwd)

# Test markers
def pytest_configure(config):
    """Configure pytest markers"""
    config.addinivalue_line(
        "markers", "unit: mark test as a unit test"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as an integration test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )
    config.addinivalue_line(
        "markers", "requires_docker: mark test as requiring Docker"
    )
    config.addinivalue_line(
        "markers", "requires_services: mark test as requiring running services"
    )

# Test utilities
class TestUtils:
    """Utility functions for testing"""
    
    @staticmethod
    async def wait_for_condition(condition_func, timeout=5.0, interval=0.1):
        """Wait for a condition to become true"""
        import time
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if await condition_func() if asyncio.iscoroutinefunction(condition_func) else condition_func():
                return True
            await asyncio.sleep(interval)
        
        return False
    
    @staticmethod
    def create_mock_service_response(status=200, data=None):
        """Create a mock service response"""
        mock_response = MagicMock()
        mock_response.status = status
        mock_response.json = AsyncMock(return_value=data or {"status": "ok"})
        mock_response.text = AsyncMock(return_value=json.dumps(data) if data else "OK")
        return mock_response
    
    @staticmethod
    def assert_error_logged(caplog, message_part, level="ERROR"):
        """Assert that an error was logged"""
        import logging
        level_num = getattr(logging, level.upper())
        
        for record in caplog.records:
            if record.levelno >= level_num and message_part in record.message:
                return True
        
        raise AssertionError(f"Expected log message containing '{message_part}' at level {level} not found")

@pytest.fixture
def test_utils():
    """Provide test utilities"""
    return TestUtils

# Async test helpers
@pytest.fixture
def async_test():
    """Decorator for async tests"""
    def decorator(func):
        return pytest.mark.asyncio(func)
    return decorator

# Performance testing fixtures
@pytest.fixture
def performance_monitor():
    """Monitor performance during tests"""
    import time
    import psutil
    
    class PerformanceMonitor:
        def __init__(self):
            self.start_time = None
            self.start_memory = None
            self.measurements = []
        
        def start(self):
            self.start_time = time.time()
            self.start_memory = psutil.Process().memory_info().rss
        
        def stop(self):
            if self.start_time:
                duration = time.time() - self.start_time
                memory_used = psutil.Process().memory_info().rss - self.start_memory
                
                measurement = {
                    "duration": duration,
                    "memory_delta": memory_used,
                    "timestamp": time.time()
                }
                
                self.measurements.append(measurement)
                return measurement
        
        def get_stats(self):
            if not self.measurements:
                return None
            
            durations = [m["duration"] for m in self.measurements]
            memory_deltas = [m["memory_delta"] for m in self.measurements]
            
            return {
                "avg_duration": sum(durations) / len(durations),
                "max_duration": max(durations),
                "min_duration": min(durations),
                "avg_memory_delta": sum(memory_deltas) / len(memory_deltas),
                "max_memory_delta": max(memory_deltas),
                "total_measurements": len(self.measurements)
            }
    
    return PerformanceMonitor()

# Database fixtures for testing
@pytest.fixture
async def mock_neo4j_driver():
    """Mock Neo4j driver for testing"""
    driver = AsyncMock()
    session = AsyncMock()
    
    # Mock successful query
    result = AsyncMock()
    result.data.return_value = [{"n": {"name": "test_node"}}]
    
    session.run.return_value = result
    driver.session.return_value.__aenter__.return_value = session
    
    return driver

@pytest.fixture
async def mock_chroma_client():
    """Mock ChromaDB client for testing"""
    client = AsyncMock()
    collection = AsyncMock()
    
    # Mock collection operations
    collection.add.return_value = None
    collection.query.return_value = {
        "documents": [["test document"]],
        "metadatas": [[{"source": "test"}]],
        "distances": [[0.1]]
    }
    
    client.get_or_create_collection.return_value = collection
    
    return client