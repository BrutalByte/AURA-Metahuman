"""
Unit tests for MetricsStorage implementation.

Tests cover storage operations, retention policies, partitioning,
indexing, and error handling scenarios.
"""

import asyncio
import pytest
import tempfile
import shutil
import json
import gzip
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock
from typing import List

from core.metrics_storage import (
    MetricsStorage, StorageConfig, StorageStats, StorageTier
)
from core.metrics_models import (
    MetricEntry, MetricType, create_metric_entry_safe
)


class TestStorageConfig:
    """Test StorageConfig validation and initialization."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = StorageConfig()
        
        assert config.hot_retention_hours == 24
        assert config.warm_retention_days == 30
        assert config.cold_retention_days == 365
        assert config.compression_enabled is True
        assert config.partition_strategy == "daily"
        assert config.enable_indexing is True
    
    def test_config_validation(self):
        """Test configuration validation."""
        # Test invalid hot retention
        with pytest.raises(ValueError, match="Hot retention hours must be positive"):
            StorageConfig(hot_retention_hours=0)
        
        # Test invalid warm retention
        with pytest.raises(ValueError, match="Warm retention days must be positive"):
            StorageConfig(warm_retention_days=-1)
        
        # Test invalid cold retention
        with pytest.raises(ValueError, match="Cold retention days must be positive"):
            StorageConfig(cold_retention_days=0)
        
        # Test invalid max memory
        with pytest.raises(ValueError, match="Max memory MB must be positive"):
            StorageConfig(max_memory_mb=-100)
        
        # Test invalid flush interval
        with pytest.raises(ValueError, match="Flush interval seconds must be positive"):
            StorageConfig(flush_interval_seconds=0)
        
        # Test invalid cleanup interval
        with pytest.raises(ValueError, match="Cleanup interval hours must be positive"):
            StorageConfig(cleanup_interval_hours=0)
        
        # Test invalid max retries
        with pytest.raises(ValueError, match="Max retries must be non-negative"):
            StorageConfig(max_retries=-1)
        
        # Test invalid retry delay
        with pytest.raises(ValueError, match="Retry delay seconds must be positive"):
            StorageConfig(retry_delay_seconds=0)
        
        # Test invalid batch size
        with pytest.raises(ValueError, match="Batch size must be positive"):
            StorageConfig(batch_size=0)
        
        # Test invalid connection pool size
        with pytest.raises(ValueError, match="Connection pool size must be positive"):
            StorageConfig(connection_pool_size=0)


class TestMetricsStorage:
    """Test MetricsStorage functionality."""
    
    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for testing."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    @pytest.fixture
    def storage_config(self, temp_dir):
        """Create test storage configuration."""
        return StorageConfig(
            storage_path=temp_dir,
            hot_retention_hours=1,
            warm_retention_days=7,
            cold_retention_days=30,
            flush_interval_seconds=1,
            cleanup_interval_hours=1,
            max_retries=2,
            retry_delay_seconds=0.1,
            batch_size=10
        )
    
    @pytest.fixture
    def storage(self, storage_config):
        """Create MetricsStorage instance for testing."""
        return MetricsStorage(storage_config)
    
    @pytest.fixture
    def sample_entries(self):
        """Create sample metric entries for testing."""
        now = datetime.utcnow()
        entries = []
        
        for i in range(5):
            entry = create_metric_entry_safe(
                service_name="test_service",
                metric_name=f"test_metric_{i}",
                value=float(i * 10),
                timestamp=now - timedelta(minutes=i),
                metric_type=MetricType.GAUGE,
                tags={"environment": "test", "instance": f"instance_{i}"},
                metadata={"test_data": True}
            )
            entries.append(entry)
        
        return entries
    
    @pytest.mark.asyncio
    async def test_storage_initialization(self, storage, temp_dir):
        """Test storage initialization and directory creation."""
        assert storage.config.storage_path == temp_dir
        assert (Path(temp_dir) / "warm").exists()
        assert (Path(temp_dir) / "cold").exists()
        assert (Path(temp_dir) / "index").exists()
    
    @pytest.mark.asyncio
    async def test_store_single_entry(self, storage, sample_entries):
        """Test storing a single metric entry."""
        entry = sample_entries[0]
        
        await storage.store_entry(entry)
        
        assert storage.stats.total_entries_stored == 1
        assert storage.stats.hot_tier_size == 1
        assert len(storage._hot_storage) == 1
        
        service_key = f"{entry.service_name}:{entry.metric_name}"
        assert service_key in storage._hot_storage
        assert len(storage._hot_storage[service_key]) == 1
        assert storage._hot_storage[service_key][0] == entry
    
    @pytest.mark.asyncio
    async def test_store_multiple_entries(self, storage, sample_entries):
        """Test storing multiple metric entries."""
        stored_count = await storage.store_entries(sample_entries)
        
        assert stored_count == len(sample_entries)
        assert storage.stats.total_entries_stored == len(sample_entries)
        assert storage.stats.hot_tier_size == len(sample_entries)
    
    @pytest.mark.asyncio
    async def test_store_entry_with_retry(self, storage, sample_entries):
        """Test store entry with retry logic on failure."""
        entry = sample_entries[0]
        
        # Mock storage to fail first attempt
        original_hot_storage = storage._hot_storage
        storage._hot_storage = None  # This will cause an error
        
        with pytest.raises(Exception):
            await storage.store_entry(entry)
        
        # Restore storage and verify retry stats
        storage._hot_storage = original_hot_storage
        assert storage.stats.storage_errors > 0
    
    @pytest.mark.asyncio
    async def test_retrieve_entries_from_hot_storage(self, storage, sample_entries):
        """Test retrieving entries from hot storage."""
        # Store entries
        for entry in sample_entries:
            await storage.store_entry(entry)
        
        # Retrieve all entries
        retrieved = await storage.retrieve_entries()
        assert len(retrieved) == len(sample_entries)
        
        # Retrieve by service name
        retrieved = await storage.retrieve_entries(service_name="test_service")
        assert len(retrieved) == len(sample_entries)
        
        # Retrieve by metric name
        retrieved = await storage.retrieve_entries(metric_name="test_metric_0")
        assert len(retrieved) == 1
        assert retrieved[0].metric_name == "test_metric_0"
        
        # Retrieve with time range
        now = datetime.utcnow()
        start_time = now - timedelta(minutes=10)
        end_time = now + timedelta(minutes=10)
        retrieved = await storage.retrieve_entries(start_time=start_time, end_time=end_time)
        assert len(retrieved) == len(sample_entries)
        
        # Retrieve with limit
        retrieved = await storage.retrieve_entries(limit=2)
        assert len(retrieved) == 2
    
    @pytest.mark.asyncio
    async def test_retrieve_entries_with_filters(self, storage, sample_entries):
        """Test retrieving entries with various filters."""
        # Store entries
        for entry in sample_entries:
            await storage.store_entry(entry)
        
        # Test non-existent service
        retrieved = await storage.retrieve_entries(service_name="non_existent")
        assert len(retrieved) == 0
        
        # Test non-existent metric
        retrieved = await storage.retrieve_entries(metric_name="non_existent")
        assert len(retrieved) == 0
        
        # Test time range with no matches
        past_time = datetime.utcnow() - timedelta(days=1)
        retrieved = await storage.retrieve_entries(
            start_time=past_time, 
            end_time=past_time + timedelta(hours=1)
        )
        assert len(retrieved) == 0
    
    @pytest.mark.asyncio
    async def test_memory_usage_tracking(self, storage, sample_entries):
        """Test memory usage tracking."""
        initial_memory = storage.stats.memory_usage_mb
        
        # Store entries
        for entry in sample_entries:
            await storage.store_entry(entry)
        
        # Memory usage should increase
        assert storage.stats.memory_usage_mb > initial_memory
    
    @pytest.mark.asyncio
    async def test_partition_name_generation(self, storage):
        """Test partition name generation for different strategies."""
        test_time = datetime(2023, 12, 15, 14, 30, 0)
        
        # Test daily partitioning
        storage.config.partition_strategy = "daily"
        partition = storage._get_partition_name(test_time)
        assert partition == "2023-12-15"
        
        # Test hourly partitioning
        storage.config.partition_strategy = "hourly"
        partition = storage._get_partition_name(test_time)
        assert partition == "2023-12-15-14"
        
        # Test monthly partitioning
        storage.config.partition_strategy = "monthly"
        partition = storage._get_partition_name(test_time)
        assert partition == "2023-12"
        
        # Test default partitioning
        storage.config.partition_strategy = "unknown"
        partition = storage._get_partition_name(test_time)
        assert partition == "default"
    
    @pytest.mark.asyncio
    async def test_partition_time_parsing(self, storage):
        """Test parsing partition names to extract timestamps."""
        # Test daily partition
        storage.config.partition_strategy = "daily"
        parsed_time = storage._parse_partition_time("2023-12-15")
        expected_time = datetime(2023, 12, 15)
        assert parsed_time == expected_time
        
        # Test hourly partition
        storage.config.partition_strategy = "hourly"
        parsed_time = storage._parse_partition_time("2023-12-15-14")
        expected_time = datetime(2023, 12, 15, 14)
        assert parsed_time == expected_time
        
        # Test monthly partition
        storage.config.partition_strategy = "monthly"
        parsed_time = storage._parse_partition_time("2023-12")
        expected_time = datetime(2023, 12, 1)
        assert parsed_time == expected_time
        
        # Test invalid partition name
        parsed_time = storage._parse_partition_time("invalid")
        assert parsed_time is None
    
    @pytest.mark.asyncio
    async def test_filter_matching(self, storage, sample_entries):
        """Test entry filter matching logic."""
        entry = sample_entries[0]
        
        # Test service name filter
        assert storage._matches_filters(entry, "test_service", None, None, None) is True
        assert storage._matches_filters(entry, "other_service", None, None, None) is False
        
        # Test metric name filter
        assert storage._matches_filters(entry, None, "test_metric_0", None, None) is True
        assert storage._matches_filters(entry, None, "other_metric", None, None) is False
        
        # Test time range filters
        now = datetime.utcnow()
        past = now - timedelta(hours=1)
        future = now + timedelta(hours=1)
        
        assert storage._matches_filters(entry, None, None, past, future) is True
        assert storage._matches_filters(entry, None, None, future, future + timedelta(hours=1)) is False
        assert storage._matches_filters(entry, None, None, past - timedelta(hours=1), past) is False
    
    @pytest.mark.asyncio
    async def test_storage_stats(self, storage, sample_entries):
        """Test storage statistics tracking."""
        initial_stats = await storage.get_storage_stats()
        
        # Store entries
        for entry in sample_entries:
            await storage.store_entry(entry)
        
        # Retrieve entries
        await storage.retrieve_entries()
        
        updated_stats = await storage.get_storage_stats()
        
        assert updated_stats.total_entries_stored > initial_stats.total_entries_stored
        assert updated_stats.total_entries_retrieved > initial_stats.total_entries_retrieved
        assert updated_stats.hot_tier_size > initial_stats.hot_tier_size
        assert updated_stats.memory_usage_mb >= initial_stats.memory_usage_mb
    
    @pytest.mark.asyncio
    async def test_start_and_stop(self, storage):
        """Test starting and stopping storage background tasks."""
        # Start storage
        await storage.start()
        
        assert storage._cleanup_task is not None
        assert storage._flush_task is not None
        assert not storage._cleanup_task.done()
        assert not storage._flush_task.done()
        
        # Stop storage
        await storage.stop()
        
        assert storage._shutdown_event.is_set()
    
    @pytest.mark.asyncio
    async def test_flush_hot_to_warm(self, storage, sample_entries, temp_dir):
        """Test flushing hot storage to warm storage."""
        # Store old entries (beyond hot retention)
        old_time = datetime.utcnow() - timedelta(hours=2)
        old_entries = []
        
        for i, entry in enumerate(sample_entries[:2]):
            old_entry = create_metric_entry_safe(
                service_name=entry.service_name,
                metric_name=entry.metric_name,
                value=entry.value,
                timestamp=old_time,
                metric_type=entry.metric_type,
                tags=entry.tags,
                metadata=entry.metadata
            )
            old_entries.append(old_entry)
            await storage.store_entry(old_entry)
        
        # Store recent entries
        for entry in sample_entries[2:]:
            await storage.store_entry(entry)
        
        initial_hot_size = storage.stats.hot_tier_size
        
        # Flush hot to warm
        await storage._flush_hot_to_warm()
        
        # Check that old entries were moved
        assert storage.stats.hot_tier_size < initial_hot_size
        assert storage.stats.warm_tier_size > 0
        
        # Check that warm storage files were created
        warm_path = Path(temp_dir) / "warm"
        assert any(warm_path.glob("*/*.json"))
    
    @pytest.mark.asyncio
    async def test_error_handling_in_retrieval(self, storage):
        """Test error handling during entry retrieval."""
        # Mock file loading to raise an exception
        with patch.object(storage, '_load_entries_from_file', side_effect=Exception("File error")):
            # Should not raise exception, but return empty list
            entries = await storage._search_warm_storage("test_service", None, None, None)
            assert entries == []
    
    @pytest.mark.asyncio
    async def test_concurrent_storage_operations(self, storage, sample_entries):
        """Test concurrent storage operations for thread safety."""
        # Create multiple concurrent store operations
        tasks = []
        for entry in sample_entries:
            task = asyncio.create_task(storage.store_entry(entry))
            tasks.append(task)
        
        # Wait for all operations to complete
        await asyncio.gather(*tasks)
        
        # Verify all entries were stored
        assert storage.stats.total_entries_stored == len(sample_entries)
        assert storage.stats.hot_tier_size == len(sample_entries)
    
    @pytest.mark.asyncio
    async def test_storage_with_indexing_disabled(self, temp_dir):
        """Test storage operations with indexing disabled."""
        config = StorageConfig(
            storage_path=temp_dir,
            enable_indexing=False
        )
        storage = MetricsStorage(config)
        
        # Should work without indexing
        entry = create_metric_entry_safe(
            service_name="test_service",
            metric_name="test_metric",
            value=100.0
        )
        
        await storage.store_entry(entry)
        retrieved = await storage.retrieve_entries()
        
        assert len(retrieved) == 1
        assert retrieved[0].service_name == "test_service"


class TestStorageRetentionPolicies:
    """Test storage retention policies and data lifecycle management."""
    
    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for testing."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    @pytest.fixture
    def storage_config(self, temp_dir):
        """Create test storage configuration with short retention periods."""
        return StorageConfig(
            storage_path=temp_dir,
            hot_retention_hours=1,
            warm_retention_days=1,
            cold_retention_days=2,
            flush_interval_seconds=0.1,
            cleanup_interval_hours=0.1
        )
    
    @pytest.fixture
    def storage(self, storage_config):
        """Create MetricsStorage instance for testing."""
        return MetricsStorage(storage_config)
    
    @pytest.mark.asyncio
    async def test_hot_to_warm_transition(self, storage, temp_dir):
        """Test transition of data from hot to warm storage."""
        # Create old entry
        old_time = datetime.utcnow() - timedelta(hours=2)
        entry = create_metric_entry_safe(
            service_name="test_service",
            metric_name="test_metric",
            value=100.0,
            timestamp=old_time
        )
        
        await storage.store_entry(entry)
        initial_hot_size = storage.stats.hot_tier_size
        
        # Trigger flush
        await storage._flush_hot_to_warm()
        
        # Verify data moved to warm storage
        assert storage.stats.hot_tier_size < initial_hot_size
        assert storage.stats.warm_tier_size > 0
        
        # Verify warm storage files exist
        warm_path = Path(temp_dir) / "warm"
        assert any(warm_path.glob("*/*.json"))
    
    @pytest.mark.asyncio
    async def test_warm_to_cold_transition(self, storage, temp_dir):
        """Test transition of data from warm to cold storage."""
        # Create warm storage file manually
        warm_path = Path(temp_dir) / "warm" / "2023-01-01"
        warm_path.mkdir(parents=True, exist_ok=True)
        
        warm_file = warm_path / "test_service_test_metric.json"
        test_data = [{
            "service_name": "test_service",
            "metric_name": "test_metric",
            "value": 100.0,
            "timestamp": "2023-01-01T00:00:00",
            "metric_type": "gauge",
            "tags": {},
            "metadata": {}
        }]
        
        with open(warm_file, 'w') as f:
            json.dump(test_data, f)
        
        # Update stats
        storage.stats.warm_tier_size = 1
        
        # Trigger warm to cold transition
        await storage._move_warm_to_cold()
        
        # Verify data moved to cold storage
        cold_path = Path(temp_dir) / "cold" / "2023-01-01"
        assert cold_path.exists()
        
        # Verify compression
        compressed_files = list(cold_path.glob("*.json.gz"))
        assert len(compressed_files) > 0
        
        # Verify warm file was removed
        assert not warm_file.exists()
    
    @pytest.mark.asyncio
    async def test_cold_storage_cleanup(self, storage, temp_dir):
        """Test cleanup of expired cold storage data."""
        # Create old cold storage file
        old_date = datetime.utcnow() - timedelta(days=5)
        cold_path = Path(temp_dir) / "cold" / old_date.strftime("%Y-%m-%d")
        cold_path.mkdir(parents=True, exist_ok=True)
        
        cold_file = cold_path / "test_service_test_metric.json.gz"
        
        # Create compressed test data
        test_data = json.dumps([{
            "service_name": "test_service",
            "metric_name": "test_metric",
            "value": 100.0,
            "timestamp": old_date.isoformat(),
            "metric_type": "gauge",
            "tags": {},
            "metadata": {}
        }])
        
        with gzip.open(cold_file, 'wt') as f:
            f.write(test_data)
        
        # Update stats
        storage.stats.cold_tier_size = 1
        
        # Trigger cleanup
        await storage._cleanup_expired_data()
        
        # Verify old data was removed
        assert not cold_path.exists()


class TestStorageIndexing:
    """Test storage indexing functionality."""
    
    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for testing."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    @pytest.fixture
    def storage_config(self, temp_dir):
        """Create test storage configuration with indexing enabled."""
        return StorageConfig(
            storage_path=temp_dir,
            enable_indexing=True
        )
    
    @pytest.fixture
    def storage(self, storage_config):
        """Create MetricsStorage instance for testing."""
        return MetricsStorage(storage_config)
    
    @pytest.mark.asyncio
    async def test_index_database_creation(self, storage, temp_dir):
        """Test that index database is created properly."""
        index_path = Path(temp_dir) / "index" / "metrics_index.db"
        assert index_path.exists()
    
    @pytest.mark.asyncio
    async def test_partition_index_update(self, storage):
        """Test updating partition index."""
        partition_name = "2023-12-15"
        tier = StorageTier.WARM
        start_time = datetime(2023, 12, 15, 0, 0, 0)
        end_time = datetime(2023, 12, 15, 23, 59, 59)
        service_names = {"test_service"}
        file_path = "/test/path"
        entry_count = 100
        
        await storage._update_partition_index(
            partition_name, tier, start_time, end_time,
            service_names, file_path, entry_count
        )
        
        # Verify index was updated (would need database query to fully test)
        # This is a basic test to ensure no exceptions are raised
        assert True
    
    @pytest.mark.asyncio
    async def test_service_index_update(self, storage):
        """Test updating service index."""
        service_names = {"test_service"}
        partition_name = "2023-12-15"
        metric_names = {"test_metric"}
        entry_count = 50
        
        await storage._update_service_index(
            service_names, partition_name, metric_names, entry_count
        )
        
        # Verify index was updated (would need database query to fully test)
        # This is a basic test to ensure no exceptions are raised
        assert True
    
    @pytest.mark.asyncio
    async def test_indexing_disabled(self, temp_dir):
        """Test storage with indexing disabled."""
        config = StorageConfig(
            storage_path=temp_dir,
            enable_indexing=False
        )
        storage = MetricsStorage(config)
        
        # Index operations should be no-ops
        await storage._update_partition_index(
            "test", StorageTier.WARM, datetime.utcnow(), datetime.utcnow(),
            {"test"}, "/test", 1
        )
        
        # Should not create index database
        index_path = Path(temp_dir) / "index" / "metrics_index.db"
        assert not index_path.exists()


class TestStorageErrorHandling:
    """Test error handling in storage operations."""
    
    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for testing."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    @pytest.fixture
    def storage_config(self, temp_dir):
        """Create test storage configuration."""
        return StorageConfig(
            storage_path=temp_dir,
            max_retries=2,
            retry_delay_seconds=0.01
        )
    
    @pytest.fixture
    def storage(self, storage_config):
        """Create MetricsStorage instance for testing."""
        return MetricsStorage(storage_config)
    
    @pytest.mark.asyncio
    async def test_storage_retry_logic(self, storage):
        """Test retry logic on storage failures."""
        entry = create_metric_entry_safe(
            service_name="test_service",
            metric_name="test_metric",
            value=100.0
        )
        
        # Mock storage to fail
        original_lock = storage._hot_storage_lock
        storage._hot_storage_lock = None
        
        with pytest.raises(Exception):
            await storage.store_entry(entry)
        
        # Verify retry attempts were made
        assert storage.stats.storage_errors > 0
        
        # Restore lock
        storage._hot_storage_lock = original_lock
    
    @pytest.mark.asyncio
    async def test_file_operation_errors(self, storage):
        """Test handling of file operation errors."""
        # Test with invalid file path
        invalid_path = Path("/invalid/path/file.json")
        
        entries = await storage._load_entries_from_file(invalid_path)
        assert entries == []
    
    @pytest.mark.asyncio
    async def test_database_initialization_failure(self, temp_dir):
        """Test handling of database initialization failure."""
        # Create read-only directory to cause database creation failure
        config = StorageConfig(storage_path=temp_dir)
        
        with patch('sqlite3.connect', side_effect=Exception("Database error")):
            storage = MetricsStorage(config)
            # Should disable indexing on database failure
            assert storage.config.enable_indexing is False


if __name__ == "__main__":
    pytest.main([__file__])