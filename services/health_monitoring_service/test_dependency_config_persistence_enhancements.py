"""
Additional unit tests for enhanced persistence functionality in DependencyConfigManager.

Tests the new persistence enhancements including atomic writes, backup recovery,
validation, and cleanup functionality.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
import os
import json
import tempfile
import shutil
from datetime import datetime

from core.dependency_config_manager import DependencyConfigManager, ConfigValidationError
from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.enhanced_dependency_models import EnhancedDependencyRelation
from core.dependency_manager import DependencyTypeEnum
from core.interfaces import ServiceStatusEnum


class TestDependencyConfigPersistenceEnhancements:
    """Test cases for enhanced persistence functionality."""
    
    @pytest.fixture
    def mock_dependency_manager(self):
        """Create a mock dependency manager."""
        manager = AsyncMock(spec=EnhancedDependencyManager)
        
        # Mock dependency relations
        relations = {
            ("web_server", "database"): EnhancedDependencyRelation(
                dependent="web_server",
                dependency="database",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.9,
                fallback_strategy="read_only_mode",
                timeout_seconds=30.0,
                observed_frequency=0.8,
                confidence_level=0.95,
                last_updated=datetime.now()
            ),
            ("web_server", "cache"): EnhancedDependencyRelation(
                dependent="web_server",
                dependency="cache",
                dependency_type=DependencyTypeEnum.SOFT,
                criticality=0.4,
                fallback_strategy="local_cache",
                timeout_seconds=5.0,
                observed_frequency=0.6,
                confidence_level=0.85,
                last_updated=datetime.now()
            )
        }
        
        # Mock methods
        manager._enhanced_dependency_relations = relations
        manager.get_dependency_relation = AsyncMock(
            side_effect=lambda dependent, dependency: relations.get((dependent, dependency))
        )
        manager.update_dependency_relation = AsyncMock(return_value=True)
        manager.add_dependency_relation = AsyncMock(return_value=True)
        manager.remove_dependency_relation = AsyncMock(return_value=True)
        
        # Mock settings
        manager.cascade_threshold = 0.7
        manager.max_parallel_recoveries = 3
        manager.dependency_timeout = 30.0
        
        return manager
    
    @pytest.fixture
    def mock_config_manager(self):
        """Create a mock configuration manager."""
        return AsyncMock()
    
    @pytest.fixture
    def temp_config_dir(self):
        """Create a temporary config directory."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def config_manager(self, mock_dependency_manager, mock_config_manager, temp_config_dir):
        """Create a DependencyConfigManager instance with a temporary config directory."""
        manager = DependencyConfigManager(mock_dependency_manager, mock_config_manager)
        manager.config_dir = temp_config_dir
        manager.config_file = os.path.join(temp_config_dir, "dependency_config.json")
        manager.backup_dir = os.path.join(temp_config_dir, "backups")
        return manager
    
    @pytest.mark.asyncio
    async def test_atomic_write_persistence(self, config_manager):
        """Test that persistence uses atomic writes."""
        await config_manager.initialize()
        
        # Mock a failure during the temp file write
        original_open = open
        
        def mock_open(*args, **kwargs):
            if len(args) > 0 and args[0].endswith('.tmp'):
                raise IOError("Simulated write failure")
            return original_open(*args, **kwargs)
        
        with patch('builtins.open', side_effect=mock_open):
            result = await config_manager.persist_configuration()
            assert result is False  # Should fail gracefully
        
        # Verify no partial file was left behind
        assert not os.path.exists(config_manager.config_file + '.tmp')
    
    @pytest.mark.asyncio
    async def test_enhanced_configuration_format(self, config_manager):
        """Test that the enhanced configuration format includes additional metadata."""
        await config_manager.initialize()
        
        # Persist configuration
        result = await config_manager.persist_configuration()
        assert result is True
        
        # Check that the config file contains enhanced format
        with open(config_manager.config_file, 'r') as f:
            config = json.load(f)
        
        # Verify enhanced structure
        assert "metadata" in config
        assert "total_relations" in config["metadata"]
        assert "config_version" in config["metadata"]
        assert "created_by" in config["metadata"]
        
        # Verify enhanced relation fields
        for relation in config["relations"]:
            assert "observed_frequency" in relation
            assert "confidence_level" in relation
            assert "last_updated" in relation
    
    @pytest.mark.asyncio
    async def test_backup_recovery_on_corrupted_config(self, config_manager):
        """Test that the system can recover from a corrupted config file using backups."""
        await config_manager.initialize()
        
        # Create a valid backup first by persisting twice (first creates config, second creates backup)
        await config_manager.persist_configuration()
        await config_manager.persist_configuration()  # This creates a backup of the first
        
        # Corrupt the main config file
        with open(config_manager.config_file, 'w') as f:
            f.write("invalid json content {")
        
        # Try to load - should fall back to backup
        result = await config_manager.load_configuration()
        assert result is True  # Should succeed using backup
    
    @pytest.mark.asyncio
    async def test_backup_cleanup(self, config_manager):
        """Test that old backup files are cleaned up."""
        await config_manager.initialize()
        
        # Create multiple backup files
        for i in range(15):
            backup_file = os.path.join(
                config_manager.backup_dir,
                f"dependency_config_2023010{i:02d}_120000.json"
            )
            with open(backup_file, 'w') as f:
                json.dump({"test": i}, f)
        
        # Run cleanup
        deleted_count = await config_manager.cleanup_old_backups(max_backups=5)
        
        # Verify cleanup
        assert deleted_count == 10  # Should delete 10 files, keeping 5
        remaining_files = [f for f in os.listdir(config_manager.backup_dir) 
                          if f.startswith("dependency_config_")]
        assert len(remaining_files) == 5
    
    @pytest.mark.asyncio
    async def test_configuration_validation(self, config_manager):
        """Test the configuration file validation functionality."""
        await config_manager.initialize()
        
        # Create a valid configuration
        await config_manager.persist_configuration()
        
        # Validate the configuration
        validation_result = await config_manager.validate_configuration_file()
        
        assert validation_result["valid"] is True
        assert validation_result["file_exists"] is True
        assert validation_result["file_size"] > 0
        assert validation_result["relations_count"] == 2  # Two mock relations
        assert validation_result["version"] == "1.0"
        assert len(validation_result["errors"]) == 0
    
    @pytest.mark.asyncio
    async def test_configuration_validation_with_errors(self, config_manager):
        """Test configuration validation with various error conditions."""
        await config_manager.initialize()
        
        # Create an invalid configuration
        invalid_config = {
            "version": "1.0",
            "timestamp": datetime.now().isoformat(),
            "relations": [
                {
                    "dependent": "web_server",
                    "dependency": "database",
                    "dependency_type": "invalid_type",  # Invalid type
                    "criticality": 1.5  # Invalid criticality
                }
            ],
            "settings": {
                "cascade_threshold": -0.1,  # Invalid threshold
                "max_parallel_recoveries": -1,  # Invalid value
                "dependency_timeout": 0  # Invalid timeout
            }
        }
        
        with open(config_manager.config_file, 'w') as f:
            json.dump(invalid_config, f)
        
        # Validate the configuration
        validation_result = await config_manager.validate_configuration_file()
        
        assert validation_result["valid"] is False
        assert len(validation_result["errors"]) > 0
        
        # Check for specific error types
        error_messages = " ".join(validation_result["errors"])
        assert "invalid dependency type" in error_messages.lower()
        assert "invalid criticality" in error_messages.lower()
        assert "invalid cascade_threshold" in error_messages.lower()
    
    @pytest.mark.asyncio
    async def test_load_configuration_with_validation(self, config_manager):
        """Test that load_configuration properly validates and handles invalid data."""
        await config_manager.initialize()
        
        # Create a configuration with some invalid relations
        config = {
            "version": "1.0",
            "timestamp": datetime.now().isoformat(),
            "relations": [
                {
                    "dependent": "web_server",
                    "dependency": "database",
                    "dependency_type": "hard",
                    "criticality": 0.9
                },
                {
                    "dependent": "api_service",
                    "dependency": "cache",
                    "dependency_type": "invalid_type",  # This should be skipped
                    "criticality": 0.5
                },
                {
                    "dependent": "worker",
                    "dependency": "queue",
                    "dependency_type": "soft",
                    "criticality": 2.0  # This should be skipped
                }
            ]
        }
        
        with open(config_manager.config_file, 'w') as f:
            json.dump(config, f)
        
        # Load configuration - should succeed but skip invalid relations
        result = await config_manager.load_configuration()
        assert result is True
        
        # Verify that the valid relation was processed (either added or updated)
        # Since the mock returns None for get_dependency_relation, it should try to add
        assert (config_manager.dependency_manager.add_dependency_relation.call_count + 
                config_manager.dependency_manager.update_dependency_relation.call_count) >= 1
    
    @pytest.mark.asyncio
    async def test_empty_configuration_file_handling(self, config_manager):
        """Test handling of empty configuration files."""
        await config_manager.initialize()
        
        # Create an empty config file
        with open(config_manager.config_file, 'w') as f:
            pass  # Create empty file
        
        # Try to load - should handle gracefully
        result = await config_manager.load_configuration()
        assert result is False
    
    @pytest.mark.asyncio
    async def test_missing_backup_directory_creation(self, config_manager):
        """Test that backup directory is created if it doesn't exist."""
        # Remove backup directory
        if os.path.exists(config_manager.backup_dir):
            shutil.rmtree(config_manager.backup_dir)
        
        await config_manager.initialize()
        
        # Verify backup directory was created
        assert os.path.exists(config_manager.backup_dir)
        assert os.path.isdir(config_manager.backup_dir)
    
    @pytest.mark.asyncio
    async def test_backup_failure_doesnt_prevent_persistence(self, config_manager):
        """Test that backup failure doesn't prevent configuration persistence."""
        await config_manager.initialize()
        
        # Create initial config
        await config_manager.persist_configuration()
        
        # Make backup directory read-only to simulate backup failure
        os.chmod(config_manager.backup_dir, 0o444)
        
        try:
            # Should still succeed even if backup fails
            result = await config_manager.persist_configuration()
            assert result is True
            
            # Verify config file was still written
            assert os.path.exists(config_manager.config_file)
            
        finally:
            # Restore permissions
            os.chmod(config_manager.backup_dir, 0o755)
    
    @pytest.mark.asyncio
    async def test_configuration_history_with_cleanup(self, config_manager):
        """Test configuration history after cleanup operations."""
        await config_manager.initialize()
        
        # Create multiple backup files manually to test cleanup
        for i in range(8):
            backup_file = os.path.join(
                config_manager.backup_dir,
                f"dependency_config_2023010{i:02d}_120000.json"
            )
            with open(backup_file, 'w') as f:
                json.dump({"test": i}, f)
        
        # Get initial history
        history_before = await config_manager.get_configuration_history()
        assert len(history_before) == 8
        
        # Clean up old backups
        deleted_count = await config_manager.cleanup_old_backups(max_backups=3)
        assert deleted_count == 5  # Should delete 5 files, keeping 3
        
        # Get history after cleanup
        history_after = await config_manager.get_configuration_history()
        assert len(history_after) == 3
        
        # Verify most recent backups were kept (sorted by filename, most recent first)
        timestamps_before = [h["timestamp"] for h in history_before]
        timestamps_after = [h["timestamp"] for h in history_after]
        
        # The 3 most recent timestamps should be preserved
        assert set(timestamps_after) == set(timestamps_before[:3])


if __name__ == "__main__":
    pytest.main([__file__])