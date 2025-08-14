"""
Load Testing Suite for AURA
Tests system performance under various load conditions
"""

import pytest
import asyncio
import aiohttp
import time
import statistics
import psutil
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import json

from core_modules.structured_logging import get_structured_logger
from core_modules.performance_monitoring import get_performance_collector

logger = get_structured_logger("load_testing", "testing")

@dataclass
class LoadTestResult:
    """Results from a load test"""
    test_name: str
    total_requests: int
    successful_requests: int
    failed_requests: int
    total_time: float
    avg_response_time: float
    min_response_time: float
    max_response_time: float
    p95_response_time: float
    p99_response_time: float
    requests_per_second: float
    error_rate: float
    memory_usage_mb: float
    cpu_usage_percent: float

class LoadTester:
    """Load testing framework for AURA"""
    
    def __init__(self, base_url: str = "http://localhost:8090"):
        self.base_url = base_url
        self.session: aiohttp.ClientSession = None
        self.performance_collector = get_performance_collector()
    
    async def setup(self):
        """Setup load testing environment"""
        connector = aiohttp.TCPConnector(
            limit=100,  # Total connection pool size
            limit_per_host=50,  # Per-host connection limit
            ttl_dns_cache=300,
            use_dns_cache=True
        )
        
        timeout = aiohttp.ClientTimeout(total=60, connect=10)
        
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout
        )
        
        # Wait for services to be ready
        await self._wait_for_service_ready()
        
        logger.info("Load testing setup complete")
    
    async def teardown(self):
        """Cleanup load testing environment"""
        if self.session:
            await self.session.close()
        
        logger.info("Load testing teardown complete")
    
    async def _wait_for_service_ready(self, timeout: int = 30):
        """Wait for AURA to be ready"""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                async with self.session.get(f"{self.base_url}/health", timeout=5) as response:
                    if response.status == 200:
                        logger.info("AURA service is ready")
                        return
            except Exception:
                pass
            
            await asyncio.sleep(2)
        
        raise TimeoutError("AURA service did not become ready within timeout")
    
    async def _make_request(self, method: str, endpoint: str, **kwargs) -> Tuple[bool, float, str]:
        """Make a single request and return success, response time, and error"""
        url = f"{self.base_url}{endpoint}"
        start_time = time.time()
        
        try:
            async with self.session.request(method, url, **kwargs) as response:
                await response.read()  # Consume response body
                response_time = time.time() - start_time
                
                if response.status < 400:
                    return True, response_time, ""
                else:
                    return False, response_time, f"HTTP {response.status}"
                    
        except Exception as e:
            response_time = time.time() - start_time
            return False, response_time, str(e)
    
    async def run_load_test(self, 
                           test_name: str,
                           request_func: callable,
                           concurrent_users: int,
                           requests_per_user: int,
                           ramp_up_time: float = 0) -> LoadTestResult:
        """Run a load test with specified parameters"""
        
        logger.info("Starting load test", 
                   test_name=test_name,
                   concurrent_users=concurrent_users,
                   requests_per_user=requests_per_user)
        
        # Track system resources
        process = psutil.Process()
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # Prepare tasks
        tasks = []
        total_requests = concurrent_users * requests_per_user
        
        # Create user tasks with ramp-up
        for user_id in range(concurrent_users):
            if ramp_up_time > 0:
                delay = (ramp_up_time / concurrent_users) * user_id
            else:
                delay = 0
            
            task = self._simulate_user(user_id, requests_per_user, request_func, delay)
            tasks.append(task)
        
        # Execute load test
        start_time = time.time()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        total_time = time.time() - start_time
        
        # Collect results
        all_response_times = []
        successful_requests = 0
        failed_requests = 0
        
        for result in results:
            if isinstance(result, Exception):
                failed_requests += requests_per_user
                continue
            
            user_success, user_response_times = result
            successful_requests += user_success
            failed_requests += (requests_per_user - user_success)
            all_response_times.extend(user_response_times)
        
        # Calculate statistics
        if all_response_times:
            avg_response_time = statistics.mean(all_response_times)
            min_response_time = min(all_response_times)
            max_response_time = max(all_response_times)
            p95_response_time = statistics.quantiles(all_response_times, n=20)[18]  # 95th percentile
            p99_response_time = statistics.quantiles(all_response_times, n=100)[98]  # 99th percentile
        else:
            avg_response_time = min_response_time = max_response_time = 0
            p95_response_time = p99_response_time = 0
        
        requests_per_second = total_requests / total_time if total_time > 0 else 0
        error_rate = failed_requests / total_requests if total_requests > 0 else 0
        
        # Final system resource usage
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        cpu_usage = psutil.cpu_percent(interval=1)
        
        result = LoadTestResult(
            test_name=test_name,
            total_requests=total_requests,
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            total_time=total_time,
            avg_response_time=avg_response_time,
            min_response_time=min_response_time,
            max_response_time=max_response_time,
            p95_response_time=p95_response_time,
            p99_response_time=p99_response_time,
            requests_per_second=requests_per_second,
            error_rate=error_rate,
            memory_usage_mb=final_memory - initial_memory,
            cpu_usage_percent=cpu_usage
        )
        
        logger.info("Load test completed", 
                   test_name=test_name,
                   total_requests=total_requests,
                   successful_requests=successful_requests,
                   requests_per_second=requests_per_second,
                   avg_response_time=avg_response_time,
                   error_rate=error_rate)
        
        return result
    
    async def _simulate_user(self, 
                           user_id: int, 
                           requests_count: int, 
                           request_func: callable,
                           delay: float = 0) -> Tuple[int, List[float]]:
        """Simulate a single user making requests"""
        
        if delay > 0:
            await asyncio.sleep(delay)
        
        successful_requests = 0
        response_times = []
        
        for request_id in range(requests_count):
            try:
                success, response_time, error = await request_func(user_id, request_id)
                response_times.append(response_time)
                
                if success:
                    successful_requests += 1
                else:
                    logger.debug("Request failed", 
                               user_id=user_id, 
                               request_id=request_id, 
                               error=error)
                
                # Small delay between requests to simulate real user behavior
                await asyncio.sleep(0.1)
                
            except Exception as e:
                logger.error("User simulation error", 
                           user_id=user_id, 
                           request_id=request_id, 
                           error=str(e))
        
        return successful_requests, response_times

