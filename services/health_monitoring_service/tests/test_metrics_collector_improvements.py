"""
Unit tests for MetricsCollector improvements.

Tests the refactored methods, factory patterns, and enhanced error handling
introduced in the metrics collector improvements.
"""

import asyncio
import pytest
import pytest_asyncio
import tempfile
import shutil
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch
from typing import List, Dict, Any

from core.metrics_collector import MetricsCollector, CollectorConfig
from core.metrics_buffer import BufferConfig
from core.metrics_storage import StorageConfig
from core.metrics_models import MetricEntry, MetricType
from core.metrics_error_handler import MetricsErrorType
from core.metrics_validator import ValidationError


class TestMetricsCollectorRefactoring:
    """Test the refactored MetricsCollector methods."""
    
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
            buffer_config=BufferConfig(max_size=100, flush_interval=0.1),
            storage_config=StorageConfig(storage_path=temp_storage_path),
            enable_real_time_processing=False,  # Simplify for testing
            batch_size=10
        )
    
    @pytest_asyncio.fixture
    async def metrics_collector(self, collector_config):
        """Create metrics collector for testing."""
        collector = MetricsCollector(config=collector_config)
        await collector.initialize()
        yield collector
        await collector.shutdown()
    
    def test_validate_collection_inputs_valid(self, metrics_collector):
        """Test input validation with valid inputs."""
        # Should not raise any exception
        metrics_collector._validate_collection_inputs("test_service", {"metric": 1.0})
    
    def test_validate_collection_inputs_invalid_service_name(self, metrics_collector):
        """Test input validation with invalid service name."""
        with pytest.raises(ValueError, match="service_name must be a non-empty string"):
            metrics_collector._validate_collection_inputs("", {"metric": 1.0})
        
        with pytest.raises(ValueError, match="service_name must be a non-empty string"):
            metrics_collector._validate_collection_inputs(None, {"metric": 1.0})
    
    def test_validate_collection_inputs_invalid_metrics(self, metrics_collector):
        """Test input validation with invalid metrics."""
        with pytest.raises(ValueError, match="metrics must be a non-empty dictionary"):
            metrics_collector._validate_collection_inputs("test_service", {})
        
        with pytest.raises(ValueError, match="metrics must be a non-empty dictionary"):
            metrics_collector._validate_collection_inputs("test_service", None)
    
    def test_create_initial_results(self, metrics_collector):
        """Test initial results creation."""
        results = metrics_collector._create_initial_results()
        
        assert results == {"added": 0, "rejected": 0, "errors": 0}
        assert isinstance(results, dict)
    
    def test_calculate_adaptive_batch_size(self, metrics_collector):
        """Test adaptive batch size calculation."""
        # Small batch - should return total count
        assert metrics_collector._calculate_adaptive_batch_size(5) == 5
        
        # Medium batch - should return half
        assert metrics_collector._calculate_adaptive_batch_size(50) == 25
        
        # Large batch - should return configured batch size
        assert metrics_collector._calculate_adaptive_batch_size(200) == 10  # config.batch_size
    
    @pytest.mark.asyncio
    async def test_process_metrics_batch(self, metrics_collector):
        """Test processing a batch of metrics."""
        current_time = datetime.utcnow()
        batch = [
            ("valid_metric", 100.0),
            ("another_metric", {"value": 200.0, "type": "gauge"})
        ]
        results = {"added": 0, "rejected": 0, "errors": 0}
        
        entries = await metrics_collector._process_metrics_batch(
            batch, "test_service", current_time, results
        )
        
        assert len(entries) == 2
        assert all(isinstance(entry, MetricEntry) for entry in entries)
        assert entries[0].metric_name == "valid_metric"
        assert entries[1].metric_name == "another_metric"
    
    @pytest.mark.asyncio
    async def test_create_metric_entry_valid(self, metrics_collector):
        """Test creating a valid metric entry."""
        current_time = datetime.utcnow()
        
        entry = await metrics_collector._create_metric_entry(
            "test_service", "test_metric", 100.0, current_time
        )
        
        assert entry is not None
        assert entry.service_name == "test_service"
        assert entry.metric_name == "test_metric"
        assert entry.value == 100.0
        assert entry.metric_type == MetricType.GAUGE
    
    @pytest.mark.asyncio
    async def test_create_metric_entry_invalid_name(self, metrics_collector):
        """Test creating metric entry with invalid name."""
        current_time = datetime.utcnow()
        
        entry = await metrics_collector._create_metric_entry(
            "test_service", "", 100.0, current_time
        )
        
        assert entry is None
    
    def test_parse_metric_data_simple_value(self, metrics_collector):
        """Test parsing simple metric value."""
        current_time = datetime.utcnow()
        
        result = metrics_collector._parse_metric_data(100.0, "test_metric", current_time)
        
        assert result is not None
        value, metric_type, tags, metadata, timestamp = result
        assert value == 100.0
        assert metric_type == MetricType.GAUGE
        assert tags == {}
        assert metadata == {}
        assert timestamp == current_time
    
    def test_parse_metric_data_structured(self, metrics_collector):
        """Test parsing structured metric data."""
        current_time = datetime.utcnow()
        metric_data = {
            "value": 200.0,
            "type": "counter",
            "tags": {"env": "test"},
            "metadata": {"unit": "requests"}
        }
        
        result = metrics_collector._parse_metric_data(metric_data, "test_metric", current_time)
        
        assert result is not None
        value, metric_type, tags, metadata, timestamp = result
        assert value == 200.0
        assert metric_type == MetricType.COUNTER
        assert tags == {"env": "test"}
        assert metadata == {"unit": "requests"}
    
    def test_parse_metric_data_missing_value(self, metrics_collector):
        """Test parsing metric data with missing value."""
        current_time = datetime.utcnow()
        metric_data = {"type": "gauge", "tags": {}}
        
        result = metrics_collector._parse_metric_data(metric_data, "test_metric", current_time)
        
        assert result is None
    
    def test_parse_timestamp_valid_string(self, metrics_collector):
        """Test parsing valid timestamp string."""
        current_time = datetime.utcnow()
        timestamp_str = "2023-12-01T10:00:00Z"
        
        result = metrics_collector._parse_timestamp(timestamp_str, current_time, "test_metric")
        
        assert isinstance(result, datetime)
        assert result.year == 2023
        assert result.month == 12
        assert result.day == 1
    
    def test_parse_timestamp_invalid_string(self, metrics_collector):
        """Test parsing invalid timestamp string."""
        current_time = datetime.utcnow()
        
        result = metrics_collector._parse_timestamp("invalid", current_time, "test_metric")
        
        assert result == current_time
    
    def test_parse_timestamp_datetime_object(self, metrics_collector):
        """Test parsing datetime object."""
        current_time = datetime.utcnow()
        test_time = datetime(2023, 12, 1, 10, 0, 0)
        
        result = metrics_collector._parse_timestamp(test_time, current_time, "test_metric")
        
        assert result == test_time
    
    def test_validate_metric_value_valid_numeric(self, metrics_collector):
        """Test validating valid numeric values."""
        assert metrics_collector._validate_metric_value(100.0, MetricType.GAUGE, "test") is True
        assert metrics_collector._validate_metric_value(50, MetricType.COUNTER, "test") is True
        assert metrics_collector._validate_metric_value(1.5, MetricType.TIMER, "test") is True
    
    def test_validate_metric_value_invalid_type(self, metrics_collector):
        """Test validating invalid value types."""
        assert metrics_collector._validate_metric_value([], MetricType.GAUGE, "test") is False
        assert metrics_collector._validate_metric_value({}, MetricType.COUNTER, "test") is False
        assert metrics_collector._validate_metric_value(None, MetricType.TIMER, "test") is False
    
    def test_validate_metric_value_negative_counter(self, metrics_collector):
        """Test validating negative counter values."""
        assert metrics_collector._validate_metric_value(-10, MetricType.COUNTER, "test") is False
        assert metrics_collector._validate_metric_value(-1.5, MetricType.COUNTER, "test") is False
    
    def test_validate_metric_value_valid_string(self, metrics_collector):
        """Test validating string values."""
        assert metrics_collector._validate_metric_value("healthy", MetricType.GAUGE, "test") is True
        assert metrics_collector._validate_metric_value("active", MetricType.GAUGE, "test") is True
    
    def test_finalize_collection_results(self, metrics_collector):
        """Test finalizing collection results."""
        results = {"added": 5, "rejected": 1, "errors": 0}
        initial_collected = metrics_collector._total_metrics_collected
        
        final_results = metrics_collector._finalize_collection_results(results, "test_service")
        
        assert final_results == results
        assert metrics_collector._total_metrics_collected == initial_collected + 5
    
    @pytest.mark.asyncio
    async def test_handle_collection_error(self, metrics_collector):
        """Test handling collection errors."""
        error = Exception("Test error")
        metrics = {"metric1": 1.0, "metric2": 2.0}
        results = {"added": 0, "rejected": 0, "errors": 0}
        initial_errors = metrics_collector._collection_errors
        
        final_results = await metrics_collector._handle_collection_error(
            error, "test_service", metrics, results
        )
        
        assert final_results["errors"] == 2  # Number of metrics
        assert metrics_collector._collection_errors == initial_errors + 1


