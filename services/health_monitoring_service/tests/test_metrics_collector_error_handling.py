"""
Unit tests for MetricsCollector enhanced error handling and logging.

Tests the integration of comprehensive error handling, retry logic,
circuit breaker patterns, and resilience features in MetricsCollector.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch, MagicMock

from core.metrics_collector import (
    MetricsCollector, CollectorConfig
)
from core.metrics_models import MetricEntry, MetricType
from core.metrics_error_handler import (
    MetricsErrorType, CircuitBreakerState, CircuitBreakerOpenError
)
from core.metrics_buffer import BufferConfig
from core.metrics_storage import StorageConfig


class TestMetricsCollectorErrorHandling:
    """Test MetricsCollector error handling functionality."""
    
    @pytest.fixture
    def collector_config(self):
        """Create collector configuration for testing."""
        return CollectorConfig(
            buffer_config=BufferConfig(max_size=100, flush_interval=1.0),
            storage_config=StorageConfig(hot_retention_hours=1),
            enable_real_time_processing=True,
            enable_validation=True,
            enable_sanitization=True
        )
    
    @pytest.fixture
    async def collector(self, collector_config):
        """Create and initialize a metrics collector for testing."""
        collector = MetricsCollector(collector_config)
        
        # Mock the components to avoid actual I/O
        collector.storage = AsyncMock()
        collector.storage.start = AsyncMock()
        collector.storage.stop = AsyncMock()
        collector.storage.store_entries = AsyncMock(return_value=5)
        
        collector.buffer = Mock()
        collector.buffer.start = AsyncMock()
        collector.buffer.stop = AsyncMock()
        collector.buffer.add_entries = Mock(return_value={"added": 5, "rejected": 0})
        collector.buffer.get_stats = Mock(return_value=Mock(
            current_size=10,
            total_entries_added=100,
            total_entries_flushed=90,
            total_entries_dropped=0,
            backpressure_events=0,
            memory_usage_mb=5.0
        ))
        
        collector.aggregator = AsyncMock()
        collector.aggregator.start = AsyncMock()
        collector.aggregator.stop = AsyncMock()
        collector.aggregator.add_metric_entry = AsyncMock()
        
        await collector.initialize()
        return collector
    
    @pytest.mark.asyncio
    async def test_initialization_with_error_handling(self, collector_config):
        """Test collector initialization with error handling."""
        collector = MetricsCollector(collector_config)
        
        # Mock components
        collector.storage = AsyncMock()
        collector.storage.start = AsyncMock()
        collector.buffer = AsyncMock()
        collector.buffer.start = AsyncMock()
        collector.aggregator = AsyncMock()
        collector.aggregator.start = AsyncMock()
        
        await collector.initialize()
        
        # Check error handler was created
        assert collector._error_handler is not None
        assert collector._error_handler.service_name == "metrics_collector"
        
        # Check circuit breakers were created
        assert "storage" in collector._error_handler.circuit_breakers
        assert "buffer" in collector._error_handler.circuit_breakers
        assert "aggregation" in collector._error_handler.circuit_breakers
        
        # Check retry configurations
        assert "collection" in collector._retry_configs
        assert "storage" in collector._retry_configs
        assert "validation" in collector._retry_configs
    
    @pytest.mark.asyncio
    async def test_initialization_with_storage_failure(self, collector_config):
        """Test collector initialization handles storage failures with retry."""
        collector = MetricsCollector(collector_config)
        
        # Mock storage to fail first two times, then succeed
        collector.storage = AsyncMock()
        call_count = 0
        
        async def failing_start():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("Storage unavailable")
        
        collector.storage.start = AsyncMock(side_effect=failing_start)
        collector.buffer = AsyncMock()
        collector.buffer.start = AsyncMock()
        collector.aggregator = AsyncMock()
        collector.aggregator.start = AsyncMock()
        
        # Should succeed after retries
        await collector.initialize()
        
        # Should have retried storage start
        assert collector.storage.start.call_count == 3
        assert collector._error_handler.stats.retry_attempts > 0
        assert collector._error_handler.stats.successful_retries > 0
    
    @pytest.mark.asyncio
    async def test_collect_metrics_with_error_handling(self, collector):
        """Test metrics collection with comprehensive error handling."""
        metrics = {
            "cpu_usage": {"value": 75.5, "type": "gauge"},
            "memory_usage": {"value": 1024, "type": "gauge"}
        }
        
        result = await collector.collect_metrics("test_service", metrics)
        
        assert result["added"] == 5  # From mocked buffer
        assert result["rejected"] == 0
        assert result["errors"] == 0
        
        # Check buffer was called
        collector.buffer.add_entries.assert_called_once()
        
        # Check aggregator was called
        assert collector.aggregator.add_metric_entry.call_count == 2
    
    @pytest.mark.asyncio
    async def test_collect_metrics_with_buffer_failure(self, collector):
        """Test metrics collection handles buffer failures gracefully."""
        # Make buffer fail
        collector.buffer.add_entries.side_effect = Exception("Buffer full")
        
        metrics = {"cpu_usage": 75.5}
        
        # Should not raise exception (graceful degradation)
        result = await collector.collect_metrics("test_service", metrics)
        
        # Should have logged error but continued
        assert result["errors"] == 1  # Error count returned instead of raising
        assert collector._error_handler.stats.total_errors > 0
    
    @pytest.mark.asyncio
    async def test_collect_metrics_with_aggregator_failure(self, collector):
        """Test metrics collection handles aggregator failures without affecting collection."""
        # Make aggregator fail
        collector.aggregator.add_metric_entry.side_effect = Exception("Aggregator error")
        
        metrics = {"cpu_usage": 75.5}
        
        result = await collector.collect_metrics("test_service", metrics)
        
        # Collection should still succeed despite aggregator failure
        assert result["added"] == 5
        assert result["errors"] == 0  # Aggregator errors don't fail collection
        
        # Error should be logged
        assert collector._error_handler.stats.total_errors > 0
        
        # Check error was logged as medium severity (not high)
        recent_errors = collector._error_handler.get_recent_errors(1)
        assert len(recent_errors) > 0
        assert recent_errors[0]["severity"] == "medium"
    
    @pytest.mark.asyncio
    async def test_collect_metrics_with_validation_errors(self, collector):
        """Test metrics collection handles validation errors properly."""
        # Invalid metrics data
        metrics = {
            "": "invalid_name",  # Empty metric name
            "cpu_usage": None,   # None value
            "memory_usage": {"value": -100, "type": "counter"}  # Negative counter
        }
        
        result = await collector.collect_metrics("test_service", metrics)
        
        # Should have processed some errors
        assert result["errors"] > 0
        assert result["added"] >= 0  # Some might still be valid
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_protection(self, collector):
        """Test circuit breaker protection for buffer operations."""
        # Get buffer circuit breaker and force it open
        buffer_cb = collector._error_handler.get_circuit_breaker("buffer")
        buffer_cb.state = CircuitBreakerState.OPEN
        buffer_cb.last_failure_time = 0  # Old failure time
        
        metrics = {"cpu_usage": 75.5}
        
        # Should handle circuit breaker open error gracefully
        result = await collector.collect_metrics("test_service", metrics)
        
        # Should have handled the circuit breaker error
        assert result["errors"] == 1
    
    @pytest.mark.asyncio
    async def test_buffer_flush_error_handling(self, collector):
        """Test error handling in buffer flush callback."""
        # Make storage fail during flush
        collector.storage.store_entries.side_effect = Exception("Storage error")
        
        # Create test entries
        entries = [
            MetricEntry(
                service_name="test",
                metric_name="cpu",
                value=75.0,
                timestamp=datetime.utcnow(),
                metric_type=MetricType.GAUGE,
                tags={},
                metadata={}
            )
        ]
        
        # Call flush callback directly
        with pytest.raises(Exception, match="Storage error"):
            await collector._handle_buffer_flush(entries)
        
        # Should have attempted to store
        collector.storage.store_entries.assert_called_once_with(entries)
    
    @pytest.mark.asyncio
    async def test_get_collector_stats_with_error_stats(self, collector):
        """Test collector statistics include error handling stats."""
        # Generate some errors
        await collector._error_handler.handle_error(
            Exception("test error"),
            MetricsErrorType.COLLECTION_ERROR,
            "collector",
            "test_operation"
        )
        
        stats = collector.get_collector_stats()
        
        # Should include error statistics
        assert "error_stats" in stats
        assert stats["error_stats"]["total_errors"] == 1
        assert "circuit_breakers" in stats["error_stats"]
        
        # Should include buffer stats
        assert "buffer_stats" in stats
        assert stats["buffer_stats"]["current_size"] == 10
    
    def test_get_error_history(self, collector):
        """Test getting error history from collector."""
        # Add test error
        collector._error_handler.error_history.append({
            "timestamp": datetime.utcnow().isoformat(),
            "component": "collector",
            "message": "test error"
        })
        
        history = collector.get_error_history(limit=5)
        assert len(history) == 1
        assert history[0]["message"] == "test error"
    
    def test_reset_circuit_breaker(self, collector):
        """Test resetting circuit breaker through collector."""
        # Get circuit breaker and trip it
        cb = collector._error_handler.get_circuit_breaker("storage")
        cb.state = CircuitBreakerState.OPEN
        cb.failure_count = 5
        
        # Reset through collector
        result = collector.reset_circuit_breaker("storage")
        assert result is True
        assert cb.state == CircuitBreakerState.CLOSED
        assert cb.failure_count == 0
    
    def test_get_circuit_breaker_status(self, collector):
        """Test getting circuit breaker status."""
        status = collector.get_circuit_breaker_status()
        
        assert "storage" in status
        assert "buffer" in status
        assert "aggregation" in status
        
        for name, state in status.items():
            assert "name" in state
            assert "state" in state
            assert "failure_count" in state
    
    @pytest.mark.asyncio
    async def test_invalid_service_name_handling(self, collector):
        """Test handling of invalid service names."""
        with pytest.raises(ValueError, match="service_name must be a non-empty string"):
            await collector.collect_metrics("", {"cpu": 75.0})
        
        with pytest.raises(ValueError, match="service_name must be a non-empty string"):
            await collector.collect_metrics(None, {"cpu": 75.0})
    
    @pytest.mark.asyncio
    async def test_invalid_metrics_data_handling(self, collector):
        """Test handling of invalid metrics data."""
        with pytest.raises(ValueError, match="metrics must be a non-empty dictionary"):
            await collector.collect_metrics("test_service", {})
        
        with pytest.raises(ValueError, match="metrics must be a non-empty dictionary"):
            await collector.collect_metrics("test_service", None)
    
    @pytest.mark.asyncio
    async def test_async_processing_with_error_handling(self, collector):
        """Test asynchronous processing maintains error handling."""
        # Create large batch to test async processing
        metrics = {f"metric_{i}": i for i in range(200)}
        
        result = await collector.collect_metrics("test_service", metrics)
        
        # Should have processed all metrics
        assert result["added"] == 5  # From mocked buffer
        assert result["errors"] == 0
        
        # Should have yielded control during processing
        collector.buffer.add_entries.assert_called()
    
    @pytest.mark.asyncio
    async def test_sanitization_with_error_handling(self, collector):
        """Test data sanitization works with error handling."""
        # Metrics with potentially sensitive data
        metrics = {
            "api_key_metric": "sk-1234567890abcdef",  # Should be sanitized
            "password_field": "secret123",            # Should be sanitized
            "normal_metric": 42.0                     # Should pass through
        }
        
        result = await collector.collect_metrics("test_service", metrics)
        
        # Should have processed metrics (sanitization happens in create_metric_entry_safe)
        assert result["added"] == 5
        assert result["errors"] == 0
    
    @pytest.mark.asyncio
    async def test_concurrent_collection_with_error_handling(self, collector):
        """Test concurrent metrics collection with error handling."""
        async def collect_batch(service_name, batch_id):
            metrics = {f"metric_{batch_id}_{i}": i for i in range(10)}
            return await collector.collect_metrics(service_name, metrics)
        
        # Run multiple concurrent collections
        tasks = [
            collect_batch(f"service_{i}", i) 
            for i in range(5)
        ]
        
        results = await asyncio.gather(*tasks)
        
        # All should succeed
        for result in results:
            assert result["added"] == 5
            assert result["errors"] == 0
        
        # Should have called buffer multiple times
        assert collector.buffer.add_entries.call_count == 5


class TestMetricsCollectorResilience:
    """Test MetricsCollector resilience patterns."""
    
    @pytest.fixture
    async def resilient_collector(self):
        """Create collector configured for resilience testing."""
        config = CollectorConfig(
            buffer_config=BufferConfig(max_size=50, flush_interval=0.1),
            storage_config=StorageConfig(max_retries=2, retry_delay_seconds=0.01),
            enable_real_time_processing=True
        )
        
        collector = MetricsCollector(config)
        
        # Mock components with realistic behavior
        collector.storage = AsyncMock()
        collector.storage.start = AsyncMock()
        collector.storage.stop = AsyncMock()
        
        collector.buffer = Mock()
        collector.buffer.start = AsyncMock()
        collector.buffer.stop = AsyncMock()
        collector.buffer.get_stats = Mock(return_value=Mock(
            current_size=0, total_entries_added=0, total_entries_flushed=0,
            total_entries_dropped=0, backpressure_events=0, memory_usage_mb=0.0
        ))
        
        collector.aggregator = AsyncMock()
        collector.aggregator.start = AsyncMock()
        collector.aggregator.stop = AsyncMock()
        
        await collector.initialize()
        return collector
    
    @pytest.mark.asyncio
    async def test_graceful_degradation_on_component_failure(self, resilient_collector):
        """Test graceful degradation when components fail."""
        # Make all components fail
        resilient_collector.buffer.add_entries.side_effect = Exception("Buffer failed")
        resilient_collector.aggregator.add_metric_entry.side_effect = Exception("Aggregator failed")
        
        metrics = {"cpu_usage": 75.0}
        
        # Should not raise exception
        result = await resilient_collector.collect_metrics("test_service", metrics)
        
        # Should indicate errors but not crash
        assert result["errors"] == 1
        assert resilient_collector._error_handler.stats.total_errors > 0
    
    @pytest.mark.asyncio
    async def test_recovery_after_transient_failures(self, resilient_collector):
        """Test recovery after transient failures."""
        call_count = 0
        
        def flaky_buffer(entries):
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                raise Exception("Transient failure")
            return {"added": len(entries), "rejected": 0}
        
        resilient_collector.buffer.add_entries.side_effect = flaky_buffer
        
        # First calls should fail, then succeed
        metrics = {"cpu_usage": 75.0}
        
        # First call fails
        result1 = await resilient_collector.collect_metrics("test_service", metrics)
        assert result1["errors"] == 1
        
        # Second call fails
        result2 = await resilient_collector.collect_metrics("test_service", metrics)
        assert result2["errors"] == 1
        
        # Third call succeeds
        result3 = await resilient_collector.collect_metrics("test_service", metrics)
        assert result3["added"] == 1
        assert result3["errors"] == 0
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_prevents_cascade_failures(self, resilient_collector):
        """Test circuit breaker prevents cascade failures."""
        # Configure circuit breaker to trip quickly
        cb = resilient_collector._error_handler.get_circuit_breaker("buffer")
        cb.config.failure_threshold = 2
        
        # Make buffer consistently fail
        resilient_collector.buffer.add_entries.side_effect = Exception("Persistent failure")
        
        metrics = {"cpu_usage": 75.0}
        
        # First few calls should fail and trip circuit breaker
        for _ in range(3):
            result = await resilient_collector.collect_metrics("test_service", metrics)
            assert result["errors"] == 1
        
        # Circuit breaker should now be open
        assert cb.state == CircuitBreakerState.OPEN
        
        # Subsequent calls should be rejected quickly
        result = await resilient_collector.collect_metrics("test_service", metrics)
        assert result["errors"] == 1
    
    @pytest.mark.asyncio
    async def test_error_rate_monitoring(self, resilient_collector):
        """Test error rate monitoring and alerting."""
        # Generate multiple errors quickly
        resilient_collector.buffer.add_entries.side_effect = Exception("High error rate")
        
        metrics = {"cpu_usage": 75.0}
        
        # Generate errors
        for _ in range(10):
            await resilient_collector.collect_metrics("test_service", metrics)
        
        # Check error rate was calculated
        error_stats = resilient_collector._error_handler.get_error_stats()
        assert error_stats["total_errors"] == 10
        assert error_stats["error_rate_per_minute"] > 0
    
    @pytest.mark.asyncio
    async def test_memory_pressure_handling(self, resilient_collector):
        """Test handling of memory pressure scenarios."""
        # Simulate memory pressure by making buffer report high memory usage
        resilient_collector.buffer.get_stats.return_value.memory_usage_mb = 500.0  # High memory
        
        # Should still collect metrics but may apply backpressure
        metrics = {"cpu_usage": 75.0}
        result = await resilient_collector.collect_metrics("test_service", metrics)
        
        # Should handle gracefully
        assert "added" in result
        assert "rejected" in result
        assert "errors" in result