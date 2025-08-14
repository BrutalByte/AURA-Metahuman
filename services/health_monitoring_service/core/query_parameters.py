"""
Parameter objects for complex method calls.

This module provides parameter objects to replace long parameter lists
and improve method signatures.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict, Any


@dataclass
class MetricsQueryParams:
    """Parameters for metrics query operations."""
    service_name: Optional[str] = None
    metric_name: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    limit: Optional[int] = None
    tags: Optional[Dict[str, str]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API usage."""
        return {
            k: v for k, v in self.__dict__.items() 
            if v is not None
        }


@dataclass
class StorageOperationParams:
    """Parameters for storage operations."""
    batch_size: int = 100
    max_retries: int = 3
    retry_delay: float = 1.0
    enable_compression: bool = False
    partition_strategy: str = "daily"
    
    def validate(self) -> None:
        """Validate parameter values."""
        if self.batch_size <= 0:
            raise ValueError("batch_size must be positive")
        if self.max_retries < 0:
            raise ValueError("max_retries must be non-negative")
        if self.retry_delay <= 0:
            raise ValueError("retry_delay must be positive")


@dataclass
class AggregationParams:
    """Parameters for metrics aggregation operations."""
    aggregation_type: str = "mean"  # mean, median, sum, count, etc.
    time_window: Optional[str] = None  # "1h", "1d", "1w"
    group_by: Optional[List[str]] = None
    percentiles: Optional[List[float]] = None
    
    def __post_init__(self):
        """Validate aggregation parameters."""
        valid_types = {"mean", "median", "sum", "count", "min", "max", "std"}
        if self.aggregation_type not in valid_types:
            raise ValueError(f"Invalid aggregation_type: {self.aggregation_type}")
        
        if self.percentiles:
            for p in self.percentiles:
                if not 0 <= p <= 100:
                    raise ValueError(f"Percentile must be between 0 and 100: {p}")