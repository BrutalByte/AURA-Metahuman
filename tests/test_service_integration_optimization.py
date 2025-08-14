"""
Tests for Service Integration Optimization System
"""

import pytest
import asyncio
import time
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '../'))

from core_modules.service_integration_optimizer import (
    ServiceIntegrationOptimizer,
    ServiceEndpoint,
    LoadBalancer,
    RequestBatcher,
    BatchRequest,
    RoutingStrategy,
    ServicePriority,
    get_service_integration_optimizer
)

class TestServiceEndpoint:
    """Test ServiceEndpoint functionality"""
    
    def test_service_endpoint_creation(self):
        """Test service endpoint creation"""
        endpoint = ServiceEndpoint(
            address="localhost",
            port=8080,
            health_endpoint="/health",
            weight=1.0,
            max_connections=100,
            timeout=30.0,
            priority=ServicePriority.HIGH
        )
        
        assert endpoint.address == "localhost"
        assert endpoint.port == 8080
        assert endpoint.health_endpoint == "/health"
        assert endpoint.weight == 1.0
        assert endpoint.max_connections == 100
        assert endpoint.timeout == 30.0
        assert endpoint.priority == ServicePriority.HIGH
        
        # Test default values
        assert endpoint.active_connections == 0
        assert endpoint.total_requests == 0
        assert endpoint.successful_requests == 0
        assert endpoint.failed_requests == 0
        assert endpoint.average_response_time == 0.0
        assert endpoint.is_healthy == True
    
    def test_success_rate_calculation(self):
        """Test success rate calculation"""
        endpoint = ServiceEndpoint("localhost", 8080)
        
        # No requests - should return 1.0
        assert endpoint.success_rate == 1.0
        assert endpoint.error_rate == 0.0
        
        # Add some requests
        endpoint.total_requests = 100
        endpoint.successful_requests = 80
        endpoint.failed_requests = 20
        
        assert abs(endpoint.success_rate - 0.8) < 0.001
        assert abs(endpoint.error_rate - 0.2) < 0.001
    
    def test_utilization_calculation(self):
        """Test connection utilization calculation"""
        endpoint = ServiceEndpoint("localhost", 8080, max_connections=100)
        
        # No active connections
        assert endpoint.utilization == 0.0
        
        # 50% utilization
        endpoint.active_connections = 50
        assert endpoint.utilization == 0.5
        
        # 100% utilization
        endpoint.active_connections = 100
        assert endpoint.utilization == 1.0

