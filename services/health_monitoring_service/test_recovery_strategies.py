"""
Unit tests for recovery strategies.

Tests all recovery strategy implementations including RestartStrategy,
ResourceScalingStrategy, GracefulDegradationStrategy, ServiceMigrationStrategy,
and DistributedFailoverStrategy.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timedelta
import docker
from docker.errors import DockerException, NotFound, APIError

from core.recovery_strategies import (
    RestartStrategy,
    ResourceScalingStrategy, 
    GracefulDegradationStrategy,
    ServiceMigrationStrategy,
    DistributedFailoverStrategy
)
from core.interfaces import (
    FailureContext,
    RecoveryProgress,
    RecoveryStrategyEnum,
    FailureTypeEnum
)


class TestRestartStrategy:
    """Test cases for RestartStrategy."""
    
    @pytest.fixture
    def mock_docker_client(self):
        """Mock Docker client for testing."""
        mock_client = Mock()
        mock_client.ping.return_value = True
        mock_client.containers.list.return_value = []
        return mock_client
    
    @pytest.fixture
    def restart_strategy(self, mock_docker_client):
        """Create RestartStrategy instance with mocked Docker client."""
        with patch('docker.from_env', return_value=mock_docker_client):
            strategy = RestartStrategy()
            return strategy
    
    @pytest.fixture
    def failure_context(self):
        """Create a sample failure context."""
        return FailureContext(
            service_name="llm_service",
            failure_type=FailureTypeEnum.INFRASTRUCTURE,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=5),
            error_details="Service not responding",
            available_nodes=[]
        )
    
    def test_init_with_docker_available(self, mock_docker_client):
        """Test initialization when Docker is available."""
        with patch('docker.from_env', return_value=mock_docker_client):
            strategy = RestartStrategy()
            assert strategy.docker_client is not None
    
    def test_init_with_docker_unavailable(self):
        """Test initialization when Docker is unavailable."""
        with patch('docker.from_env', side_effect=DockerException("Docker not available")):
            strategy = RestartStrategy()
            assert strategy.docker_client is None
    
    @pytest.mark.asyncio
    async def test_can_recover_with_suitable_failure(self, restart_strategy, failure_context):
        """Test can_recover returns True for suitable failure types."""
        # Test infrastructure failure
        failure_context.failure_type = FailureTypeEnum.INFRASTRUCTURE
        assert await restart_strategy.can_recover(failure_context) is True
        
        # Test configuration failure
        failure_context.failure_type = FailureTypeEnum.CONFIGURATION
        assert await restart_strategy.can_recover(failure_context) is True
        
        # Test transient failure
        failure_context.failure_type = FailureTypeEnum.TRANSIENT
        assert await restart_strategy.can_recover(failure_context) is True
    
    @pytest.mark.asyncio
    async def test_can_recover_with_unsuitable_failure(self, restart_strategy, failure_context):
        """Test can_recover returns False for unsuitable failure types."""
        failure_context.failure_type = FailureTypeEnum.RESOURCE
        assert await restart_strategy.can_recover(failure_context) is False
    
    @pytest.mark.asyncio
    async def test_can_recover_without_docker(self, failure_context):
        """Test can_recover returns False when Docker is unavailable."""
        with patch('docker.from_env', side_effect=DockerException("Docker not available")):
            strategy = RestartStrategy()
            assert await strategy.can_recover(failure_context) is False
    
    @pytest.mark.asyncio
    async def test_recover_successful_restart(self, restart_strategy, failure_context):
        """Test successful container restart."""
        # Mock container
        mock_container = Mock()
        mock_container.status = 'running'
        mock_container.stop = Mock()
        mock_container.start = Mock()
        mock_container.reload = Mock()
        
        restart_strategy.docker_client.containers.get.return_value = mock_container
        
        # Mock asyncio.get_running_loop().run_in_executor
        with patch('asyncio.get_running_loop') as mock_loop:
            mock_executor = AsyncMock()
            mock_loop.return_value.run_in_executor = mock_executor
            mock_executor.side_effect = [
                mock_container,  # get container
                None,           # stop container
                None,           # start container
                None            # reload container
            ]
            
            with patch('asyncio.sleep', new_callable=AsyncMock):
                progress = await restart_strategy.recover(failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.RESTART
        assert progress.progress_percent == 100.0
        assert progress.current_step == "Restart successful"
        assert progress.error_details is None
    
    @pytest.mark.asyncio
    async def test_recover_container_not_found(self, restart_strategy, failure_context):
        """Test recovery when container is not found."""
        restart_strategy.docker_client.containers.get.side_effect = NotFound("Container not found")
        
        with patch('asyncio.get_running_loop') as mock_loop:
            mock_executor = AsyncMock()
            mock_loop.return_value.run_in_executor = mock_executor
            mock_executor.side_effect = NotFound("Container not found")
            
            progress = await restart_strategy.recover(failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.RESTART
        assert progress.progress_percent == 0.0
        assert progress.current_step == "Failed - container not found"
        assert "Container aura-llm_service-1 not found" in progress.error_details
    
    @pytest.mark.asyncio
    async def test_recover_docker_api_error(self, restart_strategy, failure_context):
        """Test recovery when Docker API returns an error."""
        mock_response = Mock()
        mock_response.status_code = 500
        api_error = APIError("API Error", response=mock_response)
        api_error.explanation = "Internal server error"
        
        with patch('asyncio.get_running_loop') as mock_loop:
            mock_executor = AsyncMock()
            mock_loop.return_value.run_in_executor = mock_executor
            mock_executor.side_effect = api_error
            
            progress = await restart_strategy.recover(failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.RESTART
        assert progress.progress_percent == 0.0
        assert progress.current_step == "Failed - Docker API error"
        assert "Docker API error" in progress.error_details
    
    @pytest.mark.asyncio
    async def test_recover_without_docker_client(self, failure_context):
        """Test recovery when Docker client is not available."""
        with patch('docker.from_env', side_effect=DockerException("Docker not available")):
            strategy = RestartStrategy()
            progress = await strategy.recover(failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.RESTART
        assert progress.progress_percent == 0.0
        assert progress.current_step == "Failed - Docker not available"
        assert progress.error_details == "Docker client not available"
    
    @pytest.mark.asyncio
    async def test_get_estimated_time(self, restart_strategy, failure_context):
        """Test estimated recovery time."""
        time_estimate = await restart_strategy.get_estimated_time(failure_context)
        assert time_estimate == 45.0
    
    def test_get_container_name_standard_service(self, restart_strategy):
        """Test container name mapping for standard services."""
        assert restart_strategy._get_container_name("llm_service") == "aura-llm_service-1"
        assert restart_strategy._get_container_name("memory_service") == "aura-memory_service-1"
    
    def test_get_container_name_custom_mapping(self):
        """Test container name mapping with custom configuration."""
        config = {
            'container_mappings': {
                'custom_service': 'my-custom-container'
            }
        }
        strategy = RestartStrategy(docker_config=config)
        assert strategy._get_container_name("custom_service") == "my-custom-container"
    
    def test_get_container_name_invalid_input(self, restart_strategy):
        """Test container name mapping with invalid input."""
        with pytest.raises(ValueError):
            restart_strategy._get_container_name("")
        
        with pytest.raises(ValueError):
            restart_strategy._get_container_name(None)
    
    def test_is_valid_container_name(self, restart_strategy):
        """Test container name validation."""
        assert restart_strategy._is_valid_container_name("aura-llm_service-1") is True
        assert restart_strategy._is_valid_container_name("valid-name") is True
        assert restart_strategy._is_valid_container_name("invalid name with spaces") is False
        assert restart_strategy._is_valid_container_name("") is False


class TestResourceScalingStrategy:
    """Test cases for ResourceScalingStrategy."""
    
    @pytest.fixture
    def scaling_strategy(self):
        """Create ResourceScalingStrategy instance."""
        with patch('docker.from_env', return_value=Mock()):
            return ResourceScalingStrategy()
    
    @pytest.fixture
    def failure_context(self):
        """Create a sample failure context for resource issues."""
        return FailureContext(
            service_name="memory_service",
            failure_type=FailureTypeEnum.RESOURCE,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=10),
            error_details="Out of memory",
            available_nodes=[]
        )
    
    @pytest.mark.asyncio
    async def test_can_recover_resource_failure(self, scaling_strategy, failure_context):
        """Test can_recover returns True for resource failures."""
        assert await scaling_strategy.can_recover(failure_context) is True
    
    @pytest.mark.asyncio
    async def test_can_recover_non_resource_failure(self, scaling_strategy, failure_context):
        """Test can_recover returns False for non-resource failures."""
        failure_context.failure_type = FailureTypeEnum.INFRASTRUCTURE
        assert await scaling_strategy.can_recover(failure_context) is False
    
    @pytest.mark.asyncio
    async def test_can_recover_too_many_failures(self, scaling_strategy, failure_context):
        """Test can_recover returns False after too many failures."""
        failure_context.failure_count = 5
        assert await scaling_strategy.can_recover(failure_context) is False
    
    @pytest.mark.asyncio
    async def test_recover_placeholder_implementation(self, scaling_strategy, failure_context):
        """Test recovery returns placeholder response."""
        progress = await scaling_strategy.recover(failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.SCALE
        assert progress.progress_percent == 0.0
        assert "not yet implemented" in progress.current_step
        assert "placeholder" in progress.error_details
    
    @pytest.mark.asyncio
    async def test_get_estimated_time(self, scaling_strategy, failure_context):
        """Test estimated recovery time."""
        time_estimate = await scaling_strategy.get_estimated_time(failure_context)
        assert time_estimate == 90.0


class TestGracefulDegradationStrategy:
    """Test cases for GracefulDegradationStrategy."""
    
    @pytest.fixture
    def degradation_strategy(self):
        """Create GracefulDegradationStrategy instance."""
        return GracefulDegradationStrategy()
    
    @pytest.fixture
    def failure_context(self):
        """Create a sample failure context."""
        return FailureContext(
            service_name="llm_service",
            failure_type=FailureTypeEnum.TRANSIENT,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=2),
            error_details="Service overloaded",
            available_nodes=[]
        )
    
    @pytest.mark.asyncio
    async def test_can_recover_any_failure(self, degradation_strategy, failure_context):
        """Test can_recover returns True for any failure type."""
        assert await degradation_strategy.can_recover(failure_context) is True
        
        failure_context.failure_type = FailureTypeEnum.RESOURCE
        assert await degradation_strategy.can_recover(failure_context) is True
        
        failure_context.failure_type = FailureTypeEnum.INFRASTRUCTURE
        assert await degradation_strategy.can_recover(failure_context) is True
    
    @pytest.mark.asyncio
    async def test_recover_known_service(self, degradation_strategy, failure_context):
        """Test recovery for known service types."""
        progress = await degradation_strategy.recover(failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.DEGRADE
        assert progress.progress_percent == 100.0
        assert "lightweight model" in progress.current_step
        assert progress.estimated_completion is not None
    
    @pytest.mark.asyncio
    async def test_recover_unknown_service(self, degradation_strategy, failure_context):
        """Test recovery for unknown service types."""
        failure_context.service_name = "unknown_service"
        progress = await degradation_strategy.recover(failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.DEGRADE
        assert progress.progress_percent == 100.0
        assert "basic functionality" in progress.current_step
    
    @pytest.mark.asyncio
    async def test_get_estimated_time(self, degradation_strategy, failure_context):
        """Test estimated recovery time."""
        time_estimate = await degradation_strategy.get_estimated_time(failure_context)
        assert time_estimate == 5.0


class TestServiceMigrationStrategy:
    """Test cases for ServiceMigrationStrategy."""
    
    @pytest.fixture
    def migration_strategy(self):
        """Create ServiceMigrationStrategy instance."""
        return ServiceMigrationStrategy()
    
    @pytest.fixture
    def failure_context(self):
        """Create a sample failure context with available nodes."""
        return FailureContext(
            service_name="llm_service",
            failure_type=FailureTypeEnum.INFRASTRUCTURE,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=15),
            error_details="Node failure",
            available_nodes=["node2", "node3"]
        )
    
    @pytest.mark.asyncio
    async def test_can_recover_with_available_nodes(self, migration_strategy, failure_context):
        """Test can_recover returns True when nodes are available."""
        assert await migration_strategy.can_recover(failure_context) is True
    
    @pytest.mark.asyncio
    async def test_can_recover_without_available_nodes(self, migration_strategy, failure_context):
        """Test can_recover returns False when no nodes are available."""
        failure_context.available_nodes = []
        assert await migration_strategy.can_recover(failure_context) is False
    
    @pytest.mark.asyncio
    async def test_can_recover_wrong_failure_type(self, migration_strategy, failure_context):
        """Test can_recover returns False for wrong failure type."""
        failure_context.failure_type = FailureTypeEnum.RESOURCE
        assert await migration_strategy.can_recover(failure_context) is False
    
    @pytest.mark.asyncio
    async def test_recover_placeholder_implementation(self, migration_strategy, failure_context):
        """Test recovery returns placeholder response."""
        progress = await migration_strategy.recover(failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.MIGRATE
        assert progress.max_attempts == len(failure_context.available_nodes)
        assert "not yet implemented" in progress.current_step
        assert "placeholder" in progress.error_details
    
    @pytest.mark.asyncio
    async def test_get_estimated_time(self, migration_strategy, failure_context):
        """Test estimated recovery time."""
        time_estimate = await migration_strategy.get_estimated_time(failure_context)
        assert time_estimate == 180.0


class TestDistributedFailoverStrategy:
    """Test cases for DistributedFailoverStrategy."""
    
    @pytest.fixture
    def failover_strategy(self):
        """Create DistributedFailoverStrategy instance."""
        return DistributedFailoverStrategy()
    
    @pytest.fixture
    def failure_context(self):
        """Create a sample failure context for distributed failure."""
        return FailureContext(
            service_name="llm_service",
            failure_type=FailureTypeEnum.DISTRIBUTED,
            failure_count=1,
            last_success=datetime.now() - timedelta(minutes=20),
            error_details="Distributed system failure",
            available_nodes=["backup_node1", "backup_node2"]
        )
    
    @pytest.mark.asyncio
    async def test_can_recover_distributed_failure(self, failover_strategy, failure_context):
        """Test can_recover returns True for distributed failures with available nodes."""
        assert await failover_strategy.can_recover(failure_context) is True
    
    @pytest.mark.asyncio
    async def test_can_recover_without_nodes(self, failover_strategy, failure_context):
        """Test can_recover returns False without available nodes."""
        failure_context.available_nodes = []
        assert await failover_strategy.can_recover(failure_context) is False
    
    @pytest.mark.asyncio
    async def test_can_recover_wrong_failure_type(self, failover_strategy, failure_context):
        """Test can_recover returns False for wrong failure type."""
        failure_context.failure_type = FailureTypeEnum.INFRASTRUCTURE
        assert await failover_strategy.can_recover(failure_context) is False
    
    @pytest.mark.asyncio
    async def test_recover_placeholder_implementation(self, failover_strategy, failure_context):
        """Test recovery returns placeholder response."""
        progress = await failover_strategy.recover(failure_context)
        
        assert progress.strategy == RecoveryStrategyEnum.FAILOVER
        assert progress.max_attempts == len(failure_context.available_nodes)
        assert "not yet implemented" in progress.current_step
        assert "placeholder" in progress.error_details
    
    @pytest.mark.asyncio
    async def test_get_estimated_time(self, failover_strategy, failure_context):
        """Test estimated recovery time."""
        time_estimate = await failover_strategy.get_estimated_time(failure_context)
        assert time_estimate == 120.0


# Integration tests
class TestRecoveryStrategyIntegration:
    """Integration tests for recovery strategies."""
    
    @pytest.mark.asyncio
    async def test_strategy_selection_based_on_failure_type(self):
        """Test that different strategies are suitable for different failure types."""
        failure_contexts = [
            FailureContext("service1", FailureTypeEnum.INFRASTRUCTURE, 1, datetime.now() - timedelta(minutes=5), "error", available_nodes=[]),
            FailureContext("service2", FailureTypeEnum.RESOURCE, 1, datetime.now() - timedelta(minutes=5), "error", available_nodes=[]),
            FailureContext("service3", FailureTypeEnum.TRANSIENT, 1, datetime.now() - timedelta(minutes=5), "error", available_nodes=[]),
            FailureContext("service4", FailureTypeEnum.DISTRIBUTED, 1, datetime.now() - timedelta(minutes=5), "error", available_nodes=["node1"]),
        ]
        
        strategies = [
            RestartStrategy(),
            ResourceScalingStrategy(),
            GracefulDegradationStrategy(),
            ServiceMigrationStrategy(),
            DistributedFailoverStrategy()
        ]
        
        # Mock Docker client for RestartStrategy and ResourceScalingStrategy
        with patch('docker.from_env', return_value=Mock()):
            for strategy in strategies:
                if hasattr(strategy, 'docker_client'):
                    strategy.docker_client = Mock()
                    strategy.docker_client.ping.return_value = True
                    strategy.docker_client.containers.list.return_value = []
        
        # Test that each failure type has at least one suitable strategy
        for context in failure_contexts:
            suitable_strategies = []
            for strategy in strategies:
                if await strategy.can_recover(context):
                    suitable_strategies.append(strategy.__class__.__name__)
            
            assert len(suitable_strategies) > 0, f"No suitable strategy found for {context.failure_type}"
    
    @pytest.mark.asyncio
    async def test_graceful_degradation_fallback(self):
        """Test that graceful degradation can handle any failure as a fallback."""
        strategy = GracefulDegradationStrategy()
        
        failure_types = [
            FailureTypeEnum.INFRASTRUCTURE,
            FailureTypeEnum.RESOURCE,
            FailureTypeEnum.TRANSIENT,
            FailureTypeEnum.CONFIGURATION,
            FailureTypeEnum.DISTRIBUTED
        ]
        
        for failure_type in failure_types:
            context = FailureContext("test_service", failure_type, 1, datetime.now() - timedelta(minutes=5), "error", available_nodes=[])
            assert await strategy.can_recover(context) is True


if __name__ == "__main__":
    pytest.main([__file__])