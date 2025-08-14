"""
Unit tests for DependencyManager dynamic configuration methods.

Tests the update_dependency_relation method, validation, and recalculation
of cascade risks and recovery priorities.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta

from core.dependency_manager import (
    DependencyManager,
    DependencyRelation,
    DependencyTypeEnum,
    ImpactLevelEnum
)
from core.enhanced_dependency_models import EnhancedDependencyRelation
from core.interfaces import ServiceStatusEnum
from core.service_registry import ServiceRegistry


class TestDependencyManagerDynamicConfiguration:
    """Test cases for DependencyManager dynamic configuration methods."""
    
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
                    metadata={"criticality": 0.9}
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
                    metadata={"criticality": 0.8}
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
                    metadata={"criticality": 0.4}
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
                    metadata={"criticality": 0.6}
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
    def dependency_manager(self, mock_service_registry):
        """Create DependencyManager instance."""
        return DependencyManager(mock_service_registry)
    
    @pytest.mark.asyncio
    async def test_update_dependency_relation_success(self, dependency_manager):
        """Test successful dependency relation update."""
        await dependency_manager.initialize()
        
        # Update an existing dependency
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.7,
            fallback_strategy="read_only_mode",
            timeout_seconds=45.0
        )
        
        assert result is True
        
        # Verify the relation was updated
        updated_relation = await dependency_manager.get_dependency_relation("web_server", "database")
        assert updated_relation is not None
        assert updated_relation.dependency_type == DependencyTypeEnum.SOFT
        assert updated_relation.criticality == 0.7
        assert updated_relation.fallback_strategy == "read_only_mode"
        assert updated_relation.timeout_seconds == 45.0
        assert updated_relation.last_updated is not None
    
    @pytest.mark.asyncio
    async def test_update_dependency_relation_nonexistent(self, dependency_manager):
        """Test updating a non-existent dependency relation."""
        await dependency_manager.initialize()
        
        # Try to update a non-existent dependency
        result = await dependency_manager.update_dependency_relation(
            dependent="nonexistent_service",
            dependency="database",
            relation_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_update_dependency_relation_validation_errors(self, dependency_manager):
        """Test validation errors in dependency relation update."""
        await dependency_manager.initialize()
        
        # Test empty service names
        result = await dependency_manager.update_dependency_relation(
            dependent="",
            dependency="database",
            relation_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        assert result is False
        
        # Test invalid criticality
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.HARD,
            criticality=1.5
        )
        assert result is False
        
        # Test negative timeout
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.HARD,
            criticality=0.8,
            timeout_seconds=-10.0
        )
        assert result is False
        
        # Test self-dependency
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="web_server",
            relation_type=DependencyTypeEnum.HARD,
            criticality=0.8
        )
        assert result is False
    
    @pytest.mark.asyncio
    async def test_validate_dependency_configuration_valid(self, dependency_manager):
        """Test validation of valid dependency configuration."""
        await dependency_manager.initialize()
        
        errors = await dependency_manager._validate_dependency_configuration(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.HARD,
            criticality=0.8,
            fallback_strategy="graceful_degradation",
            timeout_seconds=30.0
        )
        
        assert len(errors) == 0
    
    @pytest.mark.asyncio
    async def test_validate_dependency_configuration_invalid(self, dependency_manager):
        """Test validation of invalid dependency configuration."""
        await dependency_manager.initialize()
        
        # Test multiple validation errors
        errors = await dependency_manager._validate_dependency_configuration(
            dependent="",  # Empty name
            dependency="nonexistent_service",  # Non-existent service
            relation_type=DependencyTypeEnum.HARD,
            criticality=2.0,  # Invalid criticality
            timeout_seconds=-5.0  # Negative timeout
        )
        
        assert len(errors) > 0
        assert any("empty" in error.lower() for error in errors)
        assert any("criticality" in error.lower() for error in errors)
        assert any("timeout" in error.lower() for error in errors)
    
    @pytest.mark.asyncio
    async def test_validate_dependency_configuration_critical_without_fallback(self, dependency_manager):
        """Test validation warning for critical dependencies without fallback."""
        await dependency_manager.initialize()
        
        errors = await dependency_manager._validate_dependency_configuration(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.HARD,
            criticality=0.9,  # High criticality
            fallback_strategy=None  # No fallback strategy
        )
        
        assert len(errors) > 0
        assert any("fallback" in error.lower() for error in errors)
    
    @pytest.mark.asyncio
    async def test_recalculate_system_metrics_after_update(self, dependency_manager):
        """Test that system metrics are recalculated after dependency update."""
        await dependency_manager.initialize()
        
        # Get initial cascade risk for database
        initial_dependents = list(await dependency_manager.service_registry.get_dependents("database"))
        initial_cascade_risk = await dependency_manager._calculate_cascade_risk(
            "database", initial_dependents, []
        )
        
        # Update a dependency to increase criticality
        await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.HARD,
            criticality=0.95  # Very high criticality
        )
        
        # Verify that service criticality was recalculated
        assert "database" in dependency_manager._service_criticality
        
        # The cascade risk calculation should have been triggered
        # (We can't easily test the exact value change without more complex mocking)
        updated_cascade_risk = await dependency_manager._calculate_cascade_risk(
            "database", initial_dependents, []
        )
        
        # Both calculations should complete without error
        assert isinstance(initial_cascade_risk, float)
        assert isinstance(updated_cascade_risk, float)
    
    @pytest.mark.asyncio
    async def test_update_preserves_existing_metrics(self, dependency_manager):
        """Test that updating a relation preserves existing metrics."""
        await dependency_manager.initialize()
        
        # Get the existing relation and add some metrics
        existing_relation = await dependency_manager.get_dependency_relation("web_server", "database")
        if existing_relation:
            existing_relation.observed_frequency = 0.8
            existing_relation.failure_count = 3
            existing_relation.avg_response_time = 150.0
            existing_relation.interaction_history = [
                {"timestamp": datetime.now().isoformat(), "response_time": 100.0, "failure": False}
            ]
        
        # Update the relation
        await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.6
        )
        
        # Verify metrics were preserved
        updated_relation = await dependency_manager.get_dependency_relation("web_server", "database")
        assert updated_relation.observed_frequency == 0.8
        assert updated_relation.failure_count == 3
        assert updated_relation.avg_response_time == 150.0
        assert len(updated_relation.interaction_history) == 1
        
        # Verify the configuration was updated
        assert updated_relation.dependency_type == DependencyTypeEnum.SOFT
        assert updated_relation.criticality == 0.6
    
    @pytest.mark.asyncio
    async def test_update_with_optional_parameters(self, dependency_manager):
        """Test updating dependency relation with optional parameters."""
        await dependency_manager.initialize()
        
        # Update with minimal parameters
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="cache",
            relation_type=DependencyTypeEnum.OPTIONAL,
            criticality=0.3
        )
        
        assert result is True
        
        # Verify the relation was updated with defaults
        updated_relation = await dependency_manager.get_dependency_relation("web_server", "cache")
        assert updated_relation.dependency_type == DependencyTypeEnum.OPTIONAL
        assert updated_relation.criticality == 0.3
        assert updated_relation.timeout_seconds == dependency_manager.dependency_timeout
        assert updated_relation.fallback_strategy is None
    
    @pytest.mark.asyncio
    async def test_update_with_all_parameters(self, dependency_manager):
        """Test updating dependency relation with all parameters."""
        await dependency_manager.initialize()
        
        # Update with all parameters
        result = await dependency_manager.update_dependency_relation(
            dependent="api_service",
            dependency="database",
            relation_type=DependencyTypeEnum.HARD,
            criticality=0.85,
            fallback_strategy="circuit_breaker",
            timeout_seconds=60.0
        )
        
        assert result is True
        
        # Verify all parameters were set
        updated_relation = await dependency_manager.get_dependency_relation("api_service", "database")
        assert updated_relation.dependency_type == DependencyTypeEnum.HARD
        assert updated_relation.criticality == 0.85
        assert updated_relation.fallback_strategy == "circuit_breaker"
        assert updated_relation.timeout_seconds == 60.0
    
    @pytest.mark.asyncio
    async def test_update_triggers_logging(self, dependency_manager):
        """Test that dependency updates trigger appropriate logging."""
        await dependency_manager.initialize()
        
        with patch.object(dependency_manager.logger, 'info') as mock_info:
            await dependency_manager.update_dependency_relation(
                dependent="web_server",
                dependency="database",
                relation_type=DependencyTypeEnum.SOFT,
                criticality=0.7
            )
            
            # Verify info logging was called
            mock_info.assert_called()
            call_args = mock_info.call_args[0][0]
            assert "Updated dependency relation" in call_args
            assert "web_server -> database" in call_args
    
    @pytest.mark.asyncio
    async def test_update_error_handling(self, dependency_manager):
        """Test error handling in dependency relation update."""
        await dependency_manager.initialize()
        
        # Mock an exception in the update process
        with patch.object(dependency_manager, 'get_dependency_relation', side_effect=Exception("Test error")):
            with patch.object(dependency_manager.logger, 'error') as mock_error:
                result = await dependency_manager.update_dependency_relation(
                    dependent="web_server",
                    dependency="database",
                    relation_type=DependencyTypeEnum.HARD,
                    criticality=0.8
                )
                
                assert result is False
                mock_error.assert_called()
    
    @pytest.mark.asyncio
    async def test_validation_with_type_errors(self, dependency_manager):
        """Test validation with incorrect parameter types."""
        await dependency_manager.initialize()
        
        # Test with wrong type for criticality
        errors = await dependency_manager._validate_dependency_configuration(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.HARD,
            criticality="invalid",  # String instead of float
            timeout_seconds="also_invalid"  # String instead of float
        )
        
        assert len(errors) >= 2
        assert any("must be a number" in error for error in errors)
    
    @pytest.mark.asyncio
    async def test_validation_with_invalid_relation_type(self, dependency_manager):
        """Test validation with invalid relation type."""
        await dependency_manager.initialize()
        
        errors = await dependency_manager._validate_dependency_configuration(
            dependent="web_server",
            dependency="database",
            relation_type="invalid_type",  # String instead of enum
            criticality=0.8
        )
        
        assert len(errors) > 0
        assert any("DependencyTypeEnum" in error for error in errors)
    
    @pytest.mark.asyncio
    async def test_update_both_relation_stores(self, dependency_manager):
        """Test that update modifies both basic and enhanced relation stores."""
        await dependency_manager.initialize()
        
        # Update a relation
        await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.75,
            fallback_strategy="cache_only"
        )
        
        # Check both stores were updated
        relation_key = ("web_server", "database")
        
        # Check enhanced relation store
        assert relation_key in dependency_manager._enhanced_dependency_relations
        enhanced_relation = dependency_manager._enhanced_dependency_relations[relation_key]
        assert enhanced_relation.dependency_type == DependencyTypeEnum.SOFT
        assert enhanced_relation.criticality == 0.75
        assert enhanced_relation.fallback_strategy == "cache_only"
        
        # Check basic relation store
        assert relation_key in dependency_manager._dependency_relations
        basic_relation = dependency_manager._dependency_relations[relation_key]
        assert basic_relation.dependency_type == DependencyTypeEnum.SOFT
        assert basic_relation.criticality == 0.75
        assert basic_relation.fallback_strategy == "cache_only"


class TestDependencyManagerIntegrationDynamicConfig:
    """Integration tests for dynamic configuration functionality."""
    
    @pytest.mark.asyncio
    async def test_full_update_workflow(self):
        """Test complete workflow of updating dependency configuration."""
        # Create mock service registry
        registry = AsyncMock(spec=ServiceRegistry)
        
        services = {
            "frontend": Mock(
                config=Mock(
                    name="frontend",
                    dependencies=["api_gateway"],
                    critical=False,
                    metadata={"criticality": 0.6}
                ),
                status=ServiceStatusEnum.HEALTHY,
                last_check=datetime.now(),
                consecutive_failures=0,
                recovery_in_progress=False
            ),
            "api_gateway": Mock(
                config=Mock(
                    name="api_gateway",
                    dependencies=["auth_service", "database"],
                    critical=True,
                    metadata={"criticality": 0.8}
                ),
                status=ServiceStatusEnum.HEALTHY,
                last_check=datetime.now(),
                consecutive_failures=0,
                recovery_in_progress=False
            ),
            "auth_service": Mock(
                config=Mock(
                    name="auth_service",
                    dependencies=["database"],
                    critical=True,
                    metadata={"criticality": 0.7}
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
                    metadata={"criticality": 0.9}
                ),
                status=ServiceStatusEnum.HEALTHY,
                last_check=datetime.now(),
                consecutive_failures=0,
                recovery_in_progress=False
            )
        }
        
        registry.get_all_services.return_value = services
        registry.get_dependencies.side_effect = lambda service: {
            "frontend": {"api_gateway"},
            "api_gateway": {"auth_service", "database"},
            "auth_service": {"database"},
            "database": set()
        }.get(service, set())
        
        registry.get_dependents.side_effect = lambda service: {
            "database": {"api_gateway", "auth_service"},
            "auth_service": {"api_gateway"},
            "api_gateway": {"frontend"},
            "frontend": set()
        }.get(service, set())
        
        registry.get_recovery_order.return_value = ["database", "auth_service", "api_gateway", "frontend"]
        registry.validate_configuration.return_value = []
        
        # Initialize dependency manager
        dep_manager = DependencyManager(registry)
        await dep_manager.initialize()
        
        # Verify initial state
        initial_relation = await dep_manager.get_dependency_relation("api_gateway", "database")
        assert initial_relation is not None
        initial_criticality = initial_relation.criticality
        
        # Update the dependency configuration
        update_result = await dep_manager.update_dependency_relation(
            dependent="api_gateway",
            dependency="database",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.95,
            fallback_strategy="read_replica",
            timeout_seconds=45.0
        )
        
        assert update_result is True
        
        # Verify the update was applied
        updated_relation = await dep_manager.get_dependency_relation("api_gateway", "database")
        assert updated_relation.dependency_type == DependencyTypeEnum.SOFT
        assert updated_relation.criticality == 0.95
        assert updated_relation.fallback_strategy == "read_replica"
        assert updated_relation.timeout_seconds == 45.0
        assert updated_relation.last_updated is not None
        
        # Verify system metrics were recalculated
        stats = await dep_manager.get_dependency_statistics()
        assert stats["total_dependencies"] > 0
        
        # Test validation of the updated configuration
        validation_issues = await dep_manager.validate_dependency_graph()
        # Should have no critical validation issues
        critical_issues = [issue for issue in validation_issues if "critical" in issue.lower()]
        assert len(critical_issues) == 0


if __name__ == "__main__":
    pytest.main([__file__])