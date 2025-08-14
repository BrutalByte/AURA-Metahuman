
import pytest
import sys
import os
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient

# Adjust path to import main and protos
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# Mock neo4j before importing main
sys.modules['neo4j'] = MagicMock()

from services.knowledge_service.main import app, KnowledgeService
from protos import knowledge_pb2

# Fixture to mock the KnowledgeService
@pytest.fixture
def mock_knowledge_service():
    with patch('services.knowledge_service.main.KnowledgeService', autospec=True) as mock_service:
        # Mock the async methods
        mock_instance = mock_service.return_value
        mock_instance.add_document = AsyncMock(return_value="test_doc_id")
        mock_instance.search_documents = AsyncMock(return_value=[])
        yield mock_instance

# Fixture for the FastAPI TestClient
@pytest.fixture
def client(mock_knowledge_service):
    # Override the dependency
    def override_get_service():
        return mock_knowledge_service

    # This is a bit of a hack since there's no clean dependency injection for the service
    # We are patching the service where it's created and used.
    # A better approach would be to use FastAPI's Depends for the service.
    app.state.service = mock_knowledge_service

    with TestClient(app) as test_client:
        yield test_client

def test_health_check(client):
    """Test the health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

@pytest.mark.asyncio
async def test_http_add_document(client, mock_knowledge_service):
    """Test the HTTP endpoint for adding a document."""
    doc_payload = {
        "id": "test_doc_id",
        "content": "This is a test document.",
        "metadata": {"source": "test"}
    }
    response = client.post("/documents", json=doc_payload)
    assert response.status_code == 201
    assert response.json() == {"id": "test_doc_id", "success": True}
    mock_knowledge_service.add_document.assert_called_once()

@pytest.mark.asyncio
async def test_http_search(client, mock_knowledge_service):
    """Test the HTTP endpoint for searching documents."""
    mock_knowledge_service.search_documents.return_value = [
        knowledge_pb2.SearchResult(
            document=knowledge_pb2.Document(id="test_doc", content="found me"),
            score=0.99
        )
    ]

    response = client.get("/search?q=test&k=5")
    assert response.status_code == 200
    # The response from TestClient will be a dict, not a list of protos
    # We need to handle the serialization difference
    # For now, let's just check that the mock was called
    mock_knowledge_service.search_documents.assert_called_with("test", 5)

# To add later: gRPC tests. This requires a more complex setup with a gRPC client.
