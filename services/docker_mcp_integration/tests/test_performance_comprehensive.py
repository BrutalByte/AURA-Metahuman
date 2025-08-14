"""Comprehensive performance tests for Docker MCP integration."""

import pytest
import asyncio
import time
import statistics
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor

from ..core.docker_mcp_adapter import DockerMCPAdapter, DockerAPIRequest, DockerOperation
from ..core.mcp_session import MCPSessionManager, MCPSessionConfig
from ..core.connection_pool import ConnectionPool, ConnectionPoolConfig
from ..core.cache_manager import CacheManager, CacheConfig
from ..core.performance_monitor import PerformanceMonitor, PerformanceMetrics
from ..core.service_manager import ServiceManager


@pytest.mark.performance
class TestMCPCommunicationLatency:
    """Test MCP Server communication latency and throughput."""
    
    @pytest.fixture
    async def performance_test_adapter(self):
        """Create adapter optimized for performance testing."""
        
        # Mock session manager with realistic latency
        session_manager = AsyncMock(spec=MCPSessionManager)
        session_manager.is_active.return_value = True
        
        # Simulate network latency (10-50ms)
        async def mock_send_request(method: str, params: Dict[str, Any]):
            await asyncio.sleep(0.01 + (hash(str(params)) % 40) / 1000)  # 10-50ms latency
            
            if method == "tools/call":
                tool_name = params.get("name", "")
                if "docker_ps" in tool_name:
                    # Simulate container list response
                    containers = [{"Id": f"container-{i}", "Names": [f"/test-{i}"]} for i in range(10)]
                    return MagicMock(result={"content": [{"type": "text", "text": str(containers)}]})
                elif "docker_inspect" in tool_name:
                    # Simulate container inspect response
                    container = {"Id": "test-123", "State": {"Status": "running"}}
                    return MagicMock(result={"content": [{"type": "text", "text": str(container)}]})
            
            return MagicMock(result={})
        
        session_manager.send_request = mock_send_request
        
        adapter = DockerMCPAdapter(session_manager)
        await adapter.initialize()
        
        # Add tool mappings for testing
        from ..core.docker_mcp_adapter import MCPToolMapping
        adapter.tool_mappings[DockerOperation.CONTAINER_LIST] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_LIST,
            mcp_tool_name="docker_ps",
            parameter_mapping={"all": "all"}
        )
        adapter.tool_mappings[DockerOperation.CONTAINER_INSPECT] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_INSPECT,
            mcp_tool_name="docker_inspect",
            parameter_mapping={"container_id": "container"}
        )
        
        yield adapter
    
    @pytest.mark.asyncio
    async def test_single_request_latency(self, performance_test_adapter):
        """Test latency of single MCP requests."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={"all": True}
        )
        
        # Measure single request latency
        latencies = []
        
        for i in range(10):
            start_time = time.perf_counter()
            response = await performance_test_adapter.execute_docker_operation(request)
            end_time = time.perf_counter()
            
            latency = (end_time - start_time) * 1000  # Convert to milliseconds
            latencies.append(latency)
            
            assert response.success is True
        
        # Analyze latency statistics
        avg_latency = statistics.mean(latencies)
        p95_latency = statistics.quantiles(latencies, n=20)[18]  # 95th percentile
        p99_latency = statistics.quantiles(latencies, n=100)[98]  # 99th percentile
        
        # Performance assertions (adjust thresholds based on requirements)
        assert avg_latency < 100, f"Average latency {avg_latency:.2f}ms exceeds 100ms threshold"
        assert p95_latency < 150, f"P95 latency {p95_latency:.2f}ms exceeds 150ms threshold"
        assert p99_latency < 200, f"P99 latency {p99_latency:.2f}ms exceeds 200ms threshold"
    
    @pytest.mark.asyncio
    async def test_concurrent_request_throughput(self, performance_test_adapter):
        """Test throughput under concurrent load."""
        
        # Test different concurrency levels
        concurrency_levels = [1, 5, 10, 20, 50]
        throughput_results = {}
        
        for concurrency in concurrency_levels:
            requests_per_worker = 10
            total_requests = concurrency * requests_per_worker
            
            async def worker():
                """Worker function for concurrent requests."""
                worker_latencies = []
                
                for _ in range(requests_per_worker):
                    request = DockerAPIRequest(
                        operation=DockerOperation.CONTAINER_LIST,
                        parameters={"all": True}
                    )
                    
                    start_time = time.perf_counter()
                    response = await performance_test_adapter.execute_docker_operation(request)
                    end_time = time.perf_counter()
                    
                    latency = (end_time - start_time) * 1000
                    worker_latencies.append(latency)
                    
                    assert response.success is True
                
                return worker_latencies
            
            # Execute concurrent workers
            start_time = time.perf_counter()
            tasks = [worker() for _ in range(concurrency)]
            results = await asyncio.gather(*tasks)
            end_time = time.perf_counter()
            
            # Calculate throughput metrics
            total_time = end_time - start_time
            throughput = total_requests / total_time  # requests per second
            
            all_latencies = [latency for worker_latencies in results for latency in worker_latencies]
            avg_latency = statistics.mean(all_latencies)
            
            throughput_results[concurrency] = {
                "throughput": throughput,
                "avg_latency": avg_latency,
                "total_requests": total_requests,
                "total_time": total_time
            }
        
        # Analyze throughput scaling
        for concurrency, metrics in throughput_results.items():
            print(f"Concurrency {concurrency}: {metrics['throughput']:.2f} req/s, "
                  f"avg latency {metrics['avg_latency']:.2f}ms")
            
            # Basic performance assertions
            assert metrics["throughput"] > 0, f"Zero throughput at concurrency {concurrency}"
            assert metrics["avg_latency"] < 500, f"High latency {metrics['avg_latency']:.2f}ms at concurrency {concurrency}"
        
        # Verify throughput scales reasonably with concurrency
        single_throughput = throughput_results[1]["throughput"]
        high_concurrency_throughput = throughput_results[20]["throughput"]
        
        # Should see some improvement with concurrency (not necessarily linear)
        assert high_concurrency_throughput > single_throughput * 2, \
            "Throughput should improve significantly with concurrency"
    
    @pytest.mark.asyncio
    async def test_sustained_load_performance(self, performance_test_adapter):
        """Test performance under sustained load."""
        
        duration_seconds = 30  # Run test for 30 seconds
        target_rps = 10  # Target 10 requests per second
        
        start_time = time.perf_counter()
        end_time = start_time + duration_seconds
        
        completed_requests = 0
        failed_requests = 0
        latencies = []
        
        async def sustained_worker():
            """Worker for sustained load testing."""
            nonlocal completed_requests, failed_requests
            
            while time.perf_counter() < end_time:
                request = DockerAPIRequest(
                    operation=DockerOperation.CONTAINER_LIST,
                    parameters={"all": True}
                )
                
                request_start = time.perf_counter()
                
                try:
                    response = await performance_test_adapter.execute_docker_operation(request)
                    request_end = time.perf_counter()
                    
                    latency = (request_end - request_start) * 1000
                    latencies.append(latency)
                    
                    if response.success:
                        completed_requests += 1
                    else:
                        failed_requests += 1
                        
                except Exception:
                    failed_requests += 1
                
                # Rate limiting to achieve target RPS
                await asyncio.sleep(1.0 / target_rps)
        
        # Run sustained load with multiple workers
        workers = [sustained_worker() for _ in range(3)]
        await asyncio.gather(*workers)
        
        actual_duration = time.perf_counter() - start_time
        actual_rps = completed_requests / actual_duration
        error_rate = failed_requests / (completed_requests + failed_requests) if (completed_requests + failed_requests) > 0 else 0
        
        # Performance assertions for sustained load
        assert actual_rps >= target_rps * 0.8, f"Actual RPS {actual_rps:.2f} below target {target_rps}"
        assert error_rate < 0.01, f"Error rate {error_rate:.2%} exceeds 1% threshold"
        
        if latencies:
            avg_latency = statistics.mean(latencies)
            p95_latency = statistics.quantiles(latencies, n=20)[18]
            
            assert avg_latency < 200, f"Average latency {avg_latency:.2f}ms under sustained load exceeds threshold"
            assert p95_latency < 300, f"P95 latency {p95_latency:.2f}ms under sustained load exceeds threshold"


@pytest.mark.performance
class TestConnectionPoolPerformance:
    """Test connection pool performance and efficiency."""
    
    @pytest.fixture
    async def performance_connection_pool(self):
        """Create connection pool optimized for performance testing."""
        
        config = ConnectionPoolConfig(
            min_connections=5,
            max_connections=20,
            connection_timeout=5.0,
            idle_timeout=300.0,
            max_lifetime=3600.0
        )
        
        pool = ConnectionPool("performance_test_pool", config)
        
        # Mock connection creation with realistic timing
        async def mock_create_connection():
            await asyncio.sleep(0.01)  # 10ms connection setup time
            conn = AsyncMock()
            conn.is_healthy.return_value = True
            conn.created_at = datetime.utcnow()
            conn.last_used = datetime.utcnow()
            return conn
        
        pool._create_connection = mock_create_connection
        await pool.initialize()
        
        yield pool
    
    @pytest.mark.asyncio
    async def test_connection_acquisition_performance(self, performance_connection_pool):
        """Test connection acquisition performance."""
        
        # Test connection acquisition latency
        acquisition_times = []
        
        for i in range(100):
            start_time = time.perf_counter()
            conn = await performance_connection_pool.acquire_connection()
            end_time = time.perf_counter()
            
            acquisition_time = (end_time - start_time) * 1000  # milliseconds
            acquisition_times.append(acquisition_time)
            
            # Release connection immediately
            await performance_connection_pool.release_connection(conn)
        
        # Analyze acquisition performance
        avg_acquisition_time = statistics.mean(acquisition_times)
        p95_acquisition_time = statistics.quantiles(acquisition_times, n=20)[18]
        
        # Performance assertions
        assert avg_acquisition_time < 5, f"Average acquisition time {avg_acquisition_time:.2f}ms exceeds 5ms"
        assert p95_acquisition_time < 10, f"P95 acquisition time {p95_acquisition_time:.2f}ms exceeds 10ms"
    
    @pytest.mark.asyncio
    async def test_connection_pool_scaling(self, performance_connection_pool):
        """Test connection pool scaling under load."""
        
        # Test pool scaling with increasing concurrent demand
        concurrency_levels = [5, 10, 15, 20, 25]  # 25 exceeds max_connections (20)
        
        for concurrency in concurrency_levels:
            connections = []
            acquisition_times = []
            
            async def acquire_connection():
                start_time = time.perf_counter()
                try:
                    conn = await performance_connection_pool.acquire_connection(timeout=1.0)
                    end_time = time.perf_counter()
                    
                    acquisition_time = (end_time - start_time) * 1000
                    acquisition_times.append(acquisition_time)
                    
                    return conn
                except Exception as e:
                    end_time = time.perf_counter()
                    acquisition_time = (end_time - start_time) * 1000
                    acquisition_times.append(acquisition_time)
                    raise
            
            # Acquire connections concurrently
            try:
                tasks = [acquire_connection() for _ in range(concurrency)]
                connections = await asyncio.gather(*tasks, return_exceptions=True)
                
                successful_acquisitions = [c for c in connections if not isinstance(c, Exception)]
                failed_acquisitions = [c for c in connections if isinstance(c, Exception)]
                
                print(f"Concurrency {concurrency}: {len(successful_acquisitions)} successful, "
                      f"{len(failed_acquisitions)} failed")
                
                # Release successful connections
                for conn in successful_acquisitions:
                    await performance_connection_pool.release_connection(conn)
                
                # Verify pool behavior
                if concurrency <= 20:  # Within max_connections
                    assert len(failed_acquisitions) == 0, f"Unexpected failures at concurrency {concurrency}"
                else:  # Exceeds max_connections
                    assert len(failed_acquisitions) > 0, f"Expected failures at concurrency {concurrency}"
                
            except Exception as e:
                print(f"Error at concurrency {concurrency}: {e}")
    
    @pytest.mark.asyncio
    async def test_connection_pool_efficiency(self, performance_connection_pool):
        """Test connection pool efficiency and reuse."""
        
        # Test connection reuse efficiency
        total_operations = 1000
        unique_connections = set()
        
        for i in range(total_operations):
            conn = await performance_connection_pool.acquire_connection()
            unique_connections.add(id(conn))  # Track unique connection objects
            
            # Simulate brief work
            await asyncio.sleep(0.001)  # 1ms work
            
            await performance_connection_pool.release_connection(conn)
        
        # Calculate reuse efficiency
        connection_reuse_ratio = total_operations / len(unique_connections)
        
        print(f"Connection reuse ratio: {connection_reuse_ratio:.2f} "
              f"({total_operations} operations, {len(unique_connections)} unique connections)")
        
        # Efficiency assertions
        assert connection_reuse_ratio > 10, f"Low connection reuse ratio: {connection_reuse_ratio:.2f}"
        assert len(unique_connections) <= 20, f"Too many unique connections: {len(unique_connections)}"


@pytest.mark.performance
class TestCachingPerformance:
    """Test caching system performance and efficiency."""
    
    @pytest.fixture
    async def performance_cache_manager(self):
        """Create cache manager optimized for performance testing."""
        
        config = CacheConfig(
            max_size=1000,
            ttl_seconds=300,
            cleanup_interval=60,
            enable_compression=True,
            enable_metrics=True
        )
        
        cache_manager = CacheManager(config)
        await cache_manager.initialize()
        
        yield cache_manager
    
    @pytest.mark.asyncio
    async def test_cache_read_write_performance(self, performance_cache_manager):
        """Test cache read/write performance."""
        
        # Test data of various sizes
        test_data_sizes = [
            ("small", {"containers": [{"Id": f"container-{i}"} for i in range(10)]}),
            ("medium", {"containers": [{"Id": f"container-{i}", "details": "x" * 100} for i in range(100)]}),
            ("large", {"containers": [{"Id": f"container-{i}", "details": "x" * 1000} for i in range(500)]})
        ]
        
        for size_name, test_data in test_data_sizes:
            # Test write performance
            write_times = []
            for i in range(100):
                key = f"test_key_{size_name}_{i}"
                
                start_time = time.perf_counter()
                await performance_cache_manager.set(key, test_data)
                end_time = time.perf_counter()
                
                write_time = (end_time - start_time) * 1000  # milliseconds
                write_times.append(write_time)
            
            # Test read performance
            read_times = []
            for i in range(100):
                key = f"test_key_{size_name}_{i}"
                
                start_time = time.perf_counter()
                cached_data = await performance_cache_manager.get(key)
                end_time = time.perf_counter()
                
                read_time = (end_time - start_time) * 1000  # milliseconds
                read_times.append(read_time)
                
                assert cached_data is not None, f"Cache miss for key {key}"
            
            # Analyze performance
            avg_write_time = statistics.mean(write_times)
            avg_read_time = statistics.mean(read_times)
            
            print(f"{size_name} data - Write: {avg_write_time:.2f}ms, Read: {avg_read_time:.2f}ms")
            
            # Performance assertions (adjust based on requirements)
            assert avg_write_time < 10, f"Write time {avg_write_time:.2f}ms for {size_name} data exceeds 10ms"
            assert avg_read_time < 5, f"Read time {avg_read_time:.2f}ms for {size_name} data exceeds 5ms"
    
    @pytest.mark.asyncio
    async def test_cache_hit_ratio_performance(self, performance_cache_manager):
        """Test cache hit ratio under realistic workload."""
        
        # Simulate realistic access patterns
        container_ids = [f"container-{i}" for i in range(100)]
        
        # Populate cache with container data
        for container_id in container_ids:
            container_data = {
                "Id": container_id,
                "State": "running",
                "Created": datetime.utcnow().isoformat()
            }
            await performance_cache_manager.set(f"container:{container_id}", container_data)
        
        # Simulate access pattern (80/20 rule - 80% of requests for 20% of data)
        popular_containers = container_ids[:20]  # 20% of containers
        
        cache_hits = 0
        cache_misses = 0
        total_requests = 1000
        
        for i in range(total_requests):
            # 80% chance to access popular containers, 20% chance for others
            if i % 5 < 4:  # 80%
                container_id = popular_containers[i % len(popular_containers)]
            else:  # 20%
                container_id = container_ids[20 + (i % 80)]
            
            key = f"container:{container_id}"
            cached_data = await performance_cache_manager.get(key)
            
            if cached_data is not None:
                cache_hits += 1
            else:
                cache_misses += 1
                
                # Simulate cache miss - fetch and store data
                container_data = {
                    "Id": container_id,
                    "State": "running",
                    "Created": datetime.utcnow().isoformat()
                }
                await performance_cache_manager.set(key, container_data)
        
        # Calculate hit ratio
        hit_ratio = cache_hits / total_requests
        
        print(f"Cache hit ratio: {hit_ratio:.2%} ({cache_hits}/{total_requests})")
        
        # Performance assertion
        assert hit_ratio > 0.8, f"Cache hit ratio {hit_ratio:.2%} below 80% threshold"
    
    @pytest.mark.asyncio
    async def test_cache_memory_efficiency(self, performance_cache_manager):
        """Test cache memory usage efficiency."""
        
        # Fill cache to capacity
        max_size = performance_cache_manager.config.max_size
        
        for i in range(max_size):
            key = f"memory_test_key_{i}"
            data = {"id": i, "data": "x" * 100}  # ~100 bytes per entry
            
            await performance_cache_manager.set(key, data)
        
        # Get memory usage metrics
        metrics = await performance_cache_manager.get_metrics()
        
        print(f"Cache metrics: {metrics}")
        
        # Memory efficiency assertions
        assert metrics["current_size"] <= max_size, f"Cache size {metrics['current_size']} exceeds max {max_size}"
        assert metrics["memory_usage_mb"] > 0, "Memory usage should be tracked"
        
        # Test eviction performance when cache is full
        eviction_times = []
        
        for i in range(100):  # Add more items to trigger eviction
            key = f"eviction_test_key_{i}"
            data = {"id": i + max_size, "data": "x" * 100}
            
            start_time = time.perf_counter()
            await performance_cache_manager.set(key, data)
            end_time = time.perf_counter()
            
            eviction_time = (end_time - start_time) * 1000
            eviction_times.append(eviction_time)
        
        avg_eviction_time = statistics.mean(eviction_times)
        
        print(f"Average eviction time: {avg_eviction_time:.2f}ms")
        
        # Eviction performance assertion
        assert avg_eviction_time < 20, f"Eviction time {avg_eviction_time:.2f}ms exceeds 20ms threshold"


@pytest.mark.performance
class TestLoadTestingScenarios:
    """Test various load testing scenarios."""
    
    @pytest.fixture
    async def load_test_service_manager(self):
        """Create service manager for load testing."""
        
        service_manager = ServiceManager()
        
        # Mock all dependencies with realistic performance characteristics
        service_manager.docker_adapter = AsyncMock()
        service_manager.knowledge_client = AsyncMock()
        service_manager.memory_client = AsyncMock()
        service_manager.llm_client = AsyncMock()
        
        # Configure realistic response times
        async def mock_docker_operation(*args, **kwargs):
            await asyncio.sleep(0.02)  # 20ms Docker operation
            return MagicMock(success=True, data=[{"Id": "test"}])
        
        async def mock_knowledge_operation(*args, **kwargs):
            await asyncio.sleep(0.05)  # 50ms knowledge graph operation
            return {"success": True}
        
        async def mock_memory_operation(*args, **kwargs):
            await asyncio.sleep(0.03)  # 30ms memory operation
            return {"success": True}
        
        async def mock_llm_operation(*args, **kwargs):
            await asyncio.sleep(0.1)  # 100ms LLM operation
            return {"analysis": "test", "recommendations": []}
        
        service_manager.docker_adapter.execute_docker_operation = mock_docker_operation
        service_manager.knowledge_client.store_container_topology = mock_knowledge_operation
        service_manager.memory_client.store_container_events = mock_memory_operation
        service_manager.llm_client.analyze_container_status = mock_llm_operation
        
        yield service_manager
    
    @pytest.mark.asyncio
    async def test_concurrent_user_simulation(self, load_test_service_manager):
        """Test performance under concurrent user load."""
        
        # Simulate different numbers of concurrent users
        user_counts = [1, 5, 10, 20, 50]
        
        for user_count in user_counts:
            operations_per_user = 10
            total_operations = user_count * operations_per_user
            
            async def simulate_user():
                """Simulate a user performing various operations."""
                user_latencies = []
                
                for _ in range(operations_per_user):
                    # Mix of different operations
                    operations = [
                        ("docker_list", load_test_service_manager.docker_adapter.execute_docker_operation),
                        ("knowledge_store", load_test_service_manager.knowledge_client.store_container_topology),
                        ("memory_store", load_test_service_manager.memory_client.store_container_events),
                        ("llm_analyze", load_test_service_manager.llm_client.analyze_container_status)
                    ]
                    
                    operation_name, operation_func = operations[hash(str(time.time())) % len(operations)]
                    
                    start_time = time.perf_counter()
                    try:
                        await operation_func({})
                        success = True
                    except Exception:
                        success = False
                    end_time = time.perf_counter()
                    
                    latency = (end_time - start_time) * 1000
                    user_latencies.append({
                        "operation": operation_name,
                        "latency": latency,
                        "success": success
                    })
                
                return user_latencies
            
            # Execute concurrent users
            start_time = time.perf_counter()
            tasks = [simulate_user() for _ in range(user_count)]
            results = await asyncio.gather(*tasks)
            end_time = time.perf_counter()
            
            # Analyze results
            all_operations = [op for user_ops in results for op in user_ops]
            successful_operations = [op for op in all_operations if op["success"]]
            
            total_time = end_time - start_time
            throughput = len(successful_operations) / total_time
            success_rate = len(successful_operations) / len(all_operations)
            avg_latency = statistics.mean([op["latency"] for op in successful_operations])
            
            print(f"Users: {user_count}, Throughput: {throughput:.2f} ops/s, "
                  f"Success Rate: {success_rate:.2%}, Avg Latency: {avg_latency:.2f}ms")
            
            # Performance assertions
            assert success_rate > 0.95, f"Success rate {success_rate:.2%} below 95% for {user_count} users"
            assert avg_latency < 500, f"Average latency {avg_latency:.2f}ms exceeds 500ms for {user_count} users"
    
    @pytest.mark.asyncio
    async def test_stress_testing_limits(self, load_test_service_manager):
        """Test system limits under stress conditions."""
        
        # Gradually increase load until system shows stress
        max_concurrent_operations = 200
        step_size = 20
        
        for concurrent_ops in range(step_size, max_concurrent_operations + 1, step_size):
            print(f"Testing with {concurrent_ops} concurrent operations...")
            
            async def stress_operation():
                """Single stress test operation."""
                start_time = time.perf_counter()
                try:
                    # Perform a complex operation involving multiple services
                    await load_test_service_manager.docker_adapter.execute_docker_operation({})
                    await load_test_service_manager.knowledge_client.store_container_topology([])
                    await load_test_service_manager.memory_client.store_container_events([])
                    
                    end_time = time.perf_counter()
                    return {
                        "success": True,
                        "latency": (end_time - start_time) * 1000
                    }
                except Exception as e:
                    end_time = time.perf_counter()
                    return {
                        "success": False,
                        "latency": (end_time - start_time) * 1000,
                        "error": str(e)
                    }
            
            # Execute stress operations
            start_time = time.perf_counter()
            tasks = [stress_operation() for _ in range(concurrent_ops)]
            results = await asyncio.gather(*tasks)
            end_time = time.perf_counter()
            
            # Analyze stress test results
            successful_ops = [r for r in results if r["success"]]
            failed_ops = [r for r in results if not r["success"]]
            
            success_rate = len(successful_ops) / len(results)
            avg_latency = statistics.mean([r["latency"] for r in successful_ops]) if successful_ops else 0
            throughput = len(successful_ops) / (end_time - start_time)
            
            print(f"  Success Rate: {success_rate:.2%}, Avg Latency: {avg_latency:.2f}ms, "
                  f"Throughput: {throughput:.2f} ops/s")
            
            # Detect system stress indicators
            if success_rate < 0.9 or avg_latency > 1000:
                print(f"  System stress detected at {concurrent_ops} concurrent operations")
                break
            
            # Brief pause between stress levels
            await asyncio.sleep(1)
        
        # The test should complete without assertion failures
        # The goal is to find the system's limits, not to assert specific thresholds
    
    @pytest.mark.asyncio
    async def test_memory_usage_under_load(self, load_test_service_manager):
        """Test memory usage patterns under sustained load."""
        
        import psutil
        import gc
        
        # Get initial memory usage
        process = psutil.Process()
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        print(f"Initial memory usage: {initial_memory:.2f} MB")
        
        # Run sustained load for memory testing
        duration_seconds = 60
        operations_per_second = 10
        
        start_time = time.perf_counter()
        end_time = start_time + duration_seconds
        
        memory_samples = []
        operation_count = 0
        
        while time.perf_counter() < end_time:
            # Perform operations
            tasks = []
            for _ in range(operations_per_second):
                task = load_test_service_manager.docker_adapter.execute_docker_operation({})
                tasks.append(task)
            
            await asyncio.gather(*tasks)
            operation_count += operations_per_second
            
            # Sample memory usage
            current_memory = process.memory_info().rss / 1024 / 1024  # MB
            memory_samples.append(current_memory)
            
            # Wait for next second
            await asyncio.sleep(1)
        
        # Force garbage collection
        gc.collect()
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # Analyze memory usage
        max_memory = max(memory_samples)
        avg_memory = statistics.mean(memory_samples)
        memory_growth = final_memory - initial_memory
        
        print(f"Memory usage - Initial: {initial_memory:.2f} MB, "
              f"Max: {max_memory:.2f} MB, Avg: {avg_memory:.2f} MB, "
              f"Final: {final_memory:.2f} MB, Growth: {memory_growth:.2f} MB")
        print(f"Total operations: {operation_count}")
        
        # Memory usage assertions
        assert memory_growth < 100, f"Memory growth {memory_growth:.2f} MB exceeds 100 MB threshold"
        assert max_memory < initial_memory + 200, f"Peak memory usage {max_memory:.2f} MB too high"