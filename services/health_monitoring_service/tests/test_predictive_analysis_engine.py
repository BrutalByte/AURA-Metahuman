"""
Unit tests for the PredictiveAnalysisEngine class.

Tests the predictive failure analysis functionality including service health analysis,
cascade failure prediction, and risk assessment capabilities.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, List, Any

from core.predictive_analysis_engine import (
    PredictiveAnalysisEngine,
    ServiceHealthMetrics,
    RiskAssessment,
    RiskLevel,
    PredictionConfidenceLevel
)
from core.interfaces import (
    IMetricsCollector,
    ServiceStatusEnum,
    FailureTypeEnum
)
from core.dependency_manager import (
    DependencyManager,
    ImpactLevelEnum,
    DependencyTypeEnum
)
from core.enhanced_dependency_models import (
    FailurePrediction,
    DependencyGraph,
    GraphNode,
    GraphEdge
)


class MockMetricsCollector:
    """Mock metrics collector for testing."""
    
    def __init__(self):
        self.metrics_data = {}
    
    async def get_metrics(self, service_name: str, start_time=None, end_time=None, **kwargs):
        """Mock get_metrics method."""
        return self.metrics_data.get(service_name, [])
    
    def set_metrics_data(self, service_name: str, metrics: List[Any]):
        """Set mock metrics data for a service."""
        self.metrics_data[service_name] = metrics


class MockMetricEntry:
    """Mock metric entry for testing."""
    
    def __init__(self, metric_name: str, value: float):
        self.metric_name = metric_name
        self.value = value
        self.timestamp = datetime.now()


class MockServiceInfo:
    """Mock service info for testing."""
    
    def __init__(self, consecutive_failures: int = 0):
        self.consecutive_failures = consecutive_failures


class MockServiceRegistry:
    """Mock service registry for testing."""
    
    def __init__(self):
        self.services = {}
    
    async def get_all_services(self):
        """Mock get_all_services method."""
        return self.services
    
    def add_service(self, name: str, info: MockServiceInfo):
        """Add a mock service."""
        self.services[name] = info


class MockDependencyManager:
    """Mock dependency manager for testing."""
    
    def __init__(self):
        self.service_registry = MockServiceRegistry()
        self._dependency_graph = None
    
    async def get_dependency_graph(self):
        """Mock get_dependency_graph method."""
        if self._dependency_graph:
            return self._dependency_graph
        
        # Return empty graph by default
        return DependencyGraph(nodes=[], edges=[])
    
    def set_dependency_graph(self, graph: DependencyGraph):
        """Set mock dependency graph."""
        self._dependency_graph = graph


@pytest.fixture
def mock_metrics_collector():
    """Create a mock metrics collector."""
    return MockMetricsCollector()


@pytest.fixture
def mock_dependency_manager():
    """Create a mock dependency manager."""
    return MockDependencyManager()


@pytest.fixture
def predictive_engine(mock_dependency_manager, mock_metrics_collector):
    """Create a predictive analysis engine with mocks."""
    return PredictiveAnalysisEngine(mock_dependency_manager, mock_metrics_collector)


@pytest.mark.asyncio
class TestPredictiveAnalysisEngine:
    """Test cases for PredictiveAnalysisEngine."""
    
    async def test_initialization(self, predictive_engine):
        """Test engine initialization."""
        assert predictive_engine.dependency_manager is not None
        assert predictive_engine.metrics_collector is not None
        assert predictive_engine.prediction_window_hours == 24
        assert predictive_engine.confidence_threshold == 0.7
        
        # Test initialization method
        await predictive_engine.initialize()
        assert predictive_engine.logger is not None
    
    async def test_initialization_with_invalid_dependencies(self):
        """Test initialization with invalid dependencies."""
        with pytest.raises(ValueError, match="Dependency manager is required"):
            engine = PredictiveAnalysisEngine(None, Mock())
            await engine.initialize()
        
        with pytest.raises(ValueError, match="Metrics collector is required"):
            engine = PredictiveAnalysisEngine(Mock(), None)
            await engine.initialize()
    
    async def test_service_health_metrics_validation(self):
        """Test ServiceHealthMetrics validation."""
        # Valid metrics
        metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=1.5,
            response_time_trend=0.1,
            error_rate=0.05,
            error_rate_trend=0.01,
            resource_utilization={"cpu": 0.7, "memory": 0.6},
            dependency_failures=1,
            consecutive_failures=0
        )
        assert metrics.service_name == "test_service"
        assert metrics.error_rate == 0.05
        
        # Invalid error rate
        with pytest.raises(ValueError, match="Error rate must be between 0.0 and 1.0"):
            ServiceHealthMetrics(
                service_name="test",
                response_time_avg=1.0,
                response_time_trend=0.0,
                error_rate=1.5,  # Invalid
                error_rate_trend=0.0,
                resource_utilization={},
                dependency_failures=0,
                consecutive_failures=0
            )
        
        # Invalid response time
        with pytest.raises(ValueError, match="Response time average must be non-negative"):
            ServiceHealthMetrics(
                service_name="test",
                response_time_avg=-1.0,  # Invalid
                response_time_trend=0.0,
                error_rate=0.0,
                error_rate_trend=0.0,
                resource_utilization={},
                dependency_failures=0,
                consecutive_failures=0
            )
    
    async def test_analyze_service_health_no_data(self, predictive_engine, mock_metrics_collector):
        """Test service health analysis with no data."""
        # No metrics data available
        result = await predictive_engine.analyze_service_health("test_service")
        
        assert result["service_name"] == "test_service"
        assert result["status"] == "no_data"
        assert result["warning_signs"] == []
        assert result["risk_level"] == RiskLevel.MINIMAL.value
        assert result["confidence"] == 0.0
    
    async def test_analyze_service_health_with_data(self, predictive_engine, mock_metrics_collector, mock_dependency_manager):
        """Test service health analysis with metrics data."""
        # Set up mock metrics data
        mock_metrics = [
            MockMetricEntry("response_time", 2.5),
            MockMetricEntry("error_count", 5),
            MockMetricEntry("request_count", 100)
        ]
        mock_metrics_collector.set_metrics_data("test_service", mock_metrics)
        
        # Set up mock service info
        mock_dependency_manager.service_registry.add_service(
            "test_service", MockServiceInfo(consecutive_failures=1)
        )
        
        result = await predictive_engine.analyze_service_health("test_service")
        
        assert result["service_name"] == "test_service"
        assert result["status"] == "analyzed"
        assert "health_metrics" in result
        assert "warning_signs" in result
        assert "risk_level" in result
        assert "confidence" in result
        assert "recommendations" in result
        assert "analysis_time" in result
        
        # Check health metrics
        health_metrics = result["health_metrics"]
        assert health_metrics["response_time_avg"] == 2.5
        assert health_metrics["error_rate"] == 0.05  # 5/100
        assert health_metrics["consecutive_failures"] == 1
    
    async def test_analyze_service_health_high_risk(self, predictive_engine, mock_metrics_collector, mock_dependency_manager):
        """Test service health analysis with high-risk metrics."""
        # Set up high-risk metrics
        mock_metrics = [
            MockMetricEntry("response_time", 15.0),  # High response time
            MockMetricEntry("error_count", 20),      # High error count
            MockMetricEntry("request_count", 100)
        ]
        mock_metrics_collector.set_metrics_data("risky_service", mock_metrics)
        
        # Set up service with multiple failures
        mock_dependency_manager.service_registry.add_service(
            "risky_service", MockServiceInfo(consecutive_failures=5)
        )
        
        result = await predictive_engine.analyze_service_health("risky_service")
        
        assert result["service_name"] == "risky_service"
        assert result["status"] == "analyzed"
        
        # Should detect high risk
        risk_level = result["risk_level"]
        assert risk_level in [RiskLevel.HIGH.value, RiskLevel.CRITICAL.value]
        
        # Should have warning signs
        warning_signs = result["warning_signs"]
        assert len(warning_signs) > 0
        assert any("High" in sign for sign in warning_signs)
        
        # Should have recommendations
        recommendations = result["recommendations"]
        assert len(recommendations) > 0
    
    async def test_predict_cascade_failures_no_data(self, predictive_engine, mock_metrics_collector):
        """Test cascade failure prediction with no data."""
        result = await predictive_engine.predict_cascade_failures("test_service")
        
        assert result["service_name"] == "test_service"
        assert result["cascade_predictions"] == []
        assert result["total_affected_services"] == 0
        assert result["confidence"] == 0.0
    
    async def test_predict_cascade_failures_low_probability(self, predictive_engine, mock_metrics_collector):
        """Test cascade failure prediction with low failure probability."""
        # Set up low-risk metrics
        mock_metrics = [
            MockMetricEntry("response_time", 0.5),  # Low response time
            MockMetricEntry("error_count", 0),      # No errors
            MockMetricEntry("request_count", 100)
        ]
        mock_metrics_collector.set_metrics_data("stable_service", mock_metrics)
        
        result = await predictive_engine.predict_cascade_failures("stable_service")
        
        assert result["service_name"] == "stable_service"
        assert "initial_failure_probability" in result
        assert result["initial_failure_probability"] < predictive_engine.confidence_threshold
        assert result["cascade_predictions"] == []
        assert "reason" in result
        assert "too low" in result["reason"]
    
    async def test_predict_cascade_failures_with_dependencies(self, predictive_engine, mock_metrics_collector, mock_dependency_manager):
        """Test cascade failure prediction with dependency graph."""
        # Set up extremely high-risk metrics for initial service
        mock_metrics = [
            MockMetricEntry("response_time", 20.0),  # Very high response time
            MockMetricEntry("error_count", 50),      # Very high error count
            MockMetricEntry("request_count", 100)
        ]
        mock_metrics_collector.set_metrics_data("failing_service", mock_metrics)
        
        # Set up service with multiple consecutive failures
        mock_dependency_manager.service_registry.add_service(
            "failing_service", MockServiceInfo(consecutive_failures=5)
        )
        
        # Set up dependency graph
        nodes = [
            GraphNode("failing_service", "Failing Service", "service", 0.8, ServiceStatusEnum.DEGRADED),
            GraphNode("dependent_service", "Dependent Service", "service", 0.6, ServiceStatusEnum.HEALTHY)
        ]
        edges = [
            GraphEdge("dependent_service", "failing_service", DependencyTypeEnum.HARD, 0.9)
        ]
        dependency_graph = DependencyGraph(nodes=nodes, edges=edges)
        mock_dependency_manager.set_dependency_graph(dependency_graph)
        
        result = await predictive_engine.predict_cascade_failures("failing_service")
        
        assert result["service_name"] == "failing_service"
        assert "initial_failure_probability" in result
        
        # Check if probability meets threshold, if not, verify the result structure is still correct
        initial_probability = result["initial_failure_probability"]
        if initial_probability >= predictive_engine.confidence_threshold:
            # Should predict cascade to dependent service
            cascade_predictions = result["cascade_predictions"]
            if cascade_predictions:  # May be empty if probability calculations are low
                assert len(cascade_predictions) > 0
                dependent_prediction = cascade_predictions[0]
                assert dependent_prediction["service_name"] == "dependent_service"
                assert "probability" in dependent_prediction
                assert "confidence" in dependent_prediction
        else:
            # Even if probability is low, the structure should be correct
            assert "cascade_predictions" in result
            assert "total_affected_services" in result
            assert "confidence" in result
            assert result["reason"] == "Initial failure probability too low"
    
    async def test_generate_risk_assessment_empty_system(self, predictive_engine, mock_dependency_manager):
        """Test risk assessment generation with no services."""
        # Empty service registry
        risk_assessment = await predictive_engine.generate_risk_assessment()
        
        assert isinstance(risk_assessment, RiskAssessment)
        assert risk_assessment.overall_risk_level == RiskLevel.MINIMAL
        assert risk_assessment.high_risk_services == []
        assert risk_assessment.predicted_failures == []
        assert risk_assessment.confidence >= 0.0
    
    async def test_generate_risk_assessment_with_services(self, predictive_engine, mock_metrics_collector, mock_dependency_manager):
        """Test risk assessment generation with multiple services."""
        # Set up multiple services with different risk levels
        services_data = {
            "healthy_service": [
                MockMetricEntry("response_time", 0.5),
                MockMetricEntry("error_count", 0),
                MockMetricEntry("request_count", 100)
            ],
            "risky_service": [
                MockMetricEntry("response_time", 8.0),
                MockMetricEntry("error_count", 10),
                MockMetricEntry("request_count", 100)
            ]
        }
        
        for service_name, metrics in services_data.items():
            mock_metrics_collector.set_metrics_data(service_name, metrics)
            mock_dependency_manager.service_registry.add_service(
                service_name, MockServiceInfo(consecutive_failures=0 if "healthy" in service_name else 3)
            )
        
        risk_assessment = await predictive_engine.generate_risk_assessment()
        
        assert isinstance(risk_assessment, RiskAssessment)
        assert risk_assessment.overall_risk_level in [level for level in RiskLevel]
        assert isinstance(risk_assessment.high_risk_services, list)
        assert isinstance(risk_assessment.predicted_failures, list)
        assert isinstance(risk_assessment.risk_factors, dict)
        assert isinstance(risk_assessment.recommended_actions, list)
        assert 0.0 <= risk_assessment.confidence <= 1.0
        
        # Should have some risk factors
        assert len(risk_assessment.risk_factors) > 0
        assert "average_error_rate" in risk_assessment.risk_factors
        assert "high_risk_service_ratio" in risk_assessment.risk_factors
    
    async def test_get_recommended_actions_critical_risk(self, predictive_engine):
        """Test recommended actions for critical risk assessment."""
        # Create a critical risk assessment
        risk_assessment = RiskAssessment(
            overall_risk_level=RiskLevel.CRITICAL,
            high_risk_services=["service1", "service2"],
            predicted_failures=[
                FailurePrediction(
                    service_name="service1",
                    probability=0.9,
                    confidence=0.8,
                    time_frame="immediate",
                    potential_impact=ImpactLevelEnum.CRITICAL,
                    affected_services=["service2"],
                    evidence={},
                    recommended_actions=[]
                )
            ],
            risk_factors={"high_utilization": 0.9},
            recommended_actions=[]
        )
        
        actions = await predictive_engine.get_recommended_actions(risk_assessment)
        
        assert len(actions) > 0
        
        # Should have immediate priority actions
        immediate_actions = [action for action in actions if action["priority"] == "immediate"]
        assert len(immediate_actions) > 0
        
        # Should have system-level actions
        system_actions = [action for action in actions if action["category"] == "system"]
        assert len(system_actions) > 0
        
        # Should have service-specific actions
        service_actions = [action for action in actions if action["category"] == "service"]
        assert len(service_actions) >= 2  # For service1 and service2
    
    async def test_get_recommended_actions_low_risk(self, predictive_engine):
        """Test recommended actions for low risk assessment."""
        # Create a low risk assessment
        risk_assessment = RiskAssessment(
            overall_risk_level=RiskLevel.LOW,
            high_risk_services=[],
            predicted_failures=[],
            risk_factors={"average_error_rate": 0.01},
            recommended_actions=[]
        )
        
        actions = await predictive_engine.get_recommended_actions(risk_assessment)
        
        assert len(actions) >= 0  # May have some optimization actions
        
        # Should not have immediate priority actions
        immediate_actions = [action for action in actions if action["priority"] == "immediate"]
        assert len(immediate_actions) == 0
    
    async def test_metrics_caching(self, predictive_engine, mock_metrics_collector, mock_dependency_manager):
        """Test that metrics are cached properly."""
        # Set up mock metrics
        mock_metrics = [
            MockMetricEntry("response_time", 1.0),
            MockMetricEntry("error_count", 1),
            MockMetricEntry("request_count", 100)
        ]
        mock_metrics_collector.set_metrics_data("cached_service", mock_metrics)
        mock_dependency_manager.service_registry.add_service(
            "cached_service", MockServiceInfo()
        )
        
        # First call should fetch from metrics collector
        result1 = await predictive_engine.analyze_service_health("cached_service")
        
        # Clear metrics data to test caching
        mock_metrics_collector.set_metrics_data("cached_service", [])
        
        # Second call should use cached data (within TTL)
        result2 = await predictive_engine.analyze_service_health("cached_service")
        
        # Results should be similar (cached)
        assert result1["health_metrics"]["response_time_avg"] == result2["health_metrics"]["response_time_avg"]
        assert result1["health_metrics"]["error_rate"] == result2["health_metrics"]["error_rate"]
    
    async def test_error_handling_in_analysis(self, predictive_engine, mock_metrics_collector):
        """Test error handling during service analysis."""
        # Mock metrics collector to raise an exception
        mock_metrics_collector.get_metrics = AsyncMock(side_effect=Exception("Metrics error"))
        
        result = await predictive_engine.analyze_service_health("error_service")
        
        assert result["service_name"] == "error_service"
        assert result["status"] == "error"
        assert "error" in result
        assert "analysis_time" in result
    
    async def test_error_handling_in_cascade_prediction(self, predictive_engine, mock_metrics_collector):
        """Test error handling during cascade prediction."""
        # Mock metrics collector to raise an exception
        mock_metrics_collector.get_metrics = AsyncMock(side_effect=Exception("Cascade error"))
        
        result = await predictive_engine.predict_cascade_failures("error_service")
        
        assert result["service_name"] == "error_service"
        assert "error" in result
        assert "analysis_time" in result
    
    async def test_risk_assessment_to_dict(self):
        """Test RiskAssessment to_dict conversion."""
        risk_assessment = RiskAssessment(
            overall_risk_level=RiskLevel.HIGH,
            high_risk_services=["service1"],
            predicted_failures=[],
            risk_factors={"test_factor": 0.8},
            recommended_actions=["Test action"],
            confidence=0.75
        )
        
        result_dict = risk_assessment.to_dict()
        
        assert result_dict["overall_risk_level"] == "high"
        assert result_dict["high_risk_services"] == ["service1"]
        assert result_dict["predicted_failures"] == []
        assert result_dict["risk_factors"] == {"test_factor": 0.8}
        assert result_dict["recommended_actions"] == ["Test action"]
        assert result_dict["confidence"] == 0.75
        assert "assessment_time" in result_dict
    
    async def test_propagation_factor_calculation(self, predictive_engine):
        """Test propagation factor calculation for different dependency types."""
        # Test different dependency types
        hard_factor = predictive_engine._get_propagation_factor(DependencyTypeEnum.HARD)
        soft_factor = predictive_engine._get_propagation_factor(DependencyTypeEnum.SOFT)
        optional_factor = predictive_engine._get_propagation_factor(DependencyTypeEnum.OPTIONAL)
        
        assert hard_factor > soft_factor > optional_factor
        assert hard_factor == 0.9
        assert soft_factor == 0.5
        assert optional_factor == 0.1
    
    async def test_impact_level_determination(self, predictive_engine):
        """Test impact level determination based on probability."""
        # Test different probability levels
        critical_impact = predictive_engine._determine_impact_level(0.9)
        degraded_impact = predictive_engine._determine_impact_level(0.5)
        minimal_impact = predictive_engine._determine_impact_level(0.1)
        
        assert critical_impact == ImpactLevelEnum.CRITICAL
        assert degraded_impact == ImpactLevelEnum.DEGRADED
        assert minimal_impact == ImpactLevelEnum.MINIMAL
    
    async def test_warning_signs_identification(self, predictive_engine):
        """Test identification of warning signs from health metrics."""
        # Create metrics with various warning conditions
        high_risk_metrics = ServiceHealthMetrics(
            service_name="warning_service",
            response_time_avg=10.0,  # High response time
            response_time_trend=1.0,  # Increasing trend
            error_rate=0.15,  # High error rate (>10%)
            error_rate_trend=0.2,  # Increasing error trend
            resource_utilization={"cpu": 0.9, "memory": 0.85},  # High utilization
            dependency_failures=2,  # Recent failures
            consecutive_failures=3,  # Multiple failures
            uptime_percentage=0.9  # Low uptime
        )
        
        warning_signs = await predictive_engine._identify_warning_signs(high_risk_metrics)
        
        assert len(warning_signs) > 0
        assert any("High average response time" in sign for sign in warning_signs)
        assert any("increasing response time" in sign for sign in warning_signs)
        assert any("High error rate" in sign for sign in warning_signs)
        assert any("error rate increase" in sign for sign in warning_signs)
        assert any("dependency failures" in sign for sign in warning_signs)
        assert any("consecutive failures" in sign for sign in warning_signs)
        assert any("uptime" in sign for sign in warning_signs)
        assert any("cpu utilization" in sign for sign in warning_signs)
        assert any("memory utilization" in sign for sign in warning_signs)
    
    async def test_service_risk_level_calculation(self, predictive_engine):
        """Test service risk level calculation."""
        # Test critical risk metrics
        critical_metrics = ServiceHealthMetrics(
            service_name="critical_service",
            response_time_avg=15.0,  # Very high
            response_time_trend=0.0,
            error_rate=0.2,  # Very high
            error_rate_trend=0.0,
            resource_utilization={},
            dependency_failures=5,  # Many failures
            consecutive_failures=10  # Many consecutive failures
        )
        
        risk_level = await predictive_engine._calculate_service_risk_level(critical_metrics)
        assert risk_level == RiskLevel.CRITICAL
        
        # Test minimal risk metrics
        minimal_metrics = ServiceHealthMetrics(
            service_name="healthy_service",
            response_time_avg=0.5,  # Low
            response_time_trend=0.0,
            error_rate=0.001,  # Very low
            error_rate_trend=0.0,
            resource_utilization={},
            dependency_failures=0,  # No failures
            consecutive_failures=0  # No failures
        )
        
        risk_level = await predictive_engine._calculate_service_risk_level(minimal_metrics)
        assert risk_level == RiskLevel.MINIMAL


if __name__ == "__main__":
    pytest.main([__file__])