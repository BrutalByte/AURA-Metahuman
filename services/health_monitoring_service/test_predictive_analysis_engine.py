"""
Unit tests for PredictiveAnalysisEngine.

Tests predictive failure analysis, early warning detection, and risk assessment.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
import os
import json
import tempfile
import shutil
from datetime import datetime, timedelta

from core.predictive_analysis_engine import PredictiveAnalysisEngine
from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.enhanced_dependency_models import (
    EnhancedDependencyRelation,
    FailurePrediction
)
from core.dependency_manager import (
    DependencyTypeEnum,
    ImpactLevelEnum,
    ImpactAnalysis
)
from core.interfaces import (
    ServiceStatusEnum,
    FailureTypeEnum,
    FailureContext,
    IMetricsCollector
)


class TestPredictiveAnalysisEngine:
    """Test cases for PredictiveAnalysisEngine."""
    
    @pytest.fixture
    def mock_dependency_manager(self):
        """Create a mock dependency manager."""
        manager = AsyncMock(spec=EnhancedDependencyManager)
        
        # Mock dependency relations
        relations = {
            ("web_server", "database"): EnhancedDependencyRelation(
                dependent="web_server",
                dependency="database",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.9,
                fallback_strategy="read_only_mode",
                timeout_seconds=30.0
            ),
            ("web_server", "cache"): EnhancedDependencyRelation(
                dependent="web_server",
                dependency="cache",
                dependency_type=DependencyTypeEnum.SOFT,
                criticality=0.4,
                fallback_strategy="local_cache",
                timeout_seconds=5.0
            ),
            ("api_service", "database"): EnhancedDependencyRelation(
                dependent="api_service",
                dependency="database",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                fallback_strategy=None,
                timeout_seconds=20.0
            )
        }
        
        # Mock methods
        manager._enhanced_dependency_relations = relations
        manager.get_dependency_relation = AsyncMock(
            side_effect=lambda dependent, dependency: relations.get((dependent, dependency))
        )
        
        # Mock service registry
        manager.service_registry = AsyncMock()
        
        # Mock services
        services = {
            "web_server": Mock(
                config=Mock(dependencies=["database", "cache"]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "api_service": Mock(
                config=Mock(dependencies=["database"]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "database": Mock(
                config=Mock(dependencies=[]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "cache": Mock(
                config=Mock(dependencies=[]),
                status=ServiceStatusEnum.DEGRADED,
                consecutive_failures=1,
                last_success=datetime.now() - timedelta(minutes=5),
                recovery_in_progress=False
            )
        }
        
        manager.service_registry.get_all_services.return_value = services
        
        manager.service_registry.get_dependencies.side_effect = lambda service: {
            "web_server": {"database", "cache"},
            "api_service": {"database"},
            "database": set(),
            "cache": set()
        }.get(service, set())
        
        manager.service_registry.get_dependents.side_effect = lambda service: {
            "database": {"web_server", "api_service"},
            "cache": {"web_server"},
            "web_server": set(),
            "api_service": set()
        }.get(service, set())
        
        # Mock impact analysis
        manager.analyze_failure_impact.return_value = ImpactAnalysis(
            failed_service="database",
            directly_affected=["web_server", "api_service"],
            indirectly_affected=[],
            cascade_risk=0.8,
            recovery_priority=10,
            estimated_recovery_time=120.0,
            impact_level=ImpactLevelEnum.CRITICAL
        )
        
        # Mock service criticality
        manager._service_criticality = {
            "web_server": 0.9,
            "api_service": 0.7,
            "database": 0.8,
            "cache": 0.4
        }
        
        return manager
    
    @pytest.fixture
    def mock_metrics_collector(self):
        """Create a mock metrics collector."""
        return AsyncMock(spec=IMetricsCollector)
    
    @pytest.fixture
    def mock_alert_manager(self):
        """Create a mock alert manager."""
        from core.interfaces import IAlertManager
        return AsyncMock(spec=IAlertManager)
    
    @pytest.fixture
    def temp_config_dir(self):
        """Create a temporary config directory."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def analysis_engine(self, mock_dependency_manager, mock_metrics_collector, mock_alert_manager):
        """Create a PredictiveAnalysisEngine instance."""
        engine = PredictiveAnalysisEngine(mock_dependency_manager, mock_metrics_collector, mock_alert_manager)
        # Set lower thresholds for testing
        engine.prediction_confidence_threshold = 0.5
        engine.min_data_points = 2
        return engine
    
    @pytest.mark.asyncio
    async def test_initialize(self, analysis_engine):
        """Test initialization of the analysis engine."""
        await analysis_engine.initialize()
        
        # Check that service health history was initialized
        assert len(analysis_engine.service_health_history) > 0
        assert "web_server" in analysis_engine.service_health_history
        assert "database" in analysis_engine.service_health_history
    
    @pytest.mark.asyncio
    async def test_record_service_health(self, analysis_engine):
        """Test recording service health data."""
        await analysis_engine.initialize()
        
        # Record health data
        await analysis_engine.record_service_health(
            service_name="database",
            status=ServiceStatusEnum.HEALTHY,
            metrics={"cpu_usage": 50, "memory_usage": 60, "response_time": 0.05}
        )
        
        # Record another data point
        await analysis_engine.record_service_health(
            service_name="database",
            status=ServiceStatusEnum.HEALTHY,
            metrics={"cpu_usage": 55, "memory_usage": 65, "response_time": 0.06}
        )
        
        # Check that data was recorded
        assert "database" in analysis_engine.service_health_history
        assert len(analysis_engine.service_health_history["database"]) == 2
        
        # Check record structure
        record = analysis_engine.service_health_history["database"][0]
        assert "timestamp" in record
        assert "status" in record
        assert "metrics" in record
        assert record["status"] == "healthy"
        assert record["metrics"]["cpu_usage"] == 50
    
    @pytest.mark.asyncio
    async def test_analyze_service_health(self, analysis_engine):
        """Test analyzing service health."""
        await analysis_engine.initialize()
        
        # Add some health history with early warning signs
        for i in range(5):
            await analysis_engine.record_service_health(
                service_name="cache",
                status=ServiceStatusEnum.DEGRADED,
                metrics={"cpu_usage": 85, "memory_usage": 90, "response_time": 0.2}
            )
            # Detect early warning signs for each record
            await analysis_engine.detect_early_warning_signs(
                service_name="cache",
                metrics={"cpu_usage": 85, "memory_usage": 90, "response_time": 0.2}
            )
        
        # Analyze service health
        prediction = await analysis_engine.analyze_service_health("cache")
        
        # Check prediction
        assert prediction is not None
        assert isinstance(prediction, FailurePrediction)
        assert prediction.service_name == "cache"
        assert prediction.probability >= 0.5  # Should exceed our test threshold
        assert prediction.potential_impact in [ImpactLevelEnum.CRITICAL, ImpactLevelEnum.DEGRADED, ImpactLevelEnum.MINIMAL]
        assert len(prediction.recommended_actions) > 0
        assert len(prediction.evidence) > 0
    
    @pytest.mark.asyncio
    async def test_detect_early_warning_signs(self, analysis_engine):
        """Test detecting early warning signs."""
        await analysis_engine.initialize()
        
        # Add some health history with normal metrics
        for i in range(3):
            await analysis_engine.record_service_health(
                service_name="database",
                status=ServiceStatusEnum.HEALTHY,
                metrics={"cpu_usage": 50, "memory_usage": 60, "response_time": 0.05, "error_rate": 0.01}
            )
        
        # Detect warning signs with high metrics
        warning_signs = await analysis_engine.detect_early_warning_signs(
            service_name="database",
            metrics={"cpu_usage": 85, "memory_usage": 90, "response_time": 0.15, "error_rate": 0.06}
        )
        
        # Check warning signs
        assert len(warning_signs) > 0
        assert any(sign["type"] == "high_cpu_usage" for sign in warning_signs)
        assert any(sign["type"] == "high_memory_usage" for sign in warning_signs)
        assert any(sign["type"] == "response_time_degradation" for sign in warning_signs)
        assert any(sign["type"] == "error_rate_increase" for sign in warning_signs)
        
        # Check that warning signs were stored
        assert "database" in analysis_engine.early_warning_signs
        assert len(analysis_engine.early_warning_signs["database"]) > 0
    
    @pytest.mark.asyncio
    async def test_predict_cascade_failures(self, analysis_engine):
        """Test predicting cascade failures."""
        await analysis_engine.initialize()
        
        # Predict cascade failures
        cascade = await analysis_engine.predict_cascade_failures("database")
        
        # Check cascade prediction
        assert "initial_service" in cascade
        assert cascade["initial_service"] == "database"
        assert "cascade_path" in cascade
        assert len(cascade["cascade_path"]) > 0
        assert "cascade_probabilities" in cascade
        assert len(cascade["cascade_probabilities"]) > 0
        assert "directly_affected" in cascade
        assert "web_server" in cascade["directly_affected"]
        assert "api_service" in cascade["directly_affected"]
    
    @pytest.mark.asyncio
    async def test_generate_risk_assessment(self, analysis_engine):
        """Test generating risk assessment."""
        await analysis_engine.initialize()
        
        # Add some health history
        for service in ["web_server", "api_service", "database", "cache"]:
            for i in range(3):
                await analysis_engine.record_service_health(
                    service_name=service,
                    status=ServiceStatusEnum.HEALTHY,
                    metrics={"cpu_usage": 50, "memory_usage": 60}
                )
        
        # Generate risk assessment
        assessment = await analysis_engine.generate_risk_assessment()
        
        # Check assessment
        assert "timestamp" in assessment
        assert "overall_risk" in assessment
        assert 0 <= assessment["overall_risk"] <= 1
        assert "risk_level" in assessment
        assert assessment["risk_level"] in ["low", "medium", "high"]
        assert "service_risk_scores" in assessment
        assert len(assessment["service_risk_scores"]) > 0
        assert "high_risk_services" in assessment
        assert "critical_dependencies" in assessment
    
    @pytest.mark.asyncio
    async def test_get_recommended_actions(self, analysis_engine):
        """Test getting recommended actions."""
        await analysis_engine.initialize()
        
        # Create a risk assessment
        assessment = {
            "overall_risk": 0.8,
            "risk_level": "high",
            "high_risk_services": ["database", "web_server"],
            "critical_dependencies": [
                {"dependent": "web_server", "dependency": "database", "criticality": 0.9},
                {"dependent": "api_service", "dependency": "database", "criticality": 0.8}
            ]
        }
        
        # Get recommended actions
        actions = await analysis_engine.get_recommended_actions(assessment)
        
        # Check actions
        assert len(actions) > 0
        assert any(action["priority"] == "high" for action in actions)
        assert any("system-wide health check" in action["action"] for action in actions)
        assert any("database" in action["action"] for action in actions)
        assert any("web_server" in action["action"] for action in actions)
    
    @pytest.mark.asyncio
    async def test_update_prediction_model(self, analysis_engine):
        """Test updating prediction model."""
        await analysis_engine.initialize()
        
        # Update prediction model
        model_params = {
            "weight_factors": {
                "base": 1.2,
                "status": 0.8,
                "metrics": 1.5,
                "criticality": 1.0
            },
            "thresholds": {
                "cpu_usage": 75,
                "memory_usage": 80,
                "response_time": 0.2
            }
        }
        
        result = await analysis_engine.update_prediction_model("database", model_params)
        
        # Check result
        assert result is True
        assert "database" in analysis_engine.prediction_models
        assert "weight_factors" in analysis_engine.prediction_models["database"]
        assert "thresholds" in analysis_engine.prediction_models["database"]
        assert "last_updated" in analysis_engine.prediction_models["database"]
    
    @pytest.mark.asyncio
    async def test_analyze_all_services(self, analysis_engine):
        """Test analyzing all services."""
        await analysis_engine.initialize()
        
        # Add health history for all services
        for service in ["web_server", "api_service", "database", "cache"]:
            for i in range(5):
                status = ServiceStatusEnum.DEGRADED if service == "cache" else ServiceStatusEnum.HEALTHY
                metrics = {"cpu_usage": 85 if service == "cache" else 50, "memory_usage": 60}
                await analysis_engine.record_service_health(
                    service_name=service,
                    status=status,
                    metrics=metrics
                )
                # Detect early warning signs for cache service
                if service == "cache":
                    await analysis_engine.detect_early_warning_signs(
                        service_name=service,
                        metrics=metrics
                    )
        
        # Analyze all services
        predictions = await analysis_engine.analyze_all_services()
        
        # Check predictions
        assert len(predictions) > 0
        assert all(isinstance(pred, FailurePrediction) for pred in predictions.values())
        
        # Cache should have a prediction due to degraded status
        if "cache" in predictions:
            assert predictions["cache"].service_name == "cache"
            assert predictions["cache"].probability >= 0.5
    
    @pytest.mark.asyncio
    async def test_generate_predictive_alert(self, analysis_engine):
        """Test generating predictive alerts."""
        await analysis_engine.initialize()
        
        # Create a test prediction
        prediction = FailurePrediction(
            service_name="database",
            probability=0.8,
            confidence=0.9,
            time_frame="next_24_hours",
            potential_impact=ImpactLevelEnum.CRITICAL,
            affected_services=["web_server", "api_service"],
            evidence={"recent_failures": 2},
            recommended_actions=["Monitor closely", "Prepare failover"]
        )
        
        # Generate alert
        await analysis_engine.generate_predictive_alert(prediction)
        
        # Verify alert was generated
        analysis_engine.alert_manager.generate_alert.assert_called_once()
        call_args = analysis_engine.alert_manager.generate_alert.call_args
        assert call_args[0][0] == "database"  # service_name
        assert "Predicted failure" in call_args[0][1].error_details  # failure_context
    
    @pytest.mark.asyncio
    async def test_generate_risk_alert(self, analysis_engine):
        """Test generating risk alerts."""
        await analysis_engine.initialize()
        
        # Create a test risk assessment
        risk_assessment = {
            "overall_risk": 0.8,
            "risk_level": "high",
            "high_risk_services": ["database", "web_server"],
            "critical_dependencies": []
        }
        
        # Generate risk alert
        await analysis_engine.generate_risk_alert(risk_assessment)
        
        # Verify alerts were generated for high-risk services
        assert analysis_engine.alert_manager.generate_alert.call_count == 2
        
        # Check that alerts were generated for the right services
        call_args_list = analysis_engine.alert_manager.generate_alert.call_args_list
        alerted_services = [call[0][0] for call in call_args_list]
        assert "database" in alerted_services
        assert "web_server" in alerted_services
    
    @pytest.mark.asyncio
    async def test_process_predictions_with_alerts(self, analysis_engine):
        """Test processing predictions and generating alerts."""
        await analysis_engine.initialize()
        
        # Add health history for cache service to trigger prediction
        for i in range(5):
            await analysis_engine.record_service_health(
                service_name="cache",
                status=ServiceStatusEnum.DEGRADED,
                metrics={"cpu_usage": 85, "memory_usage": 90, "response_time": 0.2}
            )
            await analysis_engine.detect_early_warning_signs(
                service_name="cache",
                metrics={"cpu_usage": 85, "memory_usage": 90, "response_time": 0.2}
            )
        
        # Process predictions with alerts
        predictions = await analysis_engine.process_predictions_with_alerts()
        
        # Verify predictions were generated
        assert len(predictions) > 0
        
        # Verify alerts were generated (at least one for the prediction, possibly more for risk assessment)
        assert analysis_engine.alert_manager.generate_alert.call_count >= 1
    
    @pytest.mark.asyncio
    async def test_alert_integration_without_alert_manager(self, mock_dependency_manager, mock_metrics_collector):
        """Test alert integration when no alert manager is configured."""
        # Create engine without alert manager
        engine = PredictiveAnalysisEngine(mock_dependency_manager, mock_metrics_collector, None)
        await engine.initialize()
        
        # Create a test prediction
        prediction = FailurePrediction(
            service_name="database",
            probability=0.8,
            confidence=0.9,
            time_frame="next_24_hours",
            potential_impact=ImpactLevelEnum.CRITICAL,
            affected_services=["web_server"],
            evidence={"recent_failures": 2},
            recommended_actions=["Monitor closely"]
        )
        
        # This should not raise an exception
        await engine.generate_predictive_alert(prediction)
        
        # Create a test risk assessment
        risk_assessment = {
            "overall_risk": 0.8,
            "risk_level": "high",
            "high_risk_services": ["database"],
            "critical_dependencies": []
        }
        
        # This should not raise an exception
        await engine.generate_risk_alert(risk_assessment)


if __name__ == "__main__":
    pytest.main([__file__])