"""
Unit tests for metrics collection system data models and validation functions.

This module provides comprehensive test coverage for MetricEntry, MetricSummary,
TrendAnalysis dataclasses and all validation functions.
"""

import pytest
from datetime import datetime, timedelta
from typing import Dict, Any, List

from services.health_monitoring_service.core.metrics_models import (
    MetricEntry,
    MetricSummary,
    TrendAnalysis,
    TrendDirection,
    MetricType,
    validate_service_name,
    validate_metric_name,
    validate_metric_value,
    validate_timestamp,
    validate_tags,
    validate_metadata,
    validate_metric_entry,
    validate_time_range,
    validate_percentiles,
    validate_metric_summary,
    validate_trend_strength,
    validate_confidence_score,
    validate_anomalies,
    validate_predictions,
    validate_trend_analysis,
    sanitize_metric_value,
    sanitize_tags,
)


class TestMetricEntry:
    """Test cases for MetricEntry dataclass."""
    
    def test_valid_metric_entry_creation(self):
        """Test creating a valid MetricEntry."""
        timestamp = datetime.utcnow()
        entry = MetricEntry(
            service_name="test_service",
            metric_name="cpu_usage",
            value=75.5,
            timestamp=timestamp,
            tags={"environment": "production", "region": "us-east-1"},
            metadata={"unit": "percentage", "source": "system_monitor"},
            metric_type=MetricType.GAUGE
        )
        
        assert entry.service_name == "test_service"
        assert entry.metric_name == "cpu_usage"
        assert entry.value == 75.5
        assert entry.timestamp == timestamp
        assert entry.tags == {"environment": "production", "region": "us-east-1"}
        assert entry.metadata == {"unit": "percentage", "source": "system_monitor"}
        assert entry.metric_type == MetricType.GAUGE
    
    def test_metric_entry_with_defaults(self):
        """Test MetricEntry with default values."""
        timestamp = datetime.utcnow()
        entry = MetricEntry(
            service_name="test_service",
            metric_name="request_count",
            value=100,
            timestamp=timestamp
        )
        
        assert entry.tags == {}
        assert entry.metadata == {}
        assert entry.metric_type == MetricType.GAUGE
    
    def test_metric_entry_validation_on_creation(self):
        """Test that validation is called during MetricEntry creation."""
        timestamp = datetime.utcnow()
        
        # Test invalid service name
        with pytest.raises(ValueError, match="Service name cannot be empty"):
            MetricEntry(
                service_name="",
                metric_name="test_metric",
                value=1.0,
                timestamp=timestamp
            )
    
    def test_metric_entry_with_different_value_types(self):
        """Test MetricEntry with different value types."""
        timestamp = datetime.utcnow()
        
        # Integer value
        entry_int = MetricEntry(
            service_name="test_service",
            metric_name="count",
            value=42,
            timestamp=timestamp,
            metric_type=MetricType.COUNTER
        )
        assert entry_int.value == 42
        
        # Float value
        entry_float = MetricEntry(
            service_name="test_service",
            metric_name="percentage",
            value=75.5,
            timestamp=timestamp
        )
        assert entry_float.value == 75.5
        
        # String value (allowed for GAUGE and other non-numeric types)
        entry_str = MetricEntry(
            service_name="test_service",
            metric_name="status",
            value="healthy",
            timestamp=timestamp,
            metric_type=MetricType.GAUGE  # GAUGE allows string values
        )
        assert entry_str.value == "healthy"


