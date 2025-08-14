"""
Unit tests for DependencyManager.

Tests service dependency graph management, dependency-aware recovery ordering,
and graceful degradation for dependent services.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta

from core.dependency_manager import (
    DependencyManager,
    DependencyRelation,
    DependencyTypeEnum,
    ImpactLevelEnum,
    ImpactAnalysis,
    RecoveryPlan
)
from core.interfaces import (
    FailureContext,
    FailureTypeEnum,
    ServiceStatusEnum
)
from core.service_registry import ServiceRegistry, ServiceInfo, ServiceConfig


class TestDependencyManager:
    """Test cases for DependencyManager."""
    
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
    
    @pytest.fixture
    def failure_context(self):
        """Create a sample failure context."""
        return FailureContext(
            service_name="database",
            failure_type=FailureTypeEnum.INFRASTRUCTURE,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Database connection failed"
        )
    
    @pytest.mark.asyncio
    async def test_initialize(self, dependency_manager):
        """Test dependency manager initialization."""
        await dependency_manager.initialize()
        
        # Check that dependency relations were created
        assert len(dependency_manager._dependency_relations) > 0
        
        # Check that service criticality was calculated
        assert len(dependency_manager._service_criticality) > 0
        assert "web_server" in dependency_manager._service_criticality
        assert "database" in dependency_manager._service_criticality
    
    @pytest.mark.asyncio
    async def test_analyze_failure_impact_critical_service(self, dependency_manager, failure_context):
        """Test impact analysis for critical service failure."""
        await dependency_manager.initialize()
        
        impact = await dependency_manager.analyze_failure_impact("database", failure_context)
        
        assert impact.failed_service == "database"
        assert "web_server" in impact.directly_affected
        assert "api_service" in impact.directly_affected
        assert impact.impact_level in [ImpactLevelEnum.CRITICAL, ImpactLevelEnum.DEGRADED]
        assert impact.cascade_risk > 0.5
        assert impact.recovery_priority < 50  # High priority (low number)
    
    @pytest.mark.asyncio
    async def test_analyze_failure_impact_non_critical_service(self, dependency_manager):
        """Test impact analysis for non-critical service failure."""
        await dependency_manager.initialize()
        
        failure_context = FailureContext(
            service_name="cache",
            failure_type=FailureTypeEnum.TRANSIENT,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=2),
            error_details="Cache timeout"
        )
        
        impact = await dependency_manager.analyze_failure_impact("cache", failure_context)
        
        assert impact.failed_service == "cache"
        assert "web_server" in impact.directly_affected
        assert len(impact.indirectly_affected) == 0  # Cache failure doesn't cascade much
        assert impact.impact_level in [ImpactLevelEnum.MINIMAL, ImpactLevelEnum.DEGRADED]
        assert impact.cascade_risk < 0.7
    
    @pytest.mark.asyncio
    async def test_create_recovery_plan_single_service(self, dependency_manager):
        """Test recovery plan creation for single service."""
        await dependency_manager.initialize()
        
        plan = await dependency_manager.create_recovery_plan(["database"])
        
        assert "database" in plan.services
        assert len(plan.parallel_groups) > 0
        assert plan.estimated_total_time > 0
        assert "database" in plan.critical_path
        assert "database" in plan.fallback_options
    
    @pytest.mark.asyncio
    async def test_create_recovery_plan_multiple_services(self, dependency_manager):
        """Test recovery plan creation for multiple services."""
        await dependency_manager.initialize()
        
        failed_services = ["database", "web_server"]
        plan = await dependency_manager.create_recovery_plan(failed_services)
        
        assert len(plan.services) >= 2
        assert len(plan.parallel_groups) > 0
        assert plan.estimated_total_time > 0
        
        # Database should be recovered before web_server due to dependency
        db_index = plan.services.index("database")
        web_index = plan.services.index("web_server")
        assert db_index < web_index
    
    @pytest.mark.asyncio
    async def test_create_parallel_groups(self, dependency_manager):
        """Test creation of parallel recovery groups."""
        await dependency_manager.initialize()
        
        recovery_order = ["database", "cache", "web_server", "api_service"]
        parallel_groups = await dependency_manager._create_parallel_groups(recovery_order)
        
        # Database and cache should be in first group (no dependencies)
        first_group = parallel_groups[0]
        assert "database" in first_group or "cache" in first_group
        
        # Web_server should be in a later group (depends on database and cache)
        web_server_found = False
        for i, group in enumerate(parallel_groups):
            if "web_server" in group:
                web_server_found = True
                assert i > 0  # Should not be in first group
                break
        assert web_server_found
    
    @pytest.mark.asyncio
    async def test_calculate_cascade_risk(self, dependency_manager):
        """Test cascade risk calculation."""
        await dependency_manager.initialize()
        
        # Test high-risk scenario
        high_risk = await dependency_manager._calculate_cascade_risk(
            "database", ["web_server", "api_service"], []
        )
        assert high_risk > 0.5
        
        # Test low-risk scenario
        low_risk = await dependency_manager._calculate_cascade_risk(
            "cache", ["web_server"], []
        )
        assert low_risk < high_risk
    
    @pytest.mark.asyncio
    async def test_calculate_recovery_priority(self, dependency_manager):
        """Test recovery priority calculation."""
        await dependency_manager.initialize()
        
        # Critical service should have high priority (low number)
        critical_priority = await dependency_manager._calculate_recovery_priority(
            "database", 2, 0
        )
        
        # Non-critical service should have lower priority (higher number)
        normal_priority = await dependency_manager._calculate_recovery_priority(
            "cache", 1, 0
        )
        
        assert critical_priority < normal_priority
    
    @pytest.mark.asyncio
    async def test_estimate_recovery_time(self, dependency_manager, failure_context):
        """Test recovery time estimation."""
        await dependency_manager.initialize()
        
        recovery_time = await dependency_manager._estimate_recovery_time(
            "database", failure_context
        )
        
        assert recovery_time > 0
        assert isinstance(recovery_time, float)
        
        # Infrastructure failures should take longer than transient failures
        transient_context = FailureContext(
            service_name="database",
            failure_type=FailureTypeEnum.TRANSIENT,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=1),
            error_details="Temporary issue"
        )
        
        transient_time = await dependency_manager._estimate_recovery_time(
            "database", transient_context
        )
        
        assert recovery_time > transient_time
    
    @pytest.mark.asyncio
    async def test_determine_impact_level(self, dependency_manager):
        """Test impact level determination."""
        await dependency_manager.initialize()
        
        # Critical impact scenario
        critical_impact = await dependency_manager._determine_impact_level(
            "database", ["web_server", "api_service"], [], 0.8
        )
        assert critical_impact == ImpactLevelEnum.CRITICAL
        
        # Minimal impact scenario
        minimal_impact = await dependency_manager._determine_impact_level(
            "cache", ["web_server"], [], 0.2
        )
        assert minimal_impact in [ImpactLevelEnum.MINIMAL, ImpactLevelEnum.DEGRADED]
        
        # No impact scenario - service with very low criticality and no affected services
        # First set the criticality to be very low
        dependency_manager._service_criticality["isolated_service"] = 0.1
        
        no_impact = await dependency_manager._determine_impact_level(
            "isolated_service", [], [], 0.1
        )
        assert no_impact == ImpactLevelEnum.NONE
    
    @pytest.mark.asyncio
    async def test_enable_graceful_degradation(self, dependency_manager):
        """Test graceful degradation enablement."""
        await dependency_manager.initialize()
        
        # Add some dependency relations
        dependency_manager._dependency_relations[("web_server", "cache")] = DependencyRelation(
            dependent="web_server",
            dependency="cache",
            dependency_type=DependencyTypeEnum.SOFT,
            criticality=0.4,
            fallback_strategy="use_memory_cache"
        )
        
        dependency_manager._dependency_relations[("web_server", "database")] = DependencyRelation(
            dependent="web_server",
            dependency="database",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=0.9,
            fallback_strategy="read_only_mode"
        )
        
        results = await dependency_manager.enable_graceful_degradation(
            "cache", ["web_server"]
        )
        
        assert "web_server" in results
        assert results["web_server"]["status"] == "degraded"
        assert results["web_server"]["fallback"] == "use_memory_cache"
    
    @pytest.mark.asyncio
    async def test_record_cascade_event(self, dependency_manager):
        """Test cascade event recording."""
        await dependency_manager.initialize()
        
        service = "database"
        
        # Record cascade event
        await dependency_manager.record_cascade_event(service)
        
        assert service in dependency_manager._cascade_history
        assert len(dependency_manager._cascade_history[service]) == 1
        
        # Record another event
        await dependency_manager.record_cascade_event(service)
        assert len(dependency_manager._cascade_history[service]) == 2
    
    @pytest.mark.asyncio
    async def test_get_dependency_health_status(self, dependency_manager):
        """Test dependency health status retrieval."""
        await dependency_manager.initialize()
        
        status = await dependency_manager.get_dependency_health_status("web_server")
        
        assert "database" in status
        assert "cache" in status
        assert status["database"]["status"] == "healthy"
        assert "dependency_type" in status["database"]
        assert "criticality" in status["database"]
    
    @pytest.mark.asyncio
    async def test_validate_dependency_graph(self, dependency_manager):
        """Test dependency graph validation."""
        await dependency_manager.initialize()
        
        # Add invalid dependency relation
        dependency_manager._dependency_relations[("test", "invalid")] = DependencyRelation(
            dependent="test",
            dependency="invalid",
            dependency_type=DependencyTypeEnum.HARD,
            criticality=1.5,  # Invalid criticality
            fallback_strategy=None
        )
        
        issues = await dependency_manager.validate_dependency_graph()
        
        # Should find the invalid criticality
        assert any("Invalid criticality" in issue for issue in issues)
    
    @pytest.mark.asyncio
    async def test_get_dependency_statistics(self, dependency_manager):
        """Test dependency statistics retrieval."""
        await dependency_manager.initialize()
        
        stats = await dependency_manager.get_dependency_statistics()
        
        assert "total_services" in stats
        assert "total_dependencies" in stats
        assert "dependency_types" in stats
        assert "criticality_distribution" in stats
        assert stats["total_services"] > 0
        assert stats["total_dependencies"] >= 0
    
    @pytest.mark.asyncio
    async def test_cascade_risk_with_history(self, dependency_manager):
        """Test cascade risk calculation with historical data."""
        await dependency_manager.initialize()
        
        service = "cache"  # Use cache which has lower base criticality
        
        # First calculate risk without history
        risk_without_history = await dependency_manager._calculate_cascade_risk(
            service, ["web_server"], []
        )
        
        # Record some cascade events
        await dependency_manager.record_cascade_event(service)
        await dependency_manager.record_cascade_event(service)
        
        # Calculate cascade risk with history
        risk_with_history = await dependency_manager._calculate_cascade_risk(
            service, ["web_server"], []
        )
        
        # Risk should be higher with cascade history
        assert risk_with_history > risk_without_history
    
    @pytest.mark.asyncio
    async def test_recovery_plan_with_complex_dependencies(self, dependency_manager):
        """Test recovery plan with complex dependency relationships."""
        await dependency_manager.initialize()
        
        # Mock more complex dependency structure
        dependency_manager.service_registry.get_dependencies.side_effect = lambda service: {
            "frontend": {"api_gateway", "cdn"},
            "api_gateway": {"auth_service", "database"},
            "auth_service": {"database", "cache"},
            "cdn": set(),
            "database": set(),
            "cache": set()
        }.get(service, set())
        
        dependency_manager.service_registry.get_recovery_order.return_value = [
            "database", "cache", "cdn", "auth_service", "api_gateway", "frontend"
        ]
        
        failed_services = ["database", "api_gateway", "frontend"]
        plan = await dependency_manager.create_recovery_plan(failed_services)
        
        # Verify dependency order is respected
        db_index = plan.services.index("database")
        api_index = plan.services.index("api_gateway")
        frontend_index = plan.services.index("frontend")
        
        assert db_index < api_index  # Database before API gateway
        assert api_index < frontend_index  # API gateway before frontend
        
        # Verify parallel groups make sense
        assert len(plan.parallel_groups) > 1
        assert plan.estimated_total_time > 0


class TestDependencyManagerIntegration:
    """Integration tests for DependencyManager."""
    
    @pytest.mark.asyncio
    async def test_full_dependency_workflow(self):
        """Test complete dependency management workflow."""
        # Create mock service registry
        registry = AsyncMock(spec=ServiceRegistry)
        
        # Setup complex service structure
        services = {
            "load_balancer": Mock(
                config=Mock(
                    name="load_balancer",
                    dependencies=["web_server_1", "web_server_2"],
                    critical=True,
                    metadata={"criticality": 0.9}
                ),
                status=ServiceStatusEnum.HEALTHY,
                last_check=datetime.now(),
                consecutive_failures=0,
                recovery_in_progress=False
            ),
            "web_server_1": Mock(
                config=Mock(
                    name="web_server_1",
                    dependencies=["database", "cache"],
                    critical=False,
                    metadata={"criticality": 0.6}
                ),
                status=ServiceStatusEnum.FAILED,
                last_check=datetime.now(),
                consecutive_failures=2,
                recovery_in_progress=False
            ),
            "web_server_2": Mock(
                config=Mock(
                    name="web_server_2",
                    dependencies=["database", "cache"],
                    critical=False,
                    metadata={"criticality": 0.6}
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
                status=ServiceStatusEnum.FAILED,
                last_check=datetime.now(),
                consecutive_failures=1,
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
            )
        }
        
        registry.get_all_services.return_value = services
        registry.get_dependencies.side_effect = lambda service: {
            "load_balancer": {"web_server_1", "web_server_2"},
            "web_server_1": {"database", "cache"},
            "web_server_2": {"database", "cache"},
            "database": set(),
            "cache": set()
        }.get(service, set())
        
        registry.get_dependents.side_effect = lambda service: {
            "database": {"web_server_1", "web_server_2"},
            "cache": {"web_server_1", "web_server_2"},
            "web_server_1": {"load_balancer"},
            "web_server_2": {"load_balancer"},
            "load_balancer": set()
        }.get(service, set())
        
        registry.get_recovery_order.return_value = ["database", "web_server_1"]
        registry.validate_configuration.return_value = []
        
        # Initialize dependency manager
        dep_manager = DependencyManager(registry)
        await dep_manager.initialize()
        
        # Analyze database failure impact
        failure_context = FailureContext(
            service_name="database",
            failure_type=FailureTypeEnum.INFRASTRUCTURE,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=10),
            error_details="Database server crashed"
        )
        
        impact = await dep_manager.analyze_failure_impact("database", failure_context)
        
        # Verify impact analysis
        assert impact.failed_service == "database"
        assert "web_server_1" in impact.directly_affected
        assert "web_server_2" in impact.directly_affected
        assert "load_balancer" in impact.indirectly_affected
        assert impact.impact_level == ImpactLevelEnum.CRITICAL
        assert impact.cascade_risk > 0.6
        
        # Create recovery plan
        failed_services = ["database", "web_server_1"]
        plan = await dep_manager.create_recovery_plan(failed_services)
        
        # Verify recovery plan
        assert "database" in plan.services
        assert "web_server_1" in plan.services
        assert plan.services.index("database") < plan.services.index("web_server_1")
        assert len(plan.parallel_groups) > 0
        assert plan.estimated_total_time > 0
        assert "database" in plan.critical_path
        
        # Test graceful degradation
        degradation_results = await dep_manager.enable_graceful_degradation(
            "database", ["web_server_1", "web_server_2"]
        )
        
        assert "web_server_1" in degradation_results
        assert "web_server_2" in degradation_results
        
        # Get dependency statistics
        stats = await dep_manager.get_dependency_statistics()
        assert stats["total_services"] == 5
        assert stats["total_dependencies"] > 0


if __name__ == "__main__":
    pytest.main([__file__])