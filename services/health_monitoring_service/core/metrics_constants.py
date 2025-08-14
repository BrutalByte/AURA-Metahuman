"""
Constants and configuration values for the metrics collection system.

This module centralizes all configuration constants to improve maintainability
and reduce magic numbers throughout the codebase.
"""

from enum import Enum
from typing import Dict, Any

# Performance Constants
class PerformanceConstants:
    """Constants related to performance optimization."""
    
    # Batch processing
    DEFAULT_BATCH_SIZE = 100
    MIN_BATCH_SIZE = 10
    MAX_BATCH_SIZE = 1000
    ADAPTIVE_BATCH_THRESHOLD_SMALL = 10
    ADAPTIVE_BATCH_THRESHOLD_MEDIUM = 100
    
    # Async processing
    YIELD_CONTROL_INTERVAL = 3  # Yield every N batches
    ASYNC_SLEEP_DURATION = 0  # Duration for asyncio.sleep(0)
    
    # Memory management
    MEMORY_CALC_INTERVAL = 100  # Update memory estimate every N entries
    MEMORY_SAMPLE_SIZE = 10
    BYTES_TO_MB = 1024 * 1024
    OBJECT_OVERHEAD_BYTES = 64
    
    # Circuit breaker defaults
    DEFAULT_FAILURE_THRESHOLD = 5
    DEFAULT_RECOVERY_TIMEOUT = 60.0
    DEFAULT_SUCCESS_THRESHOLD = 3
    DEFAULT_TIMEOUT = 30.0


class StorageConstants:
    """Constants related to storage operations."""
    
    # Retention periods
    DEFAULT_HOT_RETENTION_HOURS = 24
    DEFAULT_WARM_RETENTION_DAYS = 30
    DEFAULT_COLD_RETENTION_DAYS = 365
    
    # Storage limits
    DEFAULT_MAX_MEMORY_MB = 100
    DEFAULT_BUFFER_SIZE = 10000
    
    # Flush intervals
    DEFAULT_FLUSH_INTERVAL_SECONDS = 30
    DEFAULT_CLEANUP_INTERVAL_HOURS = 24
    
    # Retry configuration
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_RETRY_DELAY_SECONDS = 1.0
    DEFAULT_MAX_RETRY_DELAY = 60.0


class ValidationConstants:
    """Constants related to input validation."""
    
    # Field length limits
    MAX_SERVICE_NAME_LENGTH = 100
    MAX_METRIC_NAME_LENGTH = 100
    MAX_TAG_KEY_LENGTH = 50
    MAX_TAG_VALUE_LENGTH = 200
    MAX_METADATA_KEY_LENGTH = 50
    MAX_STRING_VALUE_LENGTH = 1000
    
    # Collection limits
    MAX_TAGS_COUNT = 50
    MAX_METADATA_COUNT = 20
    MAX_METRICS_PER_REQUEST = 1000
    
    # Value ranges
    MIN_NUMERIC_VALUE = -1e10
    MAX_NUMERIC_VALUE = 1e10
    
    # Time validation
    MAX_TIMESTAMP_PAST_YEARS = 10
    MAX_TIMESTAMP_FUTURE_YEARS = 1


class SecurityConstants:
    """Constants related to security and sanitization."""
    
    # Suspicious patterns for injection detection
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
    
    # Valid identifier pattern
    VALID_IDENTIFIER_PATTERN = r'^[a-zA-Z0-9_\-\.]+$'
    
    # Sanitization settings
    SANITIZE_REPLACEMENT = '[SANITIZED]'
    TRUNCATE_SUFFIX = '...'


