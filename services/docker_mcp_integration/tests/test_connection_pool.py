"""Tests for connection pooling functionality."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta

from ..core.connection_pool import (
    MCPConnectionPool, PooledConnection, ConnectionStatus,
    ConnectionMetrics, ConnectionLoadBalancer
)
from ..core.mcp_session import MCPSessionManager, MCPSessionConfig, MCPSessionState


class TestConnectionMetrics:
    """Test connection metrics functionality."""
    
    def test_metrics_initialization(self):
        """Test metrics initialization."""
        metrics = ConnectionMetrics()
        
        assert metrics.total_requests == 0
        assert metrics.successful_requests == 0
        assert metrics.failed_requests == 0
        assert metrics.average_response_time == 0.0
        assert metrics.get_success_rate() == 100.0
    
    def test_update_request_success(self):
        """Test updating metrics for successful request."""
        metrics = ConnectionMetrics()
        
        metrics.update_request_success(100.0)
        
        assert metrics.total_requests == 1
        assert metrics.successful_requests == 1
        assert metrics.failed_requests == 0
        assert metrics.average_response_time == 100.0
        assert metrics.get_success_rate() == 100.0
        assert metrics.last_used is not None
    
    def test_update_request_failure(self):
        """Test updating metrics for failed request."""
        metrics = ConnectionMetrics()
        
        metrics.update_request_failure("Connection failed")
        
        assert metrics.total_requests == 1
        assert metrics.successful_requests == 0
        assert metrics.failed_requests == 1
        assert metrics.last_error == "Connection failed"
        assert metrics.get_success_rate() == 0.0
        assert metrics.last_used is not None
    
    def test_success_rate_calculation(self):
        """Test success rate calculation."""
        metrics = ConnectionMetrics()
        
        # Add some successes and failures
        metrics.update_request_success(50.0)
        metrics.update_request_success(75.0)
        metrics.update_request_failure("Error 1")
        metrics.update_request_success(100.0)
        
        assert metrics.total_requests == 4
        assert metrics.successful_requests == 3
        assert metrics.failed_requests == 1
        assert metrics.get_success_rate() == 75.0
    
    def test_average_response_time_calculation(self):
        """Test average response time calculation."""
        metrics = ConnectionMetrics()
        
        metrics.update_request_success(100.0)
        assert metrics.average_response_time == 100.0
        
        metrics.update_request_success(200.0)
        # Should be exponential moving average
        expected = 0.1 * 200.0 + 0.9 * 100.0
        assert abs(metrics.average_response_time - expected) < 0.01


class TestConnectionLoadBalancer:
    """Test connection load balancer functionality."""
    
    @pytest.fixture
    def mock_connections(self):
        """Create mock connections for testing."""
        connections = []
        for i in range(3):
            conn = MagicMock(spec=PooledConnection)
            conn.id = f"conn_{i}"
            conn.is_available.return_value = True
            conn.metrics = MagicMock()
            conn.metrics.total_requests = i * 10
            conn.metrics.average_response_time = (i + 1) * 50.0
            connections.append(conn)
        
        return connections
    
    def test_round_robin_selection(self, mock_connections):
        """Test round-robin load balancing."""
        balancer = ConnectionLoadBalancer("round_robin")
        
        # First selection
        conn1 = balancer.select_connection(mock_connections)
        assert conn1.id == "conn_0"
        
        # Second selection
        conn2 = balancer.select_connection(mock_connections)
        assert conn2.id == "conn_1"
        
        # Third selection
        conn3 = balancer.select_connection(mock_connections)
        assert conn3.id == "conn_2"
        
        # Fourth selection (should wrap around)
        conn4 = balancer.select_connection(mock_connections)
        assert conn4.id == "conn_0"
    
    def test_least_connections_selection(self, mock_connections):
        """Test least connections load balancing."""
        balancer = ConnectionLoadBalancer("least_connections")
        
        # Should select connection with least requests (conn_0 with 0 requests)
        conn = balancer.select_connection(mock_connections)
        assert conn.id == "conn_0"
    
    def test_fastest_response_selection(self, mock_connections):
        """Test fastest response load balancing."""
        balancer = ConnectionLoadBalancer("fastest_response")
        
        # Should select connection with fastest response time (conn_0 with 50.0ms)
        conn = balancer.select_connection(mock_connections)
        assert conn.id == "conn_0"
    
    def test_random_selection(self, mock_connections):
        """Test random load balancing."""
        balancer = ConnectionLoadBalancer("random")
        
        # Should return one of the available connections
        conn = balancer.select_connection(mock_connections)
        assert conn.id in ["conn_0", "conn_1", "conn_2"]
    
    def test_no_available_connections(self, mock_connections):
        """Test selection when no connections are available."""
        # Mark all connections as unavailable
        for conn in mock_connections:
            conn.is_available.return_value = False
        
        balancer = ConnectionLoadBalancer("round_robin")
        conn = balancer.select_connection(mock_connections)
        
        assert conn is None


class TestPooledConnection:
    """Test pooled connection functionality."""
    
    @pytest.fixture
    def mock_session(self):
        """Create mock session manager."""
        session = AsyncMock(spec=MCPSessionManager)
        session.is_active.return_value = True
        return session
    
    @pytest.fixture
    def mock_config(self):
        """Create mock session config."""
        return MagicMock(spec=MCPSessionConfig)
    
    @pytest.fixture
    def pooled_connection(self, mock_session, mock_config):
        """Create pooled connection for testing."""
        return PooledConnection(
            id="test_conn_1",
            session=mock_session,
            config=mock_config
        )
    
    def test_connection_initialization(self, pooled_connection):
        """Test connection initialization."""
        assert pooled_connection.id == "test_conn_1"
        assert pooled_connection.status == ConnectionStatus.AVAILABLE
        assert pooled_connection.consecutive_failures == 0
        assert pooled_connection.metrics is not None
    
    def test_is_healthy(self, pooled_connection, mock_session):
        """Test health check."""
        # Healthy connection
        mock_session.is_active.return_value = True
        pooled_connection.status = ConnectionStatus.AVAILABLE
        
        assert pooled_connection.is_healthy() is True
        
        # Unhealthy connection
        pooled_connection.status = ConnectionStatus.UNHEALTHY
        
        assert pooled_connection.is_healthy() is False
        
        # Session not active
        mock_session.is_active.return_value = False
        pooled_connection.status = ConnectionStatus.AVAILABLE
        
        assert pooled_connection.is_healthy() is False
    
    def test_is_available(self, pooled_connection, mock_session):
        """Test availability check."""
        # Available and healthy
        mock_session.is_active.return_value = True
        pooled_connection.status = ConnectionStatus.AVAILABLE
        
        assert pooled_connection.is_available() is True
        
        # In use
        pooled_connection.status = ConnectionStatus.IN_USE
        
        assert pooled_connection.is_available() is False
        
        # Unhealthy
        pooled_connection.status = ConnectionStatus.UNHEALTHY
        
        assert pooled_connection.is_available() is False
    
    def test_mark_in_use(self, pooled_connection):
        """Test marking connection as in use."""
        pooled_connection.mark_in_use()
        
        assert pooled_connection.status == ConnectionStatus.IN_USE
        assert pooled_connection.metrics.last_used is not None
    
    def test_mark_available(self, pooled_connection, mock_session):
        """Test marking connection as available."""
        # Healthy connection
        mock_session.is_active.return_value = True
        pooled_connection.status = ConnectionStatus.IN_USE
        
        pooled_connection.mark_available()
        
        assert pooled_connection.status == ConnectionStatus.AVAILABLE
        
        # Unhealthy connection should not become available
        mock_session.is_active.return_value = False
        pooled_connection.status = ConnectionStatus.IN_USE
        
        pooled_connection.mark_available()
        
        assert pooled_connection.status == ConnectionStatus.IN_USE
    
    @pytest.mark.asyncio
    async def test_health_check_success(self, pooled_connection, mock_session):
        """Test successful health check."""
        # Mock successful health check
        mock_session.health_check.return_value = {
            "session_active": True,
            "ping_successful": True
        }
        
        pooled_connection.status = ConnectionStatus.UNHEALTHY
        pooled_connection.consecutive_failures = 2
        
        await pooled_connection._perform_health_check()
        
        assert pooled_connection.status == ConnectionStatus.AVAILABLE
        assert pooled_connection.consecutive_failures == 0
        assert pooled_connection.last_health_check is not None
    
    @pytest.mark.asyncio
    async def test_health_check_failure(self, pooled_connection, mock_session):
        """Test failed health check."""
        # Mock failed health check
        mock_session.health_check.return_value = {
            "session_active": False,
            "ping_successful": False,
            "ping_error": "Connection timeout"
        }
        
        pooled_connection.consecutive_failures = 1
        
        await pooled_connection._perform_health_check()
        
        assert pooled_connection.status == ConnectionStatus.UNHEALTHY
        assert pooled_connection.consecutive_failures == 2
        assert pooled_connection.metrics.last_error == "Connection timeout"


class TestMCPConnectionPool:
    """Test MCP connection pool functionality."""
    
    @pytest.fixture
    def mock_config(self):
        """Create mock session config."""
        return MCPSessionConfig(
            endpoint_url="http://localhost:3000",
            transport_type="http"
        )
    
    @pytest.fixture
    def connection_pool(self, mock_config):
        """Create connection pool for testing."""
        return MCPConnectionPool(
            config=mock_config,
            min_connections=2,
            max_connections=5
        )
    
    @pytest.mark.asyncio
    async def test_pool_initialization_success(self, connection_pool):
        """Test successful pool initialization."""
        with patch.object(connection_pool, '_create_connection') as mock_create:
            # Mock successful connection creation
            mock_connections = []
            for i in range(2):
                mock_conn = MagicMock(spec=PooledConnection)
                mock_conn.id = f"conn_{i}"
                mock_conn.start_health_monitoring = AsyncMock()
                mock_connections.append(mock_conn)
            
            mock_create.side_effect = mock_connections
            
            result = await connection_pool.initialize()
            
            assert result is True
            assert connection_pool.is_initialized is True
            assert len(connection_pool.connections) == 2
            assert mock_create.call_count == 2
    
    @pytest.mark.asyncio
    async def test_pool_initialization_failure(self, connection_pool):
        """Test pool initialization failure."""
        with patch.object(connection_pool, '_create_connection') as mock_create:
            # Mock failed connection creation
            mock_create.return_value = None
            
            result = await connection_pool.initialize()
            
            assert result is False
            assert connection_pool.is_initialized is False
            assert len(connection_pool.connections) == 0
    
    @pytest.mark.asyncio
    async def test_get_connection_success(self, connection_pool):
        """Test successful connection retrieval."""
        # Set up initialized pool
        connection_pool.is_initialized = True
        
        # Create mock connection
        mock_conn = MagicMock(spec=PooledConnection)
        mock_conn.id = "test_conn"
        mock_conn.is_available.return_value = True
        mock_conn.mark_in_use = MagicMock()
        
        connection_pool.connections["test_conn"] = mock_conn
        
        # Get connection
        conn = await connection_pool.get_connection()
        
        assert conn is not None
        assert conn.id == "test_conn"
        mock_conn.mark_in_use.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_connection_create_new(self, connection_pool):
        """Test connection creation when pool is not full."""
        # Set up initialized pool with no available connections
        connection_pool.is_initialized = True
        connection_pool.max_connections = 5
        
        with patch.object(connection_pool, '_create_connection') as mock_create:
            mock_conn = MagicMock(spec=PooledConnection)
            mock_conn.id = "new_conn"
            mock_conn.start_health_monitoring = AsyncMock()
            mock_conn.mark_in_use = MagicMock()
            mock_create.return_value = mock_conn
            
            conn = await connection_pool.get_connection()
            
            assert conn is not None
            assert conn.id == "new_conn"
            assert "new_conn" in connection_pool.connections
            mock_conn.mark_in_use.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_connection_timeout(self, connection_pool):
        """Test connection retrieval timeout."""
        # Set up initialized pool with no available connections and at max capacity
        connection_pool.is_initialized = True
        connection_pool.max_connections = 1
        
        # Add unavailable connection
        mock_conn = MagicMock(spec=PooledConnection)
        mock_conn.is_available.return_value = False
        connection_pool.connections["busy_conn"] = mock_conn
        
        # Should timeout quickly
        conn = await connection_pool.get_connection(timeout=0.1)
        
        assert conn is None
    
    @pytest.mark.asyncio
    async def test_return_connection(self, connection_pool):
        """Test returning connection to pool."""
        # Create mock connection
        mock_conn = MagicMock(spec=PooledConnection)
        mock_conn.id = "test_conn"
        mock_conn.mark_available = MagicMock()
        
        connection_pool.connections["test_conn"] = mock_conn
        
        # Return connection
        await connection_pool.return_connection(mock_conn)
        
        mock_conn.mark_available.assert_called_once()
        assert connection_pool.pool_metrics["total_requests"] == 1
    
    @pytest.mark.asyncio
    async def test_scale_pool_up(self, connection_pool):
        """Test scaling pool up."""
        connection_pool.is_initialized = True
        connection_pool.min_connections = 2
        connection_pool.max_connections = 10
        
        with patch.object(connection_pool, '_create_connection') as mock_create:
            # Mock connection creation
            mock_connections = []
            for i in range(3):  # Need 3 more connections
                mock_conn = MagicMock(spec=PooledConnection)
                mock_conn.id = f"new_conn_{i}"
                mock_conn.start_health_monitoring = AsyncMock()
                mock_connections.append(mock_conn)
            
            mock_create.side_effect = mock_connections
            
            # Scale up to 5 connections (currently have 2)
            result = await connection_pool.scale_pool(5)
            
            assert result is True
            assert len(connection_pool.connections) == 3  # Created 3 new ones
    
    @pytest.mark.asyncio
    async def test_scale_pool_down(self, connection_pool):
        """Test scaling pool down."""
        connection_pool.is_initialized = True
        
        # Add mock connections
        for i in range(5):
            mock_conn = MagicMock(spec=PooledConnection)
            mock_conn.id = f"conn_{i}"
            mock_conn.status = ConnectionStatus.AVAILABLE
            connection_pool.connections[f"conn_{i}"] = mock_conn
        
        with patch.object(connection_pool, '_destroy_connection') as mock_destroy:
            # Scale down to 3 connections
            result = await connection_pool.scale_pool(3)
            
            assert result is True
            # Should have destroyed 2 connections
            assert mock_destroy.call_count == 2