"""
Integration test demonstrating the dynamic configuration functionality.

This test shows how the update_dependency_relation method works with
validation and recalculation of system metrics.
"""

import asyncio
import pytest
from unittest.mock import Mock, AsyncMock
from datetime import datetime

from core.dependency_manager import DependencyManager, DependencyTypeEnum
from core.interfaces import ServiceStatusEnum
from core.service_registry import ServiceRegistry


@pytest.mark.asyncio
async def test_dynamic_configuration_integration():
    """Integration test for dynamic dependency configuration."""
    
    # Create a mock service registry with a realistic service setup
    registry = AsyncMock(spec=ServiceRegistry)
    
    services = {
        "frontend": Mock(
            config=Mock(
                name="frontend",
                dependencies=["api_gateway"],
                critical=False,
                metadata={"criticality": 0.5}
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
    
    # Initialize the dependency manager
    dep_manager = DependencyManager(registry)
    await dep_manager.initialize()
    
    print("=== Initial State ===")
    
    # Check initial dependency configuration
    initial_relation = await dep_manager.get_dependency_relation("api_gateway", "database")
    print(f"Initial api_gateway -> database relation:")
    print(f"  Type: {initial_relation.dependency_type.value}")
    print(f"  Criticality: {initial_relation.criticality}")
    print(f"  Fallback: {initial_relation.fallback_strategy}")
    
    # Get initial statistics
    initial_stats = await dep_manager.get_dependency_statistics()
    print(f"Initial dependency statistics: {initial_stats}")
    
    print("\n=== Updating Configuration ===")
    
    # Update the dependency configuration
    update_result = await dep_manager.update_dependency_relation(
        dependent="api_gateway",
        dependency="database",
        relation_type=DependencyTypeEnum.SOFT,
        criticality=0.85,
        fallback_strategy="read_replica",
        timeout_seconds=60.0
    )
    
    print(f"Update result: {update_result}")
    assert update_result is True, "Update should succeed"
    
    print("\n=== Updated State ===")
    
    # Verify the update was applied
    updated_relation = await dep_manager.get_dependency_relation("api_gateway", "database")
    print(f"Updated api_gateway -> database relation:")
    print(f"  Type: {updated_relation.dependency_type.value}")
    print(f"  Criticality: {updated_relation.criticality}")
    print(f"  Fallback: {updated_relation.fallback_strategy}")
    print(f"  Timeout: {updated_relation.timeout_seconds}")
    print(f"  Last Updated: {updated_relation.last_updated}")
    
    # Verify the changes
    assert updated_relation.dependency_type == DependencyTypeEnum.SOFT
    assert updated_relation.criticality == 0.85
    assert updated_relation.fallback_strategy == "read_replica"
    assert updated_relation.timeout_seconds == 60.0
    assert updated_relation.last_updated is not None
    
    # Verify system metrics were recalculated
    updated_stats = await dep_manager.get_dependency_statistics()
    print(f"Updated dependency statistics: {updated_stats}")
    
    # The dependency type distribution should reflect the change
    assert "soft" in updated_stats["dependency_types"]
    
    print("\n=== Testing Validation ===")
    
    # Test validation by trying an invalid update
    invalid_result = await dep_manager.update_dependency_relation(
        dependent="api_gateway",
        dependency="database",
        relation_type=DependencyTypeEnum.HARD,
        criticality=1.5,  # Invalid criticality
        fallback_strategy="invalid_strategy"
    )
    
    print(f"Invalid update result: {invalid_result}")
    assert invalid_result is False, "Invalid update should fail"
    
    # Verify the relation wasn't changed by the invalid update
    unchanged_relation = await dep_manager.get_dependency_relation("api_gateway", "database")
    assert unchanged_relation.criticality == 0.85, "Relation should be unchanged after invalid update"
    
    print("\n=== Testing Multiple Updates ===")
    
    # Update another dependency
    second_update = await dep_manager.update_dependency_relation(
        dependent="auth_service",
        dependency="database",
        relation_type=DependencyTypeEnum.OPTIONAL,
        criticality=0.3,
        fallback_strategy="cache_only"
    )
    
    print(f"Second update result: {second_update}")
    assert second_update is True
    
    # Verify both relations exist with correct configurations
    api_relation = await dep_manager.get_dependency_relation("api_gateway", "database")
    auth_relation = await dep_manager.get_dependency_relation("auth_service", "database")
    
    assert api_relation.dependency_type == DependencyTypeEnum.SOFT
    assert api_relation.criticality == 0.85
    
    assert auth_relation.dependency_type == DependencyTypeEnum.OPTIONAL
    assert auth_relation.criticality == 0.3
    assert auth_relation.fallback_strategy == "cache_only"
    
    print("\n=== Final Statistics ===")
    final_stats = await dep_manager.get_dependency_statistics()
    print(f"Final dependency statistics: {final_stats}")
    
    # Should have multiple dependency types now
    assert len(final_stats["dependency_types"]) >= 2
    assert "soft" in final_stats["dependency_types"]
    assert "optional" in final_stats["dependency_types"]
    
    print("\n=== Integration Test Completed Successfully ===")


if __name__ == "__main__":
    # Run the integration test
    asyncio.run(test_dynamic_configuration_integration())