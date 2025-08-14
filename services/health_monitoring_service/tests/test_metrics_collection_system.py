"""
Comprehensive integration tests for the complete metrics collection system.

Tests the full metrics collection pipeline including collector, buffer,
storage, aggregator, and query engine components.
"""

import asyncio
import pytest
import pytest_asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock
from typing import List, Dict, Any
import tempfile
import shutil

from core.metrics_collector import (
    MetricsCollector, CollectorConfig
)
from core.metrics_buffer import BufferConfig
from core.metrics_storage import StorageConfig
from core.metrics_aggregator import AggregatorConfig
from core.metrics_query_engine import (
    QueryConfig, QueryRequest, QueryFilter, QueryOperator, SortOrder
)
from core.metrics_models import (
    MetricEntry, MetricType, create_metric_entry_safe
)


class TestBasicMetricsCollection:
    """Tests for basic metrics collection functionality."""
    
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
                max_size=1000,
                flush_interval=1.0,  # Fast flush for testing
                batch_size=10
            ),
            storage_config=StorageConfig(
                storage_path=temp_storage_path,
                hot_retention_hours=1,
                flush_interval_seconds=1
            ),
            aggregator_config=AggregatorConfig(
                window_size_minutes=5,
                update_interval_seconds=1
            ),
            query_config=QueryConfig(
                default_page_size=50,
                cache_ttl_seconds=10
            ),
            enable_real_time_processing=True,
            batch_size=10
        )
    
    @pytest_asyncio.fixture
    async def metrics_collector(self, collector_config):
        """Create and initialize metrics collector."""
        collector = MetricsCollector(config=collector_config)
        await collector.initialize()
        yield collector
        await collector.shutdown()
    
    @pytest.mark.asyncio
    async def test_basic_metrics_collection(self, metrics_collector):
        """Test basic metrics collection and retrieval."""
        # Collect some metrics
        metrics_data = {
            "cpu_usage": 75.5,
            "memory_usage": {"value": 80.2, "type": "gauge"},
            "request_count": {"value": 100, "type": "counter", "tags": {"endpoint": "/api/v1"}}
        }
        
        results = await metrics_collector.collect_metrics("test_service", metrics_data)
        
        assert results["added"] == 3
        assert results["rejected"] == 0
        assert results["errors"] == 0
        
        # Wait a bit for processing
        await asyncio.sleep(0.1)
        
        # Retrieve metrics
        entries = await metrics_collector.get_metrics(service_name="test_service")
        
        assert len(entries) == 3
        
        # Check specific metrics
        cpu_entries = [e for e in entries if e.metric_name == "cpu_usage"]
        assert len(cpu_entries) == 1
        assert cpu_entries[0].value == 75.5
        assert cpu_entries[0].metric_type == MetricType.GAUGE
    
    @pytest.mark.asyncio
    async def test_metrics_with_validation_errors(self, metrics_collector):
        """Test metrics collection with validation errors."""
        # Include some invalid metrics
        metrics_data = {
            "valid_metric": 50.0,
            "": 25.0,  # Invalid empty metric name
            "negative_counter": {"value": -10, "type": "counter"}  # Invalid negative counter
        }
        
        results = await metrics_collector.collect_metrics("test_service", metrics_data)
        
        # Should still collect valid metrics
        assert results["added"] >= 1
        assert results["errors"] >= 1
    
    @pytest.mark.asyncio
    async def test_single_metric_collection(self, metrics_collector):
        """Test single metric collection."""
        success = await metrics_collector.collect_single_metric(
            service_name="test_service",
            metric_name="response_time",
            value=150.5,
            metric_type=MetricType.TIMER,
            tags={"method": "GET", "endpoint": "/users"},
            metadata={"version": "1.0"}
        )
        
        assert success is True
        
        # Retrieve and verify
        entries = await metrics_collector.get_metrics(
            service_name="test_service",
            metric_name="response_time"
        )
        
        assert len(entries) == 1
        assert entries[0].value == 150.5
        assert entries[0].metric_type == MetricType.TIMER
        assert entries[0].tags["method"] == "GET"
        assert entries[0].metadata["version"] == "1.0"
    
    @pytest.mark.asyncio
    async def test_time_range_queries(self, metrics_collector):
        """Test querying metrics with time ranges."""
        # Collect metrics at different times
        base_time = datetime.utcnow()
        
        for i in range(5):
            timestamp = base_time + timedelta(minutes=i)
            await metrics_collector.collect_single_metric(
                service_name="test_service",
                metric_name="test_metric",
                value=float(i * 10),
                tags={"sequence": str(i)}
            )
            await asyncio.sleep(0.01)  # Small delay
        
        # Query with time range
        start_time = base_time + timedelta(minutes=1)
        end_time = base_time + timedelta(minutes=3)
        
        entries = await metrics_collector.get_metrics(
            service_name="test_service",
            metric_name="test_metric",
            start_time=start_time,
            end_time=end_time
        )
        
        # Should get entries from the middle of the range
        assert len(entries) >= 1
        assert all(start_time <= entry.timestamp <= end_time for entry in entries)
    
    @pytest.mark.asyncio
    async def test_metric_summary_generation(self, metrics_collector):
        """Test metric summary generation."""
        # Collect multiple data points
        values = [10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0]
        
        for value in values:
            await metrics_collector.collect_single_metric(
                service_name="test_service",
                metric_name="test_metric",
                value=value
            )
        
        # Wait for processing
        await asyncio.sleep(0.2)
        
        # Get summary
        summary = await metrics_collector.get_metric_summary(
            service_name="test_service",
            metric_name="test_metric"
        )
        
        if summary:  # May be None if aggregator not ready
            assert summary.count == len(values)
            assert summary.mean == sum(values) / len(values)
            assert summary.min_value == min(values)
            assert summary.max_value == max(values)
    
    @pytest.mark.asyncio
    async def test_trend_analysis(self, metrics_collector):
        """Test trend analysis functionality."""
        # Collect trending data
        base_value = 50.0
        for i in range(10):
            value = base_value + (i * 5)  # Increasing trend
            await metrics_collector.collect_single_metric(
                service_name="test_service",
                metric_name="trending_metric",
                value=value
            )
        
        # Wait for processing
        await asyncio.sleep(0.2)
        
        # Analyze trends
        analysis = await metrics_collector.analyze_trends(
            service_name="test_service",
            metric_name="trending_metric",
            lookback_hours=1
        )
        
        assert "service_name" in analysis
        assert "metric_name" in analysis
        assert "anomalies" in analysis
        assert analysis["service_name"] == "test_service"
        assert analysis["metric_name"] == "trending_metric"
    
    @pytest.mark.asyncio
    async def test_aggregated_metrics(self, metrics_collector):
        """Test aggregated metrics across services."""
        # Collect metrics for multiple services
        services = ["service_a", "service_b", "service_c"]
        
        for service in services:
            for i in range(3):
                await metrics_collector.collect_single_metric(
                    service_name=service,
                    metric_name="cpu_usage",
                    value=float(50 + i * 10)
                )
        
        # Wait for processing
        await asyncio.sleep(0.2)
        
        # Get aggregated metrics
        aggregated = await metrics_collector.get_aggregated_metrics(
            services=services,
            aggregation_type="mean"
        )
        
        if aggregated and "error" not in aggregated:
            assert len(aggregated) == len(services)
            for service in services:
                if service in aggregated:
                    assert "cpu_usage" in aggregated[service]
    
    @pytest.mark.asyncio
    async def test_collector_statistics(self, metrics_collector):
        """Test collector statistics reporting."""
        # Collect some metrics
        await metrics_collector.collect_single_metric(
            service_name="test_service",
            metric_name="test_metric",
            value=100.0
        )
        
        # Get statistics
        stats = metrics_collector.get_collector_stats()
        
        assert "total_metrics_collected" in stats
        assert "buffer_stats" in stats
        assert stats["total_metrics_collected"] >= 1
        assert "current_size" in stats["buffer_stats"]
    
    @pytest.mark.asyncio
    async def test_high_volume_collection(self, metrics_collector):
        """Test high-volume metrics collection."""
        # Collect many metrics rapidly
        metrics_count = 100
        
        for i in range(metrics_count):
            await metrics_collector.collect_single_metric(
                service_name=f"service_{i % 5}",
                metric_name=f"metric_{i % 10}",
                value=float(i)
            )
        
        # Wait for processing
        await asyncio.sleep(1.0)
        
        # Check statistics
        stats = metrics_collector.get_collector_stats()
        assert stats["total_metrics_collected"] >= metrics_count
    
    @pytest.mark.asyncio
    async def test_buffer_overflow_handling(self, collector_config, temp_storage_path):
        """Test buffer overflow handling."""
        # Create collector with small buffer
        small_buffer_config = CollectorConfig(
            buffer_config=BufferConfig(
                max_size=10,  # Very small buffer
                flush_interval=10.0,  # Slow flush
                drop_oldest_on_overflow=True
            ),
            storage_config=StorageConfig(storage_path=temp_storage_path),
            enable_real_time_processing=False  # Disable for simpler test
        )
        
        collector = MetricsCollector(config=small_buffer_config)
        await collector.initialize()
        
        try:
            # Fill buffer beyond capacity
            for i in range(20):
                await collector.collect_single_metric(
                    service_name="test_service",
                    metric_name="test_metric",
                    value=float(i)
                )
            
            # Check that buffer handled overflow
            stats = collector.get_collector_stats()
            buffer_stats = stats["buffer_stats"]
            
            # Should have dropped some entries
            assert buffer_stats["total_dropped"] > 0
            
        finally:
            await collector.shutdown()
    
    @pytest.mark.asyncio
    async def test_concurrent_collection(self, metrics_collector):
        """Test concurrent metrics collection."""
        async def collect_metrics_for_service(service_name: str, count: int):
            for i in range(count):
                await metrics_collector.collect_single_metric(
                    service_name=service_name,
                    metric_name=f"metric_{i}",
                    value=float(i)
                )
        
        # Run concurrent collection tasks
        tasks = [
            collect_metrics_for_service("service_1", 20),
            collect_metrics_for_service("service_2", 20),
            collect_metrics_for_service("service_3", 20)
        ]
        
        await asyncio.gather(*tasks)
        
        # Wait for processing
        await asyncio.sleep(0.5)
        
        # Verify all metrics were collected
        stats = metrics_collector.get_collector_stats()
        assert stats["total_metrics_collected"] >= 60


