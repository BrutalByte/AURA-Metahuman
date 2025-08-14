"""
Performance tests for dependency manager enhancements.

Tests the performance and scalability of the enhanced dependency management
system under various load conditions and large-scale scenarios.
"""

import pytest
import asyncio
import time
import statistics
from unittest.mock import Mock, AsyncMock
import tempfile
import shutil
from datetime import datetime, timedelta

from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.dependency_visualizer import DependencyVisualizer
from core.dependency_config_manager import DependencyConfigManager
from core.predictive_analysis_engine import PredictiveAnalysisEngine
from core.simulation_engine import SimulationEngine
from core.adaptive_learning_module import AdaptiveLearningModule
from core.service_registry import ServiceRegistry, ServiceConfig
from core.dependency_manager import DependencyTypeEnum
from core.interfaces import ServiceStatusEnum


class TestDependencyEnhancementsPerformance:
    """Performance test cases for dependency manager enhancements."""
    
    @pytest.fixture
    def temp_config_dir(self):
        """Create a temporary config directory."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    async def create_large_service_registry(self, num_services: int = 100):
        """Create a service registry with many services for performance testing."""
        registry = ServiceRegistry()
        await registry.initialize()
        
        # Create services with realistic dependency patterns
        for i in range(num_services):
            # Create different types of services
            if i < 10:
                # Core services (few dependencies)
                service_type = "core"
                dependencies = []
                critical = True
                criticality = 0.9
            elif i < 30:
                # Infrastructure services (depend on core)
                service_type = "infrastructure"
                dependencies = [f"service_{j}" for j in range(min(3, i))]
                critical = True
                criticality = 0.7
            elif i < 60:
                # Application services (depend on infrastructure)
                service_type = "application"
                dependencies = [f"service_{j}" for j in range(10, min(25, i))]
                critical = False
                criticality = 0.5
            else:
                # Feature services (depend on applications)
                service_type = "feature"
                dependencies = [f"service_{j}" for j in range(30, min(50, i))]
                critical = False
                criticality = 0.3
            
            service_config = ServiceConfig(
                name=f"service_{i}",
                address=f"service_{i}",
                port=8000 + i,
                critical=critical,
                dependencies=dependencies,
                metadata={
                    "type": service_type,
                    "criticality": criticality,
                    "index": i
                }
            )
            
            await registry.register_service(service_config)
        
        return registry
    
    @pytest.mark.asyncio
    async def test_large_scale_dependency_graph_performance(self, temp_config_dir):
        """Test performance with large dependency graphs."""
        # Test with different scales
        scales = [50, 100, 200]
        results = {}
        
        for scale in scales:
            print(f"\nTesting with {scale} services...")
            
            # Create large service registry
            registry = await self.create_large_service_registry(scale)
            
            # Initialize enhanced dependency manager
            enhanced_dep_manager = EnhancedDependencyManager(registry)
            enhanced_dep_manager.config_path = f"{temp_config_dir}/deps_{scale}.json"
            
            # Measure initialization time
            start_time = time.time()
            await enhanced_dep_manager.initialize()
            init_time = time.time() - start_time
            
            # Initialize visualizer
            visualizer = DependencyVisualizer(enhanced_dep_manager)
            
            # Measure graph generation time
            start_time = time.time()
            graph = await visualizer.generate_graph_data()
            graph_time = time.time() - start_time
            
            # Measure Mermaid generation time
            start_time = time.time()
            mermaid = await visualizer.generate_mermaid_diagram()
            mermaid_time = time.time() - start_time
            
            # Measure D3 JSON generation time
            start_time = time.time()
            d3_data = await visualizer.generate_d3_json()
            d3_time = time.time() - start_time
            
            # Measure statistics generation time
            start_time = time.time()
            stats = await visualizer.generate_dependency_stats()
            stats_time = time.time() - start_time
            
            results[scale] = {
                "init_time": init_time,
                "graph_time": graph_time,
                "mermaid_time": mermaid_time,
                "d3_time": d3_time,
                "stats_time": stats_time,
                "total_services": len(graph.nodes),
                "total_dependencies": len(graph.edges)
            }
            
            # Verify correctness (account for existing services in registry)
            assert len(graph.nodes) >= scale
            assert len(graph.edges) > 0
            assert "graph TD" in mermaid
            assert len(d3_data["nodes"]) >= scale
            assert stats["total_services"] >= scale
            
            print(f"  Initialization: {init_time:.3f}s")
            print(f"  Graph generation: {graph_time:.3f}s")
            print(f"  Mermaid generation: {mermaid_time:.3f}s")
            print(f"  D3 JSON generation: {d3_time:.3f}s")
            print(f"  Statistics generation: {stats_time:.3f}s")
        
        # Verify performance scales reasonably
        for i in range(1, len(scales)):
            prev_scale = scales[i-1]
            curr_scale = scales[i]
            
            # Performance should not degrade exponentially
            scale_factor = curr_scale / prev_scale
            
            # Avoid division by zero for very fast operations
            prev_time = max(results[prev_scale]["graph_time"], 0.001)  # Minimum 1ms
            curr_time = results[curr_scale]["graph_time"]
            time_factor = curr_time / prev_time
            
            # Time should not increase more than 3x for 2x scale increase
            assert time_factor < (scale_factor * 1.5), f"Performance degraded too much: {time_factor}x for {scale_factor}x scale"
    
    @pytest.mark.asyncio
    async def test_simulation_performance(self, temp_config_dir):
        """Test simulation performance with large dependency graphs."""
        # Create medium-scale registry for simulation testing
        registry = await self.create_large_service_registry(50)
        
        enhanced_dep_manager = EnhancedDependencyManager(registry)
        enhanced_dep_manager.config_path = f"{temp_config_dir}/sim_deps.json"
        await enhanced_dep_manager.initialize()
        
        simulation_engine = SimulationEngine(enhanced_dep_manager)
        await simulation_engine.initialize()
        
        # Test simulation performance with different failure scales
        failure_scales = [1, 5, 10, 15]
        simulation_times = []
        
        for scale in failure_scales:
            failed_services = [f"service_{i}" for i in range(scale)]
            
            # Measure simulation time
            start_time = time.time()
            
            model = await simulation_engine.create_simulation_model()
            result = await simulation_engine.simulate_service_failure(
                simulation_model=model,
                failed_services=failed_services,
                scenario_name=f"perf_test_{scale}"
            )
            
            simulation_time = time.time() - start_time
            simulation_times.append(simulation_time)
            
            print(f"Simulation with {scale} failed services: {simulation_time:.3f}s")
            print(f"  Affected services: {len(result.affected_services)}")
            print(f"  Cascade depth: {len(result.cascade_path)}")
            
            # Verify results are reasonable
            assert len(result.failed_services) == scale
            assert len(result.cascade_path) > 0
            assert result.recovery_plan["estimated_total_time"] > 0
        
        # Performance should scale reasonably
        assert max(simulation_times) < 5.0, "Simulation taking too long"
        
        # Test report generation performance
        start_time = time.time()
        report = await simulation_engine.generate_simulation_report(result)
        report_time = time.time() - start_time
        
        print(f"Report generation: {report_time:.3f}s")
        assert report_time < 1.0, "Report generation taking too long"
    
    @pytest.mark.asyncio
    async def test_prediction_performance(self, temp_config_dir):
        """Test prediction engine performance with large datasets."""
        registry = await self.create_large_service_registry(30)
        
        enhanced_dep_manager = EnhancedDependencyManager(registry)
        enhanced_dep_manager.config_path = f"{temp_config_dir}/pred_deps.json"
        await enhanced_dep_manager.initialize()
        
        # Create mock metrics collector
        from unittest.mock import Mock, AsyncMock
        mock_metrics_collector = Mock()
        mock_metrics_collector.get_service_metrics = AsyncMock(return_value={
            "cpu_usage": 50.0,
            "memory_usage": 60.0,
            "response_time": 0.1,
            "error_rate": 0.01
        })
        
        prediction_engine = PredictiveAnalysisEngine(enhanced_dep_manager, mock_metrics_collector)
        prediction_engine.prediction_confidence_threshold = 0.5
        prediction_engine.min_data_points = 3
        await prediction_engine.initialize()
        
        # Generate large amount of health data
        services = list(range(30))
        data_points_per_service = 50
        
        print(f"Generating {len(services) * data_points_per_service} health data points...")
        
        start_time = time.time()
        
        for service_idx in services:
            service_name = f"service_{service_idx}"
            
            for i in range(data_points_per_service):
                # Simulate varying health conditions
                cpu_usage = 50 + (i % 40)  # 50-90%
                memory_usage = 60 + (i % 30)  # 60-90%
                response_time = 0.1 + (i % 20) * 0.01  # 0.1-0.3s
                error_rate = 0.01 + (i % 10) * 0.005  # 0.01-0.055
                
                status = ServiceStatusEnum.HEALTHY
                if cpu_usage > 80 or memory_usage > 85:
                    status = ServiceStatusEnum.DEGRADED
                
                await prediction_engine.record_service_health(
                    service_name=service_name,
                    status=status,
                    metrics={
                        "cpu_usage": cpu_usage,
                        "memory_usage": memory_usage,
                        "response_time": response_time,
                        "error_rate": error_rate
                    }
                )
        
        data_generation_time = time.time() - start_time
        print(f"Health data generation: {data_generation_time:.3f}s")
        
        # Test prediction analysis performance
        start_time = time.time()
        predictions = await prediction_engine.analyze_all_services()
        analysis_time = time.time() - start_time
        
        print(f"Prediction analysis: {analysis_time:.3f}s")
        print(f"Generated predictions: {len(predictions)}")
        
        # Test risk assessment performance
        start_time = time.time()
        risk_assessment = await prediction_engine.generate_risk_assessment()
        risk_time = time.time() - start_time
        
        print(f"Risk assessment: {risk_time:.3f}s")
        
        # Performance assertions
        assert analysis_time < 2.0, "Prediction analysis taking too long"
        assert risk_time < 1.0, "Risk assessment taking too long"
        
        # Verify results
        assert len(predictions) > 0
        assert "overall_risk" in risk_assessment
        assert "service_risk_scores" in risk_assessment
    
    @pytest.mark.asyncio
    async def test_adaptive_learning_performance(self, temp_config_dir):
        """Test adaptive learning performance with large interaction datasets."""
        registry = await self.create_large_service_registry(25)
        
        enhanced_dep_manager = EnhancedDependencyManager(registry)
        enhanced_dep_manager.config_path = f"{temp_config_dir}/learn_deps.json"
        await enhanced_dep_manager.initialize()
        
        learning_module = AdaptiveLearningModule(enhanced_dep_manager)
        learning_module.suggestion_confidence_threshold = 0.6
        learning_module.min_interaction_count = 5
        await learning_module.initialize()
        
        # Generate large number of service interactions
        num_interactions = 1000
        service_pairs = [
            (f"service_{i}", f"service_{j}")
            for i in range(15, 25)  # Source services
            for j in range(5, 15)   # Target services
            if i != j
        ]
        
        print(f"Generating {num_interactions} service interactions...")
        
        start_time = time.time()
        
        for i in range(num_interactions):
            source, target = service_pairs[i % len(service_pairs)]
            success = (i % 10) != 0  # 90% success rate
            response_time = 0.05 + (i % 20) * 0.001  # Varying response times
            
            await learning_module.record_service_interaction(
                source_service=source,
                target_service=target,
                success=success,
                response_time=response_time
            )
        
        interaction_time = time.time() - start_time
        print(f"Interaction recording: {interaction_time:.3f}s")
        
        # Test pattern analysis performance
        start_time = time.time()
        patterns = await learning_module.analyze_interaction_patterns()
        pattern_time = time.time() - start_time
        
        print(f"Pattern analysis: {pattern_time:.3f}s")
        print(f"Patterns found: {len(patterns)}")
        
        # Test suggestion generation performance
        start_time = time.time()
        suggestions = await learning_module.generate_dependency_suggestions()
        suggestion_time = time.time() - start_time
        
        print(f"Suggestion generation: {suggestion_time:.3f}s")
        print(f"Suggestions generated: {len(suggestions)}")
        
        # Performance assertions
        assert interaction_time < 5.0, "Interaction recording taking too long"
        assert pattern_time < 2.0, "Pattern analysis taking too long"
        assert suggestion_time < 3.0, "Suggestion generation taking too long"
        
        # Verify results
        assert len(patterns) > 0
        assert len(suggestions) > 0
    
    @pytest.mark.asyncio
    async def test_configuration_management_performance(self, temp_config_dir):
        """Test configuration management performance with many changes."""
        registry = await self.create_large_service_registry(40)
        
        enhanced_dep_manager = EnhancedDependencyManager(registry)
        enhanced_dep_manager.config_path = f"{temp_config_dir}/config_deps.json"
        await enhanced_dep_manager.initialize()
        
        config_manager = DependencyConfigManager(enhanced_dep_manager)
        config_manager.config_dir = temp_config_dir
        config_manager.config_file = f"{temp_config_dir}/config_test.json"
        config_manager.backup_dir = f"{temp_config_dir}/backups"
        await config_manager.initialize()
        
        # Test bulk configuration changes
        num_changes = 100
        changes = []
        
        # Generate configuration changes
        for i in range(num_changes):
            dependent = f"service_{20 + (i % 15)}"  # Services 20-34
            dependency = f"service_{i % 20}"        # Services 0-19
            dep_type = [DependencyTypeEnum.HARD, DependencyTypeEnum.SOFT, DependencyTypeEnum.OPTIONAL][i % 3]
            criticality = 0.3 + (i % 7) * 0.1  # 0.3-0.9
            
            changes.append((dependent, dependency, dep_type, criticality))
        
        print(f"Performing {num_changes} configuration changes...")
        
        # Test add performance
        start_time = time.time()
        
        for dependent, dependency, dep_type, criticality in changes:
            result = await config_manager.add_dependency(
                dependent=dependent,
                dependency=dependency,
                dep_type=dep_type,
                criticality=criticality
            )
            # Some may fail due to validation, that's expected
        
        add_time = time.time() - start_time
        print(f"Configuration additions: {add_time:.3f}s")
        
        # Test update performance
        start_time = time.time()
        
        update_count = 0
        for dependent, dependency, dep_type, criticality in changes[:50]:  # Update first 50
            new_criticality = min(criticality + 0.1, 1.0)
            result = await config_manager.update_criticality(
                dependent=dependent,
                dependency=dependency,
                criticality=new_criticality
            )
            if result:
                update_count += 1
        
        update_time = time.time() - start_time
        print(f"Configuration updates ({update_count}): {update_time:.3f}s")
        
        # Test configuration summary performance
        start_time = time.time()
        summary = await config_manager.get_configuration_summary()
        summary_time = time.time() - start_time
        
        print(f"Configuration summary: {summary_time:.3f}s")
        
        # Performance assertions
        assert add_time < 10.0, "Configuration additions taking too long"
        assert update_time < 5.0, "Configuration updates taking too long"
        assert summary_time < 1.0, "Configuration summary taking too long"
        
        # Verify results
        assert summary["total_relations"] > 0
        assert "dependency_types" in summary
    
    @pytest.mark.asyncio
    async def test_concurrent_operations_performance(self, temp_config_dir):
        """Test performance under concurrent operations."""
        registry = await self.create_large_service_registry(30)
        
        enhanced_dep_manager = EnhancedDependencyManager(registry)
        enhanced_dep_manager.config_path = f"{temp_config_dir}/concurrent_deps.json"
        await enhanced_dep_manager.initialize()
        
        # Initialize all components
        visualizer = DependencyVisualizer(enhanced_dep_manager)
        
        config_manager = DependencyConfigManager(enhanced_dep_manager)
        config_manager.config_dir = temp_config_dir
        config_manager.config_file = f"{temp_config_dir}/concurrent_config.json"
        config_manager.backup_dir = f"{temp_config_dir}/backups"
        await config_manager.initialize()
        
        # Create mock metrics collector
        from unittest.mock import Mock, AsyncMock
        mock_metrics_collector = Mock()
        mock_metrics_collector.get_service_metrics = AsyncMock(return_value={
            "cpu_usage": 50.0,
            "memory_usage": 60.0,
            "response_time": 0.1,
            "error_rate": 0.01
        })
        
        prediction_engine = PredictiveAnalysisEngine(enhanced_dep_manager, mock_metrics_collector)
        prediction_engine.prediction_confidence_threshold = 0.5
        prediction_engine.min_data_points = 3
        await prediction_engine.initialize()
        
        simulation_engine = SimulationEngine(enhanced_dep_manager)
        await simulation_engine.initialize()
        
        print("Testing concurrent operations...")
        
        async def visualization_task():
            """Concurrent visualization operations."""
            tasks = []
            for i in range(5):
                tasks.extend([
                    visualizer.generate_graph_data(),
                    visualizer.generate_mermaid_diagram(),
                    visualizer.generate_d3_json(),
                    visualizer.generate_dependency_stats()
                ])
            return await asyncio.gather(*tasks)
        
        async def prediction_task():
            """Concurrent prediction operations."""
            # Add some health data
            for i in range(20):
                await prediction_engine.record_service_health(
                    service_name=f"service_{i}",
                    status=ServiceStatusEnum.HEALTHY,
                    metrics={"cpu_usage": 50 + i, "memory_usage": 60 + i}
                )
            
            tasks = []
            for i in range(3):
                tasks.extend([
                    prediction_engine.analyze_all_services(),
                    prediction_engine.generate_risk_assessment()
                ])
            return await asyncio.gather(*tasks)
        
        async def simulation_task():
            """Concurrent simulation operations."""
            tasks = []
            for i in range(3):
                model = await simulation_engine.create_simulation_model()
                tasks.append(
                    simulation_engine.simulate_service_failure(
                        simulation_model=model,
                        failed_services=[f"service_{i}"],
                        scenario_name=f"concurrent_test_{i}"
                    )
                )
            return await asyncio.gather(*tasks)
        
        # Run all tasks concurrently
        start_time = time.time()
        
        results = await asyncio.gather(
            visualization_task(),
            prediction_task(),
            simulation_task(),
            return_exceptions=True
        )
        
        concurrent_time = time.time() - start_time
        print(f"Concurrent operations completed in: {concurrent_time:.3f}s")
        
        # Verify no exceptions occurred
        for result in results:
            if isinstance(result, Exception):
                pytest.fail(f"Concurrent operation failed: {result}")
        
        # Performance assertion
        assert concurrent_time < 15.0, "Concurrent operations taking too long"
        
        print("All concurrent operations completed successfully")
    
    @pytest.mark.asyncio
    async def test_memory_usage_performance(self, temp_config_dir):
        """Test memory usage with large datasets."""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        print(f"Initial memory usage: {initial_memory:.1f} MB")
        
        # Create large registry
        registry = await self.create_large_service_registry(100)
        
        enhanced_dep_manager = EnhancedDependencyManager(registry)
        enhanced_dep_manager.config_path = f"{temp_config_dir}/memory_deps.json"
        await enhanced_dep_manager.initialize()
        
        memory_after_init = process.memory_info().rss / 1024 / 1024  # MB
        print(f"Memory after initialization: {memory_after_init:.1f} MB")
        
        # Initialize all components
        visualizer = DependencyVisualizer(enhanced_dep_manager)
        
        # Create mock metrics collector
        from unittest.mock import Mock, AsyncMock
        mock_metrics_collector = Mock()
        mock_metrics_collector.get_service_metrics = AsyncMock(return_value={
            "cpu_usage": 50.0,
            "memory_usage": 60.0,
            "response_time": 0.1,
            "error_rate": 0.01
        })
        
        prediction_engine = PredictiveAnalysisEngine(enhanced_dep_manager, mock_metrics_collector)
        await prediction_engine.initialize()
        simulation_engine = SimulationEngine(enhanced_dep_manager)
        await simulation_engine.initialize()
        learning_module = AdaptiveLearningModule(enhanced_dep_manager)
        await learning_module.initialize()
        
        memory_after_components = process.memory_info().rss / 1024 / 1024  # MB
        print(f"Memory after all components: {memory_after_components:.1f} MB")
        
        # Perform memory-intensive operations
        for i in range(10):
            # Generate visualizations
            await visualizer.generate_graph_data()
            await visualizer.generate_mermaid_diagram()
            
            # Add health data
            for j in range(20):
                await prediction_engine.record_service_health(
                    service_name=f"service_{j}",
                    status=ServiceStatusEnum.HEALTHY,
                    metrics={"cpu_usage": 50 + j, "memory_usage": 60 + j}
                )
            
            # Run simulations
            model = await simulation_engine.create_simulation_model()
            await simulation_engine.simulate_service_failure(
                simulation_model=model,
                failed_services=[f"service_{i}"],
                scenario_name=f"memory_test_{i}"
            )
            
            # Record interactions
            for k in range(50):
                await learning_module.record_service_interaction(
                    source_service=f"service_{k % 10}",
                    target_service=f"service_{(k + 5) % 10}",
                    success=True,
                    response_time=0.05
                )
        
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        print(f"Final memory usage: {final_memory:.1f} MB")
        
        memory_increase = final_memory - initial_memory
        print(f"Total memory increase: {memory_increase:.1f} MB")
        
        # Memory usage should be reasonable (less than 500MB increase)
        assert memory_increase < 500, f"Memory usage too high: {memory_increase:.1f} MB"
        
        print("Memory usage test completed successfully")
    
    @pytest.mark.asyncio
    async def test_visualization_performance_benchmarks(self, temp_config_dir):
        """Test visualization performance with detailed benchmarks."""
        registry = await self.create_large_service_registry(100)
        
        enhanced_dep_manager = EnhancedDependencyManager(registry)
        enhanced_dep_manager.config_path = f"{temp_config_dir}/viz_bench_deps.json"
        await enhanced_dep_manager.initialize()
        
        visualizer = DependencyVisualizer(enhanced_dep_manager)
        
        # Benchmark different visualization operations
        benchmarks = {}
        
        print("Running visualization performance benchmarks...")
        
        # Test graph data generation multiple times for consistency
        times = []
        for i in range(5):
            start_time = time.time()
            graph = await visualizer.generate_graph_data()
            times.append(time.time() - start_time)
        
        benchmarks["graph_generation"] = {
            "avg_time": statistics.mean(times),
            "min_time": min(times),
            "max_time": max(times),
            "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
            "nodes_count": len(graph.nodes),
            "edges_count": len(graph.edges)
        }
        
        # Test Mermaid generation performance
        times = []
        for i in range(5):
            start_time = time.time()
            mermaid = await visualizer.generate_mermaid_diagram()
            times.append(time.time() - start_time)
        
        benchmarks["mermaid_generation"] = {
            "avg_time": statistics.mean(times),
            "min_time": min(times),
            "max_time": max(times),
            "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
            "output_size": len(mermaid)
        }
        
        # Test D3 JSON generation performance
        times = []
        for i in range(5):
            start_time = time.time()
            d3_data = await visualizer.generate_d3_json()
            times.append(time.time() - start_time)
        
        benchmarks["d3_generation"] = {
            "avg_time": statistics.mean(times),
            "min_time": min(times),
            "max_time": max(times),
            "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
            "output_size": len(str(d3_data))
        }
        
        # Test statistics generation performance
        times = []
        for i in range(5):
            start_time = time.time()
            stats = await visualizer.generate_dependency_stats()
            times.append(time.time() - start_time)
        
        benchmarks["stats_generation"] = {
            "avg_time": statistics.mean(times),
            "min_time": min(times),
            "max_time": max(times),
            "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
            "stats_count": len(stats)
        }
        
        # Print benchmark results
        print("\nVisualization Performance Benchmarks:")
        for operation, metrics in benchmarks.items():
            print(f"\n{operation.replace('_', ' ').title()}:")
            print(f"  Average time: {metrics['avg_time']:.4f}s")
            print(f"  Min time: {metrics['min_time']:.4f}s")
            print(f"  Max time: {metrics['max_time']:.4f}s")
            print(f"  Std deviation: {metrics['std_dev']:.4f}s")
            if 'nodes_count' in metrics:
                print(f"  Nodes processed: {metrics['nodes_count']}")
                print(f"  Edges processed: {metrics['edges_count']}")
            if 'output_size' in metrics:
                print(f"  Output size: {metrics['output_size']} chars")
        
        # Performance assertions
        assert benchmarks["graph_generation"]["avg_time"] < 1.0, "Graph generation too slow"
        assert benchmarks["mermaid_generation"]["avg_time"] < 2.0, "Mermaid generation too slow"
        assert benchmarks["d3_generation"]["avg_time"] < 1.5, "D3 generation too slow"
        assert benchmarks["stats_generation"]["avg_time"] < 0.5, "Stats generation too slow"
        
        # Consistency check - standard deviation should be reasonable (allow for some variance)
        for operation, metrics in benchmarks.items():
            # Allow higher variance for very fast operations (< 0.01s)
            if metrics["avg_time"] < 0.01:
                max_std_dev = max(metrics["avg_time"] * 2.0, 0.01)  # Allow up to 2x or 10ms
            else:
                max_std_dev = metrics["avg_time"] * 0.5
            assert metrics["std_dev"] < max_std_dev, f"{operation} performance too inconsistent: {metrics['std_dev']:.4f}s std dev for {metrics['avg_time']:.4f}s avg"
    
    @pytest.mark.asyncio
    async def test_simulation_performance_benchmarks(self, temp_config_dir):
        """Test simulation performance with detailed benchmarks."""
        registry = await self.create_large_service_registry(75)
        
        enhanced_dep_manager = EnhancedDependencyManager(registry)
        enhanced_dep_manager.config_path = f"{temp_config_dir}/sim_bench_deps.json"
        await enhanced_dep_manager.initialize()
        
        simulation_engine = SimulationEngine(enhanced_dep_manager)
        await simulation_engine.initialize()
        
        benchmarks = {}
        
        print("Running simulation performance benchmarks...")
        
        # Test model creation performance
        times = []
        for i in range(5):
            start_time = time.time()
            model = await simulation_engine.create_simulation_model()
            times.append(time.time() - start_time)
        
        benchmarks["model_creation"] = {
            "avg_time": statistics.mean(times),
            "min_time": min(times),
            "max_time": max(times),
            "std_dev": statistics.stdev(times) if len(times) > 1 else 0
        }
        
        # Test single service failure simulation
        model = await simulation_engine.create_simulation_model()
        times = []
        for i in range(5):
            start_time = time.time()
            result = await simulation_engine.simulate_service_failure(
                simulation_model=model,
                failed_services=[f"service_{i}"],
                scenario_name=f"benchmark_single_{i}"
            )
            times.append(time.time() - start_time)
        
        benchmarks["single_failure_simulation"] = {
            "avg_time": statistics.mean(times),
            "min_time": min(times),
            "max_time": max(times),
            "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
            "avg_affected_services": statistics.mean([len(r.affected_services) for r in [result]])
        }
        
        # Test multiple service failure simulation
        times = []
        affected_counts = []
        for i in range(3):
            failed_services = [f"service_{j}" for j in range(i*2, (i*2)+3)]
            start_time = time.time()
            result = await simulation_engine.simulate_service_failure(
                simulation_model=model,
                failed_services=failed_services,
                scenario_name=f"benchmark_multi_{i}"
            )
            times.append(time.time() - start_time)
            affected_counts.append(len(result.affected_services))
        
        benchmarks["multi_failure_simulation"] = {
            "avg_time": statistics.mean(times),
            "min_time": min(times),
            "max_time": max(times),
            "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
            "avg_affected_services": statistics.mean(affected_counts)
        }
        
        # Test report generation performance
        times = []
        for i in range(5):
            start_time = time.time()
            report = await simulation_engine.generate_simulation_report(result)
            times.append(time.time() - start_time)
        
        benchmarks["report_generation"] = {
            "avg_time": statistics.mean(times),
            "min_time": min(times),
            "max_time": max(times),
            "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
            "report_size": len(str(report))
        }
        
        # Print benchmark results
        print("\nSimulation Performance Benchmarks:")
        for operation, metrics in benchmarks.items():
            print(f"\n{operation.replace('_', ' ').title()}:")
            print(f"  Average time: {metrics['avg_time']:.4f}s")
            print(f"  Min time: {metrics['min_time']:.4f}s")
            print(f"  Max time: {metrics['max_time']:.4f}s")
            print(f"  Std deviation: {metrics['std_dev']:.4f}s")
            if 'avg_affected_services' in metrics:
                print(f"  Avg affected services: {metrics['avg_affected_services']:.1f}")
            if 'report_size' in metrics:
                print(f"  Report size: {metrics['report_size']} chars")
        
        # Performance assertions
        assert benchmarks["model_creation"]["avg_time"] < 0.5, "Model creation too slow"
        assert benchmarks["single_failure_simulation"]["avg_time"] < 2.0, "Single failure simulation too slow"
        assert benchmarks["multi_failure_simulation"]["avg_time"] < 5.0, "Multi failure simulation too slow"
        assert benchmarks["report_generation"]["avg_time"] < 0.5, "Report generation too slow"
    
    @pytest.mark.asyncio
    async def test_algorithm_optimization_benchmarks(self, temp_config_dir):
        """Test critical algorithm performance and optimization opportunities."""
        registry = await self.create_large_service_registry(150)
        
        enhanced_dep_manager = EnhancedDependencyManager(registry)
        enhanced_dep_manager.config_path = f"{temp_config_dir}/algo_bench_deps.json"
        await enhanced_dep_manager.initialize()
        
        print("Running algorithm optimization benchmarks...")
        
        # Test dependency health status performance
        times = []
        for i in range(10):
            service_name = f"service_{i + 50}"  # Test with mid-range services
            start_time = time.time()
            health_status = await enhanced_dep_manager.get_dependency_health_status(service_name)
            times.append(time.time() - start_time)
        
        dep_health_time = statistics.mean(times)
        print(f"Dependency health check avg time: {dep_health_time:.4f}s")
        
        # Test failure impact analysis performance
        times = []
        for i in range(5):
            service_name = f"service_{i + 10}"  # Test with core services
            start_time = time.time()
            from core.interfaces import FailureContext, FailureTypeEnum
            failure_context = FailureContext(
                service_name=service_name,
                failure_type=FailureTypeEnum.TRANSIENT,
                failure_count=1,
                last_success=datetime.utcnow(),
                error_details="Performance test failure"
            )
            impact = await enhanced_dep_manager.analyze_failure_impact(service_name, failure_context)
            times.append(time.time() - start_time)
        
        impact_analysis_time = statistics.mean(times)
        print(f"Impact analysis avg time: {impact_analysis_time:.4f}s")
        
        # Test recovery plan generation performance
        times = []
        for i in range(5):
            failed_services = [f"service_{j}" for j in range(i*3, (i*3)+2)]
            start_time = time.time()
            plan = await enhanced_dep_manager.create_recovery_plan(failed_services)
            times.append(time.time() - start_time)
        
        recovery_plan_time = statistics.mean(times)
        print(f"Recovery plan generation avg time: {recovery_plan_time:.4f}s")
        
        # Test dependency statistics performance
        times = []
        for i in range(10):
            start_time = time.time()
            stats = await enhanced_dep_manager.get_dependency_statistics()
            times.append(time.time() - start_time)
        
        stats_time = statistics.mean(times)
        print(f"Dependency statistics avg time: {stats_time:.4f}s")
        
        # Performance assertions for critical algorithms
        assert dep_health_time < 0.1, f"Dependency health check too slow: {dep_health_time:.4f}s"
        assert impact_analysis_time < 1.0, f"Impact analysis too slow: {impact_analysis_time:.4f}s"
        assert recovery_plan_time < 2.0, f"Recovery plan generation too slow: {recovery_plan_time:.4f}s"
        assert stats_time < 0.1, f"Statistics generation too slow: {stats_time:.4f}s"
        
        print("Algorithm optimization benchmarks completed successfully")
    
    @pytest.mark.asyncio
    async def test_scalability_limits(self, temp_config_dir):
        """Test system behavior at scalability limits."""
        print("Testing scalability limits...")
        
        # Test with progressively larger datasets to find breaking points
        scales = [200, 500, 1000]
        results = {}
        
        for scale in scales:
            print(f"\nTesting scalability with {scale} services...")
            
            try:
                # Create large registry
                registry = await self.create_large_service_registry(scale)
                
                enhanced_dep_manager = EnhancedDependencyManager(registry)
                enhanced_dep_manager.config_path = f"{temp_config_dir}/scale_{scale}_deps.json"
                
                # Measure initialization time
                start_time = time.time()
                await enhanced_dep_manager.initialize()
                init_time = time.time() - start_time
                
                # Test basic operations
                visualizer = DependencyVisualizer(enhanced_dep_manager)
                
                start_time = time.time()
                graph = await visualizer.generate_graph_data()
                graph_time = time.time() - start_time
                
                # Test memory usage
                import psutil
                process = psutil.Process()
                memory_mb = process.memory_info().rss / 1024 / 1024
                
                results[scale] = {
                    "init_time": init_time,
                    "graph_time": graph_time,
                    "memory_mb": memory_mb,
                    "nodes": len(graph.nodes),
                    "edges": len(graph.edges),
                    "success": True
                }
                
                print(f"  Scale {scale}: Init {init_time:.2f}s, Graph {graph_time:.2f}s, Memory {memory_mb:.1f}MB")
                
                # Performance degradation check
                if scale > 200:
                    prev_scale = scale // 2 if scale == 1000 else 200
                    if prev_scale in results:
                        time_ratio = graph_time / results[prev_scale]["graph_time"]
                        scale_ratio = scale / prev_scale
                        
                        # Time should not increase more than linearly with scale
                        if time_ratio > scale_ratio * 2:
                            print(f"  WARNING: Performance degradation detected at scale {scale}")
                            print(f"  Time ratio: {time_ratio:.2f}, Scale ratio: {scale_ratio:.2f}")
                
            except Exception as e:
                print(f"  Scale {scale} failed: {str(e)}")
                results[scale] = {
                    "success": False,
                    "error": str(e)
                }
                # Don't fail the test, just record the limit
                break
        
        # Verify we can handle at least 200 services
        assert 200 in results and results[200]["success"], "Should handle at least 200 services"
        
        # Report scalability findings
        max_successful_scale = max(scale for scale, result in results.items() if result.get("success", False))
        print(f"\nMaximum successful scale: {max_successful_scale} services")
        
        return results


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])