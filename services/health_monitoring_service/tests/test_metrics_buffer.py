"""
Unit tests for MetricsBuffer - Ring buffer implementation for temporary metrics storage.

This module provides comprehensive test coverage for the MetricsBuffer class,
including buffer operations, overflow handling, backpressure mechanisms,
and flush operations.
"""

import asyncio
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch
from typing import List

from services.health_monitoring_service.core.metrics_buffer import (
    MetricsBuffer,
    BufferConfig,
    BufferStats,
    BackpressureError,
    BufferOverflowError
)
from services.health_monitoring_service.core.metrics_models import (
    MetricEntry,
    MetricType
)


class TestBufferConfig:
    """Test cases for BufferConfig dataclass."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = BufferConfig()
        
        assert config.max_size == 10000
        assert config.flush_interval == 30.0
        assert config.batch_size == 100
        assert config.max_memory_mb == 100
        assert config.backpressure_threshold == 0.8
        assert config.drop_oldest_on_overflow is True
        assert config.enable_compression is False
    
    def test_custom_config(self):
        """Test custom configuration values."""
        config = BufferConfig(
            max_size=5000,
            flush_interval=15.0,
            batch_size=50,
            max_memory_mb=50,
            backpressure_threshold=0.9,
            drop_oldest_on_overflow=False,
            enable_compression=True
        )
        
        assert config.max_size == 5000
        assert config.flush_interval == 15.0
        assert config.batch_size == 50
        assert config.max_memory_mb == 50
        assert config.backpressure_threshold == 0.9
        assert config.drop_oldest_on_overflow is False
        assert config.enable_compression is True


class TestBufferStats:
    """Test cases for BufferStats dataclass."""
    
    def test_default_stats(self):
        """Test default statistics values."""
        stats = BufferStats()
        
        assert stats.total_entries_added == 0
        assert stats.total_entries_flushed == 0
        assert stats.total_entries_dropped == 0
        assert stats.current_size == 0
        assert stats.memory_usage_mb == 0.0
        assert stats.last_flush_time is None
        assert stats.flush_count == 0
        assert stats.backpressure_events == 0
        assert stats.overflow_events == 0


class TestMetricsBuffer:
    """Test cases for MetricsBuffer class."""
    
    def create_test_entry(self, service_name: str = "test_service", 
                         metric_name: str = "test_metric", 
                         value: float = 1.0) -> MetricEntry:
        """Helper method to create test metric entries."""
        return MetricEntry(
            service_name=service_name,
            metric_name=metric_name,
            value=value,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    def test_buffer_initialization(self):
        """Test buffer initialization with default config."""
        buffer = MetricsBuffer()
        
        assert buffer.config.max_size == 10000
        assert buffer.config.flush_interval == 30.0
        assert buffer.flush_callback is None
        assert len(buffer._buffer) == 0
        assert buffer.stats.total_entries_added == 0
        assert not buffer.is_backpressure_active()
    
    def test_buffer_initialization_with_custom_config(self):
        """Test buffer initialization with custom config."""
        config = BufferConfig(max_size=5000, flush_interval=15.0)
        callback = Mock()
        
        buffer = MetricsBuffer(config=config, flush_callback=callback)
        
        assert buffer.config.max_size == 5000
        assert buffer.config.flush_interval == 15.0
        assert buffer.flush_callback == callback
    
    def test_add_single_entry(self):
        """Test adding a single entry to the buffer."""
        buffer = MetricsBuffer()
        entry = self.create_test_entry()
        
        buffer.add_entry(entry)
        
        assert len(buffer._buffer) == 1
        assert buffer.stats.total_entries_added == 1
        assert buffer.stats.current_size == 1
        assert buffer.get_fill_percentage() == 0.01  # 1/10000 * 100
    
    def test_add_multiple_entries(self):
        """Test adding multiple entries to the buffer."""
        buffer = MetricsBuffer()
        entries = [self.create_test_entry(f"service_{i}") for i in range(5)]
        
        for entry in entries:
            buffer.add_entry(entry)
        
        assert len(buffer._buffer) == 5
        assert buffer.stats.total_entries_added == 5
        assert buffer.stats.current_size == 5
    
    def test_add_entries_batch(self):
        """Test adding multiple entries using add_entries method."""
        buffer = MetricsBuffer()
        entries = [self.create_test_entry(f"service_{i}") for i in range(5)]
        
        results = buffer.add_entries(entries)
        
        assert results["added"] == 5
        assert results["dropped"] == 0
        assert results["rejected"] == 0
        assert len(buffer._buffer) == 5
        assert buffer.stats.total_entries_added == 5
    
    def test_buffer_overflow_with_drop_oldest(self):
        """Test buffer overflow behavior when drop_oldest_on_overflow is True."""
        config = BufferConfig(max_size=3, drop_oldest_on_overflow=True)
        buffer = MetricsBuffer(config=config)
        
        # Add entries up to capacity
        for i in range(3):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        assert len(buffer._buffer) == 3
        assert buffer.stats.total_entries_dropped == 0
        
        # Add one more entry to trigger overflow
        buffer.add_entry(self.create_test_entry("service_overflow"))
        
        assert len(buffer._buffer) == 3  # Still at max capacity
        assert buffer.stats.total_entries_dropped == 1
        assert buffer.stats.overflow_events == 1
        
        # Check that oldest entry was dropped
        entries = buffer.get_entries()
        service_names = [entry.service_name for entry in entries]
        assert "service_0" not in service_names  # First entry should be dropped
        assert "service_overflow" in service_names  # New entry should be present
    
    def test_buffer_overflow_without_drop_oldest(self):
        """Test buffer overflow behavior when drop_oldest_on_overflow is False."""
        config = BufferConfig(max_size=3, drop_oldest_on_overflow=False)
        buffer = MetricsBuffer(config=config)
        
        # Fill buffer to capacity
        for i in range(3):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Try to add one more entry
        with pytest.raises(BufferOverflowError, match="Buffer full at 3 entries"):
            buffer.add_entry(self.create_test_entry("service_overflow"))
        
        assert len(buffer._buffer) == 3
        assert buffer.stats.total_entries_dropped == 0
    
    def test_backpressure_activation(self):
        """Test backpressure activation when threshold is reached."""
        config = BufferConfig(max_size=10, backpressure_threshold=0.8)
        buffer = MetricsBuffer(config=config)
        
        # Add entries up to just below backpressure threshold
        for i in range(7):  # 7/10 = 0.7, below 0.8 threshold
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        assert not buffer.is_backpressure_active()
        
        # Add one more entry to trigger backpressure
        buffer.add_entry(self.create_test_entry("service_8"))  # 8/10 = 0.8, at threshold
        
        # Next entry should trigger backpressure
        with pytest.raises(BackpressureError, match="backpressure threshold"):
            buffer.add_entry(self.create_test_entry("service_overflow"))
        
        assert buffer.is_backpressure_active()
        assert buffer.stats.backpressure_events == 1
    
    def test_backpressure_deactivation(self):
        """Test backpressure deactivation when buffer size decreases."""
        config = BufferConfig(max_size=10, backpressure_threshold=0.8)
        buffer = MetricsBuffer(config=config)
        
        # Fill buffer to trigger backpressure
        for i in range(8):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Trigger backpressure
        try:
            buffer.add_entry(self.create_test_entry("overflow"))
        except BackpressureError:
            pass
        
        assert buffer.is_backpressure_active()
        
        # Clear some entries to reduce buffer size
        buffer.clear()
        
        # Add entry should work now (backpressure should be deactivated)
        buffer.add_entry(self.create_test_entry("new_entry"))
        assert not buffer.is_backpressure_active()
    
    def test_get_entries(self):
        """Test retrieving entries from buffer."""
        buffer = MetricsBuffer()
        entries = [self.create_test_entry(f"service_{i}") for i in range(5)]
        
        for entry in entries:
            buffer.add_entry(entry)
        
        # Get all entries
        all_entries = buffer.get_entries()
        assert len(all_entries) == 5
        
        # Get limited number of entries
        limited_entries = buffer.get_entries(count=3)
        assert len(limited_entries) == 3
        
        # Original buffer should be unchanged
        assert len(buffer._buffer) == 5
    
    def test_peek_oldest(self):
        """Test peeking at oldest entries."""
        buffer = MetricsBuffer()
        entries = [self.create_test_entry(f"service_{i}") for i in range(5)]
        
        for entry in entries:
            buffer.add_entry(entry)
        
        # Peek at oldest entry
        oldest = buffer.peek_oldest(1)
        assert len(oldest) == 1
        assert oldest[0].service_name == "service_0"
        
        # Peek at multiple oldest entries
        oldest_three = buffer.peek_oldest(3)
        assert len(oldest_three) == 3
        assert oldest_three[0].service_name == "service_0"
        assert oldest_three[1].service_name == "service_1"
        assert oldest_three[2].service_name == "service_2"
        
        # Buffer should be unchanged
        assert len(buffer._buffer) == 5
    
    def test_peek_newest(self):
        """Test peeking at newest entries."""
        buffer = MetricsBuffer()
        entries = [self.create_test_entry(f"service_{i}") for i in range(5)]
        
        for entry in entries:
            buffer.add_entry(entry)
        
        # Peek at newest entry
        newest = buffer.peek_newest(1)
        assert len(newest) == 1
        assert newest[0].service_name == "service_4"
        
        # Peek at multiple newest entries
        newest_three = buffer.peek_newest(3)
        assert len(newest_three) == 3
        assert newest_three[0].service_name == "service_2"  # Third from end
        assert newest_three[1].service_name == "service_3"  # Second from end
        assert newest_three[2].service_name == "service_4"  # Last
        
        # Buffer should be unchanged
        assert len(buffer._buffer) == 5
    
    def test_clear_buffer(self):
        """Test clearing the buffer."""
        buffer = MetricsBuffer()
        entries = [self.create_test_entry(f"service_{i}") for i in range(5)]
        
        for entry in entries:
            buffer.add_entry(entry)
        
        assert len(buffer._buffer) == 5
        
        cleared_count = buffer.clear()
        
        assert cleared_count == 5
        assert len(buffer._buffer) == 0
        assert buffer.stats.current_size == 0
        assert buffer.stats.memory_usage_mb == 0.0
        assert not buffer.is_backpressure_active()
    
    def test_get_fill_percentage(self):
        """Test calculating buffer fill percentage."""
        config = BufferConfig(max_size=100)
        buffer = MetricsBuffer(config=config)
        
        # Empty buffer
        assert buffer.get_fill_percentage() == 0.0
        
        # Add 25 entries
        for i in range(25):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        assert buffer.get_fill_percentage() == 25.0
        
        # Add 50 more entries
        for i in range(25, 75):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        assert buffer.get_fill_percentage() == 75.0
    
    def test_get_stats(self):
        """Test retrieving buffer statistics."""
        buffer = MetricsBuffer()
        
        # Initial stats
        stats = buffer.get_stats()
        assert stats.total_entries_added == 0
        assert stats.current_size == 0
        
        # Add some entries
        for i in range(5):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        stats = buffer.get_stats()
        assert stats.total_entries_added == 5
        assert stats.current_size == 5
        assert stats.memory_usage_mb > 0.0
    
    @pytest.mark.asyncio
    async def test_start_and_stop(self):
        """Test starting and stopping the buffer."""
        buffer = MetricsBuffer()
        
        # Start buffer
        await buffer.start()
        assert buffer._flush_task is not None
        assert not buffer._flush_task.done()
        
        # Stop buffer
        await buffer.stop()
        assert buffer._flush_task.done()
    
    @pytest.mark.asyncio
    async def test_force_flush_empty_buffer(self):
        """Test force flushing an empty buffer."""
        callback = Mock()
        buffer = MetricsBuffer(flush_callback=callback)
        
        flushed_count = await buffer.force_flush()
        
        assert flushed_count == 0
        callback.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_force_flush_with_entries(self):
        """Test force flushing buffer with entries."""
        callback = Mock()
        buffer = MetricsBuffer(flush_callback=callback)
        
        # Add entries
        entries = [self.create_test_entry(f"service_{i}") for i in range(5)]
        for entry in entries:
            buffer.add_entry(entry)
        
        flushed_count = await buffer.force_flush()
        
        assert flushed_count == 5
        assert len(buffer._buffer) == 0
        callback.assert_called_once()
        
        # Check that all entries were passed to callback
        flushed_entries = callback.call_args[0][0]
        assert len(flushed_entries) == 5
    
    @pytest.mark.asyncio
    async def test_force_flush_with_async_callback(self):
        """Test force flushing with async callback."""
        callback = AsyncMock()
        buffer = MetricsBuffer(flush_callback=callback)
        
        # Add entries
        for i in range(3):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        flushed_count = await buffer.force_flush()
        
        assert flushed_count == 3
        callback.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_flush_callback_error_handling(self):
        """Test error handling when flush callback fails."""
        callback = Mock(side_effect=Exception("Callback error"))
        buffer = MetricsBuffer(flush_callback=callback)
        
        # Add entries
        for i in range(3):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Force flush should raise the callback exception
        with pytest.raises(Exception, match="Callback error"):
            await buffer.force_flush()
        
        # Entries should be restored to buffer
        assert len(buffer._buffer) == 3
        assert buffer.stats.total_entries_flushed == 0
    
    @pytest.mark.asyncio
    async def test_automatic_flush_by_time(self):
        """Test automatic flushing based on time interval."""
        config = BufferConfig(flush_interval=0.1, batch_size=100)  # 100ms interval
        callback = Mock()
        buffer = MetricsBuffer(config=config, flush_callback=callback)
        
        # Add some entries
        for i in range(5):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Start buffer
        await buffer.start()
        
        # Wait for flush interval
        await asyncio.sleep(0.15)
        
        # Stop buffer
        await buffer.stop()
        
        # Callback should have been called
        callback.assert_called()
        assert len(buffer._buffer) == 0
    
    @pytest.mark.asyncio
    async def test_automatic_flush_by_size(self):
        """Test automatic flushing based on batch size."""
        config = BufferConfig(flush_interval=10.0, batch_size=3)  # Large interval, small batch
        callback = Mock()
        buffer = MetricsBuffer(config=config, flush_callback=callback)
        
        # Start buffer
        await buffer.start()
        
        # Add entries up to batch size
        for i in range(3):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Give some time for flush to occur
        await asyncio.sleep(0.1)
        
        # Stop buffer
        await buffer.stop()
        
        # Callback should have been called
        callback.assert_called()
    
    def test_memory_usage_estimation(self):
        """Test memory usage estimation."""
        buffer = MetricsBuffer()
        
        # Empty buffer should have zero memory usage
        assert buffer.stats.memory_usage_mb == 0.0
        
        # Add entries and check memory usage increases
        for i in range(10):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        stats = buffer.get_stats()
        assert stats.memory_usage_mb > 0.0
        
        # Clear buffer and check memory usage resets
        buffer.clear()
        assert buffer.stats.memory_usage_mb == 0.0
    
    def test_thread_safety(self):
        """Test thread safety of buffer operations."""
        import threading
        import time
        
        buffer = MetricsBuffer()
        results = []
        
        def add_entries(thread_id: int):
            """Add entries from a thread."""
            for i in range(10):
                try:
                    entry = self.create_test_entry(f"thread_{thread_id}_entry_{i}")
                    buffer.add_entry(entry)
                    results.append(f"thread_{thread_id}_added_{i}")
                except Exception as e:
                    results.append(f"thread_{thread_id}_error_{e}")
                time.sleep(0.001)  # Small delay to increase chance of race conditions
        
        # Create multiple threads
        threads = []
        for thread_id in range(5):
            thread = threading.Thread(target=add_entries, args=(thread_id,))
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Check that all entries were added successfully
        assert len(buffer._buffer) == 50  # 5 threads * 10 entries each
        assert buffer.stats.total_entries_added == 50
        
        # Check that no errors occurred
        error_results = [r for r in results if "error" in r]
        assert len(error_results) == 0


class TestBufferIntegration:
    """Integration tests for MetricsBuffer with realistic scenarios."""
    
    def create_test_entry(self, service_name: str = "test_service", 
                         metric_name: str = "test_metric", 
                         value: float = 1.0) -> MetricEntry:
        """Helper method to create test metric entries."""
        return MetricEntry(
            service_name=service_name,
            metric_name=metric_name,
            value=value,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    @pytest.mark.asyncio
    async def test_high_load_scenario(self):
        """Test buffer behavior under high load."""
        config = BufferConfig(
            max_size=1000,
            batch_size=100,
            flush_interval=0.1,
            backpressure_threshold=0.9
        )
        
        flushed_entries = []
        
        def flush_callback(entries):
            flushed_entries.extend(entries)
        
        buffer = MetricsBuffer(config=config, flush_callback=flush_callback)
        await buffer.start()
        
        # Add many entries quickly
        total_entries = 1500
        added_count = 0
        rejected_count = 0
        
        for i in range(total_entries):
            try:
                buffer.add_entry(self.create_test_entry(f"service_{i % 10}", f"metric_{i}"))
                added_count += 1
            except BackpressureError:
                rejected_count += 1
        
        # Wait for flushes to complete
        await asyncio.sleep(0.5)
        await buffer.stop()
        
        # Check results
        assert added_count + rejected_count == total_entries
        assert len(flushed_entries) > 0
        assert buffer.stats.total_entries_added == added_count
        
        # Some entries should have been rejected due to backpressure
        assert rejected_count > 0
        assert buffer.stats.backpressure_events > 0
    
    @pytest.mark.asyncio
    async def test_mixed_flush_triggers(self):
        """Test buffer with mixed time and size-based flush triggers."""
        config = BufferConfig(
            flush_interval=0.2,  # 200ms
            batch_size=5,
            max_size=100
        )
        
        flush_calls = []
        
        def flush_callback(entries):
            flush_calls.append(len(entries))
        
        buffer = MetricsBuffer(config=config, flush_callback=flush_callback)
        await buffer.start()
        
        # Add entries in batches with delays
        # First batch: should trigger size-based flush
        for i in range(5):
            buffer.add_entry(self.create_test_entry(f"batch1_service_{i}"))
        
        await asyncio.sleep(0.1)  # Wait for size-based flush
        
        # Second batch: smaller, should trigger time-based flush
        for i in range(3):
            buffer.add_entry(self.create_test_entry(f"batch2_service_{i}"))
        
        await asyncio.sleep(0.25)  # Wait for time-based flush
        
        await buffer.stop()
        
        # Should have at least 2 flush calls
        assert len(flush_calls) >= 2
        assert 5 in flush_calls  # Size-based flush
        assert 3 in flush_calls  # Time-based flush
    
    @pytest.mark.asyncio
    async def test_graceful_shutdown_with_pending_entries(self):
        """Test graceful shutdown with entries still in buffer."""
        config = BufferConfig(flush_interval=10.0, batch_size=100)  # Long interval, large batch
        
        flushed_entries = []
        
        def flush_callback(entries):
            flushed_entries.extend(entries)
        
        buffer = MetricsBuffer(config=config, flush_callback=flush_callback)
        await buffer.start()
        
        # Add entries that won't trigger automatic flush
        for i in range(10):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        assert len(buffer._buffer) == 10
        assert len(flushed_entries) == 0
        
        # Stop should flush remaining entries
        await buffer.stop()
        
        assert len(buffer._buffer) == 0
        assert len(flushed_entries) == 10
    
    def test_buffer_with_different_metric_types(self):
        """Test buffer with various metric types and values."""
        buffer = MetricsBuffer()
        
        # Add different types of metrics
        entries = [
            MetricEntry("service1", "counter", 100, datetime.utcnow(), metric_type=MetricType.COUNTER),
            MetricEntry("service2", "gauge", 75.5, datetime.utcnow(), metric_type=MetricType.GAUGE),
            MetricEntry("service3", "timer", 250, datetime.utcnow(), metric_type=MetricType.TIMER),
            MetricEntry("service4", "status", "healthy", datetime.utcnow(), metric_type=MetricType.GAUGE),
            MetricEntry("service5", "histogram", 1.23, datetime.utcnow(), metric_type=MetricType.HISTOGRAM),
        ]
        
        for entry in entries:
            buffer.add_entry(entry)
        
        assert len(buffer._buffer) == 5
        
        # Verify all entries are stored correctly
        stored_entries = buffer.get_entries()
        assert len(stored_entries) == 5
        
        # Check specific entries
        counter_entry = next(e for e in stored_entries if e.metric_name == "counter")
        assert counter_entry.value == 100
        assert counter_entry.metric_type == MetricType.COUNTER
        
        status_entry = next(e for e in stored_entries if e.metric_name == "status")
        assert status_entry.value == "healthy"
        assert status_entry.metric_type == MetricType.GAUGE