class TestMetricSummary:
    """Test cases for MetricSummary dataclass."""
    
    def test_valid_metric_summary_creation(self):
        """Test creating a valid MetricSummary."""
        start_time = datetime.utcnow() - timedelta(hours=1)
        end_time = datetime.utcnow()
        
        summary = MetricSummary(
            service_name="test_service",
            metric_name="response_time",
            time_range=(start_time, end_time),
            count=1000,
            mean=150.5,
            median=145.0,
            std_dev=25.3,
            percentiles={"p50": 145.0, "p95": 200.0, "p99": 250.0},
            min_value=50.0,
            max_value=300.0
        )
        
        assert summary.service_name == "test_service"
        assert summary.metric_name == "response_time"
        assert summary.time_range == (start_time, end_time)
        assert summary.count == 1000
        assert summary.mean == 150.5
        assert summary.median == 145.0
        assert summary.std_dev == 25.3
        assert summary.percentiles == {"p50": 145.0, "p95": 200.0, "p99": 250.0}
        assert summary.min_value == 50.0
        assert summary.max_value == 300.0
    
    def test_metric_summary_with_defaults(self):
        """Test MetricSummary with default values."""
        start_time = datetime.utcnow() - timedelta(hours=1)
        end_time = datetime.utcnow()
        
        summary = MetricSummary(
            service_name="test_service",
            metric_name="test_metric",
            time_range=(start_time, end_time),
            count=100,
            mean=50.0,
            median=45.0,
            std_dev=10.0
        )
        
        assert summary.percentiles == {}
        assert summary.min_value == 0.0
        assert summary.max_value == 0.0
    
    def test_metric_summary_validation_on_creation(self):
        """Test that validation is called during MetricSummary creation."""
        start_time = datetime.utcnow() - timedelta(hours=1)
        end_time = datetime.utcnow()
        
        # Test invalid count
        with pytest.raises(ValueError, match="Count must be a non-negative integer"):
            MetricSummary(
                service_name="test_service",
                metric_name="test_metric",
                time_range=(start_time, end_time),
                count=-1,
                mean=50.0,
                median=45.0,
                std_dev=10.0
            )


class TestTrendAnalysis:
    """Test cases for TrendAnalysis dataclass."""
    
    def test_valid_trend_analysis_creation(self):
        """Test creating a valid TrendAnalysis."""
        analysis_time = datetime.utcnow()
        anomaly_time = datetime.utcnow() - timedelta(minutes=30)
        prediction_time = datetime.utcnow() + timedelta(hours=1)
        
        analysis = TrendAnalysis(
            service_name="test_service",
            metric_name="cpu_usage",
            trend_direction=TrendDirection.INCREASING,
            trend_strength=0.75,
            seasonal_pattern={"period": "daily", "amplitude": 0.2},
            anomalies=[{
                "timestamp": anomaly_time,
                "value": 95.0,
                "severity": "high"
            }],
            predictions=[{
                "timestamp": prediction_time,
                "predicted_value": 80.0,
                "confidence": 0.85
            }],
            analysis_timestamp=analysis_time,
            confidence_score=0.9
        )
        
        assert analysis.service_name == "test_service"
        assert analysis.metric_name == "cpu_usage"
        assert analysis.trend_direction == TrendDirection.INCREASING
        assert analysis.trend_strength == 0.75
        assert analysis.seasonal_pattern == {"period": "daily", "amplitude": 0.2}
        assert len(analysis.anomalies) == 1
        assert len(analysis.predictions) == 1
        assert analysis.analysis_timestamp == analysis_time
        assert analysis.confidence_score == 0.9
    
    def test_trend_analysis_with_defaults(self):
        """Test TrendAnalysis with default values."""
        analysis = TrendAnalysis(
            service_name="test_service",
            metric_name="test_metric",
            trend_direction=TrendDirection.STABLE,
            trend_strength=0.5
        )
        
        assert analysis.seasonal_pattern is None
        assert analysis.anomalies == []
        assert analysis.predictions == []
        assert analysis.confidence_score == 0.0
        assert isinstance(analysis.analysis_timestamp, datetime)
    
    def test_trend_analysis_validation_on_creation(self):
        """Test that validation is called during TrendAnalysis creation."""
        # Test invalid trend strength
        with pytest.raises(ValueError, match="Trend strength must be between 0.0 and 1.0"):
            TrendAnalysis(
                service_name="test_service",
                metric_name="test_metric",
                trend_direction=TrendDirection.INCREASING,
                trend_strength=1.5
            )


class TestServiceNameValidation:
    """Test cases for service name validation."""
    
    def test_valid_service_names(self):
        """Test valid service name formats."""
        valid_names = [
            "test_service",
            "test-service",
            "TestService123",
            "service_1",
            "my-awesome-service",
            "a",
            "service123"
        ]
        
        for name in valid_names:
            validate_service_name(name)  # Should not raise
    
    def test_invalid_service_names(self):
        """Test invalid service name formats."""
        invalid_cases = [
            ("", "Service name cannot be empty"),
            ("   ", "Service name cannot be empty"),
            (123, "Service name must be a string"),
            (None, "Service name must be a string"),
            ("service with spaces", "can only contain alphanumeric"),
            ("service@domain", "can only contain alphanumeric"),
            ("service.name", "can only contain alphanumeric"),
            ("a" * 101, "cannot exceed 100 characters"),
        ]
        
        for invalid_name, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_service_name(invalid_name)


