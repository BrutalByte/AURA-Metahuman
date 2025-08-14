#!/usr/bin/env python3
"""
Test Utilities and Fixtures for AURA Testing Framework
"""

import asyncio
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any, Optional, AsyncGenerator
from unittest.mock import AsyncMock, Mock
import pytest
import pytest_asyncio
from contextlib import asynccontextmanager

class TestEnvironment:
    """Manages test environment setup and cleanup."""
    
    def __init__(self):
        self.temp_dir: Optional[Path] = None
        self.test_data_dir: Optional[Path] = None
        self.mock_services: Dict[str, Mock] = {}
    
    async def setup(self):
        """Setup test environment."""
        self.temp_dir = Path(tempfile.mkdtemp(prefix="aura_test_"))
        self.test_data_dir = self.temp_dir / "test_data"
        self.test_data_dir.mkdir(exist_ok=True)
        
        # Create test config directory
        config_dir = self.test_data_dir / "config"
        config_dir.mkdir(exist_ok=True)
        
        return self
    
    async def cleanup(self):
        """Cleanup test environment."""
        if self.temp_dir and self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
    
    def create_test_config_file(self, name: str, content: Dict[str, Any]):
        """Create a test configuration file."""
        import yaml
        config_file = self.test_data_dir / "config" / f"{name}.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(content, f)
        return config_file
    
    def create_mock_service(self, service_name: str) -> Mock:
        """Create a mock service."""
        mock_service = AsyncMock()
        self.mock_services[service_name] = mock_service
        return mock_service

@pytest_asyncio.fixture
async def test_environment():
    """Pytest fixture for test environment."""
    env = TestEnvironment()
    await env.setup()
    try:
        yield env
    finally:
        await env.cleanup()

@pytest_asyncio.fixture
async def mock_config_manager():
    """Mock configuration manager for testing."""
    mock = AsyncMock()
    mock.get_configuration.return_value = {
        'host': 'localhost',
        'port': 5432,
        'database': 'test_db'
    }
    mock.set_configuration.return_value = True
    mock.update_configuration.return_value = True
    mock.delete_configuration.return_value = True
    return mock

@pytest_asyncio.fixture
async def mock_auth_manager():
    """Mock authentication manager for testing."""
    mock = AsyncMock()
    mock.authenticate_user.return_value = "test_session_id"
    mock.create_user.return_value = "test_user_id"
    mock.validate_session.return_value = "test_user_id"
    mock.get_user_info.return_value = {
        'id': 'test_user_id',
        'username': 'testuser',
        'email': 'test@example.com',
        'roles': ['viewer']
    }
    return mock

class AsyncContextManagerMock:
    """Mock for async context managers."""
    
    def __init__(self, return_value=None):
        self.return_value = return_value
    
    async def __aenter__(self):
        return self.return_value
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass

def create_test_user_data():
    """Create test user data."""
    return {
        'id': 'test_user_id',
        'username': 'testuser',
        'email': 'test@example.com',
        'full_name': 'Test User',
        'roles': ['viewer'],
        'password_hash': 'hashed_password',
        'created_at': '2024-01-01T00:00:00',
        'metadata': {}
    }

def create_test_config_data():
    """Create test configuration data."""
    return {
        'database': {
            'host': 'localhost',
            'port': 5432,
            'database': 'test_db',
            'username': 'test_user',
            'password': 'test_pass'
        },
        'redis': {
            'host': 'localhost',
            'port': 6379,
            'database': 0
        },
        'monitoring': {
            'enabled': True,
            'metrics_port': 9090,
            'collection_interval': 30
        }
    }

async def wait_for_condition(condition_func, timeout: float = 5.0, interval: float = 0.1):
    """Wait for a condition to become true."""
    start_time = asyncio.get_event_loop().time()
    
    while True:
        if await condition_func() if asyncio.iscoroutinefunction(condition_func) else condition_func():
            return True
        
        if asyncio.get_event_loop().time() - start_time > timeout:
            return False
        
        await asyncio.sleep(interval)

class TestMetrics:
    """Collect test metrics and performance data."""
    
    def __init__(self):
        self.metrics = {}
        self.start_times = {}
    
    def start_timer(self, name: str):
        """Start a timer for a metric."""
        self.start_times[name] = asyncio.get_event_loop().time()
    
    def end_timer(self, name: str):
        """End a timer and record the duration."""
        if name in self.start_times:
            duration = asyncio.get_event_loop().time() - self.start_times[name]
            self.metrics[name] = duration
            del self.start_times[name]
            return duration
        return None
    
    def record_metric(self, name: str, value: Any):
        """Record a metric value."""
        self.metrics[name] = value
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get all recorded metrics."""
        return self.metrics.copy()

@asynccontextmanager
async def temporary_config_override(config_manager, overrides: Dict[str, Any]):
    """Temporarily override configuration values for testing."""
    original_values = {}
    
    # Store original values and apply overrides
    for key, value in overrides.items():
        original_values[key] = await config_manager.get_configuration(key)
        await config_manager.set_configuration(key, value)
    
    try:
        yield
    finally:
        # Restore original values
        for key, original_value in original_values.items():
            if original_value is not None:
                await config_manager.set_configuration(key, original_value)
            else:
                await config_manager.delete_configuration(key)