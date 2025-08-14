"""
Test package initialization for health monitoring service.

This module ensures consistent imports across all test files and
provides common test configuration.
"""

# Standard test imports that should be used consistently
from core.metrics_models import MetricEntry, MetricType, MetricSummary, TrendAnalysis
from core.metrics_buffer import MetricsBuffer, BufferConfig, BufferStats
from core.metrics_storage import MetricsStorage, StorageConfig, StorageStats

# Test utilities
from .test_utils import TestDataFactory, create_test_entry

__all__ = [
    'MetricEntry', 'MetricType', 'MetricSummary', 'TrendAnalysis',
    'MetricsBuffer', 'BufferConfig', 'BufferStats',
    'MetricsStorage', 'StorageConfig', 'StorageStats',
    'TestDataFactory', 'create_test_entry'
]