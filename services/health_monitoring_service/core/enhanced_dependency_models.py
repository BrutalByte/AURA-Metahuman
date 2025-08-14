"""
Enhanced dependency models for the health monitoring system.

Provides extended data models for advanced dependency management,
visualization, prediction, and simulation capabilities.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Set, Any, Tuple

from .dependency_manager import DependencyRelation, DependencyTypeEnum, ImpactLevelEnum
from .interfaces import ServiceStatusEnum


@dataclass
class EnhancedDependencyRelation(DependencyRelation):
    """Enhanced dependency relationship with additional metadata."""
    observed_frequency: float = 0.0  # Observed frequency of interaction (0.0 to 1.0)
    confidence_level: float = 1.0  # Confidence in this dependency relationship (0.0 to 1.0)
    last_updated: Optional[datetime] = None  # When this relationship was last updated
    suggested_changes: List[Dict[str, Any]] = field(default_factory=list)  # Suggested changes
    interaction_history: List[Dict[str, Any]] = field(default_factory=list)  # History of interactions
    avg_response_time: Optional[float] = None  # Average response time in seconds
    failure_count: int = 0  # Number of times this dependency has failed
    
    def __post_init__(self):
        """Initialize derived fields and validate parameters."""
        if self.last_updated is None:
            self.last_updated = datetime.now()
        
        # Validate parameters
        if not 0.0 <= self.observed_frequency <= 1.0:
            raise ValueError("observed_frequency must be between 0.0 and 1.0")
        if not 0.0 <= self.confidence_level <= 1.0:
            raise ValueError("confidence_level must be between 0.0 and 1.0")
        if self.avg_response_time is not None and self.avg_response_time < 0:
            raise ValueError("avg_response_time must be non-negative")
        if self.failure_count < 0:
            raise ValueError("failure_count must be non-negative")
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "dependent": self.dependent,
            "dependency": self.dependency,
            "dependency_type": self.dependency_type.value,
            "criticality": self.criticality,
            "fallback_strategy": self.fallback_strategy,
            "timeout_seconds": self.timeout_seconds,
            "observed_frequency": self.observed_frequency,
            "confidence_level": self.confidence_level,
            "last_updated": self.last_updated.isoformat() if self.last_updated else None,
            "failure_count": self.failure_count,
            "avg_response_time": self.avg_response_time
        }
    
    @classmethod
    def from_dependency_relation(cls, relation: DependencyRelation) -> 'EnhancedDependencyRelation':
        """Create an enhanced relation from a basic dependency relation."""
        return cls(
            dependent=relation.dependent,
            dependency=relation.dependency,
            dependency_type=relation.dependency_type,
            criticality=relation.criticality,
            fallback_strategy=relation.fallback_strategy,
            timeout_seconds=relation.timeout_seconds
        )
    
    def update_metrics(self, response_time: Optional[float] = None, failure: bool = False) -> None:
        """
        Update metrics based on an interaction.
        
        Args:
            response_time: Response time in seconds (must be non-negative)
            failure: Whether the interaction was a failure
            
        Raises:
            ValueError: If response_time is negative
        """
        if response_time is not None and response_time < 0:
            raise ValueError("Response time must be non-negative")
        
        self.last_updated = datetime.now()
        
        # Record interaction
        interaction = {
            "timestamp": self.last_updated.isoformat(),
            "response_time": response_time,
            "failure": failure
        }
        self.interaction_history.append(interaction)
        
        # Keep history to a reasonable size
        if len(self.interaction_history) > 100:
            self.interaction_history = self.interaction_history[-100:]
        
        # Update metrics
        if failure:
            self.failure_count += 1
        
        if response_time is not None:
            if self.avg_response_time is None:
                self.avg_response_time = response_time
            else:
                # Exponential moving average with 0.1 weight for new values
                self.avg_response_time = 0.9 * self.avg_response_time + 0.1 * response_time
        
        # Update observed frequency based on recent history
        recent_count = len(self.interaction_history)
        if recent_count > 0:
            self.observed_frequency = min(1.0, recent_count / 100)


@dataclass
class GraphNode:
    """Node in the dependency graph visualization."""
    id: str
    label: str
    type: str  # service type
    criticality: float
    status: ServiceStatusEnum
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Validate node parameters."""
        if not self.id or not self.id.strip():
            raise ValueError("Node id cannot be empty")
        if not self.label or not self.label.strip():
            raise ValueError("Node label cannot be empty")
        if not 0.0 <= self.criticality <= 1.0:
            raise ValueError("Node criticality must be between 0.0 and 1.0")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "id": self.id,
            "label": self.label,
            "type": self.type,
            "criticality": self.criticality,
            "status": self.status.value,
            "metadata": self.metadata
        }


