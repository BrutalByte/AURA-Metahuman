#!/usr/bin/env python3
"""
Comprehensive tests for Advanced API Gateway
"""

import pytest
import asyncio
import aiohttp
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta

from advanced_api_gateway import (
    AdvancedAPIGateway, ServiceEndpoint, RouteConfig, CacheEntry,
    RoundRobinStrategy, WeightedStrategy, LeastConnectionsStrategy
)


class TestAdvancedAPIGateway:
    """Test suite for Advanced API Gateway."""
    
    @pytest.fixture
    async def gateway(self):
        """Create a test gateway instance."""
        config = {
            'health_check_interval': 5,
            'cache_max_size': 100,
            'default_timeout': 10.0,
            'cors_enabled': True,
            'circuit_breaker_enabled': True,
            'failure_threshold': 3,
            'recovery_timeout': 30
        }
        gateway = AdvancedAPIGateway(config)
        yield gateway
        if gateway.running:
            await gateway.stop()
    
    @pytest.fixture
    def sample_endpoints(self):
        """Create sample service endpoints."""
        return [
            ServiceEndpoint(
                name="service1-1",
                url="http://localhost:8001",
                weight=1
            ),
            ServiceEndpoint(
                name="service1-2", 
                url="http://localhost:8002",
                weight=2
            )
        ]
    
    @pytest.fixture
    def sample_route(self):
        """Create a sample route configuration."""
        return RouteConfig(
            path_pattern="/api/v1/test",
            service_name="test_service",
            methods=["GET", "POST"],
            auth_required=True,
            cache_ttl=300
        )
    
    async def test_gateway_initialization(self, gateway):
        """Test gateway initialization."""
        assert not gateway.running
        assert gateway.health_check_interval == 5
        assert gateway.cache_max_size == 100
        assert gateway.default_timeout == 10.0
        assert gateway.cors_enabled is True
    
    async def test_start_stop_lifecycle(self, gateway):
        """Test gateway start/stop lifecycle."""
        # Test start
        await gateway.start()
        assert gateway.running is True
        assert gateway.http_session is not None
        assert gateway.health_check_task is not None
        assert gateway.cache_cleanup_task is not None
        
        # Test stop
        await gateway.stop()
        assert gateway.running is False
    
    async def test_service_registration(self, gateway, sample_endpoints):
        """Test service registration."""
        gateway.register_service("test_service", sample_endpoints)
        
        assert "test_service" in gateway.services
        assert len(gateway.services["test_service"]) == 2
        
        # Check circuit breaker initialization
        for endpoint in sample_endpoints:
            key = f"test_service:{endpoint.url}"
            assert key in gateway.circuit_states
            assert gateway.circuit_states[key]['state'] == 'closed'
    
    async def test_route_addition(self, gateway, sample_route):
        """Test route addition."""
        gateway.add_route(sample_route)
        
        assert len(gateway.routes) == 1
        assert gateway.routes[0].path_pattern == "/api/v1/test"
        assert gateway.routes[0].service_name == "test_service"
    
    async def test_route_matching(self, gateway, sample_route):
        """Test route matching logic."""
        gateway.add_route(sample_route)
        
        # Test matching route
        route = gateway._find_matching_route("/api/v1/test/123", "GET")
        assert route is not None
        assert route.service_name == "test_service"
        
        # Test non-matching route
        route = gateway._find_matching_route("/api/v2/other", "GET")
        assert route is None
        
        # Test method not allowed
        route = gateway._find_matching_route("/api/v1/test", "DELETE")
        assert route is None
    
    async def test_input_validation(self, gateway):
        """Test input validation in route_request."""
        # Test invalid path
        result = await gateway.route_request("", "GET")
        assert result['status'] == 400
        assert 'Invalid path' in result['error']
        
        # Test invalid method
        result = await gateway.route_request("/test", "INVALID")
        assert result['status'] == 400
        assert 'Invalid HTTP method' in result['error']
        
        # Test path traversal
        result = await gateway.route_request("/api/../etc/passwd", "GET")
        assert result['status'] == 400
        assert 'Invalid path format' in result['error']
    
    async def test_cache_key_generation(self, gateway):
        """Test cache key generation."""
        key1 = gateway._generate_cache_key("/api/test", {"param": "value"})
        key2 = gateway._generate_cache_key("/api/test", {"param": "value"})
        key3 = gateway._generate_cache_key("/api/test", {"param": "other"})
        
        assert key1 == key2  # Same parameters should generate same key
        assert key1 != key3  # Different parameters should generate different keys
        assert len(key1) == 32  # Should be truncated SHA256
    
    async def test_cache_operations(self, gateway):
        """Test cache operations."""
        # Test cache miss
        result = await gateway._get_cached_response("/test", {"param": "value"})
        assert result is None
        
        # Test cache set and hit
        response_data = {"status": 200, "data": "test"}
        await gateway._cache_response("/test", {"param": "value"}, response_data, 300)
        
        cached = await gateway._get_cached_response("/test", {"param": "value"})
        assert cached is not None
        assert cached["status"] == 200
        assert cached["data"] == "test"
    
    async def test_cache_expiration(self, gateway):
        """Test cache expiration."""
        response_data = {"status": 200, "data": "test"}
        await gateway._cache_response("/test", {}, response_data, 1)  # 1 second TTL
        
        # Should be cached initially
        cached = await gateway._get_cached_response("/test", {})
        assert cached is not None
        
        # Wait for expiration
        await asyncio.sleep(1.1)
        
        # Should be expired now
        cached = await gateway._get_cached_response("/test", {})
        assert cached is None
    
    async def test_load_balancer_strategies(self, sample_endpoints):
        """Test different load balancing strategies."""
        counters = {"test_service": 0}
        
        # Test Round Robin
        rr_strategy = RoundRobinStrategy()
        ep1 = rr_strategy.select_endpoint(sample_endpoints, "test_service", counters)
        ep2 = rr_strategy.select_endpoint(sample_endpoints, "test_service", counters)
        
        assert ep1 != ep2  # Should alternate
        assert counters["test_service"] == 2
        
        # Test Weighted
        weighted_strategy = WeightedStrategy()
        selected_endpoints = []
        for _ in range(100):
            ep = weighted_strategy.select_endpoint(sample_endpoints, "test_service", counters)
            selected_endpoints.append(ep)
        
        # Should select more from higher weighted endpoint
        ep2_count = sum(1 for ep in selected_endpoints if ep.url == "http://localhost:8002")
        assert ep2_count > 50  # Should be roughly 2/3 due to weight=2
        
        # Test Least Connections
        lc_strategy = LeastConnectionsStrategy()
        sample_endpoints[0].response_times.extend([0.1, 0.2, 0.3])  # Average: 0.2
        sample_endpoints[1].response_times.extend([0.5, 0.6])       # Average: 0.55
        
        ep = lc_strategy.select_endpoint(sample_endpoints, "test_service", counters)
        assert ep.url == "http://localhost:8001"  # Should select the faster one
    
    async def test_circuit_breaker_states(self, gateway, sample_endpoints):
        """Test circuit breaker state transitions."""
        gateway.register_service("test_service", sample_endpoints[:1])
        endpoint = sample_endpoints[0]
        
        # Test initial state
        assert await gateway._check_circuit_breaker("test_service", endpoint) is True
        
        # Test failure recording
        for _ in range(gateway.failure_threshold):
            await gateway._record_failure("test_service", endpoint)
        
        # Should be open now
        assert await gateway._check_circuit_breaker("test_service", endpoint) is False
        
        # Test recovery after timeout
        circuit_state = gateway.circuit_states[f"test_service:{endpoint.url}"]
        circuit_state['last_failure_time'] = datetime.now() - timedelta(seconds=gateway.recovery_timeout + 1)
        
        # Should be half-open now
        assert await gateway._check_circuit_breaker("test_service", endpoint) is True
        
        # Test successful recovery
        for _ in range(3):
            await gateway._record_success("test_service", endpoint)
        
        # Should be closed again
        circuit_state = gateway.circuit_states[f"test_service:{endpoint.url}"]
        assert circuit_state['state'] == 'closed'
    
    @patch('aiohttp.ClientSession.request')
    async def test_service_request_success(self, mock_request, gateway, sample_endpoints, sample_route):
        """Test successful service request."""
        # Setup
        gateway.register_service("test_service", sample_endpoints[:1])
        gateway.add_route(sample_route)
        await gateway.start()
        
        # Mock successful response
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.headers = {'Content-Type': 'application/json'}
        mock_response.json = AsyncMock(return_value={"result": "success"})
        mock_request.return_value.__aenter__.return_value = mock_response
        
        # Make request
        result = await gateway.route_request("/api/v1/test", "GET")
        
        assert result['status'] == 200
        assert result['data']['result'] == "success"
        
        await gateway.stop()
    
    @patch('aiohttp.ClientSession.request')
    async def test_service_request_timeout(self, mock_request, gateway, sample_endpoints, sample_route):
        """Test service request timeout."""
        # Setup
        gateway.register_service("test_service", sample_endpoints[:1])
        gateway.add_route(sample_route)
        await gateway.start()
        
        # Mock timeout
        mock_request.side_effect = asyncio.TimeoutError()
        
        # Make request
        result = await gateway.route_request("/api/v1/test", "GET")
        
        assert result['status'] == 500
        assert 'timeout' in result['message'].lower()
        
        await gateway.stop()
    
    async def test_service_status_reporting(self, gateway, sample_endpoints):
        """Test service status reporting."""
        gateway.register_service("test_service", sample_endpoints)
        
        # Add some response times
        sample_endpoints[0].response_times.extend([0.1, 0.2, 0.3])
        sample_endpoints[1].response_times.extend([0.4, 0.5])
        
        status = await gateway.get_service_status()
        
        assert "test_service" in status
        service_status = status["test_service"]
        assert service_status["total_endpoints"] == 2
        assert service_status["healthy_endpoints"] == 2
        assert service_status["health_ratio"] == 1.0
        assert len(service_status["average_response_times"]) == 2
    
    async def test_cache_stats(self, gateway):
        """Test cache statistics."""
        # Add some cache entries
        for i in range(5):
            await gateway._cache_response(f"/test{i}", {}, {"data": i}, 300)
        
        stats = await gateway.get_cache_stats()
        
        assert stats["total_entries"] == 5
        assert stats["max_size"] == 100
        assert stats["utilization"] == 0.05
        assert "entries_by_age" in stats
    
    async def test_cache_cleanup(self, gateway):
        """Test cache cleanup functionality."""
        # Fill cache beyond max size
        for i in range(gateway.cache_max_size + 50):
            await gateway._cache_response(f"/test{i}", {}, {"data": i}, 300)
        
        # Should not exceed max size due to cleanup
        assert len(gateway.cache) <= gateway.cache_max_size
    
    async def test_configuration_validation(self):
        """Test configuration parameter validation."""
        config = {
            'health_check_interval': 1,  # Too low, should be adjusted
            'cache_max_size': 50,        # Too low, should be adjusted
            'default_timeout': 500,      # Too high, should be adjusted
        }
        
        gateway = AdvancedAPIGateway(config)
        
        assert gateway.health_check_interval >= 5
        assert gateway.cache_max_size >= 100
        assert gateway.default_timeout <= 300


