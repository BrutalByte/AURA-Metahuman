import pytest
import pytest_asyncio
import grpc
import grpc.aio
from concurrent import futures
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

import llm_pb2
import llm_pb2_grpc
from services.llm_service.main import app, LLMServiceServicer, backend_manager # Import the servicer and backend_manager

# Define a test port for the gRPC server
TEST_GRPC_PORT = 50059

@pytest.fixture(scope="module")
def http_client():
    with TestClient(app) as client:
        yield client

@pytest_asyncio.fixture(scope="module")
async def grpc_server(mocker_module):
    # Mock the backend_manager to be ready for tests
    backend_manager.backend_ready.set()

    # Patch backend_manager.client and its methods directly
    mock_client = mocker_module.MagicMock()
    mock_client.post = mocker_module.AsyncMock()
    mock_client.stream = mocker_module.AsyncMock()
    mock_client.get = mocker_module.AsyncMock()
    mocker_module.patch('main.backend_manager.client', new=mock_client)

    # Configure the mock client's methods here
    # For test_chat_completion
    mock_post_response = MagicMock()
    mock_post_response.json.return_value = {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 1678886400,
        "model": "test-model",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "Hello, how can I help you?"},
                "finish_reason": "stop"
            }
        ]
    }
    mock_post_response.status_code = 200
    mock_post_response.content = b''
    mock_post_response.headers = {}
    mock_post_response.raise_for_status.return_value = None
    backend_manager.client.post.return_value = mock_post_response

    # For test_chat_completion_stream
    async def async_iter_bytes():
        yield b'''data: {"id": "chatcmpl-stream-test", "object": "chat.completion.chunk", "created": 1678886400, "model": "test-model", "choices": [{"index": 0, "delta": {"role": "assistant", "content": "Hello"}}]}
'''
        yield b'''data: {"id": "chatcmpl-stream-test", "object": "chat.completion.chunk", "created": 1678886400, "model": "test-model", "choices": [{"index": 0, "delta": {"content": ", world!"}}]}
'''
        yield b'''data: [DONE]
'''

    # Ensure backend_manager.client.stream returns an AsyncMock that acts as an async context manager
    mock_stream_context = AsyncMock()
    mock_stream_context.__aenter__.return_value = mock_stream_context # Make it an async context manager
    mock_stream_context.aiter_bytes.return_value = async_iter_bytes()
    backend_manager.client.stream.return_value = mock_stream_context

    # For test_list_models
    mock_get_response = MagicMock()
    mock_get_response.json.return_value = {
        "object": "list",
        "data": [
            {"id": "test-model-1", "object": "model"},
            {"id": "test-model-2", "object": "model"}
        ]
    }
    mock_get_response.status_code = 200
    mock_get_response.content = b''
    mock_get_response.headers = {}
    backend_manager.client.get.return_value = mock_get_response

    
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=1))
    llm_pb2_grpc.add_LLMServiceServicer_to_server(LLMServiceServicer(), server)
    server.add_insecure_port(f'[::]:{TEST_GRPC_PORT}')
    await server.start()
    yield server
    await server.stop(0)

@pytest_asyncio.fixture(scope="module")
async def grpc_channel(grpc_server):
    # Create a gRPC channel to connect to the test server
    channel = grpc.aio.insecure_channel(f'localhost:{TEST_GRPC_PORT}')
    yield channel
    await channel.close()

@pytest_asyncio.fixture(scope="module")
def llm_stub(grpc_channel):
    # Create a gRPC stub for the LLMService
    return llm_pb2_grpc.LLMServiceStub(grpc_channel)

@pytest.mark.asyncio
async def test_chat_completion(llm_stub):
    backend_manager.client.post.reset_mock() # Reset mock calls for this test

    request = llm_pb2.ChatCompletionRequest(
        messages=[llm_pb2.Message(role="user", content="Hi there!")],
        model="test-model",
        temperature=0.7,
        max_tokens=50,
        stream=False
    )
    response = await llm_stub.ChatCompletion(request)

    assert response.id == "chatcmpl-test"
    assert response.choices[0].message.content == "Hello, how can I help you?"
    backend_manager.client.post.assert_called_once()

@pytest.mark.asyncio
async def test_chat_completion_stream(llm_stub):
    backend_manager.client.stream.reset_mock() # Reset mock calls for this test

    request = llm_pb2.ChatCompletionRequest(
        messages=[llm_pb2.Message(role="user", content="Stream me a response!")],
        model="test-model",
        temperature=0.7,
        max_tokens=50,
        stream=True
    )

    responses = []
    async for response in llm_stub.ChatCompletionStream(request):
        responses.append(response)

    assert len(responses) == 2
    assert responses[0].choices[0].message.content == "Hello"
    assert responses[1].choices[0].message.content == ", world!"
    backend_manager.client.stream.assert_called_once()

def test_health_check(http_client):
    response = http_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

@pytest.mark.asyncio
async def test_http_chat_completions(http_client):
    backend_manager.client.post.reset_mock()
    payload = {
        "messages": [{"role": "user", "content": "Hi there!"}],
        "model": "test-model",
    }
    response = http_client.post("/v1/chat/completions", json=payload)
    assert response.status_code == 200
    backend_manager.client.post.assert_called_once()

@pytest.mark.asyncio
async def test_http_list_models(http_client):
    backend_manager.client.get.reset_mock()
    response = http_client.get("/v1/models")
    assert response.status_code == 200
    assert len(response.json()["data"]) == 2
    backend_manager.client.get.assert_called_once()
