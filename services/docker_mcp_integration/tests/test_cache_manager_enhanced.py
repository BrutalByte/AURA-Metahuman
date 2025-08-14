"""Tests for enhanced cache manager with persistence and performance monitoring."""

import asyncio
import os
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from core.cache_manager import CacheManager, CacheEntry


class TestCacheEntry:
    """Test cache entry functionality."""
    
    def test_cache_entry_creation(self):
        """Test cache entry creation and expiration."""
        entry = CacheEntry("test_value", 10)
        
        assert entry.value == "test_value"
        assert not entry.is_expired()
        assert entry.access_count == 0
    
    def test_cache_entry_expiration(self):
        """Test cache entry expiration."""
        entry = CacheEntry("test_value", 0.1)  # 0.1 second TTL
        
        assert not entry.is_expired()
        time.sleep(0.2)
        assert entry.is_expired()
    
    def test_cache_entry_access_tracking(self):
        """Test access count tracking."""
        entry = CacheEntry("test_value", 10)
        
        assert entry.access_count == 0
        entry.access()
        assert entry.access_count == 1
        entry.access()
        assert entry.access_count == 2
    
    def test_cache_entry_serialization(self):
        """Test cache entry serialization."""
        entry = CacheEntry("test_value", 10)
        entry.access()
        
        data = entry.to_dict()
        
        assert data['value'] == "test_value"
        assert data['access_count'] == 1
        assert 'created_at' in data
        assert 'expiration_time' in data
        assert 'last_accessed' in data
    
    def test_cache_entry_deserialization(self):
        """Test cache entry deserialization."""
        data = {
            'value': "test_value",
            'created_at': time.time(),
            'expiration_time': time.time() + 10,
            'access_count': 5,
            'last_accessed': time.time()
        }
        
        entry = CacheEntry.from_dict(data)
        
        assert entry.value == "test_value"
        assert entry.access_count == 5
        assert not entry.is_expired()