class TestLoadBalancer:
    """Test LoadBalancer functionality"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.load_balancer = LoadBalancer("test_service", RoutingStrategy.ROUND_ROBIN)
        
        # Add test endpoints
        self.endpoints = [
            ServiceEndpoint("server1", 8080),
            ServiceEndpoint("server2", 8080),
            ServiceEndpoint("server3", 8080)
        ]
        
        for endpoint in self.endpoints:
            self.load_balancer.add_endpoint(endpoint)
    
    def test_add_remove_endpoints(self):
        """Test adding and removing endpoints"""
        lb = LoadBalancer("test", RoutingStrategy.ROUND_ROBIN)
        
        # Add endpoint
        endpoint = ServiceEndpoint("test", 8080)
        lb.add_endpoint(endpoint)
        assert len(lb.endpoints) == 1
        assert lb.endpoints[0] == endpoint
        
        # Remove endpoint
        lb.remove_endpoint("test", 8080)
        assert len(lb.endpoints) == 0
    
    @pytest.mark.asyncio
    async def test_round_robin_selection(self):
        """Test round-robin endpoint selection"""
        self.load_balancer.strategy = RoutingStrategy.ROUND_ROBIN
        
        # Test round-robin behavior
        selected1 = await self.load_balancer.select_endpoint()
        selected2 = await self.load_balancer.select_endpoint()
        selected3 = await self.load_balancer.select_endpoint()
        selected4 = await self.load_balancer.select_endpoint()  # Should wrap around
        
        assert selected1 == self.endpoints[0]
        assert selected2 == self.endpoints[1]
        assert selected3 == self.endpoints[2]
        assert selected4 == self.endpoints[0]  # Wrapped around
    
    @pytest.mark.asyncio
    async def test_least_connections_selection(self):
        """Test least connections endpoint selection"""
        self.load_balancer.strategy = RoutingStrategy.LEAST_CONNECTIONS
        
        # Set different connection counts
        self.endpoints[0].active_connections = 10
        self.endpoints[1].active_connections = 5
        self.endpoints[2].active_connections = 15
        
        selected = await self.load_balancer.select_endpoint()
        assert selected == self.endpoints[1]  # Least connections
    
    @pytest.mark.asyncio
    async def test_response_time_selection(self):
        """Test response time based endpoint selection"""
        self.load_balancer.strategy = RoutingStrategy.RESPONSE_TIME
        
        # Set different response times
        self.endpoints[0].average_response_time = 0.5
        self.endpoints[1].average_response_time = 0.2
        self.endpoints[2].average_response_time = 0.8
        
        selected = await self.load_balancer.select_endpoint()
        assert selected == self.endpoints[1]  # Best response time
    
    @pytest.mark.asyncio
    async def test_health_based_selection(self):
        """Test health-based endpoint selection"""
        self.load_balancer.strategy = RoutingStrategy.HEALTH_BASED
        
        # Set different health metrics
        self.endpoints[0].successful_requests = 80
        self.endpoints[0].total_requests = 100
        self.endpoints[0].average_response_time = 0.3
        self.endpoints[0].active_connections = 20
        self.endpoints[0].max_connections = 100
        
        self.endpoints[1].successful_requests = 95
        self.endpoints[1].total_requests = 100
        self.endpoints[1].average_response_time = 0.2
        self.endpoints[1].active_connections = 10
        self.endpoints[1].max_connections = 100
        
        self.endpoints[2].successful_requests = 60
        self.endpoints[2].total_requests = 100
        self.endpoints[2].average_response_time = 0.5
        self.endpoints[2].active_connections = 50
        self.endpoints[2].max_connections = 100
        
        selected = await self.load_balancer.select_endpoint()
        assert selected == self.endpoints[1]  # Best health score
    
    @pytest.mark.asyncio
    async def test_no_healthy_endpoints(self):
        """Test behavior when no healthy endpoints available"""
        # Mark all endpoints as unhealthy
        for endpoint in self.endpoints:
            endpoint.is_healthy = False
        
        selected = await self.load_balancer.select_endpoint()
        assert selected is None
    
    def test_record_response_time(self):
        """Test response time recording"""
        endpoint = self.endpoints[0]
        
        # Record some response times
        self.load_balancer.record_response_time(endpoint, 0.1)
        self.load_balancer.record_response_time(endpoint, 0.2)
        self.load_balancer.record_response_time(endpoint, 0.3)
        
        # Check average is calculated correctly
        assert endpoint.average_response_time == 0.2

class TestRequestBatcher:
    """Test RequestBatcher functionality"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.batcher = RequestBatcher("test_service", batch_size=3, batch_timeout=0.1)
    
    @pytest.mark.asyncio
    async def test_batch_size_trigger(self):
        """Test batch processing triggered by size limit"""
        requests = []
        
        # Create test requests
        for i in range(3):
            request = BatchRequest(
                request_id=f"req_{i}",
                service_name="test_service",
                endpoint="/test",
                method="GET",
                data=None,
                headers={},
                timeout=30.0,
                created_at=datetime.now()
            )
            requests.append(request)
        
        # Add requests to batcher
        with patch.object(self.batcher, '_process_batch', new_callable=AsyncMock) as mock_process:
            for request in requests:
                await self.batcher.add_request(request)
            
            # Should have triggered batch processing
            mock_process.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_batch_timeout_trigger(self):
        """Test batch processing triggered by timeout"""
        request = BatchRequest(
            request_id="req_1",
            service_name="test_service",
            endpoint="/test",
            method="GET",
            data=None,
            headers={},
            timeout=30.0,
            created_at=datetime.now()
        )
        
        with patch.object(self.batcher, '_process_batch', new_callable=AsyncMock) as mock_process:
            await self.batcher.add_request(request)
            
            # Wait for timeout
            await asyncio.sleep(0.15)
            
            # Should have triggered batch processing due to timeout
            mock_process.assert_called_once()

