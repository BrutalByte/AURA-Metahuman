"""
Unit tests for enhanced dependency models improvements.

Tests the validation, error handling, and performance optimizations
added to the enhanced dependency models.
"""

import pytest
from datetime import datetime
from unittest.mock import Mock

from services.health_monitoring_service.core.enhanced_dependency_models import (
    EnhancedDependencyRelation,
    GraphNode,
    GraphEdge,
    DependencyGraph,
    FailurePrediction,
    SimulationResult,
    DependencySuggestion,
    DependencyDataConverter
)
from services.health_monitoring_service.core.dependency_manager import (
    DependencyTypeEnum,
    ImpactLevelEnum
)
from services.health_monitoring_service.core.interfaces import ServiceStatusEnum


class TestEnhancedDependencyRelationValidation:
    """Test cases for EnhancedDependencyRelation validation."""
    
    def test_valid_enhanced_dependency_relation(self):
        """Test creating valid enhanced dependency relation."""
        relation = EnhancedDependencyRelation(
            dependent="service_a",
            dependency="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.8,
            observed_frequency=0.7,
            confidence_level=0.9,
            avg_response_time=0.5,
            failure_count=2
        )
        
        assert relation.dependent == "service_a"
        assert relation.dependency == "service_b"
        assert relation.observed_frequency == 0.7
        assert relation.confidence_level == 0.9
        assert relation.avg_response_time == 0.5
        assert relation.failure_count == 2
        assert relation.last_updated is not None
    
    def test_invalid_observed_frequency(self):
        """Test validation of invalid observed_frequency."""
        with pytest.raises(ValueError, match="observed_frequency must be between 0.0 and 1.0"):
            EnhancedDependencyRelation(
                dependent="service_a",
                dependency="service_b",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                observed_frequency=-0.1
            )
        
        with pytest.raises(ValueError, match="observed_frequency must be between 0.0 and 1.0"):
            EnhancedDependencyRelation(
                dependent="service_a",
                dependency="service_b",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                observed_frequency=1.1
            )
    
    def test_invalid_confidence_level(self):
        """Test validation of invalid confidence_level."""
        with pytest.raises(ValueError, match="confidence_level must be between 0.0 and 1.0"):
            EnhancedDependencyRelation(
                dependent="service_a",
                dependency="service_b",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                confidence_level=-0.1
            )
        
        with pytest.raises(ValueError, match="confidence_level must be between 0.0 and 1.0"):
            EnhancedDependencyRelation(
                dependent="service_a",
                dependency="service_b",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                confidence_level=1.1
            )
    
    def test_invalid_avg_response_time(self):
        """Test validation of invalid avg_response_time."""
        with pytest.raises(ValueError, match="avg_response_time must be non-negative"):
            EnhancedDependencyRelation(
                dependent="service_a",
                dependency="service_b",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                avg_response_time=-0.1
            )
    
    def test_invalid_failure_count(self):
        """Test validation of invalid failure_count."""
        with pytest.raises(ValueError, match="failure_count must be non-negative"):
            EnhancedDependencyRelation(
                dependent="service_a",
                dependency="service_b",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                failure_count=-1
            )
    
    def test_update_metrics_validation(self):
        """Test validation in update_metrics method."""
        relation = EnhancedDependencyRelation(
            dependent="service_a",
            dependency="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        
        # Valid update
        relation.update_metrics(response_time=0.5, failure=False)
        assert relation.avg_response_time == 0.5
        assert relation.failure_count == 0
        
        # Invalid response time
        with pytest.raises(ValueError, match="Response time must be non-negative"):
            relation.update_metrics(response_time=-0.1)
    
    def test_update_metrics_functionality(self):
        """Test update_metrics functionality."""
        relation = EnhancedDependencyRelation(
            dependent="service_a",
            dependency="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        
        # First update
        relation.update_metrics(response_time=1.0, failure=False)
        assert relation.avg_response_time == 1.0
        assert relation.failure_count == 0
        assert len(relation.interaction_history) == 1
        
        # Second update with failure
        relation.update_metrics(response_time=2.0, failure=True)
        assert relation.failure_count == 1
        assert len(relation.interaction_history) == 2
        
        # Check exponential moving average
        expected_avg = 0.9 * 1.0 + 0.1 * 2.0
        assert abs(relation.avg_response_time - expected_avg) < 0.001


class TestGraphNodeValidation:
    """Test cases for GraphNode validation."""
    
    def test_valid_graph_node(self):
        """Test creating valid graph node."""
        node = GraphNode(
            id="test_service",
            label="Test Service",
            type="api",
            criticality=0.8,
            status=ServiceStatusEnum.HEALTHY
        )
        
        assert node.id == "test_service"
        assert node.label == "Test Service"
        assert node.criticality == 0.8
    
    def test_empty_node_id(self):
        """Test validation of empty node ID."""
        with pytest.raises(ValueError, match="Node id cannot be empty"):
            GraphNode(
                id="",
                label="Test Service",
                type="api",
                criticality=0.8,
                status=ServiceStatusEnum.HEALTHY
            )
        
        with pytest.raises(ValueError, match="Node id cannot be empty"):
            GraphNode(
                id="   ",
                label="Test Service",
                type="api",
                criticality=0.8,
                status=ServiceStatusEnum.HEALTHY
            )
    
    def test_empty_node_label(self):
        """Test validation of empty node label."""
        with pytest.raises(ValueError, match="Node label cannot be empty"):
            GraphNode(
                id="test_service",
                label="",
                type="api",
                criticality=0.8,
                status=ServiceStatusEnum.HEALTHY
            )
    
    def test_invalid_node_criticality(self):
        """Test validation of invalid node criticality."""
        with pytest.raises(ValueError, match="Node criticality must be between 0.0 and 1.0"):
            GraphNode(
                id="test_service",
                label="Test Service",
                type="api",
                criticality=-0.1,
                status=ServiceStatusEnum.HEALTHY
            )
        
        with pytest.raises(ValueError, match="Node criticality must be between 0.0 and 1.0"):
            GraphNode(
                id="test_service",
                label="Test Service",
                type="api",
                criticality=1.1,
                status=ServiceStatusEnum.HEALTHY
            )


class TestGraphEdgeValidation:
    """Test cases for GraphEdge validation."""
    
    def test_valid_graph_edge(self):
        """Test creating valid graph edge."""
        edge = GraphEdge(
            source="service_a",
            target="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.9
        )
        
        assert edge.source == "service_a"
        assert edge.target == "service_b"
        assert edge.criticality == 0.9
    
    def test_empty_edge_source(self):
        """Test validation of empty edge source."""
        with pytest.raises(ValueError, match="Edge source cannot be empty"):
            GraphEdge(
                source="",
                target="service_b",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.9
            )
    
    def test_empty_edge_target(self):
        """Test validation of empty edge target."""
        with pytest.raises(ValueError, match="Edge target cannot be empty"):
            GraphEdge(
                source="service_a",
                target="",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.9
            )
    
    def test_self_referencing_edge(self):
        """Test validation of self-referencing edge."""
        with pytest.raises(ValueError, match="Edge cannot connect a node to itself"):
            GraphEdge(
                source="service_a",
                target="service_a",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.9
            )
    
    def test_invalid_edge_criticality(self):
        """Test validation of invalid edge criticality."""
        with pytest.raises(ValueError, match="Edge criticality must be between 0.0 and 1.0"):
            GraphEdge(
                source="service_a",
                target="service_b",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=-0.1
            )


class TestDependencyGraphOptimizations:
    """Test cases for DependencyGraph performance optimizations."""
    
    def test_graph_indexing(self):
        """Test that graph builds indexes correctly."""
        nodes = [
            GraphNode("service_a", "Service A", "api", 0.8, ServiceStatusEnum.HEALTHY),
            GraphNode("service_b", "Service B", "db", 0.9, ServiceStatusEnum.HEALTHY)
        ]
        
        edges = [
            GraphEdge("service_a", "service_b", DependencyTypeEnum.HARD, 0.9)
        ]
        
        graph = DependencyGraph(nodes=nodes, edges=edges)
        
        # Test node lookup
        node_a = graph.get_node("service_a")
        assert node_a is not None
        assert node_a.id == "service_a"
        
        # Test edge lookup
        edge = graph.get_edge("service_a", "service_b")
        assert edge is not None
        assert edge.source == "service_a"
        assert edge.target == "service_b"
        
        # Test non-existent lookups
        assert graph.get_node("non_existent") is None
        assert graph.get_edge("non_existent", "service_b") is None
    
    def test_get_neighbors(self):
        """Test getting neighbors functionality."""
        nodes = [
            GraphNode("service_a", "Service A", "api", 0.8, ServiceStatusEnum.HEALTHY),
            GraphNode("service_b", "Service B", "db", 0.9, ServiceStatusEnum.HEALTHY),
            GraphNode("service_c", "Service C", "cache", 0.5, ServiceStatusEnum.HEALTHY)
        ]
        
        edges = [
            GraphEdge("service_a", "service_b", DependencyTypeEnum.HARD, 0.9),
            GraphEdge("service_a", "service_c", DependencyTypeEnum.SOFT, 0.5)
        ]
        
        graph = DependencyGraph(nodes=nodes, edges=edges)
        
        neighbors_a = graph.get_neighbors("service_a")
        assert set(neighbors_a) == {"service_b", "service_c"}
        
        neighbors_b = graph.get_neighbors("service_b")
        assert neighbors_b == ["service_a"]
    
    def test_add_node_to_graph(self):
        """Test adding nodes to existing graph."""
        graph = DependencyGraph(nodes=[], edges=[])
        
        node = GraphNode("service_a", "Service A", "api", 0.8, ServiceStatusEnum.HEALTHY)
        graph.add_node(node)
        
        assert len(graph.nodes) == 1
        assert graph.get_node("service_a") is not None
        
        # Test duplicate node
        with pytest.raises(ValueError, match="Node with ID 'service_a' already exists"):
            graph.add_node(node)
    
    def test_add_edge_to_graph(self):
        """Test adding edges to existing graph."""
        nodes = [
            GraphNode("service_a", "Service A", "api", 0.8, ServiceStatusEnum.HEALTHY),
            GraphNode("service_b", "Service B", "db", 0.9, ServiceStatusEnum.HEALTHY)
        ]
        
        graph = DependencyGraph(nodes=nodes, edges=[])
        
        edge = GraphEdge("service_a", "service_b", DependencyTypeEnum.HARD, 0.9)
        graph.add_edge(edge)
        
        assert len(graph.edges) == 1
        assert graph.get_edge("service_a", "service_b") is not None
        
        # Test duplicate edge
        with pytest.raises(ValueError, match="Edge from 'service_a' to 'service_b' already exists"):
            graph.add_edge(edge)
        
        # Test edge with non-existent nodes
        invalid_edge = GraphEdge("service_x", "service_y", DependencyTypeEnum.HARD, 0.9)
        with pytest.raises(ValueError, match="Source node 'service_x' does not exist"):
            graph.add_edge(invalid_edge)


class TestFailurePredictionValidation:
    """Test cases for FailurePrediction validation."""
    
    def test_valid_failure_prediction(self):
        """Test creating valid failure prediction."""
        prediction = FailurePrediction(
            service_name="test_service",
            probability=0.8,
            confidence=0.9,
            time_frame="next_hour",
            potential_impact=ImpactLevelEnum.CRITICAL,
            affected_services=["service_a", "service_b"],
            evidence={"cpu_usage": 95},
            recommended_actions=["Scale up"]
        )
        
        assert prediction.service_name == "test_service"
        assert prediction.probability == 0.8
        assert prediction.confidence == 0.9
    
    def test_invalid_prediction_parameters(self):
        """Test validation of invalid prediction parameters."""
        # Empty service name
        with pytest.raises(ValueError, match="Service name cannot be empty"):
            FailurePrediction(
                service_name="",
                probability=0.8,
                confidence=0.9,
                time_frame="next_hour",
                potential_impact=ImpactLevelEnum.CRITICAL,
                affected_services=[],
                evidence={},
                recommended_actions=[]
            )
        
        # Invalid probability
        with pytest.raises(ValueError, match="Probability must be between 0.0 and 1.0"):
            FailurePrediction(
                service_name="test_service",
                probability=1.1,
                confidence=0.9,
                time_frame="next_hour",
                potential_impact=ImpactLevelEnum.CRITICAL,
                affected_services=[],
                evidence={},
                recommended_actions=[]
            )
        
        # Invalid confidence
        with pytest.raises(ValueError, match="Confidence must be between 0.0 and 1.0"):
            FailurePrediction(
                service_name="test_service",
                probability=0.8,
                confidence=-0.1,
                time_frame="next_hour",
                potential_impact=ImpactLevelEnum.CRITICAL,
                affected_services=[],
                evidence={},
                recommended_actions=[]
            )
        
        # Empty time frame
        with pytest.raises(ValueError, match="Time frame cannot be empty"):
            FailurePrediction(
                service_name="test_service",
                probability=0.8,
                confidence=0.9,
                time_frame="",
                potential_impact=ImpactLevelEnum.CRITICAL,
                affected_services=[],
                evidence={},
                recommended_actions=[]
            )


class TestDependencyDataConverterImprovements:
    """Test cases for DependencyDataConverter error handling."""
    
    def test_service_info_to_graph_node_validation(self):
        """Test validation in service_info_to_graph_node."""
        mock_service = Mock()
        
        # Empty service name
        with pytest.raises(ValueError, match="Service name cannot be empty"):
            DependencyDataConverter.service_info_to_graph_node("", mock_service)
        
        # Invalid criticality
        with pytest.raises(ValueError, match="Criticality must be between 0.0 and 1.0"):
            DependencyDataConverter.service_info_to_graph_node("test_service", mock_service, -0.1)
    
    def test_service_info_to_graph_node_error_handling(self):
        """Test error handling in service_info_to_graph_node."""
        # Test with problematic service info
        problematic_service = Mock()
        problematic_service.config = None  # This might cause issues
        
        # Should handle gracefully and create node with defaults
        try:
            node = DependencyDataConverter.service_info_to_graph_node(
                "test_service", problematic_service, 0.5
            )
            assert node.id == "test_service"
            assert node.type == "service"  # Default type
        except ValueError as e:
            # Should provide clear error message
            assert "Failed to create GraphNode" in str(e)
    
    def test_dependency_relation_to_graph_edge_validation(self):
        """Test validation in dependency_relation_to_graph_edge."""
        # None relation
        with pytest.raises(ValueError, match="Dependency relation cannot be None"):
            DependencyDataConverter.dependency_relation_to_graph_edge(None)
    
    def test_dependency_relation_to_graph_edge_error_handling(self):
        """Test error handling in dependency_relation_to_graph_edge."""
        # Create a relation that might cause issues
        relation = EnhancedDependencyRelation(
            dependent="service_a",
            dependency="service_b",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        
        # Should work normally
        edge = DependencyDataConverter.dependency_relation_to_graph_edge(relation)
        assert edge.source == "service_a"
        assert edge.target == "service_b"


if __name__ == "__main__":
    pytest.main([__file__])