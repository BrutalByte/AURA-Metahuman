#!/usr/bin/env python3
"""
Configuration Validation Strategies
Using Strategy Pattern to simplify validation logic
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
import jsonschema
import re

@dataclass
class ValidationResult:
    """Result of configuration validation."""
    valid: bool
    errors: List[str]
    warnings: List[str]
    details: Dict[str, Any]

class ValidationStrategy(ABC):
    """Abstract base class for validation strategies."""
    
    @abstractmethod
    async def validate(self, config_data: Dict[str, Any], context: Dict[str, Any] = None) -> ValidationResult:
        """Validate configuration data."""
        pass

class SchemaValidationStrategy(ValidationStrategy):
    """JSON Schema validation strategy."""
    
    def __init__(self, schema: Dict[str, Any]):
        self.schema = schema
    
    async def validate(self, config_data: Dict[str, Any], context: Dict[str, Any] = None) -> ValidationResult:
        """Validate against JSON schema."""
        errors = []
        warnings = []
        
        try:
            jsonschema.validate(config_data, self.schema)
        except jsonschema.ValidationError as e:
            errors.append(f"Schema validation error: {e.message}")
        except jsonschema.SchemaError as e:
            errors.append(f"Invalid schema: {e.message}")
        
        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            details={"schema_used": True}
        )

class BusinessRuleValidationStrategy(ValidationStrategy):
    """Business rule validation strategy."""
    
    def __init__(self, rules: List[Callable[[Dict[str, Any]], Optional[str]]]):
        self.rules = rules
    
    async def validate(self, config_data: Dict[str, Any], context: Dict[str, Any] = None) -> ValidationResult:
        """Validate against business rules."""
        errors = []
        warnings = []
        
        for rule in self.rules:
            try:
                error = rule(config_data)
                if error:
                    errors.append(error)
            except Exception as e:
                errors.append(f"Rule validation error: {e}")
        
        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            details={"rules_applied": len(self.rules)}
        )

class SecurityValidationStrategy(ValidationStrategy):
    """Security-focused validation strategy."""
    
    def __init__(self):
        self.sensitive_keys = ['password', 'secret', 'key', 'token', 'credential']
        self.dangerous_patterns = [
            r'<script.*?>.*?</script>',  # XSS
            r'javascript:',              # JavaScript injection
            r'eval\s*\(',               # Code injection
        ]
    
    async def validate(self, config_data: Dict[str, Any], context: Dict[str, Any] = None) -> ValidationResult:
        """Validate for security issues."""
        errors = []
        warnings = []
        
        # Check for sensitive data in plain text
        for key, value in self._flatten_dict(config_data).items():
            if isinstance(value, str):
                # Check for sensitive keys without encryption
                if any(sensitive in key.lower() for sensitive in self.sensitive_keys):
                    if not self._looks_encrypted(value):
                        warnings.append(f"Sensitive value '{key}' appears to be unencrypted")
                
                # Check for dangerous patterns
                for pattern in self.dangerous_patterns:
                    if re.search(pattern, value, re.IGNORECASE):
                        errors.append(f"Dangerous pattern detected in '{key}': potential injection risk")
        
        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            details={"security_checks": len(self.dangerous_patterns)}
        )
    
    def _flatten_dict(self, d: Dict[str, Any], parent_key: str = '') -> Dict[str, Any]:
        """Flatten nested dictionary for easier validation."""
        items = []
        for k, v in d.items():
            new_key = f"{parent_key}.{k}" if parent_key else k
            if isinstance(v, dict):
                items.extend(self._flatten_dict(v, new_key).items())
            else:
                items.append((new_key, v))
        return dict(items)
    
    def _looks_encrypted(self, value: str) -> bool:
        """Check if value looks encrypted/encoded."""
        # Simple heuristics for encrypted data
        if len(value) > 20 and all(c.isalnum() or c in '+/=' for c in value):
            return True  # Looks like base64
        if value.startswith('$') and '$' in value[1:]:
            return True  # Looks like hashed password
        return False

class CompositeValidationStrategy(ValidationStrategy):
    """Composite strategy that runs multiple validation strategies."""
    
    def __init__(self, strategies: List[ValidationStrategy]):
        self.strategies = strategies
    
    async def validate(self, config_data: Dict[str, Any], context: Dict[str, Any] = None) -> ValidationResult:
        """Run all validation strategies and combine results."""
        all_errors = []
        all_warnings = []
        all_details = {}
        
        for i, strategy in enumerate(self.strategies):
            result = await strategy.validate(config_data, context)
            all_errors.extend(result.errors)
            all_warnings.extend(result.warnings)
            all_details[f"strategy_{i}"] = result.details
        
        return ValidationResult(
            valid=len(all_errors) == 0,
            errors=all_errors,
            warnings=all_warnings,
            details=all_details
        )

class ConfigurationValidator:
    """Main configuration validator using strategy pattern."""
    
    def __init__(self):
        self.strategies: Dict[str, ValidationStrategy] = {}
        self.default_strategy = CompositeValidationStrategy([
            SecurityValidationStrategy()
        ])
    
    def register_strategy(self, config_type: str, strategy: ValidationStrategy):
        """Register validation strategy for specific config type."""
        self.strategies[config_type] = strategy
    
    def register_schema_strategy(self, config_type: str, schema: Dict[str, Any], 
                                business_rules: List[Callable] = None):
        """Register schema-based validation strategy."""
        strategies = [SchemaValidationStrategy(schema)]
        
        if business_rules:
            strategies.append(BusinessRuleValidationStrategy(business_rules))
        
        strategies.append(SecurityValidationStrategy())
        
        self.strategies[config_type] = CompositeValidationStrategy(strategies)
    
    async def validate(self, config_type: str, config_data: Dict[str, Any], 
                      context: Dict[str, Any] = None) -> ValidationResult:
        """Validate configuration using appropriate strategy."""
        strategy = self.strategies.get(config_type, self.default_strategy)
        return await strategy.validate(config_data, context)

# Example business rules
def database_port_rule(config: Dict[str, Any]) -> Optional[str]:
    """Validate database port is in valid range."""
    port = config.get('port')
    if port and (port < 1024 or port > 65535):
        return "Database port must be between 1024 and 65535"
    return None

def connection_pool_rule(config: Dict[str, Any]) -> Optional[str]:
    """Validate connection pool size is reasonable."""
    pool_size = config.get('pool_size', 0)
    if pool_size > 100:
        return "Connection pool size should not exceed 100"
    return None

# Usage example
"""
validator = ConfigurationValidator()

# Register database validation
database_schema = {
    "type": "object",
    "properties": {
        "host": {"type": "string"},
        "port": {"type": "integer", "minimum": 1, "maximum": 65535},
        "database": {"type": "string"},
        "pool_size": {"type": "integer", "minimum": 1, "maximum": 100}
    },
    "required": ["host", "database"]
}

validator.register_schema_strategy(
    "database", 
    database_schema, 
    [database_port_rule, connection_pool_rule]
)

# Validate configuration
result = await validator.validate("database", {
    "host": "localhost",
    "port": 5432,
    "database": "aura",
    "pool_size": 10
})
"""