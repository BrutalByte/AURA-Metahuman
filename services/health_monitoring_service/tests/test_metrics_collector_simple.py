"""
Simple test for enhanced MetricsCollector functionality.
"""

import asyncio
import pytest
import tempfile
import shutil
from datetime import datetime
from typing import Dict, Any

from core.metrics_collector import MetricsCollector, CollectorConfig
from core.metrics_buffer import BufferConfig
from core.metrics_storage import StorageConfig
from core.metrics_models import MetricType


class TestMetricsCollectorSimple:
    """Simple test suite for MetricsCollector."""
    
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
                flush_interval=0.1,
                batch_size=10
            ),
            storage_config=StorageConfig(
                storage_path=temp_storage_path,
                hot_retention_hours=1,
                flush_interval_seconds=0.1
            ),
            enable_real_time_processing=False,  # Disable for simpler testing
            enable_validation=True,
            enable_sanitization=True,
            batch_size=10
        )
    
    @pytest.mark.asyncio
    async def test_basic_metrics_collection(self, collector_config):
        """Test basic metrics collection functionality."""
        collector = MetricsCollector(config=collector_config)
        await collector.initialize()
        
        try:
            # Test data
            metrics_data = {
                "cpu_usage": 75.5,
                "memory_usage": {
                    "value": 80.2,
                    "type": "gauge",
                    "tags": {"host": "server1"},
                    "metadata": {"unit": "percent"}
                },
                "request_count": {
                    "value": 1000,
                    "type": "counter"
                }
            }
            
            # Collect metrics
            results = await collector.collect_metrics("test_service", metrics_data)
            
            # Verify results
            assert results["added"] == 3
            assert results["rejected"] == 0
            assert results["errors"] == 0
            
            # Check statistics
            stats = collector.get_collector_stats()
            assert stats["total_metrics_collected"] == 3
            assert stats["collection_errors"] == 0
            
        finally:
            await collector.shutdown()
    
    @pytest.mark.asyncio
    async def test_validation_and_sanitization(self, collector_config):
        """Test metric validation and sanitization."""
        collector = MetricsCollector(config=collector_config)
        await collector.initialize()
        
        try:
            # Test data with validation issues
            metrics_data = {
                "valid_metric": 50.0,
                "": 25.0,  # Invalid empty metric name
                "password_metric": {
                    "value": "password=secret123",  # Should be sanitized
                    "type": "gauge"
                },
                "negative_counter": {
                    "value": -10,
                    "type": "counter"  # Invalid negative counter
                }
            }
            
            results = await collector.collect_metrics("test_service", metrics_data)
            
            # Should collect valid metrics and handle invalid ones
            assert results["added"] >= 1  # At least valid_metric should be added
            assert results["errors"] >= 2  # Empty name and negative counter should cause errors
            
        finally:
            await collector.shutdown()
    
    @pytest.mark.asyncio
    async def test_asynchronous_processing(self, collector_config):
        """Test asynchronous processing doesn't block."""
        collector = MetricsCollector(config=collector_config)
        await collector.initialize()
        
        try:
            import time
            
            # Collect metrics and measure time
            start_time = time.time()
            
            tasks = []
            for i in range(20):
                task = collector.collect_single_metric(
                    service_name=f"service_{i % 3}",
                    metric_name=f"metric_{i}",
                    value=float(i)
                )
                tasks.append(task)
            
            # All collection calls should complete quickly
            results = await asyncio.gather(*tasks)
            collection_time = time.time() - start_time
            
            # Collection should be fast (under 1 second)
            assert collection_time < 1.0
            
            # All should succeed
            assert all(result for result in results)
            
        finally:
            await collector.shutdown()
    
    @pytest.mark.asyncio
    async def test_error_handling(self, collector_config):
        """Test error handling scenarios."""
        collector = MetricsCollector(config=collector_config)
        await collector.initialize()
        
        try:
            # Test invalid service name
            with pytest.raises(ValueError):
                await collector.collect_metrics("", {"metric": 1.0})
            
            # Test invalid metrics data
            with pytest.raises(ValueError):
                await collector.collect_metrics("test_service", None)
            
            # Test empty metrics
            with pytest.raises(ValueError):
                await collector.collect_metrics("test_service", {})
            
        finally:
            await collector.shutdown()
    
    @pytest.mark.asyncio
    async def test_timestamp_handling(self, collector_config):
        """Test custom timestamp handling."""
        collector = MetricsCollector(config=collector_config)
        await collector.initialize()
        
        try:
            base_time = datetime.utcnow()
            
            # Test with custom timestamp
            metrics_data = {
                "timestamped_metric": {
                    "value": 100.0,
                    "type": "gauge",
                    "timestamp": base_time.isoformat()
                }
            }
            
            results = await collector.collect_metrics("test_service", metrics_data)
            assert results["added"] == 1
            assert results["errors"] == 0
            
        finally:
            await collector.shutdown()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])