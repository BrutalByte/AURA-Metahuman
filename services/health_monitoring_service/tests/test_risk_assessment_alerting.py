"""
Unit tests for risk assessment and alerting functionality.

Tests the enhanced risk assessment capabilities including alert generation,
confidence level calculations, and system-wide risk analysis.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from services.health_monitoring_service.core.predictive_analysis_engine import (
    PredictiveAnalysisEngine, RiskAssessment, RiskLevel, ServiceHealthMetrics,
    PredictionConfidenceLevel
)
from services.health_monitoring_service.core.interfaces import (
    IMetricsCollector, IAlertManager, FailureContext, FailureTypeEnum
)
from services.health_monitoring_service.core.enhanced_dependency_models import FailurePrediction
from services.health_monitoring_service.core.dependency_manager import DependencyManager, ImpactLevelEnum


class MockAlertManager:
    """Mock alert manager for testing."""
    
    def __init__(self):
        self.generated_alerts = []
        self.cleared_alerts = []
    
    async def generate_alert(self, service_name: str, failure_context: FailureContext) -> None:
        """Mock alert generation."""
        self.generated_alerts.append({
            "service_name": service_name,
            "failure_context": failure_context
        })
    
    async def clear_alert(self, service_name: str) -> None:
        """Mock alert clearing."""
        self.cleared_alerts.append(service_name)


@pytest.fixture
def mock_alert_manager():
    """Create a mock alert manager."""
    return MockAlertManager()


@pytest.fixture
def mock_dependency_manager():
    """Create a mock dependency manager."""
    mock_dm = AsyncMock(spec=DependencyManager)
    
    # Mock service registry
    mock_service_registry = AsyncMock()
    mock_service_registry.get_all_services.return_value = {
        "service1": MagicMock(consecutive_failures=0, last_failure_time=None),
        "service2": MagicMock(consecutive_failures=2, last_failure_time=datetime.now() - timedelta(minutes=30)),
        "service3": MagicMock(consecutive_failures=0, last_failure_time=None)
    }
    mock_dm.service_registry = mock_service_registry
    
    return mock_dm


@pytest.fixture
def mock_metrics_collector():
    """Create a mock metrics collector."""
    mock_mc = AsyncMock(spec=IMetricsCollector)
    
    # Default metrics data
    mock_mc.get_metrics.return_value = [
        MagicMock(metric_name="response_time", value=1.5, timestamp=datetime.now()),
        MagicMock(metric_name="error_rate", value=0.02, timestamp=datetime.now()),
        MagicMock(metric_name="cpu_utilization", value=60.0, timestamp=datetime.now()),
        MagicMock(metric_name="memory_utilization", value=70.0, timestamp=datetime.now())
    ]
    
    return mock_mc


@pytest.fixture
def predictive_engine_with_alerts(mock_dependency_manager, mock_metrics_collector, mock_alert_manager):
    """Create a predictive analysis engine with alert manager."""
    return PredictiveAnalysisEngine(
        dependency_manager=mock_dependency_manager,
        metrics_collector=mock_metrics_collector,
        alert_manager=mock_alert_manager
    )


@pytest.mark.asyncio
class TestRiskAssessmentAlerting:
    """Test cases for risk assessment and alerting functionality."""
    
    async def test_generate_risk_assessment_with_alerts(self, predictive_engine_with_alerts, mock_alert_manager):
        """Test risk assessment generation with alert integration."""
        # Initialize the engine
        await predictive_engine_with_alerts.initialize()
        
        # Generate risk assessment
        risk_assessment = await predictive_engine_with_alerts.generate_risk_assessment()
        
        # Verify risk assessment structure
        assert isinstance(risk_assessment, RiskAssessment)
        assert risk_assessment.overall_risk_level in [level for level in RiskLevel]
        assert isinstance(risk_assessment.high_risk_services, list)
        assert isinstance(risk_assessment.predicted_failures, list)
        assert isinstance(risk_assessment.risk_factors, dict)
        assert isinstance(risk_assessment.recommended_actions, list)
        assert 0.0 <= risk_assessment.confidence <= 1.0
        
        # Verify alerts were generated if there are high-risk services
        if risk_assessment.high_risk_services:
            assert len(mock_alert_manager.generated_alerts) > 0
    
    async def test_critical_risk_generates_system_alert(self, predictive_engine_with_alerts, mock_alert_manager, mock_metrics_collector):
        """Test that critical risk level generates system-wide alert."""
        # Set up high-risk metrics to trigger critical risk
        mock_metrics_collector.get_metrics.return_value = [
            MagicMock(metric_name="response_time", value=15.0, timestamp=datetime.now()),
            MagicMock(metric_name="error_rate", value=0.25, timestamp=datetime.now()),
            MagicMock(metric_name="cpu_utilization", value=95.0, timestamp=datetime.now()),
            MagicMock(metric_name="memory_utilization", value=90.0, timestamp=datetime.now()),
            MagicMock(metric_name="dependency_failure", value=5, timestamp=datetime.now())
        ]
        
        await predictive_engine_with_alerts.initialize()
        risk_assessment = await predictive_engine_with_alerts.generate_risk_assessment()
        
        # Should generate system alert for critical risk
        system_alerts = [alert for alert in mock_alert_manager.generated_alerts 
                        if alert["service_name"] == "SYSTEM"]
        
        if risk_assessment.overall_risk_level == RiskLevel.CRITICAL:
            assert len(system_alerts) > 0
            assert system_alerts[0]["failure_context"].failure_type == FailureTypeEnum.PERFORMANCE_DEGRADATION
    
    async def test_high_risk_services_generate_alerts(self, predictive_engine_with_alerts, mock_alert_manager, mock_metrics_collector):
        """Test that high-risk services generate individual alerts."""
        # Set up metrics that will cause some services to be high-risk
        mock_metrics_collector.get_metrics.return_value = [
            MagicMock(metric_name="response_time", value=8.0, timestamp=datetime.now()),
            MagicMock(metric_name="error_rate", value=0.15, timestamp=datetime.now()),
            MagicMock(metric_name="cpu_utilization", value=85.0, timestamp=datetime.now()),
            MagicMock(metric_name="memory_utilization", value=80.0, timestamp=datetime.now())
        ]
        
        await predictive_engine_with_alerts.initialize()
        risk_assessment = await predictive_engine_with_alerts.generate_risk_assessment()
        
        # Verify service-specific alerts
        service_alerts = [alert for alert in mock_alert_manager.generated_alerts 
                         if alert["service_name"] != "SYSTEM"]
        
        # Should have alerts for high-risk services
        assert len(service_alerts) >= len(risk_assessment.high_risk_services)
    
    async def test_predicted_failure_alerts(self, predictive_engine_with_alerts, mock_alert_manager):
        """Test alerts for high-probability predicted failures."""
        # Create a risk assessment with high-probability predictions
        high_prob_prediction = FailurePrediction(
            service_name="test_service",
            probability=0.85,
            confidence=0.8,
            time_frame="immediate",
            potential_impact=ImpactLevelEnum.CRITICAL,
            affected_services=["dependent_service"],
            evidence={"high_error_rate": True},
            recommended_actions=["Restart service"]
        )
        
        risk_assessment = RiskAssessment(
            overall_risk_level=RiskLevel.HIGH,
            high_risk_services=["test_service"],
            predicted_failures=[high_prob_prediction],
            risk_factors={"high_error_rate": 0.85},
            recommended_actions=["Monitor closely"],
            confidence=0.8
        )
        
        # Generate alerts for this risk assessment
        await predictive_engine_with_alerts._generate_risk_alerts(risk_assessment)
        
        # Should generate prediction alert
        prediction_alerts = [alert for alert in mock_alert_manager.generated_alerts 
                           if alert["failure_context"].failure_type == FailureTypeEnum.PREDICTED_FAILURE]
        assert len(prediction_alerts) > 0
        assert prediction_alerts[0]["service_name"] == "test_service"
    
    async def test_no_alerts_without_alert_manager(self, mock_dependency_manager, mock_metrics_collector):
        """Test that no alerts are generated when alert manager is not provided."""
        # Create engine without alert manager
        engine = PredictiveAnalysisEngine(
            dependency_manager=mock_dependency_manager,
            metrics_collector=mock_metrics_collector,
            alert_manager=None
        )
        
        await engine.initialize()
        risk_assessment = await engine.generate_risk_assessment()
        
        # Should complete without errors even without alert manager
        assert isinstance(risk_assessment, RiskAssessment)
    
    async def test_enhanced_confidence_calculation(self, predictive_engine_with_alerts):
        """Test enhanced confidence level calculations."""
        # Test with comprehensive health metrics
        health_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=2.5,
            response_time_trend=0.1,
            error_rate=0.03,
            error_rate_trend=0.05,
            resource_utilization={"cpu": 0.7, "memory": 0.6},
            dependency_failures=1,
            consecutive_failures=0,
            last_failure_time=datetime.now() - timedelta(minutes=30),
            uptime_percentage=0.97
        )
        
        warning_signs = ["Elevated response time", "Moderate error rate", "Recent failure"]
        
        confidence = await predictive_engine_with_alerts._calculate_analysis_confidence(
            health_metrics, warning_signs
        )
        
        # Should have reasonable confidence with good data
        assert 0.1 <= confidence <= 1.0
        assert confidence > 0.5  # Should be reasonably confident with this data
    
    async def test_data_quality_score_calculation(self, predictive_engine_with_alerts):
        """Test data quality score calculation."""
        # Test with complete data
        complete_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=1.5,
            response_time_trend=0.05,
            error_rate=0.02,
            error_rate_trend=0.01,
            resource_utilization={"cpu": 0.6, "memory": 0.7},
            dependency_failures=0,
            consecutive_failures=0,
            uptime_percentage=0.98
        )
        
        quality_score = await predictive_engine_with_alerts._calculate_data_quality_score(complete_metrics)
        assert quality_score > 0.8  # Should have high quality score
        
        # Test with incomplete data
        incomplete_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=0,  # Missing
            response_time_trend=0,
            error_rate=0,  # Missing
            error_rate_trend=0,
            resource_utilization={},  # Missing
            dependency_failures=0,
            consecutive_failures=0,
            uptime_percentage=0
        )
        
        quality_score_incomplete = await predictive_engine_with_alerts._calculate_data_quality_score(incomplete_metrics)
        assert quality_score_incomplete < quality_score  # Should have lower quality score
    
    async def test_metrics_consistency_bonus(self, predictive_engine_with_alerts):
        """Test metrics consistency bonus calculation."""
        # Test with consistent metrics
        consistent_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=3.5,  # High response time
            response_time_trend=0.1,  # Increasing
            error_rate=0.08,  # High error rate
            error_rate_trend=0.02,  # Increasing
            resource_utilization={"cpu": 0.85, "memory": 0.8},  # High utilization
            dependency_failures=0,
            consecutive_failures=1,
            uptime_percentage=0.92  # Consistent with error rate
        )
        
        consistency_bonus = await predictive_engine_with_alerts._calculate_metrics_consistency_bonus(consistent_metrics)
        assert consistency_bonus > 0  # Should get bonus for consistent metrics
        assert consistency_bonus <= 0.15  # Should be capped
    
    async def test_alert_error_handling(self, predictive_engine_with_alerts, mock_alert_manager):
        """Test error handling in alert generation."""
        # Make alert manager raise an exception
        mock_alert_manager.generate_alert = AsyncMock(side_effect=Exception("Alert system error"))
        
        risk_assessment = RiskAssessment(
            overall_risk_level=RiskLevel.CRITICAL,
            high_risk_services=["test_service"],
            predicted_failures=[],
            risk_factors={},
            recommended_actions=[],
            confidence=0.8
        )
        
        # Should handle alert errors gracefully
        await predictive_engine_with_alerts._generate_risk_alerts(risk_assessment)
        # Should not raise exception
    
    async def test_confidence_levels_in_predictions(self, predictive_engine_with_alerts, mock_metrics_collector):
        """Test that predictions include proper confidence levels."""
        # Set up metrics for prediction
        mock_metrics_collector.get_metrics.return_value = [
            MagicMock(metric_name="response_time", value=5.0, timestamp=datetime.now()),
            MagicMock(metric_name="error_rate", value=0.1, timestamp=datetime.now()),
            MagicMock(metric_name="cpu_utilization", value=80.0, timestamp=datetime.now())
        ]
        
        await predictive_engine_with_alerts.initialize()
        
        # Test service health analysis
        analysis = await predictive_engine_with_alerts.analyze_service_health("test_service")
        
        if analysis.get("status") == "analyzed":
            assert "confidence" in analysis
            assert 0.0 <= analysis["confidence"] <= 1.0
        
        # Test cascade failure prediction
        cascade_analysis = await predictive_engine_with_alerts.predict_cascade_failures("test_service")
        
        if "confidence" in cascade_analysis:
            assert 0.0 <= cascade_analysis["confidence"] <= 1.0
    
    async def test_recommended_actions_generation(self, predictive_engine_with_alerts):
        """Test generation of detailed recommended actions."""
        # Create risk assessment with various risk factors
        risk_assessment = RiskAssessment(
            overall_risk_level=RiskLevel.HIGH,
            high_risk_services=["service1", "service2"],
            predicted_failures=[
                FailurePrediction(
                    service_name="service1",
                    probability=0.85,
                    confidence=0.8,
                    time_frame="immediate",
                    potential_impact=ImpactLevelEnum.CRITICAL,
                    affected_services=["service3"],
                    evidence={},
                    recommended_actions=[]
                )
            ],
            risk_factors={"high_utilization": 0.9, "error_rate": 0.15},
            recommended_actions=[],
            confidence=0.8
        )
        
        actions = await predictive_engine_with_alerts.get_recommended_actions(risk_assessment)
        
        # Should generate multiple types of actions
        assert len(actions) > 0
        
        # Should have different priority levels
        priorities = {action["priority"] for action in actions}
        assert "high" in priorities
        
        # Should have different categories
        categories = {action["category"] for action in actions}
        assert len(categories) > 1
        
        # Actions should be sorted by priority
        priority_order = {"immediate": 0, "high": 1, "medium": 2, "low": 3}
        for i in range(len(actions) - 1):
            current_priority = priority_order.get(actions[i]["priority"], 4)
            next_priority = priority_order.get(actions[i + 1]["priority"], 4)
            assert current_priority <= next_priority
    
    async def test_risk_assessment_to_dict(self):
        """Test RiskAssessment to_dict conversion includes all required fields."""
        prediction = FailurePrediction(
            service_name="test_service",
            probability=0.7,
            confidence=0.8,
            time_frame="next_hour",
            potential_impact=ImpactLevelEnum.DEGRADED,
            affected_services=["dependent_service"],
            evidence={"test": "evidence"},
            recommended_actions=["Test action"]
        )
        
        risk_assessment = RiskAssessment(
            overall_risk_level=RiskLevel.MODERATE,
            high_risk_services=["service1"],
            predicted_failures=[prediction],
            risk_factors={"test_factor": 0.6},
            recommended_actions=["Test recommendation"],
            confidence=0.75
        )
        
        result_dict = risk_assessment.to_dict()
        
        # Verify all required fields are present
        assert "overall_risk_level" in result_dict
        assert "high_risk_services" in result_dict
        assert "predicted_failures" in result_dict
        assert "risk_factors" in result_dict
        assert "recommended_actions" in result_dict
        assert "assessment_time" in result_dict
        assert "confidence" in result_dict
        
        # Verify data types and values
        assert result_dict["overall_risk_level"] == "moderate"
        assert result_dict["high_risk_services"] == ["service1"]
        assert len(result_dict["predicted_failures"]) == 1
        assert result_dict["confidence"] == 0.75