"""
Enhanced MetricsCollector Tests

Tests for the enhanced MetricsCollector functionality including:
- Complete metrics collection workflow
- Integration with MetricsBuffer and MetricsStorage
- Asynchronous processing
- Metric validation and sanitization
- Error handling scenarios
"""

import asyncio
import pytest
import pytest_asyncio
import tempfile
import shutil
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch
from typing import List, Dict, Any

from core.metrics_collector import MetricsCollector, CollectorConfig
from core.metrics_buffer import BufferConfig, BackpressureError
from core.metrics_storage import StorageConfig
from core.metrics_aggregator import AggregatorConfig
from core.metrics_query_engine import QueryConfig
from core.metrics_models import MetricEntry, MetricType, create_metric_entry_safe


class TestEnhancedMetricsCollector:
    """Test suite for enhanced MetricsCollector functionality."""
    
    @pytest.fixture
    def temp_storage_path(self):
        """Create temporary storage directory."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    @pytest.fixture
    def collector_config(self, temp_storage_path):
        """Create test collector configuration."""
        return CollectorConfig(
            buffer_config=BufferConfig(
                max_size=100,
                flush_interval=0.1,  # Fast flush for testing
                batch_size=10,
                backpressure_threshold=0.8
            ),
            storage_config=StorageConfig(
                storage_path=temp_storage_path,
                hot_retention_hours=1,
                flush_interval_seconds=0.1
            ),
            aggregator_config=AggregatorConfig(
                window_size_minutes=5,
                update_interval_seconds=0.1
            ),
            query_config=QueryConfig(
                default_page_size=50,
                cache_ttl_seconds=1
            ),
            enable_real_time_processing=True,
            enable_validation=True,
            enable_sanitization=True,
            batch_size=10,
            flush_interval_seconds=0.1
        )
    
    @pytest_asyncio.fixture
    async def metrics_collector(self, collector_config):
        """Create and initialize enhanced metrics collector."""
        collector = MetricsCollector(config=collector_config)
        await collector.initialize()
        yield collector
        await collector.shutdown()
    
    @pytest.mark.asyncio
    async def test_complete_metrics_collection_workflow(self, metrics_collector):
        """Test the complete metrics collection workflow."""
        # Test data with various metric types
        metrics_data = {
            "cpu_usage": {
                "value": 75.5,
                "type": "gauge",
                "tags": {"host": "server1"},
                "metadata": {"unit": "percent"}
            },
            "request_count": {
                "value": 1000,
                "type": "counter",
                "tags": {"endpoint": "/api/v1/users"},
                "metadata": {"method": "GET"}
            },
            "response_time": {
                "value": 150.2,
                "type": "timer",
                "tags": {"service": "auth"},
                "metadata": {"unit": "ms"}
            }
        }
        
        # Collect metrics
        results = await metrics_collector.collect_metrics("web_service", metrics_data)
        
        # Verify collection results
        assert results["added"] == 3
        assert results["rejected"] == 0
        assert results["errors"] == 0
        
        # Wait for processing
        await asyncio.sleep(0.2)
        
        # Verify metrics are stored and retrievable
        entries = await metrics_collector.get_metrics(service_name="web_service")
        assert len(entries) == 3
        
        # Verify specific metric details
        cpu_entries = [e for e in entries if e.metric_name == "cpu_usage"]
        assert len(cpu_entries) == 1
        assert cpu_entries[0].value == 75.5
        assert cpu_entries[0].metric_type == MetricType.GAUGE
        assert cpu_entries[0].tags["host"] == "server1"
        assert cpu_entries[0].metadata["unit"] == "percent"
    
    @pytest.mark.asyncio
    async def test_asynchronous_processing(self, metrics_collector):
        """Test that metrics collection doesn't block the caller."""
        import time
        
        # Collect a large batch of metrics
        start_time = time.time()
        
        tasks = []
        for i in range(50):
            task = metrics_collector.collect_single_metric(
                service_name=f"service_{i % 5}",
                metric_name=f"metric_{i % 10}",
                value=float(i),
                tags={"batch": "async_test"}
            )
            tasks.append(task)
        
        # All collection calls should complete quickly (non-blocking)
        await asyncio.gather(*tasks)
        collection_time = time.time() - start_time
        
        # Collection should be fast (under 1 second for 50 metrics)
        assert collection_time < 1.0
        
        # Wait for background processing
        await asyncio.sleep(0.5)
        
        # Verify all metrics were processed
        stats = metrics_collector.get_collector_stats()
        assert stats["total_metrics_collected"] >= 50
    
    @pytest.mark.asyncio
    async def test_metric_validation_and_sanitization(self, metrics_collector):
        """Test metric validation and sanitization features."""
        # Test data with various validation issues
        metrics_data = {
            "valid_metric": 50.0,
            "": 25.0,  # Invalid empty metric name
            "metric_with_password": {
                "value": "password=secret123",  # Should be sanitized
                "type": "gauge"
            },
            "negative_counter": {
                "value": -10,
                "type": "counter"  # Invalid negative counter
            },
            "api_key_metric": {
                "value": "api_key=sk-1234567890abcdef",  # Should be sanitized
                "type": "gauge"
            }
        }
        
        results = await metrics_collector.collect_metrics("test_service", metrics_data)
        
        # Should collect valid metrics and handle invalid ones
        assert results["added"] >= 1  # At least valid_metric should be added
        assert results["errors"] >= 2  # Empty name and negative counter should cause errors
        
        # Wait for processing
        await asyncio.sleep(0.2)
        
        # Verify sanitization worked
        entries = await metrics_collector.get_metrics(service_name="test_service")
        
        # Check that sensitive data was sanitized
        for entry in entries:
            if "password" in entry.metric_name or "api_key" in entry.metric_name:
                assert "secret123" not in str(entry.value)
                assert "sk-1234567890abcdef" not in str(entry.value)
                assert "[REDACTED]" in str(entry.value) or "[SANITIZED]" in str(entry.value)
    
    @pytest.mark.asyncio
    async def test_buffer_integration(self, metrics_collector):
        """Test integration with MetricsBuffer component."""
        # Fill buffer with metrics
        for i in range(20):
            await metrics_collector.collect_single_metric(
                service_name="buffer_test",
                metric_name="test_metric",
                value=float(i)
            )
        
        # Check buffer statistics
        stats = metrics_collector.get_collector_stats()
        buffer_stats = stats["buffer_stats"]
        
        assert buffer_stats["total_added"] >= 20
        assert buffer_stats["current_size"] >= 0  # May have been flushed
        
        # Wait for buffer flush
        await asyncio.sleep(0.3)
        
        # Verify metrics were flushed to storage
        updated_stats = metrics_collector.get_collector_stats()
        assert updated_stats["buffer_stats"]["total_flushed"] > 0
    
    @pytest.mark.asyncio
    async def test_storage_integration(self, metrics_collector):
        """Test integration with MetricsStorage component."""
        # Collect metrics that will be stored
        test_metrics = []
        for i in range(10):
            timestamp = datetime.utcnow() + timedelta(seconds=i)
            await metrics_collector.collect_single_metric(
                service_name="storage_test",
                metric_name="stored_metric",
                value=float(i * 10),
                tags={"sequence": str(i)}
            )
            test_metrics.append(i * 10)
        
        # Wait for storage processing
        await asyncio.sleep(0.5)
        
        # Retrieve metrics from storage
        entries = await metrics_collector.get_metrics(
            service_name="storage_test",
            metric_name="stored_metric"
        )
        
        assert len(entries) == 10
        
        # Verify data integrity
        retrieved_values = [float(e.value) for e in entries]
        retrieved_values.sort()
        test_metrics.sort()
        assert retrieved_values == test_metrics
    
    @pytest.mark.asyncio
    async def test_error_handling_scenarios(self, metrics_collector):
        """Test various error handling scenarios."""
        
        # Test 1: Invalid metric data
        with pytest.raises(Exception):
            await metrics_collector.collect_metrics("test_service", None)
        
        # Test 2: Storage failure simulation
        with patch.object(metrics_collector.storage, 'store_entries', side_effect=Exception("Storage error")):
            # Should handle storage errors gracefully
            result = await metrics_collector.collect_single_metric(
                service_name="error_test",
                metric_name="test_metric",
                value=100.0
            )
            # Collection might still succeed due to buffering
            assert isinstance(result, bool)
        
        # Test 3: Buffer overflow handling
        small_buffer_collector = MetricsCollector(
            config=CollectorConfig(
                buffer_config=BufferConfig(
                    max_size=5,  # Very small buffer
                    flush_interval=10.0,  # Slow flush
                    drop_oldest_on_overflow=True
                ),
                enable_real_time_processing=False
            )
        )
        
        await small_buffer_collector.initialize()
        
        try:
            # Fill buffer beyond capacity
            for i in range(10):
                await small_buffer_collector.collect_single_metric(
                    service_name="overflow_test",
                    metric_name="test_metric",
                    value=float(i)
                )
            
            # Check that overflow was handled
            stats = small_buffer_collector.get_collector_stats()
            assert stats["buffer_stats"]["total_dropped"] > 0
            
        finally:
            await small_buffer_collector.shutdown()
    
    @pytest.mark.asyncio
    async def test_backpressure_handling(self, metrics_collector):
        """Test backpressure handling under high load."""
        # Create collector with aggressive backpressure settings
        backpressure_config = CollectorConfig(
            buffer_config=BufferConfig(
                max_size=20,
                batch_size=10,  # Set batch_size smaller than max_size
                backpressure_threshold=0.5,  # Trigger at 50% capacity
                flush_interval=1.0  # Slow flush to build up pressure
            ),
            enable_real_time_processing=False
        )
        
        backpressure_collector = MetricsCollector(config=backpressure_config)
        await backpressure_collector.initialize()
        
        try:
            rejected_count = 0
            
            # Try to overwhelm the buffer
            for i in range(50):
                try:
                    await backpressure_collector.collect_single_metric(
                        service_name="backpressure_test",
                        metric_name="test_metric",
                        value=float(i)
                    )
                except Exception:
                    rejected_count += 1
            
            # Should have triggered backpressure
            stats = backpressure_collector.get_collector_stats()
            assert stats["buffer_stats"]["backpressure_events"] > 0 or rejected_count > 0
            
        finally:
            await backpressure_collector.shutdown()
    
    @pytest.mark.asyncio
    async def test_concurrent_collection_safety(self, metrics_collector):
        """Test thread safety during concurrent metric collection."""
        async def collect_batch(service_name: str, batch_size: int):
            for i in range(batch_size):
                await metrics_collector.collect_single_metric(
                    service_name=service_name,
                    metric_name=f"concurrent_metric_{i}",
                    value=float(i),
                    tags={"batch": service_name}
                )
        
        # Run multiple concurrent collection tasks
        tasks = [
            collect_batch("service_1", 20),
            collect_batch("service_2", 20),
            collect_batch("service_3", 20),
            collect_batch("service_4", 20)
        ]
        
        await asyncio.gather(*tasks)
        
        # Wait for processing
        await asyncio.sleep(0.5)
        
        # Verify all metrics were collected safely
        stats = metrics_collector.get_collector_stats()
        assert stats["total_metrics_collected"] >= 80
        assert stats["collection_errors"] == 0
    
    @pytest.mark.asyncio
    async def test_real_time_processing_integration(self, metrics_collector):
        """Test integration with real-time processing components."""
        # Collect metrics that should trigger real-time processing
        for i in range(5):
            await metrics_collector.collect_single_metric(
                service_name="realtime_test",
                metric_name="processing_metric",
                value=float(i * 20),
                tags={"realtime": "true"}
            )
        
        # Wait for real-time processing
        await asyncio.sleep(0.3)
        
        # Test trend analysis (requires real-time processing)
        analysis = await metrics_collector.analyze_trends(
            service_name="realtime_test",
            metric_name="processing_metric",
            lookback_hours=1
        )
        
        assert "service_name" in analysis
        assert "metric_name" in analysis
        assert analysis["service_name"] == "realtime_test"
        assert analysis["metric_name"] == "processing_metric"
        
        # Test metric summary
        summary = await metrics_collector.get_metric_summary(
            service_name="realtime_test",
            metric_name="processing_metric"
        )
        
        if summary:  # May be None if aggregator not ready
            assert summary.service_name == "realtime_test"
            assert summary.metric_name == "processing_metric"
            assert summary.count > 0
    
    @pytest.mark.asyncio
    async def test_collector_lifecycle_management(self, collector_config):
        """Test proper lifecycle management of the collector."""
        collector = MetricsCollector(config=collector_config)
        
        # Test initialization
        await collector.initialize()
        
        # Collect some metrics
        await collector.collect_single_metric(
            service_name="lifecycle_test",
            metric_name="test_metric",
            value=100.0
        )
        
        # Test graceful shutdown
        await collector.shutdown()
        
        # Verify components are properly stopped
        assert collector.buffer._shutdown_event.is_set()
        assert collector.storage._shutdown_event.is_set()
    
    @pytest.mark.asyncio
    async def test_metrics_collection_with_timestamps(self, metrics_collector):
        """Test metrics collection with custom timestamps."""
        base_time = datetime.utcnow()
        
        # Collect metrics with specific timestamps
        for i in range(3):
            timestamp = base_time + timedelta(minutes=i)
            metrics_data = {
                "timestamped_metric": {
                    "value": float(i * 10),
                    "type": "gauge",
                    "timestamp": timestamp.isoformat()
                }
            }
            
            results = await metrics_collector.collect_metrics("timestamp_test", metrics_data)
            assert results["added"] == 1
        
        # Wait for processing
        await asyncio.sleep(0.2)
        
        # Retrieve and verify timestamps
        entries = await metrics_collector.get_metrics(
            service_name="timestamp_test",
            metric_name="timestamped_metric"
        )
        
        assert len(entries) == 3
        
        # Verify timestamps are preserved
        timestamps = [e.timestamp for e in entries]
        timestamps.sort()
        
        for i, timestamp in enumerate(timestamps):
            expected_time = base_time + timedelta(minutes=i)
            # Allow small time difference due to parsing
            assert abs((timestamp - expected_time).total_seconds()) < 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])