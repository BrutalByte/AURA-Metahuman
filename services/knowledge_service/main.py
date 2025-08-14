# services/knowledge_service/main.py

import os
import sys
import logging
import asyncio
import time
from typing import List, Dict, Any, Optional
from concurrent import futures

import grpc
from fastapi import FastAPI, HTTPException, Request
from neo4j import GraphDatabase, Driver, exceptions as neo4j_exceptions
from pydantic import BaseModel, Field
import networkx as nx
from pyvis.network import Network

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
# Import protobuf modules
import knowledge_pb2
import knowledge_pb2_grpc
from google.protobuf.struct_pb2 import Struct
import knowledge_pb2
import knowledge_pb2_grpc
from google.protobuf.struct_pb2 import Struct

# --- Configuration ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Service configuration
SERVICE_PORT = config.ports.KNOWLEDGE_SERVICE
GRPC_PORT = config.ports.KNOWLEDGE_GRPC
NEO4J_URI = os.getenv('NEO4J_URI', 'bolt://localhost:7687')
NEO4J_USER = os.getenv('NEO4J_USER', 'neo4j')
NEO4J_PASSWORD = os.getenv('NEO4J_PASSWORD', 'password')

# Initialize error handler
error_handler = ErrorHandler("knowledge_service", logger)

# --- Pydantic Models for HTTP API ---
class Node(BaseModel):
    labels: List[str]
    properties: Dict[str, Any]
    id: Optional[str] = None

class Relationship(BaseModel):
    start_node_id: int
    end_node_id: int
    type: str
    properties: Dict[str, Any] = Field(default_factory=dict)

class Query(BaseModel):
    cypher: str
    params: Dict[str, Any] = Field(default_factory=dict)

# --- Core Service Logic (Framework-Agnostic) ---
class KnowledgeService:
    def __init__(self, driver: Driver):
        if not NEO4J_PASSWORD:
            raise ValueError("NEO4J_PASSWORD environment variable must be set")
        self.driver = driver
        logger.info("Knowledge service business logic initialized")

    async def add_document(self, doc: knowledge_pb2.Document) -> str:
        logger.info(f"Adding document with id: {doc.id}")
        # Convert protobuf Struct to Python dict
        metadata = dict(doc.metadata.items())
        
        query = (
            "CREATE (d:Document {id: $id, content: $content}) "
            "SET d += $metadata "
            "RETURN d.id AS id"
        )
        params = {
            "id": doc.id,
            "content": doc.content,
            "metadata": metadata
        }
        try:
            with self.driver.session() as session:
                result = session.run(query, params)
                record = result.single()
                if not record:
                    raise ValueError("Node creation failed, no record returned.")
                return record["id"]
        except neo4j_exceptions.Neo4jError as e:
            logger.error(f"Neo4j error while adding document: {e}")
            raise ValueError(f"Failed to add document to Neo4j: {e.message}")

    async def search_documents(self, query: str, top_k: int) -> List[knowledge_pb2.SearchResult]:
        logger.info(f"Searching for '{query}' with top_k={top_k}")
        # Basic keyword search. For semantic search, a vector index would be needed.
        cypher_query = (
            "MATCH (d:Document) "
            "WHERE d.content CONTAINS $query OR d.id CONTAINS $query "
            "RETURN d, 1.0 AS score " # Placeholder score
            "LIMIT $top_k"
        )
        params = {"query": query, "top_k": top_k}
        
        try:
            with self.driver.session() as session:
                result = session.run(cypher_query, params)
                search_results = []
                for record in result:
                    node = record["d"]
                    score = record["score"]
                    
                    # Convert node properties to protobuf Document
                    doc_proto = knowledge_pb2.Document(
                        id=node.get("id"),
                        content=node.get("content")
                    )
                    # Add metadata back to the protobuf Struct
                    metadata_struct = Struct()
                    metadata_struct.update({k: v for k, v in node.items() if k not in ['id', 'content']})
                    doc_proto.metadata.CopyFrom(metadata_struct)

                    search_results.append(knowledge_pb2.SearchResult(document=doc_proto, score=score))
                return search_results
        except neo4j_exceptions.Neo4jError as e:
            logger.error(f"Neo4j error during search: {e}")
            raise ValueError(f"Search failed in Neo4j: {e.message}")