class TestMetricNameValidation:
    """Test cases for metric name validation."""
    
    def test_valid_metric_names(self):
        """Test valid metric name formats."""
        valid_names = [
            "cpu_usage",
            "memory-usage",
            "response.time",
            "request_count_per_second",
            "http.requests.total",
            "system.cpu.usage",
            "a",
            "metric123"
        ]
        
        for name in valid_names:
            validate_metric_name(name)  # Should not raise
    
    def test_invalid_metric_names(self):
        """Test invalid metric name formats."""
        invalid_cases = [
            ("", "Metric name cannot be empty"),
            ("   ", "Metric name cannot be empty"),
            (123, "Metric name must be a string"),
            (None, "Metric name must be a string"),
            ("metric with spaces", "can only contain alphanumeric"),
            ("metric@domain", "can only contain alphanumeric"),
            ("a" * 201, "cannot exceed 200 characters"),
        ]
        
        for invalid_name, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_metric_name(invalid_name)


class TestMetricValueValidation:
    """Test cases for metric value validation."""
    
    def test_valid_numeric_values(self):
        """Test valid numeric metric values."""
        valid_values = [
            (42, MetricType.COUNTER),
            (3.14, MetricType.GAUGE),
            (0, MetricType.COUNTER),
            (1000.5, MetricType.TIMER),
            (-5.5, MetricType.GAUGE),  # Negative allowed for gauge
        ]
        
        for value, metric_type in valid_values:
            validate_metric_value(value, metric_type)  # Should not raise
    
    def test_valid_string_values(self):
        """Test valid string metric values."""
        valid_values = [
            ("healthy", MetricType.GAUGE),
            ("error", MetricType.SUMMARY),
            ("processing", MetricType.HISTOGRAM),
            ("a" * 1000, MetricType.GAUGE),  # Max length
            ("42.5", MetricType.COUNTER),  # Numeric string for counter
            ("100", MetricType.TIMER),  # Numeric string for timer
        ]
        
        for value, metric_type in valid_values:
            validate_metric_value(value, metric_type)  # Should not raise
    
    def test_invalid_metric_values(self):
        """Test invalid metric values."""
        invalid_cases = [
            (None, MetricType.GAUGE, "Metric value cannot be None"),
            (-1, MetricType.COUNTER, "Counter metric values must be non-negative"),
            ("not_a_number", MetricType.COUNTER, "Metric value must be numeric"),
            ("-5", MetricType.COUNTER, "Counter metric values must be non-negative"),
            ("a" * 1001, MetricType.GAUGE, "String metric values cannot exceed 1000 characters"),
            ([], MetricType.GAUGE, "Metric value must be numeric or string"),
            ({}, MetricType.GAUGE, "Metric value must be numeric or string"),
        ]
        
        for value, metric_type, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_metric_value(value, metric_type)


class TestTimestampValidation:
    """Test cases for timestamp validation."""
    
    def test_valid_timestamps(self):
        """Test valid timestamp values."""
        now = datetime.utcnow()
        valid_timestamps = [
            now,
            now - timedelta(minutes=30),
            now - timedelta(days=30),
            now + timedelta(minutes=30),
        ]
        
        for timestamp in valid_timestamps:
            validate_timestamp(timestamp)  # Should not raise
    
    def test_invalid_timestamps(self):
        """Test invalid timestamp values."""
        now = datetime.utcnow()
        invalid_cases = [
            ("not_a_datetime", "Timestamp must be a datetime object"),
            (None, "Timestamp must be a datetime object"),
            (123456789, "Timestamp must be a datetime object"),
            (now + timedelta(hours=2), "cannot be more than 1 hour in the future"),
            (now - timedelta(days=400), "cannot be more than 1 year in the past"),
        ]
        
        for timestamp, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_timestamp(timestamp)


