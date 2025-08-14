#!/usr/bin/env python3
"""
Performance Validation Script for AURA Program Freeze
Tests system performance under various load conditions
"""

import asyncio
import aiohttp
import time
import psutil
import json
import statistics
from typing import Dict, List, Any
from dataclasses import dataclass, field
from datetime import datetime
import subprocess
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

@dataclass
class PerformanceMetrics:
    """Performance metrics data structure."""
    test_name: str
    duration: float
    requests_per_second: float
    average_response_time: float
    min_response_time: float
    max_response_time: float
    p95_response_time: float
    p99_response_time: float
    success_rate: float
    memory_usage_mb: float
    cpu_usage_percent: float
    error_count: int
    details: Dict[str, Any] = field(default_factory=dict)

class PerformanceValidator:
    """Performance validation framework."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.results: List[PerformanceMetrics] = []
        
    async def run_all_performance_tests(self) -> Dict[str, Any]:
        """Run all performance validation tests."""
        print("Starting performance validation tests...")
        
        # Test different load scenarios
        await self._test_baseline_performance()
        await self._test_moderate_load()
        await self._test_high_load()
        await self._test_sustained_load()
        await self._test_memory_usage()
        await self._test_concurrent_users()
        
        return self._generate_performance_report()
    
    async def _test_baseline_performance(self):
        """Test baseline performance with single requests."""
        print("Testing baseline performance...")
        
        endpoints = [
            "/health",
            "/api/v1/status",
            "/api/v1/llm/models"
        ]
        
        for endpoint in endpoints:
            metrics = await self._run_load_test(
                endpoint=endpoint,
                concurrent_requests=1,
                total_requests=10,
                test_name=f"baseline_{endpoint.replace('/', '_')}"
            )
            self.results.append(metrics)
    
    async def _test_moderate_load(self):
        """Test moderate load performance."""
        print("Testing moderate load performance...")
        
        metrics = await self._run_load_test(
            endpoint="/health",
            concurrent_requests=10,
            total_requests=100,
            test_name="moderate_load"
        )
        self.results.append(metrics)
    
    async def _test_high_load(self):
        """Test high load performance."""
        print("Testing high load performance...")
        
        metrics = await self._run_load_test(
            endpoint="/health",
            concurrent_requests=50,
            total_requests=500,
            test_name="high_load"
        )
        self.results.append(metrics)
    
    async def _test_sustained_load(self):
        """Test sustained load over time."""
        print("Testing sustained load performance...")
        
        # Run for 2 minutes with moderate load
        start_time = time.time()
        end_time = start_time + 120  # 2 minutes
        
        response_times = []
        success_count = 0
        error_count = 0
        
        async with aiohttp.ClientSession() as session:
            while time.time() < end_time:
                tasks = []
                for _ in range(5):  # 5 concurrent requests every batch
                    task = self._make_request(session, "/health")
                    tasks.append(task)
                
                batch_start = time.time()
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                for result in results:
                    if isinstance(result, Exception):
                        error_count += 1
                    else:
                        success_count += 1
                        response_times.append(result)
                
                # Wait a bit before next batch
                await asyncio.sleep(0.5)
        
        total_duration = time.time() - start_time
        total_requests = success_count + error_count
        
        # Get system metrics
        memory_usage = psutil.virtual_memory().used / (1024 * 1024)  # MB
        cpu_usage = psutil.cpu_percent()
        
        metrics = PerformanceMetrics(
            test_name="sustained_load",
            duration=total_duration,
            requests_per_second=total_requests / total_duration,
            average_response_time=statistics.mean(response_times) if response_times else 0,
            min_response_time=min(response_times) if response_times else 0,
            max_response_time=max(response_times) if response_times else 0,
            p95_response_time=self._percentile(response_times, 95) if response_times else 0,
            p99_response_time=self._percentile(response_times, 99) if response_times else 0,
            success_rate=(success_count / total_requests * 100) if total_requests > 0 else 0,
            memory_usage_mb=memory_usage,
            cpu_usage_percent=cpu_usage,
            error_count=error_count
        )
        
        self.results.append(metrics)
    
    async def _test_memory_usage(self):
        """Test memory usage under load."""
        print("Testing memory usage...")
        
        # Get baseline memory usage
        baseline_memory = psutil.virtual_memory().used / (1024 * 1024)
        
        # Run load test and monitor memory
        memory_samples = []
        
        async def memory_monitor():
            while True:
                memory_usage = psutil.virtual_memory().used / (1024 * 1024)
                memory_samples.append(memory_usage)
                await asyncio.sleep(1)
        
        # Start memory monitoring
        monitor_task = asyncio.create_task(memory_monitor())
        
        try:
            # Run load test
            await self._run_load_test(
                endpoint="/api/v1/status",
                concurrent_requests=20,
                total_requests=200,
                test_name="memory_test_load"
            )
            
            # Wait a bit more to see memory behavior
            await asyncio.sleep(10)
            
        finally:
            monitor_task.cancel()
        
        # Analyze memory usage
        max_memory = max(memory_samples) if memory_samples else baseline_memory
        avg_memory = statistics.mean(memory_samples) if memory_samples else baseline_memory
        memory_increase = max_memory - baseline_memory
        
        metrics = PerformanceMetrics(
            test_name="memory_usage",
            duration=len(memory_samples),
            requests_per_second=0,
            average_response_time=0,
            min_response_time=0,
            max_response_time=0,
            p95_response_time=0,
            p99_response_time=0,
            success_rate=100,
            memory_usage_mb=avg_memory,
            cpu_usage_percent=0,
            error_count=0,
            details={
                "baseline_memory_mb": baseline_memory,
                "max_memory_mb": max_memory,
                "memory_increase_mb": memory_increase,
                "memory_samples": len(memory_samples)
            }
        )
        
        self.results.append(metrics)
    
    async def _test_concurrent_users(self):
        """Test concurrent user simulation."""
        print("Testing concurrent user performance...")
        
        # Simulate different user workflows
        user_workflows = [
            ["/health", "/api/v1/status"],
            ["/health", "/api/v1/llm/models"],
            ["/api/v1/status", "/health"]
        ]
        
        async def simulate_user(session, workflow):
            response_times = []
            errors = 0
            
            for endpoint in workflow:
                try:
                    response_time = await self._make_request(session, endpoint)
                    response_times.append(response_time)
                    # Simulate user think time
                    await asyncio.sleep(0.5)
                except Exception:
                    errors += 1
            
            return response_times, errors
        
        # Run concurrent user simulation
        start_time = time.time()
        
        async with aiohttp.ClientSession() as session:
            tasks = []
            for i in range(10):  # 10 concurrent users
                workflow = user_workflows[i % len(user_workflows)]
                task = simulate_user(session, workflow)
                tasks.append(task)
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Analyze results
        all_response_times = []
        total_errors = 0
        
        for result in results:
            if not isinstance(result, Exception):
                response_times, errors = result
                all_response_times.extend(response_times)
                total_errors += errors
        
        total_duration = time.time() - start_time
        total_requests = len(all_response_times) + total_errors
        
        metrics = PerformanceMetrics(
            test_name="concurrent_users",
            duration=total_duration,
            requests_per_second=total_requests / total_duration,
            average_response_time=statistics.mean(all_response_times) if all_response_times else 0,
            min_response_time=min(all_response_times) if all_response_times else 0,
            max_response_time=max(all_response_times) if all_response_times else 0,
            p95_response_time=self._percentile(all_response_times, 95) if all_response_times else 0,
            p99_response_time=self._percentile(all_response_times, 99) if all_response_times else 0,
            success_rate=((total_requests - total_errors) / total_requests * 100) if total_requests > 0 else 0,
            memory_usage_mb=psutil.virtual_memory().used / (1024 * 1024),
            cpu_usage_percent=psutil.cpu_percent(),
            error_count=total_errors
        )
        
        self.results.append(metrics)
    
    async def _run_load_test(self, endpoint: str, concurrent_requests: int, 
                           total_requests: int, test_name: str) -> PerformanceMetrics:
        """Run a load test against an endpoint."""
        print(f"Running {test_name}: {concurrent_requests} concurrent, {total_requests} total requests")
        
        start_time = time.time()
        response_times = []
        error_count = 0
        
        # Get initial system metrics
        initial_memory = psutil.virtual_memory().used / (1024 * 1024)
        initial_cpu = psutil.cpu_percent()
        
        async with aiohttp.ClientSession() as session:
            # Create batches of concurrent requests
            requests_per_batch = concurrent_requests
            num_batches = total_requests // requests_per_batch
            remaining_requests = total_requests % requests_per_batch
            
            for batch in range(num_batches):
                tasks = []
                for _ in range(requests_per_batch):
                    task = self._make_request(session, endpoint)
                    tasks.append(task)
                
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                for result in batch_results:
                    if isinstance(result, Exception):
                        error_count += 1
                    else:
                        response_times.append(result)
            
            # Handle remaining requests
            if remaining_requests > 0:
                tasks = []
                for _ in range(remaining_requests):
                    task = self._make_request(session, endpoint)
                    tasks.append(task)
                
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                for result in batch_results:
                    if isinstance(result, Exception):
                        error_count += 1
                    else:
                        response_times.append(result)
        
        total_duration = time.time() - start_time
        
        # Get final system metrics
        final_memory = psutil.virtual_memory().used / (1024 * 1024)
        final_cpu = psutil.cpu_percent()
        
        # Calculate metrics
        successful_requests = len(response_times)
        
        metrics = PerformanceMetrics(
            test_name=test_name,
            duration=total_duration,
            requests_per_second=total_requests / total_duration,
            average_response_time=statistics.mean(response_times) if response_times else 0,
            min_response_time=min(response_times) if response_times else 0,
            max_response_time=max(response_times) if response_times else 0,
            p95_response_time=self._percentile(response_times, 95) if response_times else 0,
            p99_response_time=self._percentile(response_times, 99) if response_times else 0,
            success_rate=(successful_requests / total_requests * 100) if total_requests > 0 else 0,
            memory_usage_mb=(initial_memory + final_memory) / 2,
            cpu_usage_percent=(initial_cpu + final_cpu) / 2,
            error_count=error_count,
            details={
                "endpoint": endpoint,
                "concurrent_requests": concurrent_requests,
                "total_requests": total_requests,
                "successful_requests": successful_requests
            }
        )
        
        return metrics
    
    async def _make_request(self, session: aiohttp.ClientSession, endpoint: str) -> float:
        """Make a single request and return response time."""
        start_time = time.time()
        
        try:
            async with session.get(f"{self.base_url}{endpoint}",
                                 timeout=aiohttp.ClientTimeout(total=30)) as response:
                await response.read()  # Ensure full response is received
                
                if response.status >= 400:
                    raise aiohttp.ClientError(f"HTTP {response.status}")
                
                return time.time() - start_time
                
        except Exception as e:
            raise e
    
    def _percentile(self, data: List[float], percentile: int) -> float:
        """Calculate percentile of data."""
        if not data:
            return 0
        
        sorted_data = sorted(data)
        index = (percentile / 100) * (len(sorted_data) - 1)
        
        if index.is_integer():
            return sorted_data[int(index)]
        else:
            lower_index = int(index)
            upper_index = lower_index + 1
            weight = index - lower_index
            
            if upper_index >= len(sorted_data):
                return sorted_data[lower_index]
            
            return sorted_data[lower_index] * (1 - weight) + sorted_data[upper_index] * weight
    
    def _generate_performance_report(self) -> Dict[str, Any]:
        """Generate performance validation report."""
        # Performance thresholds
        thresholds = {
            "max_response_time": 5.0,  # 5 seconds
            "min_success_rate": 95.0,  # 95%
            "max_memory_increase": 500,  # 500 MB
            "min_requests_per_second": 10  # 10 RPS for moderate load
        }
        
        # Analyze results
        failed_tests = []
        warnings = []
        
        for result in self.results:
            # Check response time threshold
            if result.max_response_time > thresholds["max_response_time"]:
                failed_tests.append(f"{result.test_name}: Max response time {result.max_response_time:.2f}s exceeds threshold")
            
            # Check success rate threshold
            if result.success_rate < thresholds["min_success_rate"]:
                failed_tests.append(f"{result.test_name}: Success rate {result.success_rate:.1f}% below threshold")
            
            # Check requests per second for load tests
            if "load" in result.test_name and result.requests_per_second < thresholds["min_requests_per_second"]:
                warnings.append(f"{result.test_name}: Low throughput {result.requests_per_second:.1f} RPS")
            
            # Check for high error rates
            if result.error_count > 0:
                warnings.append(f"{result.test_name}: {result.error_count} errors occurred")
        
        # Calculate overall statistics
        all_response_times = []
        total_requests = 0
        total_errors = 0
        
        for result in self.results:
            if result.test_name != "memory_usage":  # Exclude memory test from response time stats
                all_response_times.append(result.average_response_time)
                total_requests += result.details.get("total_requests", 0)
                total_errors += result.error_count
        
        overall_stats = {
            "average_response_time": statistics.mean(all_response_times) if all_response_times else 0,
            "total_requests_tested": total_requests,
            "total_errors": total_errors,
            "overall_success_rate": ((total_requests - total_errors) / total_requests * 100) if total_requests > 0 else 0
        }
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "performance_validation_results": {
                "overall_status": "PASSED" if not failed_tests else "FAILED",
                "failed_tests": failed_tests,
                "warnings": warnings,
                "overall_statistics": overall_stats,
                "thresholds_used": thresholds
            },
            "detailed_results": [
                {
                    "test_name": r.test_name,
                    "duration": r.duration,
                    "requests_per_second": r.requests_per_second,
                    "average_response_time": r.average_response_time,
                    "max_response_time": r.max_response_time,
                    "p95_response_time": r.p95_response_time,
                    "p99_response_time": r.p99_response_time,
                    "success_rate": r.success_rate,
                    "memory_usage_mb": r.memory_usage_mb,
                    "cpu_usage_percent": r.cpu_usage_percent,
                    "error_count": r.error_count,
                    "details": r.details
                }
                for r in self.results
            ]
        }
        
        return report

async def main():
    """Main function to run performance validation."""
    validator = PerformanceValidator()
    
    try:
        report = await validator.run_all_performance_tests()
        
        # Save report to file
        report_file = f"performance_validation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        # Print summary
        print(f"\n{'='*60}")
        print("PERFORMANCE VALIDATION RESULTS")
        print(f"{'='*60}")
        
        validation_results = report["performance_validation_results"]
        print(f"Overall Status: {validation_results['overall_status']}")
        print(f"Total Requests Tested: {validation_results['overall_statistics']['total_requests_tested']}")
        print(f"Total Errors: {validation_results['overall_statistics']['total_errors']}")
        print(f"Overall Success Rate: {validation_results['overall_statistics']['overall_success_rate']:.1f}%")
        print(f"Average Response Time: {validation_results['overall_statistics']['average_response_time']:.3f}s")
        print(f"Report saved to: {report_file}")
        
        if validation_results["failed_tests"]:
            print(f"\nFAILED PERFORMANCE TESTS:")
            for failed_test in validation_results["failed_tests"]:
                print(f"  ❌ {failed_test}")
        
        if validation_results["warnings"]:
            print(f"\nPERFORMANCE WARNINGS:")
            for warning in validation_results["warnings"]:
                print(f"  ⚠️  {warning}")
        
        if not validation_results["failed_tests"]:
            print("\n✅ All performance validation tests passed!")
            
        # Print detailed results
        print(f"\nDETAILED RESULTS:")
        for result in report["detailed_results"]:
            print(f"  {result['test_name']}:")
            print(f"    RPS: {result['requests_per_second']:.1f}")
            print(f"    Avg Response: {result['average_response_time']:.3f}s")
            print(f"    Max Response: {result['max_response_time']:.3f}s")
            print(f"    Success Rate: {result['success_rate']:.1f}%")
            if result['error_count'] > 0:
                print(f"    Errors: {result['error_count']}")
        
        # Exit with appropriate code
        if validation_results["failed_tests"]:
            sys.exit(1)
        else:
            sys.exit(0)
            
    except Exception as e:
        print(f"Performance validation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())