# --- gRPC Servicer ---
class KnowledgeServiceServicer(knowledge_pb2_grpc.KnowledgeServiceServicer):
    def __init__(self, service: KnowledgeService):
        self.service = service

    async def AddDocument(self, request: knowledge_pb2.AddDocumentRequest, context: grpc.aio.ServicerContext):
        try:
            doc_id = await self.service.add_document(request.document)
            return knowledge_pb2.AddDocumentResponse(id=doc_id, success=True)
        except ValueError as e:
            logger.error(f"[gRPC] AddDocument failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return knowledge_pb2.AddDocumentResponse(id="", success=False)

    async def Search(self, request: knowledge_pb2.SearchRequest, context: grpc.aio.ServicerContext):
        try:
            results = await self.service.search_documents(request.query, request.top_k)
            return knowledge_pb2.SearchResponse(results=results)
        except ValueError as e:
            logger.error(f"[gRPC] Search failed: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return knowledge_pb2.SearchResponse()

# --- FastAPI App and Endpoints ---
app = FastAPI(title="AURA Knowledge Service")

@app.on_event("startup")
async def startup_event():
    logger.info("Starting up Knowledge service...")
    # Init Neo4j Driver
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    app.state.neo4j_driver = driver
    # Init core service
    service = KnowledgeService(driver)
    app.state.service = service
    # Start gRPC server
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
    knowledge_pb2_grpc.add_KnowledgeServiceServicer_to_server(KnowledgeServiceServicer(service), server)
    server.add_insecure_port(f'[::]:{GRPC_PORT}')
    await server.start()
    logger.info(f"Knowledge gRPC server started on port {GRPC_PORT}")
    app.state.grpc_server = server

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down Knowledge service...")
    if hasattr(app.state, 'grpc_server'):
        await app.state.grpc_server.stop(0)
        logger.info("Knowledge gRPC server stopped.")
    if hasattr(app.state, 'neo4j_driver'):
        app.state.neo4j_driver.close()
        logger.info("Neo4j driver closed.")

@app.post("/documents", status_code=201)
async def http_add_document(doc: knowledge_pb2.Document, request: Request):
    service: KnowledgeService = request.app.state.service
    try:
        doc_id = await service.add_document(doc)
        return {"id": doc_id, "success": True}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/search", response_model=List[knowledge_pb2.SearchResult])
async def http_search(request: Request, q: str, k: int = 10):
    service: KnowledgeService = request.app.state.service
    try:
        return await service.search_documents(q, k)
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    """Enhanced health check endpoint with detailed status information."""
    start_time = time.time()
    
    try:
        # Check Neo4j connection
        neo4j_status = "healthy"
        neo4j_error = None
        node_count = 0
        relationship_count = 0
        
        try:
            # Test Neo4j connection by running a simple query
            with service.driver.session() as session:
                result = session.run("MATCH (n) RETURN count(n) as node_count")
                node_count = result.single()["node_count"]
                
                result = session.run("MATCH ()-[r]->() RETURN count(r) as rel_count")
                relationship_count = result.single()["rel_count"]
        except Exception as e:
            neo4j_status = "unhealthy"
            neo4j_error = str(e)
        
        # Determine overall status
        overall_status = neo4j_status
        
        response_time = time.time() - start_time
        
        return {
            "status": overall_status,
            "service": "knowledge_service",
            "timestamp": time.time(),
            "response_time": response_time,
            "components": {
                "neo4j": {
                    "status": neo4j_status,
                    "uri": NEO4J_URI,
                    "node_count": node_count,
                    "relationship_count": relationship_count,
                    "error": neo4j_error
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
            "service": "knowledge_service",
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
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
