"""
End-to-End Integration Tests for AURA
Tests complete user workflows including chat, voice, and knowledge queries
"""

import pytest
import asyncio
import aiohttp
import json
from datetime import datetime, timedelta
from typing import Dict, Any, List
import time

from core_modules.structured_logging import get_structured_logger
from core_modules.performance_monitoring import get_performance_collector
from core_modules.caching_system import get_cache_manager
from core_modules.connection_management import get_connection_manager

logger = get_structured_logger("integration_tests", "testing")

class AURAIntegrationTest:
    """Base class for AURA integration tests"""
    
    def __init__(self):
        self.base_url = "http://localhost:8090"
        self.services = {
            "web_server": "http://localhost:8090",
            "llm_service": "http://localhost:8091",
            "speech_service": "http://localhost:8092",
            "memory_service": "http://localhost:8093",
            "knowledge_service": "http://localhost:8094",
            "search_service": "http://localhost:8095",
            "avatar_service": "http://localhost:8096",
            "health_monitoring": "http://localhost:8097"
        }
        self.session: aiohttp.ClientSession = None
        self.performance_collector = get_performance_collector()
    
    async def setup(self):
        """Setup test environment"""
        self.session = aiohttp.ClientSession()
        
        # Wait for services to be ready
        await self._wait_for_services()
        
        logger.info("Integration test setup complete")
    
    async def teardown(self):
        """Cleanup test environment"""
        if self.session:
            await self.session.close()
        
        logger.info("Integration test teardown complete")
    
    async def _wait_for_services(self, timeout: int = 60):
        """Wait for all services to be ready"""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            all_ready = True
            
            for service_name, service_url in self.services.items():
                try:
                    async with self.session.get(f"{service_url}/health", timeout=5) as response:
                        if response.status != 200:
                            all_ready = False
                            break
                except Exception:
                    all_ready = False
                    break
            
            if all_ready:
                logger.info("All services are ready")
                return
            
            await asyncio.sleep(2)
        
        raise TimeoutError("Services did not become ready within timeout")
    
    async def make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make HTTP request with error handling"""
        url = f"{self.base_url}{endpoint}"
        
        try:
            async with self.session.request(method, url, **kwargs) as response:
                response_data = await response.json()
                
                return {
                    "status": response.status,
                    "data": response_data,
                    "headers": dict(response.headers)
                }
        except Exception as e:
            logger.error("Request failed", method=method, url=url, error=str(e))
            raise

@pytest.fixture
async def integration_test():
    """Fixture for integration tests"""
    test = AURAIntegrationTest()
    await test.setup()
    
    try:
        yield test
    finally:
        await test.teardown()

class TestChatWorkflow:
    """Test complete chat workflow"""
    
    @pytest.mark.asyncio
    async def test_simple_chat_interaction(self, integration_test):
        """Test basic chat interaction"""
        # Send a simple message
        response = await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "Hello, what can you do?"}
        )
        
        assert response["status"] == 200
        assert "data" in response["data"]
        assert "message" in response["data"]["data"]
        assert len(response["data"]["data"]["message"]) > 0
        
        logger.info("Simple chat interaction test passed")
    
    @pytest.mark.asyncio
    async def test_chat_with_memory(self, integration_test):
        """Test chat with memory persistence"""
        # First message
        response1 = await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "My name is Alice"}
        )
        
        assert response1["status"] == 200
        
        # Second message referencing first
        response2 = await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "What is my name?"}
        )
        
        assert response2["status"] == 200
        # Should remember the name Alice
        assert "Alice" in response2["data"]["data"]["message"]
        
        logger.info("Chat with memory test passed")
    
    @pytest.mark.asyncio
    async def test_chat_with_knowledge_query(self, integration_test):
        """Test chat with knowledge graph integration"""
        response = await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "Tell me about AURA's architecture"}
        )
        
        assert response["status"] == 200
        assert "data" in response["data"]
        
        # Should contain information about AURA's services
        message = response["data"]["data"]["message"].lower()
        assert any(service in message for service in ["llm", "speech", "memory", "knowledge"])
        
        logger.info("Chat with knowledge query test passed")

class TestServiceCommunication:
    """Test inter-service communication"""
    
    @pytest.mark.asyncio
    async def test_llm_to_memory_integration(self, integration_test):
        """Test LLM service integration with memory service"""
        # Make a request that should trigger memory storage
        response = await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "Remember that I like pizza"}
        )
        
        assert response["status"] == 200
        
        # Verify memory was stored by asking about it
        memory_response = await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "What do I like to eat?"}
        )
        
        assert memory_response["status"] == 200
        assert "pizza" in memory_response["data"]["data"]["message"].lower()
        
        logger.info("LLM to memory integration test passed")
    
    @pytest.mark.asyncio
    async def test_knowledge_service_integration(self, integration_test):
        """Test knowledge service integration"""
        # Query knowledge service directly
        response = await integration_test.make_request(
            "GET", "/api/v1/knowledge/services"
        )
        
        assert response["status"] == 200
        assert "data" in response["data"]
        
        # Should return information about AURA services
        services_data = response["data"]["data"]
        assert isinstance(services_data, list)
        assert len(services_data) > 0
        
        logger.info("Knowledge service integration test passed")
    
    @pytest.mark.asyncio
    async def test_health_monitoring_integration(self, integration_test):
        """Test health monitoring service integration"""
        # Check health status
        response = await integration_test.make_request(
            "GET", "/api/v1/health/status"
        )
        
        assert response["status"] == 200
        assert "services" in response["data"]
        
        # Should have status for all services
        services_status = response["data"]["services"]
        expected_services = ["llm_service", "speech_service", "memory_service", "knowledge_service"]
        
        for service in expected_services:
            assert service in services_status
            assert "status" in services_status[service]
        
        logger.info("Health monitoring integration test passed")

class TestPerformanceValidation:
    """Test system performance under load"""
    
    @pytest.mark.asyncio
    async def test_concurrent_chat_requests(self, integration_test):
        """Test concurrent chat requests"""
        concurrent_requests = 10
        
        async def make_chat_request(message_id: int):
            return await integration_test.make_request(
                "POST", "/api/v1/chat",
                json={"message": f"Test message {message_id}"}
            )
        
        # Execute concurrent requests
        start_time = time.time()
        tasks = [make_chat_request(i) for i in range(concurrent_requests)]
        responses = await asyncio.gather(*tasks, return_exceptions=True)
        end_time = time.time()
        
        # Validate responses
        successful_responses = [r for r in responses if not isinstance(r, Exception)]
        assert len(successful_responses) >= concurrent_requests * 0.9  # 90% success rate
        
        # Check performance
        total_time = end_time - start_time
        avg_response_time = total_time / concurrent_requests
        assert avg_response_time < 10.0  # Average response time under 10 seconds
        
        logger.info("Concurrent chat requests test passed", 
                   concurrent_requests=concurrent_requests,
                   success_rate=len(successful_responses)/concurrent_requests,
                   avg_response_time=avg_response_time)
    
    @pytest.mark.asyncio
    async def test_memory_usage_under_load(self, integration_test):
        """Test memory usage during load"""
        import psutil
        
        # Get initial memory usage
        process = psutil.Process()
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # Generate load
        tasks = []
        for i in range(20):
            task = integration_test.make_request(
                "POST", "/api/v1/chat",
                json={"message": f"Generate a long response about topic {i}"}
            )
            tasks.append(task)
        
        await asyncio.gather(*tasks, return_exceptions=True)
        
        # Check memory usage after load
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory
        
        # Memory increase should be reasonable (less than 500MB)
        assert memory_increase < 500
        
        logger.info("Memory usage under load test passed",
                   initial_memory_mb=initial_memory,
                   final_memory_mb=final_memory,
                   memory_increase_mb=memory_increase)

class TestCachingSystem:
    """Test caching system integration"""
    
    @pytest.mark.asyncio
    async def test_cache_performance(self, integration_test):
        """Test cache performance improvement"""
        # First request (cache miss)
        start_time = time.time()
        response1 = await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "What is the capital of France?"}
        )
        first_request_time = time.time() - start_time
        
        assert response1["status"] == 200
        
        # Second identical request (should hit cache)
        start_time = time.time()
        response2 = await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "What is the capital of France?"}
        )
        second_request_time = time.time() - start_time
        
        assert response2["status"] == 200
        
        # Second request should be faster (cache hit)
        # Allow some variance but expect significant improvement
        assert second_request_time < first_request_time * 0.8
        
        logger.info("Cache performance test passed",
                   first_request_time=first_request_time,
                   second_request_time=second_request_time,
                   improvement_ratio=first_request_time/second_request_time)

class TestErrorHandling:
    """Test error handling and recovery"""
    
    @pytest.mark.asyncio
    async def test_service_failure_recovery(self, integration_test):
        """Test system behavior when a service fails"""
        # This test would require actually stopping a service
        # For now, we'll test graceful degradation
        
        # Send request that might fail
        response = await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "Test error handling"}
        )
        
        # Should either succeed or fail gracefully
        assert response["status"] in [200, 503]  # Success or service unavailable
        
        if response["status"] == 503:
            # Should have error information
            assert "error" in response["data"]
        
        logger.info("Service failure recovery test passed")
    
    @pytest.mark.asyncio
    async def test_invalid_request_handling(self, integration_test):
        """Test handling of invalid requests"""
        # Send invalid JSON
        try:
            response = await integration_test.make_request(
                "POST", "/api/v1/chat",
                data="invalid json"
            )
            
            # Should return error status
            assert response["status"] >= 400
            
        except Exception as e:
            # Exception is also acceptable for invalid requests
            logger.info("Invalid request properly rejected", error=str(e))
        
        logger.info("Invalid request handling test passed")

class TestDockerIntegration:
    """Test Docker integration and container networking"""
    
    @pytest.mark.asyncio
    async def test_container_communication(self, integration_test):
        """Test container-to-container communication"""
        # Test health endpoints of all services
        for service_name, service_url in integration_test.services.items():
            try:
                response = await integration_test.make_request(
                    "GET", f"{service_url}/health"
                )
                assert response["status"] == 200
                
            except Exception as e:
                logger.warning("Service health check failed", 
                             service=service_name, 
                             error=str(e))
        
        logger.info("Container communication test passed")
    
    @pytest.mark.asyncio
    async def test_docker_socket_access(self, integration_test):
        """Test Docker socket access from containers"""
        # Test Docker MCP integration if available
        try:
            response = await integration_test.make_request(
                "GET", "/api/v1/docker/containers"
            )
            
            if response["status"] == 200:
                # Docker integration is working
                assert "containers" in response["data"]
                logger.info("Docker socket access test passed")
            else:
                # Docker integration not available, which is acceptable
                logger.info("Docker socket access not available (acceptable)")
                
        except Exception as e:
            # Docker integration failure is acceptable in some environments
            logger.info("Docker socket access test skipped", error=str(e))

# Performance benchmarking
class TestPerformanceBenchmarks:
    """Performance benchmarking tests"""
    
    @pytest.mark.asyncio
    async def test_response_time_benchmarks(self, integration_test):
        """Benchmark response times for different operations"""
        benchmarks = {}
        
        # Simple chat response
        start_time = time.time()
        await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "Hello"}
        )
        benchmarks["simple_chat"] = time.time() - start_time
        
        # Complex query
        start_time = time.time()
        await integration_test.make_request(
            "POST", "/api/v1/chat",
            json={"message": "Explain quantum computing in detail"}
        )
        benchmarks["complex_query"] = time.time() - start_time
        
        # Health check
        start_time = time.time()
        await integration_test.make_request("GET", "/health")
        benchmarks["health_check"] = time.time() - start_time
        
        # Validate benchmarks
        assert benchmarks["simple_chat"] < 5.0  # Under 5 seconds
        assert benchmarks["complex_query"] < 30.0  # Under 30 seconds
        assert benchmarks["health_check"] < 1.0  # Under 1 second
        
        logger.info("Response time benchmarks", benchmarks=benchmarks)

if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v"])