class TestCacheManager:
    """Test enhanced cache manager functionality."""
    
    @pytest.fixture
    def temp_cache_file(self):
        """Create temporary cache file."""
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pkl') as f:
            yield f.name
        # Cleanup
        if os.path.exists(f.name):
            os.unlink(f.name)
    
    @pytest.fixture
    def cache_manager(self, temp_cache_file):
        """Create cache manager with temporary persistence file."""
        return CacheManager(
            default_ttl=300,
            max_size=100,
            persistence_enabled=True,
            persistence_path=temp_cache_file
        )
    
    @pytest.fixture
    def memory_cache_manager(self):
        """Create cache manager without persistence."""
        return CacheManager(
            default_ttl=300,
            max_size=100,
            persistence_enabled=False
        )
    
    @pytest.mark.asyncio
    async def test_cache_initialization(self, cache_manager):
        """Test cache manager initialization."""
        await cache_manager.initialize()
        
        assert cache_manager.size() == 0
        assert cache_manager.cache_hits == 0
        assert cache_manager.cache_misses == 0
    
    @pytest.mark.asyncio
    async def test_basic_cache_operations(self, memory_cache_manager):
        """Test basic cache get/set/delete operations."""
        cache = memory_cache_manager
        
        # Test set and get
        await cache.set("key1", "value1")
        assert await cache.get("key1") == "value1"
        assert cache.cache_hits == 1
        assert cache.cache_sets == 1
        
        # Test cache miss
        assert await cache.get("nonexistent") is None
        assert cache.cache_misses == 1
        
        # Test delete
        await cache.delete("key1")
        assert await cache.get("key1") is None
        assert cache.cache_deletes == 1
    
    @pytest.mark.asyncio
    async def test_cache_expiration(self, memory_cache_manager):
        """Test cache entry expiration."""
        cache = memory_cache_manager
        
        # Set with short TTL
        await cache.set("key1", "value1", ttl=0.1)
        assert await cache.get("key1") == "value1"
        
        # Wait for expiration
        time.sleep(0.2)
        assert await cache.get("key1") is None
        
        # Expired entry should be cleaned up
        assert cache.size() == 0
    
    @pytest.mark.asyncio
    async def test_cache_size_limit_and_lru_eviction(self, memory_cache_manager):
        """Test cache size limit and LRU eviction."""
        cache = CacheManager(default_ttl=300, max_size=3, persistence_enabled=False)
        
        # Fill cache to capacity
        await cache.set("key1", "value1")
        await cache.set("key2", "value2")
        await cache.set("key3", "value3")
        assert cache.size() == 3
        
        # Access key1 to make it recently used
        await cache.get("key1")
        
        # Add another item, should evict key2 (least recently used)
        await cache.set("key4", "value4")
        assert cache.size() == 3
        assert await cache.get("key1") == "value1"  # Still there
        assert await cache.get("key2") is None      # Evicted
        assert await cache.get("key3") == "value3"  # Still there
        assert await cache.get("key4") == "value4"  # New item
    
    @pytest.mark.asyncio
    async def test_cache_clear(self, memory_cache_manager):
        """Test cache clear operation."""
        cache = memory_cache_manager
        
        await cache.set("key1", "value1")
        await cache.set("key2", "value2")
        assert cache.size() == 2
        
        await cache.clear()
        assert cache.size() == 0
        assert await cache.get("key1") is None
        assert await cache.get("key2") is None
    
    @pytest.mark.asyncio
    async def test_cache_persistence_save_load(self, cache_manager, temp_cache_file):
        """Test cache persistence save and load."""
        await cache_manager.initialize()
        
        # Add some data
        await cache_manager.set("key1", "value1")
        await cache_manager.set("key2", {"nested": "data"})
        await cache_manager.set("key3", [1, 2, 3])
        
        # Save to persistence
        await cache_manager.save_to_persistence()
        assert cache_manager.persistence_saves == 1
        
        # Create new cache manager and load
        new_cache = CacheManager(
            default_ttl=300,
            max_size=100,
            persistence_enabled=True,
            persistence_path=temp_cache_file
        )
        await new_cache.initialize()
        
        # Verify data was loaded
        assert await new_cache.get("key1") == "value1"
        assert await new_cache.get("key2") == {"nested": "data"}
        assert await new_cache.get("key3") == [1, 2, 3]
        assert new_cache.persistence_loads == 1
    
    @pytest.mark.asyncio
    async def test_cache_persistence_expired_entries_filtered(self, cache_manager, temp_cache_file):
        """Test that expired entries are filtered during load."""
        await cache_manager.initialize()
        
        # Add entries with different TTLs
        await cache_manager.set("key1", "value1", ttl=10)    # Long TTL
        await cache_manager.set("key2", "value2", ttl=0.1)   # Short TTL
        
        # Wait for short TTL to expire
        time.sleep(0.2)
        
        # Save to persistence
        await cache_manager.save_to_persistence()
        
        # Create new cache and load
        new_cache = CacheManager(
            default_ttl=300,
            max_size=100,
            persistence_enabled=True,
            persistence_path=temp_cache_file
        )
        await new_cache.initialize()
        
        # Only non-expired entry should be loaded
        assert await new_cache.get("key1") == "value1"
        assert await new_cache.get("key2") is None
    
    @pytest.mark.asyncio
    async def test_auto_save_threshold(self, cache_manager):
        """Test auto-save threshold functionality."""
        await cache_manager.initialize()
        cache_manager.auto_save_threshold = 3  # Low threshold for testing
        
        with patch.object(cache_manager, 'save_to_persistence') as mock_save:
            # Add entries below threshold
            await cache_manager.set("key1", "value1")
            await cache_manager.set("key2", "value2")
            assert mock_save.call_count == 0
            
            # Add entry that triggers auto-save
            await cache_manager.set("key3", "value3")
            # Auto-save is async, so we need to wait a bit
            await asyncio.sleep(0.1)
            assert mock_save.call_count == 1
    
    @pytest.mark.asyncio
    async def test_cleanup_loop(self, memory_cache_manager):
        """Test background cleanup loop."""
        cache = memory_cache_manager
        
        # Add entries with short TTL
        await cache.set("key1", "value1", ttl=0.1)
        await cache.set("key2", "value2", ttl=0.1)
        assert cache.size() == 2
        
        # Start cleanup loop with short interval
        await cache.start_cleanup_loop(interval=0.2)
        
        # Wait for entries to expire and cleanup to run
        await asyncio.sleep(0.4)
        
        # Entries should be cleaned up
        assert cache.size() == 0
        
        # Stop cleanup loop
        await cache.stop_cleanup_loop()
    
    @pytest.mark.asyncio
    async def test_persistence_loop(self, cache_manager):
        """Test background persistence loop."""
        await cache_manager.initialize()
        cache_manager.persistence_interval = 0.2  # Short interval for testing
        
        with patch.object(cache_manager, 'save_to_persistence') as mock_save:
            # Start cleanup loop (which also starts persistence loop)
            await cache_manager.start_cleanup_loop()
            
            # Wait for persistence loop to run
            await asyncio.sleep(0.4)
            
            # Should have called save_to_persistence
            assert mock_save.call_count >= 1
            
            # Stop loops
            await cache_manager.stop_cleanup_loop()
    
    @pytest.mark.asyncio
    async def test_cache_statistics(self, memory_cache_manager):
        """Test cache statistics collection."""
        cache = memory_cache_manager
        
        # Perform various operations
        await cache.set("key1", "value1")
        await cache.set("key2", "value2")
        await cache.get("key1")  # Hit
        await cache.get("key3")  # Miss
        await cache.delete("key2")
        
        stats = cache.get_cache_statistics()
        
        assert stats['size'] == 1
        assert stats['max_size'] == 100
        assert stats['cache_hits'] == 1
        assert stats['cache_misses'] == 1
        assert stats['cache_sets'] == 2
        assert stats['cache_deletes'] == 1
        assert stats['utilization_percent'] == 1.0
        assert stats['hit_rate_percent'] == 50.0
        assert stats['persistence_enabled'] == False
    
    @pytest.mark.asyncio
    async def test_cache_health_monitoring(self, memory_cache_manager):
        """Test cache health monitoring."""
        cache = memory_cache_manager
        
        # Test healthy cache
        health = cache.get_cache_health()
        assert health['healthy'] == True
        assert len(health['issues']) == 0
        
        # Test high utilization
        cache.max_size = 2
        await cache.set("key1", "value1")
        await cache.set("key2", "value2")
        
        health = cache.get_cache_health()
        assert health['healthy'] == False
        assert any("utilization high" in issue for issue in health['issues'])
        
        # Test low hit rate
        cache.max_size = 100
        cache.cache_hits = 10
        cache.cache_misses = 90
        
        health = cache.get_cache_health()
        assert health['healthy'] == False
        assert any("hit rate" in issue for issue in health['issues'])
    
    @pytest.mark.asyncio
    async def test_persistence_error_handling(self, cache_manager):
        """Test persistence error handling."""
        await cache_manager.initialize()
        
        # Set invalid persistence path
        cache_manager.persistence_path = Path("/invalid/path/cache.pkl")
        
        # Should not raise exception
        await cache_manager.save_to_persistence()
        
        # Should continue working normally
        await cache_manager.set("key1", "value1")
        assert await cache_manager.get("key1") == "value1"
    
    @pytest.mark.asyncio
    async def test_load_from_nonexistent_file(self, temp_cache_file):
        """Test loading from non-existent persistence file."""
        # Remove the temp file
        if os.path.exists(temp_cache_file):
            os.unlink(temp_cache_file)
        
        cache = CacheManager(
            persistence_enabled=True,
            persistence_path=temp_cache_file
        )
        
        # Should not raise exception
        await cache.initialize()
        assert cache.size() == 0
        assert cache.persistence_loads == 0