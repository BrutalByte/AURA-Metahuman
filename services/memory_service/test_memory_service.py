
import pytest
import sys
import os
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient
import numpy as np

# Adjust path to import main and protos
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# Mock Milvus and SentenceTransformer before importing main
sys.modules['pymilvus'] = MagicMock()
sys.modules['sentence_transformers'] = MagicMock()

from services.memory_service.main import app, MemoryService
from protos import memory_pb2

# Fixture to mock the MemoryService
@pytest.fixture
def mock_memory_service():
    with patch('services.memory_service.main.MemoryService', autospec=True) as mock_service:
        mock_instance = mock_service.return_value
        mock_instance.store_memory = AsyncMock(return_value="test_mem_id")
        mock_instance.retrieve_memories = AsyncMock(return_value=[])
        yield mock_instance

# Fixture for the FastAPI TestClient
@pytest.fixture
def client(mock_memory_service):
    app.state.service = mock_memory_service
    with TestClient(app) as test_client:
        yield test_client

def test_health_check(client):
    """Test the health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

@pytest.mark.asyncio
async def test_http_store_memory(client, mock_memory_service):
    """Test the HTTP endpoint for storing a memory."""
    payload = {
        "text": "test memory",
        "collection": "test_collection"
    }
    response = client.post("/store", json=payload)
    assert response.status_code == 201
    assert response.json() == {"id": "test_mem_id", "success": True}
    mock_memory_service.store_memory.assert_called_once()

@pytest.mark.asyncio
async def test_http_retrieve_memory(client, mock_memory_service):
    """Test the HTTP endpoint for retrieving memories."""
    mock_memory_service.retrieve_memories.return_value = [
        memory_pb2.Memory(id="test_mem_id", content="test memory")
    ]
    payload = {
        "query": "test query",
        "top_k": 3,
        "collection": "test_collection"
    }
    response = client.post("/retrieve", json=payload)
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["content"] == "test memory"
    mock_memory_service.retrieve_memories.assert_called_with("test query", 3, "test_collection")
