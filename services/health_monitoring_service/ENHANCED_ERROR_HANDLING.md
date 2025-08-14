# Enhanced Error Handling and Logging for Metrics Collection System

This document describes the comprehensive error handling and logging enhancements implemented for the AURA Health Monitoring Service metrics collection system.

## Overview

The enhanced error handling system provides:

- **Comprehensive Error Handling**: Structured error handling with detailed context and categorization
- **Retry Logic**: Configurable retry mechanisms with exponential backoff and jitter
- **Circuit Breaker Pattern**: Fault tolerance through circuit breakers that prevent cascade failures
- **Structured Logging**: Detailed logging with component-specific context and severity levels
- **Error Statistics**: Real-time error tracking and rate monitoring
- **Integration**: Seamless integration with existing AURA core error handling

## Key Components

### 1. MetricsErrorHandler

The central error handling component that provides:

```python
from core.metrics_error_handler import MetricsErrorHandler, MetricsErrorType

# Create error handler
error_handler = MetricsErrorHandler("my_service")

# Handle errors with context
await error_handler.handle_error(
    error=exception,
    error_type=MetricsErrorType.COLLECTION_ERROR,
    component="collector",
    operation="collect_metrics",
    context={"service_name": "test_service"},
    severity="high"
)
```

### 2. Retry Logic with Exponential Backoff

Configurable retry mechanisms for transient failures:

```python
from core.metrics_error_handler import RetryConfig

# Configure retry behavior
config = RetryConfig(
    max_attempts=5,
    base_delay=1.0,
    max_delay=60.0,
    exponential_base=2.0,
    jitter=True
)

# Execute with retry
result = await error_handler.retry_with_backoff(
    func=my_function,
    config=config,
    error_type=MetricsErrorType.STORAGE_ERROR,
    component="storage",
    operation="write"
)
```

### 3. Circuit Breaker Pattern

Prevents cascade failures by temporarily disabling failing components:

```python
from core.metrics_error_handler import CircuitBreakerConfig

# Configure circuit breaker
config = CircuitBreakerConfig(
    failure_threshold=5,
    recovery_timeout=60.0,
    success_threshold=3,
    timeout=30.0
)

# Create circuit breaker
cb = error_handler.create_circuit_breaker("storage", config)

# Execute with circuit breaker protection
result = await cb.call(storage_operation)
```

### 4. Error Context Manager

Automatic error handling for code blocks:

```python
async with error_handler.error_context(
    "component_name", 
    "operation_name", 
    MetricsErrorType.VALIDATION_ERROR
):
    # Your code here - errors are automatically handled
    validate_data(data)
```

### 5. Error Handling Decorator

Declarative error handling for functions:

```python
from core.metrics_error_handler import with_error_handling

@with_error_handling(
    MetricsErrorType.NETWORK_ERROR,
    "network",
    "send_request",
    severity="medium",
    retry_config=RetryConfig(max_attempts=3)
)
async def send_network_request():
    # Function implementation
    pass
```

## Error Types

The system categorizes errors into specific types:

- `COLLECTION_ERROR`: Errors during metrics collection
- `STORAGE_ERROR`: Database and storage-related errors
- `BUFFER_ERROR`: Buffer overflow and backpressure errors
- `VALIDATION_ERROR`: Data validation failures
- `QUERY_ERROR`: Query processing errors
- `AGGREGATION_ERROR`: Statistical aggregation errors
- `NETWORK_ERROR`: Network connectivity issues
- `TIMEOUT_ERROR`: Operation timeout errors
- `RESOURCE_ERROR`: Resource exhaustion errors
- `CONFIGURATION_ERROR`: Configuration and setup errors

## Integration with MetricsCollector

The MetricsCollector has been enhanced with comprehensive error handling:

### Circuit Breakers

Three circuit breakers protect critical operations:

- **Storage Circuit Breaker**: Protects storage operations
- **Buffer Circuit Breaker**: Protects buffer operations  
- **Aggregation Circuit Breaker**: Protects aggregation operations

### Retry Logic

Automatic retry for:

- Storage initialization and operations
- Buffer operations during high load
- Validation operations

### Graceful Degradation

The collector continues operating even when components fail:

- Collection continues if aggregation fails
- Errors are logged but don't affect monitored services
- Circuit breakers prevent cascade failures

## Error Statistics and Monitoring

### Real-time Statistics

```python
stats = error_handler.get_error_stats()
# Returns:
# {
#     "total_errors": 42,
#     "errors_by_type": {"collection_error": 15, "storage_error": 27},
#     "errors_by_component": {"collector": 20, "storage": 22},
#     "retry_attempts": 85,
#     "successful_retries": 73,
#     "circuit_breaker_trips": 3,
#     "error_rate_per_minute": 2.5,
#     "circuit_breakers": {...}
# }
```

