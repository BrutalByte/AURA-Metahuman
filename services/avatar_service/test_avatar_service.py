import pytest
import sys
import os
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
import grpc
import grpc.aio
from concurrent import futures
from fastapi.testclient import TestClient # Import TestClient
import pytest_asyncio

# Mock phonemizer at the module level before importing main
sys.modules['phonemizer'] = MagicMock()
sys.modules['phonemizer.separator'] = MagicMock()

# Adjust path to import main.py and generated protobufs
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'protos')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

import avatar_pb2
import avatar_pb2_grpc
from main import app, AvatarServiceServicer, generate_visemes_from_text, PHONEMIZER_AVAILABLE, ws_manager, ARPABET_TO_VISEME_GROUP

@pytest_asyncio.fixture(scope="module")
def anyio_backend():
    return "asyncio"

@pytest_asyncio.fixture(scope="module")
async def grpc_server():
    # Explicitly get the running loop for gRPC server
    loop = asyncio.get_running_loop()
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=1), loop=loop)
    avatar_pb2_grpc.add_AvatarServiceServicer_to_server(AvatarServiceServicer(), server)
    port = server.add_insecure_port('[::]:0')  # Let OS pick a free port
    await server.start()
    yield f'localhost:{port}'
    await server.stop(0)

@pytest_asyncio.fixture(scope="module")
async def grpc_stub(grpc_server):
    # Explicitly get the running loop for gRPC channel
    loop = asyncio.get_running_loop()
    async with grpc.aio.insecure_channel(grpc_server, loop=loop) as channel:
        yield avatar_pb2_grpc.AvatarServiceStub(channel)

@pytest.fixture(scope="module") # Use regular pytest fixture for TestClient
def http_client():
    with TestClient(app) as client:
        yield client

@pytest.fixture(autouse=True)
def mock_ws_manager_broadcast():
    with patch('main.ws_manager.broadcast', new_callable=AsyncMock) as mock_broadcast:
        yield mock_broadcast

@pytest.mark.asyncio
async def test_generate_visemes_from_text_basic():
    # Changed 'ɛ' to 'e' in mock return to match ARPABET_TO_VISEME_GROUP key
    with patch('main.phonemize', return_value="w ˈe l k ə m | t uː | aʊ r ə"), \
         patch('main.PHONEMIZER_AVAILABLE', True):
        visemes = await generate_visemes_from_text("Welcome to Aura")
        assert len(visemes) > 0
        assert all('group' in v and 'start' in v and 'duration' in v for v in visemes)
        # Check the first few visemes based on the mock return and ARPABET_TO_VISEME_GROUP
        assert visemes[0]['group'] == ARPABET_TO_VISEME_GROUP.get('w', "neutral")
        assert visemes[1]['group'] == ARPABET_TO_VISEME_GROUP.get('e', "neutral") # 'e' maps to 'E'

@pytest.mark.asyncio
async def test_generate_visemes_from_text_empty_text():
    with patch('main.phonemize', return_value=""), \
         patch('main.PHONEMIZER_AVAILABLE', True):
        visemes = await generate_visemes_from_text("")
        assert len(visemes) == 0

@pytest.mark.asyncio
async def test_generate_visemes_from_text_phonemizer_error():
    with patch('main.phonemize', side_effect=Exception("Phonemizer failed")), \
         patch('main.PHONEMIZER_AVAILABLE', True):
        visemes = await generate_visemes_from_text("Test")
        assert len(visemes) == 0

@pytest.mark.asyncio
async def test_grpc_generate_visemes_stream(grpc_stub):
    with patch('main.phonemize', return_value="h ə ˈl oʊ"), \
         patch('main.PHONEMIZER_AVAILABLE', True):
        request = avatar_pb2.VisemeRequest(text="Hello", language="en")
        responses = [r async for r in grpc_stub.GenerateVisemesStream(request)]
        
        assert len(responses) > 0
        assert isinstance(responses[0], avatar_pb2.TimedViseme)
        assert responses[0].group == ARPABET_TO_VISEME_GROUP.get('h', "neutral") # 'h' maps to 'kk'
        assert responses[1].group == ARPABET_TO_VISEME_GROUP.get('ə', "neutral") # 'ə' maps to 'aa'

@pytest.mark.asyncio
async def test_grpc_generate_visemes_stream_phonemizer_unavailable(grpc_stub):
    with patch('main.PHONEMIZER_AVAILABLE', False):
        request = avatar_pb2.VisemeRequest(text="Test", language="en")
        with pytest.raises(grpc.aio.AioRpcError) as e:
            # Iterate through the async generator to trigger the error
            async for _ in grpc_stub.GenerateVisemesStream(request):
                pass
        assert e.value.code() == grpc.StatusCode.UNAVAILABLE

@pytest.mark.asyncio
async def test_http_generate_visemes_success(http_client, mock_ws_manager_broadcast):
    with patch('main.phonemize', return_value="t ɛ s t"), \
         patch('main.PHONEMIZER_AVAILABLE', True):
        response = http_client.post("/internal/generate_visemes", json={"text": "Test", "language": "en"})
        assert response.status_code == 200
        assert response.json()["status"] == "viseme batch broadcast initiated"
        mock_ws_manager_broadcast.assert_called_once()
        broadcast_data = mock_ws_manager_broadcast.call_args[0][0]
        assert broadcast_data["type"] == "viseme_batch"
        assert len(broadcast_data["visemes"]) > 0

@pytest.mark.asyncio
async def test_http_generate_visemes_missing_text(http_client):
    response = http_client.post("/internal/generate_visemes", json={"language": "en"})
    assert response.status_code == 400 # Expect 400 now
    assert "Missing 'text' in payload" in response.json()["detail"]

@pytest.mark.asyncio
async def test_http_generate_visemes_phonemizer_error(http_client, mock_ws_manager_broadcast):
    with patch('main.phonemize', side_effect=Exception("Phonemizer error")), \
         patch('main.PHONEMIZER_AVAILABLE', True):
        response = http_client.post("/internal/generate_visemes", json={"text": "Test", "language": "en"})
        assert response.status_code == 500 # Expect 500 now
        assert "Internal server error" in response.json()["detail"]
        mock_ws_manager_broadcast.assert_not_called()

@pytest.mark.asyncio
async def test_http_process_audio_v2f(http_client, mock_ws_manager_broadcast):
    response = http_client.post("/internal/process_audio_for_v2f", json={"text": "happy"})
    assert response.status_code == 200
    assert response.json()["status"] == "V2F processing simulated."
    mock_ws_manager_broadcast.assert_called_once()
    broadcast_data = mock_ws_manager_broadcast.call_args[0][0]
    assert broadcast_data["type"] == "expression_batch"
    assert len(broadcast_data["expressions"]) > 0

@pytest.mark.asyncio
async def test_http_internal_animate(http_client, mock_ws_manager_broadcast):
    payload = {"type": "test_animation", "data": "some_data"}
    response = http_client.post("/internal/animate", json=payload)
    assert response.status_code == 200
    assert response.json()["status"] == "broadcast initiated"
    mock_ws_manager_broadcast.assert_called_once_with(payload)

@pytest.mark.asyncio
async def test_http_health_check(http_client):
    response = http_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert "connected_clients" in response.json()
    assert "phonemizer_available" in response.json()

@pytest.mark.asyncio
async def test_websocket_connection(http_client):
    with http_client.websocket_connect("/ws") as websocket:
        assert websocket is not None
        websocket.send_text("test message")
        # The server doesn't send anything back, so we just close
        websocket.close()