class TestTagsValidation:
    """Test cases for tags validation."""
    
    def test_valid_tags(self):
        """Test valid tags dictionaries."""
        valid_tags = [
            {},
            {"env": "prod"},
            {"environment": "production", "region": "us-east-1"},
            {"key_" + str(i): "value" for i in range(50)},  # Max tags
        ]
        
        for tags in valid_tags:
            validate_tags(tags)  # Should not raise
    
    def test_invalid_tags(self):
        """Test invalid tags dictionaries."""
        invalid_cases = [
            ("not_a_dict", "Tags must be a dictionary"),
            (None, "Tags must be a dictionary"),
            ({123: "value"}, "Tag keys and values must be strings"),
            ({"key": 123}, "Tag keys and values must be strings"),
            ({"": "value"}, "Tag keys cannot be empty"),
            ({"   ": "value"}, "Tag keys cannot be empty"),
            ({"a" * 101: "value"}, "Tag keys cannot exceed 100 characters"),
            ({"key": "a" * 501}, "Tag values cannot exceed 500 characters"),
            ({"key@invalid": "value"}, "Tag keys can only contain alphanumeric"),
            ({"key_" + str(i): "value" for i in range(51)}, "Cannot have more than 50 tags"),
        ]
        
        for tags, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_tags(tags)


class TestMetadataValidation:
    """Test cases for metadata validation."""
    
    def test_valid_metadata(self):
        """Test valid metadata dictionaries."""
        valid_metadata = [
            {},
            {"unit": "bytes"},
            {"source": "system", "version": "1.0"},
            {"key_" + str(i): "value" for i in range(20)},  # Max metadata entries
        ]
        
        for metadata in valid_metadata:
            validate_metadata(metadata)  # Should not raise
    
    def test_invalid_metadata(self):
        """Test invalid metadata dictionaries."""
        invalid_cases = [
            ("not_a_dict", "Metadata must be a dictionary"),
            (None, "Metadata must be a dictionary"),
            ({123: "value"}, "Metadata keys must be strings"),
            ({"": "value"}, "Metadata keys cannot be empty"),
            ({"   ": "value"}, "Metadata keys cannot be empty"),
            ({"a" * 101: "value"}, "Metadata keys cannot exceed 100 characters"),
            ({"key": "a" * 2001}, "String metadata values cannot exceed 2000 characters"),
            ({"key": {"nested": ["a"] * 2000}}, "Complex metadata values cannot exceed 5000 characters"),
            ({"key_" + str(i): "value" for i in range(21)}, "Cannot have more than 20 metadata entries"),
        ]
        
        for metadata, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_metadata(metadata)


class TestTimeRangeValidation:
    """Test cases for time range validation."""
    
    def test_valid_time_ranges(self):
        """Test valid time range tuples."""
        now = datetime.utcnow()
        valid_ranges = [
            (now - timedelta(hours=1), now),
            (now - timedelta(days=1), now - timedelta(hours=1)),
            (now - timedelta(minutes=30), now - timedelta(minutes=15)),
        ]
        
        for time_range in valid_ranges:
            validate_time_range(time_range)  # Should not raise
    
    def test_invalid_time_ranges(self):
        """Test invalid time range tuples."""
        now = datetime.utcnow()
        invalid_cases = [
            ("not_a_tuple", "Time range must be a tuple"),
            ((now,), "Time range must be a tuple of two datetime objects"),
            ((now, now, now), "Time range must be a tuple of two datetime objects"),
            (("not_datetime", now), "Time range values must be datetime objects"),
            ((now, "not_datetime"), "Time range values must be datetime objects"),
            ((now, now - timedelta(hours=1)), "Start time must be before end time"),
            ((now, now), "Start time must be before end time"),
        ]
        
        for time_range, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_time_range(time_range)


class TestPercentilesValidation:
    """Test cases for percentiles validation."""
    
    def test_valid_percentiles(self):
        """Test valid percentiles dictionaries."""
        valid_percentiles = [
            {},
            {"p50": 100.0},
            {"p50": 100.0, "p95": 200.0, "p99": 300.0},
            {"p75": 150, "p90": 180, "p99.9": 500},
        ]
        
        for percentiles in valid_percentiles:
            validate_percentiles(percentiles)  # Should not raise
    
    def test_invalid_percentiles(self):
        """Test invalid percentiles dictionaries."""
        invalid_cases = [
            ("not_a_dict", "Percentiles must be a dictionary"),
            ({123: 100.0}, "Percentile keys must be strings"),
            ({"invalid": 100.0}, "Invalid percentile key: invalid"),
            ({"p50": "not_numeric"}, "Percentile values must be numeric"),
        ]
        
        for percentiles, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_percentiles(percentiles)


