import grpc
import asyncio
import structlog
from typing import Dict, Any, Optional, List

import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'protos')))
import knowledge_pb2
import knowledge_pb2_grpc

from ..config import Settings

logger = structlog.get_logger(__name__)

class KnowledgeClient:
    """gRPC client for the AURA Knowledge Service."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.knowledge_service_address = settings.aura_knowledge_service_address # e.g., knowledge_service:8092
        self._channel: Optional[grpc.aio.Channel] = None
        self._stub: Optional[knowledge_pb2_grpc.KnowledgeServiceStub] = None

    async def _get_stub(self) -> knowledge_pb2_grpc.KnowledgeServiceStub:
        """Returns an initialized gRPC stub."""
        if self._stub is None:
            self._channel = grpc.aio.insecure_channel(self.knowledge_service_address)
            self._stub = knowledge_pb2_grpc.KnowledgeServiceStub(self._channel)
            logger.info("KnowledgeClient: gRPC channel and stub initialized", address=self.knowledge_service_address)
        return self._stub

    async def add_document(self, doc_id: str, content: str, metadata: Optional[Dict[str, str]] = None) -> bool:
        """Adds a document to the knowledge base."""
        stub = await self._get_stub()
        try:
            document = knowledge_pb2.Document(
                id=doc_id,
                content=content,
                metadata=metadata or {}
            )
            request = knowledge_pb2.AddDocumentRequest(document=document)
            response = await stub.AddDocument(request)
            logger.info("KnowledgeClient: AddDocument response", doc_id=doc_id, success=response.success)
            return response.success
        except grpc.aio.AioRpcError as e:
            logger.error("KnowledgeClient: AddDocument failed", doc_id=doc_id, error=str(e), exc_info=True)
            return False
        except Exception as e:
            logger.error("KnowledgeClient: Unexpected error in AddDocument", doc_id=doc_id, error=str(e), exc_info=True)
            return False

    async def search_knowledge(self, query: str, top_k: int = 5) -> List[knowledge_pb2.SearchResult]:
        """Searches the knowledge base."""
        stub = await self._get_stub()
        try:
            request = knowledge_pb2.SearchRequest(query=query, top_k=top_k)
            response = await stub.Search(request)
            logger.info("KnowledgeClient: Search response", query=query, results_count=len(response.results))
            return list(response.results)
        except grpc.aio.AioRpcError as e:
            logger.error("KnowledgeClient: Search failed", query=query, error=str(e), exc_info=True)
            return []
        except Exception as e:
            logger.error("KnowledgeClient: Unexpected error in Search", query=query, error=str(e), exc_info=True)
            return []

    async def close(self):
        """Closes the gRPC channel."""
        if self._channel:
            await self._channel.close()
            self._channel = None
            self._stub = None
            logger.info("KnowledgeClient: gRPC channel closed.")