class TestFactoryMethods:
    """Test the factory methods for component creation."""
    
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
            buffer_config=BufferConfig(max_size=100),
            storage_config=StorageConfig(storage_path=temp_storage_path),
            enable_real_time_processing=True
        )
    
    def test_create_buffer(self, collector_config):
        """Test buffer factory method."""
        collector = MetricsCollector(config=collector_config)
        
        buffer = collector._create_buffer()
        
        assert buffer is not None
        assert buffer.config.max_size == 100
        assert buffer.flush_callback == collector._handle_buffer_flush
    
    def test_create_storage(self, collector_config):
        """Test storage factory method."""
        collector = MetricsCollector(config=collector_config)
        
        storage = collector._create_storage()
        
        assert storage is not None
        assert storage.config == collector_config.storage_config
    
    def test_create_aggregator_enabled(self, collector_config):
        """Test aggregator factory method when enabled."""
        collector_config.enable_real_time_processing = True
        collector = MetricsCollector(config=collector_config)
        
        aggregator = collector._create_aggregator()
        
        assert aggregator is not None
    
    def test_create_aggregator_disabled(self, collector_config):
        """Test aggregator factory method when disabled."""
        collector_config.enable_real_time_processing = False
        collector = MetricsCollector(config=collector_config)
        
        aggregator = collector._create_aggregator()
        
        assert aggregator is None
    
    def test_create_query_engine(self, collector_config):
        """Test query engine factory method."""
        collector = MetricsCollector(config=collector_config)
        
        query_engine = collector._create_query_engine()
        
        assert query_engine is not None
        assert query_engine.storage == collector.storage


