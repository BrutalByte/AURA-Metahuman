# services/avatar_service/main.py

import os
import sys
import asyncio
import httpx # Keep for potential future use
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException
from typing import Dict, Any, List, Set, Optional
import logging
import json
import re # For phoneme cleaning
from collections import defaultdict
import time # For perf logging
import uuid
import grpc
from concurrent import futures

# Add protos to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'protos')))
import avatar_pb2
import avatar_pb2_grpc

# --- Phonemizer Imports ---
try:
    from phonemizer import phonemize
    from phonemizer.separator import Separator
    PHONEMIZER_AVAILABLE = True
except ImportError:
     print("ERROR: phonemizer library not installed. Viseme generation disabled.", file=sys.stderr)
     PHONEMIZER_AVAILABLE = False

logger = logging.getLogger(__name__)

# Basic logging setup (if not inherited from Uvicorn)
log_level = os.environ.get("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=log_level, format='%(asctime)s - %(name)s - %(levelname)s - [%(threadName)s] - %(message)s')

# Config
SERVICE_PORT = int(os.environ.get("AVATAR_SERVICE_PORT", "8091"))
GRPC_PORT = int(os.environ.get("AVATAR_GRPC_PORT", "50052"))

# --- FastAPI App ---
app = FastAPI(title="AURA Avatar Service")

# --- WebSocket Connection Management ---
class WebSocketManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.background_tasks: Dict[str, Set[asyncio.Task]] = {} # Keep for potential future use
        logger.info("WebSocketManager initialized.")

    async def connect(self, websocket: WebSocket) -> str:
        await websocket.accept()
        ws_id = str(uuid.uuid4())
        self.active_connections[ws_id] = websocket
        self.background_tasks[ws_id] = set()
        client_host = websocket.client.host if websocket.client else "unknown"
        logger.info(f"WebSocket client connected: {ws_id} ({client_host}) - {len(self.active_connections)} total")
        return ws_id

    def disconnect(self, ws_id: str):
        logger.info(f"WebSocket client disconnecting: {ws_id}")
        self.active_connections.pop(ws_id, None)
        tasks = self.background_tasks.pop(ws_id, set())
        if tasks: logger.info(f"Cancelling {len(tasks)} background tasks for client {ws_id}"); # ... cancel tasks ...
        logger.info(f"Client {ws_id} removed. ({len(self.active_connections)} remaining)")

    def add_task(self, ws_id: str, task: asyncio.Task): pass # Not used currently
    async def remove_task(self, ws_id: str, task: asyncio.Task): pass # Not used currently

    async def broadcast(self, data: Dict[str, Any]):
        if not self.active_connections: return
        # Create payload string once
        message = json.dumps(data)
        disconnected_clients = []
        # Use list to avoid issues if dict changes during iteration
        for ws_id, websocket in list(self.active_connections.items()):
            try:
                await websocket.send_text(message)
            except Exception as e: # Catches WebSocket closed errors etc.
                logger.warning(f"Failed sending to client {ws_id}: {type(e).__name__}. Marking for disconnect.")
                disconnected_clients.append(ws_id)

        # Remove disconnected clients after broadcast attempt
        for ws_id in disconnected_clients:
            self.disconnect(ws_id) # Handles cleanup

ws_manager = WebSocketManager()


# --- Viseme Generation Logic ---

# Example mapping (Needs tuning for specific VRM model blendshapes)
ARPABET_TO_VISEME_GROUP = {
    'sil': 'neutral', 'sp': 'neutral', 'p': 'PP', 'b': 'PP', 'm': 'PP', 'f': 'FF', 'v': 'FF',
    'θ': 'TH', 'ð': 'TH', 't': 'DD', 'd': 'DD', 'n': 'DD', 's': 'SS', 'z': 'SS', 'l': 'LL',
    'ɹ': 'RR', 'ʃ': 'CH', 'ʒ': 'CH', 'tʃ': 'CH', 'dʒ': 'CH', 'k': 'kk', 'ɡ': 'kk',
    'ŋ': 'kk', 'h': 'kk', 'ə': 'aa', 'ɚ': 'aa', 'ʌ': 'aa', 'a': 'aa', 'ɑ': 'aa',
    'ɛ': 'E', 'e': 'E', 'æ': 'E', 'ɪ': 'I', 'i': 'I', 'ɔ': 'O', 'o': 'O', 'ʊ': 'U', 'u': 'U',
    'aɪ': 'aa', 'aʊ': 'aa', 'ɔɪ': 'O',
}
DEFAULT_VISEME = "neutral"

# Heuristic Duration Estimation Constants
DURATION_VOWEL = 0.10; DURATION_CONSONANT_FRICATIVE = 0.07; DURATION_CONSONANT_NASAL = 0.06;
DURATION_CONSONANT_LIQUID = 0.06; DURATION_CONSONANT_STOP = 0.04; DURATION_CONSONANT_AFFRICATE = 0.08;
DURATION_DIPHTHONG = 0.14; DURATION_SILENCE = 0.05; DEFAULT_DURATION = 0.06;
# Phoneme Categories for Heuristics
VOWELS = {'ə', 'ɚ', 'ʌ', 'a', 'ɑ', 'ɛ', 'e', 'æ', 'ɪ', 'i', 'ɔ', 'o', 'ʊ', 'u'}; DIPHTHONGS = {'aɪ', 'aʊ', 'ɔɪ'}
FRICATIVES = {'f', 'v', 'θ', 'ð', 's', 'z', 'ʃ', 'ʒ', 'h'}; NASALS = {'m', 'n', 'ŋ'}; LIQUIDS = {'l', 'ɹ'}
STOPS = {'p', 'b', 't', 'd', 'k', 'ɡ'}; AFFRICATES = {'tʃ', 'dʒ'}

def estimate_phoneme_durations_heuristic(phonemes: List[str]) -> List[float]:
    durations = []
    for phoneme in phonemes:
        clean_phoneme = re.sub(r'[0-9]', '', phoneme)
        duration = DEFAULT_DURATION
        if clean_phoneme in VOWELS: duration = DURATION_VOWEL
        elif clean_phoneme in DIPHTHONGS: duration = DURATION_DIPHTHONG
        elif clean_phoneme in FRICATIVES: duration = DURATION_CONSONANT_FRICATIVE
        elif clean_phoneme in NASALS: duration = DURATION_CONSONANT_NASAL
        elif clean_phoneme in LIQUIDS: duration = DURATION_CONSONANT_LIQUID
        elif clean_phoneme in STOPS: duration = DURATION_CONSONANT_STOP
        elif clean_phoneme in AFFRICATES: duration = DURATION_CONSONANT_AFFRICATE
        elif clean_phoneme == 'sil' or clean_phoneme == 'sp': duration = DURATION_SILENCE
        durations.append(duration)
    return durations

async def generate_visemes_from_text(text: str, language: str = "en") -> List[Dict]:
    """ Generates viseme timings from text using phonemizer and estimation. """
    if not PHONEMIZER_AVAILABLE: return [] # Return empty if library missing
    logger.info(f"Generating visemes for: '{text[:50]}...' (Lang: {language})")
    visemes_timed = []
    current_time = 0.0
    lang_map = {'en': 'en-us'}
    phonemizer_lang = lang_map.get(language, language)
    all_phonemes = []
    try:
        # Run phonemize potentially in threadpool if it's blocking
        loop = asyncio.get_running_loop()
        phonemes_str = await loop.run_in_executor(None, # Use default executor
            lambda: phonemize(
                text, language=phonemizer_lang, backend='espeak',
                separator=Separator(phone=' ', word='|'), strip=True,
                preserve_punctuation=True, njobs=1 # Use njobs=1 safely
            )
        )
        logger.debug(f"Phonemized: {phonemes_str}")
        words_phonemes = [word.split() for word in phonemes_str.split('|') if word]
        all_phonemes = [p for word in words_phonemes for p in word if p]
    except Exception as e:
        logger.error(f"Phonemization failed for language '{phonemizer_lang}': {e}", exc_info=True)
        raise # Re-raise the exception

    durations = estimate_phoneme_durations_heuristic(all_phonemes)
    if len(durations) != len(all_phonemes): logger.error("Mismatch phoneme/duration count."); return []

    for i, phoneme in enumerate(all_phonemes):
         clean_phoneme = re.sub(r'[0-9]', '', phoneme)
         viseme_group = ARPABET_TO_VISEME_GROUP.get(clean_phoneme, DEFAULT_VISEME)
         duration = durations[i]
         visemes_timed.append({
             "type": "viseme", "group": viseme_group,
             "start": round(current_time, 3), "duration": round(duration, 3)
         })
         current_time += duration

    logger.debug(f"Generated {len(visemes_timed)} timed visemes (heuristic duration).")
    return visemes_timed

# --- gRPC Servicer ---
class AvatarServiceServicer(avatar_pb2_grpc.AvatarServiceServicer):
    async def GenerateVisemesStream(self, request: avatar_pb2.VisemeRequest, context: grpc.aio.ServicerContext):
        logger.info(f"gRPC GenerateVisemesStream called for text: '{request.text[:50]}...'")
        if not PHONEMIZER_AVAILABLE:
            logger.error("Phonemizer not available, cannot generate visemes.")
            context.set_code(grpc.StatusCode.UNAVAILABLE)
            context.set_details("Phonemizer library is not installed on the server.")
            return

        try:
            viseme_data_list = await generate_visemes_from_text(request.text, request.language)

            for viseme_data in viseme_data_list:
                timed_viseme = avatar_pb2.TimedViseme(
                    group=viseme_data.get("group", "neutral"),
                    start_time_s=viseme_data.get("start", 0.0),
                    duration_s=viseme_data.get("duration", 0.0)
                )
                yield timed_viseme
        except Exception as e:
            logger.error(f"Error in GenerateVisemesStream: {e}", exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"An internal error occurred: {e}")

    def ProcessAudioStreamV2F(self, request_iterator, context):
        logger.warning("gRPC ProcessAudioStreamV2F called but is not implemented.")
        context.set_code(grpc.StatusCode.UNIMPLEMENTED)
        context.set_details('Method not implemented!')
        raise NotImplementedError('Method not implemented!')

    def ProcessAudioClipV2F(self, request, context):
        logger.warning("gRPC ProcessAudioClipV2F called but is not implemented.")
        context.set_code(grpc.StatusCode.UNIMPLEMENTED)
        context.set_details('Method not implemented!')
        raise NotImplementedError('Method not implemented!')

# --- FastAPI Lifecycle ---
@app.on_event("startup")
async def startup_event():
    logger.info("Starting up Avatar service...")
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
    avatar_pb2_grpc.add_AvatarServiceServicer_to_server(AvatarServiceServicer(), server)
    server.add_insecure_port(f'[::]:{GRPC_PORT}')
    await server.start()
    logger.info(f"Avatar gRPC server started on port {GRPC_PORT}")
    app.state.grpc_server = server

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down Avatar service...")
    if hasattr(app.state, 'grpc_server'):
        await app.state.grpc_server.stop(0)
        logger.info("Avatar gRPC server stopped.")

# --- HTTP Endpoints ---

@app.post("/internal/generate_visemes")
async def http_generate_visemes(request: Request):
    start_time = time.time()
    try:
        payload = await request.json()
        text = payload.get("text"); language = payload.get("language", "en")
        if not text: raise HTTPException(status_code=400, detail="Missing 'text' in payload")

        viseme_data = await generate_visemes_from_text(text, language)

        if viseme_data:
            await ws_manager.broadcast({"type": "viseme_batch", "visemes": viseme_data})
            duration = time.time() - start_time
            logger.info(f"[PERF_VISEME_GENERATION] Duration: {duration:.3f}s ({len(viseme_data)} visemes)")
            return {"status": "viseme batch broadcast initiated", "count": len(viseme_data)}
        else:
             logger.warning("No visemes generated, nothing to broadcast.")
             return {"status": "No visemes generated", "count": 0}
    except HTTPException: # Re-raise FastAPI HTTPExceptions
        raise
    except Exception as e:
        logger.error(f"Error in generate_visemes endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {e}")

@app.post("/internal/process_audio_for_v2f")
async def http_process_audio_v2f(request: Request):
     logger.warning("Received V2F processing request - V2F model/audio handling NOT IMPLEMENTED.")
     payload = await request.json(); text = payload.get("text", "")
     expressive_blendshapes_timed = []
     if "happy" in text.lower(): expressive_blendshapes_timed = [{"type": "expression", "timestamp": 0.1, "values": {"mouthSmile": 0.6, "cheekSquint": 0.3}}]
     elif "sad" in text.lower(): expressive_blendshapes_timed = [{"type": "expression", "timestamp": 0.1, "values": {"mouthFrown": 0.5, "browDown": 0.4}}]
     else: expressive_blendshapes_timed = [{"type": "expression", "timestamp": 0.1, "values": {}}] # Neutral
     await ws_manager.broadcast({"type": "expression_batch", "expressions": expressive_blendshapes_timed})
     return {"status": "V2F processing simulated."}


@app.post("/internal/animate")
async def internal_animate(payload: Dict[str, Any]):
    logger.debug(f"Received direct animation broadcast request: Type={payload.get('type')}")
    await ws_manager.broadcast(payload)
    return {"status": "broadcast initiated", "clients": len(ws_manager.active_connections)}


# --- WebSocket Endpoint ---
@app.websocket("/ws")
async def websocket_avatar_endpoint(websocket: WebSocket):
    ws_id = await ws_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            logger.debug(f"Received from avatar ws {ws_id}: {data}")
    except WebSocketDisconnect: logger.info(f"Avatar WebSocket client disconnected: {ws_id}")
    except Exception as e: logger.error(f"Avatar WebSocket error for {ws_id}: {e}", exc_info=True)
    finally: ws_manager.disconnect(ws_id)


# --- Health Check ---
@app.get("/health")
async def health_check():
    """Enhanced health check endpoint with detailed status information."""
    start_time = time.time()
    
    try:
        # Check phonemizer availability
        phonemizer_status = "healthy" if PHONEMIZER_AVAILABLE else "degraded"
        phonemizer_error = None if PHONEMIZER_AVAILABLE else "Phonemizer not available"
        
        # Check V2F model status
        v2f_status = "healthy"
        v2f_error = None
        try:
            # Test if V2F model is loaded (this is a placeholder check)
            # In a real implementation, you might test model inference
            pass
        except Exception as e:
            v2f_status = "unhealthy"
            v2f_error = str(e)
        
        # Determine overall status
        if phonemizer_status == "healthy" and v2f_status == "healthy":
            overall_status = "healthy"
        elif phonemizer_status == "degraded" and v2f_status == "healthy":
            overall_status = "degraded"
        else:
            overall_status = "unhealthy"
        
        response_time = time.time() - start_time
        
        return {
            "status": overall_status,
            "service": "avatar_service",
            "timestamp": time.time(),
            "response_time": response_time,
            "components": {
                "phonemizer": {
                    "status": phonemizer_status,
                    "available": PHONEMIZER_AVAILABLE,
                    "error": phonemizer_error
                },
                "v2f_model": {
                    "status": v2f_status,
                    "error": v2f_error
                },
                "websocket": {
                    "status": "healthy",
                    "connected_clients": len(ws_manager.active_connections)
                }
            },
            "metrics": {
                "uptime": time.time() - app.state.start_time if hasattr(app.state, 'start_time') else 0,
                "total_requests": getattr(app.state, 'request_count', 0),
                "connected_clients": len(ws_manager.active_connections),
                "memory_usage": _get_memory_usage(),
                "cpu_usage": _get_cpu_usage()
            },
            "version": "1.0.0"
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "avatar_service",
            "error": str(e),
            "timestamp": time.time(),
            "version": "1.0.0"
        }

def _get_memory_usage() -> dict:
    """Get current memory usage information."""
    try:
        import psutil
        process = psutil.Process()
        memory_info = process.memory_info()
        return {
            "rss": memory_info.rss,
            "vms": memory_info.vms,
            "percent": process.memory_percent()
        }
    except ImportError:
        return {"error": "psutil not available"}
    except Exception as e:
        return {"error": str(e)}


def _get_cpu_usage() -> dict:
    """Get current CPU usage information."""
    try:
        import psutil
        process = psutil.Process()
        return {
            "percent": process.cpu_percent(),
            "num_threads": process.num_threads()
        }
    except ImportError:
        return {"error": "psutil not available"}
    except Exception as e:
        return {"error": str(e)}


@app.on_event("startup")
async def startup_event():
    """Initialize service state on startup."""
    app.state.start_time = time.time()
    app.state.request_count = 0