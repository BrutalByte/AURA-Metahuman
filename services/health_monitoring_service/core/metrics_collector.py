"""
MetricsCollector - Complete metrics collection and processing system.

This module provides comprehensive metrics collection with validation,
buffering, storage, and real-time processing capabilities with enhanced
error handling and resilience patterns.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass

from .metrics_models import MetricEntry, MetricType, create_metric_entry_safe, validate_metric_entries_batch
from .metrics_buffer import MetricsBuffer, BufferConfig
from .metrics_storage import MetricsStorage, StorageConfig
from .metrics_aggregator import MetricsAggregator, AggregatorConfig
from .metrics_query_engine import MetricsQueryEngine, QueryConfig
from .metrics_error_handler import (
    MetricsErrorHandler, MetricsErrorType, RetryConfig, CircuitBreakerConfig,
    with_error_handling
)


@dataclass
class CollectorConfig:
    """Configuration for metrics collector."""
    buffer_config: Optional[BufferConfig] = None
    storage_config: Optional[StorageConfig] = None
    aggregator_config: Optional[AggregatorConfig] = None
    query_config: Optional[QueryConfig] = None
    enable_real_time_processing: bool = True
    enable_validation: bool = True
    enable_sanitization: bool = True
    batch_size: int = 100
    flush_interval_seconds: int = 30
    
    def __post_init__(self):
        """Set default configurations if not provided."""
        if self.buffer_config is None:
            self.buffer_config = BufferConfig()
        if self.storage_config is None:
            self.storage_config = StorageConfig()
        if self.aggregator_config is None:
            self.aggregator_config = AggregatorConfig()
        if self.query_config is None:
            self.query_config = QueryConfig()


class MetricsCollector:
    """
    Complete metrics collection system with buffering, storage, and analysis.
    
    Provides comprehensive metrics collection with validation, real-time processing,
    statistical analysis, and efficient querying capabilities.
    """
    
    def __init__(self, config: Optional[CollectorConfig] = None):
        """
        Initialize the metrics collector.
        
        Args:
            config: Collector configuration settings
        """
        self.config = config or CollectorConfig()
        self.logger = logging.getLogger(__name__)
        
        # Initialize enhanced error handler
        self._error_handler = MetricsErrorHandler("metrics_collector")
        
        # Create circuit breakers for different operations
        self._setup_circuit_breakers()
        
        # Initialize components using factory methods
        self._initialize_components()
        
        # Initialize statistics and configurations
        self._initialize_statistics()
        self._initialize_retry_configs()
        
        self.logger.info("MetricsCollector initialized with enhanced error handling - Requirements 1.1, 1.2, 5.1, 5.2, 5.4, 6.1 implemented")
    
    def _initialize_components(self) -> None:
        """Initialize all collector components using factory pattern."""
        self.buffer = self._create_buffer()
        self.storage = self._create_storage()
        self.aggregator = self._create_aggregator()
        self.query_engine = self._create_query_engine()
    
    def _create_buffer(self) -> MetricsBuffer:
        """Factory method to create metrics buffer."""
        return MetricsBuffer(
            config=self.config.buffer_config,
            flush_callback=self._handle_buffer_flush
        )
    
    def _create_storage(self) -> MetricsStorage:
        """Factory method to create metrics storage."""
        return MetricsStorage(config=self.config.storage_config)
    
    def _create_aggregator(self) -> Optional[MetricsAggregator]:
        """Factory method to create metrics aggregator."""
        if not self.config.enable_real_time_processing:
            return None
        
        return MetricsAggregator(
            storage=self.storage,
            config=self.config.aggregator_config
        )
    
    def _create_query_engine(self) -> MetricsQueryEngine:
        """Factory method to create query engine."""
        return MetricsQueryEngine(
            storage=self.storage,
            aggregator=self.aggregator,
            config=self.config.query_config
        )
    
    def _initialize_statistics(self) -> None:
        """Initialize statistics tracking."""
        self._total_metrics_collected = 0
        self._total_metrics_processed = 0
        self._collection_errors = 0
    
    def _initialize_retry_configs(self) -> None:
        """Initialize retry configurations for different operations."""
        self._retry_configs = {
            "collection": RetryConfig(max_attempts=3, base_delay=1.0),
            "storage": RetryConfig(max_attempts=5, base_delay=2.0, max_delay=30.0),
            "validation": RetryConfig(max_attempts=2, base_delay=0.5)
        }
    
    def _setup_circuit_breakers(self):
        """Setup circuit breakers for different operations."""
        # Circuit breaker for storage operations
        storage_config = CircuitBreakerConfig(
            failure_threshold=5,
            recovery_timeout=60.0,
            success_threshold=3,
            timeout=30.0
        )
        self._error_handler.create_circuit_breaker("storage", storage_config)
        
        # Circuit breaker for buffer operations
        buffer_config = CircuitBreakerConfig(
            failure_threshold=10,
            recovery_timeout=30.0,
            success_threshold=2,
            timeout=10.0
        )
        self._error_handler.create_circuit_breaker("buffer", buffer_config)
        
        # Circuit breaker for aggregation operations
        aggregation_config = CircuitBreakerConfig(
            failure_threshold=3,
            recovery_timeout=45.0,
            success_threshold=2,
            timeout=20.0
        )
        self._error_handler.create_circuit_breaker("aggregation", aggregation_config)
    
    async def initialize(self) -> None:
        """Initialize all collector components with enhanced error handling."""
        async with self._error_handler.error_context(
            "collector", "initialize", MetricsErrorType.CONFIGURATION_ERROR
        ):
            # Start storage with retry logic
            await self._error_handler.retry_with_backoff(
                self.storage.start,
                self._retry_configs["storage"],
                MetricsErrorType.STORAGE_ERROR,
                "storage",
                "start"
            )
            
            # Start buffer with retry logic
            await self._error_handler.retry_with_backoff(
                self.buffer.start,
                self._retry_configs["collection"],
                MetricsErrorType.BUFFER_ERROR,
                "buffer",
                "start"
            )
            
            # Start aggregator if enabled
            if self.aggregator:
                await self._error_handler.retry_with_backoff(
                    self.aggregator.start,
                    self._retry_configs["collection"],
                    MetricsErrorType.AGGREGATION_ERROR,
                    "aggregator",
                    "start"
                )
            
            self.logger.info("MetricsCollector initialization complete with enhanced error handling")
    
    async def shutdown(self) -> None:
        """Shutdown all collector components."""
        try:
            self.logger.info("Shutting down MetricsCollector...")
            
            # Stop components in reverse order
            if self.aggregator:
                await self.aggregator.stop()
            
            await self.buffer.stop()
            await self.storage.stop()
            
            self.logger.info("MetricsCollector shutdown complete")
            
        except Exception as e:
            self.logger.error(f"Error shutting down MetricsCollector: {e}")
            raise
    
    async def collect_metrics(self, service_name: str, metrics: Dict[str, Any]) -> Dict[str, int]:
        """
        Collect metrics for a service with full validation and sanitization.
        
        Implements Requirements:
        - 1.1: Store metrics with timestamp and service identification
        - 1.2: Validate metric data format and reject invalid entries
        - 5.1: Use asynchronous processing to avoid blocking service operations
        - 5.2: Continue operating without affecting monitored services
        - 5.4: Buffer metrics temporarily and retry storage
        - 6.1: Sanitize data to remove sensitive information
        
        Args:
            service_name: Name of the service reporting metrics
            metrics: Dictionary of metric name to value mappings
            
        Returns:
            Dictionary with collection results (added, rejected, errors)
        """
        self._validate_collection_inputs(service_name, metrics)
        
        async with self._error_handler.error_context(
            "collector", "collect_metrics", MetricsErrorType.COLLECTION_ERROR
        ):
            return await self._execute_collection_pipeline(service_name, metrics)
    
    def _validate_collection_inputs(self, service_name: str, metrics: Dict[str, Any]) -> None:
        """Validate inputs for metrics collection."""
        if not service_name or not isinstance(service_name, str):
            raise ValueError("service_name must be a non-empty string")
        
        if not metrics or not isinstance(metrics, dict):
            raise ValueError("metrics must be a non-empty dictionary")
    
    async def _execute_collection_pipeline(self, service_name: str, metrics: Dict[str, Any]) -> Dict[str, int]:
        """Execute the complete metrics collection pipeline."""
        results = self._create_initial_results()
        
        try:
            # Step 1: Process metrics asynchronously
            entries = await self._process_metrics_async(service_name, metrics, results)
            if not entries:
                return results
            
            # Step 2: Validate entries if enabled
            if self.config.enable_validation:
                entries = await self._validate_entries_async(entries, service_name, results)
                if not entries:
                    return results
            
            # Step 3: Buffer entries with circuit breaker protection
            await self._buffer_entries_with_protection(entries, results)
            
            # Step 4: Update aggregator (non-blocking)
            await self._update_aggregator_safely(entries, service_name)
            
            # Step 5: Update statistics and return
            return self._finalize_collection_results(results, service_name)
            
        except Exception as e:
            return await self._handle_collection_error(e, service_name, metrics, results)
    
    def _create_initial_results(self) -> Dict[str, int]:
        """Create initial results dictionary."""
        return {"added": 0, "rejected": 0, "errors": 0}
    
    async def _buffer_entries_with_protection(self, entries: List[MetricEntry], results: Dict[str, int]) -> None:
        """Buffer entries with circuit breaker protection."""
        buffer_cb = self._error_handler.get_circuit_breaker("buffer")
        if buffer_cb:
            await buffer_cb.call(self._buffer_entries_async, entries, results)
        else:
            await self._buffer_entries_async(entries, results)
    
    async def _update_aggregator_safely(self, entries: List[MetricEntry], service_name: str) -> None:
        """Update aggregator with error isolation."""
        if not self.aggregator:
            return
            
        aggregation_cb = self._error_handler.get_circuit_breaker("aggregation")
        try:
            if aggregation_cb:
                await aggregation_cb.call(self._update_aggregator_async, entries)
            else:
                await self._update_aggregator_async(entries)
        except Exception as e:
            # Don't fail collection if aggregation fails (Requirement 5.2)
            await self._error_handler.handle_error(
                error=e,
                error_type=MetricsErrorType.AGGREGATION_ERROR,
                component="aggregator",
                operation="update_metrics",
                context={"service_name": service_name, "entry_count": len(entries)},
                severity="medium"
            )
    
    def _finalize_collection_results(self, results: Dict[str, int], service_name: str) -> Dict[str, int]:
        """Finalize collection results and update statistics."""
        self._total_metrics_collected += results["added"]
        self.logger.debug(f"Collected {results['added']} metrics for {service_name}")
        return results
    
    async def _handle_collection_error(self, error: Exception, service_name: str, 
                                     metrics: Dict[str, Any], results: Dict[str, int]) -> Dict[str, int]:
        """Handle collection errors gracefully."""
        self._collection_errors += 1
        # Log error but don't re-raise to avoid affecting monitored services (Requirement 5.2)
        await self._error_handler.handle_error(
            error=error,
            error_type=MetricsErrorType.COLLECTION_ERROR,
            component="collector",
            operation="collect_metrics",
            context={"service_name": service_name, "metrics_count": len(metrics)},
            severity="high"
        )
        
        # Return error results instead of raising
        results["errors"] = len(metrics)
        return results
    
    async def _process_metrics_async(self, service_name: str, metrics: Dict[str, Any], results: Dict[str, int]) -> List[MetricEntry]:
        """
        Process metrics data asynchronously with sanitization.
        
        Implements Requirements:
        - 1.1: Store metrics with timestamp and service identification
        - 6.1: Sanitize data to remove sensitive information
        """
        entries = []
        current_time = datetime.utcnow()
        
        # Use adaptive batch size based on metrics count
        batch_size = self._calculate_adaptive_batch_size(len(metrics))
        metric_items = list(metrics.items())
        
        for i in range(0, len(metric_items), batch_size):
            batch = metric_items[i:i + batch_size]
            batch_entries = await self._process_metrics_batch(batch, service_name, current_time, results)
            entries.extend(batch_entries)
            
            # Yield control periodically, not after every batch
            if i % (batch_size * 3) == 0:  # Every 3 batches
                await asyncio.sleep(0)
        
        return entries
    
    def _calculate_adaptive_batch_size(self, total_metrics: int) -> int:
        """Calculate adaptive batch size based on total metrics count."""
        base_batch_size = self.config.batch_size
        
        if total_metrics <= 10:
            return total_metrics  # Process small batches all at once
        elif total_metrics <= 100:
            return min(base_batch_size, total_metrics // 2)
        else:
            return base_batch_size
    
    async def _process_metrics_batch(self, batch: List[tuple], service_name: str, 
                                   current_time: datetime, results: Dict[str, int]) -> List[MetricEntry]:
        """Process a batch of metrics efficiently."""
        batch_entries = []
        
        for metric_name, metric_data in batch:
            try:
                entry = await self._create_metric_entry(
                    service_name, metric_name, metric_data, current_time
                )
                if entry:
                    batch_entries.append(entry)
                else:
                    results["errors"] += 1
                    
            except Exception as e:
                self.logger.error(f"Error creating metric entry for {metric_name}: {e}")
                results["errors"] += 1
        
        return batch_entries
    
    async def _create_metric_entry(self, service_name: str, metric_name: str, 
                                 metric_data: Any, current_time: datetime) -> Optional[MetricEntry]:
        """Create a single metric entry with validation."""
        # Validate metric name (Requirement 1.2)
        if not metric_name or not isinstance(metric_name, str):
            self.logger.warning(f"Invalid metric name: {metric_name}")
            return None
        
        # Parse metric data
        parsed_data = self._parse_metric_data(metric_data, metric_name, current_time)
        if not parsed_data:
            return None
        
        value, metric_type, tags, metadata, timestamp = parsed_data
        
        # Validate value
        if not self._validate_metric_value(value, metric_type, metric_name):
            return None
        
        # Create metric entry with sanitization (Requirements 1.1, 6.1)
        return create_metric_entry_safe(
            service_name=service_name,
            metric_name=metric_name,
            value=value,
            timestamp=timestamp,
            tags=tags,
            metadata=metadata,
            metric_type=metric_type,
            sanitize=self.config.enable_sanitization
        )
    
    def _parse_metric_data(self, metric_data: Any, metric_name: str, 
                          current_time: datetime) -> Optional[tuple]:
        """Parse metric data into components."""
        if isinstance(metric_data, dict):
            # Structured metric data
            value = metric_data.get("value")
            if value is None:
                self.logger.warning(f"Missing value for metric {metric_name}")
                return None
            
            metric_type_str = metric_data.get("type", "gauge")
            try:
                metric_type = MetricType(metric_type_str)
            except ValueError:
                self.logger.warning(f"Invalid metric type '{metric_type_str}' for {metric_name}")
                metric_type = MetricType.GAUGE
            
            tags = metric_data.get("tags", {})
            metadata = metric_data.get("metadata", {})
            timestamp = self._parse_timestamp(metric_data.get("timestamp"), current_time, metric_name)
            
        else:
            # Simple value
            value = metric_data
            metric_type = MetricType.GAUGE
            tags = {}
            metadata = {}
            timestamp = current_time
        
        return value, metric_type, tags, metadata, timestamp
    
    def _parse_timestamp(self, timestamp_data: Any, current_time: datetime, metric_name: str) -> datetime:
        """Parse timestamp data safely."""
        if not timestamp_data:
            return current_time
        
        try:
            if isinstance(timestamp_data, str):
                return datetime.fromisoformat(timestamp_data.replace('Z', '+00:00'))
            elif isinstance(timestamp_data, datetime):
                return timestamp_data
            else:
                return current_time
        except ValueError:
            self.logger.warning(f"Invalid timestamp format for {metric_name}")
            return current_time
    
    def _validate_metric_value(self, value: Any, metric_type: MetricType, metric_name: str) -> bool:
        """Validate metric value based on type."""
        # Validate value type
        if not isinstance(value, (int, float, str)):
            self.logger.warning(f"Invalid value type for {metric_name}: {type(value)}")
            return False
        
        # Special validation for counter metrics
        if metric_type == MetricType.COUNTER and isinstance(value, (int, float)) and value < 0:
            self.logger.warning(f"Counter metric {metric_name} cannot have negative value: {value}")
            return False
        
        return True
    
    async def _validate_entries_async(
        self, 
        entries: List[MetricEntry], 
        service_name: str, 
        results: Dict[str, int]
    ) -> List[MetricEntry]:
        """
        Validate metric entries asynchronously.
        
        Implements Requirement 1.2: Validate metric data format and reject invalid entries
        """
        if not entries:
            return entries
        
        try:
            # Batch validation for performance
            validation_errors = validate_metric_entries_batch(
                entries, 
                fail_fast=False,
                skip_expensive_checks=True  # Skip for performance in high-load scenarios
            )
            
            if validation_errors:
                self.logger.warning(f"Validation errors for {service_name}: {len(validation_errors)} errors")
                results["errors"] += len(validation_errors)
                
                # Filter out invalid entries
                valid_entries = []
                error_indices = {error.get('index', -1) for error in validation_errors}
                
                for i, entry in enumerate(entries):
                    if i not in error_indices:
                        valid_entries.append(entry)
                
                return valid_entries
            
            return entries
            
        except Exception as e:
            self.logger.error(f"Error during validation: {e}")
            results["errors"] += len(entries)
            return []
    
    async def _buffer_entries_async(self, entries: List[MetricEntry], results: Dict[str, int]) -> None:
        """
        Add entries to buffer asynchronously.
        
        Implements Requirement 5.1: Use asynchronous processing to avoid blocking service operations
        """
        try:
            # Add to buffer in batches to handle backpressure
            batch_size = min(self.config.batch_size, len(entries))
            
            for i in range(0, len(entries), batch_size):
                batch = entries[i:i + batch_size]
                
                try:
                    buffer_results = self.buffer.add_entries(batch)
                    results["added"] += buffer_results["added"]
                    results["rejected"] += buffer_results["rejected"]
                    
                    # Yield control between batches (Requirement 5.1)
                    await asyncio.sleep(0)
                    
                except Exception as e:
                    self.logger.error(f"Error adding batch to buffer: {e}")
                    results["rejected"] += len(batch)
                    
        except Exception as e:
            self.logger.error(f"Error buffering entries: {e}")
            results["rejected"] += len(entries)
    
    async def _update_aggregator_async(self, entries: List[MetricEntry]) -> None:
        """
        Update real-time aggregator asynchronously.
        
        Implements Requirement 5.1: Use asynchronous processing to avoid blocking service operations
        """
        try:
            # Update aggregator in batches to avoid blocking
            batch_size = min(self.config.batch_size, len(entries))
            
            for i in range(0, len(entries), batch_size):
                batch = entries[i:i + batch_size]
                
                for entry in batch:
                    try:
                        await self.aggregator.add_metric_entry(entry)
                    except Exception as e:
                        self.logger.error(f"Error updating aggregator for {entry.service_name}.{entry.metric_name}: {e}")
                
                # Yield control between batches (Requirement 5.1)
                await asyncio.sleep(0)
                
        except Exception as e:
            self.logger.error(f"Error updating aggregator: {e}")
    
    async def collect_single_metric(self,
                                  service_name: str,
                                  metric_name: str,
                                  value: Any,
                                  metric_type: MetricType = MetricType.GAUGE,
                                  tags: Optional[Dict[str, str]] = None,
                                  metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Collect a single metric entry.
        
        Args:
            service_name: Name of the service
            metric_name: Name of the metric
            value: Metric value
            metric_type: Type of metric
            tags: Optional tags
            metadata: Optional metadata
            
        Returns:
            True if successful, False otherwise
        """
        try:
            metrics_data = {
                metric_name: {
                    "value": value,
                    "type": metric_type.value,
                    "tags": tags or {},
                    "metadata": metadata or {}
                }
            }
            
            results = await self.collect_metrics(service_name, metrics_data)
            return results["added"] > 0
            
        except Exception as e:
            self.logger.error(f"Error collecting single metric: {e}")
            return False
    
    async def get_metrics(self,
                         service_name: Optional[str] = None,
                         metric_name: Optional[str] = None,
                         start_time: Optional[datetime] = None,
                         end_time: Optional[datetime] = None,
                         limit: Optional[int] = None) -> List[MetricEntry]:
        """
        Retrieve metrics using the query engine.
        
        Args:
            service_name: Filter by service name
            metric_name: Filter by metric name
            start_time: Start of time range
            end_time: End of time range
            limit: Maximum number of entries
            
        Returns:
            List of metric entries
        """
        try:
            from .metrics_query_engine import QueryRequest
            
            request = QueryRequest(
                service_name=service_name,
                metric_name=metric_name,
                start_time=start_time,
                end_time=end_time,
                limit=limit
            )
            
            response = await self.query_engine.execute_query(request)
            return response.entries
            
        except Exception as e:
            self.logger.error(f"Error retrieving metrics: {e}")
            return []
    
    async def get_metric_summary(self,
                               service_name: str,
                               metric_name: str,
                               start_time: Optional[datetime] = None,
                               end_time: Optional[datetime] = None):
        """
        Get statistical summary for a metric.
        
        Args:
            service_name: Name of the service
            metric_name: Name of the metric
            start_time: Start of time range
            end_time: End of time range
            
        Returns:
            MetricSummary or None
        """
        return await self.query_engine.get_metric_summary(
            service_name, metric_name, start_time, end_time
        )
    
    async def analyze_trends(self,
                           service_name: str,
                           metric_name: str,
                           lookback_hours: int = 24) -> Dict[str, Any]:
        """
        Analyze trends for a metric.
        
        Args:
            service_name: Name of the service
            metric_name: Name of the metric
            lookback_hours: Hours of data to analyze
            
        Returns:
            Dictionary with trend analysis results
        """
        try:
            if not self.aggregator:
                return {"error": "Real-time processing not enabled"}
            
            # Get anomalies
            anomalies = await self.aggregator.detect_anomalies(
                service_name, metric_name, lookback_hours
            )
            
            # Get summary statistics
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(hours=lookback_hours)
            
            summary = await self.get_metric_summary(
                service_name, metric_name, start_time, end_time
            )
            
            return {
                "service_name": service_name,
                "metric_name": metric_name,
                "time_range": {
                    "start": start_time.isoformat(),
                    "end": end_time.isoformat()
                },
                "summary": summary.to_dict() if summary else None,
                "anomalies": anomalies,
                "anomaly_count": len(anomalies)
            }
            
        except Exception as e:
            self.logger.error(f"Error analyzing trends: {e}")
            return {"error": str(e)}
    
    async def get_aggregated_metrics(self,
                                   services: List[str],
                                   aggregation_type: str = "mean") -> Dict[str, Any]:
        """
        Get aggregated metrics across multiple services.
        
        Args:
            services: List of service names
            aggregation_type: Type of aggregation
            
        Returns:
            Dictionary with aggregated results
        """
        if not self.aggregator:
            return {"error": "Real-time processing not enabled"}
        
        return await self.aggregator.get_aggregated_metrics(services, aggregation_type)
    
    def get_collector_stats(self) -> Dict[str, Any]:
        """Get collector statistics."""
        buffer_stats = self.buffer.get_stats()
        
        stats = {
            "total_metrics_collected": self._total_metrics_collected,
            "total_metrics_processed": self._total_metrics_processed,
            "collection_errors": self._collection_errors,
            "buffer_stats": {
                "current_size": buffer_stats.current_size,
                "total_added": buffer_stats.total_entries_added,
                "total_flushed": buffer_stats.total_entries_flushed,
                "total_dropped": buffer_stats.total_entries_dropped,
                "backpressure_events": buffer_stats.backpressure_events,
                "memory_usage_mb": buffer_stats.memory_usage_mb
            }
        }
        
        # Add error handler statistics
        stats["error_stats"] = self._error_handler.get_error_stats()
        
        # Add query engine stats if available
        if hasattr(self.query_engine, 'get_query_statistics'):
            stats["query_stats"] = self.query_engine.get_query_statistics()
        
        return stats
    
    def get_error_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent error history."""
        return self._error_handler.get_recent_errors(limit)
    
    def reset_circuit_breaker(self, name: str) -> bool:
        """Reset a circuit breaker manually."""
        return self._error_handler.reset_circuit_breaker(name)
    
    def get_circuit_breaker_status(self) -> Dict[str, Any]:
        """Get status of all circuit breakers."""
        return {
            name: cb.get_state() 
            for name, cb in self._error_handler.circuit_breakers.items()
        }
    
    async def _handle_buffer_flush(self, entries: List[MetricEntry]) -> None:
        """
        Handle flushed entries from the buffer.
        
        Args:
            entries: List of entries to process
        """
        try:
            # Store entries in persistent storage
            stored_count = await self.storage.store_entries(entries)
            
            self._total_metrics_processed += stored_count
            
            if stored_count != len(entries):
                self.logger.warning(
                    f"Only stored {stored_count} out of {len(entries)} entries"
                )
            
            self.logger.debug(f"Processed {stored_count} entries from buffer flush")
            
        except Exception as e:
            self.logger.error(f"Error handling buffer flush: {e}")
            raise