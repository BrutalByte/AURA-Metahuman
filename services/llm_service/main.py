# FastAPI wrapper service for vLLM backend
import os
import sys
import json
import time
import asyncio
import logging
from typing import Dict, List, Optional, Union, Any

import httpx
import uvicorn
from fastapi import FastAPI, Request, Response, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

# Import core modules
from core.llm_engine import Message, ChatCompletionRequest, process_llm_response
from core.model_config import model_config
from core.backend_manager import backend_manager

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

# Define Pydantic model for health response
class HealthResponse(BaseModel):
    status: str
    backend_type: str
    models: List[str]
    version: str = "1.0.0"

# Create FastAPI app
app = FastAPI(title="AURA LLM Service")

# Backend server management
# FastAPI startup and shutdown events
@app.on_event("startup")
async def startup_event():
    """Start the backend server when the FastAPI app starts."""
    logger.info("Starting LLM Service...")
    
    # Start the backend server in the background
    asyncio.create_task(backend_manager.start_backend_server())

@app.on_event("shutdown")
async def shutdown_event():
    """Terminate the backend server when the FastAPI app shuts down."""
    await backend_manager.shutdown()

# API endpoints
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        backend_type=backend_manager.backend_type,
        models=model_config.get_available_models()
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

# Main entry point
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=SERVICE_PORT, log_level="info")