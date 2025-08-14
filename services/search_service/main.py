# services/search_service/main.py

import os
import sys
import time
import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from typing import List, Dict, Any, Optional
import logging
from cachetools import TTLCache
import asyncio
from concurrent import futures
import grpc

# Add protos to path
# In Docker container, protos are mounted at /app/protos
protos_paths = [
    '/app/protos',  # Docker container path
    os.path.join(os.path.dirname(__file__), 'protos'),  # Local mounted path
    os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'protos'))  # Development path
]

for protos_path in protos_paths:
    if os.path.exists(protos_path):
        sys.path.append(protos_path)
        break
import search_pb2
import search_pb2_grpc

# --- Configuration ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SERVICE_PORT = int(os.environ.get("SEARCH_SERVICE_PORT", "8091"))
GRPC_PORT = int(os.environ.get("SEARCH_GRPC_PORT", "50055"))
BRAVE_API_KEY = os.environ.get("BRAVE_API_KEY")
BRAVE_API_ENDPOINT = "https://api.search.brave.com/res/v1/web/search"
CACHE_MAX_SIZE = int(os.environ.get("SEARCH_CACHE_MAX_SIZE", "500"))
CACHE_TTL_SECONDS = int(os.environ.get("SEARCH_CACHE_TTL_SECONDS", "3600"))

# --- Core Service Logic (Framework-Agnostic) ---
class SearchService:
    def __init__(self):
        if not BRAVE_API_KEY:
            logger.error("FATAL: BRAVE_API_KEY environment variable not set!")
            raise ValueError("Search service not configured (missing API key).")
        
        self.http_client = httpx.AsyncClient(timeout=15.0)
        self.cache: TTLCache = TTLCache(maxsize=CACHE_MAX_SIZE, ttl=CACHE_TTL_SECONDS)
        self.cache_lock = asyncio.Lock()
        logger.info("Search service business logic initialized")

    async def perform_search(self, query: str, engine: str, count: int = 10) -> List[search_pb2.SearchResult]:
        if engine.lower() != 'brave':
            raise ValueError(f"Search engine '{engine}' is not supported.")

        cache_key = f"{query}_{count}"
        async with self.cache_lock:
            cached_results = self.cache.get(cache_key)
            if cached_results:
                logger.info(f"Cache hit for query: '{query}'")
                return cached_results

        logger.info(f"Cache miss. Performing Brave search for: '{query}'")
        headers = {"X-Subscription-Token": BRAVE_API_KEY, "Accept": "application/json"}
        params = {"q": query, "count": count}
        
        try:
            response = await self.http_client.get(BRAVE_API_ENDPOINT, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()
            
            results = []
            items = data.get("web", {}).get("results", [])
            for item in items:
                results.append(search_pb2.SearchResult(
                    title=item.get("title", "N/A"),
                    url=item.get("url", "#"),
                    snippet=item.get("description", "N/A"),
                ))
            
            async with self.cache_lock:
                self.cache[cache_key] = results
            return results

        except httpx.RequestError as e:
            logger.error(f"Search API request failed: {e}")
            raise ConnectionError(f"Search API request failed: {e}")
        except httpx.HTTPStatusError as e:
            logger.error(f"Search API error: {e.response.status_code} - {e.response.text}")
            raise ValueError(f"Search API error: {e.response.status_code}")

    async def close(self):
        await self.http_client.aclose()
        logger.info("HTTP client closed.")

# --- gRPC Servicer ---
class SearchServiceServicer(search_pb2_grpc.SearchServiceServicer):
    def __init__(self, service: SearchService):
        self.service = service

    async def Search(self, request: search_pb2.SearchRequest, context: grpc.aio.ServicerContext):
        try:
            results = await self.service.perform_search(request.query, request.engine)
            return search_pb2.SearchResponse(results=results)
        except (ValueError, ConnectionError) as e:
            logger.error(f"[gRPC] Search failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return search_pb2.SearchResponse()

# --- FastAPI App and Endpoints ---
app = FastAPI(title="AURA Search Service")

@app.on_event("startup")
async def startup_event():
    logger.info("Starting up Search service...")
    try:
        service = SearchService()
        app.state.service = service
        
        server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
        search_pb2_grpc.add_SearchServiceServicer_to_server(SearchServiceServicer(service), server)
        server.add_insecure_port(f'[::]:{GRPC_PORT}')
        await server.start()
        logger.info(f"Search gRPC server started on port {GRPC_PORT}")
        app.state.grpc_server = server
    except ValueError as e:
        logger.critical(f"Failed to start Search Service: {e}")
        # In a real app, you might want to exit or prevent startup
        app.state.service = None
        app.state.grpc_server = None

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down Search service...")
    if hasattr(app.state, 'grpc_server') and app.state.grpc_server:
        await app.state.grpc_server.stop(0)
        logger.info("Search gRPC server stopped.")
    if hasattr(app.state, 'service') and app.state.service:
        await app.state.service.close()

@app.get("/search", response_model=List[Dict[str, str]])
async def http_search(
    request: Request,
    q: str = Query(..., min_length=1),
    engine: str = Query("brave"),
    count: int = Query(10, ge=1, le=20)
):
    service: Optional[SearchService] = request.app.state.service
    if not service:
        raise HTTPException(status_code=503, detail="Search service is not available.")
    try:
        results_proto = await service.perform_search(q, engine, count)
        return [{ "title": r.title, "url": r.url, "snippet": r.snippet } for r in results_proto]
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ConnectionError as e:
        raise HTTPException(status_code=503, detail=str(e))

@app.get("/health")
async def health_check(request: Request):
    """Enhanced health check endpoint with detailed status information."""
    start_time = time.time()
    
    try:
        service: Optional[SearchService] = request.app.state.service
        
        if not service:
            return {
                "status": "unhealthy",
                "service": "search_service",
                "error": "Service not initialized due to missing API key",
                "timestamp": time.time(),
                "version": "1.0.0"
            }
        
        # Check Brave API connectivity
        brave_status = "healthy"
        brave_error = None
        try:
            # Test Brave API with a simple query (this might use quota, so be careful)
            # For now, just check if we have the API key
            if not service.api_key:
                brave_status = "unhealthy"
                brave_error = "API key not configured"
        except Exception as e:
            brave_status = "unhealthy"
            brave_error = str(e)
        
        # Determine overall status
        overall_status = brave_status
        
        response_time = time.time() - start_time
        
        return {
            "status": overall_status,
            "service": "search_service",
            "timestamp": time.time(),
            "response_time": response_time,
            "components": {
                "brave_api": {
                    "status": brave_status,
                    "api_key_configured": bool(service.api_key),
                    "error": brave_error
                },
                "cache": {
                    "status": "healthy",
                    "size": len(service.cache),
                    "ttl_seconds": service.cache_ttl
                }
            },
            "metrics": {
                "uptime": time.time() - app.state.start_time if hasattr(app.state, 'start_time') else 0,
                "total_requests": getattr(app.state, 'request_count', 0),
                "cache_hits": getattr(service, 'cache_hits', 0),
                "cache_misses": getattr(service, 'cache_misses', 0),
                "memory_usage": _get_memory_usage(),
                "cpu_usage": _get_cpu_usage()
            },
            "version": "1.0.0"
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "search_service",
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


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
