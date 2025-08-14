"""
MetricsAggregator - Statistical analysis and aggregation of metrics data.

This module provides real-time statistical summaries, anomaly detection,
and correlation analysis for the health monitoring system.
"""

import asyncio
import logging
import statistics
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from collections import defaultdict, deque
import math

from .metrics_models import MetricEntry, MetricSummary, TrendAnalysis, MetricType, TrendDirection
from .metrics_storage import MetricsStorage


@dataclass
class AggregatorConfig:
    """Configuration for metrics aggregator."""
    window_size_minutes: int = 60  # Time window for aggregations
    anomaly_threshold: float = 2.0  # Standard deviations for anomaly detection
    correlation_threshold: float = 0.7  # Minimum correlation coefficient
    max_history_size: int = 1000  # Maximum entries to keep in memory
    update_interval_seconds: int = 30  # How often to update aggregations
    
    def __post_init__(self):
        """Validate aggregator configuration."""
        if self.window_size_minutes <= 0:
            raise ValueError("Window size minutes must be positive")
        if self.anomaly_threshold <= 0:
            raise ValueError("Anomaly threshold must be positive")
        if not 0.0 <= self.correlation_threshold <= 1.0:
            raise ValueError("Correlation threshold must be between 0.0 and 1.0")
        if self.max_history_size <= 0:
            raise ValueError("Max history size must be positive")
        if self.update_interval_seconds <= 0:
            raise ValueError("Update interval seconds must be positive")


@dataclass
class AggregationResult:
    """Result of metric aggregation."""
    service_name: str
    metric_name: str
    time_window: Tuple[datetime, datetime]
    count: int
    mean: float
    median: float
    std_dev: float
    min_value: float
    max_value: float
    percentiles: Dict[str, float]
    anomalies: List[Dict[str, Any]]
    trend_direction: TrendDirection
    trend_strength: float


