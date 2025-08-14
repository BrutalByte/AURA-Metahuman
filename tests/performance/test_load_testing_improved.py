"""
Load Testing Suite for AURA
Tests system performance under various load conditions with comprehensive metrics
"""

import pytest
import asyncio
import aiohttp
import time
import statistics
import psutil
import json
import structlog
from typing import List, Dict, Any, Optional, Callable, Awaitable, Union
from typing_extensions import TypedDict
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path

from core_modules.structured_logging import get_structured_logger
from core_modules.performance_monitoring import get_performance_collector
from core_modules.error_handler import handle_error, ErrorSeverity, ErrorCategory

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
    timestamp: datetime
    additional_metrics: Optional[Dict[str, Any]] = None

@dataclass
class LoadTestConfig:
    """Configuration for load testing"""
    base_url: str = "http://localhost:8090"
    max_connections: int = 100
    connections_per_host: int = 50
    dns_cache_ttl: int = 300
    total_timeout: int = 60
    connect_timeout: int = 10
    service_ready_retries: int = 30
    service_ready_delay: float = 1.0
    enable_performance_monitoring: bool = True

class TestScenario(TypedDict):
    """Type definition for test scenario configuration"""
    name: str
    endpoint: str
    method: str
    payload: Optional[Dict[str, Any]]
    num_requests: int
    concurrency: int
    expected_success_rate: float

