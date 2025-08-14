"""
Unit tests for MetricsBuffer improvements and enhancements.

This module tests the improved functionality, performance optimizations,
and security enhancements added to the MetricsBuffer implementation.
"""

import asyncio
import pytest
from datetime import datetime
from unittest.mock import Mock, patch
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


class TestBufferConfigValidation:
    """Test cases for BufferConfig validation improvements."""
    
    def test_valid_config_creation(self):
        """Test creating valid configuration."""
        config = BufferConfig(
            max_size=1000,
            flush_interval=10.0,
            batch_size=50,
            max_memory_mb=50,
            backpressure_threshold=0.7
        )
        
        assert config.max_size == 1000
        assert config.flush_interval == 10.0
        assert config.batch_size == 50
        assert config.backpressure_threshold == 0.7
    
    def test_invalid_max_size(self):
        """Test validation of invalid max_size."""
        with pytest.raises(ValueError, match="max_size must be positive"):
            BufferConfig(max_size=0)
        
        with pytest.raises(ValueError, match="max_size must be positive"):
            BufferConfig(max_size=-1)
    
    def test_invalid_flush_interval(self):
        """Test validation of invalid flush_interval."""
        with pytest.raises(ValueError, match="flush_interval must be positive"):
            BufferConfig(flush_interval=0)
        
        with pytest.raises(ValueError, match="flush_interval must be positive"):
            BufferConfig(flush_interval=-1.0)
    
    def test_invalid_batch_size(self):
        """Test validation of invalid batch_size."""
        with pytest.raises(ValueError, match="batch_size must be positive"):
            BufferConfig(batch_size=0)
        
        with pytest.raises(ValueError, match="batch_size cannot exceed max_size"):
            BufferConfig(max_size=100, batch_size=200)
    
    def test_invalid_memory_limit(self):
        """Test validation of invalid max_memory_mb."""
        with pytest.raises(ValueError, match="max_memory_mb must be positive"):
            BufferConfig(max_memory_mb=0)
        
        with pytest.raises(ValueError, match="max_memory_mb must be positive"):
            BufferConfig(max_memory_mb=-10)
    
    def test_invalid_backpressure_threshold(self):
        """Test validation of invalid backpressure_threshold."""
        with pytest.raises(ValueError, match="backpressure_threshold must be between 0.0 and 1.0"):
            BufferConfig(backpressure_threshold=-0.1)
        
        with pytest.raises(ValueError, match="backpressure_threshold must be between 0.0 and 1.0"):
            BufferConfig(backpressure_threshold=1.1)


