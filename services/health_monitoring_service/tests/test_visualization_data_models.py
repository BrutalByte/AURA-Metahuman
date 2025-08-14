"""
Unit tests for visualization data models and conversion methods.

Tests the GraphNode, GraphEdge, and DependencyGraph dataclasses,
as well as methods to convert dependency data to visualization models.
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, AsyncMock

from core.enhanced_dependency_models import (
    GraphNode,
    GraphEdge,
    DependencyGraph,
    EnhancedDependencyRelation
)
from core.dependency_manager import DependencyTypeEnum
from core.interfaces import ServiceStatusEnum


class TestGraphNode:
    """Test cases for GraphNode dataclass."""
    
    def test_graph_node_creation(self):
        """Test creating a GraphNode instance."""
        node = GraphNode(
            id="test_service",
            label="Test Service",
            type="api",
            criticality=0.8,
            status=ServiceStatusEnum.HEALTHY,
            metadata={"version": "1.0.0"}
        )
        
        assert node.id == "test_service"
        assert node.label == "Test Service"
        assert node.type == "api"
        assert node.criticality == 0.8
        assert node.status == ServiceStatusEnum.HEALTHY
        assert node.metadata["version"] == "1.0.0"
    
    def test_graph_node_to_dict(self):
        """Test converting GraphNode to dictionary."""
        node = GraphNode(
            id="test_service",
            label="Test Service",
            type="api",
            criticality=0.8,
            status=ServiceStatusEnum.HEALTHY,
            metadata={"version": "1.0.0", "critical": True}
        )
        
        node_dict = node.to_dict()
        
        expected = {
            "id": "test_service",
            "label": "Test Service",
            "type": "api",
            "criticality": 0.8,
            "status": "healthy",
            "metadata": {"version": "1.0.0", "critical": True}
        }
        
        assert node_dict == expected
    
    def test_graph_node_default_metadata(self):
        """Test GraphNode with default empty metadata."""
        node = GraphNode(
            id="test_service",
            label="Test Service",
            type="api",
            criticality=0.5,
            status=ServiceStatusEnum.DEGRADED
        )
        
        assert node.metadata == {}
        assert node.to_dict()["metadata"] == {}


class TestGraphEdge:
    """Test cases for GraphEdge dataclass."""
    
    def test_graph_edge_creation(self):
        """Test creating a GraphEdge instance."""
        edge = GraphEdge(
            source="service_a",
            target="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.9,
            metadata={"timeout": 30.0}
        )
        
        assert edge.source == "service_a"
        assert edge.target == "service_b"
        assert edge.dependency_type == DependencyTypeEnum.HARD
        assert edge.criticality == 0.9
        assert edge.metadata["timeout"] == 30.0
    
    def test_graph_edge_to_dict(self):
        """Test converting GraphEdge to dictionary."""
        edge = GraphEdge(
            source="service_a",
            target="service_b",
            dependency_type=DependencyTypeEnum.SOFT,
            criticality=0.6,
            metadata={"fallback_strategy": "graceful_degradation"}
        )
        
        edge_dict = edge.to_dict()
        
        expected = {
            "source": "service_a",
            "target": "service_b",
            "dependency_type": "soft",
            "criticality": 0.6,
            "metadata": {"fallback_strategy": "graceful_degradation"}
        }
        
        assert edge_dict == expected
    
    def test_graph_edge_default_metadata(self):
        """Test GraphEdge with default empty metadata."""
        edge = GraphEdge(
            source="service_a",
            target="service_b",
            dependency_type=DependencyTypeEnum.OPTIONAL,
            criticality=0.3
        )
        
        assert edge.metadata == {}
        assert edge.to_dict()["metadata"] == {}


class TestDependencyGraph:
    """Test cases for DependencyGraph dataclass."""
    
    def test_dependency_graph_creation(self):
        """Test creating a DependencyGraph instance."""
        nodes = [
            GraphNode("service_a", "Service A", "api", 0.8, ServiceStatusEnum.HEALTHY),
            GraphNode("service_b", "Service B", "database", 0.9, ServiceStatusEnum.HEALTHY)
        ]
        
        edges = [
            GraphEdge("service_a", "service_b", DependencyTypeEnum.HARD, 0.9)
        ]
        
        graph = DependencyGraph(
            nodes=nodes,
            edges=edges,
            metadata={"timestamp": "2025-01-21T10:00:00Z"}
        )
        
        assert len(graph.nodes) == 2
        assert len(graph.edges) == 1
        assert graph.metadata["timestamp"] == "2025-01-21T10:00:00Z"
    
    def test_dependency_graph_to_dict(self):
        """Test converting DependencyGraph to dictionary."""
        nodes = [
            GraphNode("service_a", "Service A", "api", 0.8, ServiceStatusEnum.HEALTHY),
            GraphNode("service_b", "Service B", "database", 0.9, ServiceStatusEnum.DEGRADED)
        ]
        
        edges = [
            GraphEdge("service_a", "service_b", DependencyTypeEnum.HARD, 0.9)
        ]
        
        graph = DependencyGraph(
            nodes=nodes,
            edges=edges,
            metadata={"total_services": 2}
        )
        
        graph_dict = graph.to_dict()
        
        assert len(graph_dict["nodes"]) == 2
        assert len(graph_dict["edges"]) == 1
        assert graph_dict["metadata"]["total_services"] == 2
        
        # Check node conversion
        assert graph_dict["nodes"][0]["id"] == "service_a"
        assert graph_dict["nodes"][0]["status"] == "healthy"
        assert graph_dict["nodes"][1]["id"] == "service_b"
        assert graph_dict["nodes"][1]["status"] == "degraded"
        
        # Check edge conversion
        assert graph_dict["edges"][0]["source"] == "service_a"
        assert graph_dict["edges"][0]["target"] == "service_b"
        assert graph_dict["edges"][0]["dependency_type"] == "hard"
    
    def test_dependency_graph_empty(self):
        """Test creating an empty DependencyGraph."""
        graph = DependencyGraph(nodes=[], edges=[])
        
        assert len(graph.nodes) == 0
        assert len(graph.edges) == 0
        assert graph.metadata == {}
        
        graph_dict = graph.to_dict()
        assert graph_dict["nodes"] == []
        assert graph_dict["edges"] == []
        assert graph_dict["metadata"] == {}


class TestDataModelConversion:
    """Test cases for converting dependency data to visualization models."""
    
    @pytest.fixture
    def mock_service_registry(self):
        """Create a mock service registry for testing."""
        registry = Mock()
        
        # Mock service info
        service_a = Mock()
        service_a.config.metadata = {"type": "api"}
        service_a.status = ServiceStatusEnum.HEALTHY
        service_a.config.critical = True
        service_a.last_check = datetime.now()
        service_a.consecutive_failures = 0
        service_a.recovery_in_progress = False
        
        service_b = Mock()
        service_b.config.metadata = {"type": "database"}
        service_b.status = ServiceStatusEnum.DEGRADED
        service_b.config.critical = False
        service_b.last_check = datetime.now()
        service_b.consecutive_failures = 1
        service_b.recovery_in_progress = True
        
        registry.get_all_services = AsyncMock(return_value={
            "service_a": service_a,
            "service_b": service_b
        })
        
        return registry
    
    @pytest.fixture
    def enhanced_dependency_relations(self):
        """Create sample enhanced dependency relations."""
        return {
            ("service_a", "service_b"): EnhancedDependencyRelation(
                dependent="service_a",
                dependency="service_b",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.9,
                fallback_strategy="failover",
                timeout_seconds=30.0,
                observed_frequency=0.8,
                confidence_level=0.9,
                failure_count=2,
                avg_response_time=0.15
            )
        }
    
    @pytest.mark.asyncio
    async def test_convert_services_to_graph_nodes(self, mock_service_registry):
        """Test converting service registry data to GraphNode objects."""
        from core.enhanced_dependency_manager import EnhancedDependencyManager
        
        # Create manager with mock registry
        manager = EnhancedDependencyManager(mock_service_registry)
        manager._service_criticality = {"service_a": 0.8, "service_b": 0.6}
        
        # Get the dependency graph
        graph = await manager.get_dependency_graph()
        
        # Verify nodes were created correctly
        assert len(graph.nodes) == 2
        
        # Find nodes by ID
        node_a = next(node for node in graph.nodes if node.id == "service_a")
        node_b = next(node for node in graph.nodes if node.id == "service_b")
        
        # Verify node_a
        assert node_a.label == "service_a"
        assert node_a.type == "api"
        assert node_a.criticality == 0.8
        assert node_a.status == ServiceStatusEnum.HEALTHY
        assert node_a.metadata["critical"] == True
        assert node_a.metadata["consecutive_failures"] == 0
        assert node_a.metadata["recovery_in_progress"] == False
        
        # Verify node_b
        assert node_b.label == "service_b"
        assert node_b.type == "database"
        assert node_b.criticality == 0.6
        assert node_b.status == ServiceStatusEnum.DEGRADED
        assert node_b.metadata["critical"] == False
        assert node_b.metadata["consecutive_failures"] == 1
        assert node_b.metadata["recovery_in_progress"] == True
    
    @pytest.mark.asyncio
    async def test_convert_relations_to_graph_edges(self, mock_service_registry, enhanced_dependency_relations):
        """Test converting dependency relations to GraphEdge objects."""
        from core.enhanced_dependency_manager import EnhancedDependencyManager
        
        # Create manager with mock data
        manager = EnhancedDependencyManager(mock_service_registry)
        manager._enhanced_dependency_relations = enhanced_dependency_relations
        manager._service_criticality = {"service_a": 0.8, "service_b": 0.6}
        
        # Get the dependency graph
        graph = await manager.get_dependency_graph()
        
        # Verify edges were created correctly
        assert len(graph.edges) == 1
        
        edge = graph.edges[0]
        assert edge.source == "service_a"
        assert edge.target == "service_b"
        assert edge.dependency_type == DependencyTypeEnum.HARD
        assert edge.criticality == 0.9
        assert edge.metadata["fallback_strategy"] == "failover"
        assert edge.metadata["timeout_seconds"] == 30.0
        assert edge.metadata["observed_frequency"] == 0.8
        assert edge.metadata["confidence_level"] == 0.9
        assert edge.metadata["failure_count"] == 2
        assert edge.metadata["avg_response_time"] == 0.15
    
    @pytest.mark.asyncio
    async def test_dependency_graph_metadata(self, mock_service_registry, enhanced_dependency_relations):
        """Test that dependency graph includes correct metadata."""
        from core.enhanced_dependency_manager import EnhancedDependencyManager
        
        # Create manager with mock data
        manager = EnhancedDependencyManager(mock_service_registry)
        manager._enhanced_dependency_relations = enhanced_dependency_relations
        manager._service_criticality = {"service_a": 0.8, "service_b": 0.6}
        
        # Get the dependency graph
        graph = await manager.get_dependency_graph()
        
        # Verify metadata
        assert "timestamp" in graph.metadata
        assert graph.metadata["total_services"] == 2
        assert graph.metadata["total_dependencies"] == 1
        assert graph.metadata["critical_services"] == 1  # Only service_a is critical
    
    @pytest.mark.asyncio
    async def test_empty_dependency_graph(self):
        """Test creating dependency graph with no services or dependencies."""
        from core.enhanced_dependency_manager import EnhancedDependencyManager
        
        # Create mock registry with no services
        mock_registry = Mock()
        mock_registry.get_all_services = AsyncMock(return_value={})
        
        manager = EnhancedDependencyManager(mock_registry)
        manager._enhanced_dependency_relations = {}
        manager._service_criticality = {}
        
        # Get the dependency graph
        graph = await manager.get_dependency_graph()
        
        # Verify empty graph
        assert len(graph.nodes) == 0
        assert len(graph.edges) == 0
        assert graph.metadata["total_services"] == 0
        assert graph.metadata["total_dependencies"] == 0
        assert graph.metadata["critical_services"] == 0
    
    def test_graph_node_criticality_levels(self):
        """Test GraphNode creation with different criticality levels."""
        # High criticality
        high_crit_node = GraphNode("high", "High Criticality", "api", 0.9, ServiceStatusEnum.HEALTHY)
        assert high_crit_node.criticality == 0.9
        
        # Medium criticality
        med_crit_node = GraphNode("medium", "Medium Criticality", "service", 0.5, ServiceStatusEnum.HEALTHY)
        assert med_crit_node.criticality == 0.5
        
        # Low criticality
        low_crit_node = GraphNode("low", "Low Criticality", "cache", 0.2, ServiceStatusEnum.HEALTHY)
        assert low_crit_node.criticality == 0.2
    
    def test_graph_edge_dependency_types(self):
        """Test GraphEdge creation with different dependency types."""
        # Hard dependency
        hard_edge = GraphEdge("a", "b", DependencyTypeEnum.HARD, 0.9)
        assert hard_edge.dependency_type == DependencyTypeEnum.HARD
        
        # Soft dependency
        soft_edge = GraphEdge("a", "b", DependencyTypeEnum.SOFT, 0.6)
        assert soft_edge.dependency_type == DependencyTypeEnum.SOFT
        
        # Optional dependency
        optional_edge = GraphEdge("a", "b", DependencyTypeEnum.OPTIONAL, 0.3)
        assert optional_edge.dependency_type == DependencyTypeEnum.OPTIONAL
    
    def test_graph_serialization_roundtrip(self):
        """Test that graph data can be serialized and maintains structure."""
        # Create a complex graph
        nodes = [
            GraphNode("web", "Web Server", "api", 0.8, ServiceStatusEnum.HEALTHY, {"port": 8080}),
            GraphNode("db", "Database", "database", 0.9, ServiceStatusEnum.DEGRADED, {"version": "14.2"}),
            GraphNode("cache", "Cache", "cache", 0.4, ServiceStatusEnum.HEALTHY, {"size": "1GB"})
        ]
        
        edges = [
            GraphEdge("web", "db", DependencyTypeEnum.HARD, 0.9, {"timeout": 30}),
            GraphEdge("web", "cache", DependencyTypeEnum.SOFT, 0.5, {"timeout": 5})
        ]
        
        graph = DependencyGraph(
            nodes=nodes,
            edges=edges,
            metadata={"environment": "production", "region": "us-east-1"}
        )
        
        # Convert to dict and verify structure
        graph_dict = graph.to_dict()
        
        assert len(graph_dict["nodes"]) == 3
        assert len(graph_dict["edges"]) == 2
        assert graph_dict["metadata"]["environment"] == "production"
        
        # Verify node data preservation
        web_node = next(n for n in graph_dict["nodes"] if n["id"] == "web")
        assert web_node["metadata"]["port"] == 8080
        assert web_node["status"] == "healthy"
        
        # Verify edge data preservation
        hard_edge = next(e for e in graph_dict["edges"] if e["dependency_type"] == "hard")
        assert hard_edge["source"] == "web"
        assert hard_edge["target"] == "db"
        assert hard_edge["metadata"]["timeout"] == 30


if __name__ == "__main__":
    pytest.main([__file__])"""
