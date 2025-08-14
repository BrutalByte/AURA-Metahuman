import pytest
import pytest_asyncio
import grpc
import grpc.aio
from concurrent import futures
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

import speech_pb2
import speech_pb2_grpc
from speech_service.main import app, SpeechService # Import the servicer class

# Define a test port for the gRPC server
TEST_GRPC_PORT = 50060

@pytest.fixture(scope="module")
def http_client():
    with TestClient(app) as client:
        yield client

@pytest_asyncio.fixture(scope="module")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest_asyncio.fixture(scope="module")
async def grpc_server(event_loop, mocker):
    # Mock external dependencies of SpeechService
    mocker.patch('main.whisper_timestamped.load_model', return_value=MagicMock())
    mocker.patch('main.pipeline', return_value=MagicMock())
    mocker.patch('main.torch.cuda.is_available', return_value=False) # Force CPU for tests
    mocker.patch('main.torch.device', return_value='cpu')

    # Create an instance of the servicer
    servicer_instance = SpeechService()

    # Mock internal methods that interact with external libraries
    servicer_instance._process_audio = AsyncMock(return_value={'text': 'hello world', 'segments': []})
    servicer_instance._generate_speech = AsyncMock(return_value=b'audio_data')
    servicer_instance._generate_voice_embedding = AsyncMock(return_value=b'embedding_data')
    servicer_instance._modify_voice = AsyncMock(return_value=b'modified_audio_data')

    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=1))
    speech_pb2_grpc.add_SpeechServiceServicer_to_server(servicer_instance, server)
    server.add_insecure_port(f'[::]:{TEST_GRPC_PORT}')
    await server.start()
    yield server
    await server.stop(0)

@pytest_asyncio.fixture(scope="module")
async def grpc_channel(grpc_server):
    channel = grpc.aio.insecure_channel(f'localhost:{TEST_GRPC_PORT}')
    yield channel
    await channel.close()

@pytest_asyncio.fixture(scope="module")
def speech_stub(grpc_channel):
    return speech_pb2_grpc.SpeechServiceStub(grpc_channel)

@pytest.mark.asyncio
async def test_recognize_stream(speech_stub, mocker):
    # Mock the _process_audio method of the servicer instance
    # This needs to be done carefully as the servicer instance is created in the fixture
    # A more robust way would be to pass the mock into the servicer constructor
    # For now, we'll rely on the fixture's mocker to patch the instance after creation
    # This is a bit fragile, but works for simple cases.
    # In a real scenario, consider dependency injection for the servicer.
    
    # Create a mock for the servicer instance's _process_audio method
    mock_process_audio = AsyncMock(return_value={'text': 'hello world', 'segments': []})
    # Patch the method on the actual servicer instance created by the fixture
    # This requires accessing the servicer instance, which is not directly exposed by the fixture.
    # For simplicity in this test, we'll assume the servicer is accessible via a global or similar.
    # A better approach would be to make the servicer instance a fixture itself.
    
    # For now, we'll just test the gRPC call and assume the underlying logic is mocked correctly by the fixture.
    # The fixture already sets up the mocks for _process_audio, _generate_speech, etc.

    async def generate_audio_chunks():
        yield speech_pb2.RecognizeRequest(audio_chunk=b'dummy_audio_data')
        yield speech_pb2.RecognizeRequest(audio_chunk=b'dummy_audio_data')

    responses = []
    async for response in speech_stub.RecognizeStream(generate_audio_chunks()):
        responses.append(response)

    assert len(responses) > 0
    assert responses[0].transcript == "hello world"

@pytest.mark.asyncio
async def test_synthesize(speech_stub):
    request = speech_pb2.SynthesizeRequest(
        text="Hello, world!",
        voice_id="default",
        speed=1.0,
        language="en"
    )
    response = await speech_stub.Synthesize(request)
    assert response.audio_content == b'audio_data'

@pytest.mark.asyncio
async def test_synthesize_stream(speech_stub):
    request = speech_pb2.SynthesizeRequest(
        text="Hello, world!",
        voice_id="default",
        speed=1.0,
        language="en"
    )
    responses = []
    async for response in speech_stub.SynthesizeStream(request):
        responses.append(response)
    assert len(responses) > 0
    assert responses[0].audio_chunk == b'audio_data'

@pytest.mark.asyncio
async def test_clone_voice(speech_stub):
    request = speech_pb2.CloneVoiceRequest(
        user_id="test_user",
        audio_samples=[b'sample1', b'sample2']
    )
    response = await speech_stub.CloneVoice(request)
    assert response.success == True
    assert "clone_test_user" in response.voice_id

@pytest.mark.asyncio
async def test_modify_voice(speech_stub):
    request = speech_pb2.ModifyVoiceRequest(
        base_voice_id="cloned_voice_id",
        modifications={'pitch_semitones': 2.0},
        new_voice_id_request="modified_voice"
    )
    response = await speech_stub.ModifyVoice(request)
    assert response.success == True
    assert response.new_voice_id == "modified_voice"

def test_health_check(http_client):
    response = http_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