class TestServiceIntegrationOptimizer:
    """Test ServiceIntegrationOptimizer functionality"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.optimizer = ServiceIntegrationOptimizer()
    
    @pytest.mark.asyncio
    async def test_service_registration(self):
        """Test service registration"""
        endpoints = [
            ServiceEndpoint("server1", 8080),
            ServiceEndpoint("server2", 8080)
        ]
        
        await self.optimizer.register_service(
            service_name="test_service",
            endpoints=endpoints,
            routing_strategy=RoutingStrategy.ROUND_ROBIN,
            enable_batching=True
        )
        
        # Check service was registered
        assert "test_service" in self.optimizer.load_balancers
        assert "test_service" in self.optimizer.request_batchers
        assert "test_service" in self.optimizer.service_metrics
        
        # Check load balancer has endpoints
        lb = self.optimizer.load_balancers["test_service"]
        assert len(lb.endpoints) == 2
        assert lb.strategy == RoutingStrategy.ROUND_ROBIN
    
    @pytest.mark.asyncio
    async def test_optimized_request_without_batching(self):
        """Test optimized request without batching"""
        endpoints = [ServiceEndpoint("server1", 8080)]
        
        await self.optimizer.register_service(
            service_name="test_service",
            endpoints=endpoints,
            enable_batching=False
        )
        
        # Mock the actual request execution
        with patch('asyncio.sleep', new_callable=AsyncMock):
            result = await self.optimizer.make_optimized_request(
                service_name="test_service",
                endpoint="/test",
                method="GET"
            )
        
        assert result["status"] == "success"
        assert "response_time" in result
        assert "endpoint" in result
        
        # Check metrics were updated
        endpoint = endpoints[0]
        assert endpoint.total_requests == 1
        assert endpoint.successful_requests == 1
        assert endpoint.active_connections == 0  # Should be decremented after request
    
    @pytest.mark.asyncio
    async def test_optimized_request_with_batching(self):
        """Test optimized request with batching"""
        endpoints = [ServiceEndpoint("server1", 8080)]
        
        await self.optimizer.register_service(
            service_name="test_service",
            endpoints=endpoints,
            enable_batching=True
        )
        
        result = await self.optimizer.make_optimized_request(
            service_name="test_service",
            endpoint="/test",
            method="GET",
            use_batching=True
        )
        
        assert result["status"] == "batched"
        assert "request_id" in result
    
    @pytest.mark.asyncio
    async def test_unregistered_service_error(self):
        """Test error handling for unregistered service"""
        with pytest.raises(ValueError, match="Service unknown_service not registered"):
            await self.optimizer.make_optimized_request(
                service_name="unknown_service",
                endpoint="/test"
            )
    
    @pytest.mark.asyncio
    async def test_no_healthy_endpoints_error(self):
        """Test error handling when no healthy endpoints available"""
        endpoints = [ServiceEndpoint("server1", 8080)]
        endpoints[0].is_healthy = False
        
        await self.optimizer.register_service(
            service_name="test_service",
            endpoints=endpoints
        )
        
        with pytest.raises(RuntimeError, match="No healthy endpoints available"):
            await self.optimizer.make_optimized_request(
                service_name="test_service",
                endpoint="/test"
            )
    
    def test_get_service_metrics(self):
        """Test getting service metrics"""
        # Register a service first
        asyncio.run(self.optimizer.register_service(
            service_name="test_service",
            endpoints=[ServiceEndpoint("server1", 8080)]
        ))
        
        metrics = self.optimizer.get_service_metrics("test_service")
        assert metrics is not None
        assert metrics.service_name == "test_service"
        assert "server1:8080" in metrics.endpoint_metrics
    
    def test_get_service_health(self):
        """Test getting service health status"""
        # Register a service first
        asyncio.run(self.optimizer.register_service(
            service_name="test_service",
            endpoints=[
                ServiceEndpoint("server1", 8080),
                ServiceEndpoint("server2", 8080)
            ]
        ))
        
        health = self.optimizer.get_service_health("test_service")
        assert health["service_name"] == "test_service"
        assert health["total_endpoints"] == 2
        assert health["healthy_endpoints"] == 2
        assert len(health["endpoints"]) == 2
        
        # Test unknown service
        health = self.optimizer.get_service_health("unknown_service")
        assert "error" in health
    
    @pytest.mark.asyncio
    async def test_health_check_loop(self):
        """Test health check background loop"""
        endpoints = [ServiceEndpoint("server1", 8080)]
        
        await self.optimizer.register_service(
            service_name="test_service",
            endpoints=endpoints
        )
        
        # Simulate high error rate
        endpoints[0].total_requests = 100
        endpoints[0].failed_requests = 60
        endpoints[0].successful_requests = 40
        
        # Run health check
        await self.optimizer._perform_health_checks()
        
        # Endpoint should be marked unhealthy due to high error rate
        assert not endpoints[0].is_healthy
        assert endpoints[0].last_health_check is not None
    
    @pytest.mark.asyncio
    async def test_metrics_update_loop(self):
        """Test metrics update background loop"""
        endpoints = [ServiceEndpoint("server1", 8080)]
        
        await self.optimizer.register_service(
            service_name="test_service",
            endpoints=endpoints
        )
        
        # Update some endpoint metrics
        endpoints[0].total_requests = 100
        endpoints[0].average_response_time = 0.5
        
        # Run metrics update
        await self.optimizer._update_metrics()
        
        # Check metrics were updated
        metrics = self.optimizer.get_service_metrics("test_service")
        assert metrics.average_latency == 0.5
        assert metrics.last_updated is not None
    
    @pytest.mark.asyncio
    async def test_optimizer_stop(self):
        """Test optimizer cleanup"""
        # Start optimizer (background tasks should be running)
        assert self.optimizer._health_check_task is not None
        assert self.optimizer._metrics_task is not None
        
        # Stop optimizer
        await self.optimizer.stop()
        
        # Tasks should be cancelled
        assert self.optimizer._health_check_task.cancelled()
        assert self.optimizer._metrics_task.cancelled()

class TestGlobalOptimizer:
    """Test global optimizer instance"""
    
    def test_get_global_optimizer(self):
        """Test getting global optimizer instance"""
        optimizer1 = get_service_integration_optimizer()
        optimizer2 = get_service_integration_optimizer()
        
        # Should return same instance
        assert optimizer1 is optimizer2
        assert isinstance(optimizer1, ServiceIntegrationOptimizer)

class TestOptimizedServiceCallDecorator:
    """Test optimized service call decorator"""
    
    @pytest.mark.asyncio
    async def test_decorator_with_async_function(self):
        """Test decorator with async function"""
        from core_modules.service_integration_optimizer import optimized_service_call
        
        @optimized_service_call("test_service")
        async def test_function(data=None):
            return {"original": "response"}
        
        # Register service
        optimizer = get_service_integration_optimizer()
        await optimizer.register_service(
            service_name="test_service",
            endpoints=[ServiceEndpoint("server1", 8080)]
        )
        
        # Mock the optimizer request
        with patch.object(optimizer, 'make_optimized_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = {"optimized": "response"}
            
            result = await test_function(data="test")
            
            mock_request.assert_called_once()
            assert result == {"optimized": "response"}
    
    def test_decorator_with_sync_function(self):
        """Test decorator with sync function"""
        from core_modules.service_integration_optimizer import optimized_service_call
        
        @optimized_service_call("test_service")
        def test_function(data=None):
            return {"original": "response"}
        
        # Test fallback behavior (when service not registered)
        result = test_function(data="test")
        assert result == {"original": "response"}

if __name__ == "__main__":
    pytest.main([__file__])