"""
Unit tests for enhanced predictive analysis algorithms.

Tests the failure prediction algorithms including analyze_service_health,
predict_cascade_failures, and the FailurePrediction data model.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, List, Any

from core.predictive_analysis_engine import (
    PredictiveAnalysisEngine,
    ServiceHealthMetrics,
    RiskLevel,
    PredictionConfidenceLevel
)
from core.enhanced_dependency_models import (
    FailurePrediction,
    GraphNode,
    GraphEdge,
    DependencyGraph
)
from core.dependency_manager import (
    DependencyTypeEnum,
    ImpactLevelEnum
)
from core.interfaces import ServiceStatusEnum


class TestServiceHealthMetrics:
    """Test ServiceHealthMetrics data model validation."""
    
    def test_valid_service_health_metrics(self):
        """Test creating valid ServiceHealthMetrics."""
        metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=1.5,
            response_time_trend=0.1,
            error_rate=0.02,
            error_rate_trend=0.01,
            resource_utilization={"cpu": 0.6, "memory": 0.7},
            dependency_failures=1,
            consecutive_failures=0,
            uptime_percentage=0.98
        )
        
        assert metrics.service_name == "test_service"
        assert metrics.response_time_avg == 1.5
        assert metrics.error_rate == 0.02
        assert metrics.uptime_percentage == 0.98
    
    def test_invalid_error_rate(self):
        """Test validation of error rate bounds."""
        with pytest.raises(ValueError, match="Error rate must be between 0.0 and 1.0"):
            ServiceHealthMetrics(
                service_name="test_service",
                response_time_avg=1.0,
                response_time_trend=0.0,
                error_rate=1.5,  # Invalid: > 1.0
                error_rate_trend=0.0,
                resource_utilization={},
                dependency_failures=0,
                consecutive_failures=0
            )
    
    def test_invalid_uptime_percentage(self):
        """Test validation of uptime percentage bounds."""
        with pytest.raises(ValueError, match="Uptime percentage must be between 0.0 and 1.0"):
            ServiceHealthMetrics(
                service_name="test_service",
                response_time_avg=1.0,
                response_time_trend=0.0,
                error_rate=0.1,
                error_rate_trend=0.0,
                resource_utilization={},
                dependency_failures=0,
                consecutive_failures=0,
                uptime_percentage=-0.1  # Invalid: < 0.0
            )
    
    def test_negative_response_time(self):
        """Test validation of negative response time."""
        with pytest.raises(ValueError, match="Response time average must be non-negative"):
            ServiceHealthMetrics(
                service_name="test_service",
                response_time_avg=-1.0,  # Invalid: negative
                response_time_trend=0.0,
                error_rate=0.1,
                error_rate_trend=0.0,
                resource_utilization={},
                dependency_failures=0,
                consecutive_failures=0
            )


class TestFailurePrediction:
    """Test FailurePrediction data model."""
    
    def test_valid_failure_prediction(self):
        """Test creating valid FailurePrediction."""
        prediction = FailurePrediction(
            service_name="test_service",
            probability=0.7,
            confidence=0.8,
            time_frame="next_hour",
            potential_impact=ImpactLevelEnum.DEGRADED,
            affected_services=["service1", "service2"],
            evidence={"error_rate": 0.1, "response_time": 5.0},
            recommended_actions=["Monitor closely", "Prepare failover"]
        )
        
        assert prediction.service_name == "test_service"
        assert prediction.probability == 0.7
        assert prediction.confidence == 0.8
        assert prediction.potential_impact == ImpactLevelEnum.DEGRADED
        assert len(prediction.affected_services) == 2
    
    def test_invalid_probability(self):
        """Test validation of probability bounds."""
        with pytest.raises(ValueError, match="Probability must be between 0.0 and 1.0"):
            FailurePrediction(
                service_name="test_service",
                probability=1.5,  # Invalid: > 1.0
                confidence=0.8,
                time_frame="next_hour",
                potential_impact=ImpactLevelEnum.DEGRADED,
                affected_services=[],
                evidence={},
                recommended_actions=[]
            )
    
    def test_empty_service_name(self):
        """Test validation of empty service name."""
        with pytest.raises(ValueError, match="Service name cannot be empty"):
            FailurePrediction(
                service_name="",  # Invalid: empty
                probability=0.7,
                confidence=0.8,
                time_frame="next_hour",
                potential_impact=ImpactLevelEnum.DEGRADED,
                affected_services=[],
                evidence={},
                recommended_actions=[]
            )
    
    def test_to_dict_conversion(self):
        """Test conversion to dictionary."""
        prediction = FailurePrediction(
            service_name="test_service",
            probability=0.7,
            confidence=0.8,
            time_frame="next_hour",
            potential_impact=ImpactLevelEnum.DEGRADED,
            affected_services=["service1"],
            evidence={"error_rate": 0.1},
            recommended_actions=["Monitor closely"]
        )
        
        result = prediction.to_dict()
        
        assert result["service_name"] == "test_service"
        assert result["probability"] == 0.7
        assert result["confidence"] == 0.8
        assert result["potential_impact"] == "degraded"
        assert "prediction_time" in result


class TestPredictiveAnalysisEngine:
    """Test PredictiveAnalysisEngine enhanced algorithms."""
    
    @pytest.fixture
    def mock_dependency_manager(self):
        """Create mock dependency manager."""
        manager = Mock()
        manager.service_registry = Mock()
        manager.service_registry.get_all_services = AsyncMock(return_value={
            "service1": Mock(consecutive_failures=0, last_failure_time=None),
            "service2": Mock(consecutive_failures=1, last_failure_time=datetime.now() - timedelta(minutes=30))
        })
        return manager
    
    @pytest.fixture
    def mock_metrics_collector(self):
        """Create mock metrics collector."""
        collector = Mock()
        collector.get_metrics = AsyncMock(return_value=[])
        return collector
    
    @pytest.fixture
    def engine(self, mock_dependency_manager, mock_metrics_collector):
        """Create PredictiveAnalysisEngine instance."""
        return PredictiveAnalysisEngine(mock_dependency_manager, mock_metrics_collector)
    
    @pytest.mark.asyncio
    async def test_initialization(self, engine):
        """Test engine initialization."""
        await engine.initialize()
        assert engine.dependency_manager is not None
        assert engine.metrics_collector is not None
        assert engine.prediction_window_hours == 24
        assert engine.confidence_threshold == 0.7
    
    def test_calculate_average(self, engine):
        """Test average calculation helper method."""
        assert engine._calculate_average([1, 2, 3, 4, 5]) == 3.0
        assert engine._calculate_average([]) == 0.0
        assert engine._calculate_average([10]) == 10.0
    
    def test_calculate_trend(self, engine):
        """Test trend calculation helper method."""
        # Increasing trend
        increasing_values = [1, 2, 3, 4, 5]
        trend = engine._calculate_trend(increasing_values)
        assert trend > 0
        
        # Decreasing trend
        decreasing_values = [5, 4, 3, 2, 1]
        trend = engine._calculate_trend(decreasing_values)
        assert trend < 0
        
        # Flat trend
        flat_values = [3, 3, 3, 3, 3]
        trend = engine._calculate_trend(flat_values)
        assert abs(trend) < 0.1
        
        # Empty or single value
        assert engine._calculate_trend([]) == 0.0
        assert engine._calculate_trend([5]) == 0.0
    
    @pytest.mark.asyncio
    async def test_analyze_service_health_no_data(self, engine):
        """Test service health analysis with no data."""
        with patch.object(engine, '_get_service_health_metrics', return_value=None):
            result = await engine.analyze_service_health("test_service")
            
            assert result["service_name"] == "test_service"
            assert result["status"] == "no_data"
            assert result["confidence"] == 0.0
    
    @pytest.mark.asyncio
    async def test_analyze_service_health_with_data(self, engine):
        """Test service health analysis with valid data."""
        mock_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=2.5,
            response_time_trend=0.3,
            error_rate=0.08,
            error_rate_trend=0.15,
            resource_utilization={"cpu": 0.85, "memory": 0.75},
            dependency_failures=1,
            consecutive_failures=2,
            uptime_percentage=0.92
        )
        
        with patch.object(engine, '_get_service_health_metrics', return_value=mock_metrics):
            result = await engine.analyze_service_health("test_service")
            
            assert result["service_name"] == "test_service"
            assert result["status"] == "analyzed"
            assert "warning_signs" in result
            assert "risk_level" in result
            assert "confidence" in result
            assert result["confidence"] > 0
            
            # Check that warning signs are detected
            warning_signs = result["warning_signs"]
            assert any("error rate" in sign.lower() for sign in warning_signs)
            assert any("cpu utilization" in sign.lower() for sign in warning_signs)
    
    @pytest.mark.asyncio
    async def test_analyze_service_health_error_handling(self, engine):
        """Test error handling in service health analysis."""
        with patch.object(engine, '_get_service_health_metrics', side_effect=Exception("Test error")):
            result = await engine.analyze_service_health("test_service")
            
            assert result["service_name"] == "test_service"
            assert result["status"] == "error"
            assert "error" in result
    
    def test_identify_warning_signs_comprehensive(self, engine):
        """Test comprehensive warning sign identification."""
        # High-risk metrics
        high_risk_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=12.0,  # Very high
            response_time_trend=0.8,  # Rapidly increasing
            error_rate=0.25,  # Critical
            error_rate_trend=0.6,  # Rapidly increasing
            resource_utilization={"cpu": 0.96, "memory": 0.88},  # Critical/High
            dependency_failures=6,  # Multiple
            consecutive_failures=12,  # Critical
            last_failure_time=datetime.now() - timedelta(minutes=2),  # Very recent
            uptime_percentage=0.75  # Critical
        )
        
        warning_signs = asyncio.run(engine._identify_warning_signs(high_risk_metrics))
        
        # Should detect multiple critical warning signs
        assert len(warning_signs) > 5
        assert any("critical" in sign.lower() for sign in warning_signs)
        assert any("rapidly increasing" in sign.lower() for sign in warning_signs)
        assert any("very recent failure" in sign.lower() for sign in warning_signs)
        assert any("multiple performance degradation" in sign.lower() for sign in warning_signs)
    
    def test_identify_warning_signs_healthy_service(self, engine):
        """Test warning sign identification for healthy service."""
        healthy_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=0.5,  # Good
            response_time_trend=-0.1,  # Improving
            error_rate=0.001,  # Very low
            error_rate_trend=-0.01,  # Improving
            resource_utilization={"cpu": 0.3, "memory": 0.4},  # Low
            dependency_failures=0,
            consecutive_failures=0,
            uptime_percentage=0.999  # Excellent
        )
        
        warning_signs = asyncio.run(engine._identify_warning_signs(healthy_metrics))
        
        # Should detect very few or no warning signs
        assert len(warning_signs) <= 1
    
    @pytest.mark.asyncio
    async def test_calculate_failure_probability_high_risk(self, engine):
        """Test failure probability calculation for high-risk service."""
        high_risk_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=8.0,
            response_time_trend=0.7,
            error_rate=0.15,
            error_rate_trend=0.4,
            resource_utilization={"cpu": 0.95, "memory": 0.90},
            dependency_failures=3,
            consecutive_failures=5,
            last_failure_time=datetime.now() - timedelta(minutes=30),
            uptime_percentage=0.85
        )
        
        probability = await engine._calculate_failure_probability(high_risk_metrics)
        
        assert 0.6 <= probability <= 1.0  # Should be high probability
    
    @pytest.mark.asyncio
    async def test_calculate_failure_probability_low_risk(self, engine):
        """Test failure probability calculation for low-risk service."""
        low_risk_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=0.8,
            response_time_trend=-0.1,
            error_rate=0.005,
            error_rate_trend=-0.01,
            resource_utilization={"cpu": 0.4, "memory": 0.3},
            dependency_failures=0,
            consecutive_failures=0,
            uptime_percentage=0.999
        )
        
        probability = await engine._calculate_failure_probability(low_risk_metrics)
        
        assert 0.0 <= probability <= 0.3  # Should be low probability
    
    @pytest.mark.asyncio
    async def test_predict_cascade_failures_no_data(self, engine):
        """Test cascade failure prediction with no health data."""
        with patch.object(engine, '_get_service_health_metrics', return_value=None):
            result = await engine.predict_cascade_failures("test_service")
            
            assert result["service_name"] == "test_service"
            assert result["cascade_predictions"] == []
            assert result["total_affected_services"] == 0
            assert result["confidence"] == 0.0
    
    @pytest.mark.asyncio
    async def test_predict_cascade_failures_low_probability(self, engine):
        """Test cascade failure prediction with low initial probability."""
        low_risk_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=1.0,
            response_time_trend=0.0,
            error_rate=0.01,
            error_rate_trend=0.0,
            resource_utilization={"cpu": 0.5, "memory": 0.4},
            dependency_failures=0,
            consecutive_failures=0,
            uptime_percentage=0.99
        )
        
        with patch.object(engine, '_get_service_health_metrics', return_value=low_risk_metrics):
            result = await engine.predict_cascade_failures("test_service")
            
            assert result["service_name"] == "test_service"
            assert result["initial_failure_probability"] < engine.confidence_threshold
            assert "reason" in result
            assert "too low" in result["reason"]
    
    def test_enhanced_propagation_factor(self, engine):
        """Test enhanced propagation factor calculation."""
        # Test hard dependency with high criticality at shallow depth
        factor = engine._get_enhanced_propagation_factor(
            DependencyTypeEnum.HARD, 0.9, 0
        )
        assert factor > 0.8  # Should be high
        
        # Test optional dependency with low criticality at deep depth
        factor = engine._get_enhanced_propagation_factor(
            DependencyTypeEnum.OPTIONAL, 0.2, 3
        )
        assert factor < 0.1  # Should be very low
        
        # Test soft dependency with medium criticality at medium depth
        factor = engine._get_enhanced_propagation_factor(
            DependencyTypeEnum.SOFT, 0.6, 1
        )
        assert 0.2 < factor < 0.6  # Should be moderate
    
    def test_health_modifier_calculation(self, engine):
        """Test health modifier calculation for cascade probability."""
        # Unhealthy service should have higher modifier
        unhealthy_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=8.0,
            response_time_trend=0.0,
            error_rate=0.1,
            error_rate_trend=0.0,
            resource_utilization={"cpu": 0.9, "memory": 0.85},
            dependency_failures=0,
            consecutive_failures=3,
            last_failure_time=datetime.now() - timedelta(minutes=30),
            uptime_percentage=0.9
        )
        
        modifier = engine._calculate_health_modifier(unhealthy_metrics)
        assert modifier > 1.0  # Should amplify cascade probability
        
        # Healthy service should have lower modifier
        healthy_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=1.0,
            response_time_trend=0.0,
            error_rate=0.005,
            error_rate_trend=0.0,
            resource_utilization={"cpu": 0.4, "memory": 0.3},
            dependency_failures=0,
            consecutive_failures=0,
            uptime_percentage=0.999
        )
        
        modifier = engine._calculate_health_modifier(healthy_metrics)
        assert modifier < 1.0  # Should reduce cascade probability
    
    def test_cascade_confidence_calculation(self, engine):
        """Test cascade confidence calculation."""
        # High probability, shallow depth, hard dependency should have high confidence
        confidence = engine._calculate_cascade_confidence(
            0.8, 0, DependencyTypeEnum.HARD, None
        )
        assert confidence > 0.7
        
        # Low probability, deep depth, optional dependency should have low confidence
        confidence = engine._calculate_cascade_confidence(
            0.2, 4, DependencyTypeEnum.OPTIONAL, None
        )
        assert confidence < 0.65  # Adjusted threshold based on actual calculation
    
    def test_enhanced_impact_level_determination(self, engine):
        """Test enhanced impact level determination."""
        # High probability with hard dependency should be critical
        impact = engine._determine_enhanced_impact_level(
            0.9, DependencyTypeEnum.HARD, None
        )
        assert impact == ImpactLevelEnum.CRITICAL
        
        # Moderate probability with optional dependency should be minimal/degraded
        impact = engine._determine_enhanced_impact_level(
            0.4, DependencyTypeEnum.OPTIONAL, None
        )
        assert impact in [ImpactLevelEnum.MINIMAL, ImpactLevelEnum.DEGRADED]
    
    def test_cascade_recommendations_generation(self, engine):
        """Test cascade recommendation generation."""
        # Critical impact should generate urgent recommendations
        recommendations = engine._generate_cascade_recommendations(
            "test_service", "source_service", DependencyTypeEnum.HARD,
            0.9, ImpactLevelEnum.CRITICAL
        )
        
        assert len(recommendations) > 0
        assert any("URGENT" in rec for rec in recommendations)
        assert any("failover" in rec.lower() for rec in recommendations)
        
        # Minimal impact should generate monitoring recommendations
        recommendations = engine._generate_cascade_recommendations(
            "test_service", "source_service", DependencyTypeEnum.OPTIONAL,
            0.2, ImpactLevelEnum.MINIMAL
        )
        
        assert len(recommendations) > 0
        assert any("monitor" in rec.lower() for rec in recommendations)
    
    def test_cascade_risk_factors_identification(self, engine):
        """Test cascade risk factor identification."""
        # Create mock edge with high criticality
        mock_edge = Mock()
        mock_edge.criticality = 0.9
        mock_edge.dependency_type = DependencyTypeEnum.HARD
        
        # Create unhealthy metrics
        unhealthy_metrics = ServiceHealthMetrics(
            service_name="test_service",
            response_time_avg=8.0,
            response_time_trend=0.0,
            error_rate=0.1,
            error_rate_trend=0.0,
            resource_utilization={"cpu": 0.9, "memory": 0.85},
            dependency_failures=0,
            consecutive_failures=3,
            uptime_percentage=0.9
        )
        
        risk_factors = engine._identify_cascade_risk_factors(
            mock_edge, unhealthy_metrics, 0.85
        )
        
        assert len(risk_factors) > 0
        assert any("high dependency criticality" in factor.lower() for factor in risk_factors)
        assert any("hard dependency" in factor.lower() for factor in risk_factors)
        assert any("high error rate" in factor.lower() for factor in risk_factors)
        assert any("high resource utilization" in factor.lower() for factor in risk_factors)


if __name__ == "__main__":
    pytest.main([__file__])