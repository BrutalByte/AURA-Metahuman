import os
import logging
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, HTTPException
from neo4j import GraphDatabase, Driver
from pydantic import BaseModel, Field
import networkx as nx
from pyvis.network import Network

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="AURA Knowledge Service")

class Node(BaseModel):
    labels: List[str]
    properties: Dict[str, Any]
    id: Optional[str] = None

class Relationship(BaseModel):
    start_node: str
    end_node: str
    type: str
    properties: Dict[str, Any] = Field(default_factory=dict)

class Query(BaseModel):
    cypher: str
    params: Dict[str, Any] = Field(default_factory=dict)

class SchemaRule(BaseModel):
    node_label: str
    required_properties: List[str]
    property_types: Dict[str, str]
    relationships: List[Dict[str, str]]

class KnowledgeService:
    def __init__(self):
        # Initialize Neo4j connection
        uri = os.getenv('NEO4J_URI', 'bolt://neo4j:7687')
        user = os.getenv('NEO4J_USER', 'neo4j')
        password = os.getenv('NEO4J_PASSWORD')
        
        if not password:
            raise ValueError("NEO4J_PASSWORD environment variable must be set")
        
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.schema_rules = {}
        
        # Initialize schema
        self._init_schema()
        logger.info("Knowledge service initialized")
    
    def _init_schema(self):
        """Initialize basic schema rules"""
        # Example schema rules
        self.add_schema_rule(SchemaRule(
            node_label="Person",
            required_properties=["name", "created_at"],
            property_types={
                "name": "string",
                "created_at": "datetime",
                "age": "integer"
            },
            relationships=[
                {"type": "KNOWS", "target": "Person"},
                {"type": "CREATED", "target": "Content"}
            ]
        ))
    
    def add_schema_rule(self, rule: SchemaRule):
        """Add or update schema rule"""
        self.schema_rules[rule.node_label] = rule
    
    def validate_node(self, node: Node) -> bool:
        """Validate node against schema rules"""
        for label in node.labels:
            if label in self.schema_rules:
                rule = self.schema_rules[label]
                
                # Check required properties
                for prop in rule.required_properties:
                    if prop not in node.properties:
                        raise ValueError(f"Missing required property {prop} for label {label}")
                
                # Validate property types
                for prop, value in node.properties.items():
                    if prop in rule.property_types:
                        expected_type = rule.property_types[prop]
                        if not self._validate_type(value, expected_type):
                            raise ValueError(
                                f"Invalid type for property {prop}. Expected {expected_type}"
                            )
        return True
    
    @staticmethod
    def _validate_type(value: Any, expected_type: str) -> bool:
        """Validate value against expected type"""
        type_map = {
            "string": str,
            "integer": int,
            "float": float,
            "boolean": bool,
            "datetime": str  # Simplified; should use proper datetime validation
        }
        return isinstance(value, type_map.get(expected_type, object))
    
    async def create_node(self, node: Node):
        """Create new node with schema validation"""
        try:
            self.validate_node(node)
            
            with self.driver.session() as session:
                # Create node with labels and properties
                labels = ':'.join(node.labels)
                result = session.run(
                    f"CREATE (n:{labels} $props) RETURN id(n) as id",
                    props=node.properties
                )
                node_id = result.single()["id"]
                
                return {"id": node_id, "message": "Node created successfully"}
                
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    async def create_relationship(self, relationship: Relationship):
        """Create relationship between nodes"""
        try:
            with self.driver.session() as session:
                result = session.run(
                    "MATCH (a), (b) WHERE id(a) = $start_id AND id(b) = $end_id "
                    "CREATE (a)-[r:$type $props]->(b) RETURN type(r) as type",
                    start_id=int(relationship.start_node),
                    end_id=int(relationship.end_node),
                    type=relationship.type,
                    props=relationship.properties
                )
                return {"message": f"Created relationship of type {result.single()['type']}"}
                
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    async def query(self, query: Query):
        """Execute Cypher query"""
        try:
            with self.driver.session() as session:
                result = session.run(query.cypher, query.params)
                return [dict(record) for record in result]
                
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    async def visualize(self, limit: int = 100):
        """Generate graph visualization"""
        try:
            # Create NetworkX graph
            G = nx.DiGraph()
            
            with self.driver.session() as session:
                # Get nodes
                nodes = session.run(
                    f"MATCH (n) RETURN id(n) as id, labels(n) as labels, "
                    f"properties(n) as props LIMIT {limit}"
                )
                for node in nodes:
                    G.add_node(
                        node["id"],
                        label=':'.join(node["labels"]),
                        **node["props"]
                    )
                
                # Get relationships
                rels = session.run(
                    f"MATCH ()-[r]->() RETURN id(startNode(r)) as source, "
                    f"id(endNode(r)) as target, type(r) as type LIMIT {limit}"
                )
                for rel in rels:
                    G.add_edge(
                        rel["source"],
                        rel["target"],
                        label=rel["type"]
                    )
            
            # Convert to PyVis network
            net = Network(notebook=False, cdn_resources='remote')
            net.from_nx(G)
            
            # Generate HTML
            html = net.generate_html()
            return {"html": html}
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

# Initialize service
service = KnowledgeService()

@app.post("/nodes")
async def create_node(node: Node):
    return await service.create_node(node)

@app.post("/relationships")
async def create_relationship(relationship: Relationship):
    return await service.create_relationship(relationship)

@app.post("/query")
async def execute_query(query: Query):
    return await service.query(query)

@app.get("/schema")
async def get_schema():
    return {"schema_rules": service.schema_rules}

@app.post("/schema")
async def add_schema_rule(rule: SchemaRule):
    service.add_schema_rule(rule)
    return {"message": f"Added schema rule for {rule.node_label}"}

@app.get("/visualize")
async def visualize_graph(limit: int = 100):
    return await service.visualize(limit)

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8092)