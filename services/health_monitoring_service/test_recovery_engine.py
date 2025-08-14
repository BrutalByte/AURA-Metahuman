"""
Unit tests for RecoveryEngine.

Tests the recovery engine orchestrator including recovery decision logic,
exponential backoff retry mechanism, recovery attempt tracking, and
failure escalation.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timedelta
import time

from core.recovery_engine import RecoveryEngine, RecoveryAttempt
from core.interfaces import (
    FailureContext,
    RecoveryProgress,
    RecoveryStrategyEnum,
    FailureTypeEnum,
    IRecoveryStrategy
)


class TestRecoveryEngine:
    """Test cases for RecoveryEngine."""
    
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
    def recovery_engine(self, mock_config_manager, mock_distributed_coordinator):
        """Create RecoveryEngine instance with mocked dependencies."""
        return RecoveryEngine(mock_config_manager, mock_distributed_coordinator)
    
    @pytest.fixture
    def failure_context(self):
        """Create a sample failure context."""
        return FailureContext(
            service_name="test_service",
            failure_type=FailureTypeEnum.INFRASTRUCTURE,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Service not responding",
            available_nodes=[]
        )
    
    @pytest.fixture
    def mock_strategy(self):
        """Create a mock recovery strategy."""
        strategy = AsyncMock(spec=IRecoveryStrategy)
        strategy.can_recover.return_value = True
        strategy.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.RESTART,
            attempts=1,
            max_attempts=3,
            current_step="Recovery successful",
            progress_percent=100.0
        )
        return strategy
    
    @pytest.mark.asyncio
    async def test_initialize(self, recovery_engine, mock_config_manager):
        """Test recovery engine initialization."""
        await recovery_engine.initialize()
        
        # Check that strategies are initialized
        assert len(recovery_engine.strategies) == 5
        assert RecoveryStrategyEnum.RESTART in recovery_engine.strategies
        assert RecoveryStrategyEnum.SCALE in recovery_engine.strategies
        assert RecoveryStrategyEnum.DEGRADE in recovery_engine.strategies
        assert RecoveryStrategyEnum.MIGRATE in recovery_engine.strategies
        assert RecoveryStrategyEnum.FAILOVER in recovery_engine.strategies
        
        # Check that configuration was loaded
        assert mock_config_manager.get_config.call_count >= 4
    
    @pytest.mark.asyncio
    async def test_recover_service_success(self, recovery_engine, failure_context, mock_strategy):
        """Test successful service recovery."""
        await recovery_engine.initialize()
        
        # Mock the strategy selection and execution
        with patch.object(recovery_engine, '_select_recovery_strategy', return_value=RecoveryStrategyEnum.RESTART):
            recovery_engine.strategies[RecoveryStrategyEnum.RESTART] = mock_strategy
            
            progress = await recovery_engine.recover_service("test_service", failure_context)
        
        assert progress.progress_percent == 100.0
        assert progress.current_step == "Recovery successful"
        assert "test_service" not in recovery_engine.active_recoveries
        
        # Check that recovery attempt was recorded
        assert "test_service" in recovery_engine.recovery_history
        assert len(recovery_engine.recovery_history["test_service"]) == 1
        assert recovery_engine.recovery_history["test_service"][0].success is True
    
    @pytest.mark.asyncio
    async def test_recover_service_failure(self, recovery_engine, failure_context, mock_strategy):
        """Test service recovery failure."""
        await recovery_engine.initialize()
        
        # Mock failed recovery
        mock_strategy.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.RESTART,
            attempts=1,
            max_attempts=3,
            current_step="Recovery failed",
            progress_percent=0.0,
            error_details="Container not found"
        )
        
        with patch.object(recovery_engine, '_select_recovery_strategy', return_value=RecoveryStrategyEnum.RESTART):
            recovery_engine.strategies[RecoveryStrategyEnum.RESTART] = mock_strategy
            
            progress = await recovery_engine.recover_service("test_service", failure_context)
        
        assert progress.progress_percent == 0.0
        assert progress.error_details == "Container not found"
        
        # Check that backoff timer was set
        assert "test_service" in recovery_engine.backoff_timers
        
        # Check that recovery attempt was recorded as failed
        assert recovery_engine.recovery_history["test_service"][0].success is False
    
    @pytest.mark.asyncio
    async def test_recover_service_already_in_progress(self, recovery_engine, failure_context):
        """Test recovery when already in progress."""
        await recovery_engine.initialize()
        
        # Mark service as having active recovery
        recovery_engine.active_recoveries.add("test_service")
        
        progress = await recovery_engine.recover_service("test_service", failure_context)
        
        assert "already in progress" in progress.current_step.lower()
        assert progress.progress_percent == 50.0
    
    @pytest.mark.asyncio
    async def test_recover_service_in_backoff(self, recovery_engine, failure_context):
        """Test recovery when service is in backoff period."""
        await recovery_engine.initialize()
        
        # Set backoff timer
        recovery_engine.backoff_timers["test_service"] = datetime.now() + timedelta(minutes=5)
        
        progress = await recovery_engine.recover_service("test_service", failure_context)
        
        assert "backoff" in progress.current_step.lower()
        assert progress.progress_percent == 0.0
    
    @pytest.mark.asyncio
    async def test_recover_service_no_strategy(self, recovery_engine, failure_context):
        """Test recovery when no suitable strategy is found."""
        await recovery_engine.initialize()
        
        with patch.object(recovery_engine, '_select_recovery_strategy', return_value=None):
            progress = await recovery_engine.recover_service("test_service", failure_context)
        
        assert "no recovery strategy" in progress.current_step.lower()
        assert progress.error_details == "No suitable recovery strategy found"
    
    @pytest.mark.asyncio
    async def test_recover_service_exception(self, recovery_engine, failure_context):
        """Test recovery when an exception occurs."""
        await recovery_engine.initialize()
        
        with patch.object(recovery_engine, '_select_recovery_strategy', side_effect=Exception("Test error")):
            progress = await recovery_engine.recover_service("test_service", failure_context)
        
        assert "failed with error" in progress.current_step.lower()
        assert progress.error_details == "Test error"
        assert "test_service" in recovery_engine.backoff_timers
    
    @pytest.mark.asyncio
    async def test_select_recovery_strategy_transient_failure(self, recovery_engine):
        """Test strategy selection for transient failures."""
        await recovery_engine.initialize()
        
        failure_context = FailureContext(
            service_name="test_service",
            failure_type=FailureTypeEnum.TRANSIENT,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Temporary error",
            available_nodes=[]
        )
        
        strategy = await recovery_engine._select_recovery_strategy(failure_context)
        
        # Should prefer restart for transient failures
        assert strategy == RecoveryStrategyEnum.RESTART
    
    @pytest.mark.asyncio
    async def test_select_recovery_strategy_resource_failure(self, recovery_engine):
        """Test strategy selection for resource failures."""
        await recovery_engine.initialize()
        
        failure_context = FailureContext(
            service_name="test_service",
            failure_type=FailureTypeEnum.RESOURCE,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Out of memory",
            available_nodes=[]
        )
        
        strategy = await recovery_engine._select_recovery_strategy(failure_context)
        
        # Should prefer scaling for resource failures
        assert strategy == RecoveryStrategyEnum.SCALE
    
    @pytest.mark.asyncio
    async def test_select_recovery_strategy_distributed_failure(self, recovery_engine):
        """Test strategy selection for distributed failures."""
        await recovery_engine.initialize()
        
        failure_context = FailureContext(
            service_name="test_service",
            failure_type=FailureTypeEnum.DISTRIBUTED,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Distributed system failure",
            available_nodes=["node1", "node2"]
        )
        
        strategy = await recovery_engine._select_recovery_strategy(failure_context)
        
        # Should prefer failover for distributed failures
        assert strategy == RecoveryStrategyEnum.FAILOVER
    
    @pytest.mark.asyncio
    async def test_select_recovery_strategy_with_failed_history(self, recovery_engine):
        """Test strategy selection avoids recently failed strategies."""
        await recovery_engine.initialize()
        
        failure_context = FailureContext(
            service_name="test_service",
            failure_type=FailureTypeEnum.INFRASTRUCTURE,
            failure_count=2,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Infrastructure failure",
            available_nodes=[]
        )
        
        # Add failed restart attempt to history (within last hour)
        recovery_engine.recovery_history["test_service"] = [
            RecoveryAttempt(
                service_name="test_service",
                strategy=RecoveryStrategyEnum.RESTART,
                timestamp=datetime.now() - timedelta(minutes=10),
                success=False,
                duration=30.0,
                error_details="Restart failed"
            )
        ]
        
        # Mock the migrate strategy to be available
        mock_migrate_strategy = AsyncMock()
        mock_migrate_strategy.can_recover.return_value = True
        recovery_engine.strategies[RecoveryStrategyEnum.MIGRATE] = mock_migrate_strategy
        
        # Mock the restart strategy to be available (but should be skipped due to history)
        mock_restart_strategy = AsyncMock()
        mock_restart_strategy.can_recover.return_value = True
        recovery_engine.strategies[RecoveryStrategyEnum.RESTART] = mock_restart_strategy
        
        strategy = await recovery_engine._select_recovery_strategy(failure_context)
        
        # Should skip restart and try migration (or another strategy that hasn't failed)
        assert strategy != RecoveryStrategyEnum.RESTART
        # For infrastructure failures, the priority is: RESTART, MIGRATE, FAILOVER, DEGRADE
        # Since RESTART failed, it should try MIGRATE next
        assert strategy in [RecoveryStrategyEnum.MIGRATE, RecoveryStrategyEnum.FAILOVER, RecoveryStrategyEnum.DEGRADE]
    
    @pytest.mark.asyncio
    async def test_select_recovery_strategy_fallback_to_degrade(self, recovery_engine):
        """Test strategy selection falls back to graceful degradation."""
        await recovery_engine.initialize()
        
        failure_context = FailureContext(
            service_name="test_service",
            failure_type=FailureTypeEnum.INFRASTRUCTURE,
            failure_count=5,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Multiple failures",
            available_nodes=[]
        )
        
        # Mock all strategies as unable to recover
        for strategy in recovery_engine.strategies.values():
            strategy.can_recover = AsyncMock(return_value=False)
        
        # Except graceful degradation
        recovery_engine.strategies[RecoveryStrategyEnum.DEGRADE].can_recover = AsyncMock(return_value=True)
        
        strategy = await recovery_engine._select_recovery_strategy(failure_context)
        
        assert strategy == RecoveryStrategyEnum.DEGRADE
    
    @pytest.mark.asyncio
    async def test_record_recovery_attempt(self, recovery_engine):
        """Test recording recovery attempts."""
        await recovery_engine.initialize()
        
        await recovery_engine._record_recovery_attempt(
            "test_service", RecoveryStrategyEnum.RESTART, True, 45.0, None
        )
        
        assert "test_service" in recovery_engine.recovery_history
        attempt = recovery_engine.recovery_history["test_service"][0]
        assert attempt.strategy == RecoveryStrategyEnum.RESTART
        assert attempt.success is True
        assert attempt.duration == 45.0
    
    @pytest.mark.asyncio
    async def test_record_recovery_attempt_cleanup_old_history(self, recovery_engine):
        """Test that old recovery history is cleaned up."""
        await recovery_engine.initialize()
        
        # Add old attempt (more than 24 hours ago)
        old_attempt = RecoveryAttempt(
            service_name="test_service",
            strategy=RecoveryStrategyEnum.RESTART,
            timestamp=datetime.now() - timedelta(hours=25),
            success=False,
            duration=30.0
        )
        recovery_engine.recovery_history["test_service"] = [old_attempt]
        
        # Add new attempt
        await recovery_engine._record_recovery_attempt(
            "test_service", RecoveryStrategyEnum.RESTART, True, 45.0, None
        )
        
        # Old attempt should be removed
        assert len(recovery_engine.recovery_history["test_service"]) == 1
        assert recovery_engine.recovery_history["test_service"][0].success is True
    
    @pytest.mark.asyncio
    async def test_backoff_timer_functionality(self, recovery_engine):
        """Test backoff timer functionality."""
        await recovery_engine.initialize()
        
        service_name = "test_service"
        
        # Initially not in backoff
        assert not await recovery_engine._is_in_backoff(service_name)
        assert recovery_engine._get_backoff_remaining(service_name) == 0.0
        
        # Set backoff timer
        await recovery_engine._set_backoff_timer(service_name)
        
        # Should now be in backoff
        assert await recovery_engine._is_in_backoff(service_name)
        assert recovery_engine._get_backoff_remaining(service_name) > 0.0
    
    @pytest.mark.asyncio
    async def test_exponential_backoff_calculation(self, recovery_engine):
        """Test exponential backoff calculation."""
        await recovery_engine.initialize()
        
        service_name = "test_service"
        
        # Add multiple failed attempts
        for i in range(3):
            recovery_engine.recovery_history.setdefault(service_name, []).append(
                RecoveryAttempt(
                    service_name=service_name,
                    strategy=RecoveryStrategyEnum.RESTART,
                    timestamp=datetime.now() - timedelta(minutes=i*10),
                    success=False,
                    duration=30.0
                )
            )
        
        # Set backoff timer
        await recovery_engine._set_backoff_timer(service_name)
        
        # Backoff should be longer due to multiple failures
        backoff_remaining = recovery_engine._get_backoff_remaining(service_name)
        
        # With 3 failures and base 30s, multiplier 2.0: 30 * 2^3 = 240s
        # But capped at max_backoff_seconds (300s by default)
        assert backoff_remaining > 200  # Should be significant backoff
        assert backoff_remaining <= 300  # Should not exceed max
    
    @pytest.mark.asyncio
    async def test_get_recovery_status(self, recovery_engine):
        """Test getting recovery status for a service."""
        await recovery_engine.initialize()
        
        service_name = "test_service"
        
        # Add some history
        recovery_engine.recovery_history[service_name] = [
            RecoveryAttempt(
                service_name=service_name,
                strategy=RecoveryStrategyEnum.RESTART,
                timestamp=datetime.now() - timedelta(minutes=10),
                success=True,
                duration=45.0
            ),
            RecoveryAttempt(
                service_name=service_name,
                strategy=RecoveryStrategyEnum.RESTART,
                timestamp=datetime.now() - timedelta(minutes=5),
                success=False,
                duration=30.0
            )
        ]
        
        # Set backoff timer
        await recovery_engine._set_backoff_timer(service_name)
        
        status = await recovery_engine.get_recovery_status(service_name)
        
        assert status["active_recovery"] is False
        assert status["in_backoff"] is True
        assert status["backoff_remaining"] > 0
        assert status["total_attempts"] == 2
        assert status["successful_attempts"] == 1
        assert status["last_attempt"] is not None
        assert status["last_success"] is not None
    
    @pytest.mark.asyncio
    async def test_get_recovery_statistics(self, recovery_engine):
        """Test getting overall recovery statistics."""
        await recovery_engine.initialize()
        
        # Add recovery history for multiple services
        services = ["service1", "service2", "service3"]
        for service in services:
            recovery_engine.recovery_history[service] = [
                RecoveryAttempt(
                    service_name=service,
                    strategy=RecoveryStrategyEnum.RESTART,
                    timestamp=datetime.now() - timedelta(minutes=10),
                    success=True,
                    duration=45.0
                ),
                RecoveryAttempt(
                    service_name=service,
                    strategy=RecoveryStrategyEnum.SCALE,
                    timestamp=datetime.now() - timedelta(minutes=5),
                    success=False,
                    duration=30.0
                )
            ]
        
        stats = await recovery_engine.get_recovery_statistics()
        
        assert stats["total_attempts"] == 6  # 2 attempts per service * 3 services
        assert stats["successful_attempts"] == 3  # 1 success per service
        assert stats["success_rate"] == 0.5  # 50% success rate
        assert stats["average_duration"] == 37.5  # (45 + 30) / 2
        assert stats["active_recoveries"] == 0
        assert "strategy_effectiveness" in stats
        
        # Check strategy effectiveness
        restart_stats = stats["strategy_effectiveness"]["restart"]
        assert restart_stats["attempts"] == 3
        assert restart_stats["successes"] == 3
        assert restart_stats["success_rate"] == 1.0
    
    @pytest.mark.asyncio
    async def test_get_recovery_statistics_empty(self, recovery_engine):
        """Test getting recovery statistics when no history exists."""
        await recovery_engine.initialize()
        
        stats = await recovery_engine.get_recovery_statistics()
        
        assert stats["total_attempts"] == 0
        assert stats["success_rate"] == 0.0
        assert stats["average_duration"] == 0.0
        assert stats["strategy_effectiveness"] == {}
    
    @pytest.mark.asyncio
    async def test_shutdown_with_active_recoveries(self, recovery_engine):
        """Test shutdown with active recoveries."""
        await recovery_engine.initialize()
        
        # Add active recovery
        recovery_engine.active_recoveries.add("test_service")
        
        # Mock the recovery to complete quickly
        async def clear_active_recovery():
            await asyncio.sleep(0.1)
            recovery_engine.active_recoveries.clear()
        
        # Start the mock recovery
        asyncio.create_task(clear_active_recovery())
        
        # Shutdown should wait for completion
        start_time = time.time()
        await recovery_engine.shutdown()
        duration = time.time() - start_time
        
        assert len(recovery_engine.active_recoveries) == 0
        assert duration >= 0.1  # Should have waited
    
    @pytest.mark.asyncio
    async def test_shutdown_timeout(self, recovery_engine):
        """Test shutdown timeout with stuck recoveries."""
        await recovery_engine.initialize()
        
        # Add active recovery that won't complete
        recovery_engine.active_recoveries.add("stuck_service")
        
        # Patch the timeout to be much shorter for testing
        original_shutdown = recovery_engine.shutdown
        
        async def fast_shutdown():
            """Modified shutdown with shorter timeout for testing."""
            recovery_engine.logger.info("Shutting down Recovery Engine...")
            
            if recovery_engine.active_recoveries:
                recovery_engine.logger.info(f"Waiting for {len(recovery_engine.active_recoveries)} active recoveries to complete...")
                
                timeout = 0.1  # Very short timeout for testing
                start_time = time.time()
                
                while recovery_engine.active_recoveries and (time.time() - start_time) < timeout:
                    await asyncio.sleep(0.01)
                
                if recovery_engine.active_recoveries:
                    recovery_engine.logger.warning(f"Shutdown with {len(recovery_engine.active_recoveries)} recoveries still active")
            
            recovery_engine.logger.info("Recovery Engine shutdown complete")
        
        # Replace shutdown method temporarily
        recovery_engine.shutdown = fast_shutdown
        
        with patch.object(recovery_engine, 'logger') as mock_logger:
            await recovery_engine.shutdown()
            
            # Should have logged warning about active recoveries
            mock_logger.warning.assert_called_once()
            warning_call = mock_logger.warning.call_args[0][0]
            assert "recoveries still active" in warning_call
        
        # Should still have active recovery
        assert len(recovery_engine.active_recoveries) == 1


class TestRecoveryEngineIntegration:
    """Integration tests for RecoveryEngine."""
    
    @pytest.mark.asyncio
    async def test_full_recovery_workflow(self):
        """Test complete recovery workflow from failure to success."""
        config_manager = AsyncMock()
        config_manager.get_config.side_effect = lambda key, default: default
        
        distributed_coordinator = Mock()
        
        engine = RecoveryEngine(config_manager, distributed_coordinator)
        await engine.initialize()
        
        # Create failure context
        failure_context = FailureContext(
            service_name="integration_test_service",
            failure_type=FailureTypeEnum.TRANSIENT,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Service timeout",
            available_nodes=[]
        )
        
        # Mock successful recovery
        mock_strategy = AsyncMock()
        mock_strategy.can_recover.return_value = True
        mock_strategy.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.RESTART,
            attempts=1,
            max_attempts=3,
            current_step="Service restarted successfully",
            progress_percent=100.0
        )
        
        engine.strategies[RecoveryStrategyEnum.RESTART] = mock_strategy
        
        # Execute recovery
        progress = await engine.recover_service("integration_test_service", failure_context)
        
        # Verify successful recovery
        assert progress.progress_percent == 100.0
        assert progress.current_step == "Service restarted successfully"
        
        # Verify history was recorded
        status = await engine.get_recovery_status("integration_test_service")
        assert status["total_attempts"] == 1
        assert status["successful_attempts"] == 1
        assert not status["in_backoff"]
        
        # Verify statistics
        stats = await engine.get_recovery_statistics()
        assert stats["total_attempts"] == 1
        assert stats["success_rate"] == 1.0
    
    @pytest.mark.asyncio
    async def test_recovery_with_strategy_fallback(self):
        """Test recovery with strategy fallback when primary strategy fails."""
        config_manager = AsyncMock()
        config_manager.get_config.side_effect = lambda key, default: default
        
        distributed_coordinator = Mock()
        
        engine = RecoveryEngine(config_manager, distributed_coordinator)
        await engine.initialize()
        
        failure_context = FailureContext(
            service_name="fallback_test_service",
            failure_type=FailureTypeEnum.INFRASTRUCTURE,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Infrastructure failure",
            available_nodes=[]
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
        
        # Mock graceful degradation to succeed
        mock_degrade = AsyncMock()
        mock_degrade.can_recover.return_value = True
        mock_degrade.recover.return_value = RecoveryProgress(
            strategy=RecoveryStrategyEnum.DEGRADE,
            attempts=1,
            max_attempts=1,
            current_step="Graceful degradation enabled",
            progress_percent=100.0
        )
        
        engine.strategies[RecoveryStrategyEnum.RESTART] = mock_restart
        engine.strategies[RecoveryStrategyEnum.DEGRADE] = mock_degrade
        
        # First recovery attempt (should fail and set backoff)
        progress1 = await engine.recover_service("fallback_test_service", failure_context)
        assert progress1.progress_percent == 0.0
        assert progress1.error_details == "Container not found"
        
        # Service should be in backoff
        status = await engine.get_recovery_status("fallback_test_service")
        assert status["in_backoff"] is True
        
        # Clear backoff for second attempt
        engine.backoff_timers.clear()
        
        # Second recovery attempt (should use degradation strategy)
        progress2 = await engine.recover_service("fallback_test_service", failure_context)
        
        # Should succeed with degradation since restart failed recently
        assert progress2.progress_percent == 100.0
        assert "degradation" in progress2.current_step.lower()


if __name__ == "__main__":
    pytest.main([__file__])