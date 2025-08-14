#!/usr/bin/env python3
"""
Example usage of the metrics collection system data models.

This script demonstrates how to create and use MetricEntry, MetricSummary,
and TrendAnalysis objects with proper validation.
"""

import sys
import os
from datetime import datetime, timedelta

# Add the project root to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../..'))

from services.health_monitoring_service.core.metrics_models import (
    MetricEntry,
    MetricSummary,
    TrendAnalysis,
    MetricType,
    TrendDirection,
    sanitize_metric_value,
    sanitize_tags
)


def create_sample_metric_entry():
    """Create a sample MetricEntry with realistic data."""
    print("Creating sample MetricEntry...")
    
    entry = MetricEntry(
        service_name="web_service",
        metric_name="http.requests.total",
        value=1500,
        timestamp=datetime.utcnow(),
        tags={
            "method": "GET",
            "status": "200",
            "endpoint": "/api/users"
        },
        metadata={
            "version": "1.0.2",
            "instance": "web-01",
            "datacenter": "us-east-1"
        },
        metric_type=MetricType.COUNTER
    )
    
    print(f"  Service: {entry.service_name}")
    print(f"  Metric: {entry.metric_name}")
    print(f"  Value: {entry.value}")
    print(f"  Type: {entry.metric_type.value}")
    print(f"  Tags: {entry.tags}")
    print(f"  Metadata: {entry.metadata}")
    print()
    
    return entry


def create_sample_metric_summary():
    """Create a sample MetricSummary with statistical data."""
    print("Creating sample MetricSummary...")
    
    start_time = datetime.utcnow() - timedelta(hours=1)
    end_time = datetime.utcnow()
    
    summary = MetricSummary(
        service_name="database_service",
        metric_name="query.duration_ms",
        time_range=(start_time, end_time),
        count=5000,
        mean=125.5,
        median=120.0,
        std_dev=35.2,
        percentiles={
            "p50": 120.0,
            "p75": 145.0,
            "p90": 180.0,
            "p95": 200.0,
            "p99": 280.0
        },
        min_value=15.0,
        max_value=450.0
    )
    
    print(f"  Service: {summary.service_name}")
    print(f"  Metric: {summary.metric_name}")
    print(f"  Time Range: {summary.time_range[0]} to {summary.time_range[1]}")
    print(f"  Count: {summary.count}")
    print(f"  Mean: {summary.mean}ms")
    print(f"  Median: {summary.median}ms")
    print(f"  Std Dev: {summary.std_dev}ms")
    print(f"  Percentiles: {summary.percentiles}")
    print(f"  Range: {summary.min_value}ms - {summary.max_value}ms")
    print()
    
    return summary


def create_sample_trend_analysis():
    """Create a sample TrendAnalysis with pattern data."""
    print("Creating sample TrendAnalysis...")
    
    analysis_time = datetime.utcnow()
    anomaly_time = datetime.utcnow() - timedelta(minutes=30)
    prediction_time = datetime.utcnow() + timedelta(hours=1)
    
    analysis = TrendAnalysis(
        service_name="cache_service",
        metric_name="memory.usage_percent",
        trend_direction=TrendDirection.INCREASING,
        trend_strength=0.85,
        seasonal_pattern={
            "period": "daily",
            "amplitude": 0.15,
            "phase": "morning_peak",
            "confidence": 0.92
        },
        anomalies=[{
            "timestamp": anomaly_time,
            "value": 95.0,
            "severity": "high",
            "description": "Memory usage spike detected"
        }],
        predictions=[{
            "timestamp": prediction_time,
            "predicted_value": 88.0,
            "confidence": 0.92,
            "bounds": {"lower": 82.0, "upper": 94.0}
        }],
        analysis_timestamp=analysis_time,
        confidence_score=0.88
    )
    
    print(f"  Service: {analysis.service_name}")
    print(f"  Metric: {analysis.metric_name}")
    print(f"  Trend: {analysis.trend_direction.value} (strength: {analysis.trend_strength})")
    print(f"  Seasonal Pattern: {analysis.seasonal_pattern}")
    print(f"  Anomalies: {len(analysis.anomalies)} detected")
    print(f"  Predictions: {len(analysis.predictions)} available")
    print(f"  Confidence: {analysis.confidence_score}")
    print()
    
    return analysis


def demonstrate_validation():
    """Demonstrate validation features."""
    print("Demonstrating validation features...")
    
    # Valid metric entry
    try:
        valid_entry = MetricEntry(
            service_name="test_service",
            metric_name="cpu.usage",
            value=75.5,
            timestamp=datetime.utcnow()
        )
        print("  ✓ Valid metric entry created successfully")
    except ValueError as e:
        print(f"  ✗ Validation error: {e}")
    
    # Invalid metric entry (empty service name)
    try:
        invalid_entry = MetricEntry(
            service_name="",
            metric_name="cpu.usage",
            value=75.5,
            timestamp=datetime.utcnow()
        )
        print("  ✗ Invalid metric entry should have failed validation")
    except ValueError as e:
        print(f"  ✓ Validation correctly caught error: {e}")
    
    # Invalid counter value (negative)
    try:
        invalid_counter = MetricEntry(
            service_name="test_service",
            metric_name="request.count",
            value=-5,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.COUNTER
        )
        print("  ✗ Negative counter should have failed validation")
    except ValueError as e:
        print(f"  ✓ Validation correctly caught error: {e}")
    
    print()


def demonstrate_sanitization():
    """Demonstrate data sanitization features."""
    print("Demonstrating data sanitization...")
    
    # Sanitize sensitive metric values
    sensitive_values = [
        "user@example.com",
        "1234-5678-9012-3456",
        "192.168.1.1",
        "normal_value"
    ]
    
    for value in sensitive_values:
        sanitized = sanitize_metric_value(value)
        print(f"  '{value}' -> '{sanitized}'")
    
    # Sanitize sensitive tags
    sensitive_tags = {
        "environment": "production",
        "password": "secret123",
        "user_email": "admin@company.com",
        "region": "us-west-2"
    }
    
    sanitized_tags = sanitize_tags(sensitive_tags)
    print(f"  Original tags: {sensitive_tags}")
    print(f"  Sanitized tags: {sanitized_tags}")
    print()


def main():
    """Main demonstration function."""
    print("=== Metrics Collection System Data Models Demo ===\n")
    
    # Create sample data models
    metric_entry = create_sample_metric_entry()
    metric_summary = create_sample_metric_summary()
    trend_analysis = create_sample_trend_analysis()
    
    # Demonstrate validation
    demonstrate_validation()
    
    # Demonstrate sanitization
    demonstrate_sanitization()
    
    print("=== Demo Complete ===")


if __name__ == "__main__":
    main()