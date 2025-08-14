# FastAPI wrapper service for vLLM backend
import os
import sys
import json



import time
import asyncio
import logging
from typing import Dict, List, Optional, Union, Any
import grpc
from concurrent import futures

import httpx
import uvicorn
from fastapi import FastAPI, Request, Response, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel



# Import core modules
from core.llm_engine import Message, ChatCompletionRequest, process_llm_response
from core.model_config import model_config
from core.backend_manager import backend_manager

# Import gRPC modules
import llm_pb2
import llm_pb2_grpc

# Configure logging
logging.basicConfig(
    level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO")),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("llm_service")

# Suppress verbose logs from other libraries
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("vllm").setLevel(logging.WARNING)

# Environment variables and configuration
SERVICE_PORT = int(os.environ.get("LLM_SERVICE_PORT", "8080"))  # Port this wrapper service listens on
GRPC_PORT = int(os.environ.get("LLM_GRPC_PORT", "50051"))

# Define Pydantic model for enhanced health response
class HealthResponse(BaseModel):
    status: str
    service: str = "llm_service"
    backend_type: str
    models: List[str]
    version: str = "1.0.0"
    timestamp: float
    response_time: Optional[float] = None
    backend: Optional[Dict[str, Any]] = None
    dependencies: Optional[Dict[str, Dict[str, Any]]] = None
    metrics: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

# Create FastAPI app
app = FastAPI(title="AURA LLM Service")

@app.on_event("startup")
async def startup_event():
    """Initialize service state on startup."""
    app.state.start_time = time.time()
    app.state.request_count = 0

# gRPC Servicer
class LLMServiceServicer(llm_pb2_grpc.LLMServiceServicer):
    async def ChatCompletion(self, request: llm_pb2.ChatCompletionRequest, context):
        if not backend_manager.backend_ready.is_set():
            context.set_code(grpc.StatusCode.UNAVAILABLE)
            context.set_details("Backend server not ready")
            return llm_pb2.ChatCompletionResponse()

        try:
            # Convert gRPC request to a dictionary to be sent as JSON
            request_dict = {
                "messages": [{"role": msg.role, "content": msg.content} for msg in request.messages],
                "model": request.model,
                "temperature": request.temperature,
                "max_tokens": request.max_tokens,
                "stream": request.stream
            }

            # Forward the request to the backend server
            response = await backend_manager.client.post(
                "/chat/completions",
                json=request_dict
            )
            response.raise_for_status()
            
            response_data = response.json()

            # Convert the JSON response back to a gRPC response
            choices = []
            for choice_data in response_data.get("choices", []):
                message_data = choice_data.get("message", {})
                choice = llm_pb2.ChatCompletionResponse.Choice(
                    index=choice_data.get("index"),
                    message=llm_pb2.Message(
                        role=message_data.get("role"),
                        content=message_data.get("content")
                    ),
                    finish_reason=choice_data.get("finish_reason")
                )
                choices.append(choice)

            return llm_pb2.ChatCompletionResponse(
                id=response_data.get("id"),
                object=response_data.get("object"),
                created=response_data.get("created"),
                model=response_data.get("model"),
                choices=choices
            )

        except Exception as e:
            logger.error(f"Error in ChatCompletion gRPC call: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return llm_pb2.ChatCompletionResponse()

    async def ChatCompletionStream(self, request: llm_pb2.ChatCompletionRequest, context):
        if not backend_manager.backend_ready.is_set():
            context.set_code(grpc.StatusCode.UNAVAILABLE)
            context.set_details("Backend server not ready")
            yield llm_pb2.ChatCompletionResponse()
            return

        try:
            request_dict = {
                "messages": [{"role": msg.role, "content": msg.content} for msg in request.messages],
                "model": request.model,
                "temperature": request.temperature,
                "max_tokens": request.max_tokens,
                "stream": True  # Force stream to be true for this method
            }

            async with backend_manager.client.stream(
                "POST",
                "/chat/completions",
                json=request_dict,
                timeout=None
            ) as response:
                async for chunk in response.aiter_bytes():
                    if chunk.strip():
                        chunk_str = chunk.decode('utf-8')
                        if chunk_str.startswith('data: '):
                            json_str = chunk_str[6:]
                            if json_str.strip() == '[DONE]':
                                break
                            response_data = json.loads(json_str)
                            
                            choices = []
                            for choice_data in response_data.get("choices", []):
                                delta_data = choice_data.get("delta", {})
                                choice = llm_pb2.ChatCompletionResponse.Choice(
                                    index=choice_data.get("index"),
                                    message=llm_pb2.Message(
                                        role=delta_data.get("role"),
                                        content=delta_data.get("content")
                                    ),
                                    finish_reason=choice_data.get("finish_reason")
                                )
                                choices.append(choice)

                            yield llm_pb2.ChatCompletionResponse(
                                id=response_data.get("id"),
                                object=response_data.get("object"),
                                created=response_data.get("created"),
                                model=response_data.get("model"),
                                choices=choices
                            )

        except Exception as e:
            logger.error(f"Error in ChatCompletionStream gRPC call: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))


# Backend server management
# FastAPI startup and shutdown events
@app.on_event("startup")
async def startup_event():
    """Start the backend server when the FastAPI app starts."""
    logger.info("Starting LLM Service...")
    
    # Start the backend server in the background
    asyncio.create_task(backend_manager.start_backend_server())
    
    # Start the gRPC server
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
    llm_pb2_grpc.add_LLMServiceServicer_to_server(LLMServiceServicer(), server)
    server.add_insecure_port(f'[::]:{GRPC_PORT}')
    await server.start()
    app.state.grpc_server = server


@app.on_event("shutdown")
async def shutdown_event():
    """Terminate the backend server when the FastAPI app shuts down."""
    await backend_manager.shutdown()
    
    # Stop the gRPC server
    if hasattr(app.state, 'grpc_server'):
        await app.state.grpc_server.stop(0)


# API endpoints
@app.get("/health")
async def health_check():
    """Enhanced health check endpoint with detailed status information."""
    start_time = time.time()
    
    try:
        # Check if backend is available
        backend_status = await backend_manager.get_backend_status()
        backend_available = backend_status.get("available", False)
        
        # Check service dependencies
        dependencies = {
            "memory_service": await _check_service_dependency("memory", MEMORY_SERVICE_ADDR),
            "search_service": await _check_service_dependency("search", SEARCH_SERVICE_ADDR),
            "knowledge_service": await _check_service_dependency("knowledge", KNOWLEDGE_SERVICE_ADDR)
        }
        
        # Determine overall status
        all_deps_healthy = all(dep["status"] == "healthy" for dep in dependencies.values())
        
        if backend_available and all_deps_healthy:
            overall_status = "healthy"
        elif backend_available:
            overall_status = "degraded"
        else:
            overall_status = "unhealthy"
        
        response_time = time.time() - start_time
        
        return HealthResponse(
            status=overall_status,
            backend_type=backend_manager.backend_type,
            models=model_config.get_available_models(),
            timestamp=time.time(),
            response_time=response_time,
            backend=backend_status,
            dependencies=dependencies,
            metrics={
                "uptime": time.time() - app.state.start_time if hasattr(app.state, 'start_time') else 0,
                "total_requests": getattr(app.state, 'request_count', 0),
                "memory_usage": _get_memory_usage(),
                "cpu_usage": _get_cpu_usage()
            }
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return HealthResponse(
            status="unhealthy",
            backend_type=getattr(backend_manager, 'backend_type', 'unknown'),
            models=[],
            timestamp=time.time(),
            error=str(e)
        )

@app.post("/v1/chat/completions")
async def chat_completions(request: ChatCompletionRequest):
    """Proxy chat completions to the backend server."""
    if not backend_manager.backend_ready.is_set():
        raise HTTPException(status_code=503, detail="Backend server not ready")
    
    try:
        # Forward the request to the backend server
        response = await backend_manager.client.post(
            "/chat/completions",
            json=request.dict(exclude_none=True)
        )
        
        # Return the response from the backend server
        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=dict(response.headers)
        )
    except Exception as e:
        logger.error(f"Error in chat completions: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/v1/models")
async def list_models():
    """List available models."""
    if not backend_manager.backend_ready.is_set():
        raise HTTPException(status_code=503, detail="Backend server not ready")
    
    try:
        # Get models from the backend server
        response = await backend_manager.client.get("/models")
        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=dict(response.headers)
        )
    except Exception as e:
        logger.error(f"Error listing models: {e}")
        # Fallback to returning configured models if backend request fails
        available_models = model_config.get_available_models()
        return JSONResponse(content={
            "object": "list",
            "data": [
                {"id": model, "object": "model"} for model in available_models
            ]
        })

async def _check_service_dependency(service_name: str, address: str) -> dict:
    """Check the health of a service dependency."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"http://{address}/health")
            if response.status_code == 200:
                return {"status": "healthy", "response_time": response.elapsed.total_seconds()}
            else:
                return {"status": "unhealthy", "error": f"HTTP {response.status_code}"}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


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


# Main entry point
if __name__ == "__main__":
    # This part is for running with uvicorn, which will handle the startup and shutdown events.
    uvicorn.run("main:app", host="0.0.0.0", port=SERVICE_PORT, log_level="info")
