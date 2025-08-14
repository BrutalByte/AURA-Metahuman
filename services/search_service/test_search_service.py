
import pytest
import sys
import os
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient

# Adjust path to import main and protos
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# Mock httpx before importing main
sys.modules['httpx'] = MagicMock()

# Set a dummy API key for the test environment
os.environ['BRAVE_API_KEY'] = 'test-key'

from services.search_service.main import app, SearchService
from protos import search_pb2

# Fixture to mock the SearchService
@pytest.fixture
def mock_search_service():
    with patch('services.search_service.main.SearchService', autospec=True) as mock_service:
        mock_instance = mock_service.return_value
        mock_instance.perform_search = AsyncMock(return_value=[])
        # Mock the cache attribute
        mock_instance.cache = {}
        yield mock_instance

# Fixture for the FastAPI TestClient
@pytest.fixture
def client(mock_search_service):
    app.state.service = mock_search_service
    with TestClient(app) as test_client:
        yield test_client

def test_health_check(client):
    """Test the health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

@pytest.mark.asyncio
async def test_http_search(client, mock_search_service):
    """Test the HTTP endpoint for performing a search."""
    mock_search_service.perform_search.return_value = [
        search_pb2.SearchResult(title="Test Result", url="http://example.com", snippet="A test snippet")
    ]
    response = client.get("/search?q=test")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["title"] == "Test Result"
    mock_search_service.perform_search.assert_called_with("test", "brave", 10)
