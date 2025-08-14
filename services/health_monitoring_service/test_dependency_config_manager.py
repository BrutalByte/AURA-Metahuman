"""
Unit tests for DependencyConfigManager.

Tests dynamic configuration of dependency relationships including
type updates, criticality changes, and configuration validation.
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


class TestDependencyConfigManager:
    """Test cases for DependencyConfigManager."""
    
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
                timeout_seconds=30.0
            ),
            ("web_server", "cache"): EnhancedDependencyRelation(
                dependent="web_server",
                dependency="cache",
                dependency_type=DependencyTypeEnum.SOFT,
                criticality=0.4,
                fallback_strategy="local_cache",
                timeout_seconds=5.0
            ),
            ("api_service", "database"): EnhancedDependencyRelation(
                dependent="api_service",
                dependency="database",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                fallback_strategy=None,
                timeout_seconds=20.0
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
        
        # Mock service registry
        manager.service_registry = AsyncMock()
        manager.service_registry.get_all_services = AsyncMock(return_value={
            "web_server": Mock(config=Mock(dependencies=["database", "cache"])),
            "api_service": Mock(config=Mock(dependencies=["database"])),
            "database": Mock(config=Mock(dependencies=[])),
            "cache": Mock(config=Mock(dependencies=[]))
        })
        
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
    async def test_initialize(self, config_manager):
        """Test initialization of the config manager."""
        await config_manager.initialize()
        
        # Check that directories were created
        assert os.path.exists(config_manager.config_dir)
        assert os.path.exists(config_manager.backup_dir)
    
    @pytest.mark.asyncio
    async def test_update_dependency_type(self, config_manager, mock_dependency_manager):
        """Test updating dependency type."""
        await config_manager.initialize()
        
        # Update web_server -> cache from SOFT to OPTIONAL
        result = await config_manager.update_dependency_type(
            dependent="web_server",
            dependency="cache",
            dep_type=DependencyTypeEnum.OPTIONAL
        )
        
        assert result is True
        mock_dependency_manager.update_dependency_relation.assert_called_once()
        
        # Check that the dependency type was updated
        call_args = mock_dependency_manager.update_dependency_relation.call_args[1]
        assert call_args["dependent"] == "web_server"
        assert call_args["dependency"] == "cache"
        assert call_args["relation_type"] == DependencyTypeEnum.OPTIONAL
    
    @pytest.mark.asyncio
    async def test_update_criticality(self, config_manager, mock_dependency_manager):
        """Test updating dependency criticality."""
        await config_manager.initialize()
        
        # Update web_server -> database criticality
        result = await config_manager.update_criticality(
            dependent="web_server",
            dependency="database",
            criticality=0.7
        )
        
        assert result is True
        mock_dependency_manager.update_dependency_relation.assert_called_once()
        
        # Check that the criticality was updated
        call_args = mock_dependency_manager.update_dependency_relation.call_args[1]
        assert call_args["dependent"] == "web_server"
        assert call_args["dependency"] == "database"
        assert call_args["criticality"] == 0.7
    
    @pytest.mark.asyncio
    async def test_update_fallback_strategy(self, config_manager, mock_dependency_manager):
        """Test updating fallback strategy."""
        await config_manager.initialize()
        
        # Update web_server -> database fallback strategy
        result = await config_manager.update_fallback_strategy(
            dependent="web_server",
            dependency="database",
            fallback_strategy="circuit_breaker"
        )
        
        assert result is True
        mock_dependency_manager.update_dependency_relation.assert_called_once()
        
        # Check that the fallback strategy was updated
        call_args = mock_dependency_manager.update_dependency_relation.call_args[1]
        assert call_args["dependent"] == "web_server"
        assert call_args["dependency"] == "database"
        assert call_args["fallback_strategy"] == "circuit_breaker"
    
    @pytest.mark.asyncio
    async def test_update_timeout(self, config_manager, mock_dependency_manager):
        """Test updating timeout."""
        await config_manager.initialize()
        
        # Update web_server -> database timeout
        result = await config_manager.update_timeout(
            dependent="web_server",
            dependency="database",
            timeout_seconds=15.0
        )
        
        assert result is True
        mock_dependency_manager.update_dependency_relation.assert_called_once()
        
        # Check that the timeout was updated
        call_args = mock_dependency_manager.update_dependency_relation.call_args[1]
        assert call_args["dependent"] == "web_server"
        assert call_args["dependency"] == "database"
        assert call_args["timeout_seconds"] == 15.0
    
    @pytest.mark.asyncio
    async def test_add_dependency(self, config_manager, mock_dependency_manager):
        """Test adding a new dependency."""
        await config_manager.initialize()
        
        # Add a new dependency
        result = await config_manager.add_dependency(
            dependent="api_service",
            dependency="cache",
            dep_type=DependencyTypeEnum.OPTIONAL,
            criticality=0.3,
            fallback_strategy="ignore",
            timeout_seconds=5.0
        )
        
        assert result is True
        mock_dependency_manager.add_dependency_relation.assert_called_once()
        
        # Check that the dependency was added with correct parameters
        call_args = mock_dependency_manager.add_dependency_relation.call_args[1]
        assert call_args["dependent"] == "api_service"
        assert call_args["dependency"] == "cache"
        assert call_args["relation_type"] == DependencyTypeEnum.OPTIONAL
        assert call_args["criticality"] == 0.3
        assert call_args["fallback_strategy"] == "ignore"
        assert call_args["timeout_seconds"] == 5.0
    
    @pytest.mark.asyncio
    async def test_remove_dependency(self, config_manager, mock_dependency_manager):
        """Test removing a dependency."""
        await config_manager.initialize()
        
        # Remove a dependency
        result = await config_manager.remove_dependency(
            dependent="web_server",
            dependency="cache"
        )
        
        assert result is True
        mock_dependency_manager.remove_dependency_relation.assert_called_once_with(
            "web_server", "cache"
        )
    
    @pytest.mark.asyncio
    async def test_validate_configuration_valid(self, config_manager):
        """Test validating valid configuration changes."""
        await config_manager.initialize()
        
        # Valid configuration
        config_changes = [{
            "dependent": "web_server",
            "dependency": "database",
            "dependency_type": DependencyTypeEnum.HARD,
            "criticality": 0.8,
            "fallback_strategy": "read_only_mode",
            "timeout_seconds": 20.0
        }]
        
        errors = await config_manager.validate_configuration(config_changes)
        assert len(errors) == 0
    
    @pytest.mark.asyncio
    async def test_validate_configuration_invalid(self, config_manager):
        """Test validating invalid configuration changes."""
        await config_manager.initialize()
        
        # Invalid configuration - criticality out of range
        config_changes = [{
            "dependent": "web_server",
            "dependency": "database",
            "dependency_type": DependencyTypeEnum.HARD,
            "criticality": 1.5,  # Invalid - should be between 0.0 and 1.0
            "fallback_strategy": "read_only_mode",
            "timeout_seconds": 20.0
        }]
        
        errors = await config_manager.validate_configuration(config_changes)
        assert len(errors) > 0
        assert any("Criticality" in error for error in errors)
    
    @pytest.mark.asyncio
    async def test_check_circular_dependencies(self, config_manager):
        """Test checking for circular dependencies."""
        await config_manager.initialize()
        
        # Create a circular dependency: database -> api_service -> database
        config_changes = [{
            "dependent": "database",
            "dependency": "api_service",
            "dependency_type": DependencyTypeEnum.SOFT,
            "criticality": 0.5
        }]
        
        errors = await config_manager._check_circular_dependencies(config_changes)
        assert len(errors) > 0
        assert any("Circular dependency" in error for error in errors)
    
    @pytest.mark.asyncio
    async def test_persist_configuration(self, config_manager):
        """Test persisting configuration to file."""
        await config_manager.initialize()
        
        # Persist configuration
        result = await config_manager.persist_configuration()
        assert result is True
        
        # Check that the config file was created
        assert os.path.exists(config_manager.config_file)
        
        # Check file contents
        with open(config_manager.config_file, 'r') as f:
            config = json.load(f)
        
        assert "version" in config
        assert "timestamp" in config
        assert "relations" in config
        assert "settings" in config
        assert len(config["relations"]) == 3  # Three mock relations
    
    @pytest.mark.asyncio
    async def test_load_configuration(self, config_manager, mock_dependency_manager):
        """Test loading configuration from file."""
        await config_manager.initialize()
        
        # Create a config file
        config = {
            "version": "1.0",
            "timestamp": datetime.now().isoformat(),
            "relations": [
                {
                    "dependent": "web_server",
                    "dependency": "database",
                    "dependency_type": "hard",
                    "criticality": 0.9,
                    "fallback_strategy": "read_only_mode",
                    "timeout_seconds": 30.0
                },
                {
                    "dependent": "web_server",
                    "dependency": "cache",
                    "dependency_type": "soft",
                    "criticality": 0.4,
                    "fallback_strategy": "local_cache",
                    "timeout_seconds": 5.0
                }
            ],
            "settings": {
                "cascade_threshold": 0.8,
                "max_parallel_recoveries": 4,
                "dependency_timeout": 25.0
            }
        }
        
        os.makedirs(os.path.dirname(config_manager.config_file), exist_ok=True)
        with open(config_manager.config_file, 'w') as f:
            json.dump(config, f)
        
        # Load configuration
        result = await config_manager.load_configuration()
        assert result is True
        
        # Check that settings were updated
        assert mock_dependency_manager.cascade_threshold == 0.8
        assert mock_dependency_manager.max_parallel_recoveries == 4
        assert mock_dependency_manager.dependency_timeout == 25.0
        
        # Check that relations were updated/added
        assert mock_dependency_manager.update_dependency_relation.call_count == 2
    
    @pytest.mark.asyncio
    async def test_get_configuration_summary(self, config_manager):
        """Test getting configuration summary."""
        await config_manager.initialize()
        
        summary = await config_manager.get_configuration_summary()
        
        assert "total_relations" in summary
        assert summary["total_relations"] == 3  # Three mock relations
        assert "dependency_types" in summary
        assert "criticality_ranges" in summary
        assert "settings" in summary
        assert "last_updated" in summary
    
    @pytest.mark.asyncio
    async def test_get_configuration_history(self, config_manager):
        """Test getting configuration history."""
        await config_manager.initialize()
        
        # Create some backup files
        os.makedirs(config_manager.backup_dir, exist_ok=True)
        backup_files = [
            "dependency_config_20230101_120000.json",
            "dependency_config_20230102_120000.json"
        ]
        
        for file in backup_files:
            with open(os.path.join(config_manager.backup_dir, file), 'w') as f:
                f.write("{}")
        
        history = await config_manager.get_configuration_history()
        
        assert len(history) == 2
        assert history[0]["filename"] == "dependency_config_20230102_120000.json"  # Most recent first
        assert history[1]["filename"] == "dependency_config_20230101_120000.json"


if __name__ == "__main__":
    pytest.main([__file__])