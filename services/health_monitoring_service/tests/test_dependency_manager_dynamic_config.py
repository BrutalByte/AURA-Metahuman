"""
Focused unit tests for DependencyManager dynamic configuration methods.

Tests the core dynamic configuration capabilities required by task 3.3:
- update_dependency_relation method
- recalculation of cascade risks and recovery priorities  
- validation for configuration changes
- Requirements 2.1, 2.2, 2.3, 2.4 compliance
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from core.dependency_manager import (
    DependencyManager,
    DependencyTypeEnum,
    DependencyRelation,
    ImpactLevelEnum
)
from core.enhanced_dependency_models import EnhancedDependencyRelation
from core.interfaces import ServiceStatusEnum


@pytest.fixture
def mock_service_registry():
    """Create a mock service registry for testing."""
    registry = AsyncMock()
    
    # Mock service data
    services = {
        "web_server": MagicMock(
            config=MagicMock(
                dependencies=["database", "cache"],
                critical=True,
                metadata={"criticality": 0.8}
            ),
            status=ServiceStatusEnum.HEALTHY,
            last_check=datetime.now(),
            consecutive_failures=0,
            recovery_in_progress=False
        ),
        "database": MagicMock(
            config=MagicMock(
                dependencies=[],
                critical=True,
                metadata={"criticality": 0.9}
            ),
            status=ServiceStatusEnum.HEALTHY,
            last_check=datetime.now(),
            consecutive_failures=0,
            recovery_in_progress=False
        ),
        "cache": MagicMock(
            config=MagicMock(
                dependencies=[],
                critical=False,
                metadata={"criticality": 0.5}
            ),
            status=ServiceStatusEnum.HEALTHY,
            last_check=datetime.now(),
            consecutive_failures=0,
            recovery_in_progress=False
        ),
        "api_service": MagicMock(
            config=MagicMock(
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
    registry.get_dependencies.side_effect = lambda service: set(services[service].config.dependencies)
    registry.get_dependents.side_effect = lambda service: {
        "database": {"web_server", "api_service"},
        "cache": {"web_server"},
        "web_server": set(),
        "api_service": set()
    }.get(service, set())
    
    return registry


class TestDependencyManagerDynamicConfig:
    """Test class for DependencyManager dynamic configuration methods."""
    
    async def create_dependency_manager(self, mock_service_registry):
        """Create a DependencyManager instance for testing."""
        manager = DependencyManager(mock_service_registry)
        await manager.initialize()
        return manager
    
    @pytest.mark.asyncio
    async def test_update_dependency_relation_method_exists_and_works(self, mock_service_registry):
        """Test that update_dependency_relation method exists and works correctly."""
        dependency_manager = await self.create_dependency_manager(mock_service_registry)
        
        # Verify method exists
        assert hasattr(dependency_manager, 'update_dependency_relation')
        assert callable(getattr(dependency_manager, 'update_dependency_relation'))
        
        # Test successful update
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="cache",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.6,
            fallback_strategy="use_default_cache",
            timeout_seconds=15.0
        )
        
        assert result is True
        
        # Verify the update was applied
        relation = await dependency_manager.get_dependency_relation("web_server", "cache")
        assert relation is not None
        assert relation.dependency_type == DependencyTypeEnum.SOFT
        assert relation.criticality == 0.6
        assert relation.fallback_strategy == "use_default_cache"
        assert relation.timeout_seconds == 15.0
    
    @pytest.mark.asyncio
    async def test_recalculation_of_cascade_risks_and_recovery_priorities(self, mock_service_registry):
        """Test that cascade risks and recovery priorities are recalculated after updates."""
        dependency_manager = await self.create_dependency_manager(mock_service_registry)
        
        # Mock the recalculation method to verify it's called
        with patch.object(dependency_manager, '_recalculate_system_metrics', new_callable=AsyncMock) as mock_recalc:
            # Update a dependency relation
            result = await dependency_manager.update_dependency_relation(
                dependent="web_server",
                dependency="cache",
                relation_type=DependencyTypeEnum.OPTIONAL,
                criticality=0.3
            )
            
            assert result is True
            # Verify recalculation was called
            mock_recalc.assert_called_once()
        
        # Test that the recalculation method actually works
        # (This tests the _recalculate_system_metrics method indirectly)
        await dependency_manager._recalculate_system_metrics()
        # If no exception is raised, the method works correctly
    
    @pytest.mark.asyncio
    async def test_validation_for_configuration_changes(self, mock_service_registry):
        """Test validation for configuration changes."""
        dependency_manager = await self.create_dependency_manager(mock_service_registry)
        
        # Test invalid criticality (> 1.0)
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="cache",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=1.5  # Invalid: > 1.0
        )
        assert result is False
        
        # Test invalid criticality (< 0.0)
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="cache",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=-0.1  # Invalid: < 0.0
        )
        assert result is False
        
        # Test invalid timeout (negative)
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="cache",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.5,
            timeout_seconds=-5.0  # Invalid: negative
        )
        assert result is False
        
        # Test empty service names
        result = await dependency_manager.update_dependency_relation(
            dependent="",
            dependency="cache",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.5
        )
        assert result is False
        
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.5
        )
        assert result is False
        
        # Test updating non-existent relation
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="nonexistent_service",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.5
        )
        assert result is False
    
    @pytest.mark.asyncio
    async def test_add_dependency_relation_method(self, mock_service_registry):
        """Test add_dependency_relation method works correctly."""
        dependency_manager = await self.create_dependency_manager(mock_service_registry)
        
        # Test successful addition
        result = await dependency_manager.add_dependency_relation(
            dependent="api_service",
            dependency="cache",
            relation_type=DependencyTypeEnum.OPTIONAL,
            criticality=0.3,
            fallback_strategy="skip_cache",
            timeout_seconds=10.0
        )
        
        assert result is True
        
        # Verify the addition
        relation = await dependency_manager.get_dependency_relation("api_service", "cache")
        assert relation is not None
        assert relation.dependent == "api_service"
        assert relation.dependency == "cache"
        assert relation.dependency_type == DependencyTypeEnum.OPTIONAL
        assert relation.criticality == 0.3
        assert relation.fallback_strategy == "skip_cache"
        assert relation.timeout_seconds == 10.0
        
        # Test adding existing relation (should fail)
        result = await dependency_manager.add_dependency_relation(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.5
        )
        assert result is False
        
        # Test self-dependency (should fail)
        result = await dependency_manager.add_dependency_relation(
            dependent="web_server",
            dependency="web_server",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.5
        )
        assert result is False
    
    @pytest.mark.asyncio
    async def test_remove_dependency_relation_method(self, mock_service_registry):
        """Test remove_dependency_relation method works correctly."""
        dependency_manager = await self.create_dependency_manager(mock_service_registry)
        
        # Verify the relation exists first
        relation = await dependency_manager.get_dependency_relation("web_server", "cache")
        assert relation is not None
        
        # Remove the relation
        result = await dependency_manager.remove_dependency_relation("web_server", "cache")
        assert result is True
        
        # Verify the removal
        relation = await dependency_manager.get_dependency_relation("web_server", "cache")
        assert relation is None
        
        # Test removing non-existent relation (should fail)
        result = await dependency_manager.remove_dependency_relation("web_server", "nonexistent")
        assert result is False
    
    @pytest.mark.asyncio
    async def test_get_dependency_relation_method(self, mock_service_registry):
        """Test get_dependency_relation method works correctly."""
        dependency_manager = await self.create_dependency_manager(mock_service_registry)
        
        # Test getting existing relation
        relation = await dependency_manager.get_dependency_relation("web_server", "database")
        assert relation is not None
        assert isinstance(relation, EnhancedDependencyRelation)
        assert relation.dependent == "web_server"
        assert relation.dependency == "database"
        assert relation.dependency_type == DependencyTypeEnum.HARD
        assert relation.criticality == 0.8
        
        # Test getting non-existent relation
        relation = await dependency_manager.get_dependency_relation("web_server", "nonexistent")
        assert relation is None
    
    @pytest.mark.asyncio
    async def test_circular_dependency_detection(self, mock_service_registry):
        """Test circular dependency detection in add_dependency_relation."""
        dependency_manager = await self.create_dependency_manager(mock_service_registry)
        
        # Try to create a circular dependency: database -> web_server
        # (web_server -> database already exists)
        result = await dependency_manager.add_dependency_relation(
            dependent="database",
            dependency="web_server",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.3
        )
        
        # Should fail due to circular dependency detection
        assert result is False
    
    @pytest.mark.asyncio
    async def test_requirements_compliance(self, mock_service_registry):
        """Test compliance with requirements 2.1, 2.2, 2.3, 2.4."""
        dependency_manager = await self.create_dependency_manager(mock_service_registry)
        
        # Requirement 2.1: Admin can update dependency relationship type
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="cache",
            relation_type=DependencyTypeEnum.OPTIONAL,
            criticality=0.5
        )
        assert result is True
        
        relation = await dependency_manager.get_dependency_relation("web_server", "cache")
        assert relation.dependency_type == DependencyTypeEnum.OPTIONAL
        
        # Requirement 2.2: Admin can modify dependency criticality and system recalculates
        with patch.object(dependency_manager, '_recalculate_system_metrics', new_callable=AsyncMock) as mock_recalc:
            result = await dependency_manager.update_dependency_relation(
                dependent="web_server",
                dependency="cache",
                relation_type=DependencyTypeEnum.OPTIONAL,
                criticality=0.8
            )
            assert result is True
            mock_recalc.assert_called_once()
        
        updated_relation = await dependency_manager.get_dependency_relation("web_server", "cache")
        assert updated_relation.criticality == 0.8
        
        # Requirement 2.3: System validates configuration for consistency
        # Test invalid criticality
        result = await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="cache",
            relation_type=DependencyTypeEnum.OPTIONAL,
            criticality=1.5  # Invalid
        )
        assert result is False
        
        # Test circular dependency prevention
        result = await dependency_manager.add_dependency_relation(
            dependent="database",
            dependency="web_server",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.5
        )
        assert result is False  # Should fail due to circular dependency
        
        # Requirement 2.4: System rejects invalid changes with clear error messages
        # This is tested through the validation tests above
        # The methods return False for invalid configurations
    
    @pytest.mark.asyncio
    async def test_enhanced_relation_metrics_preservation(self, mock_service_registry):
        """Test that updating a relation preserves existing metrics."""
        dependency_manager = await self.create_dependency_manager(mock_service_registry)
        
        # Get the original relation
        original_relation = await dependency_manager.get_dependency_relation("web_server", "database")
        
        # Simulate some interaction history
        original_relation.update_metrics(response_time=0.5, failure=False)
        original_relation.update_metrics(response_time=0.7, failure=True)
        
        original_failure_count = original_relation.failure_count
        original_avg_response_time = original_relation.avg_response_time
        original_history_length = len(original_relation.interaction_history)
        
        # Update the relation
        await dependency_manager.update_dependency_relation(
            dependent="web_server",
            dependency="database",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.7
        )
        
        # Get the updated relation
        updated_relation = await dependency_manager.get_dependency_relation("web_server", "database")
        
        # Verify that metrics were preserved
        assert updated_relation.failure_count == original_failure_count
        assert updated_relation.avg_response_time == original_avg_response_time
        assert len(updated_relation.interaction_history) == original_history_length
        
        # Verify that the configuration was updated
        assert updated_relation.dependency_type == DependencyTypeEnum.SOFT
        assert updated_relation.criticality == 0.7
    
    @pytest.mark.asyncio
    async def test_error_handling_and_logging(self, mock_service_registry):
        """Test error handling and logging for various scenarios."""
        dependency_manager = await self.create_dependency_manager(mock_service_registry)
        
        with patch.object(dependency_manager.logger, 'error') as mock_error_log:
            with patch.object(dependency_manager.logger, 'warning') as mock_warning_log:
                # Test invalid criticality logging
                await dependency_manager.update_dependency_relation(
                    dependent="web_server",
                    dependency="cache",
                    relation_type=DependencyTypeEnum.SOFT,
                    criticality=2.0
                )
                mock_error_log.assert_called()
                
                # Test non-existent relation logging
                await dependency_manager.update_dependency_relation(
                    dependent="web_server",
                    dependency="nonexistent",
                    relation_type=DependencyTypeEnum.SOFT,
                    criticality=0.5
                )
                mock_warning_log.assert_called()