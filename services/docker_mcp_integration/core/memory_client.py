"""Memory service client for Docker MCP Integration."""

import grpc
import asyncio
import structlog
from typing import Dict, Any, Optional, List

import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'protos')))
import memory_pb2
import memory_pb2_grpc

from ..config import Settings

logger = structlog.get_logger(__name__)


class MemoryClient:
    """gRPC client for the AURA Memory Service."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.memory_service_address = settings.aura_memory_service_address  # e.g., memory_service:50052
        self._channel: Optional[grpc.aio.Channel] = None
        self._stub: Optional[memory_pb2_grpc.MemoryServiceStub] = None

    async def _get_stub(self) -> memory_pb2_grpc.MemoryServiceStub:
        """Returns an initialized gRPC stub."""
        if self._stub is None:
            self._channel = grpc.aio.insecure_channel(self.memory_service_address)
            self._stub = memory_pb2_grpc.MemoryServiceStub(self._channel)
            logger.info("MemoryClient: gRPC channel and stub initialized", address=self.memory_service_address)
        return self._stub

    async def store_memory(self, memory_id: str, content: str, metadata: Optional[Dict[str, str]] = None, 
                          collection_name: str = "docker_containers") -> bool:
        """Store a memory in the vector database."""
        stub = await self._get_stub()
        try:
            memory = memory_pb2.Memory(
                id=memory_id,
                content=content,
                metadata=metadata or {}
            )
            request = memory_pb2.StoreMemoryRequest(memory=memory)
            
            # Add collection name to metadata
            metadata_list = [('collection-name', collection_name)]
            response = await stub.StoreMemory(request, metadata=metadata_list)
            
            logger.info("MemoryClient: StoreMemory response", 
                       memory_id=memory_id, collection=collection_name, success=response.success)
            return response.success
        except grpc.aio.AioRpcError as e:
            logger.error("MemoryClient: StoreMemory failed", 
                        memory_id=memory_id, error=str(e), exc_info=True)
            return False
        except Exception as e:
            logger.error("MemoryClient: Unexpected error in StoreMemory", 
                        memory_id=memory_id, error=str(e), exc_info=True)
            return False

    async def retrieve_memories(self, query: str, top_k: int = 5, 
                               collection_name: str = "docker_containers") -> List[memory_pb2.Memory]:
        """Retrieve memories from the vector database."""
        stub = await self._get_stub()
        try:
            request = memory_pb2.RetrieveMemoryRequest(query=query, top_k=top_k)
            
            # Add collection name to metadata
            metadata_list = [('collection-name', collection_name)]
            response = await stub.RetrieveMemory(request, metadata=metadata_list)
            
            logger.info("MemoryClient: RetrieveMemory response", 
                       query=query, collection=collection_name, results_count=len(response.memories))
            return list(response.memories)
        except grpc.aio.AioRpcError as e:
            logger.error("MemoryClient: RetrieveMemory failed", 
                        query=query, error=str(e), exc_info=True)
            return []
        except Exception as e:
            logger.error("MemoryClient: Unexpected error in RetrieveMemory", 
                        query=query, error=str(e), exc_info=True)
            return []

    async def close(self):
        """Close the gRPC channel."""
        if self._channel:
            await self._channel.close()
            self._channel = None
            self._stub = None
            logger.info("MemoryClient: gRPC channel closed.")