@pytest.fixture
async def load_tester():
    """Fixture for load testing"""
    tester = LoadTester()
    await tester.setup()
    
    try:
        yield tester
    finally:
        await tester.teardown()

class TestChatLoadTesting:
    """Load testing for chat functionality"""
    
    @pytest.mark.asyncio
    async def test_basic_chat_load(self, load_tester):
        """Test basic chat under load"""
        
        async def chat_request(user_id: int, request_id: int):
            return await load_tester._make_request(
                "POST", "/api/v1/chat",
                json={"message": f"Hello from user {user_id}, request {request_id}"}
            )
        
        result = await load_tester.run_load_test(
            test_name="basic_chat_load",
            request_func=chat_request,
            concurrent_users=10,
            requests_per_user=5,
            ramp_up_time=5.0
        )
        
        # Validate results
        assert result.error_rate < 0.1  # Less than 10% error rate
        assert result.avg_response_time < 10.0  # Average response under 10 seconds
        assert result.requests_per_second > 0.5  # At least 0.5 requests per second
        
        logger.info("Basic chat load test passed", result=result)
    
    @pytest.mark.asyncio
    async def test_concurrent_users_chat(self, load_tester):
        """Test chat with many concurrent users"""
        
        async def chat_request(user_id: int, request_id: int):
            messages = [
                "What is artificial intelligence?",
                "How does machine learning work?",
                "Tell me about neural networks",
                "What are the benefits of AI?",
                "Explain deep learning"
            ]
            message = messages[request_id % len(messages)]
            
            return await load_tester._make_request(
                "POST", "/api/v1/chat",
                json={"message": message}
            )
        
        result = await load_tester.run_load_test(
            test_name="concurrent_users_chat",
            request_func=chat_request,
            concurrent_users=25,
            requests_per_user=3,
            ramp_up_time=10.0
        )
        
        # Validate results
        assert result.error_rate < 0.15  # Less than 15% error rate
        assert result.avg_response_time < 15.0  # Average response under 15 seconds
        assert result.p95_response_time < 30.0  # 95th percentile under 30 seconds
        
        logger.info("Concurrent users chat test passed", result=result)
    
    @pytest.mark.asyncio
    async def test_sustained_load_chat(self, load_tester):
        """Test sustained load over time"""
        
        async def chat_request(user_id: int, request_id: int):
            return await load_tester._make_request(
                "POST", "/api/v1/chat",
                json={"message": f"Sustained load test message {request_id}"}
            )
        
        result = await load_tester.run_load_test(
            test_name="sustained_load_chat",
            request_func=chat_request,
            concurrent_users=15,
            requests_per_user=10,
            ramp_up_time=15.0
        )
        
        # Validate results
        assert result.error_rate < 0.2  # Less than 20% error rate
        assert result.memory_usage_mb < 1000  # Memory increase under 1GB
        
        logger.info("Sustained load chat test passed", result=result)

class TestServiceLoadTesting:
    """Load testing for individual services"""
    
    @pytest.mark.asyncio
    async def test_health_endpoint_load(self, load_tester):
        """Test health endpoint under load"""
        
        async def health_request(user_id: int, request_id: int):
            return await load_tester._make_request("GET", "/health")
        
        result = await load_tester.run_load_test(
            test_name="health_endpoint_load",
            request_func=health_request,
            concurrent_users=50,
            requests_per_user=10,
            ramp_up_time=5.0
        )
        
        # Health endpoint should be very fast and reliable
        assert result.error_rate < 0.05  # Less than 5% error rate
        assert result.avg_response_time < 1.0  # Average response under 1 second
        assert result.requests_per_second > 10.0  # At least 10 requests per second
        
        logger.info("Health endpoint load test passed", result=result)
    
    @pytest.mark.asyncio
    async def test_knowledge_service_load(self, load_tester):
        """Test knowledge service under load"""
        
        async def knowledge_request(user_id: int, request_id: int):
            return await load_tester._make_request("GET", "/api/v1/knowledge/services")
        
        result = await load_tester.run_load_test(
            test_name="knowledge_service_load",
            request_func=knowledge_request,
            concurrent_users=20,
            requests_per_user=5,
            ramp_up_time=5.0
        )
        
        # Validate results
        assert result.error_rate < 0.1  # Less than 10% error rate
        assert result.avg_response_time < 5.0  # Average response under 5 seconds
        
        logger.info("Knowledge service load test passed", result=result)