class TestTrendStrengthValidation:
    """Test cases for trend strength validation."""
    
    def test_valid_trend_strengths(self):
        """Test valid trend strength values."""
        valid_strengths = [0.0, 0.5, 1.0, 0.25, 0.75]
        
        for strength in valid_strengths:
            validate_trend_strength(strength)  # Should not raise
    
    def test_invalid_trend_strengths(self):
        """Test invalid trend strength values."""
        invalid_cases = [
            ("not_numeric", "Trend strength must be numeric"),
            (-0.1, "Trend strength must be between 0.0 and 1.0"),
            (1.1, "Trend strength must be between 0.0 and 1.0"),
            (None, "Trend strength must be numeric"),
        ]
        
        for strength, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_trend_strength(strength)


class TestConfidenceScoreValidation:
    """Test cases for confidence score validation."""
    
    def test_valid_confidence_scores(self):
        """Test valid confidence score values."""
        valid_scores = [0.0, 0.5, 1.0, 0.25, 0.95]
        
        for score in valid_scores:
            validate_confidence_score(score)  # Should not raise
    
    def test_invalid_confidence_scores(self):
        """Test invalid confidence score values."""
        invalid_cases = [
            ("not_numeric", "Confidence score must be numeric"),
            (-0.1, "Confidence score must be between 0.0 and 1.0"),
            (1.1, "Confidence score must be between 0.0 and 1.0"),
            (None, "Confidence score must be numeric"),
        ]
        
        for score, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_confidence_score(score)


class TestAnomaliesValidation:
    """Test cases for anomalies validation."""
    
    def test_valid_anomalies(self):
        """Test valid anomalies lists."""
        timestamp = datetime.utcnow()
        valid_anomalies = [
            [],
            [{
                "timestamp": timestamp,
                "value": 95.0,
                "severity": "high"
            }],
            [{
                "timestamp": timestamp,
                "value": 95.0,
                "severity": "low"
            }, {
                "timestamp": timestamp,
                "value": 98.0,
                "severity": "critical"
            }],
        ]
        
        for anomalies in valid_anomalies:
            validate_anomalies(anomalies)  # Should not raise
    
    def test_invalid_anomalies(self):
        """Test invalid anomalies lists."""
        timestamp = datetime.utcnow()
        invalid_cases = [
            ("not_a_list", "Anomalies must be a list"),
            ([{"not": "complete"}], "must contain keys"),
            ([{
                "timestamp": "not_datetime",
                "value": 95.0,
                "severity": "high"
            }], "timestamp must be a datetime object"),
            ([{
                "timestamp": timestamp,
                "value": "not_numeric",
                "severity": "high"
            }], "value must be numeric"),
            ([{
                "timestamp": timestamp,
                "value": 95.0,
                "severity": "invalid"
            }], "severity must be one of"),
        ]
        
        for anomalies, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_anomalies(anomalies)


class TestPredictionsValidation:
    """Test cases for predictions validation."""
    
    def test_valid_predictions(self):
        """Test valid predictions lists."""
        timestamp = datetime.utcnow()
        valid_predictions = [
            [],
            [{
                "timestamp": timestamp,
                "predicted_value": 80.0,
                "confidence": 0.85
            }],
            [{
                "timestamp": timestamp,
                "predicted_value": 80.0,
                "confidence": 0.85
            }, {
                "timestamp": timestamp,
                "predicted_value": 75.0,
                "confidence": 0.90
            }],
        ]
        
        for predictions in valid_predictions:
            validate_predictions(predictions)  # Should not raise
    
    def test_invalid_predictions(self):
        """Test invalid predictions lists."""
        timestamp = datetime.utcnow()
        invalid_cases = [
            ("not_a_list", "Predictions must be a list"),
            ([{"not": "complete"}], "must contain keys"),
            ([{
                "timestamp": "not_datetime",
                "predicted_value": 80.0,
                "confidence": 0.85
            }], "timestamp must be a datetime object"),
            ([{
                "timestamp": timestamp,
                "predicted_value": "not_numeric",
                "confidence": 0.85
            }], "predicted_value must be numeric"),
            ([{
                "timestamp": timestamp,
                "predicted_value": 80.0,
                "confidence": 1.5
            }], "confidence must be between 0.0 and 1.0"),
        ]
        
        for predictions, expected_error in invalid_cases:
            with pytest.raises(ValueError, match=expected_error):
                validate_predictions(predictions)


