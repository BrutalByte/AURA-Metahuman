"""
Unit tests for EnhancedDependencyManager.

Tests the enhanced dependency management features including visualization,
dynamic configuration, prediction, simulation, and adaptive learning.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta

from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.enhanced_dependency_models import (
    EnhancedDependencyRelation,
    GraphNode,
    GraphEdge,
    DependencyGraph,
    FailurePrediction,
    SimulationResult,
    DependencySuggestion
)
from core.dependency_manager import (
    DependencyTypeEnum,
    ImpactLevelEnum
)
from core.interfaces import (
    FailureContext,
    FailureTypeEnum,
    ServiceStatusEnum
)
from core.service_registry import ServiceRegistry, ServiceInfo, ServiceConfig


class TestEnhancedDependencyManager:
    """Test cases for EnhancedDependencyManager."""
    
    @pytest.fixture
    def mock_service_registry(self):
        """Mock service registry."""
        registry = AsyncMock(spec=ServiceRegistry)
        
        # Mock service data
        services = {
            "web_server": Mock(
                config=Mock(
                    name="web_server",
                    dependencies=["database", "cache"],
                    critical=True,
                    metadata={"criticality": 0.9, "type": "gateway"}
                ),
                status=ServiceStatusEnum.HEALTHY,
                last_check=datetime.now(),
                consecutive_failures=0,
                recovery_in_progress=False
            ),
            "database": Mock(
                config=Mock(
                    name="database",
                    dependencies=[],
                    critical=True,
                    metadata={"criticality": 0.8, "type": "database"}
                ),
                status=ServiceStatusEnum.HEALTHY,
                last_check=datetime.now(),
                consecutive_failures=0,
                recovery_in_progress=False
            ),
            "cache": Mock(
                config=Mock(
                    name="cache",
                    dependencies=[],
                    critical=False,
                    metadata={"criticality": 0.4, "type": "cache"}
                ),
                status=ServiceStatusEnum.HEALTHY,
                last_check=datetime.now(),
                consecutive_failures=0,
                recovery_in_progress=False
            ),
            "api_service": Mock(
                config=Mock(
                    name="api_service",
                    dependencies=["database"],
                    critical=False,
                    metadata={"criticality": 0.6, "type": "api"}
                ),
                status=ServiceStatusEnum.HEALTHY,
                last_check=datetime.now(),
                consecutive_failures=0,
                recovery_in_progress=False
            )
        }
        
        registry.get_all_services.return_value = services
        registry.get_dependencies.side_effect = lambda service: {
            "web_server": {"database", "cache"},
            "database": set(),
            "cache": set(),
            "api_service": {"database"}
        }.get(service, set())
        
        registry.get_dependents.side_effect = lambda service: {
            "database": {"web_server", "api_service"},
            "cache": {"web_server"},
            "web_server": set(),
            "api_service": set()
        }.get(service, set())
        
        registry.get_recovery_order.return_value = ["database", "cache", "web_server", "api_service"]
        registry.validate_configuration.return_value = []
        
        return registry
    
    @pytest.fixture
    def enhanced_dependency_manager(self, mock_service_registry):
        """Create EnhancedDependencyManager instance."""
        return EnhancedDependencyManager(mock_service_registry)
    
    @pytest.mark.asyncio
    async def test_initialize(self, enhanced_dependency_manager):
        """Test enhanced dependency manager initialization."""
        await enhanced_dependency_manager.initialize()
        
        # Check that enhanced dependency relations were created
        assert len(enhanced_dependency_manager._enhanced_dependency_relations) > 0
        
        # Check that service criticality was calculated
        assert len(enhanced_dependency_manager._service_criticality) > 0
        assert "web_server" in enhanced_dependency_manager._service_criticality
        assert "database" in enhanced_dependency_manager._service_criticality
    
    @pytest.mark.asyncio
    async def test_get_dependency_graph(self, enhanced_dependency_manager):
        """Test dependency graph generation."""
        await enhanced_dependency_manager.initialize()
        
        graph = await enhanced_dependency_manager.get_dependency_graph()
        
        # Check graph structure
        assert isinstance(graph, DependencyGraph)
        assert len(graph.nodes) > 0
        assert len(graph.edges) > 0
        
        # Check node properties
        web_server_node = next((node for node in graph.nodes if node.id == "web_server"), None)
        assert web_server_node is not None
        assert web_server_node.type == "gateway"
        assert web_server_node.criticality > 0.8
        
        # Check edge properties
        web_db_edge = next((edge for edge in graph.edges 
                          if edge.source == "web_server" and edge.target == "database"), None)
        assert web_db_edge is not None
        assert web_db_edge.dependency_type == DependencyTypeEnum.HARD
    
    @pytest.mark.asyncio
    async def test_update_dependency_relation(self, enhanced_dependency_manager):
        """Test updating a dependency relation."""
        await enhanced_dependency_manager.initialize()
        
        # Update web_server -> cache dependency to SOFT
        result = await enhanced_dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="cache",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.3
        )
        
        assert result is True
        
        # Verify the update
        relation = await enhanced_dependency_manager.get_dependency_relation("web_server", "cache")
        assert relation is not None
        assert relation.dependency_type == DependencyTypeEnum.SOFT
        assert relation.criticality == 0.3
    
    @pytest.mark.asyncio
    async def test_add_dependency_relation(self, enhanced_dependency_manager):
        """Test adding a new dependency relation."""
        await enhanced_dependency_manager.initialize()
        
        # Add a new dependency
        result = await enhanced_dependency_manager.add_dependency_relation(
            dependent="api_service",
            dependency="cache",
            relation_type=DependencyTypeEnum.OPTIONAL,
            criticality=0.2
        )
        
        assert result is True
        
        # Verify the addition
        relation = await enhanced_dependency_manager.get_dependency_relation("api_service", "cache")
        assert relation is not None
        assert relation.dependency_type == DependencyTypeEnum.OPTIONAL
        assert relation.criticality == 0.2
    
    @pytest.mark.asyncio
    async def test_remove_dependency_relation(self, enhanced_dependency_manager):
        """Test removing a dependency relation."""
        await enhanced_dependency_manager.initialize()
        
        # First ensure the relation exists
        relation = await enhanced_dependency_manager.get_dependency_relation("web_server", "cache")
        assert relation is not None
        
        # Remove the dependency
        result = await enhanced_dependency_manager.remove_dependency_relation(
            dependent="web_server",
            dependency="cache"
        )
        
        assert result is True
        
        # Verify the removal
        relation = await enhanced_dependency_manager.get_dependency_relation("web_server", "cache")
        assert relation is None
    
    @pytest.mark.asyncio
    async def test_record_dependency_interaction(self, enhanced_dependency_manager):
        """Test recording dependency interactions."""
        await enhanced_dependency_manager.initialize()
        
        # Record a successful interaction
        await enhanced_dependency_manager.record_dependency_interaction(
            dependent="web_server",
            dependency="database",
            response_time=0.05,
            failure=False
        )
        
        # Record a failed interaction
        await enhanced_dependency_manager.record_dependency_interaction(
            dependent="web_server",
            dependency="database",
            failure=True
        )
        
        # Verify the metrics were updated
        relation = await enhanced_dependency_manager.get_dependency_relation("web_server", "database")
        assert relation is not None
        assert relation.failure_count == 1
        assert relation.avg_response_time is not None
        assert len(relation.interaction_history) == 2
    
    @pytest.mark.asyncio
    async def test_predict_failure_impacts(self, enhanced_dependency_manager):
        """Test failure impact prediction."""
        await enhanced_dependency_manager.initialize()
        
        # Mock the failure probability calculation to ensure predictions are generated
        enhanced_dependency_manager._calculate_failure_probability = AsyncMock(return_value=0.8)
        
        predictions = await enhanced_dependency_manager.predict_failure_impacts(["database"])
        
        assert "database" in predictions
        prediction = predictions["database"]
        assert isinstance(prediction, FailurePrediction)
        assert prediction.service_name == "database"
        assert prediction.probability >= 0.7
        assert len(prediction.affected_services) > 0
        assert len(prediction.recommended_actions) > 0
    
    @pytest.mark.asyncio
    async def test_simulate_failure(self, enhanced_dependency_manager):
        """Test failure simulation."""
        await enhanced_dependency_manager.initialize()
        
        result = await enhanced_dependency_manager.simulate_failure(
            failed_services=["database"],
            scenario_name="test_scenario"
        )
        
        assert isinstance(result, SimulationResult)
        assert result.scenario_name == "test_scenario"
        assert "database" in result.failed_services
        assert len(result.affected_services) > 0
        assert len(result.cascade_path) > 0
        assert "web_server" in result.affected_services
        
        # Verify the simulation was stored
        stored_result = await enhanced_dependency_manager.get_simulation_result("test_scenario")
        assert stored_result is not None
        assert stored_result.scenario_name == "test_scenario"
    
    @pytest.mark.asyncio
    async def test_compare_simulation_scenarios(self, enhanced_dependency_manager):
        """Test comparing simulation scenarios."""
        await enhanced_dependency_manager.initialize()
        
        # Create two simulation scenarios
        await enhanced_dependency_manager.simulate_failure(
            failed_services=["database"],
            scenario_name="database_failure"
        )
        
        await enhanced_dependency_manager.simulate_failure(
            failed_services=["cache"],
            scenario_name="cache_failure"
        )
        
        # Compare the scenarios
        comparison = await enhanced_dependency_manager.compare_simulation_scenarios(
            scenario_names=["database_failure", "cache_failure"]
        )
        
        assert "scenarios" in comparison
        assert "metrics_comparison" in comparison
        assert "affected_services_comparison" in comparison
        assert len(comparison["scenarios"]) == 2
        assert "database_failure" in comparison["scenarios"]
        assert "cache_failure" in comparison["scenarios"]
    
    @pytest.mark.asyncio
    async def test_generate_dependency_suggestions(self, enhanced_dependency_manager):
        """Test generating dependency suggestions."""
        await enhanced_dependency_manager.initialize()
        
        # Set up conditions for suggestions
        relation = await enhanced_dependency_manager.get_dependency_relation("web_server", "cache")
        if relation:
            relation.observed_frequency = 0.1  # Low frequency
            relation.failure_count = 10  # High failure count
        
        suggestions = await enhanced_dependency_manager.generate_dependency_suggestions()
        
        assert len(suggestions) > 0
        assert all(isinstance(suggestion, DependencySuggestion) for suggestion in suggestions)
        
        # Check for expected suggestion types
        has_downgrade = any(
            suggestion.current_type == DependencyTypeEnum.HARD and 
            suggestion.suggested_type == DependencyTypeEnum.SOFT
            for suggestion in suggestions
        )
        
        has_criticality_change = any(
            suggestion.current_criticality != suggestion.suggested_criticality
            for suggestion in suggestions
        )
        
        assert has_downgrade or has_criticality_change
    
    @pytest.mark.asyncio
    async def test_approve_dependency_suggestion(self, enhanced_dependency_manager):
        """Test approving a dependency suggestion."""
        await enhanced_dependency_manager.initialize()
        
        # Generate suggestions
        suggestions = await enhanced_dependency_manager.generate_dependency_suggestions()
        
        if suggestions:
            suggestion = suggestions[0]
            
            # Approve the suggestion
            result = await enhanced_dependency_manager.approve_dependency_suggestion(
                suggestion_id=suggestion.suggestion_id
            )
            
            assert result is True
            
            # Verify the suggestion was applied
            updated_suggestion = await enhanced_dependency_manager.get_dependency_suggestion(
                suggestion_id=suggestion.suggestion_id
            )
            
            assert updated_suggestion is not None
            assert updated_suggestion.status == "approved"
            
            # If it was a modification suggestion, verify the change
            if suggestion.action == "modify":
                relation = await enhanced_dependency_manager.get_dependency_relation(
                    suggestion.dependent, suggestion.dependency
                )
                
                if suggestion.suggested_type:
                    assert relation.dependency_type == suggestion.suggested_type
                
                if suggestion.suggested_criticality:
                    assert relation.criticality == suggestion.suggested_criticality
    
    @pytest.mark.asyncio
    async def test_generate_mermaid_diagram(self, enhanced_dependency_manager):
        """Test generating a Mermaid diagram."""
        await enhanced_dependency_manager.initialize()
        
        mermaid = await enhanced_dependency_manager.generate_mermaid_diagram()
        
        assert isinstance(mermaid, str)
        assert mermaid.startswith("graph TD")
        assert "web_server" in mermaid
        assert "database" in mermaid
        assert "cache" in mermaid
        
        # Check for node styling
        assert "style web_server" in mermaid
        
        # Check for edge connections
        assert "web_server" in mermaid and "database" in mermaid
        
        # Basic structure validation
        lines = mermaid.split("\n")
        assert len(lines) > 5  # Should have multiple lines


if __name__ == "__main__":
    pytest.main([__file__])