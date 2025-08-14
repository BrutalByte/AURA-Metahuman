"""
Factory pattern implementation for creating metrics.

This module provides factory classes for creating different types of
metrics with proper validation and defaults.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, Any, Optional, Union

from .metrics_models import MetricEntry, MetricType


class MetricFactory(ABC):
    """Abstract factory for creating metrics."""
    
    @abstractmethod
    def create_metric(
        self,
        service_name: str,
        metric_name: str,
        value: Union[int, float, str],
        **kwargs
    ) -> MetricEntry:
        """Create a metric entry."""
        pass


class GaugeMetricFactory(MetricFactory):
    """Factory for creating gauge metrics."""
    
    def create_metric(
        self,
        service_name: str,
        metric_name: str,
        value: Union[int, float],
        tags: Optional[Dict[str, str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> MetricEntry:
        """Create a gauge metric entry."""
        return MetricEntry(
            service_name=service_name,
            metric_name=metric_name,
            value=float(value),
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE,
            tags=tags or {},
            metadata=metadata or {}
        )


class CounterMetricFactory(MetricFactory):
    """Factory for creating counter metrics."""
    
    def create_metric(
        self,
        service_name: str,
        metric_name: str,
        value: Union[int, float],
        tags: Optional[Dict[str, str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> MetricEntry:
        """Create a counter metric entry."""
        if value < 0:
            raise ValueError("Counter values must be non-negative")
        
        return MetricEntry(
            service_name=service_name,
            metric_name=metric_name,
            value=float(value),
            timestamp=datetime.utcnow(),
            metric_type=MetricType.COUNTER,
            tags=tags or {},
            metadata=metadata or {}
        )


class TimerMetricFactory(MetricFactory):
    """Factory for creating timer metrics."""
    
    def create_metric(
        self,
        service_name: str,
        metric_name: str,
        value: Union[int, float],
        tags: Optional[Dict[str, str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> MetricEntry:
        """Create a timer metric entry."""
        if value < 0:
            raise ValueError("Timer values must be non-negative")
        
        # Add time unit to metadata if not specified
        if not metadata:
            metadata = {}
        if "unit" not in metadata:
            metadata["unit"] = "milliseconds"
        
        return MetricEntry(
            service_name=service_name,
            metric_name=metric_name,
            value=float(value),
            timestamp=datetime.utcnow(),
            metric_type=MetricType.TIMER,
            tags=tags or {},
            metadata=metadata
        )


class MetricFactoryRegistry:
    """Registry for metric factories."""
    
    def __init__(self):
        self._factories: Dict[MetricType, MetricFactory] = {
            MetricType.GAUGE: GaugeMetricFactory(),
            MetricType.COUNTER: CounterMetricFactory(),
            MetricType.TIMER: TimerMetricFactory(),
        }
    
    def register_factory(self, metric_type: MetricType, factory: MetricFactory) -> None:
        """Register a factory for a metric type."""
        self._factories[metric_type] = factory
    
    def create_metric(
        self,
        metric_type: MetricType,
        service_name: str,
        metric_name: str,
        value: Union[int, float, str],
        **kwargs
    ) -> MetricEntry:
        """Create a metric using the appropriate factory."""
        if metric_type not in self._factories:
            raise ValueError(f"No factory registered for metric type: {metric_type}")
        
        factory = self._factories[metric_type]
        return factory.create_metric(service_name, metric_name, value, **kwargs)


# Global registry instance
metric_factory_registry = MetricFactoryRegistry()