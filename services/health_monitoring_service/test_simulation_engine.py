"""
Unit tests for SimulationEngine.

Tests failure simulation, cascade analysis, and recovery planning.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
import os
import json
import tempfile
import shutil
from datetime import datetime, timedelta

from core.simulation_engine import SimulationEngine
from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.enhanced_dependency_models import (
    EnhancedDependencyRelation,
    SimulationResult
)
from core.dependency_manager import (
    DependencyTypeEnum,
    ImpactLevelEnum,
    RecoveryPlan
)
from core.interfaces import (
    ServiceStatusEnum,
    FailureTypeEnum,
    FailureContext
)


class TestSimulationEngine:
    """Test cases for SimulationEngine."""
    
    @pytest.fixture
    def mock_dependency_manager(self):
        """Create a mock dependency manager."""
        manager = AsyncMock(spec=EnhancedDependencyManager)
        
        # Mock dependency relations
        relations = {
            ("web_server", "database"): EnhancedDependencyRelation(
                dependent="web_server",
                dependency="database",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.9,
                fallback_strategy="read_only_mode",
                timeout_seconds=30.0
            ),
            ("web_server", "cache"): EnhancedDependencyRelation(
                dependent="web_server",
                dependency="cache",
                dependency_type=DependencyTypeEnum.SOFT,
                criticality=0.4,
                fallback_strategy="local_cache",
                timeout_seconds=5.0
            ),
            ("api_service", "database"): EnhancedDependencyRelation(
                dependent="api_service",
                dependency="database",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                fallback_strategy=None,
                timeout_seconds=20.0
            ),
            ("frontend", "api_service"): EnhancedDependencyRelation(
                dependent="frontend",
                dependency="api_service",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.7,
                fallback_strategy=None,
                timeout_seconds=15.0
            )
        }
        
        # Mock methods
        manager._enhanced_dependency_relations = relations
        manager.get_dependency_relation = AsyncMock(
            side_effect=lambda dependent, dependency: relations.get((dependent, dependency))
        )
        
        # Mock service registry
        manager.service_registry = AsyncMock()
        
        # Mock services
        services = {
            "web_server": Mock(
                config=Mock(dependencies=["database", "cache"]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "api_service": Mock(
                config=Mock(dependencies=["database"]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "database": Mock(
                config=Mock(dependencies=[]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "cache": Mock(
                config=Mock(dependencies=[]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "frontend": Mock(
                config=Mock(dependencies=["api_service"]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            )
        }
        
        manager.service_registry.get_all_services.return_value = services
        
        manager.service_registry.get_dependencies.side_effect = lambda service: {
            "web_server": {"database", "cache"},
            "api_service": {"database"},
            "database": set(),
            "cache": set(),
            "frontend": {"api_service"}
        }.get(service, set())
        
        manager.service_registry.get_dependents.side_effect = lambda service: {
            "database": {"web_server", "api_service"},
            "cache": {"web_server"},
            "web_server": set(),
            "api_service": {"frontend"},
            "frontend": set()
        }.get(service, set())
        
        # Mock service criticality
        manager._service_criticality = {
            "web_server": 0.9,
            "api_service": 0.7,
            "database": 0.8,
            "cache": 0.4,
            "frontend": 0.6
        }
        
        return manager
    
    @pytest.fixture
    def temp_config_dir(self):
        """Create a temporary config directory."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def simulation_engine(self, mock_dependency_manager):
        """Create a SimulationEngine instance."""
        engine = SimulationEngine(mock_dependency_manager)
        # Set lower thresholds for testing
        engine.max_cascade_depth = 5
        engine.max_simulation_scenarios = 5
        return engine
    
    @pytest.mark.asyncio
    async def test_initialize(self, simulation_engine):
        """Test initialization of the simulation engine."""
        await simulation_engine.initialize()
        
        # Check that simulation results were initialized
        assert isinstance(simulation_engine.simulation_results, dict)
        assert isinstance(simulation_engine.simulation_models, dict)
    
    @pytest.mark.asyncio
    async def test_create_simulation_model(self, simulation_engine):
        """Test creating a simulation model."""
        await simulation_engine.initialize()
        
        model = await simulation_engine.create_simulation_model()
        
        # Check model structure
        assert "services" in model
        assert "dependencies" in model
        assert "status" in model
        assert "criticality" in model
        assert "id" in model
        assert "timestamp" in model
        
        # Check services
        assert "web_server" in model["services"]
        assert "database" in model["services"]
        assert "api_service" in model["services"]
        
        # Check dependencies
        assert len(model["dependencies"]) > 0
        
        # Check that model was stored
        assert model["id"] in simulation_engine.simulation_models
    
    @pytest.mark.asyncio
    async def test_simulate_service_failure(self, simulation_engine):
        """Test simulating service failure."""
        await simulation_engine.initialize()
        
        # Create a simulation model
        model = await simulation_engine.create_simulation_model()
        
        # Simulate database failure
        result = await simulation_engine.simulate_service_failure(
            simulation_model=model,
            failed_services=["database"],
            scenario_name="test_database_failure"
        )
        
        # Check result
        assert isinstance(result, SimulationResult)
        assert result.scenario_name == "test_database_failure"
        assert "database" in result.failed_services
        assert len(result.affected_services) > 0
        assert "web_server" in result.affected_services
        assert "api_service" in result.affected_services
        assert result.affected_services["web_server"] == ImpactLevelEnum.CRITICAL
        assert result.affected_services["api_service"] == ImpactLevelEnum.CRITICAL
        
        # Check cascade path
        assert len(result.cascade_path) > 0
        assert result.cascade_path[0] == ["database"]
        
        # Check recovery plan
        assert "services" in result.recovery_plan
        assert "parallel_groups" in result.recovery_plan
        assert "estimated_total_time" in result.recovery_plan
        assert "critical_path" in result.recovery_plan
        
        # Check metrics
        assert "impact_counts" in result.metrics
        assert "cascade_metrics" in result.metrics
        assert "recovery_metrics" in result.metrics
        assert "criticality_metrics" in result.metrics
        
        # Check that result was stored
        assert "test_database_failure" in simulation_engine.simulation_results
    
    @pytest.mark.asyncio
    async def test_simulate_cascade_failure(self, simulation_engine):
        """Test simulating cascade failure."""
        await simulation_engine.initialize()
        
        # Create a simulation model
        model = await simulation_engine.create_simulation_model()
        
        # Simulate cascade failure starting from database
        result = await simulation_engine.simulate_cascade_failure(
            simulation_model=model,
            initial_failure="database"
        )
        
        # Check result
        assert isinstance(result, SimulationResult)
        assert "database" in result.failed_services
        assert len(result.affected_services) > 0
        
        # Check cascade path - should include multiple levels
        assert len(result.cascade_path) > 1
        
        # First level should be the initial failure
        assert result.cascade_path[0] == ["database"]
        
        # Second level should include direct dependents
        assert set(result.cascade_path[1]) == {"web_server", "api_service"}
        
        # Third level should include indirect dependents
        if len(result.cascade_path) > 2:
            assert "frontend" in result.cascade_path[2]
    
    @pytest.mark.asyncio
    async def test_generate_simulation_report(self, simulation_engine):
        """Test generating a simulation report."""
        await simulation_engine.initialize()
        
        # Create a simulation model
        model = await simulation_engine.create_simulation_model()
        
        # Simulate database failure
        result = await simulation_engine.simulate_service_failure(
            simulation_model=model,
            failed_services=["database"],
            scenario_name="test_database_failure"
        )
        
        # Generate report
        report = await simulation_engine.generate_simulation_report(result)
        
        # Check report structure
        assert "scenario_name" in report
        assert "simulation_time" in report
        assert "failed_services" in report
        assert "summary" in report
        assert "impact_analysis" in report
        assert "cascade_analysis" in report
        assert "recovery_analysis" in report
        assert "metrics" in report
        assert "recommendations" in report
        
        # Check summary
        assert "total_failed" in report["summary"]
        assert "total_affected" in report["summary"]
        assert "cascade_depth" in report["summary"]
        assert "estimated_recovery_time" in report["summary"]
        
        # Check impact analysis
        assert "critical_impact" in report["impact_analysis"]
        assert "degraded_impact" in report["impact_analysis"]
        assert "minimal_impact" in report["impact_analysis"]
        
        # Check recommendations
        assert len(report["recommendations"]) > 0
        assert all("type" in rec for rec in report["recommendations"])
        assert all("priority" in rec for rec in report["recommendations"])
        assert all("description" in rec for rec in report["recommendations"])
    
    @pytest.mark.asyncio
    async def test_compare_scenarios(self, simulation_engine):
        """Test comparing simulation scenarios."""
        await simulation_engine.initialize()
        
        # Create a simulation model
        model = await simulation_engine.create_simulation_model()
        
        # Simulate database failure
        db_result = await simulation_engine.simulate_service_failure(
            simulation_model=model,
            failed_services=["database"],
            scenario_name="database_failure"
        )
        
        # Simulate cache failure
        cache_result = await simulation_engine.simulate_service_failure(
            simulation_model=model,
            failed_services=["cache"],
            scenario_name="cache_failure"
        )
        
        # Generate reports
        db_report = await simulation_engine.generate_simulation_report(db_result)
        cache_report = await simulation_engine.generate_simulation_report(cache_result)
        
        # Compare scenarios
        comparison = await simulation_engine.compare_scenarios([db_report, cache_report])
        
        # Check comparison structure
        assert "scenarios" in comparison
        assert "timestamp" in comparison
        assert "metrics_comparison" in comparison
        assert "impact_comparison" in comparison
        assert "recovery_comparison" in comparison
        assert "analysis" in comparison
        
        # Check scenarios
        assert "database_failure" in comparison["scenarios"]
        assert "cache_failure" in comparison["scenarios"]
        
        # Check metrics comparison
        assert "total_affected_services" in comparison["metrics_comparison"]
        assert "impact_score" in comparison["metrics_comparison"]
        
        # Check analysis
        assert "best_scenario" in comparison["analysis"]
        assert "worst_scenario" in comparison["analysis"]
        
        # Database failure should have higher impact than cache failure
        assert comparison["analysis"]["worst_scenario"] == "database_failure"
        assert comparison["analysis"]["best_scenario"] == "cache_failure"
    
    @pytest.mark.asyncio
    async def test_get_all_simulation_results(self, simulation_engine):
        """Test getting all simulation results."""
        await simulation_engine.initialize()
        
        # Create a simulation model
        model = await simulation_engine.create_simulation_model()
        
        # Simulate database failure
        await simulation_engine.simulate_service_failure(
            simulation_model=model,
            failed_services=["database"],
            scenario_name="test_database_failure"
        )
        
        # Simulate cache failure
        await simulation_engine.simulate_service_failure(
            simulation_model=model,
            failed_services=["cache"],
            scenario_name="test_cache_failure"
        )
        
        # Get all results
        results = await simulation_engine.get_all_simulation_results()
        
        # Check results
        assert len(results) == 2
        assert "test_database_failure" in results
        assert "test_cache_failure" in results
        assert all(isinstance(result, SimulationResult) for result in results.values())
    
    @pytest.mark.asyncio
    async def test_get_simulation_result(self, simulation_engine):
        """Test getting a specific simulation result."""
        await simulation_engine.initialize()
        
        # Create a simulation model
        model = await simulation_engine.create_simulation_model()
        
        # Simulate database failure
        await simulation_engine.simulate_service_failure(
            simulation_model=model,
            failed_services=["database"],
            scenario_name="test_database_failure"
        )
        
        # Get result
        result = await simulation_engine.get_simulation_result("test_database_failure")
        
        # Check result
        assert result is not None
        assert isinstance(result, SimulationResult)
        assert result.scenario_name == "test_database_failure"
        assert "database" in result.failed_services
    
    @pytest.mark.asyncio
    async def test_delete_simulation_result(self, simulation_engine):
        """Test deleting a simulation result."""
        await simulation_engine.initialize()
        
        # Create a simulation model
        model = await simulation_engine.create_simulation_model()
        
        # Simulate database failure
        await simulation_engine.simulate_service_failure(
            simulation_model=model,
            failed_services=["database"],
            scenario_name="test_database_failure"
        )
        
        # Delete result
        result = await simulation_engine.delete_simulation_result("test_database_failure")
        
        # Check result
        assert result is True
        assert "test_database_failure" not in simulation_engine.simulation_results
        
        # Try to delete non-existent result
        result = await simulation_engine.delete_simulation_result("non_existent")
        assert result is False


if __name__ == "__main__":
    pytest.main([__file__])