@dataclass
class GraphEdge:
    """Edge in the dependency graph visualization."""
    source: str
    target: str
    dependency_type: DependencyTypeEnum
    criticality: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Validate edge parameters."""
        if not self.source or not self.source.strip():
            raise ValueError("Edge source cannot be empty")
        if not self.target or not self.target.strip():
            raise ValueError("Edge target cannot be empty")
        if self.source == self.target:
            raise ValueError("Edge cannot connect a node to itself")
        if not 0.0 <= self.criticality <= 1.0:
            raise ValueError("Edge criticality must be between 0.0 and 1.0")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "source": self.source,
            "target": self.target,
            "dependency_type": self.dependency_type.value,
            "criticality": self.criticality,
            "metadata": self.metadata
        }


@dataclass
class DependencyGraph:
    """Complete dependency graph for visualization."""
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    metadata: Dict[str, Any] = field(default_factory=dict)
    _node_index: Optional[Dict[str, GraphNode]] = field(default=None, init=False, repr=False)
    _edge_index: Optional[Dict[Tuple[str, str], GraphEdge]] = field(default=None, init=False, repr=False)
    
    def __post_init__(self):
        """Build indexes for efficient lookups."""
        self._build_indexes()
    
    def _build_indexes(self) -> None:
        """Build internal indexes for efficient node and edge lookups."""
        self._node_index = {node.id: node for node in self.nodes}
        self._edge_index = {(edge.source, edge.target): edge for edge in self.edges}
    
    def get_node(self, node_id: str) -> Optional[GraphNode]:
        """Get a node by ID efficiently."""
        if self._node_index is None:
            self._build_indexes()
        return self._node_index.get(node_id)
    
    def get_edge(self, source: str, target: str) -> Optional[GraphEdge]:
        """Get an edge by source and target efficiently."""
        if self._edge_index is None:
            self._build_indexes()
        return self._edge_index.get((source, target))
    
    def get_neighbors(self, node_id: str) -> List[str]:
        """Get all neighboring node IDs for a given node."""
        if self._edge_index is None:
            self._build_indexes()
        
        neighbors = set()
        for (source, target) in self._edge_index.keys():
            if source == node_id:
                neighbors.add(target)
            elif target == node_id:
                neighbors.add(source)
        
        return list(neighbors)
    
    def add_node(self, node: GraphNode) -> None:
        """Add a node to the graph and update indexes."""
        if self.get_node(node.id) is not None:
            raise ValueError(f"Node with ID '{node.id}' already exists")
        
        self.nodes.append(node)
        if self._node_index is not None:
            self._node_index[node.id] = node
    
    def add_edge(self, edge: GraphEdge) -> None:
        """Add an edge to the graph and update indexes."""
        if self.get_edge(edge.source, edge.target) is not None:
            raise ValueError(f"Edge from '{edge.source}' to '{edge.target}' already exists")
        
        # Ensure both nodes exist
        if self.get_node(edge.source) is None:
            raise ValueError(f"Source node '{edge.source}' does not exist")
        if self.get_node(edge.target) is None:
            raise ValueError(f"Target node '{edge.target}' does not exist")
        
        self.edges.append(edge)
        if self._edge_index is not None:
            self._edge_index[(edge.source, edge.target)] = edge
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "nodes": [node.to_dict() for node in self.nodes],
            "edges": [edge.to_dict() for edge in self.edges],
            "metadata": self.metadata
        }


@dataclass
class FailurePrediction:
    """Prediction of potential service failure."""
    service_name: str
    probability: float  # 0.0 to 1.0
    confidence: float  # 0.0 to 1.0
    time_frame: str  # e.g., "next_hour", "next_day"
    potential_impact: ImpactLevelEnum
    affected_services: List[str]
    evidence: Dict[str, Any]
    recommended_actions: List[str]
    prediction_time: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Validate prediction parameters."""
        if not self.service_name or not self.service_name.strip():
            raise ValueError("Service name cannot be empty")
        if not 0.0 <= self.probability <= 1.0:
            raise ValueError("Probability must be between 0.0 and 1.0")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("Confidence must be between 0.0 and 1.0")
        if not self.time_frame or not self.time_frame.strip():
            raise ValueError("Time frame cannot be empty")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "service_name": self.service_name,
            "probability": self.probability,
            "confidence": self.confidence,
            "time_frame": self.time_frame,
            "potential_impact": self.potential_impact.value,
            "affected_services": self.affected_services,
            "evidence": self.evidence,
            "recommended_actions": self.recommended_actions,
            "prediction_time": self.prediction_time.isoformat()
        }


