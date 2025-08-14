# services/memory_service/main.py

import os
import sys
import logging
import asyncio
import time
from typing import List, Dict, Any, Optional
from concurrent import futures
import uuid

import grpc
from pymilvus import connections, Collection, FieldSchema, CollectionSchema, DataType, utility, MilvusException
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer
import numpy as np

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

import memory_pb2
import memory_pb2_grpc
from google.protobuf.struct_pb2 import Struct

# --- Configuration ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("aura.memory_service")

SERVICE_PORT = int(os.environ.get("MEMORY_SERVICE_PORT", "8000"))
GRPC_PORT = int(os.environ.get("MEMORY_GRPC_PORT", "50054"))
MILVUS_HOST = os.getenv("MILVUS_HOST", "localhost")
MILVUS_PORT = int(os.getenv("MILVUS_PORT", "19530"))
EMBEDDING_MODEL = 'all-MiniLM-L6-v2'

# --- Pydantic Models for HTTP API ---
class MemoryIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=65535, description="Text content to store")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Optional metadata")
    id: Optional[str] = Field(None, regex=r'^[a-zA-Z0-9_-]{1,36}$', description="Optional memory ID")
    collection: str = Field(..., regex=r'^[a-zA-Z0-9_-]{1,64}$', description="Collection name")

class QueryIn(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000, description="Search query")
    top_k: int = Field(5, ge=1, le=100, description="Number of results to return")
    collection: str = Field(..., regex=r'^[a-zA-Z0-9_-]{1,64}$', description="Collection name")

# --- Core Service Logic (Framework-Agnostic) ---
class MemoryService:
    def __init__(self):
        self.embedding_model = None
        self.dim = None
        self.collections: Dict[str, Collection] = {}
        self.connection_alias = f"memory_service_{int(time.time())}"
        self._initialized = False
        
    async def initialize(self) -> bool:
        """Initialize the memory service with proper error handling."""
        try:
            # Connect to Milvus with unique alias
            connections.connect(
                alias=self.connection_alias, 
                host=MILVUS_HOST, 
                port=MILVUS_PORT,
                timeout=10  # Add timeout
            )
            logger.info(f"Connected to Milvus at {MILVUS_HOST}:{MILVUS_PORT}")
            
            # Initialize embedding model
            self.embedding_model = SentenceTransformer(EMBEDDING_MODEL)
            self.dim = self.embedding_model.get_sentence_embedding_dimension()
            logger.info(f"Initialized embedding model: {EMBEDDING_MODEL} (dim: {self.dim})")
            
            # Load existing collections
            self._load_existing_collections()
            
            self._initialized = True
            logger.info("Memory service business logic initialized successfully")
            return True
            
        except MilvusException as e:
            logger.error(f"Failed to connect to Milvus: {e}")
            return False
        except Exception as e:
            logger.error(f"Failed to initialize memory service: {e}")
            return False
    
    async def cleanup(self):
        """Cleanup resources."""
        try:
            if self.connection_alias in connections.list_connections():
                connections.disconnect(self.connection_alias)
                logger.info("Milvus connection closed")
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
    
    @property
    def is_initialized(self) -> bool:
        """Check if service is properly initialized."""
        return self._initialized and self.embedding_model is not None

    def _load_existing_collections(self):
        """Load existing collections with proper error handling."""
        try:
            names = utility.list_collections()
            loaded_count = 0
            for name in names:
                try:
                    self.collections[name] = Collection(name)
                    self.collections[name].load()
                    loaded_count += 1
                except MilvusException as e:
                    logger.warning(f"Failed to load collection '{name}': {e}")
                    # Continue loading other collections
            
            logger.info(f"Loaded {loaded_count}/{len(names)} existing Milvus collections")
        except MilvusException as e:
            logger.error(f"Failed to list collections from Milvus: {e}")
            # This is not fatal - service can still create new collections

    def _get_or_create_collection(self, name: str) -> Collection:
        """Synchronous version for backward compatibility."""
        if name in self.collections:
            return self.collections[name]
        
        fields = [
            FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=36),
            FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=65535),
            FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=self.dim)
        ]
        schema = CollectionSchema(fields=fields, description=f"Memory collection: {name}")
        collection = Collection(name=name, schema=schema)
        
        index_params = {"index_type": "IVF_FLAT", "metric_type": "L2", "params": {"nlist": 1024}}
        collection.create_index(field_name="embedding", index_params=index_params)
        collection.load()
        self.collections[name] = collection
        logger.info(f"Created and loaded new collection: {name}")
        return collection
    
    async def _get_or_create_collection_async(self, name: str) -> Collection:
        """Async version that runs collection creation in thread pool."""
        if name in self.collections:
            return self.collections[name]
        
        # Run collection creation in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        collection = await loop.run_in_executor(
            None, self._get_or_create_collection, name
        )
        return collection

    async def store_memory(self, memory: memory_pb2.Memory, collection_name: str) -> str:
        if not self.is_initialized:
            raise ValueError("Memory service not initialized")
            
        collection = await self._get_or_create_collection_async(collection_name)
        
        text = memory.content
        mem_id = memory.id or str(uuid.uuid4())
        
        # Run embedding generation in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        embedding = await loop.run_in_executor(
            None, lambda: self.embedding_model.encode([text])[0]
        )
        
        try:
            # Run Milvus operations in thread pool
            await loop.run_in_executor(
                None, 
                lambda: collection.insert([[mem_id], [text], [embedding.tolist()]])
            )
            await loop.run_in_executor(None, collection.flush)
            
            logger.info(f"Stored memory {mem_id} in collection '{collection_name}'")
            return mem_id
        except MilvusException as e:
            logger.error(f"Failed to store memory in Milvus: {e}")
            raise ValueError(f"Milvus store error: {e}")

    async def retrieve_memories(self, query: str, top_k: int, collection_name: str) -> List[memory_pb2.Memory]:
        if not self.is_initialized:
            raise ValueError("Memory service not initialized")
            
        if collection_name not in self.collections:
            raise ValueError(f"Collection '{collection_name}' does not exist.")
        collection = self.collections[collection_name]
        
        # Run embedding generation in thread pool
        loop = asyncio.get_event_loop()
        query_embedding = await loop.run_in_executor(
            None, lambda: self.embedding_model.encode([query])[0]
        )
        
        search_params = {"metric_type": "L2", "params": {"nprobe": 10}}
        try:
            # Run search in thread pool
            results = await loop.run_in_executor(
                None,
                lambda: collection.search(
                    data=[query_embedding.tolist()],
                    anns_field="embedding",
                    param=search_params,
                    limit=top_k,
                    output_fields=["id", "text"]
                )
            )
            
            memories = []
            for hit in results[0]:
                mem = memory_pb2.Memory(
                    id=hit.entity.get('id'),
                    content=hit.entity.get('text')
                )
                memories.append(mem)
            return memories
        except MilvusException as e:
            logger.error(f"Failed to retrieve memories from Milvus: {e}")
            raise ValueError(f"Milvus retrieve error: {e}")

