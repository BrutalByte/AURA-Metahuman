"""
Dependency Configuration Manager - Dynamic configuration for service dependencies.

Provides tools for dynamically configuring dependency relationships, including
dependency types, criticality levels, and fallback strategies.
"""

import logging
import json
import os
from typing import Dict, List, Any, Optional, Tuple, Set
from datetime import datetime

from .dependency_manager import (
    DependencyTypeEnum,
    DependencyRelation
)
from .enhanced_dependency_models import EnhancedDependencyRelation
from .interfaces import IConfigurationManager


logger = logging.getLogger(__name__)


class ConfigValidationError(Exception):
    """Exception raised for dependency configuration validation errors."""
    pass


class DependencyConfigManager:
    """Manager for dependency configuration."""
    
    def __init__(self, dependency_manager, config_manager: Optional[IConfigurationManager] = None):
        """Initialize the dependency configuration manager."""
        self.dependency_manager = dependency_manager
        self.config_manager = config_manager
        self.logger = logging.getLogger(__name__)
        
        # Configuration paths
        self.config_dir = os.path.join("config")
        self.config_file = os.path.join(self.config_dir, "dependency_config.json")
        self.backup_dir = os.path.join(self.config_dir, "backups")
        
        # Configuration validation rules
        self.validation_rules = {
            "criticality": {
                "min": 0.0,
                "max": 1.0
            },
            "timeout_seconds": {
                "min": 0.1,
                "max": 300.0
            },
            "max_dependencies_per_service": 20,
            "max_fallback_strategy_length": 100
        }
    
    async def initialize(self) -> None:
        """Initialize the configuration manager."""
        self.logger.info("Initializing Dependency Configuration Manager...")
        
        # Create config directories if they don't exist
        os.makedirs(self.config_dir, exist_ok=True)
        os.makedirs(self.backup_dir, exist_ok=True)
        
        # Clean up old backup files
        await self.cleanup_old_backups(max_backups=10)
        
        # Load any existing configuration
        await self.load_configuration()
        
        self.logger.info("Dependency Configuration Manager initialized")
    
    async def update_dependency_type(self, dependent: str, dependency: str, 
                                  dep_type: DependencyTypeEnum) -> bool:
        """Update dependency type configuration."""
        # Get the current relation
        relation = await self.dependency_manager.get_dependency_relation(dependent, dependency)
        if not relation:
            self.logger.warning(f"Cannot update type for non-existent dependency: {dependent} -> {dependency}")
            return False
        
        # Create config changes
        config_changes = {
            "dependent": dependent,
            "dependency": dependency,
            "dependency_type": dep_type,
            "criticality": relation.criticality,
            "fallback_strategy": relation.fallback_strategy,
            "timeout_seconds": relation.timeout_seconds
        }
        
        # Validate changes
        validation_errors = await self.validate_configuration([config_changes])
        if validation_errors:
            self.logger.error(f"Configuration validation failed: {validation_errors}")
            return False
        
        # Apply changes
        result = await self.dependency_manager.update_dependency_relation(
            dependent=dependent,
            dependency=dependency,
            relation_type=dep_type,
            criticality=relation.criticality,
            fallback_strategy=relation.fallback_strategy,
            timeout_seconds=relation.timeout_seconds
        )
        
        if result:
            # Save configuration
            await self.persist_configuration()
        
        return result
    
    async def update_criticality(self, dependent: str, dependency: str, 
                               criticality: float) -> bool:
        """Update dependency criticality configuration."""
        # Get the current relation
        relation = await self.dependency_manager.get_dependency_relation(dependent, dependency)
        if not relation:
            self.logger.warning(f"Cannot update criticality for non-existent dependency: {dependent} -> {dependency}")
            return False
        
        # Create config changes
        config_changes = {
            "dependent": dependent,
            "dependency": dependency,
            "dependency_type": relation.dependency_type,
            "criticality": criticality,
            "fallback_strategy": relation.fallback_strategy,
            "timeout_seconds": relation.timeout_seconds
        }
        
        # Validate changes
        validation_errors = await self.validate_configuration([config_changes])
        if validation_errors:
            self.logger.error(f"Configuration validation failed: {validation_errors}")
            return False
        
        # Apply changes
        result = await self.dependency_manager.update_dependency_relation(
            dependent=dependent,
            dependency=dependency,
            relation_type=relation.dependency_type,
            criticality=criticality,
            fallback_strategy=relation.fallback_strategy,
            timeout_seconds=relation.timeout_seconds
        )
        
        if result:
            # Save configuration
            await self.persist_configuration()
        
        return result
    
    async def update_fallback_strategy(self, dependent: str, dependency: str, 
                                     fallback_strategy: Optional[str]) -> bool:
        """Update dependency fallback strategy configuration."""
        # Get the current relation
        relation = await self.dependency_manager.get_dependency_relation(dependent, dependency)
        if not relation:
            self.logger.warning(f"Cannot update fallback strategy for non-existent dependency: {dependent} -> {dependency}")
            return False
        
        # Create config changes
        config_changes = {
            "dependent": dependent,
            "dependency": dependency,
            "dependency_type": relation.dependency_type,
            "criticality": relation.criticality,
            "fallback_strategy": fallback_strategy,
            "timeout_seconds": relation.timeout_seconds
        }
        
        # Validate changes
        validation_errors = await self.validate_configuration([config_changes])
        if validation_errors:
            self.logger.error(f"Configuration validation failed: {validation_errors}")
            return False
        
        # Apply changes
        result = await self.dependency_manager.update_dependency_relation(
            dependent=dependent,
            dependency=dependency,
            relation_type=relation.dependency_type,
            criticality=relation.criticality,
            fallback_strategy=fallback_strategy,
            timeout_seconds=relation.timeout_seconds
        )
        
        if result:
            # Save configuration
            await self.persist_configuration()
        
        return result
    
    async def update_timeout(self, dependent: str, dependency: str, 
                          timeout_seconds: Optional[float]) -> bool:
        """Update dependency timeout configuration."""
        # Get the current relation
        relation = await self.dependency_manager.get_dependency_relation(dependent, dependency)
        if not relation:
            self.logger.warning(f"Cannot update timeout for non-existent dependency: {dependent} -> {dependency}")
            return False
        
        # Create config changes
        config_changes = {
            "dependent": dependent,
            "dependency": dependency,
            "dependency_type": relation.dependency_type,
            "criticality": relation.criticality,
            "fallback_strategy": relation.fallback_strategy,
            "timeout_seconds": timeout_seconds
        }
        
        # Validate changes
        validation_errors = await self.validate_configuration([config_changes])
        if validation_errors:
            self.logger.error(f"Configuration validation failed: {validation_errors}")
            return False
        
        # Apply changes
        result = await self.dependency_manager.update_dependency_relation(
            dependent=dependent,
            dependency=dependency,
            relation_type=relation.dependency_type,
            criticality=relation.criticality,
            fallback_strategy=relation.fallback_strategy,
            timeout_seconds=timeout_seconds
        )
        
        if result:
            # Save configuration
            await self.persist_configuration()
        
        return result
    
    async def add_dependency(self, dependent: str, dependency: str,
                          dep_type: DependencyTypeEnum,
                          criticality: float,
                          fallback_strategy: Optional[str] = None,
                          timeout_seconds: Optional[float] = None) -> bool:
        """Add a new dependency relationship."""
        # Create config changes
        config_changes = {
            "dependent": dependent,
            "dependency": dependency,
            "dependency_type": dep_type,
            "criticality": criticality,
            "fallback_strategy": fallback_strategy,
            "timeout_seconds": timeout_seconds
        }
        
        # Validate changes
        validation_errors = await self.validate_configuration([config_changes])
        if validation_errors:
            self.logger.error(f"Configuration validation failed: {validation_errors}")
            return False
        
        # Apply changes
        result = await self.dependency_manager.add_dependency_relation(
            dependent=dependent,
            dependency=dependency,
            relation_type=dep_type,
            criticality=criticality,
            fallback_strategy=fallback_strategy,
            timeout_seconds=timeout_seconds
        )
        
        if result:
            # Save configuration
            await self.persist_configuration()
        
        return result
    
    async def remove_dependency(self, dependent: str, dependency: str) -> bool:
        """Remove a dependency relationship."""
        # Check if the dependency exists
        relation = await self.dependency_manager.get_dependency_relation(dependent, dependency)
        if not relation:
            self.logger.warning(f"Cannot remove non-existent dependency: {dependent} -> {dependency}")
            return False
        
        # Apply changes
        result = await self.dependency_manager.remove_dependency_relation(dependent, dependency)
        
        if result:
            # Save configuration
            await self.persist_configuration()
        
        return result
    
    async def validate_configuration(self, config_changes: List[Dict[str, Any]]) -> List[str]:
        """Validate proposed configuration changes."""
        errors = []
        
        for change in config_changes:
            # Check required fields
            required_fields = ["dependent", "dependency", "dependency_type", "criticality"]
            for field in required_fields:
                if field not in change:
                    errors.append(f"Missing required field: {field}")
            
            if errors:
                continue
            
            # Validate dependency type
            try:
                if isinstance(change["dependency_type"], str):
                    DependencyTypeEnum(change["dependency_type"])
            except ValueError:
                errors.append(f"Invalid dependency type: {change['dependency_type']}")
            
            # Validate criticality
            criticality = change["criticality"]
            if not isinstance(criticality, (int, float)):
                errors.append(f"Criticality must be a number: {criticality}")
            elif criticality < self.validation_rules["criticality"]["min"] or criticality > self.validation_rules["criticality"]["max"]:
                errors.append(f"Criticality must be between {self.validation_rules['criticality']['min']} and {self.validation_rules['criticality']['max']}: {criticality}")
            
            # Validate timeout if provided
            if "timeout_seconds" in change and change["timeout_seconds"] is not None:
                timeout = change["timeout_seconds"]
                if not isinstance(timeout, (int, float)):
                    errors.append(f"Timeout must be a number: {timeout}")
                elif timeout < self.validation_rules["timeout_seconds"]["min"] or timeout > self.validation_rules["timeout_seconds"]["max"]:
                    errors.append(f"Timeout must be between {self.validation_rules['timeout_seconds']['min']} and {self.validation_rules['timeout_seconds']['max']}: {timeout}")
            
            # Validate fallback strategy if provided
            if "fallback_strategy" in change and change["fallback_strategy"] is not None:
                fallback = change["fallback_strategy"]
                if not isinstance(fallback, str):
                    errors.append(f"Fallback strategy must be a string: {fallback}")
                elif len(fallback) > self.validation_rules["max_fallback_strategy_length"]:
                    errors.append(f"Fallback strategy too long (max {self.validation_rules['max_fallback_strategy_length']} chars): {len(fallback)}")
        
        # Check for circular dependencies
        if not errors:
            errors.extend(await self._check_circular_dependencies(config_changes))
        
        return errors
    
    async def _check_circular_dependencies(self, config_changes: List[Dict[str, Any]]) -> List[str]:
        """Check for circular dependencies in the configuration."""
        errors = []
        
        # Build a dependency graph including the proposed changes
        dependency_graph = {}
        
        # Get existing dependencies
        services = await self.dependency_manager.service_registry.get_all_services()
        for service_name, service_info in services.items():
            dependency_graph[service_name] = set(service_info.config.dependencies)
        
        # Apply proposed changes
        for change in config_changes:
            dependent = change["dependent"]
            dependency = change["dependency"]
            
            # For additions/updates, add to the graph
            if dependent not in dependency_graph:
                dependency_graph[dependent] = set()
            dependency_graph[dependent].add(dependency)
        
        # Check for cycles
        def has_cycle(service: str, path: Set[str]) -> bool:
            if service in path:
                return True
            
            path.add(service)
            for dep in dependency_graph.get(service, set()):
                if has_cycle(dep, path.copy()):
                    return True
            
            return False
        
        # Check each service for cycles
        for service in dependency_graph:
            if has_cycle(service, set()):
                errors.append(f"Circular dependency detected involving service: {service}")
                break
        
        return errors
    
    async def persist_configuration(self) -> bool:
        """Persist current configuration to storage."""
        try:
            # Create a backup of the current configuration
            if os.path.exists(self.config_file):
                backup_file = os.path.join(
                    self.backup_dir, 
                    f"dependency_config_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                )
                try:
                    with open(self.config_file, 'r') as src, open(backup_file, 'w') as dst:
                        dst.write(src.read())
                    self.logger.info(f"Created backup of dependency configuration: {backup_file}")
                except Exception as backup_error:
                    self.logger.warning(f"Failed to create backup: {backup_error}")
                    # Continue with persistence even if backup fails
            
            # Get all dependency relations
            relations = []
            for key, relation in self.dependency_manager._enhanced_dependency_relations.items():
                relations.append({
                    "dependent": relation.dependent,
                    "dependency": relation.dependency,
                    "dependency_type": relation.dependency_type.value,
                    "criticality": relation.criticality,
                    "fallback_strategy": relation.fallback_strategy,
                    "timeout_seconds": relation.timeout_seconds,
                    "observed_frequency": getattr(relation, 'observed_frequency', 0.0),
                    "confidence_level": getattr(relation, 'confidence_level', 1.0),
                    "last_updated": getattr(relation, 'last_updated', datetime.now()).isoformat() if hasattr(relation, 'last_updated') and relation.last_updated else datetime.now().isoformat()
                })
            
            # Create configuration object
            config = {
                "version": "1.0",
                "timestamp": datetime.now().isoformat(),
                "relations": relations,
                "settings": {
                    "cascade_threshold": getattr(self.dependency_manager, 'cascade_threshold', 0.7),
                    "max_parallel_recoveries": getattr(self.dependency_manager, 'max_parallel_recoveries', 3),
                    "dependency_timeout": getattr(self.dependency_manager, 'dependency_timeout', 30.0)
                },
                "metadata": {
                    "total_relations": len(relations),
                    "config_version": "1.0",
                    "created_by": "DependencyConfigManager"
                }
            }
            
            # Use atomic write - write to temporary file first, then rename
            temp_file = f"{self.config_file}.tmp"
            try:
                with open(temp_file, 'w') as f:
                    json.dump(config, f, indent=2, ensure_ascii=False)
                
                # Atomic rename (works on most filesystems)
                if os.path.exists(self.config_file):
                    # On Windows, need to remove the target file first
                    if os.name == 'nt':
                        os.remove(self.config_file)
                os.rename(temp_file, self.config_file)
                
            except Exception as write_error:
                # Clean up temp file if it exists
                if os.path.exists(temp_file):
                    try:
                        os.remove(temp_file)
                    except:
                        pass
                raise write_error
            
            self.logger.info(f"Persisted dependency configuration to {self.config_file} ({len(relations)} relations)")
            return True
            
        except Exception as e:
            self.logger.error(f"Error persisting dependency configuration: {e}", exc_info=True)
            return False
    
    async def load_configuration(self) -> bool:
        """Load configuration from storage."""
        try:
            if not os.path.exists(self.config_file):
                self.logger.info(f"No dependency configuration file found at {self.config_file}")
                return False
            
            # Validate file is readable and not empty
            try:
                file_size = os.path.getsize(self.config_file)
                if file_size == 0:
                    self.logger.warning(f"Configuration file is empty: {self.config_file}")
                    return False
            except OSError as e:
                self.logger.error(f"Cannot access configuration file: {e}")
                return False
            
            # Load and parse configuration
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
            except json.JSONDecodeError as e:
                self.logger.error(f"Invalid JSON in configuration file: {e}")
                # Try to load from backup
                return await self._load_from_backup()
            except Exception as e:
                self.logger.error(f"Error reading configuration file: {e}")
                return False
            
            # Validate configuration structure
            if not isinstance(config, dict):
                self.logger.error("Configuration must be a JSON object")
                return False
            
            # Check version compatibility
            config_version = config.get("version", "unknown")
            if config_version != "1.0":
                self.logger.warning(f"Configuration version {config_version} may not be fully compatible")
            
            # Load settings with validation
            if "settings" in config and isinstance(config["settings"], dict):
                settings = config["settings"]
                
                # Validate and set cascade_threshold
                cascade_threshold = settings.get("cascade_threshold")
                if cascade_threshold is not None and isinstance(cascade_threshold, (int, float)) and 0.0 <= cascade_threshold <= 1.0:
                    self.dependency_manager.cascade_threshold = cascade_threshold
                
                # Validate and set max_parallel_recoveries
                max_parallel = settings.get("max_parallel_recoveries")
                if max_parallel is not None and isinstance(max_parallel, int) and max_parallel > 0:
                    self.dependency_manager.max_parallel_recoveries = max_parallel
                
                # Validate and set dependency_timeout
                dep_timeout = settings.get("dependency_timeout")
                if dep_timeout is not None and isinstance(dep_timeout, (int, float)) and dep_timeout > 0:
                    self.dependency_manager.dependency_timeout = dep_timeout
            
            # Load relations with validation
            relations_loaded = 0
            relations_failed = 0
            
            if "relations" in config and isinstance(config["relations"], list):
                for relation_data in config["relations"]:
                    try:
                        # Validate required fields
                        if not all(key in relation_data for key in ["dependent", "dependency", "dependency_type", "criticality"]):
                            self.logger.warning(f"Skipping relation with missing required fields: {relation_data}")
                            relations_failed += 1
                            continue
                        
                        dependent = relation_data["dependent"]
                        dependency = relation_data["dependency"]
                        
                        # Validate dependency type
                        try:
                            dep_type = DependencyTypeEnum(relation_data["dependency_type"])
                        except ValueError:
                            self.logger.warning(f"Invalid dependency type '{relation_data['dependency_type']}' for {dependent} -> {dependency}")
                            relations_failed += 1
                            continue
                        
                        # Validate criticality
                        criticality = relation_data["criticality"]
                        if not isinstance(criticality, (int, float)) or not (0.0 <= criticality <= 1.0):
                            self.logger.warning(f"Invalid criticality {criticality} for {dependent} -> {dependency}")
                            relations_failed += 1
                            continue
                        
                        # Check if the relation already exists
                        relation = await self.dependency_manager.get_dependency_relation(dependent, dependency)
                        if relation:
                            # Update existing relation
                            await self.dependency_manager.update_dependency_relation(
                                dependent=dependent,
                                dependency=dependency,
                                relation_type=dep_type,
                                criticality=criticality,
                                fallback_strategy=relation_data.get("fallback_strategy"),
                                timeout_seconds=relation_data.get("timeout_seconds")
                            )
                        else:
                            # Add new relation
                            await self.dependency_manager.add_dependency_relation(
                                dependent=dependent,
                                dependency=dependency,
                                relation_type=dep_type,
                                criticality=criticality,
                                fallback_strategy=relation_data.get("fallback_strategy"),
                                timeout_seconds=relation_data.get("timeout_seconds")
                            )
                        
                        relations_loaded += 1
                        
                    except Exception as relation_error:
                        self.logger.error(f"Error loading relation {relation_data}: {relation_error}")
                        relations_failed += 1
                        continue
            
            self.logger.info(f"Loaded dependency configuration from {self.config_file} ({relations_loaded} relations loaded, {relations_failed} failed)")
            return True
            
        except Exception as e:
            self.logger.error(f"Error loading dependency configuration: {e}", exc_info=True)
            return False
    
    async def _load_from_backup(self) -> bool:
        """Attempt to load configuration from the most recent backup."""
        try:
            # Get list of backup files
            backup_files = [f for f in os.listdir(self.backup_dir) if f.startswith("dependency_config_") and f.endswith(".json")]
            if not backup_files:
                self.logger.error("No backup files available")
                return False
            
            # Sort by timestamp (most recent first)
            backup_files.sort(reverse=True)
            
            for backup_file in backup_files:
                backup_path = os.path.join(self.backup_dir, backup_file)
                try:
                    self.logger.info(f"Attempting to load from backup: {backup_file}")
                    
                    # Temporarily replace config file path
                    original_config_file = self.config_file
                    self.config_file = backup_path
                    
                    # Try to load from backup
                    result = await self.load_configuration()
                    
                    # Restore original config file path
                    self.config_file = original_config_file
                    
                    if result:
                        self.logger.info(f"Successfully loaded configuration from backup: {backup_file}")
                        return True
                        
                except Exception as backup_error:
                    self.logger.warning(f"Failed to load from backup {backup_file}: {backup_error}")
                    continue
            
            self.logger.error("All backup files failed to load")
            return False
            
        except Exception as e:
            self.logger.error(f"Error loading from backup: {e}", exc_info=True)
            return False
    
    async def get_configuration_summary(self) -> Dict[str, Any]:
        """Get a summary of the current configuration."""
        # Count dependency types
        dependency_types = {}
        criticality_ranges = {"low": 0, "medium": 0, "high": 0}
        
        for relation in self.dependency_manager._enhanced_dependency_relations.values():
            # Count by dependency type
            dep_type = relation.dependency_type.value
            if dep_type not in dependency_types:
                dependency_types[dep_type] = 0
            dependency_types[dep_type] += 1
            
            # Count by criticality range
            if relation.criticality < 0.3:
                criticality_ranges["low"] += 1
            elif relation.criticality < 0.7:
                criticality_ranges["medium"] += 1
            else:
                criticality_ranges["high"] += 1
        
        # Get settings
        settings = {
            "cascade_threshold": self.dependency_manager.cascade_threshold,
            "max_parallel_recoveries": self.dependency_manager.max_parallel_recoveries,
            "dependency_timeout": self.dependency_manager.dependency_timeout
        }
        
        return {
            "total_relations": len(self.dependency_manager._enhanced_dependency_relations),
            "dependency_types": dependency_types,
            "criticality_ranges": criticality_ranges,
            "settings": settings,
            "last_updated": datetime.now().isoformat()
        }
    
    async def get_configuration_history(self) -> List[Dict[str, Any]]:
        """Get history of configuration changes."""
        history = []
        
        try:
            # List backup files
            backup_files = [f for f in os.listdir(self.backup_dir) if f.startswith("dependency_config_")]
            backup_files.sort(reverse=True)  # Most recent first
            
            for backup_file in backup_files:
                file_path = os.path.join(self.backup_dir, backup_file)
                timestamp = backup_file.replace("dependency_config_", "").replace(".json", "")
                
                # Try to parse timestamp
                try:
                    dt = datetime.strptime(timestamp, "%Y%m%d_%H%M%S")
                    formatted_time = dt.isoformat()
                except ValueError:
                    formatted_time = timestamp
                
                # Get file size
                size = os.path.getsize(file_path)
                
                history.append({
                    "filename": backup_file,
                    "timestamp": formatted_time,
                    "size_bytes": size
                })
            
            return history
            
        except Exception as e:
            self.logger.error(f"Error getting configuration history: {e}", exc_info=True)
            return []
    
    async def cleanup_old_backups(self, max_backups: int = 10) -> int:
        """Clean up old backup files, keeping only the most recent ones."""
        try:
            # List backup files
            backup_files = [f for f in os.listdir(self.backup_dir) if f.startswith("dependency_config_")]
            
            if len(backup_files) <= max_backups:
                return 0  # No cleanup needed
            
            # Sort by timestamp (oldest first for deletion)
            backup_files.sort()
            
            # Delete oldest files
            files_to_delete = backup_files[:-max_backups]
            deleted_count = 0
            
            for backup_file in files_to_delete:
                file_path = os.path.join(self.backup_dir, backup_file)
                try:
                    os.remove(file_path)
                    deleted_count += 1
                    self.logger.debug(f"Deleted old backup: {backup_file}")
                except Exception as delete_error:
                    self.logger.warning(f"Failed to delete backup {backup_file}: {delete_error}")
            
            if deleted_count > 0:
                self.logger.info(f"Cleaned up {deleted_count} old backup files")
            
            return deleted_count
            
        except Exception as e:
            self.logger.error(f"Error cleaning up old backups: {e}", exc_info=True)
            return 0
    
    async def validate_configuration_file(self) -> Dict[str, Any]:
        """Validate the current configuration file and return status."""
        result = {
            "valid": False,
            "errors": [],
            "warnings": [],
            "file_exists": False,
            "file_size": 0,
            "relations_count": 0,
            "version": None
        }
        
        try:
            # Check if file exists
            if not os.path.exists(self.config_file):
                result["errors"].append("Configuration file does not exist")
                return result
            
            result["file_exists"] = True
            result["file_size"] = os.path.getsize(self.config_file)
            
            # Check if file is empty
            if result["file_size"] == 0:
                result["errors"].append("Configuration file is empty")
                return result
            
            # Try to parse JSON
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
            except json.JSONDecodeError as e:
                result["errors"].append(f"Invalid JSON: {e}")
                return result
            
            # Validate structure
            if not isinstance(config, dict):
                result["errors"].append("Configuration must be a JSON object")
                return result
            
            # Check version
            result["version"] = config.get("version", "unknown")
            if result["version"] != "1.0":
                result["warnings"].append(f"Configuration version {result['version']} may not be fully compatible")
            
            # Validate relations
            if "relations" in config:
                if not isinstance(config["relations"], list):
                    result["errors"].append("Relations must be a list")
                else:
                    result["relations_count"] = len(config["relations"])
                    
                    # Validate each relation
                    for i, relation in enumerate(config["relations"]):
                        if not isinstance(relation, dict):
                            result["errors"].append(f"Relation {i} must be an object")
                            continue
                        
                        # Check required fields
                        required_fields = ["dependent", "dependency", "dependency_type", "criticality"]
                        for field in required_fields:
                            if field not in relation:
                                result["errors"].append(f"Relation {i} missing required field: {field}")
                        
                        # Validate dependency type
                        if "dependency_type" in relation:
                            try:
                                DependencyTypeEnum(relation["dependency_type"])
                            except ValueError:
                                result["errors"].append(f"Relation {i} has invalid dependency type: {relation['dependency_type']}")
                        
                        # Validate criticality
                        if "criticality" in relation:
                            criticality = relation["criticality"]
                            if not isinstance(criticality, (int, float)) or not (0.0 <= criticality <= 1.0):
                                result["errors"].append(f"Relation {i} has invalid criticality: {criticality}")
            
            # Validate settings
            if "settings" in config:
                if not isinstance(config["settings"], dict):
                    result["errors"].append("Settings must be an object")
                else:
                    settings = config["settings"]
                    
                    # Validate cascade_threshold
                    if "cascade_threshold" in settings:
                        threshold = settings["cascade_threshold"]
                        if not isinstance(threshold, (int, float)) or not (0.0 <= threshold <= 1.0):
                            result["errors"].append(f"Invalid cascade_threshold: {threshold}")
                    
                    # Validate max_parallel_recoveries
                    if "max_parallel_recoveries" in settings:
                        max_parallel = settings["max_parallel_recoveries"]
                        if not isinstance(max_parallel, int) or max_parallel <= 0:
                            result["errors"].append(f"Invalid max_parallel_recoveries: {max_parallel}")
                    
                    # Validate dependency_timeout
                    if "dependency_timeout" in settings:
                        timeout = settings["dependency_timeout"]
                        if not isinstance(timeout, (int, float)) or timeout <= 0:
                            result["errors"].append(f"Invalid dependency_timeout: {timeout}")
            
            # Set valid flag
            result["valid"] = len(result["errors"]) == 0
            
            return result
            
        except Exception as e:
            result["errors"].append(f"Unexpected error during validation: {e}")
            return result