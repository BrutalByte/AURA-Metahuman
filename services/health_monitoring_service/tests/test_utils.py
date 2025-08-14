"""
Shared test utilities for health monitoring service tests.

This module provides common helper functions and fixtures to reduce
code duplication across test files.
"""

from datetime import datetime
from typing import Dict, Any, Optional

from core.metrics_models import MetricEntry, MetricType


class TestDataFactory:
    """Factory class for creating test data objects."""
    
    @staticmethod
    def create_metric_entry(
        service_name: str = "test_service",
        metric_name: str = "test_metric",
        value: float = 1.0,
        metric_type: MetricType = MetricType.GAUGE,
        tags: Optional[Dict[str, str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        timestamp: Optional[datetime] = None
    ) -> MetricEntry:
        """
        Create a test metric entry with sensible defaults.
        
        Args:
            service_name: Name of the service
            metric_name: Name of the metric
            value: Metric value
            metric_type: Type of metric
            tags: Optional tags dictionary
            metadata: Optional metadata dictionary
            timestamp: Optional timestamp (defaults to now)
            
        Returns:
            MetricEntry instance for testing
        """
        return MetricEntry(
            service_name=service_name,
            metric_name=metric_name,
            value=value,
            timestamp=timestamp or datetime.utcnow(),
            metric_type=metric_type,
            tags=tags or {},
            metadata=metadata or {}
        )
    
    @staticmethod
    def create_multiple_entries(
        count: int,
        service_prefix: str = "service",
        metric_prefix: str = "metric"
    ) -> list[MetricEntry]:
        """Create multiple test entries with unique names."""
        return [
            TestDataFactory.create_metric_entry(
                service_name=f"{service_prefix}_{i}",
                metric_name=f"{metric_prefix}_{i}",
                value=float(i)
            )
            for i in range(count)
        ]


# Convenience function for backward compatibility
def create_test_entry(*args, **kwargs) -> MetricEntry:
    """Backward compatible function for creating test entries."""
    return TestDataFactory.create_metric_entry(*args, **kwargs)