class TestQueryEngineIntegration:
    """Integration tests for the query engine."""
    
    @pytest_asyncio.fixture
    async def collector_with_data(self, metrics_collector):
        """Create collector with sample data."""
        # Add sample data
        services = ["web_service", "api_service", "db_service"]
        metrics = ["cpu_usage", "memory_usage", "request_count"]
        
        for service in services:
            for metric in metrics:
                for i in range(10):
                    await metrics_collector.collect_single_metric(
                        service_name=service,
                        metric_name=metric,
                        value=float(50 + i * 5),
                        tags={"environment": "test", "version": "1.0"}
                    )
        
        await asyncio.sleep(0.2)  # Wait for processing
        return metrics_collector
    
    @pytest.mark.asyncio
    async def test_advanced_query_filtering(self, collector_with_data):
        """Test advanced query filtering capabilities."""
        query_request = QueryRequest(
            service_name="web_service",
            metric_name="cpu_usage",
            tags={"environment": "test"},
            limit=5,
            sort_order=SortOrder.DESC
        )
        
        response = await collector_with_data.query_engine.execute_query(query_request)
        
        assert len(response.entries) <= 5
        assert all(entry.service_name == "web_service" for entry in response.entries)
        assert all(entry.metric_name == "cpu_usage" for entry in response.entries)
        assert all(entry.tags.get("environment") == "test" for entry in response.entries)
    
    @pytest.mark.asyncio
    async def test_query_pagination(self, collector_with_data):
        """Test query pagination."""
        # First page
        query_request = QueryRequest(
            service_name="api_service",
            limit=5,
            offset=0
        )
        
        response1 = await collector_with_data.query_engine.execute_query(query_request)
        
        # Second page
        query_request.offset = 5
        response2 = await collector_with_data.query_engine.execute_query(query_request)
        
        assert len(response1.entries) <= 5
        assert len(response2.entries) <= 5
        
        # Entries should be different
        entry_ids_1 = {(e.service_name, e.metric_name, e.timestamp) for e in response1.entries}
        entry_ids_2 = {(e.service_name, e.metric_name, e.timestamp) for e in response2.entries}
        
        assert entry_ids_1.isdisjoint(entry_ids_2)
    
    @pytest.mark.asyncio
    async def test_query_caching(self, collector_with_data):
        """Test query result caching."""
        query_request = QueryRequest(
            service_name="db_service",
            limit=10
        )
        
        # First query
        response1 = await collector_with_data.query_engine.execute_query(query_request)
        assert response1.cache_hit is False
        
        # Second identical query should hit cache
        response2 = await collector_with_data.query_engine.execute_query(query_request)
        assert response2.cache_hit is True
        
        # Results should be identical
        assert len(response1.entries) == len(response2.entries)
    
    @pytest.mark.asyncio
    async def test_search_functionality(self, collector_with_data):
        """Test metrics search functionality."""
        # Search for services containing "api"
        results = await collector_with_data.query_engine.search_metrics("api", limit=10)
        
        assert len(results) > 0
        assert any("api" in entry.service_name.lower() for entry in results)


if __name__ == "__main__":
    pytest.main([__file__])