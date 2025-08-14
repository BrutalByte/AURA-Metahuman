"""
Integration tests for recovery workflows.

Tests the complete integration between health monitoring, failure detection,
recovery strategy selection, and recovery execution.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta

from core.recovery_engine import RecoveryEngine
from core.health_monitor import HealthMonitorService
from core.interfaces import (
    FailureContext,
    RecoveryProgress,
    RecoveryStrategyEnum,
    FailureTypeEnum,
    ServiceStatusEnum,
    HealthStatus
)


class TestRecoveryWorkflowIntegration:
    """Integration tests for complete recovery workflows."""
    
    @pytest.fixture
    def mock_config_manager(self):
        """Mock configuration manager."""
        config_manager = AsyncMock()
        config_manager.get_config.side_effect = lambda key, default: default
        return config_manager
    
    @pytest.fixture
    def mock_distributed_coordinator(self):
        """Mock distributed coordinator."""
        return Mock()
    
    @pytest.fixture
    def mock_health_checker(self):
        """Mock health checker."""
        checker = AsyncMock()
        checker.check_health.return_value = HealthStatus(
            service_name="test_service",
            status=ServiceStatusEnum.FAILED,
            last_check=datetime.now(),
            response_time=0.0,
            error_details="Service not responding"
        )
        return checker
    
    @pytest.fixture
    def recovery_engine(self, mock_config_manager, mock_distributed_coordinator):
        """Create RecoveryEngine instance."""
        return RecoveryEngine(mock_config_manager, mock_distributed_coordinator)
    
    @pytest.fixture
    def health_monitor(self, mock_config_manager, mock_health_checker):
        """Create HealthMonitorService instance."""
        # Create mock dependencies for HealthMonitorService
        mock_recovery_engine = Mock()
        mock_metrics_collector = Mock()
        mock_websocket_manager = Mock()
        
        monitor = HealthMonitorService(
            mock_config_manager, 
            mock_recovery_engine, 
            mock_metrics_collector, 
            mock_websocket_manager
        )
        monitor.health_checker = mock_health_checker
        return monitor
    
    @pytest.mark.asyncio
    async def test_complete_failure_to_recovery_workflow(self, recovery_engine, health_monitor):
        """Test complete workflow from failure detection to successful recovery."""
        await recovery_engine.initialize()
        
        # Step 1: Simulate service failure detection
        service_name = "test_service"
        
        # Mock health status showing failure
        failed_health = HealthStatus(
            service_name=service_name,
            status=ServiceStatusEnum.FAILED,
            last_check=datetime.now(),
            response_time=0.0,
            error_details="Connection timeout"
        )
        
        # Step 2: Create failure context from health status
        failure_context = FailureContext(
            service_name=service_name,
            failure_type=FailureTypeEnum.TRANSIENT,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details=failed_health.error_details,
            available_nodes=[]
        )
        
        # Step 3: Mock successful recovery strategy
        mock_restart_strategy = AsyncMock()
        mock_restart_strategy.can_recover.return_value = True
        mock_restart_strategy.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.RESTART,
            attempts=1,
            max_attempts=3,
            current_step="Container restarted successfully",
            progress_percent=100.0
        )
        
        recovery_engine.strategies[RecoveryStrategyEnum.RESTART] = mock_restart_strategy
        
        # Step 4: Execute recovery
        recovery_progress = await recovery_engine.recover_service(service_name, failure_context)
        
        # Step 5: Verify successful recovery
        assert recovery_progress.progress_percent == 100.0
        assert recovery_progress.current_step == "Container restarted successfully"
        assert recovery_progress.error_details is None
        
        # Step 6: Verify recovery was recorded
        recovery_status = await recovery_engine.get_recovery_status(service_name)
        assert recovery_status["total_attempts"] == 1
        assert recovery_status["successful_attempts"] == 1
        assert not recovery_status["in_backoff"]
        
        # Step 7: Verify strategy was called correctly
        mock_restart_strategy.can_recover.assert_called_once_with(failure_context)
        mock_restart_strategy.recover.assert_called_once_with(failure_context)
    
    @pytest.mark.asyncio
    async def test_multi_strategy_fallback_workflow(self, recovery_engine):
        """Test workflow with multiple strategy attempts and fallback."""
        await recovery_engine.initialize()
        
        service_name = "multi_strategy_service"
        
        # Create failure context for infrastructure failure
        failure_context = FailureContext(
            service_name=service_name,
            failure_type=FailureTypeEnum.INFRASTRUCTURE,
            failure_count=2,
            last_success=datetime.now() - timedelta(minutes=10),
            error_details="Node failure detected",
            available_nodes=["backup_node1"]
        )
        
        # Mock restart strategy to fail
        mock_restart = AsyncMock()
        mock_restart.can_recover.return_value = True
        mock_restart.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.RESTART,
            attempts=1,
            max_attempts=3,
            current_step="Restart failed",
            progress_percent=0.0,
            error_details="Container not found"
        )
        
        # Mock migration strategy to succeed
        mock_migrate = AsyncMock()
        mock_migrate.can_recover.return_value = True
        mock_migrate.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.MIGRATE,
            attempts=1,
            max_attempts=2,
            current_step="Service migrated to backup node",
            progress_percent=100.0
        )
        
        recovery_engine.strategies[RecoveryStrategyEnum.RESTART] = mock_restart
        recovery_engine.strategies[RecoveryStrategyEnum.MIGRATE] = mock_migrate
        
        # First recovery attempt (restart should fail)
        progress1 = await recovery_engine.recover_service(service_name, failure_context)
        
        assert progress1.progress_percent == 0.0
        assert progress1.error_details == "Container not found"
        
        # Service should be in backoff
        status = await recovery_engine.get_recovery_status(service_name)
        assert status["in_backoff"] is True
        assert status["total_attempts"] == 1
        assert status["successful_attempts"] == 0
        
        # Clear backoff for second attempt
        recovery_engine.backoff_timers.clear()
        
        # Second recovery attempt (should use migration)
        progress2 = await recovery_engine.recover_service(service_name, failure_context)
        
        assert progress2.progress_percent == 100.0
        assert "migrated" in progress2.current_step.lower()
        
        # Verify final status
        final_status = await recovery_engine.get_recovery_status(service_name)
        assert final_status["total_attempts"] == 2
        assert final_status["successful_attempts"] == 1
        assert not final_status["in_backoff"]
    
    @pytest.mark.asyncio
    async def test_resource_failure_scaling_workflow(self, recovery_engine):
        """Test workflow for resource failures with scaling strategy."""
        await recovery_engine.initialize()
        
        service_name = "resource_intensive_service"
        
        # Create resource failure context
        failure_context = FailureContext(
            service_name=service_name,
            failure_type=FailureTypeEnum.RESOURCE,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=3),
            error_details="Out of memory error",
            resource_constraints={"memory_usage": 95, "cpu_usage": 80}
        )
        
        # Mock scaling strategy to succeed
        mock_scale = AsyncMock()
        mock_scale.can_recover.return_value = True
        mock_scale.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.SCALE,
            attempts=1,
            max_attempts=2,
            current_step="Memory limit increased to 4GB",
            progress_percent=100.0
        )
        
        recovery_engine.strategies[RecoveryStrategyEnum.SCALE] = mock_scale
        
        # Execute recovery
        progress = await recovery_engine.recover_service(service_name, failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.SCALE
        assert progress.progress_percent == 100.0
        assert "memory limit increased" in progress.current_step.lower()
        
        # Verify scaling strategy was selected for resource failure
        mock_scale.can_recover.assert_called_once_with(failure_context)
        mock_scale.recover.assert_called_once_with(failure_context)
    
    @pytest.mark.asyncio
    async def test_distributed_failure_workflow(self, recovery_engine):
        """Test workflow for distributed system failures."""
        await recovery_engine.initialize()
        
        service_name = "distributed_service"
        
        # Create distributed failure context
        failure_context = FailureContext(
            service_name=service_name,
            failure_type=FailureTypeEnum.DISTRIBUTED,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=15),
            error_details="Distributed consensus failure",
            available_nodes=["node1", "node2", "node3"]
        )
        
        # Mock failover strategy to succeed
        mock_failover = AsyncMock()
        mock_failover.can_recover.return_value = True
        mock_failover.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.FAILOVER,
            attempts=1,
            max_attempts=3,
            current_step="Failed over to secondary cluster",
            progress_percent=100.0
        )
        
        recovery_engine.strategies[RecoveryStrategyEnum.FAILOVER] = mock_failover
        
        # Execute recovery
        progress = await recovery_engine.recover_service(service_name, failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.FAILOVER
        assert progress.progress_percent == 100.0
        assert "failed over" in progress.current_step.lower()
        
        # Verify failover strategy was selected for distributed failure
        mock_failover.can_recover.assert_called_once_with(failure_context)
        mock_failover.recover.assert_called_once_with(failure_context)
    
    @pytest.mark.asyncio
    async def test_graceful_degradation_fallback_workflow(self, recovery_engine):
        """Test workflow that falls back to graceful degradation."""
        await recovery_engine.initialize()
        
        service_name = "critical_service"
        
        # Create failure context
        failure_context = FailureContext(
            service_name=service_name,
            failure_type=FailureTypeEnum.CONFIGURATION,
            failure_count=3,
            last_success=datetime.now() - timedelta(hours=1),
            error_details="Configuration corruption detected"
        )
        
        # Mock all primary strategies to fail
        strategies_to_mock = [
            RecoveryStrategyEnum.RESTART,
            RecoveryStrategyEnum.SCALE,
            RecoveryStrategyEnum.MIGRATE,
            RecoveryStrategyEnum.FAILOVER
        ]
        
        for strategy_enum in strategies_to_mock:
            mock_strategy = AsyncMock()
            mock_strategy.can_recover.return_value = False  # Cannot recover
            recovery_engine.strategies[strategy_enum] = mock_strategy
        
        # Mock graceful degradation to succeed
        mock_degrade = AsyncMock()
        mock_degrade.can_recover.return_value = True
        mock_degrade.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.DEGRADE,
            attempts=1,
            max_attempts=1,
            current_step="Graceful degradation: Basic functionality enabled",
            progress_percent=100.0
        )
        
        recovery_engine.strategies[RecoveryStrategyEnum.DEGRADE] = mock_degrade
        
        # Execute recovery
        progress = await recovery_engine.recover_service(service_name, failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.DEGRADE
        assert progress.progress_percent == 100.0
        assert "graceful degradation" in progress.current_step.lower()
        
        # Verify degradation was used as fallback
        mock_degrade.can_recover.assert_called_once_with(failure_context)
        mock_degrade.recover.assert_called_once_with(failure_context)
    
    @pytest.mark.asyncio
    async def test_exponential_backoff_workflow(self, recovery_engine):
        """Test exponential backoff behavior across multiple failures."""
        await recovery_engine.initialize()
        
        service_name = "unstable_service"
        
        # Create failure context
        failure_context = FailureContext(
            service_name=service_name,
            failure_type=FailureTypeEnum.TRANSIENT,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Intermittent failure"
        )
        
        # Mock strategy to always fail
        mock_restart = AsyncMock()
        mock_restart.can_recover.return_value = True
        mock_restart.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.RESTART,
            attempts=1,
            max_attempts=3,
            current_step="Recovery failed",
            progress_percent=0.0,
            error_details="Service still unresponsive"
        )
        
        recovery_engine.strategies[RecoveryStrategyEnum.RESTART] = mock_restart
        
        # First failure - should set initial backoff
        progress1 = await recovery_engine.recover_service(service_name, failure_context)
        assert progress1.progress_percent == 0.0
        
        status1 = await recovery_engine.get_recovery_status(service_name)
        assert status1["in_backoff"] is True
        backoff1 = status1["backoff_remaining"]
        
        # Clear backoff and add more failure history
        recovery_engine.backoff_timers.clear()
        
        # Second failure - should fall back to graceful degradation since restart failed recently
        progress2 = await recovery_engine.recover_service(service_name, failure_context)
        
        # Should succeed with graceful degradation as fallback
        assert progress2.strategy == RecoveryStrategyEnum.DEGRADE
        assert progress2.progress_percent == 100.0
        
        status2 = await recovery_engine.get_recovery_status(service_name)
        
        # Verify multiple attempts were recorded
        assert status2["total_attempts"] == 2
        assert status2["successful_attempts"] == 1  # Degradation succeeded
        
        # Test the backoff behavior by checking that restart was avoided
        # due to recent failure history
        assert len(recovery_engine.recovery_history[service_name]) == 2
        restart_attempts = [a for a in recovery_engine.recovery_history[service_name] 
                          if a.strategy == RecoveryStrategyEnum.RESTART]
        degrade_attempts = [a for a in recovery_engine.recovery_history[service_name] 
                          if a.strategy == RecoveryStrategyEnum.DEGRADE]
        
        assert len(restart_attempts) == 1  # Only one restart attempt
        assert len(degrade_attempts) == 1  # One degradation attempt
    
    @pytest.mark.asyncio
    async def test_concurrent_recovery_prevention(self, recovery_engine):
        """Test that concurrent recoveries for the same service are prevented."""
        await recovery_engine.initialize()
        
        service_name = "concurrent_test_service"
        
        failure_context = FailureContext(
            service_name=service_name,
            failure_type=FailureTypeEnum.TRANSIENT,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Service timeout"
        )
        
        # Mock strategy with slow recovery
        mock_restart = AsyncMock()
        mock_restart.can_recover.return_value = True
        
        async def slow_recovery(context):
            await asyncio.sleep(0.2)  # Simulate slow recovery
            return RecoveryProgress(
                strategy=RecoveryStrategyEnum.RESTART,
                attempts=1,
                max_attempts=3,
                current_step="Recovery completed",
                progress_percent=100.0
            )
        
        mock_restart.recover = slow_recovery
        recovery_engine.strategies[RecoveryStrategyEnum.RESTART] = mock_restart
        
        # Start two concurrent recovery attempts
        task1 = asyncio.create_task(
            recovery_engine.recover_service(service_name, failure_context)
        )
        task2 = asyncio.create_task(
            recovery_engine.recover_service(service_name, failure_context)
        )
        
        # Wait for both to complete
        progress1, progress2 = await asyncio.gather(task1, task2)
        
        # One should succeed, one should be blocked
        successful_recoveries = [p for p in [progress1, progress2] if p.progress_percent == 100.0]
        blocked_recoveries = [p for p in [progress1, progress2] if "already in progress" in p.current_step.lower()]
        
        assert len(successful_recoveries) == 1
        assert len(blocked_recoveries) == 1
        
        # Verify only one recovery attempt was recorded
        status = await recovery_engine.get_recovery_status(service_name)
        assert status["total_attempts"] == 1
        assert status["successful_attempts"] == 1
    
    @pytest.mark.asyncio
    async def test_recovery_statistics_aggregation(self, recovery_engine):
        """Test recovery statistics aggregation across multiple services."""
        await recovery_engine.initialize()
        
        # Create multiple services with different outcomes
        services = [
            ("service_success", True),
            ("service_failure", False),
            ("service_mixed", True),
            ("service_mixed", False)
        ]
        
        # Mock strategies
        mock_restart_success = AsyncMock()
        mock_restart_success.can_recover.return_value = True
        mock_restart_success.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.RESTART,
            attempts=1,
            max_attempts=3,
            current_step="Success",
            progress_percent=100.0
        )
        
        mock_restart_failure = AsyncMock()
        mock_restart_failure.can_recover.return_value = True
        mock_restart_failure.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.RESTART,
            attempts=1,
            max_attempts=3,
            current_step="Failed",
            progress_percent=0.0,
            error_details="Recovery failed"
        )
        
        # Execute recoveries
        for service_name, should_succeed in services:
            failure_context = FailureContext(
                service_name=service_name,
                failure_type=FailureTypeEnum.TRANSIENT,
                failure_count=1,
                last_success=datetime.now() - timedelta(minutes=5),
                error_details="Test failure"
            )
            
            if should_succeed:
                recovery_engine.strategies[RecoveryStrategyEnum.RESTART] = mock_restart_success
            else:
                recovery_engine.strategies[RecoveryStrategyEnum.RESTART] = mock_restart_failure
            
            await recovery_engine.recover_service(service_name, failure_context)
            
            # Clear backoff for next attempt
            recovery_engine.backoff_timers.clear()
        
        # Get aggregated statistics
        stats = await recovery_engine.get_recovery_statistics()
        
        assert stats["total_attempts"] == 4
        assert stats["successful_attempts"] == 2
        assert stats["success_rate"] == 0.5
        assert "strategy_effectiveness" in stats
        
        # Check restart strategy effectiveness
        restart_stats = stats["strategy_effectiveness"]["restart"]
        assert restart_stats["attempts"] == 4
        assert restart_stats["successes"] == 2
        assert restart_stats["success_rate"] == 0.5


if __name__ == "__main__":
    pytest.main([__file__])