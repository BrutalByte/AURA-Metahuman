"""Enhanced unit tests for connection management and resilience functionality."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta
from typing import Dict, Any

from ..core.connection_pool import (
    ConnectionPool, ConnectionPoolConfig, PooledConnection,
    ConnectionPoolExhaustedError, ConnectionValidationError
)
from ..core.resilience_manager import (
    ResilienceManager, CircuitBreaker, RetryManager, 
    CircuitState, CircuitBreakerOpenError
)
from ..core.mcp_session import MCPSessionManager, MCPSessionConfig
from ..core.docker_socket_manager import DockerSocketManager
from ..core.exceptions import (
    MCPConnectionError, DockerSocketConnectionError, 
    ResilienceError, ConnectionTimeoutError
)


class TestConnectionPoolEnhanced:
    """Enhanced tests for connection pool functionality."""
    
    @pytest.fixture
    def pool_config(self):
        """Create connection pool config for testing."""
        return ConnectionPoolConfig(
            min_connections=2,
            max_connections=10,
            connection_timeout=5.0,
            idle_timeout=300.0,
            max_lifetime=3600.0,
            health_check_interval=60.0,
            validation_query_timeout=2.0
        )
    
    @pytest.fixture
    def connection_pool(self, pool_config):
        """Create connection pool for testing."""
        return ConnectionPool("test_pool", pool_config)
    
    @pytest.mark.asyncio
    async def test_connection_pool_initialization(self, connection_pool):
        """Test connection pool initialization with minimum connections."""
        
        async def mock_create_connection():
            conn = AsyncMock(spec=PooledConnection)
            conn.is_healthy.return_value = True
            conn.created_at = datetime.utcnow()
            conn.last_used = datetime.utcnow()
            return conn
        
        with patch.object(connection_pool, '_create_connection', side_effect=mock_create_connection):
            
            await connection_pool.initialize()
            
            assert connection_pool.is_initialized is True
            assert len(connection_pool.available_connections) == 2  # min_connections
            assert connection_pool.total_connections == 2
    
    @pytest.mark.asyncio
    async def test_connection_acquisition_and_release(self, connection_pool):
        """Test connection acquisition and release cycle."""
        
        # Initialize pool
        await connection_pool.initialize()
        
        # Acquire connection
        conn = await connection_pool.acquire_connection()
        
        assert conn is not None
        assert len(connection_pool.available_connections) == 1  # One less available
        assert len(connection_pool.active_connections) == 1
        
        # Release connection
        await connection_pool.release_connection(conn)
        
        assert len(connection_pool.available_connections) == 2  # Back to original
        assert len(connection_pool.active_connections) == 0
    
    @pytest.mark.asyncio
    async def test_connection_pool_expansion(self, connection_pool):
        """Test connection pool expansion under load."""
        
        await connection_pool.initialize()
        
        # Acquire all initial connections
        connections = []
        for i in range(2):  # min_connections
            conn = await connection_pool.acquire_connection()
            connections.append(conn)
        
        # Acquire additional connection (should trigger expansion)
        additional_conn = await connection_pool.acquire_connection()
        connections.append(additional_conn)
        
        assert connection_pool.total_connections == 3
        assert len(connection_pool.active_connections) == 3
        
        # Release all connections
        for conn in connections:
            await connection_pool.release_connection(conn)
    
    @pytest.mark.asyncio
    async def test_connection_pool_exhaustion(self, connection_pool):
        """Test connection pool exhaustion handling."""
        
        await connection_pool.initialize()
        
        # Acquire maximum connections
        connections = []
        for i in range(10):  # max_connections
            conn = await connection_pool.acquire_connection()
            connections.append(conn)
        
        # Attempt to acquire one more (should fail)
        with pytest.raises(ConnectionPoolExhaustedError):
            await connection_pool.acquire_connection(timeout=0.1)
    
    @pytest.mark.asyncio
    async def test_connection_health_monitoring(self, connection_pool):
        """Test connection health monitoring and cleanup."""
        
        await connection_pool.initialize()
        
        # Mock unhealthy connection
        unhealthy_conn = AsyncMock(spec=PooledConnection)
        unhealthy_conn.is_healthy.return_value = False
        unhealthy_conn.created_at = datetime.utcnow()
        
        connection_pool.available_connections.append(unhealthy_conn)
        
        # Run health check
        await connection_pool._perform_health_check()
        
        # Unhealthy connection should be removed
        assert unhealthy_conn not in connection_pool.available_connections
        
        # Pool should maintain minimum connections
        assert len(connection_pool.available_connections) >= connection_pool.config.min_connections
    
    @pytest.mark.asyncio
    async def test_connection_lifetime_management(self, connection_pool):
        """Test connection lifetime management and rotation."""
        
        await connection_pool.initialize()
        
        # Mock old connection
        old_conn = AsyncMock(spec=PooledConnection)
        old_conn.is_healthy.return_value = True
        old_conn.created_at = datetime.utcnow() - timedelta(seconds=3700)  # Older than max_lifetime
        old_conn.last_used = datetime.utcnow() - timedelta(seconds=100)
        
        connection_pool.available_connections.append(old_conn)
        
        # Run cleanup
        await connection_pool._cleanup_expired_connections()
        
        # Old connection should be removed and replaced
        assert old_conn not in connection_pool.available_connections
        assert len(connection_pool.available_connections) >= connection_pool.config.min_connections
    
    @pytest.mark.asyncio
    async def test_connection_validation_on_acquire(self, connection_pool):
        """Test connection validation when acquiring from pool."""
        
        await connection_pool.initialize()
        
        # Mock connection that becomes invalid
        invalid_conn = AsyncMock(spec=PooledConnection)
        invalid_conn.is_healthy.return_value = False
        invalid_conn.validate.side_effect = ConnectionValidationError("Connection invalid")
        
        connection_pool.available_connections[0] = invalid_conn
        
        # Acquiring should skip invalid connection and create new one
        conn = await connection_pool.acquire_connection()
        
        assert conn is not invalid_conn
        assert conn.is_healthy.return_value is True
    
    def test_connection_pool_metrics(self, connection_pool):
        """Test connection pool metrics collection."""
        
        # Simulate some activity
        connection_pool.total_connections = 5
        connection_pool.active_connections = {"conn1": AsyncMock(), "conn2": AsyncMock()}
        connection_pool.available_connections = [AsyncMock(), AsyncMock(), AsyncMock()]
        connection_pool.total_acquisitions = 100
        connection_pool.failed_acquisitions = 5
        
        metrics = connection_pool.get_pool_metrics()
        
        assert metrics["total_connections"] == 5
        assert metrics["active_connections"] == 2
        assert metrics["available_connections"] == 3
        assert metrics["acquisition_success_rate"] == 0.95
        assert metrics["pool_utilization"] == 0.4  # 2/5


class TestResilienceManagerEnhanced:
    """Enhanced tests for resilience manager functionality."""
    
    @pytest.fixture
    def resilience_manager(self):
        """Create resilience manager for testing."""
        return ResilienceManager()
    
    @pytest.mark.asyncio
    async def test_cascading_failure_prevention(self, resilience_manager):
        """Test prevention of cascading failures across services."""
        
        # Create circuit breakers for different services
        mcp_cb = resilience_manager.create_circuit_breaker("mcp_service")
        socket_cb = resilience_manager.create_circuit_breaker("socket_service")
        
        # Simulate MCP service failure
        async def failing_mcp_operation():
            raise MCPConnectionError("MCP service unavailable")
        
        # Fail MCP operations to open circuit
        for i in range(3):
            with pytest.raises(MCPConnectionError):
                await mcp_cb.call(failing_mcp_operation)
        
        assert mcp_cb.state == CircuitState.OPEN
        
        # Socket service should remain unaffected
        async def healthy_socket_operation():
            return "socket_success"
        
        result = await socket_cb.call(healthy_socket_operation)
        assert result == "socket_success"
        assert socket_cb.state == CircuitState.CLOSED
    
    @pytest.mark.asyncio
    async def test_adaptive_timeout_management(self, resilience_manager):
        """Test adaptive timeout management based on response patterns."""
        
        cb = resilience_manager.create_circuit_breaker("adaptive_service")
        
        # Simulate operations with varying response times
        response_times = [0.1, 0.2, 0.5, 1.0, 2.0]  # Increasing response times
        
        async def variable_response_operation():
            response_time = response_times.pop(0) if response_times else 0.1
            await asyncio.sleep(response_time)
            return f"response_after_{response_time}s"
        
        # Execute operations and track adaptive timeout
        for i in range(3):
            try:
                result = await cb.call(variable_response_operation)
                # Timeout should adapt based on recent response times
                assert cb.adaptive_timeout > cb.config.timeout
            except asyncio.TimeoutError:
                pass  # Expected for slower operations
    
    @pytest.mark.asyncio
    async def test_bulkhead_isolation_pattern(self, resilience_manager):
        """Test bulkhead isolation pattern for resource protection."""
        
        # Create separate resource pools
        critical_pool = resilience_manager.create_resource_pool("critical_operations", max_concurrent=2)
        non_critical_pool = resilience_manager.create_resource_pool("non_critical_operations", max_concurrent=5)
        
        # Simulate resource exhaustion in non-critical pool
        non_critical_tasks = []
        for i in range(5):
            async def long_running_task():
                await asyncio.sleep(1.0)
                return f"task_{i}"
            
            task = asyncio.create_task(
                resilience_manager.execute_with_bulkhead(long_running_task, "non_critical_operations")
            )
            non_critical_tasks.append(task)
        
        # Critical operations should still be available
        async def critical_operation():
            return "critical_success"
        
        result = await resilience_manager.execute_with_bulkhead(critical_operation, "critical_operations")
        assert result == "critical_success"
        
        # Cleanup
        for task in non_critical_tasks:
            task.cancel()
    
    @pytest.mark.asyncio
    async def test_intelligent_retry_with_jitter(self, resilience_manager):
        """Test intelligent retry with jitter and backoff strategies."""
        
        retry_manager = resilience_manager.create_retry_manager("intelligent_retry")
        
        call_count = 0
        call_times = []
        
        async def flaky_operation():
            nonlocal call_count
            call_count += 1
            call_times.append(datetime.utcnow())
            
            if call_count < 3:
                raise ConnectionTimeoutError("Temporary failure")
            return "success_after_retries"
        
        result = await retry_manager.execute_with_retry(flaky_operation)
        
        assert result == "success_after_retries"
        assert call_count == 3
        
        # Verify jitter was applied (delays should vary)
        if len(call_times) >= 3:
            delay1 = (call_times[1] - call_times[0]).total_seconds()
            delay2 = (call_times[2] - call_times[1]).total_seconds()
            
            # With jitter, delays should not be exactly the same
            assert abs(delay1 - delay2) > 0.01  # Some variation expected
    
    @pytest.mark.asyncio
    async def test_health_based_load_balancing(self, resilience_manager):
        """Test health-based load balancing across multiple endpoints."""
        
        # Mock multiple endpoints with different health states
        endpoints = {
            "endpoint1": {"healthy": True, "response_time": 0.1, "error_rate": 0.05},
            "endpoint2": {"healthy": True, "response_time": 0.3, "error_rate": 0.15},
            "endpoint3": {"healthy": False, "response_time": 2.0, "error_rate": 0.8}
        }
        
        load_balancer = resilience_manager.create_load_balancer("docker_endpoints", endpoints)
        
        # Execute multiple operations
        selected_endpoints = []
        for i in range(10):
            endpoint = await load_balancer.select_endpoint()
            selected_endpoints.append(endpoint)
        
        # Healthy endpoints should be selected more frequently
        endpoint1_count = selected_endpoints.count("endpoint1")
        endpoint2_count = selected_endpoints.count("endpoint2")
        endpoint3_count = selected_endpoints.count("endpoint3")
        
        assert endpoint1_count > endpoint3_count  # Healthy > Unhealthy
        assert endpoint2_count > endpoint3_count  # Healthy > Unhealthy
        assert endpoint3_count == 0  # Unhealthy should not be selected
    
    @pytest.mark.asyncio
    async def test_graceful_degradation_strategies(self, resilience_manager):
        """Test graceful degradation strategies when services fail."""
        
        # Register degradation strategies
        async def full_service():
            raise Exception("Service unavailable")
        
        async def degraded_service():
            return {"status": "degraded", "data": "cached_data"}
        
        async def minimal_service():
            return {"status": "minimal", "data": "basic_info"}
        
        resilience_manager.register_degradation_strategy("full", full_service)
        resilience_manager.register_degradation_strategy("degraded", degraded_service)
        resilience_manager.register_degradation_strategy("minimal", minimal_service)
        
        # Execute with degradation
        result = await resilience_manager.execute_with_degradation(
            strategies=["full", "degraded", "minimal"]
        )
        
        assert result["status"] == "degraded"
        assert result["data"] == "cached_data"
    
    @pytest.mark.asyncio
    async def test_failure_correlation_detection(self, resilience_manager):
        """Test detection of correlated failures across services."""
        
        # Simulate correlated failures
        failure_events = [
            {"service": "mcp_service", "timestamp": datetime.utcnow(), "error": "Connection timeout"},
            {"service": "socket_service", "timestamp": datetime.utcnow(), "error": "Connection timeout"},
            {"service": "discovery_service", "timestamp": datetime.utcnow(), "error": "Connection timeout"}
        ]
        
        for event in failure_events:
            resilience_manager.record_failure_event(event)
        
        # Analyze correlation
        correlation_analysis = await resilience_manager.analyze_failure_correlation(
            time_window=timedelta(minutes=5)
        )
        
        assert correlation_analysis["correlated_failures"] is True
        assert correlation_analysis["affected_services"] == 3
        assert "Connection timeout" in correlation_analysis["common_error_patterns"]
    
    @pytest.mark.asyncio
    async def test_self_healing_mechanisms(self, resilience_manager):
        """Test self-healing mechanisms for automatic recovery."""
        
        # Mock a service that can be restarted
        service_state = {"running": False, "restart_count": 0}
        
        async def check_service_health():
            return service_state["running"]
        
        async def restart_service():
            service_state["running"] = True
            service_state["restart_count"] += 1
            return True
        
        # Register self-healing strategy
        resilience_manager.register_self_healing_strategy(
            "test_service",
            health_check=check_service_health,
            recovery_action=restart_service,
            max_recovery_attempts=3
        )
        
        # Trigger self-healing
        recovery_result = await resilience_manager.attempt_self_healing("test_service")
        
        assert recovery_result["success"] is True
        assert service_state["running"] is True
        assert service_state["restart_count"] == 1
    
    def test_resilience_metrics_comprehensive(self, resilience_manager):
        """Test comprehensive resilience metrics collection."""
        
        # Simulate various resilience events
        resilience_manager.circuit_breaker_activations = 5
        resilience_manager.retry_attempts = 25
        resilience_manager.failover_activations = 3
        resilience_manager.self_healing_attempts = 2
        resilience_manager.degradation_activations = 1
        
        # Add some circuit breakers with different states
        cb1 = resilience_manager.create_circuit_breaker("service1")
        cb1.state = CircuitState.OPEN
        cb1.metrics.failed_requests = 10
        
        cb2 = resilience_manager.create_circuit_breaker("service2")
        cb2.state = CircuitState.CLOSED
        cb2.metrics.successful_requests = 50
        
        metrics = resilience_manager.get_comprehensive_metrics()
        
        assert metrics["circuit_breakers"]["total"] == 2
        assert metrics["circuit_breakers"]["open"] == 1
        assert metrics["circuit_breakers"]["closed"] == 1
        assert metrics["resilience_activations"]["circuit_breaker"] == 5
        assert metrics["resilience_activations"]["retry"] == 25
        assert metrics["resilience_activations"]["failover"] == 3
        assert metrics["overall_resilience_score"] > 0


class TestMCPSessionResilienceEnhanced:
    """Enhanced tests for MCP session resilience."""
    
    @pytest.fixture
    def session_config(self):
        """Create MCP session config for testing."""
        return MCPSessionConfig(
            server_url="http://localhost:3000",
            timeout=10.0,
            max_retries=3,
            retry_delay=1.0,
            heartbeat_interval=30.0,
            reconnect_attempts=5,
            reconnect_delay=2.0
        )
    
    @pytest.fixture
    def session_manager(self, session_config):
        """Create MCP session manager for testing."""
        return MCPSessionManager(session_config)
    
    @pytest.mark.asyncio
    async def test_automatic_reconnection_on_failure(self, session_manager):
        """Test automatic reconnection when MCP session fails."""
        
        # Mock initial connection success
        with patch.object(session_manager, '_establish_connection', return_value=True):
            await session_manager.initialize()
            assert session_manager.is_active() is True
        
        # Simulate connection loss
        session_manager.connection_active = False
        
        # Mock reconnection attempts
        reconnect_attempts = []
        
        async def mock_reconnect():
            reconnect_attempts.append(datetime.utcnow())
            if len(reconnect_attempts) >= 2:  # Succeed on second attempt
                session_manager.connection_active = True
                return True
            return False
        
        with patch.object(session_manager, '_establish_connection', side_effect=mock_reconnect):
            
            # Trigger reconnection
            result = await session_manager._handle_connection_loss()
            
            assert result is True
            assert len(reconnect_attempts) == 2
            assert session_manager.is_active() is True
    
    @pytest.mark.asyncio
    async def test_heartbeat_monitoring_and_recovery(self, session_manager):
        """Test heartbeat monitoring and recovery mechanisms."""
        
        session_manager.connection_active = True
        session_manager.last_heartbeat = datetime.utcnow() - timedelta(seconds=60)  # Stale heartbeat
        
        # Mock heartbeat response
        heartbeat_responses = [False, True]  # Fail first, succeed second
        
        async def mock_send_heartbeat():
            response = heartbeat_responses.pop(0) if heartbeat_responses else True
            if response:
                session_manager.last_heartbeat = datetime.utcnow()
            return response
        
        with patch.object(session_manager, '_send_heartbeat', side_effect=mock_send_heartbeat), \
             patch.object(session_manager, '_handle_connection_loss', return_value=True):
            
            # Run heartbeat check
            await session_manager._perform_heartbeat_check()
            
            # Should have attempted recovery and succeeded
            assert session_manager.is_active() is True
            assert (datetime.utcnow() - session_manager.last_heartbeat).seconds < 5
    
    @pytest.mark.asyncio
    async def test_message_queuing_during_reconnection(self, session_manager):
        """Test message queuing during reconnection periods."""
        
        session_manager.connection_active = False  # Simulate disconnected state
        
        # Queue messages while disconnected
        messages = []
        for i in range(3):
            message = {"id": i, "method": "test", "params": {}}
            await session_manager.queue_message_for_retry(message)
            messages.append(message)
        
        assert len(session_manager.message_queue) == 3
        
        # Simulate reconnection
        session_manager.connection_active = True
        
        sent_messages = []
        
        async def mock_send_message(message):
            sent_messages.append(message)
            return {"id": message["id"], "result": "success"}
        
        with patch.object(session_manager, '_send_message_direct', side_effect=mock_send_message):
            
            # Process queued messages
            await session_manager._process_queued_messages()
            
            assert len(sent_messages) == 3
            assert len(session_manager.message_queue) == 0
    
    @pytest.mark.asyncio
    async def test_session_state_persistence(self, session_manager):
        """Test session state persistence across reconnections."""
        
        # Set up session state
        session_manager.session_id = "session123"
        session_manager.protocol_version = "2024-11-05"
        session_manager.server_capabilities = {"tools": {"listChanged": True}}
        
        # Simulate session persistence
        session_state = await session_manager._save_session_state()
        
        assert session_state["session_id"] == "session123"
        assert session_state["protocol_version"] == "2024-11-05"
        assert session_state["server_capabilities"]["tools"]["listChanged"] is True
        
        # Simulate session restoration
        session_manager.session_id = None
        session_manager.protocol_version = None
        session_manager.server_capabilities = {}
        
        await session_manager._restore_session_state(session_state)
        
        assert session_manager.session_id == "session123"
        assert session_manager.protocol_version == "2024-11-05"
        assert session_manager.server_capabilities["tools"]["listChanged"] is True