# --- gRPC Servicer ---
class MemoryServiceServicer(memory_pb2_grpc.MemoryServiceServicer):
    def __init__(self, service: MemoryService):
        self.service = service

    async def StoreMemory(self, request: memory_pb2.StoreMemoryRequest, context: grpc.aio.ServicerContext):
        try:
            # Assuming collection name is passed in metadata for now
            collection_name = "default_memory" # Fallback
            for key, value in context.invocation_metadata():
                if key == 'collection-name':
                    collection_name = value
                    break

            mem_id = await self.service.store_memory(request.memory, collection_name)
            return memory_pb2.StoreMemoryResponse(id=mem_id, success=True)
        except ValueError as e:
            logger.error(f"[gRPC] StoreMemory failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return memory_pb2.StoreMemoryResponse(id="", success=False)

    async def RetrieveMemory(self, request: memory_pb2.RetrieveMemoryRequest, context: grpc.aio.ServicerContext):
        try:
            collection_name = "default_memory" # Fallback
            for key, value in context.invocation_metadata():
                if key == 'collection-name':
                    collection_name = value
                    break

            memories = await self.service.retrieve_memories(request.query, request.top_k, collection_name)
            return memory_pb2.RetrieveMemoryResponse(memories=memories)
        except ValueError as e:
            logger.error(f"[gRPC] RetrieveMemory failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return memory_pb2.RetrieveMemoryResponse()

# --- FastAPI App and Endpoints ---
app = FastAPI(title="AURA Memory Service")

@app.on_event("startup")
async def startup_event():
    """Initialize service state and start gRPC server on startup."""
    logger.info("Starting up Memory service...")
    app.state.start_time = time.time()
    app.state.request_count = 0
    app.state.service_ready = False
    
    try:
        service = MemoryService()
        app.state.service = service
        app.state.service_ready = True
        
        # Start gRPC server
        server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
        memory_pb2_grpc.add_MemoryServiceServicer_to_server(MemoryServiceServicer(service), server)
        server.add_insecure_port(f'[::]:{GRPC_PORT}')
        await server.start()
        logger.info(f"Memory gRPC server started on port {GRPC_PORT}")
        app.state.grpc_server = server
        
        logger.info("Memory service startup completed successfully")
            
    except Exception as e:
        logger.error(f"Failed to start Memory service: {e}")
        app.state.service = None
        app.state.service_ready = False
        # Don't raise - let the service start in degraded mode

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down Memory service...")
    if hasattr(app.state, 'grpc_server') and app.state.grpc_server:
        await app.state.grpc_server.stop(0)
        logger.info("Memory gRPC server stopped.")
    
    if hasattr(app.state, 'service') and app.state.service:
        await app.state.service.cleanup()
    
    logger.info("Memory service shutdown completed.")

@app.post("/store", status_code=201)
async def http_store_memory(item: MemoryIn, request: Request):
    if not getattr(request.app.state, 'service_ready', False):
        raise HTTPException(status_code=503, detail="Memory service not ready")
    
    service: MemoryService = request.app.state.service
    if not service:
        raise HTTPException(status_code=503, detail="Memory service not available")
    
    try:
        mem_proto = memory_pb2.Memory(id=item.id, content=item.text)
        mem_id = await service.store_memory(mem_proto, item.collection)
        
        # Increment request counter
        request.app.state.request_count = getattr(request.app.state, 'request_count', 0) + 1
        
        return {"id": mem_id, "success": True}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Unexpected error in store_memory: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.post("/retrieve", response_model=List[Dict])
async def http_retrieve_memory(query: QueryIn, request: Request):
    if not getattr(request.app.state, 'service_ready', False):
        raise HTTPException(status_code=503, detail="Memory service not ready")
    
    service: MemoryService = request.app.state.service
    if not service:
        raise HTTPException(status_code=503, detail="Memory service not available")
    
    try:
        memories = await service.retrieve_memories(query.query, query.top_k, query.collection)
        
        # Increment request counter
        request.app.state.request_count = getattr(request.app.state, 'request_count', 0) + 1
        
        return [{ "id": mem.id, "content": mem.content } for mem in memories]
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Unexpected error in retrieve_memory: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/health")
async def health_check(request: Request):
    """Enhanced health check endpoint with detailed status information."""
    start_time = time.time()
    
    try:
        # Check Milvus connection
        milvus_status = "healthy"
        milvus_error = None
        try:
            # Test Milvus connection by listing collections
            collections = utility.list_collections()
            milvus_collections = len(collections)
        except Exception as e:
            milvus_status = "unhealthy"
            milvus_error = str(e)
            milvus_collections = 0
        
        # Check embedding model
        embedding_status = "healthy"
        embedding_error = None
        embedding_dimensions = 0
        
        if not getattr(request.app.state, 'service_ready', False):
            embedding_status = "initializing"
        elif hasattr(request.app.state, 'service') and request.app.state.service:
            try:
                service = request.app.state.service
                test_embedding = service.embedding_model.encode("test")
                embedding_dimensions = len(test_embedding)
            except Exception as e:
                embedding_status = "unhealthy"
                embedding_error = str(e)
        else:
            embedding_status = "unhealthy"
            embedding_error = "Service not initialized"
        
        # Determine overall status
        if milvus_status == "healthy" and embedding_status == "healthy":
            overall_status = "healthy"
        elif milvus_status == "unhealthy" and embedding_status == "unhealthy":
            overall_status = "unhealthy"
        else:
            overall_status = "degraded"
        
        response_time = time.time() - start_time
        
        return {
            "status": overall_status,
            "service": "memory_service",
            "timestamp": time.time(),
            "response_time": response_time,
            "components": {
                "milvus": {
                    "status": milvus_status,
                    "collections": milvus_collections,
                    "error": milvus_error
                },
                "embedding_model": {
                    "status": embedding_status,
                    "model_name": EMBEDDING_MODEL,
                    "dimensions": embedding_dimensions,
                    "error": embedding_error
                }
            },
            "metrics": {
                "uptime": time.time() - app.state.start_time if hasattr(app.state, 'start_time') else 0,
                "total_requests": getattr(app.state, 'request_count', 0),
                "memory_usage": _get_memory_usage(),
                "cpu_usage": _get_cpu_usage()
            },
            "version": "1.0.0"
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "memory_service",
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





if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
