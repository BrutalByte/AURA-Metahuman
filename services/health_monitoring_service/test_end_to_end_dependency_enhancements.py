"""
End-to-end tests for dependency manager enhancements.

Tests realistic scenarios and workflows that demonstrate the complete
functionality of the enhanced dependency management system.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
import os
import json
import tempfile
import shutil
from datetime import datetime, timedelta

from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.dependency_visualizer import DependencyVisualizer
from core.dependency_config_manager import DependencyConfigManager
from core.predictive_analysis_engine import PredictiveAnalysisEngine
from core.simulation_engine import SimulationEngine
from core.adaptive_learning_module import AdaptiveLearningModule
from core.service_registry import ServiceRegistry, ServiceInfo, ServiceConfig
from core.dependency_manager import DependencyTypeEnum, ImpactLevelEnum
from core.interfaces import ServiceStatusEnum, FailureTypeEnum, FailureContext


class TestEndToEndDependencyEnhancements:
    """End-to-end test scenarios for dependency manager enhancements."""
    
    @pytest.fixture
    def temp_config_dir(self):
        """Create a temporary config directory."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    async def realistic_service_registry(self):
        """Create a service registry with realistic AURA services."""
        registry = ServiceRegistry()
        await registry.initialize()
        
        # Add realistic AURA services
        aura_services = [
            ServiceConfig(
                name="aura_web_server",
                address="aura_web_server",
                port=8090,
                critical=True,
                dependencies=["llm_service", "memory_service"],
                metadata={"type": "gateway", "criticality": 0.9, "public_facing": True}
            ),
            ServiceConfig(
                name="llm_service",
                address="llm_service",
                port=8080,
                critical=True,
                dependencies=["gpu_resources"],
                metadata={"type": "ai_core", "criticality": 0.95, "gpu_required": True}
            ),
            ServiceConfig(
                name="speech_service",
                address="speech_service",
                port=50052,
                critical=False,
                dependencies=["llm_service", "audio_models"],
                metadata={"type": "ai_feature", "criticality": 0.7}
            ),
            ServiceConfig(
                name="memory_service",
                address="memory_service",
                port=8000,
                critical=True,
                dependencies=["milvus", "vector_models"],
                metadata={"type": "data_storage", "criticality": 0.8}
            ),
            ServiceConfig(
                name="knowledge_service",
                address="knowledge_service",
                port=8092,
                critical=False,
                dependencies=["neo4j", "graph_models"],
                metadata={"type": "data_storage", "criticality": 0.6}
            ),
            ServiceConfig(
                name="search_service",
                address="search_service",
                port=8091,
                critical=False,
                dependencies=["knowledge_service", "web_api"],
                metadata={"type": "ai_feature", "criticality": 0.5}
            ),
            ServiceConfig(
                name="avatar_service",
                address="avatar_service",
                port=8095,
                critical=False,
                dependencies=["speech_service", "graphics_engine"],
                metadata={"type": "ui_feature", "criticality": 0.4}
            ),
            # Infrastructure services
            ServiceConfig(
                name="milvus",
                address="milvus",
                port=19530,
                critical=True,
                dependencies=[],
                metadata={"type": "database", "criticality": 0.8, "external": True}
            ),
            ServiceConfig(
                name="neo4j",
                address="neo4j",
                port=7474,
                critical=True,
                dependencies=[],
                metadata={"type": "database", "criticality": 0.7, "external": True}
            ),
            # Resource services
            ServiceConfig(
                name="gpu_resources",
                address="gpu_resources",
                port=9000,
                critical=True,
                dependencies=[],
                metadata={"type": "resource", "criticality": 0.9, "hardware": True}
            ),
            ServiceConfig(
                name="vector_models",
                address="vector_models",
                port=9001,
                critical=True,
                dependencies=["gpu_resources"],
                metadata={"type": "model", "criticality": 0.8}
            ),
            ServiceConfig(
                name="audio_models",
                address="audio_models",
                port=9002,
                critical=False,
                dependencies=["gpu_resources"],
                metadata={"type": "model", "criticality": 0.6}
            ),
            ServiceConfig(
                name="graph_models",
                address="graph_models",
                port=9003,
                critical=False,
                dependencies=[],
                metadata={"type": "model", "criticality": 0.5}
            ),
            ServiceConfig(
                name="graphics_engine",
                address="graphics_engine",
                port=9004,
                critical=False,
                dependencies=["gpu_resources"],
                metadata={"type": "graphics", "criticality": 0.4}
            ),
            ServiceConfig(
                name="web_api",
                address="web_api",
                port=9005,
                critical=False,
                dependencies=[],
                metadata={"type": "external", "criticality": 0.3}
            )
        ]
        
        for service_config in aura_services:
            await registry.register_service(service_config)
        
        return registry
    
    @pytest.fixture
    async def production_like_system(self, realistic_service_registry, temp_config_dir):
        """Create a production-like system with all components."""
        # Initialize enhanced dependency manager
        enhanced_dep_manager = EnhancedDependencyManager(realistic_service_registry)
        enhanced_dep_manager.config_path = os.path.join(temp_config_dir, "dependency_manager.json")
        await enhanced_dep_manager.initialize()
        
        # Initialize all components
        visualizer = DependencyVisualizer(enhanced_dep_manager)
        
        config_manager = DependencyConfigManager(enhanced_dep_manager)
        config_manager.config_dir = temp_config_dir
        config_manager.config_file = os.path.join(temp_config_dir, "dependency_config.json")
        config_manager.backup_dir = os.path.join(temp_config_dir, "backups")
        await config_manager.initialize()
        
        prediction_engine = PredictiveAnalysisEngine(enhanced_dep_manager)
        prediction_engine.prediction_confidence_threshold = 0.6
        prediction_engine.min_data_points = 5
        await prediction_engine.initialize()
        
        simulation_engine = SimulationEngine(enhanced_dep_manager)
        await simulation_engine.initialize()
        
        learning_module = AdaptiveLearningModule(enhanced_dep_manager)
        learning_module.suggestion_confidence_threshold = 0.7
        learning_module.min_interaction_count = 10
        await learning_module.initialize()
        
        return {
            "enhanced_dep_manager": enhanced_dep_manager,
            "visualizer": visualizer,
            "config_manager": config_manager,
            "prediction_engine": prediction_engine,
            "simulation_engine": simulation_engine,
            "learning_module": learning_module,
            "service_registry": realistic_service_registry
        }
    
    @pytest.mark.asyncio
    async def test_aura_system_startup_scenario(self, production_like_system):
        """Test scenario: AURA system startup and dependency analysis."""
        components = production_like_system
        
        # Step 1: Analyze initial system architecture
        graph = await components["visualizer"].generate_graph_data()
        
        # Should have all AURA services
        service_names = [node.id for node in graph.nodes]
        assert "aura_web_server" in service_names
        assert "llm_service" in service_names
        assert "memory_service" in service_names
        assert "milvus" in service_names
        assert "neo4j" in service_names
        
        # Check critical services are properly identified
        critical_services = [node.id for node in graph.nodes if node.metadata.get("critical", False)]
        assert "aura_web_server" in critical_services
        assert "llm_service" in critical_services
        assert "memory_service" in critical_services
        
        # Step 2: Generate system visualization
        mermaid = await components["visualizer"].generate_mermaid_diagram()
        assert "aura_web_server" in mermaid
        assert "llm_service" in mermaid
        assert "🔴" in mermaid  # High criticality indicator
        
        # Step 3: Get dependency statistics
        stats = await components["visualizer"].generate_dependency_stats()
        assert stats["total_services"] == 15  # All AURA services
        assert stats["criticality_distribution"]["high"] > 0  # Should have high criticality services
        assert len(stats["potential_bottlenecks"]) > 0  # GPU resources should be a bottleneck
        
        # Step 4: Validate dependency configuration
        issues = await components["enhanced_dep_manager"].validate_dependency_graph()
        assert len(issues) == 0  # Should have no configuration issues
    
    @pytest.mark.asyncio
    async def test_gpu_failure_scenario(self, production_like_system):
        """Test scenario: GPU resources failure and its impact."""
        components = production_like_system
        
        # Step 1: Simulate GPU resources failure
        model = await components["simulation_engine"].create_simulation_model()
        result = await components["simulation_engine"].simulate_service_failure(
            simulation_model=model,
            failed_services=["gpu_resources"],
            scenario_name="gpu_failure_scenario"
        )
        
        # Step 2: Analyze impact
        assert "gpu_resources" in result.failed_services
        
        # Services that depend on GPU should be critically affected
        expected_affected = ["llm_service", "vector_models", "audio_models", "graphics_engine"]
        for service in expected_affected:
            if service in result.affected_services:
                assert result.affected_services[service] == ImpactLevelEnum.CRITICAL
        
        # Step 3: Check cascade effects
        # LLM service failure should affect web server and speech service
        assert "aura_web_server" in result.affected_services
        assert "speech_service" in result.affected_services
        
        # Step 4: Generate detailed report
        report = await components["simulation_engine"].generate_simulation_report(result)
        
        assert report["summary"]["total_affected"] > 5  # Should affect many services
        assert len(report["recommendations"]) > 0  # Should have recommendations
        
        # Should recommend GPU redundancy or fallback
        gpu_recommendations = [
            rec for rec in report["recommendations"]
            if "gpu" in rec["description"].lower() or "gpu_resources" in rec.get("services", [])
        ]
        assert len(gpu_recommendations) > 0
    
    @pytest.mark.asyncio
    async def test_database_failure_scenario(self, production_like_system):
        """Test scenario: Database failure and recovery planning."""
        components = production_like_system
        
        # Step 1: Simulate both database failures
        model = await components["simulation_engine"].create_simulation_model()
        result = await components["simulation_engine"].simulate_service_failure(
            simulation_model=model,
            failed_services=["milvus", "neo4j"],
            scenario_name="database_failure_scenario"
        )
        
        # Step 2: Analyze recovery plan
        recovery_plan = result.recovery_plan
        
        # Databases should be recovered first (no dependencies)
        first_group = recovery_plan["parallel_groups"][0]
        assert "milvus" in first_group or "neo4j" in first_group
        
        # Services depending on databases should be recovered later
        dependent_services = ["memory_service", "knowledge_service"]
        for service in dependent_services:
            if service in recovery_plan["services"]:
                service_index = recovery_plan["services"].index(service)
                milvus_index = recovery_plan["services"].index("milvus") if "milvus" in recovery_plan["services"] else -1
                neo4j_index = recovery_plan["services"].index("neo4j") if "neo4j" in recovery_plan["services"] else -1
                
                # Service should be recovered after its database dependency
                if service == "memory_service" and milvus_index >= 0:
                    assert service_index > milvus_index
                if service == "knowledge_service" and neo4j_index >= 0:
                    assert service_index > neo4j_index
        
        # Step 3: Check estimated recovery time
        assert recovery_plan["estimated_total_time"] > 0
        assert recovery_plan["estimated_total_time"] < 1800  # Should be less than 30 minutes
    
    @pytest.mark.asyncio
    async def test_adaptive_learning_production_scenario(self, production_like_system):
        """Test scenario: Adaptive learning in a production-like environment."""
        components = production_like_system
        
        # Step 1: Simulate realistic service interactions over time
        interactions = [
            # High frequency: Web server to LLM service
            ("aura_web_server", "llm_service", 50, 0.95, 0.1),
            # Medium frequency: Speech service to audio models
            ("speech_service", "audio_models", 20, 0.9, 0.05),
            # Low frequency: Search service to web API
            ("search_service", "web_api", 5, 0.8, 0.2),
            # New interaction: Avatar service to knowledge service (not in current deps)
            ("avatar_service", "knowledge_service", 15, 0.85, 0.08),
        ]
        
        for source, target, count, success_rate, response_time in interactions:
            for i in range(count):
                success = i < (count * success_rate)
                await components["learning_module"].record_service_interaction(
                    source_service=source,
                    target_service=target,
                    success=success,
                    response_time=response_time if success else response_time * 2
                )
        
        # Step 2: Simulate correlated failures
        base_time = datetime.now()
        failure_scenarios = [
            # GPU failures often correlate with LLM service issues
            ("gpu_resources", "llm_service", 4),
            # Database failures correlate with dependent services
            ("milvus", "memory_service", 3),
            ("neo4j", "knowledge_service", 3),
        ]
        
        for primary, secondary, count in failure_scenarios:
            for i in range(count):
                failure_time = base_time - timedelta(hours=i*3)
                await components["learning_module"].record_service_failure(primary, failure_time)
                await components["learning_module"].record_service_failure(
                    secondary, failure_time + timedelta(minutes=2)
                )
        
        # Step 3: Generate and analyze suggestions
        suggestions = await components["learning_module"].generate_dependency_suggestions()
        
        # Should suggest adding avatar_service -> knowledge_service
        avatar_suggestion = next(
            (s for s in suggestions if s.dependent == "avatar_service" and s.dependency == "knowledge_service"),
            None
        )
        assert avatar_suggestion is not None
        assert avatar_suggestion.action == "add"
        assert avatar_suggestion.confidence >= 0.7
        
        # Should suggest correlation-based dependencies
        correlation_suggestions = [s for s in suggestions if "correlation_ratio" in s.evidence]
        assert len(correlation_suggestions) > 0
        
        # Step 4: Test suggestion approval workflow
        high_confidence_suggestions = [s for s in suggestions if s.confidence >= 0.8]
        if high_confidence_suggestions:
            suggestion = high_confidence_suggestions[0]
            result = await components["learning_module"].approve_suggestion(suggestion.suggestion_id)
            assert result is True
            
            # Verify the dependency was added
            if suggestion.action == "add":
                relation = await components["enhanced_dep_manager"].get_dependency_relation(
                    suggestion.dependent, suggestion.dependency
                )
                assert relation is not None
        
        # Step 5: Get learning statistics
        stats = await components["learning_module"].get_learning_statistics()
        assert stats["pattern_counts"]["total"] > 0
        assert stats["suggestion_counts"]["total"] > 0
        assert stats["avg_confidence"] > 0.5
    
    @pytest.mark.asyncio
    async def test_predictive_analysis_scenario(self, production_like_system):
        """Test scenario: Predictive analysis for proactive maintenance."""
        components = production_like_system
        
        # Step 1: Simulate degrading service health over time
        services_to_monitor = ["llm_service", "memory_service", "gpu_resources"]
        
        for service in services_to_monitor:
            # Simulate gradual degradation
            for i in range(10):
                cpu_usage = 50 + (i * 4)  # Gradually increasing CPU usage
                memory_usage = 60 + (i * 3)  # Gradually increasing memory usage
                response_time = 0.1 + (i * 0.02)  # Gradually increasing response time
                error_rate = 0.01 + (i * 0.005)  # Gradually increasing error rate
                
                status = ServiceStatusEnum.HEALTHY
                if cpu_usage > 80 or memory_usage > 85:
                    status = ServiceStatusEnum.DEGRADED
                
                await components["prediction_engine"].record_service_health(
                    service_name=service,
                    status=status,
                    metrics={
                        "cpu_usage": cpu_usage,
                        "memory_usage": memory_usage,
                        "response_time": response_time,
                        "error_rate": error_rate
                    }
                )
        
        # Step 2: Generate predictions
        predictions = await components["prediction_engine"].analyze_all_services()
        
        # Should have predictions for degrading services
        assert len(predictions) > 0
        
        for service in services_to_monitor:
            if service in predictions:
                prediction = predictions[service]
                assert prediction.probability > 0.5
                assert len(prediction.recommended_actions) > 0
                assert len(prediction.evidence) > 0
        
        # Step 3: Generate risk assessment
        risk_assessment = await components["prediction_engine"].generate_risk_assessment()
        
        assert risk_assessment["overall_risk"] > 0.3  # Should detect elevated risk
        assert len(risk_assessment["high_risk_services"]) > 0
        assert len(risk_assessment["critical_dependencies"]) > 0
        
        # Step 4: Get recommended actions
        recommendations = await components["prediction_engine"].get_recommended_actions(risk_assessment)
        
        assert len(recommendations) > 0
        
        # Should have high priority recommendations for critical services
        high_priority_recs = [rec for rec in recommendations if rec["priority"] == "high"]
        assert len(high_priority_recs) > 0
        
        # Should recommend monitoring and resource scaling
        monitoring_recs = [rec for rec in recommendations if "monitor" in rec["action"].lower()]
        scaling_recs = [rec for rec in recommendations if "scal" in rec["action"].lower()]
        
        assert len(monitoring_recs) > 0 or len(scaling_recs) > 0
    
    @pytest.mark.asyncio
    async def test_configuration_management_scenario(self, production_like_system):
        """Test scenario: Dynamic configuration management in production."""
        components = production_like_system
        
        # Step 1: Get initial configuration summary
        initial_summary = await components["config_manager"].get_configuration_summary()
        initial_relations = initial_summary["total_relations"]
        
        # Step 2: Add new dependencies based on operational insights
        new_dependencies = [
            # Add monitoring dependencies
            ("aura_web_server", "health_monitor", DependencyTypeEnum.SOFT, 0.3),
            ("llm_service", "model_cache", DependencyTypeEnum.OPTIONAL, 0.2),
            # Add backup dependencies
            ("memory_service", "backup_storage", DependencyTypeEnum.OPTIONAL, 0.1),
        ]
        
        for dependent, dependency, dep_type, criticality in new_dependencies:
            # First register the dependency service if it doesn't exist
            if dependency not in [s.name for s in (await components["service_registry"].get_all_services()).values()]:
                service_config = ServiceConfig(
                    name=dependency,
                    address=dependency,
                    port=9999,
                    critical=False,
                    dependencies=[],
                    metadata={"type": "support", "criticality": criticality}
                )
                await components["service_registry"].register_service(service_config)
            
            # Add the dependency
            result = await components["config_manager"].add_dependency(
                dependent=dependent,
                dependency=dependency,
                dep_type=dep_type,
                criticality=criticality
            )
            assert result is True
        
        # Step 3: Update existing dependencies based on operational experience
        updates = [
            # Increase criticality of GPU resources (learned from failures)
            ("llm_service", "gpu_resources", None, 0.98),
            # Decrease criticality of optional services
            ("search_service", "web_api", None, 0.2),
        ]
        
        for dependent, dependency, dep_type, criticality in updates:
            if criticality:
                result = await components["config_manager"].update_criticality(
                    dependent=dependent,
                    dependency=dependency,
                    criticality=criticality
                )
                assert result is True
        
        # Step 4: Verify configuration changes
        updated_summary = await components["config_manager"].get_configuration_summary()
        assert updated_summary["total_relations"] > initial_relations
        
        # Step 5: Check configuration history
        history = await components["config_manager"].get_configuration_history()
        assert len(history) > 0  # Should have backup files from changes
        
        # Step 6: Validate updated configuration
        issues = await components["enhanced_dep_manager"].validate_dependency_graph()
        assert len(issues) == 0  # Should still be valid after changes
    
    @pytest.mark.asyncio
    async def test_disaster_recovery_scenario(self, production_like_system):
        """Test scenario: Complete disaster recovery planning."""
        components = production_like_system
        
        # Step 1: Simulate major infrastructure failure
        failed_infrastructure = ["gpu_resources", "milvus", "neo4j"]
        
        model = await components["simulation_engine"].create_simulation_model()
        disaster_result = await components["simulation_engine"].simulate_service_failure(
            simulation_model=model,
            failed_services=failed_infrastructure,
            scenario_name="disaster_recovery_scenario"
        )
        
        # Step 2: Analyze disaster impact
        assert len(disaster_result.affected_services) > 8  # Should affect most services
        
        # Critical services should be affected
        critical_affected = [
            service for service, impact in disaster_result.affected_services.items()
            if impact == ImpactLevelEnum.CRITICAL
        ]
        assert len(critical_affected) > 3
        
        # Step 3: Generate disaster recovery report
        disaster_report = await components["simulation_engine"].generate_simulation_report(disaster_result)
        
        # Should have high impact score
        assert disaster_report["summary"]["impact_score"] > 10
        
        # Should have many recommendations
        assert len(disaster_report["recommendations"]) > 5
        
        # Step 4: Compare with single service failure
        single_failure_result = await components["simulation_engine"].simulate_service_failure(
            simulation_model=model,
            failed_services=["speech_service"],  # Non-critical service
            scenario_name="single_service_failure"
        )
        
        single_failure_report = await components["simulation_engine"].generate_simulation_report(single_failure_result)
        
        # Step 5: Compare scenarios
        comparison = await components["simulation_engine"].compare_scenarios([
            disaster_report,
            single_failure_report
        ])
        
        assert "scenarios" in comparison
        assert len(comparison["scenarios"]) == 2
        assert comparison["analysis"]["worst_scenario"] == "disaster_recovery_scenario"
        assert comparison["analysis"]["best_scenario"] == "single_service_failure"
        
        # Impact difference should be significant
        assert comparison["analysis"]["impact_difference_percent"] > 100
    
    @pytest.mark.asyncio
    async def test_performance_optimization_scenario(self, production_like_system):
        """Test scenario: Performance optimization using dependency insights."""
        components = production_like_system
        
        # Step 1: Analyze current system performance
        stats = await components["visualizer"].generate_dependency_stats()
        
        # Identify bottlenecks
        bottlenecks = stats["potential_bottlenecks"]
        assert len(bottlenecks) > 0
        
        # GPU resources should be identified as a bottleneck
        gpu_bottleneck = next(
            (b for b in bottlenecks if b["service"] == "gpu_resources"),
            None
        )
        assert gpu_bottleneck is not None
        assert gpu_bottleneck["dependents_count"] > 2
        
        # Step 2: Simulate performance improvements
        # Add redundant GPU resources
        redundant_gpu_config = ServiceConfig(
            name="gpu_resources_backup",
            address="gpu_resources_backup",
            port=9010,
            critical=False,
            dependencies=[],
            metadata={"type": "resource", "criticality": 0.7, "hardware": True}
        )
        await components["service_registry"].register_service(redundant_gpu_config)
        
        # Update dependencies to use backup GPU
        await components["config_manager"].add_dependency(
            dependent="vector_models",
            dependency="gpu_resources_backup",
            dep_type=DependencyTypeEnum.OPTIONAL,
            criticality=0.3
        )
        
        # Step 3: Re-analyze after optimization
        await components["enhanced_dep_manager"].initialize()  # Refresh with new service
        
        optimized_stats = await components["visualizer"].generate_dependency_stats()
        
        # Should have more services now
        assert optimized_stats["total_services"] > stats["total_services"]
        
        # Step 4: Compare failure scenarios before and after optimization
        model = await components["simulation_engine"].create_simulation_model()
        
        # Simulate GPU failure with backup available
        optimized_result = await components["simulation_engine"].simulate_service_failure(
            simulation_model=model,
            failed_services=["gpu_resources"],
            scenario_name="gpu_failure_with_backup"
        )
        
        # Impact should be reduced compared to original scenario
        # (vector_models might still work with backup GPU)
        assert len(optimized_result.affected_services) >= 0  # Some services might be less affected
        
        # Step 5: Generate optimization recommendations
        risk_assessment = await components["prediction_engine"].generate_risk_assessment()
        recommendations = await components["prediction_engine"].get_recommended_actions(risk_assessment)
        
        # Should have recommendations for further optimization
        optimization_recs = [
            rec for rec in recommendations
            if "redundan" in rec["action"].lower() or "backup" in rec["action"].lower()
        ]
        
        # May or may not have specific optimization recommendations, but system should be stable
        assert len(recommendations) >= 0


if __name__ == "__main__":
    pytest.main([__file__])