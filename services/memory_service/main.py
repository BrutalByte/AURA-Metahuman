import os
import logging
from typing import List, Optional, Dict, Any

from pymilvus import connections, Collection, FieldSchema, CollectionSchema, DataType, utility
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer
import numpy as np

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="AURA Memory Service")

class MemoryItem(BaseModel):
    text: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    id: Optional[str] = None

class QueryRequest(BaseModel):
    query: str
    n_results: int = 5
    collection_name: str
    filter_metadata: Optional[Dict[str, Any]] = None

class BatchMemoryItems(BaseModel):
    items: List[MemoryItem]
    collection_name: str

class MemoryService:
    def __init__(self):
        # Initialize Milvus connection
        connections.connect(
            alias="default",
            host="localhost",
            port="19530"
        )
        
        # Initialize sentence transformer for embeddings
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        
        # Define schema for collections
        self.dim = 384  # dimension for all-MiniLM-L6-v2 embeddings
        self.default_schema = [
            FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=100),
            FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=65535),
            FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=self.dim)
        ]
        
        # Track collections
        self.collections = {}
        
        logger.info("Memory service initialized")
    
    def get_or_create_collection(self, name: str) -> Collection:
        """Get existing collection or create new one"""
        if name not in self.collections:
            if not utility.has_collection(name):
                schema = CollectionSchema(fields=self.default_schema, description=f"Memory collection {name}")
                collection = Collection(name=name, schema=schema)
                collection.create_index(
                    field_name="embedding",
                    index_params={"index_type": "IVF_FLAT", "metric_type": "L2", "params": {"nlist": 1024}}
                )
            else:
                collection = Collection(name=name)
                collection.load()
            self.collections[name] = collection
        return self.collections[name]
    
    async def add_items(self, items: List[MemoryItem], collection_name: str):
        """Add items to specified collection"""
        collection = self.get_or_create_collection(collection_name)
        
        # Prepare items for Milvus
        texts = [item.text for item in items]
        ids = [item.id or f"{collection_name}_{i}" for i, item in enumerate(items)]
        embeddings = self.embedding_model.encode(texts)
        
        # Insert into collection
        collection.insert([
            ids,
            texts,
            embeddings.tolist()
        ])
        
        return {"message": f"Added {len(items)} items to collection {collection_name}"}
    
    async def query_similar(self, request: QueryRequest):
        """Query collection for similar items"""
        collection = self.get_or_create_collection(request.collection_name)
        
        # Generate query embedding
        query_embedding = self.embedding_model.encode([request.query])[0]
        
        # Search in collection
        search_params = {"metric_type": "L2", "params": {"nprobe": 10}}
        results = collection.search(
            data=[query_embedding.tolist()],
            anns_field="embedding",
            param=search_params,
            limit=request.n_results,
            output_fields=["text"]
        )
        
        return {
            "documents": [hit.entity.get('text') for hit in results[0]],
            "distances": [hit.distance for hit in results[0]],
            "ids": [hit.id for hit in results[0]],
            "metadatas": [{} for _ in results[0]]  # Milvus doesn't support metadata in the same way
        }
    
    async def delete_collection(self, collection_name: str):
        """Delete entire collection"""
        try:
            if utility.has_collection(collection_name):
                utility.drop_collection(collection_name)
                if collection_name in self.collections:
                    del self.collections[collection_name]
                return {"message": f"Deleted collection {collection_name}"}
            else:
                raise HTTPException(status_code=404, detail=f"Collection {collection_name} not found")
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

# Initialize service
service = MemoryService()

@app.post("/add_items")
async def add_items(batch: BatchMemoryItems):
    return await service.add_items(batch.items, batch.collection_name)

@app.post("/query")
async def query_similar(request: QueryRequest):
    return await service.query_similar(request)

@app.delete("/collections/{collection_name}")
async def delete_collection(collection_name: str):
    return await service.delete_collection(collection_name)

@app.get("/collections")
async def list_collections():
    return {"collections": list(service.collections.keys())}

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)