class TestSanitizationFunctions:
    """Test cases for data sanitization functions."""
    
    def test_sanitize_metric_value(self):
        """Test metric value sanitization."""
        test_cases = [
            ("1234-5678-9012-3456", "[REDACTED]"),  # Credit card
            ("123-45-6789", "[REDACTED]"),  # SSN
            ("user@example.com", "[REDACTED]"),  # Email
            ("192.168.1.1", "[REDACTED]"),  # IP address
            ("normal value", "normal value"),  # Normal string
            (42, 42),  # Numeric value
            (3.14, 3.14),  # Float value
        ]
        
        for input_value, expected in test_cases:
            result = sanitize_metric_value(input_value)
            assert result == expected
    
    def test_sanitize_tags(self):
        """Test tags sanitization."""
        input_tags = {
            "environment": "production",
            "password": "secret123",
            "region": "us-east-1",
            "token": "abc123",
            "user_email": "user@example.com"
        }
        
        result = sanitize_tags(input_tags)
        
        assert result["environment"] == "production"
        assert result["password"] == "[REDACTED]"
        assert result["region"] == "us-east-1"
        assert result["token"] == "[REDACTED]"
        assert result["user_email"] == "[REDACTED]"


class TestIntegrationScenarios:
    """Integration test scenarios for complete data model workflows."""
    
    def test_complete_metric_entry_workflow(self):
        """Test complete workflow with MetricEntry."""
        timestamp = datetime.utcnow()
        
        # Create a valid metric entry
        entry = MetricEntry(
            service_name="web_service",
            metric_name="http.requests.total",
            value=1500,
            timestamp=timestamp,
            tags={"method": "GET", "status": "200"},
            metadata={"endpoint": "/api/users", "version": "1.0"},
            metric_type=MetricType.COUNTER
        )
        
        # Verify all fields are properly set and validated
        assert entry.service_name == "web_service"
        assert entry.metric_name == "http.requests.total"
        assert entry.value == 1500
        assert entry.timestamp == timestamp
        assert entry.tags == {"method": "GET", "status": "200"}
        assert entry.metadata == {"endpoint": "/api/users", "version": "1.0"}
        assert entry.metric_type == MetricType.COUNTER
    
    def test_complete_metric_summary_workflow(self):
        """Test complete workflow with MetricSummary."""
        start_time = datetime.utcnow() - timedelta(hours=1)
        end_time = datetime.utcnow()
        
        # Create a valid metric summary
        summary = MetricSummary(
            service_name="database_service",
            metric_name="query.duration",
            time_range=(start_time, end_time),
            count=5000,
            mean=125.5,
            median=120.0,
            std_dev=35.2,
            percentiles={"p50": 120.0, "p95": 200.0, "p99": 280.0},
            min_value=15.0,
            max_value=450.0
        )
        
        # Verify all fields are properly set and validated
        assert summary.service_name == "database_service"
        assert summary.metric_name == "query.duration"
        assert summary.time_range == (start_time, end_time)
        assert summary.count == 5000
        assert summary.mean == 125.5
        assert summary.median == 120.0
        assert summary.std_dev == 35.2
        assert summary.percentiles == {"p50": 120.0, "p95": 200.0, "p99": 280.0}
        assert summary.min_value == 15.0
        assert summary.max_value == 450.0
    
    def test_complete_trend_analysis_workflow(self):
        """Test complete workflow with TrendAnalysis."""
        analysis_time = datetime.utcnow()
        anomaly_time = datetime.utcnow() - timedelta(minutes=30)
        prediction_time = datetime.utcnow() + timedelta(hours=1)
        
        # Create a valid trend analysis
        analysis = TrendAnalysis(
            service_name="cache_service",
            metric_name="memory.usage",
            trend_direction=TrendDirection.INCREASING,
            trend_strength=0.85,
            seasonal_pattern={
                "period": "daily",
                "amplitude": 0.15,
                "phase": "morning_peak"
            },
            anomalies=[{
                "timestamp": anomaly_time,
                "value": 95.0,
                "severity": "high"
            }],
            predictions=[{
                "timestamp": prediction_time,
                "predicted_value": 88.0,
                "confidence": 0.92
            }],
            analysis_timestamp=analysis_time,
            confidence_score=0.88
        )
        
        # Verify all fields are properly set and validated
        assert analysis.service_name == "cache_service"
        assert analysis.metric_name == "memory.usage"
        assert analysis.trend_direction == TrendDirection.INCREASING
        assert analysis.trend_strength == 0.85
        assert analysis.seasonal_pattern["period"] == "daily"
        assert len(analysis.anomalies) == 1
        assert len(analysis.predictions) == 1
        assert analysis.analysis_timestamp == analysis_time
        assert analysis.confidence_score == 0.88