class TestLoadBalancerStrategies:
    """Test suite for load balancer strategies."""
    
    @pytest.fixture
    def endpoints(self):
        """Create test endpoints with different weights."""
        return [
            ServiceEndpoint("ep1", "http://host1", weight=1),
            ServiceEndpoint("ep2", "http://host2", weight=2),
            ServiceEndpoint("ep3", "http://host3", weight=3),
        ]
    
    def test_round_robin_strategy(self, endpoints):
        """Test round-robin load balancing."""
        strategy = RoundRobinStrategy()
        counters = {"service": 0}
        
        # Test sequential selection
        results = []
        for _ in range(6):
            ep = strategy.select_endpoint(endpoints, "service", counters)
            results.append(ep.name)
        
        expected = ["ep1", "ep2", "ep3", "ep1", "ep2", "ep3"]
        assert results == expected
    
    def test_weighted_strategy_distribution(self, endpoints):
        """Test weighted strategy distribution."""
        strategy = WeightedStrategy()
        counters = {"service": 0}
        
        # Run many selections to test distribution
        selections = {}
        for _ in range(1000):
            ep = strategy.select_endpoint(endpoints, "service", counters)
            selections[ep.name] = selections.get(ep.name, 0) + 1
        
        # Check approximate distribution (weights: 1:2:3)
        total = sum(selections.values())
        assert abs(selections["ep1"] / total - 1/6) < 0.05  # ~16.7%
        assert abs(selections["ep2"] / total - 2/6) < 0.05  # ~33.3%
        assert abs(selections["ep3"] / total - 3/6) < 0.05  # ~50.0%
    
    def test_least_connections_strategy(self, endpoints):
        """Test least connections strategy."""
        strategy = LeastConnectionsStrategy()
        counters = {"service": 0}
        
        # Set different response times
        endpoints[0].response_times.extend([0.1, 0.2])  # avg: 0.15
        endpoints[1].response_times.extend([0.3, 0.4])  # avg: 0.35
        endpoints[2].response_times.extend([0.5, 0.6])  # avg: 0.55
        
        # Should always select the fastest endpoint
        for _ in range(10):
            ep = strategy.select_endpoint(endpoints, "service", counters)
            assert ep.name == "ep1"
    
    def test_empty_endpoints(self):
        """Test strategies with empty endpoint list."""
        strategies = [RoundRobinStrategy(), WeightedStrategy(), LeastConnectionsStrategy()]
        counters = {"service": 0}
        
        for strategy in strategies:
            result = strategy.select_endpoint([], "service", counters)
            assert result is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])