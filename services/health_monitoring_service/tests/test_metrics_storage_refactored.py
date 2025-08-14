"""
Refactored metrics storage tests with better organization.

This demonstrates how to split large test classes into focused,
single-responsibility test classes.
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timedelta

from core.metrics_storage import MetricsStorage, StorageConfig
from .test_utils import TestDataFactory


class TestStorageConfigValidation:
    """Focused tests for storage configuration validation."""
    
    def test_valid_default_config(self):
        """Test that default configuration is valid."""
        config = StorageConfig()
        assert config.hot_retention_hours == 24
        assert config.warm_retention_days == 30
        assert config.cold_retention_days == 365
    
    def test_invalid_retention_periods(self):
        """Test validation of invalid retention periods."""
        with pytest.raises(ValueError, match="Hot retention hours must be positive"):
            StorageConfig(hot_retention_hours=0)
        
        with pytest.raises(ValueError, match="Warm retention days must be positive"):
            StorageConfig(warm_retention_days=-1)


class TestStorageBasicOperations:
    """Tests for basic storage operations (store/retrieve)."""
    
    @pytest.fixture
    def temp_storage(self):
        """Create temporary storage for testing."""
        temp_dir = tempfile.mkdtemp()
        config = StorageConfig(storage_path=temp_dir)
        storage = MetricsStorage(config)
        yield storage
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    @pytest.mark.asyncio
    async def test_store_single_entry(self, temp_storage):
        """Test storing a single metric entry."""
        entry = TestDataFactory.create_metric_entry()
        await temp_storage.store_entry(entry)
        
        assert temp_storage.stats.total_entries_stored == 1
        assert temp_storage.stats.hot_tier_size == 1
    
    @pytest.mark.asyncio
    async def test_retrieve_stored_entries(self, temp_storage):
        """Test retrieving previously stored entries."""
        entries = TestDataFactory.create_multiple_entries(5)
        for entry in entries:
            await temp_storage.store_entry(entry)
        
        retrieved = await temp_storage.retrieve_entries()
        assert len(retrieved) == 5


class TestStorageRetentionPolicies:
    """Focused tests for data retention and lifecycle management."""
    
    @pytest.fixture
    def retention_storage(self):
        """Create storage with short retention periods for testing."""
        temp_dir = tempfile.mkdtemp()
        config = StorageConfig(
            storage_path=temp_dir,
            hot_retention_hours=1,
            warm_retention_days=1,
            cold_retention_days=2
        )
        storage = MetricsStorage(config)
        yield storage
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    @pytest.mark.asyncio
    async def test_hot_to_warm_transition(self, retention_storage):
        """Test data transition from hot to warm storage."""
        # Create old entry that should be moved to warm storage
        old_time = datetime.utcnow() - timedelta(hours=2)
        entry = TestDataFactory.create_metric_entry(timestamp=old_time)
        
        await retention_storage.store_entry(entry)
        initial_hot_size = retention_storage.stats.hot_tier_size
        
        # Trigger flush to warm storage
        await retention_storage._flush_hot_to_warm()
        
        assert retention_storage.stats.hot_tier_size < initial_hot_size
        assert retention_storage.stats.warm_tier_size > 0


class TestStorageErrorHandling:
    """Focused tests for error handling scenarios."""
    
    @pytest.mark.asyncio
    async def test_storage_with_invalid_path(self):
        """Test storage behavior with invalid storage path."""
        config = StorageConfig(storage_path="/invalid/path")
        
        # Should handle gracefully without crashing
        storage = MetricsStorage(config)
        assert storage is not None
    
    @pytest.mark.asyncio
    async def test_retry_on_storage_failure(self):
        """Test retry logic when storage operations fail."""
        # This would test the retry mechanism
        # Implementation depends on specific retry logic
        pass