class MetricsAggregator:
    """
    Statistical analysis and aggregation engine for metrics data.
    
    Provides real-time statistical summaries, anomaly detection,
    trend analysis, and cross-service correlation analysis.
    """
    
    def __init__(self, 
                 storage: MetricsStorage,
                 config: Optional[AggregatorConfig] = None):
        """
        Initialize metrics aggregator.
        
        Args:
            storage: MetricsStorage instance for data access
            config: Aggregator configuration settings
        """
        self.storage = storage
        self.config = config or AggregatorConfig()
        self.logger = logging.getLogger(__name__)
        
        # In-memory data for real-time aggregations
        self._metric_history: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=self.config.max_history_size)
        )
        self._cached_summaries: Dict[str, MetricSummary] = {}
        self._correlation_matrix: Dict[Tuple[str, str], float] = {}
        
        # Background tasks
        self._aggregation_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()
        
        self.logger.info("MetricsAggregator initialized")
    
    async def start(self) -> None:
        """Start background aggregation tasks."""
        if self._aggregation_task is None or self._aggregation_task.done():
            self._aggregation_task = asyncio.create_task(self._aggregation_loop())
        
        self.logger.info("MetricsAggregator background tasks started")
    
    async def stop(self) -> None:
        """Stop aggregation tasks."""
        self.logger.info("Stopping MetricsAggregator...")
        
        # Signal shutdown
        self._shutdown_event.set()
        
        # Wait for background task
        if self._aggregation_task and not self._aggregation_task.done():
            try:
                await asyncio.wait_for(self._aggregation_task, timeout=10.0)
            except asyncio.TimeoutError:
                self.logger.warning("Aggregation task did not complete within timeout")
                self._aggregation_task.cancel()
        
        self.logger.info("MetricsAggregator stopped")
    
    async def add_metric_entry(self, entry: MetricEntry) -> None:
        """
        Add a metric entry for real-time aggregation.
        
        Args:
            entry: The metric entry to add
        """
        metric_key = f"{entry.service_name}:{entry.metric_name}"
        
        # Add to history for real-time processing
        if isinstance(entry.value, (int, float)):
            self._metric_history[metric_key].append({
                'timestamp': entry.timestamp,
                'value': float(entry.value),
                'entry': entry
            })
    
    async def get_metric_summary(self,
                               service_name: str,
                               metric_name: str,
                               start_time: Optional[datetime] = None,
                               end_time: Optional[datetime] = None) -> Optional[MetricSummary]:
        """
        Get statistical summary for a metric.
        
        Args:
            service_name: Name of the service
            metric_name: Name of the metric
            start_time: Start of time range (defaults to 1 hour ago)
            end_time: End of time range (defaults to now)
            
        Returns:
            MetricSummary or None if no data available
        """
        try:
            # Set default time range
            if end_time is None:
                end_time = datetime.utcnow()
            if start_time is None:
                start_time = end_time - timedelta(hours=1)
            
            # Get entries from storage
            entries = await self.storage.retrieve_entries(
                service_name=service_name,
                metric_name=metric_name,
                start_time=start_time,
                end_time=end_time
            )
            
            if not entries:
                return None
            
            # Extract numeric values
            values = []
            for entry in entries:
                if isinstance(entry.value, (int, float)):
                    values.append(float(entry.value))
            
            if not values:
                return None
            
            # Calculate statistics
            summary = self._calculate_statistics(
                service_name, metric_name, (start_time, end_time), values
            )
            
            return summary
            
        except Exception as e:
            self.logger.error(f"Error getting metric summary: {e}")
            return None
    
    async def get_aggregated_metrics(self,
                                   services: List[str],
                                   aggregation_type: str = "mean") -> Dict[str, Any]:
        """
        Get aggregated metrics across multiple services.
        
        Args:
            services: List of service names
            aggregation_type: Type of aggregation ("mean", "sum", "max", "min")
            
        Returns:
            Dictionary with aggregated results
        """
        try:
            results = {}
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(minutes=self.config.window_size_minutes)
            
            for service_name in services:
                # Get all metrics for this service
                entries = await self.storage.retrieve_entries(
                    service_name=service_name,
                    start_time=start_time,
                    end_time=end_time
                )
                
                # Group by metric name
                metrics_by_name = defaultdict(list)
                for entry in entries:
                    if isinstance(entry.value, (int, float)):
                        metrics_by_name[entry.metric_name].append(float(entry.value))
                
                # Apply aggregation
                service_results = {}
                for metric_name, values in metrics_by_name.items():
                    if values:
                        if aggregation_type == "mean":
                            service_results[metric_name] = statistics.mean(values)
                        elif aggregation_type == "sum":
                            service_results[metric_name] = sum(values)
                        elif aggregation_type == "max":
                            service_results[metric_name] = max(values)
                        elif aggregation_type == "min":
                            service_results[metric_name] = min(values)
                        else:
                            service_results[metric_name] = statistics.mean(values)
                
                results[service_name] = service_results
            
            return results
            
        except Exception as e:
            self.logger.error(f"Error getting aggregated metrics: {e}")
            return {}
    
    async def detect_anomalies(self,
                             service_name: str,
                             metric_name: str,
                             lookback_hours: int = 24) -> List[Dict[str, Any]]:
        """
        Detect anomalies in metric data.
        
        Args:
            service_name: Name of the service
            metric_name: Name of the metric
            lookback_hours: Hours of historical data to analyze
            
        Returns:
            List of detected anomalies
        """
        try:
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(hours=lookback_hours)
            
            # Get historical data
            entries = await self.storage.retrieve_entries(
                service_name=service_name,
                metric_name=metric_name,
                start_time=start_time,
                end_time=end_time
            )
            
            if len(entries) < 10:  # Need minimum data for anomaly detection
                return []
            
            # Extract values and timestamps
            data_points = []
            for entry in entries:
                if isinstance(entry.value, (int, float)):
                    data_points.append({
                        'timestamp': entry.timestamp,
                        'value': float(entry.value)
                    })
            
            if len(data_points) < 10:
                return []
            
            # Calculate baseline statistics
            values = [dp['value'] for dp in data_points]
            mean_val = statistics.mean(values)
            std_dev = statistics.stdev(values) if len(values) > 1 else 0
            
            # Detect anomalies
            anomalies = []
            threshold = self.config.anomaly_threshold * std_dev
            
            for dp in data_points:
                deviation = abs(dp['value'] - mean_val)
                if deviation > threshold and std_dev > 0:
                    severity = self._calculate_anomaly_severity(deviation, threshold)
                    anomalies.append({
                        'timestamp': dp['timestamp'],
                        'value': dp['value'],
                        'expected_value': mean_val,
                        'deviation': deviation,
                        'severity': severity,
                        'threshold': threshold
                    })
            
            return anomalies
            
        except Exception as e:
            self.logger.error(f"Error detecting anomalies: {e}")
            return []
    
    async def calculate_correlations(self,
                                   service_pairs: List[Tuple[str, str]],
                                   lookback_hours: int = 24) -> Dict[Tuple[str, str], float]:
        """
        Calculate correlations between service metrics.
        
        Args:
            service_pairs: List of (service1, service2) tuples
            lookback_hours: Hours of data to analyze
            
        Returns:
            Dictionary mapping service pairs to correlation coefficients
        """
        try:
            correlations = {}
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(hours=lookback_hours)
            
            for service1, service2 in service_pairs:
                # Get data for both services
                entries1 = await self.storage.retrieve_entries(
                    service_name=service1,
                    start_time=start_time,
                    end_time=end_time
                )
                
                entries2 = await self.storage.retrieve_entries(
                    service_name=service2,
                    start_time=start_time,
                    end_time=end_time
                )
                
                # Calculate correlation
                correlation = self._calculate_correlation(entries1, entries2)
                if correlation is not None:
                    correlations[(service1, service2)] = correlation
            
            return correlations
            
        except Exception as e:
            self.logger.error(f"Error calculating correlations: {e}")
            return {}
    
    def _calculate_statistics(self,
                            service_name: str,
                            metric_name: str,
                            time_range: Tuple[datetime, datetime],
                            values: List[float]) -> MetricSummary:
        """Calculate statistical summary for values."""
        count = len(values)
        mean_val = statistics.mean(values)
        median_val = statistics.median(values)
        std_dev = statistics.stdev(values) if count > 1 else 0.0
        min_val = min(values)
        max_val = max(values)
        
        # Calculate percentiles
        percentiles = {}
        if count >= 4:  # Need minimum data for percentiles
            sorted_values = sorted(values)
            percentiles = {
                'p50': self._percentile(sorted_values, 50),
                'p75': self._percentile(sorted_values, 75),
                'p90': self._percentile(sorted_values, 90),
                'p95': self._percentile(sorted_values, 95),
                'p99': self._percentile(sorted_values, 99)
            }
        
        return MetricSummary(
            service_name=service_name,
            metric_name=metric_name,
            time_range=time_range,
            count=count,
            mean=mean_val,
            median=median_val,
            std_dev=std_dev,
            percentiles=percentiles,
            min_value=min_val,
            max_value=max_val
        )
    
    def _percentile(self, sorted_values: List[float], percentile: float) -> float:
        """Calculate percentile value."""
        if not sorted_values:
            return 0.0
        
        index = (percentile / 100.0) * (len(sorted_values) - 1)
        lower_index = int(index)
        upper_index = min(lower_index + 1, len(sorted_values) - 1)
        
        if lower_index == upper_index:
            return sorted_values[lower_index]
        
        # Linear interpolation
        weight = index - lower_index
        return (sorted_values[lower_index] * (1 - weight) + 
                sorted_values[upper_index] * weight)
    
    def _calculate_anomaly_severity(self, deviation: float, threshold: float) -> str:
        """Calculate anomaly severity based on deviation."""
        ratio = deviation / threshold if threshold > 0 else 0
        
        if ratio >= 3.0:
            return "critical"
        elif ratio >= 2.0:
            return "high"
        elif ratio >= 1.5:
            return "medium"
        else:
            return "low"
    
    def _calculate_correlation(self,
                             entries1: List[MetricEntry],
                             entries2: List[MetricEntry]) -> Optional[float]:
        """Calculate correlation coefficient between two metric series."""
        try:
            # Extract numeric values with timestamps
            values1 = {}
            values2 = {}
            
            for entry in entries1:
                if isinstance(entry.value, (int, float)):
                    # Round timestamp to minute for alignment
                    ts_key = entry.timestamp.replace(second=0, microsecond=0)
                    values1[ts_key] = float(entry.value)
            
            for entry in entries2:
                if isinstance(entry.value, (int, float)):
                    ts_key = entry.timestamp.replace(second=0, microsecond=0)
                    values2[ts_key] = float(entry.value)
            
            # Find common timestamps
            common_timestamps = set(values1.keys()) & set(values2.keys())
            
            if len(common_timestamps) < 3:  # Need minimum data points
                return None
            
            # Extract aligned values
            aligned_values1 = [values1[ts] for ts in common_timestamps]
            aligned_values2 = [values2[ts] for ts in common_timestamps]
            
            # Calculate Pearson correlation coefficient
            return self._pearson_correlation(aligned_values1, aligned_values2)
            
        except Exception as e:
            self.logger.error(f"Error calculating correlation: {e}")
            return None
    
    def _pearson_correlation(self, x: List[float], y: List[float]) -> Optional[float]:
        """Calculate Pearson correlation coefficient."""
        try:
            n = len(x)
            if n != len(y) or n < 2:
                return None
            
            # Calculate means
            mean_x = sum(x) / n
            mean_y = sum(y) / n
            
            # Calculate correlation coefficient
            numerator = sum((x[i] - mean_x) * (y[i] - mean_y) for i in range(n))
            sum_sq_x = sum((x[i] - mean_x) ** 2 for i in range(n))
            sum_sq_y = sum((y[i] - mean_y) ** 2 for i in range(n))
            
            denominator = math.sqrt(sum_sq_x * sum_sq_y)
            
            if denominator == 0:
                return None
            
            correlation = numerator / denominator
            return max(-1.0, min(1.0, correlation))  # Clamp to [-1, 1]
            
        except Exception as e:
            self.logger.error(f"Error calculating Pearson correlation: {e}")
            return None
    
    async def _aggregation_loop(self) -> None:
        """Background task for periodic aggregations."""
        self.logger.info("Aggregation loop started")
        
        while not self._shutdown_event.is_set():
            try:
                await asyncio.wait_for(
                    self._shutdown_event.wait(),
                    timeout=self.config.update_interval_seconds
                )
                break
            except asyncio.TimeoutError:
                pass
            
            await self._update_cached_summaries()
        
        self.logger.info("Aggregation loop stopped")
    
    async def _update_cached_summaries(self) -> None:
        """Update cached metric summaries."""
        try:
            # Update summaries for metrics with recent activity
            for metric_key, history in self._metric_history.items():
                if len(history) > 0:
                    service_name, metric_name = metric_key.split(':', 1)
                    
                    # Get recent values
                    cutoff_time = datetime.utcnow() - timedelta(
                        minutes=self.config.window_size_minutes
                    )
                    
                    recent_values = [
                        item['value'] for item in history
                        if item['timestamp'] >= cutoff_time
                    ]
                    
                    if recent_values:
                        summary = self._calculate_statistics(
                            service_name, metric_name,
                            (cutoff_time, datetime.utcnow()),
                            recent_values
                        )
                        self._cached_summaries[metric_key] = summary
            
        except Exception as e:
            self.logger.error(f"Error updating cached summaries: {e}")