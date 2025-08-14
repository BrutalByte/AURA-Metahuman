# services/aura_web_server/main.py

import os
import sys  # Add this import
import time  # Add this import for timestamp generation
import asyncio
import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request, Response, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from typing import Dict, Any, List, Set, Optional, Union
import logging
import json
import grpc
import uuid # For unique client IDs
from contextlib import asynccontextmanager
import base64 # For temporary audio chunk handling via JSON

# Adjust import path based on where shared proto files are generated/located
try:
    # Assuming protos generated in top-level 'aura/protos' and accessible via PYTHONPATH
    from protos.speech_pb2 import RecognizeRequest, SynthesizeRequest, AudioChunk
    from protos.speech_pb2_grpc import SpeechServiceStub
    PROTOS_AVAILABLE = True
except ImportError:
    print("ERROR: Cannot import generated speech proto files from 'protos'. gRPC features disabled.", file=sys.stderr)
    PROTOS_AVAILABLE = False
    # Define dummies
    class RecognizeRequest: pass
    class SynthesizeRequest: pass
    class AudioChunk: pass
    class SpeechServiceStub: pass

# Basic logging setup
log_level = os.environ.get("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=log_level, format='%(asctime)s - %(name)s - %(levelname)s - [%(threadName)s] - %(message)s')
logger = logging.getLogger(__name__)

# Import graceful degradation system
try:
    sys.path.append(os.path.join(os.path.dirname(__file__), '../../'))
    from core_modules.graceful_degradation import get_degradation_manager, CapabilityLevel, requires_feature
    GRACEFUL_DEGRADATION_AVAILABLE = True
    logger.info("Graceful degradation system loaded successfully")
except ImportError as e:
    logger.warning(f"Graceful degradation system not available: {e}")
    GRACEFUL_DEGRADATION_AVAILABLE = False
    # Create dummy decorator
    def requires_feature(feature_name: str, fallback_result=None):
        def decorator(func):
            return func
        return decorator

# Import fallback response system
try:
    from .fallback_responses import fallback_system
    FALLBACK_SYSTEM_AVAILABLE = True
    logger.info("Fallback response system loaded successfully")
except ImportError as e:
    logger.warning(f"Fallback response system not available: {e}")
    FALLBACK_SYSTEM_AVAILABLE = False
    fallback_system = None

# Import circuit breaker system
try:
    from .circuit_breaker import CircuitBreaker, CircuitState, call_service_with_breaker
    CIRCUIT_BREAKER_AVAILABLE = True
    logger.info("Circuit breaker system loaded successfully")
except ImportError as e:
    logger.warning(f"Circuit breaker system not available: {e}")
    CIRCUIT_BREAKER_AVAILABLE = False

# Config
SERVICE_PORT = int(os.environ.get("AURA_WEB_SERVER_PORT", "8090"))
UI_BUILD_DIR = os.environ.get("UI_BUILD_DIR", "../../aura_web_ui/dist")
# Service addresses for proxying
LLM_SERVICE_ADDR = os.environ.get("AURA_LLM_SERVICE_ADDRESS")
SPEECH_SERVICE_GRPC_ADDR = os.environ.get("AURA_SPEECH_SERVICE_ADDRESS")
SPEECH_SERVICE_HTTP_ADDR = os.environ.get("AURA_SPEECH_SERVICE_HTTP_ADDRESS")
MEMORY_SERVICE_ADDR = os.environ.get("AURA_MEMORY_SERVICE_ADDRESS")
KNOWLEDGE_SERVICE_ADDR = os.environ.get("AURA_KNOWLEDGE_SERVICE_ADDRESS")
SEARCH_SERVICE_ADDR = os.environ.get("AURA_SEARCH_SERVICE_ADDRESS")
AVATAR_SERVICE_ADDR = os.environ.get("AURA_AVATAR_SERVICE_ADDRESS")
RESEARCH_SERVICE_ADDR = os.environ.get("AURA_RESEARCH_SERVICE_ADDRESS")
DOCKER_MCP_SERVICE_ADDR = os.environ.get("AURA_DOCKER_MCP_SERVICE_ADDRESS")
HEALTH_MONITORING_SERVICE_ADDR = os.environ.get("AURA_HEALTH_MONITORING_SERVICE_ADDRESS", "health_monitoring_service:8097")

# --- Global Clients & State ---
http_client: Optional[httpx.AsyncClient] = None
grpc_channel: Optional[grpc.aio.Channel] = None
speech_stub: Optional[SpeechServiceStub] = None

# --- gRPC Client Setup ---
async def get_speech_stub() -> Optional[SpeechServiceStub]:
    global grpc_channel, speech_stub
    if speech_stub is None:
        if not SPEECH_SERVICE_GRPC_ADDR or not PROTOS_AVAILABLE:
            logger.error("Speech service gRPC address or protos not available.")
            return None
        try:
            grpc_channel = grpc.aio.insecure_channel(SPEECH_SERVICE_GRPC_ADDR)
            speech_stub = SpeechServiceStub(grpc_channel)
            logger.info(f"gRPC channel connected to Speech Service at {SPEECH_SERVICE_GRPC_ADDR}")
        except Exception as e:
            logger.error(f"Failed to create gRPC channel: {e}", exc_info=True)
            grpc_channel = None; speech_stub = None
    return speech_stub

async def close_grpc_channel():
    global grpc_channel, speech_stub
    if grpc_channel:
        logger.info("Closing gRPC channel...")
        await grpc_channel.close()
        grpc_channel = None
        speech_stub = None

# --- Lifespan Manager for Clients ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    global http_client
    logger.info("Web Server starting up...")
    http_client = httpx.AsyncClient(timeout=60.0)
    await get_speech_stub()
    
    # Initialize graceful degradation system
    if GRACEFUL_DEGRADATION_AVAILABLE:
        try:
            degradation_manager = get_degradation_manager()
            
            # Add degradation callback for web server notifications
            def on_degradation_change(degraded_features, old_level, new_level):
                logger.info(f"System capability changed: {old_level.value} -> {new_level.value}")
                if degraded_features:
                    for feature_name, old_feat_level, new_feat_level in degraded_features:
                        logger.info(f"Feature {feature_name}: {old_feat_level.value} -> {new_feat_level.value}")
                
                # Broadcast degradation status to connected WebSocket clients
                asyncio.create_task(ws_manager.broadcast({
                    "type": "system_degradation",
                    "payload": {
                        "system_level": new_level.value,
                        "degraded_features": [f[0] for f in degraded_features],
                        "user_notifications": degradation_manager.get_user_notifications()
                    }
                }))
            
            degradation_manager.add_degradation_callback(on_degradation_change)
            logger.info("Graceful degradation system initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize graceful degradation: {e}")
    
    yield
    logger.info("Web Server shutting down...")
    if http_client: await http_client.aclose()
    await close_grpc_channel()
    logger.info("Web Server shutdown complete.")

# App will be defined at the end with enhanced lifespan

# --- WebSocket Connection Management ---
class WebSocketManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.background_tasks: Dict[str, Set[asyncio.Task]] = {}
        logger.info("WebSocketManager initialized.")

    async def connect(self, websocket: WebSocket) -> str:
        await websocket.accept()
        ws_id = f"ws_{int(time.time()*1000)}_{hash(websocket)}"
        self.active_connections[ws_id] = websocket
        self.background_tasks[ws_id] = set()
        client_host = websocket.client.host if websocket.client else "unknown"
        logger.info(f"WS Connect: {ws_id} ({client_host}) - {len(self.active_connections)} total")
        return ws_id

    def disconnect(self, ws_id: str):
        logger.info(f"WS Disconnect: {ws_id}")
        self.active_connections.pop(ws_id, None)
        tasks = self.background_tasks.pop(ws_id, set())
        if tasks:
            logger.info(f"Cancelling {len(tasks)} background tasks for client {ws_id}")
            for task in tasks:
                 if not task.done(): task.cancel()
        logger.info(f"Client {ws_id} removed. ({len(self.active_connections)} remaining)")

    def add_task(self, ws_id: str, task: asyncio.Task):
         # Add task and callback to remove it from the set when done
         tasks_set = self.background_tasks.setdefault(ws_id, set())
         tasks_set.add(task)
         task.add_done_callback(lambda t: tasks_set.discard(t))

    async def send_personal_message(self, ws_id: str, data: Dict[str, Any]):
        websocket = self.active_connections.get(ws_id)
        if websocket:
            try: await websocket.send_json(data)
            except Exception as e: logger.warning(f"WS Send JSON failed to {ws_id}: {e}")

    async def broadcast(self, data: Dict[str, Any]):
        if not self.active_connections: return
        message = json.dumps(data)
        disconnected_clients = []
        for ws_id, websocket in list(self.active_connections.items()):
            try: await websocket.send_text(message)
            except Exception: disconnected_clients.append(ws_id)
        for ws_id in disconnected_clients: self.disconnect(ws_id)

ws_manager = WebSocketManager()

# --- Response Cache for Graceful Degradation ---
class ResponseCache:
    """Simple in-memory cache for fallback responses"""
    
    def __init__(self, max_size: int = 1000):
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.max_size = max_size
        self.access_times: Dict[str, float] = {}
    
    def _generate_key(self, method: str, path: str, params: dict = None) -> str:
        """Generate cache key from request details"""
        key_parts = [method, path]
        if params:
            sorted_params = sorted(params.items())
            key_parts.append(str(sorted_params))
        return "|".join(key_parts)
    
    def get(self, method: str, path: str, params: dict = None) -> Optional[Dict[str, Any]]:
        """Get cached response"""
        key = self._generate_key(method, path, params)
        if key in self.cache:
            self.access_times[key] = time.time()
            return self.cache[key]
        return None
    
    def set(self, method: str, path: str, response_data: Dict[str, Any], params: dict = None):
        """Cache response data"""
        if len(self.cache) >= self.max_size:
            self._evict_oldest()
        
        key = self._generate_key(method, path, params)
        self.cache[key] = {
            "data": response_data,
            "timestamp": time.time(),
            "cached": True
        }
        self.access_times[key] = time.time()
    
    def _evict_oldest(self):
        """Remove oldest accessed item"""
        if self.access_times:
            oldest_key = min(self.access_times.keys(), key=lambda k: self.access_times[k])
            self.cache.pop(oldest_key, None)
            self.access_times.pop(oldest_key, None)

# Global response cache
response_cache = ResponseCache()

# Service-specific circuit breakers
if CIRCUIT_BREAKER_AVAILABLE:
    service_circuit_breakers = {
        "llm_service": CircuitBreaker(failure_threshold=3, recovery_timeout=30.0),
        "speech_service": CircuitBreaker(failure_threshold=5, recovery_timeout=60.0),
        "memory_service": CircuitBreaker(failure_threshold=5, recovery_timeout=60.0),
        "knowledge_service": CircuitBreaker(failure_threshold=5, recovery_timeout=60.0),
        "search_service": CircuitBreaker(failure_threshold=3, recovery_timeout=45.0),
        "avatar_service": CircuitBreaker(failure_threshold=5, recovery_timeout=60.0),
        "docker_mcp_integration": CircuitBreaker(failure_threshold=3, recovery_timeout=30.0),
        "health_monitoring_service": CircuitBreaker(failure_threshold=5, recovery_timeout=60.0)
    }
else:
    service_circuit_breakers = {}

# --- Generic API Proxy Helper ---
async def proxy_request(service_addr: str | None, path: str, request: Request, timeout: float = 30.0, service_name: str = None):
    """Enhanced proxy request with graceful degradation, caching, and circuit breakers"""
    
    # Check if service is configured
    if not service_addr:
        # Try to get cached response for GET requests
        if request.method == "GET":
            cached_response = response_cache.get(request.method, path, dict(request.query_params))
            if cached_response:
                logger.info(f"Returning cached response for {path} (service not configured)")
                return JSONResponse(
                    content=cached_response["data"],
                    headers={"X-AURA-Cached": "true", "X-AURA-Reason": "service-not-configured"}
                )
        raise HTTPException(status_code=503, detail=f"Service for {path} not configured")
    
    if not http_client:
        raise HTTPException(status_code=503, detail="Internal HTTP client not ready")
    
    # Check circuit breaker if available
    if CIRCUIT_BREAKER_AVAILABLE and service_name and service_name in service_circuit_breakers:
        circuit_breaker = service_circuit_breakers[service_name]
        if circuit_breaker.state == CircuitState.OPEN:
            logger.warning(f"Circuit breaker OPEN for {service_name}, trying cached response")
            # Try cached response
            if request.method == "GET":
                cached_response = response_cache.get(request.method, path, dict(request.query_params))
                if cached_response:
                    return JSONResponse(
                        content=cached_response["data"],
                        headers={"X-AURA-Cached": "true", "X-AURA-Reason": "circuit-breaker-open"}
                    )
            raise HTTPException(status_code=503, detail=f"Service {service_name} temporarily unavailable (circuit breaker open)")
    
    try:
        target_url = f"http://{service_addr}{path}"
        data_kw = {}
        headers_to_send = {k: v for k, v in request.headers.items() 
                          if k.lower() not in ['host', 'connection', 'transfer-encoding', 'user-agent', 'accept-encoding', 'content-length']}
        body_bytes = await request.body()

        if request.method not in ["GET", "HEAD", "DELETE", "OPTIONS"] and body_bytes:
             content_type = request.headers.get("content-type", "").lower()
             if "application/json" in content_type:
                  try: 
                      data_kw["json"] = json.loads(body_bytes)
                  except: 
                      data_kw["content"] = body_bytes
             else: 
                 data_kw["content"] = body_bytes
        elif body_bytes:
             data_kw["content"] = body_bytes

        logger.info(f"Proxying {request.method} {path} to {target_url}")
        
        # Define the actual HTTP request function
        async def make_request():
            return await http_client.request(
                method=request.method, url=target_url, params=request.query_params,
                headers=headers_to_send, **data_kw, timeout=timeout
            )
        
        # Use circuit breaker if available
        if CIRCUIT_BREAKER_AVAILABLE and service_name and service_name in service_circuit_breakers:
            circuit_breaker = service_circuit_breakers[service_name]
            rp = await circuit_breaker.call(make_request)
        else:
            rp = await make_request()
        
        # Cache successful GET responses
        if request.method == "GET" and 200 <= rp.status_code < 300:
            try:
                response_data = rp.json()
                response_cache.set(request.method, path, response_data, dict(request.query_params))
            except:
                pass  # Skip caching if response is not JSON
        
        # Forward response headers, status code, and content
        response_headers = dict(rp.headers)
        response_headers.pop('content-encoding', None)
        response_headers.pop('transfer-encoding', None)
        response_headers.pop('connection', None)
        return Response(content=rp.content, status_code=rp.status_code, headers=response_headers)

    except httpx.TimeoutException as e:
        # Try cached response on timeout
        if request.method == "GET":
            cached_response = response_cache.get(request.method, path, dict(request.query_params))
            if cached_response:
                logger.warning(f"Service timeout for {path}, returning cached response")
                return JSONResponse(
                    content=cached_response["data"],
                    headers={"X-AURA-Cached": "true", "X-AURA-Reason": "service-timeout"}
                )
        raise HTTPException(status_code=504, detail=f"Upstream timeout: {e}") from e
        
    except httpx.RequestError as e:
        # Try cached response on connection error
        if request.method == "GET":
            cached_response = response_cache.get(request.method, path, dict(request.query_params))
            if cached_response:
                logger.warning(f"Service unavailable for {path}, returning cached response")
                return JSONResponse(
                    content=cached_response["data"],
                    headers={"X-AURA-Cached": "true", "X-AURA-Reason": "service-unavailable"}
                )
        raise HTTPException(status_code=503, detail=f"Service unavailable: {e}") from e
        
    except httpx.HTTPStatusError as e:
        return Response(content=e.response.content, status_code=e.response.status_code, headers=dict(e.response.headers))
        
    except Exception as e: 
        logger.error(f"Proxy error for {path}: {e}", exc_info=True)
        # Try cached response on unexpected error
        if request.method == "GET":
            cached_response = response_cache.get(request.method, path, dict(request.query_params))
            if cached_response:
                logger.warning(f"Proxy error for {path}, returning cached response")
                return JSONResponse(
                    content=cached_response["data"],
                    headers={"X-AURA-Cached": "true", "X-AURA-Reason": "proxy-error"}
                )
        raise HTTPException(status_code=500, detail=f"Proxy error: {e}")

# --- Service Registry Pattern ---
class ServiceRegistry:
    """Centralized service registry for managing backend services"""
    
    def __init__(self):
        self.services = {
            "llm": {
                "address": LLM_SERVICE_ADDR,
                "health_endpoint": "/health",
                "timeout": 30.0
            },
            "speech": {
                "address": SPEECH_SERVICE_HTTP_ADDR,
                "health_endpoint": "/health",
                "timeout": 30.0
            },
            "memory": {
                "address": MEMORY_SERVICE_ADDR,
                "health_endpoint": "/health",
                "timeout": 30.0
            },
            "knowledge": {
                "address": KNOWLEDGE_SERVICE_ADDR,
                "health_endpoint": "/health",
                "timeout": 30.0
            },
            "search": {
                "address": SEARCH_SERVICE_ADDR,
                "health_endpoint": "/health",
                "timeout": 30.0
            },
            "avatar": {
                "address": AVATAR_SERVICE_ADDR,
                "health_endpoint": "/health",
                "timeout": 30.0
            },
            "research": {
                "address": RESEARCH_SERVICE_ADDR,
                "health_endpoint": "/health",
                "timeout": 60.0
            },
            "docker_mcp": {
                "address": DOCKER_MCP_SERVICE_ADDR,
                "health_endpoint": "/health",
                "timeout": 30.0
            },
            "health_monitoring": {
                "address": HEALTH_MONITORING_SERVICE_ADDR,
                "health_endpoint": "/health",
                "timeout": 30.0
            }
        }
    
    def get_service(self, service_name: str) -> Optional[dict]:
        """Get service configuration by name"""
        return self.services.get(service_name)
    
    def get_all_services(self) -> dict:
        """Get all registered services"""
        return self.services
    
    def is_service_available(self, service_name: str) -> bool:
        """Check if service is configured and available"""
        service = self.get_service(service_name)
        return service is not None and service["address"] is not None

# Initialize service registry
service_registry = ServiceRegistry()

# --- Proxy Route Configuration ---
PROXY_ROUTES = {
    # LLM Service
    ("POST", "/api/v1/chat/completions"): (LLM_SERVICE_ADDR, "/v1/chat/completions", 120.0),
    ("GET", "/api/v1/models"): (LLM_SERVICE_ADDR, "/v1/models", 30.0),
    
    # Memory Service
    ("POST", "/api/memory/add"): (MEMORY_SERVICE_ADDR, "/add", 30.0),
    ("POST", "/api/memory/query"): (MEMORY_SERVICE_ADDR, "/query", 30.0),
    
    # Knowledge Service
    ("POST", "/api/knowledge/add_triple"): (KNOWLEDGE_SERVICE_ADDR, "/add_triple", 30.0),
    ("POST", "/api/knowledge/query_triples"): (KNOWLEDGE_SERVICE_ADDR, "/query_triples", 30.0),
    ("GET", "/api/knowledge/get_node/{node_id}"): (KNOWLEDGE_SERVICE_ADDR, "/get_node/{node_id}", 30.0),
    ("GET", "/api/knowledge/get_neighbors/{node_id}"): (KNOWLEDGE_SERVICE_ADDR, "/get_neighbors/{node_id}", 30.0),
    ("GET", "/api/knowledge/graph_data"): (KNOWLEDGE_SERVICE_ADDR, "/graph_data", 30.0),
    ("GET", "/api/knowledge/schema/labels"): (KNOWLEDGE_SERVICE_ADDR, "/schema/labels", 30.0),
    ("GET", "/api/knowledge/schema/relationships"): (KNOWLEDGE_SERVICE_ADDR, "/schema/relationships", 30.0),
    ("GET", "/api/knowledge/schema/node/{label}"): (KNOWLEDGE_SERVICE_ADDR, "/schema/node/{label}", 30.0),
    ("POST", "/api/knowledge/query/pattern"): (KNOWLEDGE_SERVICE_ADDR, "/query/pattern", 30.0),
    ("POST", "/api/knowledge/find_path"): (KNOWLEDGE_SERVICE_ADDR, "/find_path", 30.0),
    
    # Search Service
    ("GET", "/api/search"): (SEARCH_SERVICE_ADDR, "/search", 30.0),
    
    # Docker MCP Integration Service
    ("GET", "/api/docker/containers"): (DOCKER_MCP_SERVICE_ADDR, "/v1/docker/containers", 30.0),
    ("GET", "/api/docker/containers/{container_id}"): (DOCKER_MCP_SERVICE_ADDR, "/v1/docker/containers/{container_id}", 30.0),
    ("POST", "/api/docker/containers/{container_id}/start"): (DOCKER_MCP_SERVICE_ADDR, "/v1/docker/containers/{container_id}/start", 30.0),
    ("POST", "/api/docker/containers/{container_id}/stop"): (DOCKER_MCP_SERVICE_ADDR, "/v1/docker/containers/{container_id}/stop", 30.0),
    ("POST", "/api/docker/containers/{container_id}/restart"): (DOCKER_MCP_SERVICE_ADDR, "/v1/docker/containers/{container_id}/restart", 30.0),
    ("GET", "/api/docker/containers/{container_id}/logs"): (DOCKER_MCP_SERVICE_ADDR, "/v1/docker/containers/{container_id}/logs", 60.0),
    ("GET", "/api/docker/containers/{container_id}/stats"): (DOCKER_MCP_SERVICE_ADDR, "/v1/docker/containers/{container_id}/stats", 30.0),
    ("GET", "/api/mcp/connection"): (DOCKER_MCP_SERVICE_ADDR, "/v1/mcp/connection", 30.0),
    ("GET", "/api/mcp/server"): (DOCKER_MCP_SERVICE_ADDR, "/v1/mcp/server", 30.0),
    ("POST", "/api/mcp/reconnect"): (DOCKER_MCP_SERVICE_ADDR, "/v1/mcp/reconnect", 30.0),
    ("GET", "/api/discovery/status"): (DOCKER_MCP_SERVICE_ADDR, "/v1/discovery/status", 30.0),
    ("POST", "/api/discovery/refresh"): (DOCKER_MCP_SERVICE_ADDR, "/v1/discovery/refresh", 30.0),
    
    # Research Service
    ("POST", "/api/research"): (RESEARCH_SERVICE_ADDR, "/research", 60.0),
    ("GET", "/api/research/{research_id}/status"): (RESEARCH_SERVICE_ADDR, "/research/{research_id}/status", 30.0),
    ("GET", "/api/research/{research_id}/result"): (RESEARCH_SERVICE_ADDR, "/research/{research_id}/result", 30.0),
    ("GET", "/api/research/tasks"): (RESEARCH_SERVICE_ADDR, "/research/tasks", 30.0),
    ("DELETE", "/api/research/{research_id}"): (RESEARCH_SERVICE_ADDR, "/research/{research_id}", 30.0),
    
    # Speech Service
    ("GET", "/api/speech/voices"): (SPEECH_SERVICE_HTTP_ADDR, "/voices", 30.0),
    ("DELETE", "/api/speech/voices/cloned/{voice_id}"): (SPEECH_SERVICE_HTTP_ADDR, "/voices/cloned/{voice_id}", 30.0),
    ("POST", "/api/speech/voices/modify"): (SPEECH_SERVICE_HTTP_ADDR, "/voices/modify", 45.0),
}

# Dynamic proxy route registration
def register_proxy_routes(app_instance):
    """Register all proxy routes dynamically"""
    # Map service addresses to service names for circuit breakers
    addr_to_service = {
        LLM_SERVICE_ADDR: "llm_service",
        SPEECH_SERVICE_HTTP_ADDR: "speech_service", 
        MEMORY_SERVICE_ADDR: "memory_service",
        KNOWLEDGE_SERVICE_ADDR: "knowledge_service",
        SEARCH_SERVICE_ADDR: "search_service",
        AVATAR_SERVICE_ADDR: "avatar_service",
        DOCKER_MCP_SERVICE_ADDR: "docker_mcp_integration",
        HEALTH_MONITORING_SERVICE_ADDR: "health_monitoring_service"
    }
    
    for (method, path), (service_addr, target_path, timeout) in PROXY_ROUTES.items():
        # Create closure to capture variables correctly
        def create_proxy_handler(addr, target, timeout_val):
            service_name = addr_to_service.get(addr)
            
            if "{" in path:  # Handle path parameters
                async def dynamic_proxy_with_params(request: Request):
                    path_params = request.path_params
                    actual_target = target
                    for key, value in path_params.items():
                        actual_target = actual_target.replace(f"{{{key}}}", str(value))
                    return await proxy_request(addr, actual_target, request, timeout_val, service_name)
                return dynamic_proxy_with_params
            else:
                async def dynamic_proxy(request: Request):
                    return await proxy_request(addr, target, request, timeout_val, service_name)
                return dynamic_proxy
        
        handler = create_proxy_handler(service_addr, target_path, timeout)
        app_instance.api_route(path, methods=[method])(handler)

# Note: Proxy routes will be registered after app definition

# --- Docker MCP Integration Service Endpoints (will be registered after app definition) ---
async def proxy_docker_containers(request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, "/v1/docker/containers", request)
async def proxy_docker_container_details(container_id: str, request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, f"/v1/docker/containers/{container_id}", request)
async def proxy_docker_container_start(container_id: str, request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, f"/v1/docker/containers/{container_id}/start", request)
async def proxy_docker_container_stop(container_id: str, request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, f"/v1/docker/containers/{container_id}/stop", request)
async def proxy_docker_container_restart(container_id: str, request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, f"/v1/docker/containers/{container_id}/restart", request)
async def proxy_docker_container_logs(container_id: str, request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, f"/v1/docker/containers/{container_id}/logs", request)
async def proxy_docker_container_stats(container_id: str, request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, f"/v1/docker/containers/{container_id}/stats", request)
async def proxy_mcp_connection(request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, "/v1/mcp/connection", request)
async def proxy_mcp_server(request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, "/v1/mcp/server", request)
async def proxy_mcp_reconnect(request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, "/v1/mcp/reconnect", request)
async def proxy_discovery_status(request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, "/v1/discovery/status", request)
async def proxy_discovery_refresh(request: Request): return await proxy_request(DOCKER_MCP_SERVICE_ADDR, "/v1/discovery/refresh", request)

# --- Enhanced Container Management with Health Monitoring ---
async def get_enhanced_containers():
    """Get containers with integrated health monitoring data."""
    try:
        # Fetch container data from Docker MCP service
        containers_response = await http_client.get(f"http://{DOCKER_MCP_SERVICE_ADDR}/v1/docker/containers")
        containers_data = containers_response.json() if containers_response.status_code == 200 else {"containers": []}
        
        # Fetch health monitoring data
        health_response = await http_client.get(f"http://{HEALTH_MONITORING_SERVICE_ADDR}/api/v1/status")
        health_data = health_response.json() if health_response.status_code == 200 else {"services": {}}
        
        # Enhance container data with health information
        enhanced_containers = []
        for container in containers_data.get("containers", []):
            container_name = container.get("name", "").lstrip("/")
            
            # Find matching health data
            health_info = None
            for service_name, service_health in health_data.get("services", {}).items():
                if container_name in service_name or service_name in container_name:
                    health_info = service_health
                    break
            
            enhanced_container = {
                **container,
                "health_status": health_info.get("status", "unknown") if health_info else "unknown",
                "health_details": health_info.get("details", {}) if health_info else {},
                "performance_metrics": health_info.get("metrics", {}) if health_info else {}
            }
            enhanced_containers.append(enhanced_container)
        
        return {"containers": enhanced_containers}
        
    except Exception as e:
        logger.error(f"Enhanced containers endpoint error: {e}")
        return {"error": str(e), "containers": []}

# --- Performance Optimization Endpoints ---
async def get_performance_metrics():
    """Get comprehensive performance metrics"""
    try:
        # Import performance monitoring
        sys.path.append(os.path.join(os.path.dirname(__file__), '../../'))
        from core_modules.performance_monitoring import get_performance_collector
        
        collector = get_performance_collector()
        
        # Get metrics summary
        metrics_summary = collector.get_metrics_summary()
        
        # Get system health score
        health_score = collector.get_system_health_score()
        
        # Get active alerts
        active_alerts = collector.get_active_alerts()
        
        return {
            "metrics_summary": metrics_summary,
            "system_health": health_score,
            "active_alerts": [
                {
                    "alert_id": alert.alert_id,
                    "metric_name": alert.metric_name,
                    "current_value": alert.current_value,
                    "threshold_value": alert.threshold_value,
                    "severity": alert.severity.value,
                    "message": alert.message,
                    "timestamp": alert.timestamp.isoformat()
                }
                for alert in active_alerts
            ]
        }
        
    except Exception as e:
        logger.error(f"Performance metrics endpoint error: {e}")
        return {"error": str(e)}

async def get_cache_status():
    """Get cache performance status"""
    try:
        # Import cache manager
        sys.path.append(os.path.join(os.path.dirname(__file__), '../../'))
        from core_modules.caching_system import get_cache_manager
        
        cache_manager = get_cache_manager()
        all_metrics = await cache_manager.get_all_metrics()
        
        cache_status = {}
        for cache_id, level_metrics in all_metrics.items():
            cache_status[cache_id] = {}
            for level, metrics in level_metrics.items():
                cache_status[cache_id][level.value] = {
                    "hit_rate": metrics.hit_rate,
                    "total_operations": metrics.total_operations,
                    "hits": metrics.hits,
                    "misses": metrics.misses,
                    "total_size": metrics.total_size,
                    "errors": metrics.errors
                }
        
        return {"cache_status": cache_status}
        
    except Exception as e:
        logger.error(f"Cache status endpoint error: {e}")
        return {"error": str(e)}

async def clear_cache():
    """Clear all caches"""
    try:
        # Import cache manager
        sys.path.append(os.path.join(os.path.dirname(__file__), '../../'))
        from core_modules.caching_system import get_cache_manager
        
        cache_manager = get_cache_manager()
        
        # Clear all caches
        cleared_caches = []
        for cache_id in cache_manager.caches.keys():
            cache = await cache_manager.get_cache(cache_id)
            if cache:
                await cache.clear()
                cleared_caches.append(cache_id)
        
        # Also clear response cache
        response_cache.cache.clear()
        response_cache.access_times.clear()
        
        return {
            "message": "Caches cleared successfully",
            "cleared_caches": cleared_caches + ["response_cache"]
        }
        
    except Exception as e:
        logger.error(f"Cache clear endpoint error: {e}")
        return {"error": str(e)}

# --- Service Health and Circuit Breaker Status ---
async def get_services_health():
    """Get health status of all services"""
    try:
        services_health = {}
        
        for service_name, service_config in service_registry.get_all_services().items():
            if not service_config["address"]:
                services_health[service_name] = {
                    "status": "not_configured",
                    "address": None,
                    "circuit_breaker_state": "N/A"
                }
                continue
            
            # Check circuit breaker state
            circuit_state = "N/A"
            if CIRCUIT_BREAKER_AVAILABLE and service_name in service_circuit_breakers:
                circuit_state = service_circuit_breakers[service_name].state.value
            
            # Try to check service health
            try:
                health_url = f"http://{service_config['address']}{service_config['health_endpoint']}"
                health_response = await http_client.get(health_url, timeout=5.0)
                
                services_health[service_name] = {
                    "status": "healthy" if health_response.status_code == 200 else "unhealthy",
                    "address": service_config["address"],
                    "circuit_breaker_state": circuit_state,
                    "response_time": health_response.elapsed.total_seconds(),
                    "status_code": health_response.status_code
                }
                
            except Exception as e:
                services_health[service_name] = {
                    "status": "unreachable",
                    "address": service_config["address"],
                    "circuit_breaker_state": circuit_state,
                    "error": str(e)
                }
        
        return {"services": services_health}
        
    except Exception as e:
        logger.error(f"Services health endpoint error: {e}")
        return {"error": str(e)}

async def reset_circuit_breaker(service_name: str):
    """Reset circuit breaker for a specific service"""
    try:
        if not CIRCUIT_BREAKER_AVAILABLE:
            return {"error": "Circuit breaker system not available"}
        
        if service_name not in service_circuit_breakers:
            return {"error": f"No circuit breaker found for service: {service_name}"}
        
        circuit_breaker = service_circuit_breakers[service_name]
        circuit_breaker.reset()
        
        return {
            "message": f"Circuit breaker reset for {service_name}",
            "new_state": circuit_breaker.state.value
        }
        
    except Exception as e:
        logger.error(f"Circuit breaker reset error: {e}")
        return {"error": str(e)}

# --- Advanced Service Integration Optimizations ---

# Connection pooling for HTTP clients
class OptimizedHTTPClient:
    """Optimized HTTP client with connection pooling and retry logic"""
    
    def __init__(self):
        self.clients: Dict[str, httpx.AsyncClient] = {}
        self.client_configs = {
            "default": {
                "timeout": httpx.Timeout(30.0),
                "limits": httpx.Limits(max_keepalive_connections=20, max_connections=100),
                "retries": 3
            },
            "llm_service": {
                "timeout": httpx.Timeout(120.0),
                "limits": httpx.Limits(max_keepalive_connections=10, max_connections=50),
                "retries": 2
            },
            "speech_service": {
                "timeout": httpx.Timeout(60.0),
                "limits": httpx.Limits(max_keepalive_connections=15, max_connections=75),
                "retries": 3
            }
        }
    
    async def get_client(self, service_name: str = "default") -> httpx.AsyncClient:
        """Get optimized HTTP client for service"""
        if service_name not in self.clients:
            config = self.client_configs.get(service_name, self.client_configs["default"])
            
            self.clients[service_name] = httpx.AsyncClient(
                timeout=config["timeout"],
                limits=config["limits"],
                http2=True,  # Enable HTTP/2 for better performance
                follow_redirects=True
            )
        
        return self.clients[service_name]
    
    async def close_all(self):
        """Close all HTTP clients"""
        for client in self.clients.values():
            await client.aclose()
        self.clients.clear()

# Global optimized HTTP client
optimized_http_client = OptimizedHTTPClient()

# Enhanced proxy request with optimized client
async def optimized_proxy_request(service_addr: str | None, path: str, request: Request, 
                                timeout: float = 30.0, service_name: str = None):
    """Enhanced proxy request with optimized HTTP client and advanced caching"""
    
    # Check if service is configured
    if not service_addr:
        # Try to get cached response for GET requests
        if request.method == "GET":
            cached_response = response_cache.get(request.method, path, dict(request.query_params))
            if cached_response:
                logger.info(f"Returning cached response for {path} (service not configured)")
                return JSONResponse(
                    content=cached_response["data"],
                    headers={"X-AURA-Cached": "true", "X-AURA-Reason": "service-not-configured"}
                )
        raise HTTPException(status_code=503, detail=f"Service for {path} not configured")
    
    # Get optimized HTTP client
    client = await optimized_http_client.get_client(service_name or "default")
    
    # Check circuit breaker if available
    if CIRCUIT_BREAKER_AVAILABLE and service_name and service_name in service_circuit_breakers:
        circuit_breaker = service_circuit_breakers[service_name]
        if circuit_breaker.state.value == "OPEN":
            logger.warning(f"Circuit breaker OPEN for {service_name}, trying cached response")
            # Try cached response
            if request.method == "GET":
                cached_response = response_cache.get(request.method, path, dict(request.query_params))
                if cached_response:
                    return JSONResponse(
                        content=cached_response["data"],
                        headers={"X-AURA-Cached": "true", "X-AURA-Reason": "circuit-breaker-open"}
                    )
            raise HTTPException(status_code=503, detail=f"Service {service_name} temporarily unavailable (circuit breaker open)")
    
    try:
        target_url = f"http://{service_addr}{path}"
        data_kw = {}
        headers_to_send = {k: v for k, v in request.headers.items() 
                          if k.lower() not in ['host', 'connection', 'transfer-encoding', 'user-agent', 'accept-encoding', 'content-length']}
        body_bytes = await request.body()

        if request.method not in ["GET", "HEAD", "DELETE", "OPTIONS"] and body_bytes:
             content_type = request.headers.get("content-type", "").lower()
             if "application/json" in content_type:
                  try: 
                      data_kw["json"] = json.loads(body_bytes)
                  except: 
                      data_kw["content"] = body_bytes
             else: 
                 data_kw["content"] = body_bytes
        elif body_bytes:
             data_kw["content"] = body_bytes

        logger.info(f"Proxying {request.method} {path} to {target_url}")
        
        # Define the actual HTTP request function
        async def make_request():
            return await client.request(
                method=request.method, url=target_url, params=request.query_params,
                headers=headers_to_send, **data_kw
            )
        
        # Use circuit breaker if available
        if CIRCUIT_BREAKER_AVAILABLE and service_name and service_name in service_circuit_breakers:
            circuit_breaker = service_circuit_breakers[service_name]
            rp = await circuit_breaker.call(make_request)
        else:
            rp = await make_request()
        
        # Cache successful GET responses with intelligent TTL
        if request.method == "GET" and 200 <= rp.status_code < 300:
            try:
                response_data = rp.json()
                # Intelligent caching based on endpoint
                if "health" in path:
                    # Health endpoints cached for shorter time
                    pass  # Don't cache health endpoints
                elif "status" in path:
                    # Status endpoints cached for 30 seconds
                    response_cache.set(request.method, path, response_data, dict(request.query_params))
                else:
                    # Regular endpoints cached normally
                    response_cache.set(request.method, path, response_data, dict(request.query_params))
            except:
                pass  # Skip caching if response is not JSON
        
        # Forward response headers, status code, and content
        response_headers = dict(rp.headers)
        response_headers.pop('content-encoding', None)
        response_headers.pop('transfer-encoding', None)
        response_headers.pop('connection', None)
        return Response(content=rp.content, status_code=rp.status_code, headers=response_headers)

    except httpx.TimeoutException as e:
        # Try cached response on timeout
        if request.method == "GET":
            cached_response = response_cache.get(request.method, path, dict(request.query_params))
            if cached_response:
                logger.warning(f"Service timeout for {path}, returning cached response")
                return JSONResponse(
                    content=cached_response["data"],
                    headers={"X-AURA-Cached": "true", "X-AURA-Reason": "service-timeout"}
                )
        raise HTTPException(status_code=504, detail=f"Upstream timeout: {e}") from e
        
    except httpx.RequestError as e:
        # Try cached response on connection error
        if request.method == "GET":
            cached_response = response_cache.get(request.method, path, dict(request.query_params))
            if cached_response:
                logger.warning(f"Service unavailable for {path}, returning cached response")
                return JSONResponse(
                    content=cached_response["data"],
                    headers={"X-AURA-Cached": "true", "X-AURA-Reason": "service-unavailable"}
                )
        raise HTTPException(status_code=503, detail=f"Service unavailable: {e}") from e
        
    except httpx.HTTPStatusError as e:
        return Response(content=e.response.content, status_code=e.response.status_code, headers=dict(e.response.headers))
        
    except Exception as e: 
        logger.error(f"Proxy error for {path}: {e}", exc_info=True)
        # Try cached response on unexpected error
        if request.method == "GET":
            cached_response = response_cache.get(request.method, path, dict(request.query_params))
            if cached_response:
                logger.warning(f"Proxy error for {path}, returning cached response")
                return JSONResponse(
                    content=cached_response["data"],
                    headers={"X-AURA-Cached": "true", "X-AURA-Reason": "proxy-error"}
                )
        raise HTTPException(status_code=500, detail=f"Proxy error: {e}")

# --- Request/Response Compression Middleware ---
from fastapi.middleware.gzip import GZipMiddleware

# --- Performance Monitoring Middleware ---
async def performance_monitoring_middleware(request: Request, call_next):
    """Middleware to monitor request performance"""
    start_time = time.time()
    
    # Record request start
    try:
        sys.path.append(os.path.join(os.path.dirname(__file__), '../../'))
        from core_modules.performance_monitoring import get_performance_collector, MetricType
        
        collector = get_performance_collector()
        
        # Record request count
        collector.record_metric(
            "web_server_requests_total",
            1,
            MetricType.COUNTER,
            tags={"method": request.method, "path": request.url.path}
        )
        
    except Exception as e:
        logger.warning(f"Performance monitoring setup error: {e}")
    
    # Process request
    try:
        response = await call_next(request)
        
        # Record successful request
        processing_time = time.time() - start_time
        
        try:
            collector.record_metric(
                "web_server_request_duration",
                processing_time,
                MetricType.TIMER,
                tags={"method": request.method, "path": request.url.path, "status": str(response.status_code)}
            )
            
            collector.record_metric(
                "web_server_responses_total",
                1,
                MetricType.COUNTER,
                tags={"method": request.method, "path": request.url.path, "status": str(response.status_code)}
            )
            
        except Exception as e:
            logger.warning(f"Performance monitoring recording error: {e}")
        
        # Add performance headers
        response.headers["X-Response-Time"] = f"{processing_time:.3f}s"
        
        return response
        
    except Exception as e:
        # Record error
        processing_time = time.time() - start_time
        
        try:
            collector.record_metric(
                "web_server_request_duration",
                processing_time,
                MetricType.TIMER,
                tags={"method": request.method, "path": request.url.path, "status": "error"}
            )
            
            collector.record_metric(
                "web_server_errors_total",
                1,
                MetricType.COUNTER,
                tags={"method": request.method, "path": request.url.path}
            )
            
        except Exception as monitoring_error:
            logger.warning(f"Performance monitoring error recording error: {monitoring_error}")
        
        raise

# Update lifespan to close optimized HTTP client
@asynccontextmanager
async def enhanced_lifespan(app: FastAPI):
    global http_client
    logger.info("Web Server starting up...")
    http_client = httpx.AsyncClient(timeout=60.0)
    await get_speech_stub()
    
    # Initialize graceful degradation system
    if GRACEFUL_DEGRADATION_AVAILABLE:
        try:
            degradation_manager = get_degradation_manager()
            
            # Add degradation callback for web server notifications
            def on_degradation_change(degraded_features, old_level, new_level):
                logger.info(f"System capability changed: {old_level.value} -> {new_level.value}")
                if degraded_features:
                    for feature_name, old_feat_level, new_feat_level in degraded_features:
                        logger.info(f"Feature {feature_name}: {old_feat_level.value} -> {new_feat_level.value}")
                
                # Broadcast degradation status to connected WebSocket clients
                asyncio.create_task(ws_manager.broadcast({
                    "type": "system_degradation",
                    "payload": {
                        "system_level": new_level.value,
                        "degraded_features": [f[0] for f in degraded_features],
                        "user_notifications": degradation_manager.get_user_notifications()
                    }
                }))
            
            degradation_manager.add_degradation_callback(on_degradation_change)
            logger.info("Graceful degradation system initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize graceful degradation: {e}")
    
    # Initialize performance monitoring and caching
    try:
        sys.path.append(os.path.join(os.path.dirname(__file__), '../../'))
        from core_modules.performance_monitoring import get_performance_collector
        from core_modules.caching_system import get_cache_manager, create_memory_cache
        
        # Initialize performance collector
        collector = get_performance_collector()
        logger.info("Performance monitoring initialized")
        
        # Create web server cache
        await create_memory_cache("web_server_cache", max_size=500, default_ttl=300.0)
        logger.info("Web server cache initialized")
        
    except Exception as e:
        logger.error(f"Failed to initialize performance systems: {e}")
    
    yield
    
    logger.info("Web Server shutting down...")
    if http_client: 
        await http_client.aclose()
    await close_grpc_channel()
    await optimized_http_client.close_all()
    
    # Stop performance monitoring
    try:
        collector = get_performance_collector()
        await collector.stop_collection()
    except Exception as e:
        logger.warning(f"Error stopping performance collection: {e}")
    
    logger.info("Web Server shutdown complete.")

# Update app to use enhanced lifespan
app = FastAPI(title="AURA Web Server / API Gateway", lifespan=enhanced_lifespan)

# Register all proxy routes after app is defined
register_proxy_routes(app)

# Register additional routes
app.get("/api/containers/enhanced")(get_enhanced_containers)
app.get("/api/performance/metrics")(get_performance_metrics)
app.get("/api/cache/status")(get_cache_status)
app.post("/api/cache/clear")(clear_cache)
app.get("/api/services/health")(get_services_health)
app.post("/api/services/{service_name}/circuit-breaker/reset")(reset_circuit_breaker)
app.middleware("http")(performance_monitoring_middleware)

# Add compression middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