@dataclass
class SimulationResult:
    """Result of a failure simulation."""
    scenario_name: str
    failed_services: List[str]
    affected_services: Dict[str, ImpactLevelEnum]
    cascade_path: List[List[str]]  # Failure propagation paths
    recovery_plan: Dict[str, Any]  # Simplified recovery plan
    metrics: Dict[str, Any]
    simulation_time: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "scenario_name": self.scenario_name,
            "failed_services": self.failed_services,
            "affected_services": {k: v.value for k, v in self.affected_services.items()},
            "cascade_path": self.cascade_path,
            "recovery_plan": self.recovery_plan,
            "metrics": self.metrics,
            "simulation_time": self.simulation_time.isoformat()
        }


@dataclass
class DependencySuggestion:
    """Suggestion for dependency model improvement."""
    suggestion_id: str
    dependent: str
    dependency: str
    current_type: Optional[DependencyTypeEnum]
    suggested_type: Optional[DependencyTypeEnum]
    current_criticality: Optional[float]
    suggested_criticality: Optional[float]
    confidence: float  # 0.0 to 1.0
    evidence: Dict[str, Any]
    action: str  # "add", "remove", "modify"
    status: str = "pending"  # "pending", "approved", "rejected"
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "suggestion_id": self.suggestion_id,
            "dependent": self.dependent,
            "dependency": self.dependency,
            "current_type": self.current_type.value if self.current_type else None,
            "suggested_type": self.suggested_type.value if self.suggested_type else None,
            "current_criticality": self.current_criticality,
            "suggested_criticality": self.suggested_criticality,
            "confidence": self.confidence,
            "evidence": self.evidence,
            "action": self.action,
            "status": self.status,
            "created_at": self.created_at.isoformat()
        }


