#!/usr/bin/env python3
"""
Test script for caching and performance optimization system
"""

import asyncio
import sys
import os
import time
from pathlib import Path

# Add core modules to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../'))

from core_modules.caching_system import (
    get_cache_manager,
    CacheConfig,
    CacheLevel,
    CacheStrategy,
    create_memory_cache,
    create_multi_level_cache,
    cached,
    cache_context
)
from core_modules.query_optimization import (
    get_query_optimizer,
    optimized_query,
    QueryType
)
from core_modules.performance_monitoring import (
    get_performance_collector,
    monitor_performance,
    PerformanceLevel
)

class CachingPerformanceTester:
    """Test the caching and performance optimization system"""
    
    def __init__(self):
        self.test_results = []
        self.cache_manager = get_cache_manager()
        self.query_optimizer = get_query_optimizer()
        self.performance_collector = get_performance_collector()
    
    def log_test_result(self, test_name: str, success: bool, details: str = ""):
        """Log test result"""
        result = {
            "test": test_name,
            "success": success,
            "details": details
        }
        self.test_results.append(result)
        status = "✓" if success else "✗"
        print(f"{status} {test_name}: {details}")
    
    async def test_memory_cache(self):
        """Test memory cache functionality"""
        print("\n=== Testing Memory Cache ===")
        
        try:
            # Create memory cache
            cache = await create_memory_cache("test_memory_cache", max_size=100, default_ttl=60.0)
            
            if cache:
                self.log_test_result("Memory cache creation", True, "Cache created successfully")
                
                # Test basic operations
                await cache.set("test_key", "test_value", 30.0)
                value = await cache.get("test_key")
                
                if value == "test_value":
                    self.log_test_result("Cache set/get", True, "Basic operations working")
                else:
                    self.log_test_result("Cache set/get", False, f"Expected 'test_value', got {value}")
                
                # Test cache miss
                missing_value = await cache.get("nonexistent_key")
                if missing_value is None:
                    self.log_test_result("Cache miss handling", True, "Correctly returned None for missing key")
                else:
                    self.log_test_result("Cache miss handling", False, f"Expected None, got {missing_value}")
                
                # Test cache deletion
                await cache.delete("test_key")
                deleted_value = await cache.get("test_key")
                
                if deleted_value is None:
                    self.log_test_result("Cache deletion", True, "Key successfully deleted")
                else:
                    self.log_test_result("Cache deletion", False, "Key not properly deleted")
                
                # Test cache metrics
                metrics = cache.get_metrics()
                if hasattr(metrics[CacheLevel.MEMORY], 'hits'):
                    self.log_test_result("Cache metrics", True, 
                                       f"Metrics available: {metrics[CacheLevel.MEMORY].hits} hits")
                else:
                    self.log_test_result("Cache metrics", False, "Metrics not available")
            else:
                self.log_test_result("Memory cache creation", False, "Cache creation returned None")
                
        except Exception as e:
            self.log_test_result("Memory cache", False, f"Exception: {e}")
    
    async def test_multi_level_cache(self):
        """Test multi-level cache functionality"""
        print("\n=== Testing Multi-Level Cache ===")
        
        try:
            # Create multi-level cache
            cache = await create_multi_level_cache(
                "test_multi_cache", 
                [CacheLevel.MEMORY], 
                max_size=50
            )
            
            if cache:
                self.log_test_result("Multi-level cache creation", True, "Cache created successfully")
                
                # Test cache promotion (would need Redis for full test)
                await cache.set("multi_key", {"data": "complex_value"})
                value = await cache.get("multi_key")
                
                if value and value.get("data") == "complex_value":
                    self.log_test_result("Multi-level operations", True, "Complex data cached successfully")
                else:
                    self.log_test_result("Multi-level operations", False, f"Unexpected value: {value}")
                
                # Test cache clearing
                await cache.clear()
                cleared_value = await cache.get("multi_key")
                
                if cleared_value is None:
                    self.log_test_result("Cache clearing", True, "Cache cleared successfully")
                else:
                    self.log_test_result("Cache clearing", False, "Cache not properly cleared")
            else:
                self.log_test_result("Multi-level cache creation", False, "Cache creation failed")
                
        except Exception as e:
            self.log_test_result("Multi-level cache", False, f"Exception: {e}")
    
    async def test_cache_decorator(self):
        """Test cache decorator functionality"""
        print("\n=== Testing Cache Decorator ===")
        
        try:
            # Create cache for decorator test
            await create_memory_cache("decorator_cache", max_size=10)
            
            call_count = 0
            
            @cached("decorator_cache", ttl=60.0)
            async def expensive_function(x: int) -> int:
                nonlocal call_count
                call_count += 1
                await asyncio.sleep(0.1)  # Simulate expensive operation
                return x * 2
            
            # First call should execute function
            result1 = await expensive_function(5)
            if result1 == 10 and call_count == 1:
                self.log_test_result("Decorator first call", True, "Function executed and cached")
            else:
                self.log_test_result("Decorator first call", False, f"Unexpected result or call count")
            
            # Second call should use cache
            result2 = await expensive_function(5)
            if result2 == 10 and call_count == 1:  # Call count should still be 1
                self.log_test_result("Decorator cache hit", True, "Result served from cache")
            else:
                self.log_test_result("Decorator cache hit", False, f"Cache not used, call count: {call_count}")
            
            # Different parameter should execute function again
            result3 = await expensive_function(10)
            if result3 == 20 and call_count == 2:
                self.log_test_result("Decorator different params", True, "Function executed for different parameters")
            else:
                self.log_test_result("Decorator different params", False, f"Unexpected behavior")
                
        except Exception as e:
            self.log_test_result("Cache decorator", False, f"Exception: {e}")
    
    async def test_query_optimization(self):
        """Test query optimization functionality"""
        print("\n=== Testing Query Optimization ===")
        
        try:
            # Test query analysis
            query = "SELECT * FROM users WHERE age > 25 ORDER BY name"
            plan = self.query_optimizer.analyze_query(query)
            
            if plan and plan.original_query == query:
                self.log_test_result("Query analysis", True, 
                                   f"Query analyzed with {len(plan.strategies)} strategies")
            else:
                self.log_test_result("Query analysis", False, "Query analysis failed")
            
            # Test query execution with mock executor
            execution_count = 0
            
            async def mock_executor(query: str, params=None):
                nonlocal execution_count
                execution_count += 1
                await asyncio.sleep(0.05)  # Simulate query execution
                return [{"id": 1, "name": "John", "age": 30}]
            
            # First execution should run query
            result1 = await self.query_optimizer.execute_optimized_query(
                query, None, mock_executor
            )
            
            if result1 and execution_count == 1:
                self.log_test_result("Query execution", True, "Query executed successfully")
            else:
                self.log_test_result("Query execution", False, "Query execution failed")
            
            # Second execution might use cache (depending on query type)
            result2 = await self.query_optimizer.execute_optimized_query(
                query, None, mock_executor
            )
            
            if result2:
                self.log_test_result("Query caching", True, 
                                   f"Query result available, executions: {execution_count}")
            else:
                self.log_test_result("Query caching", False, "Query caching failed")
            
            # Test query statistics
            stats = self.query_optimizer.get_query_statistics()
            if stats and "total_queries" in stats:
                self.log_test_result("Query statistics", True, 
                                   f"Statistics available: {stats['total_queries']} queries")
            else:
                self.log_test_result("Query statistics", False, "Statistics not available")
                
        except Exception as e:
            self.log_test_result("Query optimization", False, f"Exception: {e}")
    
    async def test_performance_monitoring(self):
        """Test performance monitoring functionality"""
        print("\n=== Testing Performance Monitoring ===")
        
        try:
            # Test metric recording
            self.performance_collector.record_metric("test_metric", 42.0, 
                                                    self.performance_collector.MetricType.GAUGE)
            
            # Test performance decorator
            @monitor_performance("test_function")
            async def test_function():
                await asyncio.sleep(0.1)
                return "success"
            
            result = await test_function()
            
            if result == "success":
                self.log_test_result("Performance monitoring", True, "Function monitored successfully")
            else:
                self.log_test_result("Performance monitoring", False, "Performance monitoring failed")
            
            # Test metrics summary
            summary = self.performance_collector.get_metrics_summary()
            if summary and "total_metrics" in summary:
                self.log_test_result("Metrics summary", True, 
                                   f"Summary available: {summary['total_metrics']} metrics")
            else:
                self.log_test_result("Metrics summary", False, "Metrics summary not available")
            
            # Test system health score
            health_score = self.performance_collector.get_system_health_score()
            if health_score and "score" in health_score:
                self.log_test_result("System health score", True, 
                                   f"Health score: {health_score['score']} ({health_score['level']})")
            else:
                self.log_test_result("System health score", False, "Health score not available")
                
        except Exception as e:
            self.log_test_result("Performance monitoring", False, f"Exception: {e}")
    
    async def test_cache_context_manager(self):
        """Test cache context manager"""
        print("\n=== Testing Cache Context Manager ===")
        
        try:
            # Create cache for context manager test
            await create_memory_cache("context_cache", max_size=10)
            
            async with cache_context("context_cache") as cache:
                await cache.set("context_key", "context_value")
                value = await cache.get("context_key")
                
                if value == "context_value":
                    self.log_test_result("Cache context manager", True, "Context manager working correctly")
                else:
                    self.log_test_result("Cache context manager", False, f"Unexpected value: {value}")
                    
        except Exception as e:
            self.log_test_result("Cache context manager", False, f"Exception: {e}")
    
    async def test_performance_integration(self):
        """Test integration between caching and performance monitoring"""
        print("\n=== Testing Performance Integration ===")
        
        try:
            # Create cache and monitor its performance
            cache = await create_memory_cache("perf_test_cache", max_size=100)
            
            # Perform cache operations and monitor performance
            start_time = time.time()
            
            for i in range(50):
                await cache.set(f"key_{i}", f"value_{i}")
            
            for i in range(50):
                await cache.get(f"key_{i}")
            
            end_time = time.time()
            operation_time = end_time - start_time
            
            # Record performance metric
            self.performance_collector.record_metric(
                "cache_bulk_operations_time",
                operation_time,
                self.performance_collector.MetricType.TIMER
            )
            
            # Check cache metrics
            cache_metrics = cache.get_metrics()
            memory_metrics = cache_metrics.get(CacheLevel.MEMORY)
            
            if memory_metrics and memory_metrics.hits > 0:
                self.log_test_result("Performance integration", True, 
                                   f"Cache operations completed in {operation_time:.3f}s, "
                                   f"hit rate: {memory_metrics.hit_rate:.2%}")
            else:
                self.log_test_result("Performance integration", False, "Cache metrics not available")
                
        except Exception as e:
            self.log_test_result("Performance integration", False, f"Exception: {e}")
    
    async def cleanup_test_resources(self):
        """Clean up test resources"""
        try:
            # Close all caches
            await self.cache_manager.close_all()
            
            # Stop performance collection
            await self.performance_collector.stop_collection()
            
            self.log_test_result("Cleanup", True, "Test resources cleaned up")
        except Exception as e:
            self.log_test_result("Cleanup", False, f"Cleanup failed: {e}")
    
    async def run_all_tests(self):
        """Run all caching and performance tests"""
        print("=" * 60)
        print("AURA Caching and Performance Optimization Test Suite")
        print("=" * 60)
        
        # Run tests
        await self.test_memory_cache()
        await self.test_multi_level_cache()
        await self.test_cache_decorator()
        await self.test_query_optimization()
        await self.test_performance_monitoring()
        await self.test_cache_context_manager()
        await self.test_performance_integration()
        
        # Cleanup
        await self.cleanup_test_resources()
        
        # Print summary
        print("\n" + "=" * 60)
        print("Test Summary")
        print("=" * 60)
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for result in self.test_results if result['success'])
        failed_tests = total_tests - passed_tests
        
        print(f"Total tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {failed_tests}")
        print(f"Success rate: {(passed_tests/total_tests)*100:.1f}%")
        
        if failed_tests > 0:
            print("\nFailed tests:")
            for result in self.test_results:
                if not result['success']:
                    print(f"  - {result['test']}: {result['details']}")
        
        print("\nCaching and performance optimization test completed!")
        
        return failed_tests == 0

async def main():
    """Main test function"""
    tester = CachingPerformanceTester()
    success = await tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)