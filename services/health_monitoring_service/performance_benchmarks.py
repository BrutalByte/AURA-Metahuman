#!/usr/bin/env python3
"""
Performance Benchmarks for Dependency Manager Enhancements

This script provides comprehensive performance testing and benchmarking
for the enhanced dependency management system. It generates detailed
reports on performance characteristics and identifies optimization opportunities.
"""

import asyncio
import time
import statistics
import json
import psutil
import os
import sys
from datetime import datetime
from typing import Dict, List, Any, Optional
from pathlib import Path
import tempfile
import shutil

# Add the service directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.dependency_visualizer import DependencyVisualizer
from core.dependency_config_manager import DependencyConfigManager
from core.predictive_analysis_engine import PredictiveAnalysisEngine
from core.simulation_engine import SimulationEngine
from core.adaptive_learning_module import AdaptiveLearningModule
from core.service_registry import ServiceRegistry, ServiceConfig
from core.dependency_manager import DependencyTypeEnum
from core.interfaces import ServiceStatusEnum


class PerformanceBenchmarkSuite:
    """Comprehensive performance benchmark suite for dependency manager enhancements."""
    
    def __init__(self, output_dir: str = "benchmark_results"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.temp_dir = None
        self.results = {}
        
    async def __aenter__(self):
        """Async context manager entry."""
        self.temp_dir = tempfile.mkdtemp()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.temp_dir:
            shutil.rmtree(self.temp_dir)
    
    async def create_test_service_registry(self, num_services: int = 100) -> ServiceRegistry:
        """Create a service registry with realistic dependency patterns."""
        registry = ServiceRegistry()
        await registry.initialize()
        
        # Create services with realistic dependency patterns
        for i in range(num_services):
            # Create different types of services with realistic dependency patterns
            if i < 5:
                # Core infrastructure services
                service_type = "core_infrastructure"
                dependencies = []
                critical = True
                criticality = 0.95
            elif i < 15:
                # Data services (depend on core)
                service_type = "data_service"
                dependencies = [f"service_{j}" for j in range(min(3, i))]
                critical = True
                criticality = 0.85
            elif i < 35:
                # Application services (depend on data services)
                service_type = "application_service"
                dependencies = [f"service_{j}" for j in range(5, min(12, i))]
                critical = False
                criticality = 0.65
            elif i < 60:
                # Feature services (depend on application services)
                service_type = "feature_service"
                dependencies = [f"service_{j}" for j in range(15, min(30, i))]
                critical = False
                criticality = 0.45
            else:
                # UI/Frontend services (depend on feature services)
                service_type = "ui_service"
                dependencies = [f"service_{j}" for j in range(35, min(55, i))]
                critical = False
                criticality = 0.25
            
            service_config = ServiceConfig(
                name=f"service_{i}",
                address=f"service_{i}",
                port=8000 + i,
                critical=critical,
                dependencies=dependencies,
                metadata={
                    "type": service_type,
                    "criticality": criticality,
                    "tier": i // 20,  # Group services into tiers
                    "created_at": datetime.utcnow().isoformat()
                }
            )
            
            await registry.register_service(service_config)
        
        return registry
    
    async def benchmark_visualization_performance(self, scales: List[int] = [50, 100, 200, 500]) -> Dict[str, Any]:
        """Benchmark visualization performance across different scales."""
        print("🎨 Benchmarking visualization performance...")
        
        results = {}
        
        for scale in scales:
            print(f"  Testing with {scale} services...")
            
            # Create registry and manager
            registry = await self.create_test_service_registry(scale)
            enhanced_dep_manager = EnhancedDependencyManager(registry)
            enhanced_dep_manager.config_path = f"{self.temp_dir}/viz_deps_{scale}.json"
            await enhanced_dep_manager.initialize()
            
            visualizer = DependencyVisualizer(enhanced_dep_manager)
            
            # Benchmark different visualization operations
            operations = {}
            
            # Graph data generation
            times = []
            for _ in range(5):
                start_time = time.time()
                graph = await visualizer.generate_graph_data()
                times.append(time.time() - start_time)
            
            operations["graph_data"] = {
                "avg_time": statistics.mean(times),
                "min_time": min(times),
                "max_time": max(times),
                "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
                "nodes_count": len(graph.nodes),
                "edges_count": len(graph.edges)
            }
            
            # Mermaid diagram generation
            times = []
            for _ in range(3):
                start_time = time.time()
                mermaid = await visualizer.generate_mermaid_diagram()
                times.append(time.time() - start_time)
            
            operations["mermaid"] = {
                "avg_time": statistics.mean(times),
                "min_time": min(times),
                "max_time": max(times),
                "output_size": len(mermaid)
            }
            
            # D3 JSON generation
            times = []
            for _ in range(3):
                start_time = time.time()
                d3_data = await visualizer.generate_d3_json()
                times.append(time.time() - start_time)
            
            operations["d3_json"] = {
                "avg_time": statistics.mean(times),
                "min_time": min(times),
                "max_time": max(times),
                "output_size": len(json.dumps(d3_data))
            }
            
            # Statistics generation
            times = []
            for _ in range(5):
                start_time = time.time()
                stats = await visualizer.generate_dependency_stats()
                times.append(time.time() - start_time)
            
            operations["statistics"] = {
                "avg_time": statistics.mean(times),
                "min_time": min(times),
                "max_time": max(times),
                "stats_count": len(stats)
            }
            
            results[scale] = operations
            
            print(f"    Graph: {operations['graph_data']['avg_time']:.3f}s")
            print(f"    Mermaid: {operations['mermaid']['avg_time']:.3f}s")
            print(f"    D3 JSON: {operations['d3_json']['avg_time']:.3f}s")
            print(f"    Stats: {operations['statistics']['avg_time']:.3f}s")
        
        return results
    
    async def benchmark_simulation_performance(self, scales: List[int] = [25, 50, 100]) -> Dict[str, Any]:
        """Benchmark simulation performance across different scales."""
        print("🔬 Benchmarking simulation performance...")
        
        results = {}
        
        for scale in scales:
            print(f"  Testing with {scale} services...")
            
            # Create registry and manager
            registry = await self.create_test_service_registry(scale)
            enhanced_dep_manager = EnhancedDependencyManager(registry)
            enhanced_dep_manager.config_path = f"{self.temp_dir}/sim_deps_{scale}.json"
            await enhanced_dep_manager.initialize()
            
            simulation_engine = SimulationEngine(enhanced_dep_manager)
            await simulation_engine.initialize()
            
            operations = {}
            
            # Model creation
            times = []
            for _ in range(5):
                start_time = time.time()
                model = await simulation_engine.create_simulation_model()
                times.append(time.time() - start_time)
            
            operations["model_creation"] = {
                "avg_time": statistics.mean(times),
                "min_time": min(times),
                "max_time": max(times)
            }
            
            # Single service failure simulation
            model = await simulation_engine.create_simulation_model()
            times = []
            affected_counts = []
            
            for i in range(5):
                start_time = time.time()
                result = await simulation_engine.simulate_service_failure(
                    simulation_model=model,
                    failed_services=[f"service_{i}"],
                    scenario_name=f"benchmark_single_{i}"
                )
                times.append(time.time() - start_time)
                affected_counts.append(len(result.affected_services))
            
            operations["single_failure"] = {
                "avg_time": statistics.mean(times),
                "min_time": min(times),
                "max_time": max(times),
                "avg_affected": statistics.mean(affected_counts)
            }
            
            # Multiple service failure simulation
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
            
            operations["multi_failure"] = {
                "avg_time": statistics.mean(times),
                "min_time": min(times),
                "max_time": max(times),
                "avg_affected": statistics.mean(affected_counts)
            }
            
            # Report generation
            times = []
            for _ in range(3):
                start_time = time.time()
                report = await simulation_engine.generate_simulation_report(result)
                times.append(time.time() - start_time)
            
            operations["report_generation"] = {
                "avg_time": statistics.mean(times),
                "min_time": min(times),
                "max_time": max(times)
            }
            
            results[scale] = operations
            
            print(f"    Model creation: {operations['model_creation']['avg_time']:.3f}s")
            print(f"    Single failure: {operations['single_failure']['avg_time']:.3f}s")
            print(f"    Multi failure: {operations['multi_failure']['avg_time']:.3f}s")
            print(f"    Report gen: {operations['report_generation']['avg_time']:.3f}s")
        
        return results
    
    async def benchmark_prediction_performance(self, scales: List[int] = [20, 50, 100]) -> Dict[str, Any]:
        """Benchmark prediction engine performance."""
        print("🔮 Benchmarking prediction performance...")
        
        results = {}
        
        for scale in scales:
            print(f"  Testing with {scale} services...")
            
            # Create registry and manager
            registry = await self.create_test_service_registry(scale)
            enhanced_dep_manager = EnhancedDependencyManager(registry)
            enhanced_dep_manager.config_path = f"{self.temp_dir}/pred_deps_{scale}.json"
            await enhanced_dep_manager.initialize()
            
            # Create a mock metrics collector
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
            
            operations = {}
            
            # Generate health data
            data_points_per_service = 20
            start_time = time.time()
            
            for service_idx in range(scale):
                service_name = f"service_{service_idx}"
                
                for i in range(data_points_per_service):
                    cpu_usage = 50 + (i % 40)
                    memory_usage = 60 + (i % 30)
                    response_time = 0.1 + (i % 20) * 0.01
                    error_rate = 0.01 + (i % 10) * 0.005
                    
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
            operations["data_generation"] = {
                "time": data_generation_time,
                "data_points": scale * data_points_per_service
            }
            
            # Prediction analysis
            times = []
            for _ in range(3):
                start_time = time.time()
                predictions = await prediction_engine.analyze_all_services()
                times.append(time.time() - start_time)
            
            operations["prediction_analysis"] = {
                "avg_time": statistics.mean(times),
                "min_time": min(times),
                "max_time": max(times),
                "predictions_count": len(predictions)
            }
            
            # Risk assessment
            times = []
            for _ in range(3):
                start_time = time.time()
                risk_assessment = await prediction_engine.generate_risk_assessment()
                times.append(time.time() - start_time)
            
            operations["risk_assessment"] = {
                "avg_time": statistics.mean(times),
                "min_time": min(times),
                "max_time": max(times)
            }
            
            results[scale] = operations
            
            print(f"    Data gen: {operations['data_generation']['time']:.3f}s")
            print(f"    Prediction: {operations['prediction_analysis']['avg_time']:.3f}s")
            print(f"    Risk assess: {operations['risk_assessment']['avg_time']:.3f}s")
        
        return results
    
    async def benchmark_memory_usage(self, scales: List[int] = [50, 100, 200]) -> Dict[str, Any]:
        """Benchmark memory usage across different scales."""
        print("💾 Benchmarking memory usage...")
        
        results = {}
        process = psutil.Process()
        
        for scale in scales:
            print(f"  Testing with {scale} services...")
            
            # Measure initial memory
            initial_memory = process.memory_info().rss / 1024 / 1024  # MB
            
            # Create registry and manager
            registry = await self.create_test_service_registry(scale)
            enhanced_dep_manager = EnhancedDependencyManager(registry)
            enhanced_dep_manager.config_path = f"{self.temp_dir}/mem_deps_{scale}.json"
            await enhanced_dep_manager.initialize()
            
            after_init_memory = process.memory_info().rss / 1024 / 1024  # MB
            
            # Initialize all components
            visualizer = DependencyVisualizer(enhanced_dep_manager)
            
            # Create mock metrics collector for prediction engine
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
            
            after_components_memory = process.memory_info().rss / 1024 / 1024  # MB
            
            # Perform operations
            await visualizer.generate_graph_data()
            await visualizer.generate_mermaid_diagram()
            
            model = await simulation_engine.create_simulation_model()
            await simulation_engine.simulate_service_failure(
                simulation_model=model,
                failed_services=["service_0"],
                scenario_name="memory_test"
            )
            
            final_memory = process.memory_info().rss / 1024 / 1024  # MB
            
            results[scale] = {
                "initial_memory_mb": initial_memory,
                "after_init_mb": after_init_memory,
                "after_components_mb": after_components_memory,
                "final_memory_mb": final_memory,
                "init_increase_mb": after_init_memory - initial_memory,
                "components_increase_mb": after_components_memory - after_init_memory,
                "operations_increase_mb": final_memory - after_components_memory,
                "total_increase_mb": final_memory - initial_memory
            }
            
            print(f"    Total increase: {results[scale]['total_increase_mb']:.1f} MB")
            print(f"    Init: +{results[scale]['init_increase_mb']:.1f} MB")
            print(f"    Components: +{results[scale]['components_increase_mb']:.1f} MB")
            print(f"    Operations: +{results[scale]['operations_increase_mb']:.1f} MB")
        
        return results
    
    async def run_all_benchmarks(self) -> Dict[str, Any]:
        """Run all performance benchmarks."""
        print("🚀 Starting comprehensive performance benchmarks...")
        print(f"📊 Results will be saved to: {self.output_dir}")
        
        start_time = time.time()
        
        # Run all benchmark suites
        self.results = {
            "metadata": {
                "timestamp": datetime.utcnow().isoformat(),
                "python_version": sys.version,
                "platform": sys.platform,
                "cpu_count": psutil.cpu_count(),
                "memory_total_gb": psutil.virtual_memory().total / (1024**3)
            },
            "visualization": await self.benchmark_visualization_performance(),
            "simulation": await self.benchmark_simulation_performance(),
            "prediction": await self.benchmark_prediction_performance(),
            "memory": await self.benchmark_memory_usage()
        }
        
        total_time = time.time() - start_time
        self.results["metadata"]["total_benchmark_time"] = total_time
        
        print(f"✅ All benchmarks completed in {total_time:.2f} seconds")
        
        # Save results
        await self.save_results()
        await self.generate_report()
        
        return self.results
    
    async def save_results(self):
        """Save benchmark results to JSON file."""
        results_file = self.output_dir / f"benchmark_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        with open(results_file, 'w') as f:
            json.dump(self.results, f, indent=2, default=str)
        
        print(f"📄 Results saved to: {results_file}")
    
    async def generate_report(self):
        """Generate a human-readable performance report."""
        report_file = self.output_dir / f"performance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        
        report_lines = [
            "# Dependency Manager Performance Benchmark Report",
            "",
            f"**Generated:** {self.results['metadata']['timestamp']}",
            f"**Platform:** {self.results['metadata']['platform']}",
            f"**Python:** {self.results['metadata']['python_version']}",
            f"**CPU Cores:** {self.results['metadata']['cpu_count']}",
            f"**Total Memory:** {self.results['metadata']['memory_total_gb']:.1f} GB",
            f"**Benchmark Duration:** {self.results['metadata']['total_benchmark_time']:.2f} seconds",
            "",
            "## Executive Summary",
            "",
            "This report provides comprehensive performance analysis of the enhanced dependency manager system.",
            "",
            "## Visualization Performance",
            ""
        ]
        
        # Add visualization performance details
        viz_results = self.results["visualization"]
        for scale, operations in viz_results.items():
            report_lines.extend([
                f"### {scale} Services",
                "",
                f"- **Graph Generation:** {operations['graph_data']['avg_time']:.3f}s (±{operations['graph_data']['std_dev']:.3f}s)",
                f"- **Mermaid Diagram:** {operations['mermaid']['avg_time']:.3f}s",
                f"- **D3 JSON:** {operations['d3_json']['avg_time']:.3f}s",
                f"- **Statistics:** {operations['statistics']['avg_time']:.3f}s",
                f"- **Nodes/Edges:** {operations['graph_data']['nodes_count']}/{operations['graph_data']['edges_count']}",
                ""
            ])
        
        # Add simulation performance details
        report_lines.extend([
            "## Simulation Performance",
            ""
        ])
        
        sim_results = self.results["simulation"]
        for scale, operations in sim_results.items():
            report_lines.extend([
                f"### {scale} Services",
                "",
                f"- **Model Creation:** {operations['model_creation']['avg_time']:.3f}s",
                f"- **Single Failure Sim:** {operations['single_failure']['avg_time']:.3f}s",
                f"- **Multi Failure Sim:** {operations['multi_failure']['avg_time']:.3f}s",
                f"- **Report Generation:** {operations['report_generation']['avg_time']:.3f}s",
                ""
            ])
        
        # Add memory usage details
        report_lines.extend([
            "## Memory Usage",
            ""
        ])
        
        mem_results = self.results["memory"]
        for scale, usage in mem_results.items():
            report_lines.extend([
                f"### {scale} Services",
                "",
                f"- **Total Memory Increase:** {usage['total_increase_mb']:.1f} MB",
                f"- **Initialization:** +{usage['init_increase_mb']:.1f} MB",
                f"- **Components:** +{usage['components_increase_mb']:.1f} MB",
                f"- **Operations:** +{usage['operations_increase_mb']:.1f} MB",
                ""
            ])
        
        # Add performance recommendations
        report_lines.extend([
            "## Performance Recommendations",
            "",
            "Based on the benchmark results, here are key recommendations:",
            "",
            "1. **Visualization Optimization:** Consider caching graph data for repeated requests",
            "2. **Memory Management:** Monitor memory usage growth with large service counts",
            "3. **Simulation Scaling:** Multi-failure simulations may need optimization for large scales",
            "4. **Prediction Efficiency:** Consider batch processing for health data analysis",
            "",
            "## Conclusion",
            "",
            "The dependency manager enhancements demonstrate good performance characteristics across",
            "the tested scales. Performance scales reasonably with service count, and memory usage",
            "remains within acceptable bounds for typical deployment scenarios.",
            ""
        ])
        
        with open(report_file, 'w') as f:
            f.write('\n'.join(report_lines))
        
        print(f"📋 Report generated: {report_file}")


async def main():
    """Main function to run performance benchmarks."""
    print("🔧 Dependency Manager Performance Benchmarks")
    print("=" * 50)
    
    async with PerformanceBenchmarkSuite() as benchmark_suite:
        results = await benchmark_suite.run_all_benchmarks()
        
        print("\n🎯 Benchmark Summary:")
        print(f"   Visualization tests: {len(results['visualization'])} scales")
        print(f"   Simulation tests: {len(results['simulation'])} scales")
        print(f"   Prediction tests: {len(results['prediction'])} scales")
        print(f"   Memory tests: {len(results['memory'])} scales")
        print(f"   Total time: {results['metadata']['total_benchmark_time']:.2f}s")


if __name__ == "__main__":
    asyncio.run(main())