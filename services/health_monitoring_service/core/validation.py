"""
Comprehensive input validation for metrics data.

This module provides robust validation functions to prevent
security issues and data corruption.
"""

import re
from typing import Any, Dict, Union
from datetime import datetime

from .constants import ValidationConstants


class ValidationError(Exception):
    """Raised when validation fails."""
    pass


class MetricsValidator:
    """Validator for metrics data."""
    
    # Regex patterns for validation
    SERVICE_NAME_PATTERN = re.compile(r'^[a-zA-Z0-9_\-\.]+$')
    METRIC_NAME_PATTERN = re.compile(r'^[a-zA-Z0-9_\-\.]+$')
    TAG_KEY_PATTERN = re.compile(r'^[a-zA-Z0-9_\-\.]+$')
    
    @staticmethod
    def validate_service_name(service_name: str) -> None:
        """Validate service name."""
        if not service_name or not service_name.strip():
            raise ValidationError("Service name cannot be empty")
        
        if len(service_name) > ValidationConstants.MAX_SERVICE_NAME_LENGTH:
            raise ValidationError(f"Service name too long: {len(service_name)} > {ValidationConstants.MAX_SERVICE_NAME_LENGTH}")
        
        if not MetricsValidator.SERVICE_NAME_PATTERN.match(service_name):
            raise ValidationError(f"Invalid service name format: {service_name}")
    
    @staticmethod
    def validate_metric_name(metric_name: str) -> None:
        """Validate metric name."""
        if not metric_name or not metric_name.strip():
            raise ValidationError("Metric name cannot be empty")
        
        if len(metric_name) > ValidationConstants.MAX_METRIC_NAME_LENGTH:
            raise ValidationError(f"Metric name too long: {len(metric_name)} > {ValidationConstants.MAX_METRIC_NAME_LENGTH}")
        
        if not MetricsValidator.METRIC_NAME_PATTERN.match(metric_name):
            raise ValidationError(f"Invalid metric name format: {metric_name}")
    
    @staticmethod
    def validate_metric_value(value: Any) -> None:
        """Validate metric value."""
        if value is None:
            raise ValidationError("Metric value cannot be None")
        
        # Allow numeric values and strings
        if not isinstance(value, (int, float, str)):
            raise ValidationError(f"Invalid metric value type: {type(value)}")
        
        # Check for potential injection attacks in string values
        if isinstance(value, str):
            if len(value) > 1000:  # Reasonable limit for string metrics
                raise ValidationError("String metric value too long")
            
            # Check for suspicious patterns
            suspicious_patterns = ['<script', 'javascript:', 'data:', 'vbscript:']
            value_lower = value.lower()
            for pattern in suspicious_patterns:
                if pattern in value_lower:
                    raise ValidationError(f"Suspicious pattern in metric value: {pattern}")
    
    @staticmethod
    def validate_tags(tags: Dict[str, str]) -> None:
        """Validate tags dictionary."""
        if not isinstance(tags, dict):
            raise ValidationError("Tags must be a dictionary")
        
        if len(tags) > ValidationConstants.MAX_TAGS_COUNT:
            raise ValidationError(f"Too many tags: {len(tags)} > {ValidationConstants.MAX_TAGS_COUNT}")
        
        for key, value in tags.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise ValidationError("Tag keys and values must be strings")
            
            if len(key) > ValidationConstants.MAX_TAG_KEY_LENGTH:
                raise ValidationError(f"Tag key too long: {len(key)} > {ValidationConstants.MAX_TAG_KEY_LENGTH}")
            
            if len(value) > ValidationConstants.MAX_TAG_VALUE_LENGTH:
                raise ValidationError(f"Tag value too long: {len(value)} > {ValidationConstants.MAX_TAG_VALUE_LENGTH}")
            
            if not MetricsValidator.TAG_KEY_PATTERN.match(key):
                raise ValidationError(f"Invalid tag key format: {key}")
    
    @staticmethod
    def validate_metadata(metadata: Dict[str, Any]) -> None:
        """Validate metadata dictionary."""
        if not isinstance(metadata, dict):
            raise ValidationError("Metadata must be a dictionary")
        
        # Estimate metadata size
        metadata_size = len(str(metadata).encode('utf-8'))
        if metadata_size > ValidationConstants.MAX_METADATA_SIZE_BYTES:
            raise ValidationError(f"Metadata too large: {metadata_size} > {ValidationConstants.MAX_METADATA_SIZE_BYTES}")
    
    @staticmethod
    def validate_timestamp(timestamp: datetime) -> None:
        """Validate timestamp."""
        if not isinstance(timestamp, datetime):
            raise ValidationError("Timestamp must be a datetime object")
        
        # Check for reasonable timestamp range (not too far in past/future)
        now = datetime.utcnow()
        max_age = 86400 * 365  # 1 year in seconds
        max_future = 86400  # 1 day in seconds
        
        age = (now - timestamp).total_seconds()
        if age > max_age:
            raise ValidationError(f"Timestamp too old: {timestamp}")
        
        if age < -max_future:
            raise ValidationError(f"Timestamp too far in future: {timestamp}")


def sanitize_string(value: str, max_length: int = 1000) -> str:
    """Sanitize string value for safe storage."""
    if not isinstance(value, str):
        return str(value)
    
    # Remove control characters
    sanitized = ''.join(char for char in value if ord(char) >= 32 or char in '\t\n\r')
    
    # Truncate if too long
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length]
    
    return sanitized