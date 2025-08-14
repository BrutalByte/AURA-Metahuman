import pytest
from pytest_mock import MockerFixture
from unittest.mock import AsyncMock, MagicMock
from .main import backend_manager

@pytest.fixture(scope="module")
def mocker_module(pytestconfig):
    """Module-scoped mocker fixture."""
    return MockerFixture(pytestconfig)

@pytest.fixture(scope="module")
def backend_client_mock(mocker_module):
    """Module-scoped mock for backend_manager.client."""
    mock_client = mocker_module.MagicMock()
    mock_client.post = mocker_module.AsyncMock()
    mock_client.stream = mocker_module.AsyncMock()
    return mock_client

@pytest.fixture(scope="module", autouse=True)
def patch_backend_manager_client(mocker_module, backend_client_mock):
    """Patches backend_manager.client before main is imported."""
    mocker_module.patch.object(backend_manager, 'client', new=backend_client_mock)