class TestInputValidation:
    """Test cases for input validation improvements."""
    
    def create_test_entry(self, service_name: str = "test_service") -> MetricEntry:
        """Helper method to create test metric entries."""
        return MetricEntry(
            service_name=service_name,
            metric_name="test_metric",
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    def test_add_entry_with_none(self):
        """Test adding None entry raises ValueError."""
        buffer = MetricsBuffer()
        
        with pytest.raises(ValueError, match="Entry cannot be None"):
            buffer.add_entry(None)
    
    def test_add_entry_with_valid_entry(self):
        """Test adding valid entry works correctly."""
        buffer = MetricsBuffer()
        entry = self.create_test_entry()
        
        buffer.add_entry(entry)
        
        assert len(buffer._buffer) == 1
        assert buffer.stats.total_entries_added == 1


class TestMemoryCalculationImprovements:
    """Test cases for improved memory usage calculation."""
    
    def create_test_entry(self, service_name: str = "test_service", 
                         metric_name: str = "test_metric",
                         tags: dict = None, metadata: dict = None) -> MetricEntry:
        """Helper method to create test metric entries with variable sizes."""
        return MetricEntry(
            service_name=service_name,
            metric_name=metric_name,
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE,
            tags=tags or {},
            metadata=metadata or {}
        )
    
    def test_memory_calculation_empty_buffer(self):
        """Test memory calculation for empty buffer."""
        buffer = MetricsBuffer()
        buffer._update_memory_usage()
        
        assert buffer.stats.memory_usage_mb == 0.0
    
    def test_memory_calculation_with_entries(self):
        """Test memory calculation with actual entries."""
        buffer = MetricsBuffer()
        
        # Add entries with different sizes
        entries = [
            self.create_test_entry("short", "metric"),
            self.create_test_entry("very_long_service_name", "very_long_metric_name",
                                 tags={"key1": "value1", "key2": "value2"},
                                 metadata={"info": "detailed_information"})
        ]
        
        for entry in entries:
            buffer.add_entry(entry)
        
        # Force memory calculation
        buffer._update_memory_usage()
        
        # Memory usage should be greater than 0
        assert buffer.stats.memory_usage_mb > 0.0
    
    def test_memory_calculation_optimization(self):
        """Test that memory calculation is optimized (not called every time)."""
        config = BufferConfig(max_size=1000)
        buffer = MetricsBuffer(config=config)
        
        # Add entries less than the calculation interval
        for i in range(50):  # Less than _memory_calc_interval (100)
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Memory should not be calculated yet (still 0)
        assert buffer.stats.memory_usage_mb == 0.0
        
        # Add more entries to trigger calculation
        for i in range(50, 100):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Now memory should be calculated
        assert buffer.stats.memory_usage_mb > 0.0


class TestRefactoredMethods:
    """Test cases for refactored helper methods."""
    
    def create_test_entry(self, service_name: str = "test_service") -> MetricEntry:
        """Helper method to create test metric entries."""
        return MetricEntry(
            service_name=service_name,
            metric_name="test_metric",
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    def test_check_backpressure_method(self):
        """Test the refactored _check_backpressure method."""
        config = BufferConfig(max_size=10, backpressure_threshold=0.8)
        buffer = MetricsBuffer(config=config)
        
        # Fill buffer to just below backpressure threshold
        for i in range(7):  # 7/10 = 0.7, below 0.8 threshold
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Should not raise backpressure error
        buffer.add_entry(self.create_test_entry("service_7"))
        
        # Fill to trigger backpressure
        with pytest.raises(BackpressureError):
            buffer.add_entry(self.create_test_entry("service_trigger"))
    
    def test_handle_overflow_method(self):
        """Test the refactored _handle_overflow method."""
        config = BufferConfig(max_size=3, drop_oldest_on_overflow=False)
        buffer = MetricsBuffer(config=config)
        
        # Fill buffer to capacity
        for i in range(3):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Should raise overflow error
        with pytest.raises(BufferOverflowError):
            buffer.add_entry(self.create_test_entry("overflow"))
    
    def test_add_entry_to_buffer_method(self):
        """Test the refactored _add_entry_to_buffer method."""
        buffer = MetricsBuffer()
        entry = self.create_test_entry()
        
        # Test the internal method directly
        with buffer._lock:
            buffer._add_entry_to_buffer(entry)
        
        assert len(buffer._buffer) == 1
        assert buffer.stats.total_entries_added == 1
        assert buffer.stats.current_size == 1
    
    def test_update_backpressure_state_method(self):
        """Test the refactored _update_backpressure_state method."""
        config = BufferConfig(max_size=10, backpressure_threshold=0.8)
        buffer = MetricsBuffer(config=config)
        
        # Manually set backpressure active
        buffer._backpressure_active = True
        
        # Add few entries (below threshold)
        for i in range(3):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Backpressure should be deactivated
        assert not buffer._backpressure_active


class TestLockOptimizations:
    """Test cases for lock usage optimizations."""
    
    def create_test_entry(self, service_name: str = "test_service") -> MetricEntry:
        """Helper method to create test metric entries."""
        return MetricEntry(
            service_name=service_name,
            metric_name="test_metric",
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    def test_get_fill_percentage_unsafe(self):
        """Test the lock-free fill percentage method."""
        buffer = MetricsBuffer(BufferConfig(max_size=100))
        
        # Add some entries
        for i in range(25):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Test internal method
        with buffer._lock:
            fill_percentage = buffer._get_fill_percentage_unsafe()
        
        assert fill_percentage == 25.0  # 25/100 * 100
    
    def test_public_get_fill_percentage(self):
        """Test the public fill percentage method still works."""
        buffer = MetricsBuffer(BufferConfig(max_size=100))
        
        # Add some entries
        for i in range(30):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        fill_percentage = buffer.get_fill_percentage()
        assert fill_percentage == 30.0


class TestErrorHandlingImprovements:
    """Test cases for improved error handling."""
    
    def create_test_entry(self, service_name: str = "test_service") -> MetricEntry:
        """Helper method to create test metric entries."""
        return MetricEntry(
            service_name=service_name,
            metric_name="test_metric",
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    def test_backpressure_error_message(self):
        """Test that backpressure error messages are informative."""
        config = BufferConfig(max_size=10, backpressure_threshold=0.8)
        buffer = MetricsBuffer(config=config)
        
        # Fill buffer to trigger backpressure
        for i in range(8):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        with pytest.raises(BackpressureError) as exc_info:
            buffer.add_entry(self.create_test_entry("trigger"))
        
        error_message = str(exc_info.value)
        assert "80.0%" in error_message  # Fill percentage
        assert "80.0%" in error_message  # Threshold percentage
    
    def test_overflow_error_message(self):
        """Test that overflow error messages are informative."""
        config = BufferConfig(max_size=5, drop_oldest_on_overflow=False)
        buffer = MetricsBuffer(config=config)
        
        # Fill buffer to capacity
        for i in range(5):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        with pytest.raises(BufferOverflowError) as exc_info:
            buffer.add_entry(self.create_test_entry("overflow"))
        
        error_message = str(exc_info.value)
        assert "5 entries" in error_message
        assert "cannot add new entry" in error_message


class TestPerformanceOptimizations:
    """Test cases for performance optimizations."""
    
    def create_test_entry(self, service_name: str = "test_service") -> MetricEntry:
        """Helper method to create test metric entries."""
        return MetricEntry(
            service_name=service_name,
            metric_name="test_metric",
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    def test_memory_calculation_interval(self):
        """Test that memory calculation respects the interval setting."""
        buffer = MetricsBuffer()
        
        # Verify initial state
        assert buffer._memory_calc_counter == 0
        assert buffer.stats.memory_usage_mb == 0.0
        
        # Add entries less than interval
        for i in range(50):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Memory should not be calculated yet
        assert buffer.stats.memory_usage_mb == 0.0
        assert buffer._memory_calc_counter == 50
        
        # Add more entries to reach interval
        for i in range(50, 100):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Memory should be calculated and counter reset
        assert buffer.stats.memory_usage_mb > 0.0
        assert buffer._memory_calc_counter == 0
    
    @patch('services.health_monitoring_service.core.metrics_buffer.MetricsBuffer._update_memory_usage')
    def test_memory_calculation_call_frequency(self, mock_update_memory):
        """Test that memory calculation is called at the right frequency."""
        buffer = MetricsBuffer()
        
        # Add 150 entries
        for i in range(150):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Should be called once (at entry 100) plus once more at entry 200 if we had more
        assert mock_update_memory.call_count == 1


class TestIntegrationScenarios:
    """Test cases for integration scenarios and edge cases."""
    
    def create_test_entry(self, service_name: str = "test_service",
                         value: float = 1.0) -> MetricEntry:
        """Helper method to create test metric entries."""
        return MetricEntry(
            service_name=service_name,
            metric_name="test_metric",
            value=value,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    def test_high_load_scenario(self):
        """Test buffer behavior under high load."""
        config = BufferConfig(
            max_size=1000,
            backpressure_threshold=0.9,
            drop_oldest_on_overflow=True
        )
        buffer = MetricsBuffer(config=config)
        
        # Add many entries rapidly
        entries = [self.create_test_entry(f"service_{i}", float(i)) 
                  for i in range(1200)]
        
        results = buffer.add_entries(entries)
        
        # Should have added all entries (with some dropped due to overflow)
        assert results["added"] == 1200
        assert results["rejected"] == 0  # No backpressure at 90% threshold
        assert len(buffer._buffer) == 1000  # Buffer at max capacity
        assert buffer.stats.total_entries_dropped == 200  # 1200 - 1000
    
    def test_mixed_operations_scenario(self):
        """Test mixed operations (add, query, clear) scenario."""
        buffer = MetricsBuffer(BufferConfig(max_size=100))
        
        # Add some entries
        for i in range(50):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Query entries
        entries = buffer.get_entries(10)
        assert len(entries) == 10
        
        # Add more entries
        for i in range(50, 80):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Check stats
        stats = buffer.get_stats()
        assert stats.total_entries_added == 80
        assert stats.current_size == 80
        
        # Clear buffer
        cleared_count = buffer.clear()
        assert cleared_count == 80
        assert len(buffer._buffer) == 0
        assert buffer.stats.current_size == 0


if __name__ == "__main__":
    pytest.main([__file__])


class TestAsyncContextManager:
    """Test cases for async context manager functionality."""
    
    def create_test_entry(self, service_name: str = "test_service") -> MetricEntry:
        """Helper method to create test metric entries."""
        return MetricEntry(
            service_name=service_name,
            metric_name="test_metric",
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    @pytest.mark.asyncio
    async def test_async_context_manager(self):
        """Test using buffer as async context manager."""
        config = BufferConfig(max_size=100, flush_interval=1.0)
        
        async with MetricsBuffer(config=config) as buffer:
            # Buffer should be started
            assert buffer._flush_task is not None
            assert not buffer._flush_task.done()
            
            # Add some entries
            buffer.add_entry(self.create_test_entry("service_1"))
            buffer.add_entry(self.create_test_entry("service_2"))
            
            assert len(buffer._buffer) == 2
        
        # Buffer should be stopped after context exit
        assert buffer._shutdown_event.is_set()


class TestBufferMetricsExport:
    """Test cases for buffer metrics export functionality."""
    
    def create_test_entry(self, service_name: str = "test_service") -> MetricEntry:
        """Helper method to create test metric entries."""
        return MetricEntry(
            service_name=service_name,
            metric_name="test_metric",
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    def test_export_buffer_metrics_empty(self):
        """Test exporting metrics from empty buffer."""
        buffer = MetricsBuffer()
        
        metrics = buffer.export_buffer_metrics()
        
        assert metrics["buffer_size"] == 0
        assert metrics["buffer_capacity"] == 10000
        assert metrics["fill_percentage"] == 0.0
        assert metrics["memory_usage_mb"] == 0.0
        assert metrics["total_entries_added"] == 0
        assert metrics["backpressure_active"] is False
        assert metrics["last_flush_time"] is None
    
    def test_export_buffer_metrics_with_data(self):
        """Test exporting metrics from buffer with data."""
        config = BufferConfig(max_size=100)
        buffer = MetricsBuffer(config=config)
        
        # Add some entries
        for i in range(25):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        metrics = buffer.export_buffer_metrics()
        
        assert metrics["buffer_size"] == 25
        assert metrics["buffer_capacity"] == 100
        assert metrics["fill_percentage"] == 25.0
        assert metrics["total_entries_added"] == 25
        assert metrics["total_entries_dropped"] == 0
        assert metrics["backpressure_active"] is False
    
    def test_export_buffer_metrics_with_backpressure(self):
        """Test exporting metrics when backpressure is active."""
        config = BufferConfig(max_size=10, backpressure_threshold=0.8)
        buffer = MetricsBuffer(config=config)
        
        # Fill buffer to trigger backpressure
        for i in range(8):
            buffer.add_entry(self.create_test_entry(f"service_{i}"))
        
        # Try to add one more to trigger backpressure
        try:
            buffer.add_entry(self.create_test_entry("trigger"))
        except BackpressureError:
            pass
        
        metrics = buffer.export_buffer_metrics()
        
        assert metrics["backpressure_active"] is True
        assert metrics["backpressure_events"] == 1
        assert metrics["fill_percentage"] == 80.0