class LoadTester:
    """Load testing framework for AURA with comprehensive monitoring"""
    
    def __init__(self, config: Optional[LoadTestConfig] = None):
        self.config = config or LoadTestConfig()
        self.session: Optional[aiohttp.ClientSession] = None
        self.performance_collector = get_performance_collector() if self.config.enable_performance_monitoring else None
        self.logger = structlog.get_logger("load_testing").bind(
            base_url=self.config.base_url
        )
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.setup()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.cleanup()
        return False
    
    async def setup(self):
        """Setup load testing environment"""
        self.logger.info("Setting up load testing environment")
        
        connector = aiohttp.TCPConnector(
            limit=self.config.max_connections,
            limit_per_host=self.config.connections_per_host,
            ttl_dns_cache=self.config.dns_cache_ttl,
            use_dns_cache=True,
            enable_cleanup_closed=True
        )
        
        timeout = aiohttp.ClientTimeout(
            total=self.config.total_timeout,
            connect=self.config.connect_timeout
        )
        
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={"User-Agent": "AURA-LoadTester/1.0"}
        )
        
        # Wait for services to be ready
        await self._wait_for_service_ready()
        self.logger.info("Load testing environment ready")
    
    async def cleanup(self):
        """Cleanup resources"""
        self.logger.info("Cleaning up load testing environment")
        
        if self.session:
            await self.session.close()
            # Give time for connections to close
            await asyncio.sleep(0.1)
    
    async def _wait_for_service_ready(self):
        """Wait for AURA services to be ready"""
        self.logger.info("Waiting for services to be ready")
        
        for attempt in range(self.config.service_ready_retries):
            try:
                async with self.session.get(f"{self.config.base_url}/health") as response:
                    if response.status == 200:
                        self.logger.info("Services are ready")
                        return
                        
            except Exception as e:
                self.logger.debug(
                    "Service not ready",
                    attempt=attempt + 1,
                    max_attempts=self.config.service_ready_retries,
                    error=str(e)
                )
                
            if attempt < self.config.service_ready_retries - 1:
                await asyncio.sleep(self.config.service_ready_delay)
        
        raise RuntimeError(
            f"Services failed to become ready within {self.config.service_ready_retries} attempts"
        )
    
    async def run_concurrent_requests(
        self,
        endpoint: str,
        num_requests: int,
        concurrency: int,
        payload: Optional[Dict[str, Any]] = None,
        method: str = "GET",
        progress_callback: Optional[Callable[[int, int], Awaitable[None]]] = None
    ) -> LoadTestResult:
        """
        Run concurrent requests against an endpoint.
        
        Args:
            endpoint: API endpoint to test
            num_requests: Total number of requests to make
            concurrency: Number of concurrent requests
            payload: Request payload for POST/PUT requests
            method: HTTP method to use
            progress_callback: Optional callback for progress updates
            
        Returns:
            LoadTestResult with comprehensive metrics
        """
        self.logger.info(
            "Starting load test",
            endpoint=endpoint,
            num_requests=num_requests,
            concurrency=concurrency,
            method=method
        )
        
        start_time = time.time()
        start_memory = psutil.Process().memory_info().rss / 1024 / 1024
        start_cpu = psutil.cpu_percent()
        
        semaphore = asyncio.Semaphore(concurrency)
        response_times = []
        successful_requests = 0
        failed_requests = 0
        completed_requests = 0
        
        async def make_request():
            nonlocal successful_requests, failed_requests, completed_requests
            
            async with semaphore:
                request_start = time.time()
                try:
                    if method.upper() in ["POST", "PUT", "PATCH"]:
                        async with self.session.request(
                            method.upper(),
                            f"{self.config.base_url}{endpoint}",
                            json=payload
                        ) as response:
                            await response.text()  # Consume response
                            if response.status < 400:
                                successful_requests += 1
                            else:
                                failed_requests += 1
                                self.logger.debug(
                                    "Request failed",
                                    status=response.status,
                                    endpoint=endpoint
                                )
                    else:
                        async with self.session.get(
                            f"{self.config.base_url}{endpoint}"
                        ) as response:
                            await response.text()
                            if response.status < 400:
                                successful_requests += 1
                            else:
                                failed_requests += 1
                                self.logger.debug(
                                    "Request failed",
                                    status=response.status,
                                    endpoint=endpoint
                                )
                                
                    response_times.append(time.time() - request_start)
                    
                except asyncio.TimeoutError:
                    failed_requests += 1
                    self.logger.warning("Request timeout", endpoint=endpoint)
                except aiohttp.ClientError as e:
                    failed_requests += 1
                    self.logger.error("Client error", endpoint=endpoint, error=str(e))
                except Exception as e:
                    failed_requests += 1
                    self.logger.error("Unexpected error", endpoint=endpoint, error=str(e))
                    handle_error(e, ErrorSeverity.MEDIUM, ErrorCategory.SYSTEM, "load_testing")
                
                completed_requests += 1
                
                # Report progress
                if progress_callback and completed_requests % max(1, num_requests // 10) == 0:
                    await progress_callback(completed_requests, num_requests)
        
        # Execute all requests
        tasks = [make_request() for _ in range(num_requests)]
        await asyncio.gather(*tasks, return_exceptions=True)
        
        total_time = time.time() - start_time
        end_memory = psutil.Process().memory_info().rss / 1024 / 1024
        end_cpu = psutil.cpu_percent()
        
        # Calculate percentiles safely
        p95_time = 0
        p99_time = 0
        if response_times:
            sorted_times = sorted(response_times)
            if len(sorted_times) >= 20:
                p95_time = sorted_times[int(len(sorted_times) * 0.95)]
            if len(sorted_times) >= 100:
                p99_time = sorted_times[int(len(sorted_times) * 0.99)]
        
        result = LoadTestResult(
            test_name=f"{method} {endpoint}",
            total_requests=num_requests,
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            total_time=total_time,
            avg_response_time=statistics.mean(response_times) if response_times else 0,
            min_response_time=min(response_times) if response_times else 0,
            max_response_time=max(response_times) if response_times else 0,
            p95_response_time=p95_time,
            p99_response_time=p99_time,
            requests_per_second=num_requests / total_time if total_time > 0 else 0,
            error_rate=failed_requests / num_requests if num_requests > 0 else 0,
            memory_usage_mb=end_memory - start_memory,
            cpu_usage_percent=end_cpu - start_cpu,
            timestamp=datetime.utcnow()
        )
        
        self.logger.info(
            "Load test completed",
            test_name=result.test_name,
            requests_per_second=result.requests_per_second,
            error_rate=result.error_rate,
            avg_response_time=result.avg_response_time
        )
        
        return result
    
    async def run_test_scenario(
        self,
        scenario: TestScenario,
        progress_callback: Optional[Callable[[int, int], Awaitable[None]]] = None
    ) -> LoadTestResult:
        """
        Run a complete test scenario with monitoring.
        
        Args:
            scenario: Test scenario configuration
            progress_callback: Optional callback for progress updates
            
        Returns:
            LoadTestResult with comprehensive metrics
        """
        monitor_id = None
        
        try:
            # Start performance monitoring if available
            if self.performance_collector:
                monitor_id = await self.performance_collector.start_monitoring(
                    "load_test",
                    tags={"test_name": scenario["name"]}
                )
            
            result = await self.run_concurrent_requests(
                endpoint=scenario["endpoint"],
                num_requests=scenario["num_requests"],
                concurrency=scenario["concurrency"],
                payload=scenario.get("payload"),
                method=scenario["method"],
                progress_callback=progress_callback
            )
            
            # Collect additional performance metrics
            if self.performance_collector and monitor_id:
                perf_metrics = await self.performance_collector.get_metrics(monitor_id)
                result.additional_metrics = perf_metrics
            
            # Validate against expected success rate
            if result.error_rate > (1.0 - scenario["expected_success_rate"]):
                self.logger.warning(
                    "Test scenario failed success rate expectation",
                    scenario_name=scenario["name"],
                    actual_success_rate=1.0 - result.error_rate,
                    expected_success_rate=scenario["expected_success_rate"]
                )
            
            return result
            
        finally:
            if self.performance_collector and monitor_id:
                await self.performance_collector.stop_monitoring(monitor_id)

class LoadTestReporter:
    """Generate reports from load test results"""
    
    @staticmethod
    def generate_summary_report(results: List[LoadTestResult]) -> Dict[str, Any]:
        """Generate summary report from multiple test results"""
        if not results:
            return {"error": "No test results provided"}
        
        total_requests = sum(r.total_requests for r in results)
        total_successful = sum(r.successful_requests for r in results)
        
        return {
            "summary": {
                "total_tests": len(results),
                "total_requests": total_requests,
                "total_successful_requests": total_successful,
                "overall_success_rate": total_successful / total_requests if total_requests > 0 else 0,
                "avg_response_time": statistics.mean([r.avg_response_time for r in results]),
                "max_requests_per_second": max(r.requests_per_second for r in results),
                "total_test_time": sum(r.total_time for r in results),
                "avg_memory_usage_mb": statistics.mean([r.memory_usage_mb for r in results]),
                "avg_cpu_usage_percent": statistics.mean([r.cpu_usage_percent for r in results])
            },
            "test_results": [asdict(r) for r in results],
            "generated_at": datetime.utcnow().isoformat()
        }
    
    @staticmethod
    def export_to_json(results: List[LoadTestResult], filepath: Union[str, Path]):
        """Export results to JSON file"""
        report = LoadTestReporter.generate_summary_report(results)
        
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        logger.info("Load test report exported", filepath=str(filepath))
    
    @staticmethod
    def print_summary(results: List[LoadTestResult]):
        """Print a formatted summary to console"""
        report = LoadTestReporter.generate_summary_report(results)
        summary = report["summary"]
        
        print("\n" + "="*60)
        print("LOAD TEST SUMMARY")
        print("="*60)
        print(f"Total Tests: {summary['total_tests']}")
        print(f"Total Requests: {summary['total_requests']}")
        print(f"Success Rate: {summary['overall_success_rate']:.2%}")
        print(f"Average Response Time: {summary['avg_response_time']:.3f}s")
        print(f"Max Requests/Second: {summary['max_requests_per_second']:.2f}")
        print(f"Total Test Time: {summary['total_test_time']:.2f}s")
        print(f"Average Memory Usage: {summary['avg_memory_usage_mb']:.2f} MB")
        print(f"Average CPU Usage: {summary['avg_cpu_usage_percent']:.2f}%")
        print("="*60)
        
        for result in results:
            print(f"\n{result.test_name}:")
            print(f"  Requests/sec: {result.requests_per_second:.2f}")
            print(f"  Error rate: {result.error_rate:.2%}")
            print(f"  Avg response: {result.avg_response_time:.3f}s")
            print(f"  P95 response: {result.p95_response_time:.3f}s")

# Pytest fixtures and test cases
@pytest.fixture
async def load_tester():
    """Fixture providing a configured load tester"""
    config = LoadTestConfig(
        base_url="http://localhost:8090",
        service_ready_retries=10,
        service_ready_delay=0.5
    )
    
    async with LoadTester(config) as tester:
        yield tester

@pytest.mark.asyncio
@pytest.mark.performance
class TestAURALoadTesting:
    """Load testing test cases for AURA"""
    
    async def test_health_endpoint_load(self, load_tester):
        """Test load on health endpoint"""
        result = await load_tester.run_concurrent_requests(
            endpoint="/health",
            num_requests=100,
            concurrency=10,
            method="GET"
        )
        
        assert result.error_rate < 0.01  # Less than 1% error rate
        assert result.avg_response_time < 0.1  # Less than 100ms average
        assert result.requests_per_second > 50  # At least 50 RPS
    
    async def test_api_endpoint_load(self, load_tester):
        """Test load on main API endpoints"""
        scenarios = [
            {
                "name": "Chat API Load Test",
                "endpoint": "/api/v1/chat",
                "method": "POST",
                "payload": {"message": "Hello, AURA!", "stream": False},
                "num_requests": 50,
                "concurrency": 5,
                "expected_success_rate": 0.95
            },
            {
                "name": "Status API Load Test",
                "endpoint": "/api/v1/status",
                "method": "GET",
                "payload": None,
                "num_requests": 100,
                "concurrency": 10,
                "expected_success_rate": 0.99
            }
        ]
        
        results = []
        for scenario in scenarios:
            result = await load_tester.run_test_scenario(scenario)
            results.append(result)
            
            # Validate scenario expectations
            success_rate = 1.0 - result.error_rate
            assert success_rate >= scenario["expected_success_rate"]
        
        # Export results
        LoadTestReporter.export_to_json(
            results,
            "test_reports/load_test_results.json"
        )
        LoadTestReporter.print_summary(results)
    
    async def test_sustained_load(self, load_tester):
        """Test sustained load over time"""
        # Run multiple rounds of requests to simulate sustained load
        results = []
        
        for round_num in range(3):
            result = await load_tester.run_concurrent_requests(
                endpoint="/health",
                num_requests=200,
                concurrency=20,
                method="GET"
            )
            results.append(result)
            
            # Brief pause between rounds
            await asyncio.sleep(1)
        
        # Verify performance doesn't degrade significantly
        first_round_rps = results[0].requests_per_second
        last_round_rps = results[-1].requests_per_second
        
        # Performance shouldn't degrade by more than 20%
        assert last_round_rps >= first_round_rps * 0.8
    
    @pytest.mark.slow
    async def test_stress_test(self, load_tester):
        """Stress test with high concurrency"""
        result = await load_tester.run_concurrent_requests(
            endpoint="/health",
            num_requests=1000,
            concurrency=50,
            method="GET"
        )
        
        # Under stress, we allow higher error rates but system should remain responsive
        assert result.error_rate < 0.1  # Less than 10% error rate
        assert result.avg_response_time < 1.0  # Less than 1s average response time
        
        print(f"Stress test completed: {result.requests_per_second:.2f} RPS, "
              f"{result.error_rate:.2%} error rate")

if __name__ == "__main__":
    # Example usage
    async def main():
        config = LoadTestConfig(base_url="http://localhost:8090")
        
        async with LoadTester(config) as tester:
            # Run a simple load test
            result = await tester.run_concurrent_requests(
                endpoint="/health",
                num_requests=100,
                concurrency=10
            )
            
            LoadTestReporter.print_summary([result])
    
    asyncio.run(main())