class TestMemoryAndResourceUsage:
    """Test memory and resource usage under load"""
    
    @pytest.mark.asyncio
    async def test_memory_leak_detection(self, load_tester):
        """Test for memory leaks during sustained load"""
        
        async def memory_test_request(user_id: int, request_id: int):
            # Generate requests that might cause memory issues
            large_message = "Tell me a very detailed story about " + "artificial intelligence " * 50
            return await load_tester._make_request(
                "POST", "/api/v1/chat",
                json={"message": large_message}
            )
        
        # Run multiple rounds to detect memory leaks
        results = []
        
        for round_num in range(3):
            result = await load_tester.run_load_test(
                test_name=f"memory_leak_round_{round_num}",
                request_func=memory_test_request,
                concurrent_users=10,
                requests_per_user=5,
                ramp_up_time=2.0
            )
            results.append(result)
            
            # Wait between rounds
            await asyncio.sleep(5)
        
        # Check for memory growth pattern
        memory_usage = [r.memory_usage_mb for r in results]
        
        # Memory usage shouldn't grow significantly between rounds
        if len(memory_usage) > 1:
            memory_growth = memory_usage[-1] - memory_usage[0]
            assert memory_growth < 500  # Less than 500MB growth
        
        logger.info("Memory leak detection test passed", memory_usage=memory_usage)
    
    @pytest.mark.asyncio
    async def test_cpu_usage_under_load(self, load_tester):
        """Test CPU usage under load"""
        
        async def cpu_intensive_request(user_id: int, request_id: int):
            # Request that might be CPU intensive
            return await load_tester._make_request(
                "POST", "/api/v1/chat",
                json={"message": "Perform complex mathematical calculations and explain the process"}
            )
        
        result = await load_tester.run_load_test(
            test_name="cpu_usage_test",
            request_func=cpu_intensive_request,
            concurrent_users=8,
            requests_per_user=3,
            ramp_up_time=5.0
        )
        
        # CPU usage should be reasonable
        assert result.cpu_usage_percent < 95  # Less than 95% CPU usage
        
        logger.info("CPU usage test passed", cpu_usage=result.cpu_usage_percent)

class TestErrorHandlingUnderLoad:
    """Test error handling under load conditions"""
    
    @pytest.mark.asyncio
    async def test_invalid_requests_under_load(self, load_tester):
        """Test handling of invalid requests under load"""
        
        async def invalid_request(user_id: int, request_id: int):
            # Mix of valid and invalid requests
            if request_id % 3 == 0:
                # Invalid request
                return await load_tester._make_request(
                    "POST", "/api/v1/chat",
                    data="invalid json data"
                )
            else:
                # Valid request
                return await load_tester._make_request(
                    "POST", "/api/v1/chat",
                    json={"message": "Valid message"}
                )
        
        result = await load_tester.run_load_test(
            test_name="invalid_requests_load",
            request_func=invalid_request,
            concurrent_users=15,
            requests_per_user=6,
            ramp_up_time=3.0
        )
        
        # System should handle invalid requests gracefully
        # About 1/3 should fail (invalid requests), 2/3 should succeed
        expected_error_rate = 1/3
        assert abs(result.error_rate - expected_error_rate) < 0.1
        
        logger.info("Invalid requests under load test passed", 
                   error_rate=result.error_rate,
                   expected_error_rate=expected_error_rate)

def generate_load_test_report(results: List[LoadTestResult]) -> str:
    """Generate a comprehensive load test report"""
    
    report = ["# AURA Load Test Report", ""]
    report.append(f"Generated: {datetime.now().isoformat()}")
    report.append("")
    
    for result in results:
        report.extend([
            f"## {result.test_name}",
            "",
            f"- **Total Requests**: {result.total_requests}",
            f"- **Successful Requests**: {result.successful_requests}",
            f"- **Failed Requests**: {result.failed_requests}",
            f"- **Error Rate**: {result.error_rate:.2%}",
            f"- **Total Time**: {result.total_time:.2f}s",
            f"- **Requests/Second**: {result.requests_per_second:.2f}",
            f"- **Average Response Time**: {result.avg_response_time:.2f}s",
            f"- **95th Percentile**: {result.p95_response_time:.2f}s",
            f"- **99th Percentile**: {result.p99_response_time:.2f}s",
            f"- **Memory Usage**: {result.memory_usage_mb:.2f}MB",
            f"- **CPU Usage**: {result.cpu_usage_percent:.1f}%",
            ""
        ])
    
    return "\n".join(report)

if __name__ == "__main__":
    # Run load tests directly
    pytest.main([__file__, "-v", "-s"])