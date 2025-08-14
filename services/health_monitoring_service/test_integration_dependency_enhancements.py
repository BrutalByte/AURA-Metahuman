"""
Integration tests for dependency manager enhancements.

Tests the integration of all enhanced dependency management components including
visualization, configuration, prediction, simulation, and adaptive learning.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
import os
import json
import tempfile
import shutil
from datetime import datetime, timedelta

from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.dependency_visualizer import DependencyVisualizer
from core.dependency_config_manager import DependencyConfigManager
from core.predictive_analysis_engine import PredictiveAnalysisEngine
from core.simulation_engine import SimulationEngine
from core.adaptive_learning_module import AdaptiveLearningModule
from core.service_registry import ServiceRegistry, ServiceInfo, ServiceConfig
from core.dependency_manager import DependencyTypeEnum, ImpactLevelEnum
from core.interfaces import ServiceStatusEnum, FailureTypeEnum, FailureContext


class TestDependencyEnhancementsIntegration:
    """Integration test cases for dependency manager enhancements."""
    
    @pytest.fixture
    def temp_config_dir(self):
        """Create a temporary config directory."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    async def service_registry(self):
        """Create a service registry with test data."""
        registry = ServiceRegistry()
        await registry.initialize()
        
        # Add some test services
        test_services = [
            ServiceConfig(
                name="web_server",
                address="web_server",
                port=8080,
                critical=True,
                dependencies=["database", "cache"],
                metadata={"type": "gateway", "criticality": 0.9}
            ),
            ServiceConfig(
                name="api_service",
                address="api_service",
                port=8081,
                critical=False,
                dependencies=["database"],
                metadata={"type": "api", "criticality": 0.7}
            ),
            ServiceConfig(
                name="database",
                address="database",
                port=5432,
                critical=True,
                dependencies=[],
                metadata={"type": "database", "criticality": 0.8}
            ),
            ServiceConfig(
                name="cache",
                address="cache",
                port=6379,
                critical=False,
                dependencies=[],
                metadata={"type": "cache", "criticality": 0.4}
            ),
            ServiceConfig(
                name="auth_service",
                address="auth_service",
                port=8082,
                critical=False,
                dependencies=["database"],
                metadata={"type": "auth", "criticality": 0.6}
            )
        ]
        
        for service_config in test_services:
            await registry.register_service(service_config)
        
        return registry
    
    @pytest.fixture
    async def integrated_system(self, service_registry, temp_config_dir):
        """Create an integrated system with all components."""
        # Initialize enhanced dependency manager
        enhanced_dep_manager = EnhancedDependencyManager(service_registry)
        
        # Override config paths to use temp directory
        enhanced_dep_manager.config_path = os.path.join(temp_config_dir, "dependency_manager.json")
        
        await enhanced_dep_manager.initialize()
        
        # Initialize visualizer
        visualizer = DependencyVisualizer(enhanced_dep_manager)
        
        # Initialize config manager
        config_manager = DependencyConfigManager(enhanced_dep_manager)
        config_manager.config_dir = temp_config_dir
        config_manager.config_file = os.path.join(temp_config_dir, "dependency_config.json")
        config_manager.backup_dir = os.path.join(temp_config_dir, "backups")
        await config_manager.initialize()
        
        # Initialize predictive analysis engine
        prediction_engine = PredictiveAnalysisEngine(enhanced_dep_manager)
        prediction_engine.prediction_confidence_threshold = 0.5  # Lower for testing
        prediction_engine.min_data_points = 3  # Lower for testing
        await prediction_engine.initialize()
        
        # Initialize simulation engine
        simulation_engine = SimulationEngine(enhanced_dep_manager)
        simulation_engine.max_simulation_scenarios = 5  # Lower for testing
        await simulation_engine.initialize()
        
        # Initialize adaptive learning module
        learning_module = AdaptiveLearningModule(enhanced_dep_manager)
        learning_module.suggestion_confidence_threshold = 0.6  # Lower for testing
        learning_module.min_interaction_count = 3  # Lower for testing
        await learning_module.initialize()
        
        return {
            "enhanced_dep_manager": enhanced_dep_manager,
            "visualizer": visualizer,
            "config_manager": config_manager,
            "prediction_engine": prediction_engine,
            "simulation_engine": simulation_engine,
            "learning_module": learning_module,
            "service_registry": service_registry
        }
    
    @pytest.mark.asyncio
    async def test_complete_workflow(self, integrated_system):
        """Test a complete workflow using all components."""
        components = integrated_system
        
        # Step 1: Visualize initial dependency graph
        graph = await components["visualizer"].generate_graph_data()
        assert len(graph.nodes) == 5  # 5 test services
        assert len(graph.edges) > 0  # Should have dependency edges
        
        # Generate Mermaid diagram
        mermaid = await components["visualizer"].generate_mermaid_diagram()
        assert "graph TD" in mermaid
        assert "web_server" in mermaid
        assert "database" in mermaid
        
        # Step 2: Add a new dependency using config manager
        result = await components["config_manager"].add_dependency(
            dependent="auth_service",
            dependency="cache",
            dep_type=DependencyTypeEnum.OPTIONAL,
            criticality=0.3
        )
        assert result is True
        
        # Verify the dependency was added
        relation = await components["enhanced_dep_manager"].get_dependency_relation(
            "auth_service", "cache"
        )
        assert relation is not None
        assert relation.dependency_type == DependencyTypeEnum.OPTIONAL
        assert relation.criticality == 0.3
        
        # Step 3: Record some service interactions for learning
        for i in range(5):
            await components["learning_module"].record_service_interaction(
                source_service="web_server",
                target_service="auth_service",
                success=True,
                response_time=0.05
            )
        
        # Step 4: Analyze interaction patterns
        patterns = await components["learning_module"].analyze_interaction_patterns()
        assert "web_server:auth_service" in patterns
        
        # Step 5: Generate dependency suggestions
        suggestions = await components["learning_module"].generate_dependency_suggestions()
        assert len(suggestions) > 0
        
        # Find suggestion for web_server -> auth_service
        auth_suggestion = next(
            (s for s in suggestions if s.dependent == "web_server" and s.dependency == "auth_service"),
            None
        )
        assert auth_suggestion is not None
        assert auth_suggestion.action == "add"
        
        # Step 6: Approve the suggestion
        result = await components["learning_module"].approve_suggestion(auth_suggestion.suggestion_id)
        assert result is True
        
        # Verify the dependency was added
        relation = await components["enhanced_dep_manager"].get_dependency_relation(
            "web_server", "auth_service"
        )
        assert relation is not None
        
        # Step 7: Add some health data for prediction
        for i in range(5):
            await components["prediction_engine"].record_service_health(
                service_name="database",
                status=ServiceStatusEnum.DEGRADED,
                metrics={"cpu_usage": 85, "memory_usage": 90, "response_time": 0.2}
            )
        
        # Step 8: Generate failure predictions
        predictions = await components["prediction_engine"].analyze_all_services()
        assert len(predictions) > 0
        
        # Should have prediction for database due to degraded status
        assert "database" in predictions
        db_prediction = predictions["database"]
        assert db_prediction.service_name == "database"
        assert db_prediction.probability > 0.5
        
        # Step 9: Run a failure simulation
        model = await components["simulation_engine"].create_simulation_model()
        simulation_result = await components["simulation_engine"].simulate_service_failure(
            simulation_model=model,
            failed_services=["database"],
            scenario_name="test_database_failure"
        )
        
        assert simulation_result.scenario_name == "test_database_failure"
        assert "database" in simulation_result.failed_services
        assert len(simulation_result.affected_services) > 0
        
        # web_server and api_service should be affected (hard dependencies on database)
        assert "web_server" in simulation_result.affected_services
        assert "api_service" in simulation_result.affected_services
        assert simulation_result.affected_services["web_server"] == ImpactLevelEnum.CRITICAL
        assert simulation_result.affected_services["api_service"] == ImpactLevelEnum.CRITICAL
        
        # Step 10: Generate simulation report
        report = await components["simulation_engine"].generate_simulation_report(simulation_result)
        assert "scenario_name" in report
        assert "summary" in report
        assert "impact_analysis" in report
        assert "recommendations" in report
        
        # Step 11: Generate risk assessment
        risk_assessment = await components["prediction_engine"].generate_risk_assessment()
        assert "overall_risk" in risk_assessment
        assert "service_risk_scores" in risk_assessment
        assert "high_risk_services" in risk_assessment
        
        # Step 12: Get recommended actions
        recommendations = await components["prediction_engine"].get_recommended_actions(risk_assessment)
        assert len(recommendations) > 0
        assert all("action" in rec for rec in recommendations)
        assert all("priority" in rec for rec in recommendations)
        
        # Step 13: Update dependency configuration
        result = await components["config_manager"].update_criticality(
            dependent="web_server",
            dependency="cache",
            criticality=0.6  # Increase from 0.4
        )
        assert result is True
        
        # Verify the update
        relation = await components["enhanced_dep_manager"].get_dependency_relation(
            "web_server", "cache"
        )
        assert relation is not None
        assert relation.criticality == 0.6
        
        # Step 14: Get final dependency statistics
        stats = await components["enhanced_dep_manager"].get_dependency_statistics()
        assert "total_services" in stats
        assert "total_dependencies" in stats
        assert stats["total_services"] == 5
        assert stats["total_dependencies"] > 0
    
    @pytest.mark.asyncio
    async def test_error_handling_integration(self, integrated_system):
        """Test error handling across integrated components."""
        components = integrated_system
        
        # Test invalid dependency type
        with pytest.raises(Exception):
            await components["config_manager"].add_dependency(
                dependent="web_server",
                dependency="nonexistent_service",
                dep_type=DependencyTypeEnum.HARD,
                criticality=0.8
            )
        
        # Test invalid criticality
        result = await components["config_manager"].update_criticality(
            dependent="web_server",
            dependency="database",
            criticality=1.5  # Invalid - should be between 0.0 and 1.0
        )
        assert result is False
        
        # Test simulation with invalid services
        model = await components["simulation_engine"].create_simulation_model()
        
        # This should still work but ignore invalid services
        result = await components["simulation_engine"].simulate_service_failure(
            simulation_model=model,
            failed_services=["database", "nonexistent_service"],
            scenario_name="test_invalid_service"
        )
        
        # Should still simulate database failure
        assert "database" in result.failed_services
        assert len(result.affected_services) > 0
    
    @pytest.mark.asyncio
    async def test_configuration_persistence(self, integrated_system):
        """Test that configuration changes persist across restarts."""
        components = integrated_system
        
        # Add a dependency
        await components["config_manager"].add_dependency(
            dependent="api_service",
            dependency="cache",
            dep_type=DependencyTypeEnum.SOFT,
            criticality=0.5
        )
        
        # Create a new config manager instance (simulating restart)
        new_config_manager = DependencyConfigManager(components["enhanced_dep_manager"])
        new_config_manager.config_dir = components["config_manager"].config_dir
        new_config_manager.config_file = components["config_manager"].config_file
        new_config_manager.backup_dir = components["config_manager"].backup_dir
        await new_config_manager.initialize()
        
        # Verify the dependency still exists
        relation = await components["enhanced_dep_manager"].get_dependency_relation(
            "api_service", "cache"
        )
        assert relation is not None
        assert relation.dependency_type == DependencyTypeEnum.SOFT
        assert relation.criticality == 0.5
    
    @pytest.mark.asyncio
    async def test_cascade_failure_analysis(self, integrated_system):
        """Test cascade failure analysis across components."""
        components = integrated_system
        
        # Create a more complex dependency chain
        await components["config_manager"].add_dependency(
            dependent="frontend",
            dependency="web_server",
            dep_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        
        # Register the frontend service
        frontend_config = ServiceConfig(
            name="frontend",
            address="frontend",
            port=3000,
            critical=False,
            dependencies=["web_server"],
            metadata={"type": "frontend", "criticality": 0.5}
        )
        await components["service_registry"].register_service(frontend_config)
        
        # Reinitialize to pick up the new service
        await components["enhanced_dep_manager"].initialize()
        
        # Simulate database failure (should cascade to web_server, then frontend)
        model = await components["simulation_engine"].create_simulation_model()
        result = await components["simulation_engine"].simulate_cascade_failure(
            simulation_model=model,
            initial_failure="database"
        )
        
        # Check cascade path
        assert len(result.cascade_path) >= 3  # database -> web_server/api_service -> frontend
        assert result.cascade_path[0] == ["database"]
        assert "web_server" in result.cascade_path[1]
        assert "api_service" in result.cascade_path[1]
        
        # Check that frontend is affected
        assert "frontend" in result.affected_services
        
        # Predict cascade failures
        cascade_prediction = await components["prediction_engine"].predict_cascade_failures("database")
        assert "initial_service" in cascade_prediction
        assert cascade_prediction["initial_service"] == "database"
        assert "cascade_path" in cascade_prediction
        assert len(cascade_prediction["cascade_path"]) > 1
    
    @pytest.mark.asyncio
    async def test_adaptive_learning_workflow(self, integrated_system):
        """Test the complete adaptive learning workflow."""
        components = integrated_system
        
        # Record interactions over time
        for i in range(10):
            # High frequency interaction
            await components["learning_module"].record_service_interaction(
                source_service="web_server",
                target_service="auth_service",
                success=True,
                response_time=0.05
            )
            
            # Low frequency interaction
            if i % 5 == 0:
                await components["learning_module"].record_service_interaction(
                    source_service="api_service",
                    target_service="cache",
                    success=True,
                    response_time=0.02
                )
        
        # Record some failures for correlation analysis
        base_time = datetime.now()
        for i in range(3):
            await components["learning_module"].record_service_failure(
                "database",
                base_time - timedelta(hours=i*2)
            )
            await components["learning_module"].record_service_failure(
                "web_server",
                base_time - timedelta(hours=i*2, minutes=1)  # Close to database failures
            )
        
        # Generate suggestions
        suggestions = await components["learning_module"].generate_dependency_suggestions()
        assert len(suggestions) > 0
        
        # Should suggest adding web_server -> auth_service (high frequency)
        auth_suggestion = next(
            (s for s in suggestions if s.dependent == "web_server" and s.dependency == "auth_service"),
            None
        )
        assert auth_suggestion is not None
        assert auth_suggestion.action == "add"
        assert auth_suggestion.confidence >= components["learning_module"].suggestion_confidence_threshold
        
        # Should suggest correlation-based dependency
        correlation_suggestion = next(
            (s for s in suggestions if "correlation_ratio" in s.evidence),
            None
        )
        assert correlation_suggestion is not None
        
        # Test suggestion approval workflow
        pending_suggestions = await components["learning_module"].get_dependency_suggestions("pending")
        assert len(pending_suggestions) > 0
        
        # Approve one suggestion
        suggestion_to_approve = pending_suggestions[0]
        result = await components["learning_module"].approve_suggestion(suggestion_to_approve.suggestion_id)
        assert result is True
        
        # Verify it was applied
        updated_suggestion = await components["learning_module"].get_dependency_suggestion(
            suggestion_to_approve.suggestion_id
        )
        assert updated_suggestion.status == "approved"
        
        # Reject another suggestion
        if len(pending_suggestions) > 1:
            suggestion_to_reject = pending_suggestions[1]
            result = await components["learning_module"].reject_suggestion(suggestion_to_reject.suggestion_id)
            assert result is True
            
            updated_suggestion = await components["learning_module"].get_dependency_suggestion(
                suggestion_to_reject.suggestion_id
            )
            assert updated_suggestion.status == "rejected"
        
        # Get learning statistics
        stats = await components["learning_module"].get_learning_statistics()
        assert "pattern_counts" in stats
        assert "suggestion_counts" in stats
        assert stats["pattern_counts"]["total"] > 0
        assert stats["suggestion_counts"]["total"] > 0


if __name__ == "__main__":
    pytest.main([__file__])