class ErrorConstants:
    """Constants related to error handling."""
    
    # Retry configuration
    DEFAULT_RETRY_ATTEMPTS = 3
    DEFAULT_RETRY_BASE_DELAY = 1.0
    DEFAULT_RETRY_MAX_DELAY = 60.0
    DEFAULT_RETRY_EXPONENTIAL_BASE = 2.0
    
    # Circuit breaker configuration
    STORAGE_CB_FAILURE_THRESHOLD = 5
    STORAGE_CB_RECOVERY_TIMEOUT = 60.0
    STORAGE_CB_SUCCESS_THRESHOLD = 3
    STORAGE_CB_TIMEOUT = 30.0
    
    BUFFER_CB_FAILURE_THRESHOLD = 10
    BUFFER_CB_RECOVERY_TIMEOUT = 30.0
    BUFFER_CB_SUCCESS_THRESHOLD = 2
    BUFFER_CB_TIMEOUT = 10.0
    
    AGGREGATION_CB_FAILURE_THRESHOLD = 3
    AGGREGATION_CB_RECOVERY_TIMEOUT = 45.0
    AGGREGATION_CB_SUCCESS_THRESHOLD = 2
    AGGREGATION_CB_TIMEOUT = 20.0
    
    # Error history
    MAX_ERROR_HISTORY_SIZE = 1000
    ERROR_RATE_CALCULATION_WINDOW_HOURS = 1


class LoggingConstants:
    """Constants related to logging."""
    
    # Log levels
    DEFAULT_LOG_LEVEL = "INFO"
    DEBUG_LOG_LEVEL = "DEBUG"
    ERROR_LOG_LEVEL = "ERROR"
    
    # Log message limits
    MAX_LOG_MESSAGE_LENGTH = 1000
    MAX_CONTEXT_ITEMS = 10
    
    # Log formatting
    LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
    LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - [%(component)s] %(message)s"


class MetricTypeDefaults:
    """Default configurations for different metric types."""
    
    GAUGE_DEFAULTS = {
        'min_value': ValidationConstants.MIN_NUMERIC_VALUE,
        'max_value': ValidationConstants.MAX_NUMERIC_VALUE,
        'allow_negative': True,
    }
    
    COUNTER_DEFAULTS = {
        'min_value': 0,
        'max_value': ValidationConstants.MAX_NUMERIC_VALUE,
        'allow_negative': False,
    }
    
    TIMER_DEFAULTS = {
        'min_value': 0,
        'max_value': 3600,  # 1 hour in seconds
        'allow_negative': False,
        'unit': 'seconds',
    }
    
    HISTOGRAM_DEFAULTS = {
        'min_value': ValidationConstants.MIN_NUMERIC_VALUE,
        'max_value': ValidationConstants.MAX_NUMERIC_VALUE,
        'allow_negative': True,
        'buckets': [0.1, 0.5, 1.0, 2.5, 5.0, 10.0],
    }


class APIConstants:
    """Constants related to API operations."""
    
    # Query limits
    DEFAULT_PAGE_SIZE = 100
    MAX_PAGE_SIZE = 1000
    DEFAULT_QUERY_TIMEOUT = 30
    
    # Cache settings
    DEFAULT_CACHE_TTL_SECONDS = 300
    MAX_CACHE_SIZE = 1000
    
    # Rate limiting
    DEFAULT_RATE_LIMIT_PER_MINUTE = 1000
    BURST_RATE_LIMIT = 100


# Configuration templates for different environments
ENVIRONMENT_CONFIGS = {
    'development': {
        'batch_size': 10,
        'flush_interval': 5,
        'log_level': 'DEBUG',
        'enable_validation': True,
        'enable_sanitization': True,
    },
    'testing': {
        'batch_size': 5,
        'flush_interval': 1,
        'log_level': 'DEBUG',
        'enable_validation': True,
        'enable_sanitization': False,  # For easier testing
    },
    'production': {
        'batch_size': PerformanceConstants.DEFAULT_BATCH_SIZE,
        'flush_interval': StorageConstants.DEFAULT_FLUSH_INTERVAL_SECONDS,
        'log_level': 'INFO',
        'enable_validation': True,
        'enable_sanitization': True,
    }
}


def get_environment_config(environment: str = 'production') -> Dict[str, Any]:
    """
    Get configuration for a specific environment.
    
    Args:
        environment: Environment name (development, testing, production)
        
    Returns:
        Configuration dictionary for the environment
    """
    return ENVIRONMENT_CONFIGS.get(environment, ENVIRONMENT_CONFIGS['production'])


# Export commonly used constants for convenience
__all__ = [
    'PerformanceConstants',
    'StorageConstants', 
    'ValidationConstants',
    'SecurityConstants',
    'ErrorConstants',
    'LoggingConstants',
    'MetricTypeDefaults',
    'APIConstants',
    'ENVIRONMENT_CONFIGS',
    'get_environment_config',
]