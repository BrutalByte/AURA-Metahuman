"""
Shared test fixtures for health monitoring service tests.
"""

import pytest
from unittest.mock import Mock, AsyncMock
from datetime import datetime, timedelta

from core.interfaces import FailureContext, FailureTypeEnum


@pytest.fixture
def mock_config_manager():
    """Mock configuration manager with default behavior."""
    config_manager = AsyncMock()
    config_manager.get_config.side_effect = lambda key, default: default
    return config_manager


@pytest.fixture
def mock_distributed_coordinator():
    """Mock distributed coordinator."""
    return Mock()


@pytest.fixture
def mock_docker_client():
    """Mock Docker client for testing."""
    mock_client = Mock()
    mock_client.containers.get.return_value = Mock()
    return mock_client


@pytest.fixture
def sample_failure_context():
    """Create a sample failure context for testing."""
    return FailureContext(
        service_name="test_service",
        failure_type=FailureTypeEnum.TRANSIENT,
        failure_count=1,
        last_success=datetime.now() - timedelta(minutes=5),
        error_details="Service not responding",
        available_nodes=[]
    )


@pytest.fixture
def resource_failure_context():
    """Create a resource failure context for testing."""
    return FailureContext(
        service_name="resource_service",
        failure_type=FailureTypeEnum.RESOURCE,
        failure_count=1,
        last_success=datetime.now() - timedelta(minutes=3),
        error_details="Out of memory",
        resource_constraints={"memory_usage": 95, "cpu_usage": 80}
    )


@pytest.fixture
def distributed_failure_context():
    """Create a distributed failure context for testing."""
    return FailureContext(
        service_name="distributed_service",
        failure_type=FailureTypeEnum.DISTRIBUTED,
        failure_count=1,
        last_success=datetime.now() - timedelta(minutes=15),
        error_details="Distributed consensus failure",
        available_nodes=["node1", "node2", "node3"]
    )