class TestCollectionPipeline:
    """Test the complete collection pipeline."""
    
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
            buffer_config=BufferConfig(max_size=100, flush_interval=0.1),
            storage_config=StorageConfig(storage_path=temp_storage_path),
            enable_real_time_processing=False,
            enable_validation=True,
            batch_size=5
        )
    
    @pytest_asyncio.fixture
    async def metrics_collector(self, collector_config):
        """Create metrics collector for testing."""
        collector = MetricsCollector(config=collector_config)
        await collector.initialize()
        yield collector
        await collector.shutdown()
    
    @pytest.mark.asyncio
    async def test_execute_collection_pipeline_success(self, metrics_collector):
        """Test successful execution of collection pipeline."""
        metrics = {
            "cpu_usage": 75.5,
            "memory_usage": {"value": 80.0, "type": "gauge"},
            "request_count": {"value": 100, "type": "counter"}
        }
        
        results = await metrics_collector._execute_collection_pipeline("test_service", metrics)
        
        assert results["added"] == 3
        assert results["rejected"] == 0
        assert results["errors"] == 0
    
    @pytest.mark.asyncio
    async def test_execute_collection_pipeline_with_errors(self, metrics_collector):
        """Test collection pipeline with some invalid metrics."""
        metrics = {
            "valid_metric": 75.5,
            "": 80.0,  # Invalid empty name
            "negative_counter": {"value": -10, "type": "counter"}  # Invalid negative counter
        }
        
        results = await metrics_collector._execute_collection_pipeline("test_service", metrics)
        
        assert results["added"] == 1  # Only valid_metric should be added
        assert results["errors"] == 2  # Two invalid metrics
    
    @pytest.mark.asyncio
    async def test_buffer_entries_with_protection_success(self, metrics_collector):
        """Test buffering entries with circuit breaker protection."""
        entries = [
            MetricEntry("test_service", "metric1", 1.0, datetime.utcnow(), MetricType.GAUGE),
            MetricEntry("test_service", "metric2", 2.0, datetime.utcnow(), MetricType.GAUGE)
        ]
        results = {"added": 0, "rejected": 0, "errors": 0}
        
        await metrics_collector._buffer_entries_with_protection(entries, results)
        
        assert results["added"] == 2
        assert results["rejected"] == 0
    
    @pytest.mark.asyncio
    async def test_update_aggregator_safely_no_aggregator(self, metrics_collector):
        """Test updating aggregator when aggregator is None."""
        entries = [
            MetricEntry("test_service", "metric1", 1.0, datetime.utcnow(), MetricType.GAUGE)
        ]
        
        # Should not raise any exception
        await metrics_collector._update_aggregator_safely(entries, "test_service")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])