"""
Metrics Collection System - Core Data Models

This module defines the core data structures for the metrics collection system,
including MetricEntry, MetricSummary, and TrendAnalysis dataclasses with
comprehensive validation functions.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Union, Tuple
from enum import Enum


class TrendDirection(Enum):
    """Enumeration for trend directions."""
    INCREASING = "increasing"
    DECREASING = "decreasing"
    STABLE = "stable"
    UNKNOWN = "unknown"


class MetricType(Enum):
    """Enumeration for metric types."""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"
    TIMER = "timer"


@dataclass
class MetricEntry:
    """
    Core data structure for individual metric entries.
    
    Represents a single metric data point collected from a service
    at a specific point in time.
    """
    service_name: str
    metric_name: str
    value: Union[float, int, str]
    timestamp: datetime
    tags: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    metric_type: MetricType = MetricType.GAUGE
    
    def __post_init__(self):
        """Validate the metric entry after initialization."""
        validate_metric_entry(self)


@dataclass
class MetricSummary:
    """
    Statistical summary of metrics over a time range.
    
    Provides aggregated statistics for a specific metric
    across a defined time period.
    """
    service_name: str
    metric_name: str
    time_range: Tuple[datetime, datetime]
    count: int
    mean: float
    median: float
    std_dev: float
    percentiles: Dict[str, float] = field(default_factory=dict)
    min_value: float = 0.0
    max_value: float = 0.0
    
    def __post_init__(self):
        """Validate the metric summary after initialization."""
        validate_metric_summary(self)


@dataclass
class TrendAnalysis:
    """
    Trend analysis results for a specific metric.
    
    Contains pattern recognition results, anomaly detection,
    and predictive insights for a metric over time.
    """
    service_name: str
    metric_name: str
    trend_direction: TrendDirection
    trend_strength: float  # 0.0 to 1.0
    seasonal_pattern: Optional[Dict[str, Any]] = None
    anomalies: List[Dict[str, Any]] = field(default_factory=list)
    predictions: List[Dict[str, Any]] = field(default_factory=list)
    analysis_timestamp: datetime = field(default_factory=datetime.utcnow)
    confidence_score: float = 0.0  # 0.0 to 1.0
    
    def __post_init__(self):
        """Validate the trend analysis after initialization."""
        validate_trend_analysis(self)


# Validation Functions

def validate_service_name(service_name: str) -> None:
    """
    Validate service name format and content.
    
    Args:
        service_name: The service name to validate
        
    Raises:
        ValueError: If service name is invalid
    """
    if not isinstance(service_name, str):
        raise ValueError("Service name must be a string")
    
    if not service_name or not service_name.strip():
        raise ValueError("Service name cannot be empty or whitespace")
    
    if len(service_name) > 100:
        raise ValueError("Service name cannot exceed 100 characters")
    
    # Service name should follow naming conventions (alphanumeric, underscores, hyphens)
    if not re.match(r'^[a-zA-Z0-9_-]+$', service_name):
        raise ValueError("Service name can only contain alphanumeric characters, underscores, and hyphens")


def validate_metric_name(metric_name: str) -> None:
    """
    Validate metric name format and content.
    
    Args:
        metric_name: The metric name to validate
        
    Raises:
        ValueError: If metric name is invalid
    """
    if not isinstance(metric_name, str):
        raise ValueError("Metric name must be a string")
    
    if not metric_name or not metric_name.strip():
        raise ValueError("Metric name cannot be empty or whitespace")
    
    if len(metric_name) > 200:
        raise ValueError("Metric name cannot exceed 200 characters")
    
    # Metric name should follow naming conventions
    if not re.match(r'^[a-zA-Z0-9_.-]+$', metric_name):
        raise ValueError("Metric name can only contain alphanumeric characters, underscores, dots, and hyphens")


def validate_metric_value(value: Union[float, int, str], metric_type: MetricType = MetricType.GAUGE) -> None:
    """
    Validate metric value based on type and constraints.
    
    Args:
        value: The metric value to validate
        metric_type: The type of metric for context-specific validation
        
    Raises:
        ValueError: If metric value is invalid
    """
    if value is None:
        raise ValueError("Metric value cannot be None")
    
    # String values should have reasonable length limits
    if isinstance(value, str):
        if len(value) > 1000:
            raise ValueError("String metric values cannot exceed 1000 characters")
        
        # For numeric metric types, try to convert string to number
        if metric_type in [MetricType.COUNTER, MetricType.TIMER]:
            try:
                numeric_value = float(value)
            except (ValueError, TypeError):
                raise ValueError(f"Metric value must be numeric for type {metric_type.value}")
            
            # Counter values should be non-negative
            if metric_type == MetricType.COUNTER and numeric_value < 0:
                raise ValueError("Counter metric values must be non-negative")
        
        # GAUGE and other types can accept string values
        return
    
    # For numeric values
    if isinstance(value, (int, float)):
        # Counter values should be non-negative
        if metric_type == MetricType.COUNTER and value < 0:
            raise ValueError("Counter metric values must be non-negative")
        return
    
    # If we get here, the value type is not supported
    raise ValueError("Metric value must be numeric or string")


def validate_timestamp(timestamp: datetime) -> None:
    """
    Validate timestamp format and constraints.
    
    Args:
        timestamp: The timestamp to validate
        
    Raises:
        ValueError: If timestamp is invalid
    """
    if not isinstance(timestamp, datetime):
        raise ValueError("Timestamp must be a datetime object")
    
    # Check if timestamp is not too far in the future (allow 1 hour buffer)
    now = datetime.utcnow()
    future_limit = now + timedelta(hours=1)
    if timestamp > future_limit:
        raise ValueError("Timestamp cannot be more than 1 hour in the future")
    
    # Check if timestamp is not too old (allow 1 year)
    past_limit = now - timedelta(days=365)
    if timestamp < past_limit:
        raise ValueError("Timestamp cannot be more than 1 year in the past")


def validate_tags(tags: Dict[str, str]) -> None:
    """
    Validate metric tags dictionary.
    
    Args:
        tags: The tags dictionary to validate
        
    Raises:
        ValueError: If tags are invalid
    """
    if not isinstance(tags, dict):
        raise ValueError("Tags must be a dictionary")
    
    if len(tags) > 50:
        raise ValueError("Cannot have more than 50 tags per metric")
    
    for key, value in tags.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise ValueError("Tag keys and values must be strings")
        
        if not key or not key.strip():
            raise ValueError("Tag keys cannot be empty or whitespace")
        
        if len(key) > 100:
            raise ValueError("Tag keys cannot exceed 100 characters")
        
        if len(value) > 500:
            raise ValueError("Tag values cannot exceed 500 characters")
        
        # Tag keys should follow naming conventions
        if not re.match(r'^[a-zA-Z0-9_.-]+$', key):
            raise ValueError("Tag keys can only contain alphanumeric characters, underscores, dots, and hyphens")


def validate_metadata(metadata: Dict[str, Any]) -> None:
    """
    Validate metric metadata dictionary.
    
    Args:
        metadata: The metadata dictionary to validate
        
    Raises:
        ValueError: If metadata is invalid
    """
    if not isinstance(metadata, dict):
        raise ValueError("Metadata must be a dictionary")
    
    if len(metadata) > 20:
        raise ValueError("Cannot have more than 20 metadata entries per metric")
    
    for key, value in metadata.items():
        if not isinstance(key, str):
            raise ValueError("Metadata keys must be strings")
        
        if not key or not key.strip():
            raise ValueError("Metadata keys cannot be empty or whitespace")
        
        if len(key) > 100:
            raise ValueError("Metadata keys cannot exceed 100 characters")
        
        # Validate metadata value size (prevent excessive memory usage)
        if isinstance(value, str) and len(value) > 2000:
            raise ValueError("String metadata values cannot exceed 2000 characters")
        elif isinstance(value, (list, dict)):
            serialized_length = len(str(value))
            if serialized_length > 5000:
                raise ValueError("Complex metadata values cannot exceed 5000 characters when serialized")


def validate_metric_entry(entry: MetricEntry, skip_expensive_checks: bool = False) -> None:
    """
    Comprehensive validation for MetricEntry instances.
    
    Args:
        entry: The MetricEntry to validate
        skip_expensive_checks: Skip expensive validations for performance
        
    Raises:
        ValueError: If any validation fails
    """
    if entry is None:
        raise ValueError("MetricEntry cannot be None")
    
    validate_service_name(entry.service_name)
    validate_metric_name(entry.metric_name)
    validate_metric_value(entry.value, entry.metric_type)
    
    if not skip_expensive_checks:
        validate_timestamp(entry.timestamp)
        validate_tags(entry.tags)
        validate_metadata(entry.metadata)
    
    if not isinstance(entry.metric_type, MetricType):
        raise ValueError("Metric type must be a MetricType enum value")


def validate_time_range(time_range: Tuple[datetime, datetime]) -> None:
    """
    Validate time range tuple.
    
    Args:
        time_range: Tuple of (start_time, end_time)
        
    Raises:
        ValueError: If time range is invalid
    """
    if not isinstance(time_range, tuple) or len(time_range) != 2:
        raise ValueError("Time range must be a tuple of two datetime objects")
    
    start_time, end_time = time_range
    
    if not isinstance(start_time, datetime) or not isinstance(end_time, datetime):
        raise ValueError("Time range values must be datetime objects")
    
    if start_time >= end_time:
        raise ValueError("Start time must be before end time")
    
    # Validate individual timestamps
    validate_timestamp(start_time)
    validate_timestamp(end_time)


def validate_percentiles(percentiles: Dict[str, float]) -> None:
    """
    Validate percentiles dictionary.
    
    Args:
        percentiles: Dictionary of percentile names to values
        
    Raises:
        ValueError: If percentiles are invalid
    """
    if not isinstance(percentiles, dict):
        raise ValueError("Percentiles must be a dictionary")
    
    valid_percentiles = {'p50', 'p75', 'p90', 'p95', 'p99', 'p99.9'}
    
    for key, value in percentiles.items():
        if not isinstance(key, str):
            raise ValueError("Percentile keys must be strings")
        
        if key not in valid_percentiles:
            raise ValueError(f"Invalid percentile key: {key}. Valid keys: {valid_percentiles}")
        
        if not isinstance(value, (int, float)):
            raise ValueError("Percentile values must be numeric")


def validate_metric_summary(summary: MetricSummary) -> None:
    """
    Comprehensive validation for MetricSummary instances.
    
    Args:
        summary: The MetricSummary to validate
        
    Raises:
        ValueError: If any validation fails
    """
    validate_service_name(summary.service_name)
    validate_metric_name(summary.metric_name)
    validate_time_range(summary.time_range)
    
    if not isinstance(summary.count, int) or summary.count < 0:
        raise ValueError("Count must be a non-negative integer")
    
    numeric_fields = ['mean', 'median', 'std_dev', 'min_value', 'max_value']
    for field_name in numeric_fields:
        value = getattr(summary, field_name)
        if not isinstance(value, (int, float)):
            raise ValueError(f"{field_name} must be numeric")
    
    if summary.std_dev < 0:
        raise ValueError("Standard deviation must be non-negative")
    
    if summary.min_value > summary.max_value:
        raise ValueError("Minimum value cannot be greater than maximum value")
    
    validate_percentiles(summary.percentiles)


def validate_trend_strength(strength: float) -> None:
    """
    Validate trend strength value.
    
    Args:
        strength: Trend strength value (0.0 to 1.0)
        
    Raises:
        ValueError: If trend strength is invalid
    """
    if not isinstance(strength, (int, float)):
        raise ValueError("Trend strength must be numeric")
    
    if not 0.0 <= strength <= 1.0:
        raise ValueError("Trend strength must be between 0.0 and 1.0")


def validate_confidence_score(score: float) -> None:
    """
    Validate confidence score value.
    
    Args:
        score: Confidence score value (0.0 to 1.0)
        
    Raises:
        ValueError: If confidence score is invalid
    """
    if not isinstance(score, (int, float)):
        raise ValueError("Confidence score must be numeric")
    
    if not 0.0 <= score <= 1.0:
        raise ValueError("Confidence score must be between 0.0 and 1.0")


def validate_anomalies(anomalies: List[Dict[str, Any]]) -> None:
    """
    Validate anomalies list structure.
    
    Args:
        anomalies: List of anomaly dictionaries
        
    Raises:
        ValueError: If anomalies structure is invalid
    """
    if not isinstance(anomalies, list):
        raise ValueError("Anomalies must be a list")
    
    for i, anomaly in enumerate(anomalies):
        if not isinstance(anomaly, dict):
            raise ValueError(f"Anomaly {i} must be a dictionary")
        
        required_keys = {'timestamp', 'value', 'severity'}
        if not all(key in anomaly for key in required_keys):
            raise ValueError(f"Anomaly {i} must contain keys: {required_keys}")
        
        if not isinstance(anomaly['timestamp'], datetime):
            raise ValueError(f"Anomaly {i} timestamp must be a datetime object")
        
        if not isinstance(anomaly['value'], (int, float)):
            raise ValueError(f"Anomaly {i} value must be numeric")
        
        if anomaly['severity'] not in ['low', 'medium', 'high', 'critical']:
            raise ValueError(f"Anomaly {i} severity must be one of: low, medium, high, critical")


def validate_predictions(predictions: List[Dict[str, Any]]) -> None:
    """
    Validate predictions list structure.
    
    Args:
        predictions: List of prediction dictionaries
        
    Raises:
        ValueError: If predictions structure is invalid
    """
    if not isinstance(predictions, list):
        raise ValueError("Predictions must be a list")
    
    for i, prediction in enumerate(predictions):
        if not isinstance(prediction, dict):
            raise ValueError(f"Prediction {i} must be a dictionary")
        
        required_keys = {'timestamp', 'predicted_value', 'confidence'}
        if not all(key in prediction for key in required_keys):
            raise ValueError(f"Prediction {i} must contain keys: {required_keys}")
        
        if not isinstance(prediction['timestamp'], datetime):
            raise ValueError(f"Prediction {i} timestamp must be a datetime object")
        
        if not isinstance(prediction['predicted_value'], (int, float)):
            raise ValueError(f"Prediction {i} predicted_value must be numeric")
        
        if not isinstance(prediction['confidence'], (int, float)):
            raise ValueError(f"Prediction {i} confidence must be numeric")
        
        if not 0.0 <= prediction['confidence'] <= 1.0:
            raise ValueError(f"Prediction {i} confidence must be between 0.0 and 1.0")


def validate_trend_analysis(analysis: TrendAnalysis) -> None:
    """
    Comprehensive validation for TrendAnalysis instances.
    
    Args:
        analysis: The TrendAnalysis to validate
        
    Raises:
        ValueError: If any validation fails
    """
    validate_service_name(analysis.service_name)
    validate_metric_name(analysis.metric_name)
    
    if not isinstance(analysis.trend_direction, TrendDirection):
        raise ValueError("Trend direction must be a TrendDirection enum value")
    
    validate_trend_strength(analysis.trend_strength)
    validate_confidence_score(analysis.confidence_score)
    validate_timestamp(analysis.analysis_timestamp)
    validate_anomalies(analysis.anomalies)
    validate_predictions(analysis.predictions)
    
    if analysis.seasonal_pattern is not None:
        if not isinstance(analysis.seasonal_pattern, dict):
            raise ValueError("Seasonal pattern must be a dictionary or None")


def sanitize_metric_value(value: Union[float, int, str]) -> Union[float, int, str]:
    """
    Sanitize metric values to remove sensitive information.
    
    Args:
        value: The metric value to sanitize
        
    Returns:
        Sanitized metric value
    """
    if isinstance(value, str):
        # Remove potential sensitive patterns
        sensitive_patterns = [
            r'\b\d{4}-\d{4}-\d{4}-\d{4}\b',  # Credit card numbers
            r'\b\d{3}-\d{2}-\d{4}\b',        # SSN
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',  # Email
            r'\b(?:\d{1,3}\.){3}\d{1,3}\b',  # IP addresses
        ]
        
        sanitized = value
        for pattern in sensitive_patterns:
            sanitized = re.sub(pattern, '[REDACTED]', sanitized)
        
        return sanitized
    
    return value


def sanitize_tags(tags: Dict[str, str]) -> Dict[str, str]:
    """
    Sanitize tag values to remove sensitive information.
    
    Args:
        tags: Dictionary of tags to sanitize
        
    Returns:
        Dictionary with sanitized tag values
    """
    sanitized_tags = {}
    
    for key, value in tags.items():
        # Skip potentially sensitive tag keys
        if key.lower() in ['password', 'token', 'secret', 'key', 'auth']:
            sanitized_tags[key] = '[REDACTED]'
        else:
            sanitized_tags[key] = sanitize_metric_value(value)
    
    return sanitized_tags


def validate_metric_entries_batch(entries: List[MetricEntry], 
                                 fail_fast: bool = True,
                                 skip_expensive_checks: bool = False) -> List[str]:
    """
    Validate multiple metric entries efficiently.
    
    Args:
        entries: List of MetricEntry objects to validate
        fail_fast: Stop validation on first error if True
        skip_expensive_checks: Skip expensive validations for performance
        
    Returns:
        List of validation error messages (empty if all valid)
        
    Raises:
        ValueError: If fail_fast is True and validation fails
    """
    if not isinstance(entries, list):
        raise ValueError("Entries must be a list")
    
    errors = []
    
    for i, entry in enumerate(entries):
        try:
            validate_metric_entry(entry, skip_expensive_checks=skip_expensive_checks)
        except ValueError as e:
            error_msg = f"Entry {i}: {str(e)}"
            errors.append(error_msg)
            
            if fail_fast:
                raise ValueError(error_msg) from e
    
    return errors


def create_metric_entry_safe(service_name: str,
                           metric_name: str,
                           value: Union[float, int, str],
                           timestamp: Optional[datetime] = None,
                           tags: Optional[Dict[str, str]] = None,
                           metadata: Optional[Dict[str, Any]] = None,
                           metric_type: MetricType = MetricType.GAUGE,
                           sanitize: bool = True) -> MetricEntry:
    """
    Create a MetricEntry with validation and optional sanitization.
    
    Args:
        service_name: Name of the service
        metric_name: Name of the metric
        value: Metric value
        timestamp: Timestamp (defaults to current time)
        tags: Optional tags dictionary
        metadata: Optional metadata dictionary
        metric_type: Type of metric
        sanitize: Whether to sanitize sensitive data
        
    Returns:
        Validated MetricEntry instance
        
    Raises:
        ValueError: If any validation fails
    """
    # Set defaults
    if timestamp is None:
        timestamp = datetime.utcnow()
    if tags is None:
        tags = {}
    if metadata is None:
        metadata = {}
    
    # Sanitize if requested
    if sanitize:
        value = sanitize_metric_value(value)
        tags = sanitize_tags(tags)
    
    # Create entry
    entry = MetricEntry(
        service_name=service_name,
        metric_name=metric_name,
        value=value,
        timestamp=timestamp,
        tags=tags,
        metadata=metadata,
        metric_type=metric_type
    )
    
    # Validation is handled by __post_init__
    return entry