Unit tests for visualization data models and conversion functionality.
"""

import pytest
from datetime import datetime
from unittest.mock import Mock

from core.enhanced_dependency_models import (
    GraphNode,
    GraphEdge,
    DependencyGraph,
    EnhancedDependencyRelation,
    FailurePrediction,
    SimulationResult,
    DependencySuggestion
)
from core.dependency_manager import DependencyTypeEnum, ImpactLevelEnum
from core.interfaces import ServiceStatusEnum


class TestVisualizationDataModels:
    """Test cases for visualization data models."""
    
    def test_graph_node_creation(self):
        """Test GraphNode creation and serialization."""
        node = GraphNode(
            id="test_service",
            label="Test Service",
            type="api",
            criticality=0.8,
            status=ServiceStatusEnum.HEALTHY,
            metadata={"version": "1.0.0", "port": 8080}
        )
        
        assert node.id == "test_service"
        assert node.label == "Test Service"
        assert node.type == "api"
        assert node.criticality == 0.8
        assert node.status == ServiceStatusEnum.HEALTHY
        assert node.metadata["version"] == "1.0.0"
        assert node.metadata["port"] == 8080
    
    def test_graph_node_to_dict(self):
        """Test GraphNode dictionary conversion."""
        node = GraphNode(
            id="test_service",
            label="Test Service",
            type="api",
            criticality=0.8,
            status=ServiceStatusEnum.HEALTHY,
            metadata={"version": "1.0.0"}
        )
        
        node_dict = node.to_dict()
        
        assert node_dict["id"] == "test_service"
        assert node_dict["label"] == "Test Service"
        assert node_dict["type"] == "api"
        assert node_dict["criticality"] == 0.8
        assert node_dict["status"] == "healthy"
        assert node_dict["metadata"]["version"] == "1.0.0"
    
    def test_graph_edge_creation(self):
        """Test GraphEdge creation and serialization."""
        edge = GraphEdge(
            source="service_a",
            target="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.9,
            metadata={"timeout": 30, "retries": 3}
        )
        
        assert edge.source == "service_a"
        assert edge.target == "service_b"
        assert edge.dependency_type == DependencyTypeEnum.HARD
        assert edge.criticality == 0.9
        assert edge.metadata["timeout"] == 30
        assert edge.metadata["retries"] == 3
    
    def test_graph_edge_to_dict(self):
        """Test GraphEdge dictionary conversion."""
        edge = GraphEdge(
            source="service_a",
            target="service_b",
            dependency_type=DependencyTypeEnum.SOFT,
            criticality=0.6,
            metadata={"timeout": 30}
        )
        
        edge_dict = edge.to_dict()
        
        assert edge_dict["source"] == "service_a"
        assert edge_dict["target"] == "service_b"
        assert edge_dict["dependency_type"] == "soft"
        assert edge_dict["criticality"] == 0.6
        assert edge_dict["metadata"]["timeout"] == 30
    
    def test_dependency_graph_creation(self):
        """Test DependencyGraph creation and serialization."""
        nodes = [
            GraphNode("service_a", "Service A", "api", 0.8, ServiceStatusEnum.HEALTHY),
            GraphNode("service_b", "Service B", "db", 0.9, ServiceStatusEnum.DEGRADED)
        ]
        
        edges = [
            GraphEdge("service_a", "service_b", DependencyTypeEnum.HARD, 0.9)
        ]
        
        graph = DependencyGraph(
            nodes=nodes,
            edges=edges,
            metadata={"created_at": "2024-01-01T00:00:00", "version": "1.0"}
        )
        
        assert len(graph.nodes) == 2
        assert len(graph.edges) == 1
        assert graph.metadata["version"] == "1.0"
    
    def test_dependency_graph_to_dict(self):
        """Test DependencyGraph dictionary conversion."""
        nodes = [
            GraphNode("service_a", "Service A", "api", 0.8, ServiceStatusEnum.HEALTHY)
        ]
        
        edges = [
            GraphEdge("service_a", "service_b", DependencyTypeEnum.HARD, 0.9)
        ]
        
        graph = DependencyGraph(
            nodes=nodes,
            edges=edges,
            metadata={"version": "1.0"}
        )
        
        graph_dict = graph.to_dict()
        
        assert len(graph_dict["nodes"]) == 1
        assert len(graph_dict["edges"]) == 1
        assert graph_dict["metadata"]["version"] == "1.0"
        assert graph_dict["nodes"][0]["id"] == "service_a"
        assert graph_dict["edges"][0]["source"] == "service_a"
    
    def test_enhanced_dependency_relation_creation(self):
        """Test EnhancedDependencyRelation creation."""
        relation = EnhancedDependencyRelation(
            dependent="service_a",
            dependency="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.8,
            observed_frequency=0.7,
            confidence_level=0.9,
            failure_count=2,
            avg_response_time=0.5
        )
        
        assert relation.dependent == "service_a"
        assert relation.dependency == "service_b"
        assert relation.observed_frequency == 0.7
        assert relation.confidence_level == 0.9
        assert relation.failure_count == 2
        assert relation.avg_response_time == 0.5
        assert relation.last_updated is not None
    
    def test_enhanced_dependency_relation_to_dict(self):
        """Test EnhancedDependencyRelation dictionary conversion."""
        relation = EnhancedDependencyRelation(
            dependent="service_a",
            dependency="service_b",
            dependency_type=DependencyTypeEnum.SOFT,
            criticality=0.6,
            observed_frequency=0.8,
            confidence_level=0.95
        )
        
        relation_dict = relation.to_dict()
        
        assert relation_dict["dependent"] == "service_a"
        assert relation_dict["dependency"] == "service_b"
        assert relation_dict["dependency_type"] == "soft"
        assert relation_dict["criticality"] == 0.6
        assert relation_dict["observed_frequency"] == 0.8
        assert relation_dict["confidence_level"] == 0.95
        assert "last_updated" in relation_dict
    
    def test_enhanced_dependency_relation_update_metrics(self):
        """Test metrics update functionality."""
        relation = EnhancedDependencyRelation(
            dependent="service_a",
            dependency="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        
        # Test successful interaction
        relation.update_metrics(response_time=0.3, failure=False)
        assert relation.avg_response_time == 0.3
        assert relation.failure_count == 0
        assert len(relation.interaction_history) == 1
        
        # Test failed interaction
        relation.update_metrics(response_time=1.0, failure=True)
        assert relation.failure_count == 1
        assert len(relation.interaction_history) == 2
        
        # Test response time averaging
        expected_avg = 0.9 * 0.3 + 0.1 * 1.0  # Exponential moving average
        assert abs(relation.avg_response_time - expected_avg) < 0.001
    
    def test_failure_prediction_creation(self):
        """Test FailurePrediction creation and serialization."""
        prediction = FailurePrediction(
            service_name="test_service",
            probability=0.8,
            confidence=0.9,
            time_frame="next_hour",
            potential_impact=ImpactLevelEnum.CRITICAL,
            affected_services=["service_a", "service_b"],
            evidence={"cpu_usage": 95, "memory_usage": 90},
            recommended_actions=["Scale up", "Check logs"]
        )
        
        assert prediction.service_name == "test_service"
        assert prediction.probability == 0.8
        assert prediction.confidence == 0.9
        assert prediction.time_frame == "next_hour"
        assert prediction.potential_impact == ImpactLevelEnum.CRITICAL
        assert len(prediction.affected_services) == 2
        assert len(prediction.recommended_actions) == 2
        assert prediction.prediction_time is not None
    
    def test_failure_prediction_to_dict(self):
        """Test FailurePrediction dictionary conversion."""
        prediction = FailurePrediction(
            service_name="test_service",
            probability=0.7,
            confidence=0.8,
            time_frame="next_day",
            potential_impact=ImpactLevelEnum.DEGRADED,
            affected_services=["service_a"],
            evidence={"error_rate": 0.05},
            recommended_actions=["Monitor closely"]
        )
        
        prediction_dict = prediction.to_dict()
        
        assert prediction_dict["service_name"] == "test_service"
        assert prediction_dict["probability"] == 0.7
        assert prediction_dict["confidence"] == 0.8
        assert prediction_dict["potential_impact"] == "degraded"
        assert prediction_dict["affected_services"] == ["service_a"]
        assert "prediction_time" in prediction_dict
    
    def test_simulation_result_creation(self):
        """Test SimulationResult creation and serialization."""
        result = SimulationResult(
            scenario_name="test_scenario",
            failed_services=["service_a"],
            affected_services={"service_b": ImpactLevelEnum.CRITICAL, "service_c": ImpactLevelEnum.DEGRADED},
            cascade_path=[["service_a"], ["service_b", "service_c"]],
            recovery_plan={"estimated_time": 300, "steps": ["restart", "verify"]},
            metrics={"total_affected": 3, "recovery_time": 300}
        )
        
        assert result.scenario_name == "test_scenario"
        assert len(result.failed_services) == 1
        assert len(result.affected_services) == 2
        assert len(result.cascade_path) == 2
        assert result.recovery_plan["estimated_time"] == 300
        assert result.simulation_time is not None
    
    def test_simulation_result_to_dict(self):
        """Test SimulationResult dictionary conversion."""
        result = SimulationResult(
            scenario_name="test_scenario",
            failed_services=["service_a"],
            affected_services={"service_b": ImpactLevelEnum.CRITICAL},
            cascade_path=[["service_a"], ["service_b"]],
            recovery_plan={"steps": ["restart"]},
            metrics={"total_affected": 2}
        )
        
        result_dict = result.to_dict()
        
        assert result_dict["scenario_name"] == "test_scenario"
        assert result_dict["failed_services"] == ["service_a"]
        assert result_dict["affected_services"]["service_b"] == "critical"
        assert len(result_dict["cascade_path"]) == 2
        assert "simulation_time" in result_dict
    
    def test_dependency_suggestion_creation(self):
        """Test DependencySuggestion creation and serialization."""
        suggestion = DependencySuggestion(
            suggestion_id="test_suggestion_1",
            dependent="service_a",
            dependency="service_b",
            current_type=DependencyTypeEnum.HARD,
            suggested_type=DependencyTypeEnum.SOFT,
            current_criticality=0.9,
            suggested_criticality=0.7,
            confidence=0.8,
            evidence={"observed_frequency": 0.3, "failure_rate": 0.1},
            action="modify"
        )
        
        assert suggestion.suggestion_id == "test_suggestion_1"
        assert suggestion.dependent == "service_a"
        assert suggestion.dependency == "service_b"
        assert suggestion.current_type == DependencyTypeEnum.HARD
        assert suggestion.suggested_type == DependencyTypeEnum.SOFT
        assert suggestion.action == "modify"
        assert suggestion.status == "pending"
        assert suggestion.created_at is not None
    
    def test_dependency_suggestion_to_dict(self):
        """Test DependencySuggestion dictionary conversion."""
        suggestion = DependencySuggestion(
            suggestion_id="test_suggestion_1",
            dependent="service_a",
            dependency="service_b",
            current_type=DependencyTypeEnum.OPTIONAL,
            suggested_type=None,
            current_criticality=0.2,
            suggested_criticality=None,
            confidence=0.9,
            evidence={"reason": "rarely used"},
            action="remove"
        )
        
        suggestion_dict = suggestion.to_dict()
        
        assert suggestion_dict["suggestion_id"] == "test_suggestion_1"
        assert suggestion_dict["dependent"] == "service_a"
        assert suggestion_dict["current_type"] == "optional"
        assert suggestion_dict["suggested_type"] is None
        assert suggestion_dict["action"] == "remove"
        assert suggestion_dict["status"] == "pending"
        assert "created_at" in suggestion_dict
    
    def test_graph_node_default_metadata(self):
        """Test GraphNode with default metadata."""
        node = GraphNode(
            id="test_service",
            label="Test Service",
            type="api",
            criticality=0.5,
            status=ServiceStatusEnum.UNKNOWN
        )
        
        assert node.metadata == {}
        
        # Test that metadata can be modified
        node.metadata["custom_field"] = "custom_value"
        assert node.metadata["custom_field"] == "custom_value"
    
    def test_graph_edge_default_metadata(self):
        """Test GraphEdge with default metadata."""
        edge = GraphEdge(
            source="service_a",
            target="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        
        assert edge.metadata == {}
        
        # Test that metadata can be modified
        edge.metadata["custom_field"] = "custom_value"
        assert edge.metadata["custom_field"] == "custom_value"
    
    def test_dependency_graph_default_metadata(self):
        """Test DependencyGraph with default metadata."""
        graph = DependencyGraph(nodes=[], edges=[])
        
        assert graph.metadata == {}
        
        # Test that metadata can be modified
        graph.metadata["custom_field"] = "custom_value"
        assert graph.metadata["custom_field"] == "custom_value"
    
    def test_enhanced_dependency_relation_history_limit(self):
        """Test that interaction history is limited to prevent memory issues."""
        relation = EnhancedDependencyRelation(
            dependent="service_a",
            dependency="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        
        # Add more than 100 interactions
        for i in range(150):
            relation.update_metrics(response_time=0.1 * i, failure=(i % 10 == 0))
        
        # History should be limited to 100 entries
        assert len(relation.interaction_history) == 100
        
        # Should keep the most recent entries
        assert relation.interaction_history[-1]["response_time"] == 0.1 * 149
    
    def test_enhanced_dependency_relation_observed_frequency_calculation(self):
        """Test observed frequency calculation based on interaction history."""
        relation = EnhancedDependencyRelation(
            dependent="service_a",
            dependency="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        
        # Add 50 interactions
        for i in range(50):
            relation.update_metrics(response_time=0.1, failure=False)
        
        # Observed frequency should be 0.5 (50/100)
        assert relation.observed_frequency == 0.5
        
        # Add 50 more interactions
        for i in range(50):
            relation.update_metrics(response_time=0.1, failure=False)
        
        # Observed frequency should be 1.0 (capped at 1.0)
        assert relation.observed_frequency == 1.0


if __name__ == "__main__":
    pytest.main([__file__])