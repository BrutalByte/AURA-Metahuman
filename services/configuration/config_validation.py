#!/usr/bin/env python3
"""
Configuration Validation Module
Extracted from AdvancedConfigManager to improve maintainability
"""

import logging
import jsonschema
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from .advanced_config_manager import ConfigValidationRule

logger = logging.getLogger(__name__)

@dataclass
class ValidationResult:
    """Configuration validation result."""
    valid: bool
    errors: List[str]
    warnings: List[str]

class ConfigValidator:
    """Handles configuration validation logic."""
    
    def __init__(self, templates: Dict[str, Any], validation_rules: Dict[str, List[ConfigValidationRule]]):
        self.templates = templates
        self.validation_rules = validation_rules
    
    async def validate_configuration(self, name: str, config_data: Dict[str, Any]) -> ValidationResult:
        """Validate configuration against schema and rules."""
        result = ValidationResult(valid=True, errors=[], warnings=[])
        
        try:
            # Schema validation
            if name in self.templates:
                template = self.templates[name]
                try:
                    jsonschema.validate(config_data, template.schema)
                except jsonschema.ValidationError as e:
                    result.valid = False
                    result.errors.append(f"Schema validation error: {e.message}")
                
                # Required fields validation
                for field in template.required_fields:
                    if field not in config_data:
                        result.valid = False
                        result.errors.append(f"Required field missing: {field}")
                
                # Template-specific rules
                for rule in template.validation_rules:
                    rule_result = await self._apply_validation_rule(rule, config_data)
                    if not rule_result.valid:
                        if rule.severity == "error":
                            result.valid = False
                            result.errors.extend(rule_result.errors)
                        else:
                            result.warnings.extend(rule_result.errors)
            
            # Custom validation rules
            if name in self.validation_rules:
                for rule in self.validation_rules[name]:
                    rule_result = await self._apply_validation_rule(rule, config_data)
                    if not rule_result.valid:
                        if rule.severity == "error":
                            result.valid = False
                            result.errors.extend(rule_result.errors)
                        else:
                            result.warnings.extend(rule_result.errors)
            
        except Exception as e:
            result.valid = False
            result.errors.append(f"Validation error: {str(e)}")
        
        return result
    
    async def _apply_validation_rule(self, rule: ConfigValidationRule, 
                                   config_data: Dict[str, Any]) -> ValidationResult:
        """Apply a single validation rule."""
        result = ValidationResult(valid=True, errors=[], warnings=[])
        
        try:
            value = self._get_nested_value(config_data, rule.path)
            
            if rule.rule_type == "type":
                expected_type = rule.parameters.get("type")
                if not isinstance(value, expected_type):
                    result.valid = False
                    result.errors.append(rule.error_message)
            
            elif rule.rule_type == "range":
                min_val = rule.parameters.get("min")
                max_val = rule.parameters.get("max")
                if min_val is not None and value < min_val:
                    result.valid = False
                    result.errors.append(rule.error_message)
                if max_val is not None and value > max_val:
                    result.valid = False
                    result.errors.append(rule.error_message)
            
            elif rule.rule_type == "enum":
                allowed_values = rule.parameters.get("values", [])
                if value not in allowed_values:
                    result.valid = False
                    result.errors.append(rule.error_message)
            
            elif rule.rule_type == "regex":
                import re
                pattern = rule.parameters.get("pattern")
                if pattern and not re.match(pattern, str(value)):
                    result.valid = False
                    result.errors.append(rule.error_message)
            
            elif rule.rule_type == "custom":
                # Custom validation logic
                if rule.path == "jwt_secret":
                    min_length = rule.parameters.get("min_length", 32)
                    if len(str(value)) < min_length:
                        result.valid = False
                        result.errors.append(rule.error_message)
            
        except Exception as e:
            result.valid = False
            result.errors.append(f"Rule application error: {str(e)}")
        
        return result
    
    def _get_nested_value(self, data: Dict[str, Any], path: str) -> Any:
        """Get value from nested dictionary using dot notation."""
        keys = path.split('.')
        value = data
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return None
        
        return value