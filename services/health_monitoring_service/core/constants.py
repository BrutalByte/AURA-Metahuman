"""
Constants for the health monitoring service.

This module centralizes all magic numbers and configuration constants
to improve maintainability and clarity.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class MemoryCalculationConstants:
    """Constants for memory usage calculations."""
    SAMPLE_SIZE: int = 10
    BYTES_TO_MB: int = 1024 * 1024
    OBJECT_OVERHEAD_BYTES: int = 64
    CALCULATION_INTERVAL: int = 100  # Update every N entries


@dataclass(frozen=True)
class BufferConstants:
    """Constants for buffer operations."""
    DEFAULT_MAX_SIZE: int = 10000
    DEFAULT_FLUSH_INTERVAL: float = 30.0
    DEFAULT_BATCH_SIZE: int = 100
    DEFAULT_BACKPRESSURE_THRESHOLD: float = 0.8
    MEMORY_FLUSH_THRESHOLD: float = 0.9  # 90% of max memory


@dataclass(frozen=True)
class StorageConstants:
    """Constants for storage operations."""
    DEFAULT_HOT_RETENTION_HOURS: int = 24
    DEFAULT_WARM_RETENTION_DAYS: int = 30
    DEFAULT_COLD_RETENTION_DAYS: int = 365
    DEFAULT_MAX_RETRIES: int = 3
    DEFAULT_RETRY_DELAY: float = 1.0


@dataclass(frozen=True)
class ValidationConstants:
    """Constants for data validation."""
    MAX_SERVICE_NAME_LENGTH: int = 255
    MAX_METRIC_NAME_LENGTH: int = 255
    MAX_TAG_KEY_LENGTH: int = 100
    MAX_TAG_VALUE_LENGTH: int = 500
    MAX_TAGS_COUNT: int = 50
    MAX_METADATA_SIZE_BYTES: int = 10240  # 10KB