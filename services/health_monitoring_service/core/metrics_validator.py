"""
Enhanced input validation and sanitization for metrics collection.

This module provides comprehensive validation and sanitization to prevent
injection attacks and ensure data integrity.
"""

import re
from typing import Any, Dict, List, Optional, Union
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# Security patterns to detect potential injection attempts
SUSPICIOUS_PATTERNS = [
    r'<script[^>]*>.*?</script>',  # XSS
    r'javascript:',               # JavaScript injection
    r'data:text/html',           # Data URI injection
    r'vbscript:',                # VBScript injection
    r'on\w+\s*=',                # Event handlers
    r'expression\s*\(',          # CSS expression
    r'import\s+',                # Python import
    r'exec\s*\(',                # Code execution
    r'eval\s*\(',                # Code evaluation
    r'__\w+__',                  # Python dunder methods
]

# Compiled regex patterns for performance
SUSPICIOUS_REGEX = [re.compile(pattern, re.IGNORECASE) for pattern in SUSPICIOUS_PATTERNS]

# Maximum lengths for different field types
MAX_LENGTHS = {
    'service_name': 100,
    'metric_name': 100,
    'tag_key': 50,
    'tag_value': 200,
    'metadata_key': 50,
    'string_value': 1000,
}

# Valid characters for identifiers
VALID_IDENTIFIER_PATTERN = re.compile(r'^[a-zA-Z0-9_\-\.]+$')


class ValidationError(Exception):
    """Raised when validation fails."""
    pass