class DependencyDataConverter:
    """Utility class for converting dependency data to visualization models."""
    
    @staticmethod
    def service_info_to_graph_node(service_name: str, service_info: Any, criticality: float = 0.5) -> GraphNode:
        """
        Convert service information to a GraphNode.
        
        Args:
            service_name: Name of the service
            service_info: Service information object
            criticality: Service criticality (0.0 to 1.0)
            
        Returns:
            GraphNode representing the service
            
        Raises:
            ValueError: If service_name is empty or criticality is invalid
        """
        if not service_name or not service_name.strip():
            raise ValueError("Service name cannot be empty")
        if not 0.0 <= criticality <= 1.0:
            raise ValueError("Criticality must be between 0.0 and 1.0")
        
        try:
            return GraphNode(
                id=service_name,
                label=service_name,
                type=getattr(service_info.config, 'service_type', 'service') if hasattr(service_info, 'config') else 'service',
                criticality=criticality,
                status=getattr(service_info, 'status', ServiceStatusEnum.UNKNOWN),
                metadata={
                    'critical': getattr(service_info.config, 'critical', False) if hasattr(service_info, 'config') else False,
                    'last_check': service_info.last_check.isoformat() if hasattr(service_info, 'last_check') and service_info.last_check else None,
                    'consecutive_failures': getattr(service_info, 'consecutive_failures', 0),
                    'recovery_in_progress': getattr(service_info, 'recovery_in_progress', False)
                }
            )
        except Exception as e:
            raise ValueError(f"Failed to create GraphNode for service '{service_name}': {e}") from e
    
    @staticmethod
    def dependency_relation_to_graph_edge(relation: EnhancedDependencyRelation) -> GraphEdge:
        """
        Convert a dependency relation to a GraphEdge.
        
        Args:
            relation: Enhanced dependency relation
            
        Returns:
            GraphEdge representing the dependency
            
        Raises:
            ValueError: If relation is invalid
        """
        if relation is None:
            raise ValueError("Dependency relation cannot be None")
        
        try:
            return GraphEdge(
                source=relation.dependent,
                target=relation.dependency,
                dependency_type=relation.dependency_type,
                criticality=relation.criticality,
                metadata={
                    'fallback_strategy': relation.fallback_strategy,
                    'timeout_seconds': relation.timeout_seconds,
                    'observed_frequency': relation.observed_frequency,
                    'confidence_level': relation.confidence_level,
                    'failure_count': relation.failure_count,
                    'avg_response_time': relation.avg_response_time,
                    'last_updated': relation.last_updated.isoformat() if relation.last_updated else None
                }
            )
        except Exception as e:
            raise ValueError(f"Failed to create GraphEdge from relation '{relation.dependent}' -> '{relation.dependency}': {e}") from e
    
    @staticmethod
    def create_dependency_graph(services: Dict[str, Any], 
                              relations: Dict[Tuple[str, str], EnhancedDependencyRelation],
                              service_criticality: Dict[str, float]) -> DependencyGraph:
        """Create a complete dependency graph from services and relations."""
        # Create nodes
        nodes = []
        for service_name, service_info in services.items():
            criticality = service_criticality.get(service_name, 0.5)
            node = DependencyDataConverter.service_info_to_graph_node(
                service_name, service_info, criticality
            )
            nodes.append(node)
        
        # Create edges
        edges = []
        for relation in relations.values():
            edge = DependencyDataConverter.dependency_relation_to_graph_edge(relation)
            edges.append(edge)
        
        # Create graph with metadata
        graph = DependencyGraph(
            nodes=nodes,
            edges=edges,
            metadata={
                'timestamp': datetime.now().isoformat(),
                'total_services': len(nodes),
                'total_dependencies': len(edges),
                'critical_services': sum(1 for node in nodes if node.metadata.get('critical', False))
            }
        )
        
        return graph
    
    @staticmethod
    def filter_graph_by_criticality(graph: DependencyGraph, min_criticality: float = 0.5) -> DependencyGraph:
        """Filter graph to show only services above a certain criticality threshold."""
        # Filter nodes
        filtered_nodes = [node for node in graph.nodes if node.criticality >= min_criticality]
        filtered_node_ids = {node.id for node in filtered_nodes}
        
        # Filter edges to only include those between filtered nodes
        filtered_edges = [
            edge for edge in graph.edges 
            if edge.source in filtered_node_ids and edge.target in filtered_node_ids
        ]
        
        return DependencyGraph(
            nodes=filtered_nodes,
            edges=filtered_edges,
            metadata={
                **graph.metadata,
                'filtered_by_criticality': min_criticality,
                'original_node_count': len(graph.nodes),
                'filtered_node_count': len(filtered_nodes)
            }
        )
    
    @staticmethod
    def filter_graph_by_status(graph: DependencyGraph, 
                             include_statuses: List[ServiceStatusEnum]) -> DependencyGraph:
        """Filter graph to show only services with specific statuses."""
        # Filter nodes
        filtered_nodes = [node for node in graph.nodes if node.status in include_statuses]
        filtered_node_ids = {node.id for node in filtered_nodes}
        
        # Filter edges to only include those between filtered nodes
        filtered_edges = [
            edge for edge in graph.edges 
            if edge.source in filtered_node_ids and edge.target in filtered_node_ids
        ]
        
        return DependencyGraph(
            nodes=filtered_nodes,
            edges=filtered_edges,
            metadata={
                **graph.metadata,
                'filtered_by_status': [status.value for status in include_statuses],
                'original_node_count': len(graph.nodes),
                'filtered_node_count': len(filtered_nodes)
            }
        )
    
    @staticmethod
    def get_subgraph_for_service(graph: DependencyGraph, service_name: str, 
                               depth: int = 1) -> DependencyGraph:
        """Get a subgraph showing dependencies for a specific service up to a certain depth."""
        if depth <= 0:
            return DependencyGraph(nodes=[], edges=[])
        
        # Find the target service node
        target_node = None
        for node in graph.nodes:
            if node.id == service_name:
                target_node = node
                break
        
        if not target_node:
            return DependencyGraph(nodes=[], edges=[])
        
        # Collect nodes and edges within the specified depth
        included_nodes = {service_name}
        included_edges = []
        
        current_level = {service_name}
        
        for _ in range(depth):
            next_level = set()
            
            for edge in graph.edges:
                # Include edges where source is in current level
                if edge.source in current_level:
                    included_edges.append(edge)
                    included_nodes.add(edge.target)
                    next_level.add(edge.target)
                
                # Include edges where target is in current level (reverse dependencies)
                if edge.target in current_level:
                    included_edges.append(edge)
                    included_nodes.add(edge.source)
                    next_level.add(edge.source)
            
            current_level = next_level
        
        # Get the actual node objects
        subgraph_nodes = [node for node in graph.nodes if node.id in included_nodes]
        
        # Remove duplicate edges
        unique_edges = []
        edge_keys = set()
        for edge in included_edges:
            edge_key = (edge.source, edge.target)
            if edge_key not in edge_keys:
                unique_edges.append(edge)
                edge_keys.add(edge_key)
        
        return DependencyGraph(
            nodes=subgraph_nodes,
            edges=unique_edges,
            metadata={
                **graph.metadata,
                'subgraph_center': service_name,
                'subgraph_depth': depth,
                'original_node_count': len(graph.nodes),
                'subgraph_node_count': len(subgraph_nodes)
            }
        )