### Error History

```python
# Get recent errors
recent_errors = error_handler.get_recent_errors(limit=10)

# Get errors for specific component
component_errors = error_handler.get_recent_errors(
    limit=5, 
    component="storage"
)
```

### Circuit Breaker Status

```python
# Get circuit breaker status
status = collector.get_circuit_breaker_status()
# Returns status for all circuit breakers

# Reset circuit breaker manually
collector.reset_circuit_breaker("storage")
```

## Configuration

### Retry Configuration

```python
RetryConfig(
    max_attempts=3,        # Maximum retry attempts
    base_delay=1.0,        # Base delay in seconds
    max_delay=60.0,        # Maximum delay in seconds
    exponential_base=2.0,  # Exponential backoff base
    jitter=True,           # Add random jitter
    backoff_multiplier=1.0 # Backoff multiplier
)
```

### Circuit Breaker Configuration

```python
CircuitBreakerConfig(
    failure_threshold=5,    # Failures before opening
    recovery_timeout=60.0,  # Seconds before retry
    success_threshold=3,    # Successes to close
    timeout=30.0           # Operation timeout
)
```

## Best Practices

### 1. Error Categorization

Always use appropriate error types:

```python
# Good
await error_handler.handle_error(
    error=e,
    error_type=MetricsErrorType.STORAGE_ERROR,  # Specific type
    component="storage",
    operation="write_metrics"
)

# Avoid generic error handling without context
```

### 2. Severity Levels

Use appropriate severity levels:

- `"low"`: Minor issues, informational
- `"medium"`: Warnings, recoverable errors
- `"high"`: Serious errors requiring attention
- `"critical"`: System-threatening errors

### 3. Context Information

Provide rich context for debugging:

```python
await error_handler.handle_error(
    error=e,
    error_type=MetricsErrorType.COLLECTION_ERROR,
    component="collector",
    operation="collect_metrics",
    context={
        "service_name": service_name,
        "metrics_count": len(metrics),
        "batch_size": batch_size
    },
    severity="medium"
)
```

### 4. Circuit Breaker Tuning

Configure circuit breakers based on component characteristics:

```python
# Fast operations - low thresholds
fast_config = CircuitBreakerConfig(
    failure_threshold=3,
    recovery_timeout=30.0
)

# Slow operations - higher thresholds
slow_config = CircuitBreakerConfig(
    failure_threshold=10,
    recovery_timeout=120.0
)
```

### 5. Retry Strategy

Configure retries based on error types:

```python
# Network errors - more retries
network_retry = RetryConfig(
    max_attempts=5,
    base_delay=2.0,
    max_delay=30.0
)

# Validation errors - fewer retries
validation_retry = RetryConfig(
    max_attempts=2,
    base_delay=0.5,
    max_delay=5.0
)
```

## Testing

The error handling system includes comprehensive tests:

- Unit tests for all components
- Integration tests with MetricsCollector
- Circuit breaker behavior tests
- Retry logic tests
- Error statistics tests

Run tests:

```bash
python -m pytest tests/test_metrics_error_handler.py -v
python -m pytest tests/test_metrics_collector_error_handling.py -v
```

## Monitoring and Alerting

### Key Metrics to Monitor

1. **Error Rate**: `error_rate_per_minute`
2. **Circuit Breaker State**: Monitor for open circuits
3. **Retry Success Rate**: `successful_retries / retry_attempts`
4. **Component Error Distribution**: `errors_by_component`

### Alerting Thresholds

- Error rate > 10 errors/minute: Warning
- Error rate > 50 errors/minute: Critical
- Circuit breaker open > 5 minutes: Critical
- Retry success rate < 50%: Warning

## Performance Impact

The error handling system is designed for minimal performance impact:

- Asynchronous operations throughout
- Efficient error statistics calculation
- Minimal memory overhead
- Circuit breakers prevent resource waste

## Integration with Core AURA Error Handler

The metrics error handler integrates seamlessly with the core AURA error handling system:

- Automatic forwarding of errors to core handler
- Consistent error ID generation
- Unified error reporting and recovery

## Examples

See `examples/error_handling_demo.py` for comprehensive examples of all error handling features.

## Requirements Implemented

This enhanced error handling system implements the following requirements:

- **5.2**: Continue operating without affecting monitored services
- **5.4**: Buffer metrics temporarily and retry storage
- **1.4**: Log missing data and attempt to collect basic health status
- **2.4**: Return data with proper error handling
- **Design Requirements**: Graceful degradation, circuit breaker patterns, retry logic

The system provides comprehensive resilience and observability for the metrics collection system while maintaining high performance and reliability.