class MetricsValidator:
    """Enhanced validator for metrics data with security checks."""
    
    @staticmethod
    def validate_service_name(service_name: str) -> str:
        """
        Validate and sanitize service name.
        
        Args:
            service_name: The service name to validate
            
        Returns:
            Sanitized service name
            
        Raises:
            ValidationError: If validation fails
        """
        if not service_name or not isinstance(service_name, str):
            raise ValidationError("Service name must be a non-empty string")
        
        service_name = service_name.strip()
        
        if len(service_name) > MAX_LENGTHS['service_name']:
            raise ValidationError(f"Service name too long (max {MAX_LENGTHS['service_name']} chars)")
        
        if not VALID_IDENTIFIER_PATTERN.match(service_name):
            raise ValidationError("Service name contains invalid characters")
        
        # Check for suspicious patterns
        if MetricsValidator._contains_suspicious_content(service_name):
            raise ValidationError("Service name contains suspicious content")
        
        return service_name
    
    @staticmethod
    def validate_metric_name(metric_name: str) -> str:
        """
        Validate and sanitize metric name.
        
        Args:
            metric_name: The metric name to validate
            
        Returns:
            Sanitized metric name
            
        Raises:
            ValidationError: If validation fails
        """
        if not metric_name or not isinstance(metric_name, str):
            raise ValidationError("Metric name must be a non-empty string")
        
        metric_name = metric_name.strip()
        
        if len(metric_name) > MAX_LENGTHS['metric_name']:
            raise ValidationError(f"Metric name too long (max {MAX_LENGTHS['metric_name']} chars)")
        
        if not VALID_IDENTIFIER_PATTERN.match(metric_name):
            raise ValidationError("Metric name contains invalid characters")
        
        # Check for suspicious patterns
        if MetricsValidator._contains_suspicious_content(metric_name):
            raise ValidationError("Metric name contains suspicious content")
        
        return metric_name
    
    @staticmethod
    def validate_metric_value(value: Any, metric_type: str) -> Any:
        """
        Validate metric value based on type.
        
        Args:
            value: The metric value to validate
            metric_type: The type of metric
            
        Returns:
            Validated value
            
        Raises:
            ValidationError: If validation fails
        """
        if value is None:
            raise ValidationError("Metric value cannot be None")
        
        # Type-specific validation
        if metric_type in ['counter', 'gauge', 'timer', 'histogram']:
            if not isinstance(value, (int, float)):
                try:
                    value = float(value)
                except (ValueError, TypeError):
                    raise ValidationError(f"Invalid numeric value for {metric_type}: {value}")
            
            # Counter-specific validation
            if metric_type == 'counter' and value < 0:
                raise ValidationError("Counter values cannot be negative")
            
            # Range validation for percentages
            if metric_type == 'gauge' and isinstance(value, (int, float)):
                if value < -1e10 or value > 1e10:  # Reasonable bounds
                    raise ValidationError("Gauge value out of reasonable range")
        
        elif isinstance(value, str):
            if len(value) > MAX_LENGTHS['string_value']:
                raise ValidationError(f"String value too long (max {MAX_LENGTHS['string_value']} chars)")
            
            # Check for suspicious content in string values
            if MetricsValidator._contains_suspicious_content(value):
                logger.warning(f"Suspicious content detected in metric value: {value[:50]}...")
                # Sanitize instead of rejecting
                value = MetricsValidator._sanitize_string(value)
        
        return value
    
    @staticmethod
    def validate_tags(tags: Dict[str, str]) -> Dict[str, str]:
        """
        Validate and sanitize tags dictionary.
        
        Args:
            tags: Dictionary of tags to validate
            
        Returns:
            Sanitized tags dictionary
            
        Raises:
            ValidationError: If validation fails
        """
        if not isinstance(tags, dict):
            raise ValidationError("Tags must be a dictionary")
        
        if len(tags) > 50:  # Reasonable limit
            raise ValidationError("Too many tags (max 50)")
        
        sanitized_tags = {}
        
        for key, value in tags.items():
            # Validate key
            if not isinstance(key, str) or not key.strip():
                raise ValidationError("Tag keys must be non-empty strings")
            
            key = key.strip()
            if len(key) > MAX_LENGTHS['tag_key']:
                raise ValidationError(f"Tag key too long (max {MAX_LENGTHS['tag_key']} chars)")
            
            if not VALID_IDENTIFIER_PATTERN.match(key):
                raise ValidationError(f"Tag key contains invalid characters: {key}")
            
            # Validate value
            if not isinstance(value, str):
                value = str(value)
            
            value = value.strip()
            if len(value) > MAX_LENGTHS['tag_value']:
                raise ValidationError(f"Tag value too long (max {MAX_LENGTHS['tag_value']} chars)")
            
            # Sanitize suspicious content
            if MetricsValidator._contains_suspicious_content(key):
                raise ValidationError(f"Tag key contains suspicious content: {key}")
            
            if MetricsValidator._contains_suspicious_content(value):
                logger.warning(f"Suspicious content in tag value for key '{key}', sanitizing...")
                value = MetricsValidator._sanitize_string(value)
            
            sanitized_tags[key] = value
        
        return sanitized_tags
    
    @staticmethod
    def validate_metadata(metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and sanitize metadata dictionary.
        
        Args:
            metadata: Dictionary of metadata to validate
            
        Returns:
            Sanitized metadata dictionary
            
        Raises:
            ValidationError: If validation fails
        """
        if not isinstance(metadata, dict):
            raise ValidationError("Metadata must be a dictionary")
        
        if len(metadata) > 20:  # Reasonable limit
            raise ValidationError("Too much metadata (max 20 entries)")
        
        sanitized_metadata = {}
        
        for key, value in metadata.items():
            # Validate key
            if not isinstance(key, str) or not key.strip():
                raise ValidationError("Metadata keys must be non-empty strings")
            
            key = key.strip()
            if len(key) > MAX_LENGTHS['metadata_key']:
                raise ValidationError(f"Metadata key too long (max {MAX_LENGTHS['metadata_key']} chars)")
            
            # Sanitize key
            if MetricsValidator._contains_suspicious_content(key):
                raise ValidationError(f"Metadata key contains suspicious content: {key}")
            
            # Convert and sanitize value
            if isinstance(value, str):
                if len(value) > MAX_LENGTHS['string_value']:
                    raise ValidationError(f"Metadata value too long (max {MAX_LENGTHS['string_value']} chars)")
                
                if MetricsValidator._contains_suspicious_content(value):
                    logger.warning(f"Suspicious content in metadata value for key '{key}', sanitizing...")
                    value = MetricsValidator._sanitize_string(value)
            
            elif not isinstance(value, (int, float, bool, type(None))):
                # Convert complex types to string
                value = str(value)
                if len(value) > MAX_LENGTHS['string_value']:
                    value = value[:MAX_LENGTHS['string_value']] + "..."
            
            sanitized_metadata[key] = value
        
        return sanitized_metadata
    
    @staticmethod
    def validate_timestamp(timestamp: Any) -> datetime:
        """
        Validate and parse timestamp.
        
        Args:
            timestamp: Timestamp to validate
            
        Returns:
            Parsed datetime object
            
        Raises:
            ValidationError: If validation fails
        """
        if timestamp is None:
            return datetime.utcnow()
        
        if isinstance(timestamp, datetime):
            # Check for reasonable timestamp range
            now = datetime.utcnow()
            if timestamp < now.replace(year=now.year - 10):
                raise ValidationError("Timestamp too far in the past")
            if timestamp > now.replace(year=now.year + 1):
                raise ValidationError("Timestamp too far in the future")
            return timestamp
        
        if isinstance(timestamp, str):
            try:
                # Handle various ISO formats
                if timestamp.endswith('Z'):
                    timestamp = timestamp[:-1] + '+00:00'
                
                parsed = datetime.fromisoformat(timestamp)
                return MetricsValidator.validate_timestamp(parsed)
                
            except ValueError:
                raise ValidationError(f"Invalid timestamp format: {timestamp}")
        
        raise ValidationError(f"Invalid timestamp type: {type(timestamp)}")
    
    @staticmethod
    def _contains_suspicious_content(text: str) -> bool:
        """Check if text contains suspicious patterns."""
        for pattern in SUSPICIOUS_REGEX:
            if pattern.search(text):
                return True
        return False
    
    @staticmethod
    def _sanitize_string(text: str) -> str:
        """Sanitize string by removing suspicious content."""
        # Remove suspicious patterns
        for pattern in SUSPICIOUS_REGEX:
            text = pattern.sub('', text)
        
        # Remove control characters except newlines and tabs
        text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\t')
        
        # Limit length
        if len(text) > MAX_LENGTHS['string_value']:
            text = text[:MAX_LENGTHS['string_value']] + "..."
        
        return text.strip()