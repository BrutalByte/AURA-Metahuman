# AURA Structured Error Handling and Logging System

## Overview

The AURA Structured Error Handling and Logging System provides comprehensive, consistent error handling and logging across all AURA services. It includes structured logging with correlation IDs, centralized error handling with recovery mechanisms, and easy service integration patterns.

## Components

### 1. Structured Logging (`core_modules/structured_logging.py`)

Provides consistent, structured logging with correlation tracking and request tracing.

**Key Features:**
- JSON-structured log output for production environments
- Human-readable format for development
- Automatic correlation ID generation and propagation
- Context variables for request tracking
- Service-specific logger creation

**Basic Usage:**
```python
from core_modules.structured_logging import get_structured_logger, CorrelationContext

# Create a service logger
logger = get_structured_logger("my_service", "my_service_name")

# Log with structured data
logger.info("Processing request", user_id="user123", action="login")

# Use correlation context
with CorrelationContext(user_id="user123", session_id="session456"):
    logger.info("User action", action="data_processing")
```

### 2. Error Handler (`core_modules/error_handler.py`)

Centralized error handling with structured error representation, recovery mechanisms, and statistics tracking.

**Key Features:**
- Structured error representation with context
- Automatic error classification and severity levels
- Recovery handler registration and execution
- Error statistics and history tracking
- Integration with structured logging

**Basic Usage:**
```python
from core_modules.error_handler import handle_error, ErrorSeverity, ErrorCategory

try:
    # Some operation that might fail
    risky_operation()
except Exception as e:
    aura_error = handle_error(
        exception=e,
        severity=ErrorSeverity.HIGH,
        category=ErrorCategory.SERVICE,
        service="my_service",
        auto_recover=True
    )
```

### 3. Service Integration (`core_modules/service_integration.py`)

Simplified integration patterns for AURA services, providing decorators and middleware for automatic correlation tracking and error handling.

**Key Features:**
- Service-specific integration helpers
- Automatic correlation tracking decorators
- FastAPI and gRPC middleware
- Service lifecycle logging
- Endpoint decorators with built-in error handling

**Basic Usage:**
```python
from core_modules.service_integration import get_service_integration

# Create service integration
integration = get_service_integration("my_service")
logger = integration.get_logger()

# Use endpoint decorator
@integration.service_endpoint()
async def my_endpoint(data: str):
    logger.info("Processing data", data_length=len(data))
    return {"result": f"processed_{data}"}
```

## Data Models

### LogContext
Contains context information for structured logging:
- `timestamp`: ISO format timestamp
- `level`: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- `service`: Service name
- `correlation_id`: Unique correlation identifier
- `request_id`: Unique request identifier
- `user_id`: User identifier (if available)
- `session_id`: Session identifier (if available)
- `trace_id`: Distributed tracing identifier
- `span_id`: Span identifier for tracing
- `function`: Function name where log was generated
- `module`: Module name
- `line_number`: Line number in source code
- `thread_id`: Thread identifier
- `process_id`: Process identifier

### ErrorContext
Contains context information for errors:
- `timestamp`: ISO format timestamp
- `severity`: Error severity (LOW, MEDIUM, HIGH, CRITICAL)
- `category`: Error category (SYSTEM, SERVICE, USER_INPUT, NETWORK, CONFIGURATION, PLUGIN, MODEL)
- `service`: Service name where error occurred
- `correlation_id`: Correlation identifier
- `request_id`: Request identifier
- `user_id`: User identifier (if available)
- `session_id`: Session identifier (if available)
- `function`: Function name where error occurred
- `module`: Module name
- `line_number`: Line number in source code
- `additional_data`: Additional context data

### AuraError
Structured error representation:
- `error_id`: Unique error identifier
- `message`: Error message
- `context`: ErrorContext object
- `exception_type`: Type of the original exception
- `stack_trace`: Full stack trace
- `recovery_suggestions`: List of suggested recovery actions
- `auto_recoverable`: Whether automatic recovery should be attempted

## Correlation Tracking

### Correlation Context
The system uses context variables to track correlation information across async operations:

```python
from core_modules.structured_logging import CorrelationContext, CorrelationManager

# Set correlation context
with CorrelationContext(
    correlation_id="corr-123",
    request_id="req-456", 
    user_id="user789",
    session_id="session012"
):
    # All logging and error handling within this context
    # will include the correlation information
    await some_async_operation()

# Get current correlation context
context = CorrelationManager.get_correlation_context()
print(context['correlation_id'])
```

### Automatic Correlation
Use decorators for automatic correlation tracking:

```python
from core_modules.structured_logging import with_correlation

@with_correlation(user_id="user123")
async def my_function():
    # Correlation context is automatically set
    logger.info("Inside function")
```

## Error Recovery

### Recovery Handlers
Register custom recovery handlers for specific error types:

```python
from core_modules.error_handler import get_error_handler, ErrorCategory

async def my_recovery_handler(error):
    """Custom recovery handler"""
    # Attempt recovery
    success = await attempt_recovery()
    return success  # Return True if recovery successful

# Register the handler
error_handler = get_error_handler()
error_handler.register_recovery_handler(
    ErrorCategory.SERVICE,
    "ConnectionError",
    my_recovery_handler
)
```

### Automatic Recovery
Enable automatic recovery when handling errors:

```python
try:
    risky_operation()
except Exception as e:
    handle_error(
        exception=e,
        severity=ErrorSeverity.MEDIUM,
        category=ErrorCategory.SERVICE,
        auto_recover=True  # Enable automatic recovery
    )
```

## Service Integration Patterns

### FastAPI Integration

```python
from fastapi import FastAPI
from core_modules.service_integration import get_service_integration, create_fastapi_middleware

# Create service integration
integration = get_service_integration("my_service")

# Create FastAPI app
app = FastAPI()

# Add correlation middleware
CorrelationMiddleware, _ = create_fastapi_middleware("my_service")
app.add_middleware(CorrelationMiddleware)

# Use endpoint decorator
@app.get("/api/data")
@integration.service_endpoint()
async def get_data():
    integration.logger.info("Getting data")
    return {"data": "example"}
```

### Service Lifecycle

```python
from core_modules.service_integration import get_service_integration

integration = get_service_integration("my_service")

# Log service startup
integration.log_service_start(version="1.0.0", port=8080)

# Log service shutdown
integration.log_service_stop(reason="normal_shutdown")
```

### Request Lifecycle

```python
# Log request start
request_id = integration.log_request_start(user_id="user123", action="data_fetch")

# Process request...

# Log request completion
integration.log_request_end(request_id, success=True, duration_ms=150)
```

## Configuration

### Environment Variables

- `AURA_ENV`: Set to "production" for structured JSON logging, otherwise human-readable format
- `LOG_LEVEL`: Set logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)

### Log File Configuration

Logs are written to the `logs/` directory with service-specific files:
- `logs/aura_errors.log`: Centralized error log
- `logs/{service_name}.log`: Service-specific structured logs

### Structured Log Format

Production logs use JSON format:
```json
{
  "message": "Processing user request",
  "context": {
    "timestamp": "2024-01-15T10:30:00.123456",
    "level": "INFO",
    "service": "my_service",
    "correlation_id": "corr-abc123",
    "request_id": "req-def456",
    "user_id": "user789",
    "function": "process_request",
    "module": "handlers",
    "line_number": 42
  },
  "data": {
    "action": "data_processing",
    "duration_ms": 150
  }
}
```

## Error Handling Patterns

### Decorator Pattern

```python
from core_modules.error_handler import handle_exceptions, ErrorSeverity, ErrorCategory

@handle_exceptions(
    severity=ErrorSeverity.HIGH,
    category=ErrorCategory.SERVICE,
    service="my_service",
    auto_recover=True,
    reraise=True
)
async def risky_function():
    # Function that might raise exceptions
    pass
```

### Context Manager Pattern

```python
from core_modules.structured_logging import CorrelationContext
from core_modules.error_handler import handle_error

with CorrelationContext(user_id="user123"):
    try:
        risky_operation()
    except Exception as e:
        handle_error(
            exception=e,
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.SYSTEM
        )
```

### Service Integration Pattern

```python
from core_modules.service_integration import get_service_integration

integration = get_service_integration("my_service")

@integration.service_endpoint(auto_error_handling=True)
async def my_endpoint():
    # Automatic error handling and correlation tracking
    integration.logger.info("Processing request")
    return {"status": "success"}
```

## Best Practices

### 1. Use Structured Data
Always include relevant structured data in log messages:

```python
# Good
logger.info("User login successful", 
           user_id="user123", 
           login_method="oauth", 
           duration_ms=250)

# Avoid
logger.info("User user123 logged in via oauth in 250ms")
```

### 2. Appropriate Error Severity
Choose appropriate error severity levels:
- `LOW`: Minor issues that don't affect functionality
- `MEDIUM`: Issues that may affect some functionality
- `HIGH`: Significant issues that affect core functionality
- `CRITICAL`: System-wide failures or security issues

### 3. Meaningful Error Categories
Use appropriate error categories:
- `SYSTEM`: System-level errors (OS, hardware)
- `SERVICE`: Service communication errors
- `USER_INPUT`: Invalid user input
- `NETWORK`: Network connectivity issues
- `CONFIGURATION`: Configuration errors
- `PLUGIN`: Plugin or extension errors
- `MODEL`: AI model loading or inference errors

### 4. Correlation Context
Always use correlation context for request processing:

```python
with integration.with_request_context(user_id=user_id, session_id=session_id):
    # All operations within this context will be correlated
    result = await process_user_request()
```

### 5. Recovery Handlers
Implement recovery handlers for common failure scenarios:

```python
async def database_connection_recovery(error):
    """Recover from database connection failures"""
    try:
        await reconnect_database()
        return True
    except Exception:
        return False

error_handler.register_recovery_handler(
    ErrorCategory.SERVICE,
    "DatabaseConnectionError",
    database_connection_recovery
)
```

## Testing

### Unit Testing
Test structured logging and error handling:

```python
import pytest
from core_modules.structured_logging import get_structured_logger, CorrelationContext
from core_modules.error_handler import handle_error, ErrorSeverity, ErrorCategory

def test_structured_logging():
    logger = get_structured_logger("test_service")
    
    with CorrelationContext(user_id="test_user"):
        logger.info("Test message", test_data="value")
        # Verify correlation context is set
        # Verify structured data is logged

def test_error_handling():
    try:
        raise ValueError("Test error")
    except Exception as e:
        aura_error = handle_error(
            exception=e,
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.SYSTEM
        )
        
        assert aura_error.error_id is not None
        assert aura_error.message == "Test error"
        assert aura_error.context.severity == ErrorSeverity.MEDIUM
```

### Integration Testing
Use the provided test script:

```bash
cd tests
python test_structured_error_handling.py
```

## Migration Guide

### Existing Services
To migrate existing services to use structured error handling:

1. **Import service integration:**
   ```python
   from core_modules.service_integration import get_service_integration
   ```

2. **Replace existing logger:**
   ```python
   # Old
   import logging
   logger = logging.getLogger(__name__)
   
   # New
   integration = get_service_integration("my_service")
   logger = integration.get_logger()
   ```

3. **Add correlation middleware (FastAPI):**
   ```python
   from core_modules.service_integration import create_fastapi_middleware
   
   CorrelationMiddleware, _ = create_fastapi_middleware("my_service")
   app.add_middleware(CorrelationMiddleware)
   ```

4. **Update error handling:**
   ```python
   # Old
   try:
       risky_operation()
   except Exception as e:
       logger.error(f"Error: {e}")
   
   # New
   try:
       risky_operation()
   except Exception as e:
       integration.handle_service_error(
           exception=e,
           severity=ErrorSeverity.MEDIUM,
           category=ErrorCategory.SERVICE
       )
   ```

5. **Use endpoint decorators:**
   ```python
   @integration.service_endpoint()
   async def my_endpoint():
       # Automatic correlation and error handling
       pass
   ```

## Monitoring and Observability

### Log Analysis
Structured logs can be easily analyzed with tools like:
- **ELK Stack**: Elasticsearch, Logstash, Kibana
- **Grafana Loki**: Log aggregation and visualization
- **Fluentd**: Log collection and forwarding

### Metrics
The error handler provides built-in metrics:
- Total error count
- Errors by severity level
- Errors by category
- Recovery attempt statistics
- Success rate of recovery attempts

### Alerting
Set up alerts based on:
- High error rates
- Critical errors
- Failed recovery attempts
- Missing correlation IDs (indicating integration issues)

## Troubleshooting

### Common Issues

1. **Missing correlation IDs**: Ensure correlation middleware is properly configured
2. **Logs not structured**: Check `AURA_ENV` environment variable
3. **Recovery handlers not called**: Verify handler registration and error categories
4. **Performance impact**: Use appropriate log levels and consider async logging

### Debug Mode
Enable debug logging for troubleshooting:

```python
import os
os.environ['LOG_LEVEL'] = 'DEBUG'

# Or programmatically
import logging
logging.getLogger().setLevel(logging.DEBUG)
```

## Future Enhancements

1. **Distributed Tracing**: Integration with OpenTelemetry
2. **Metrics Integration**: Prometheus metrics for errors and performance
3. **Advanced Recovery**: Machine learning-based recovery suggestions
4. **Log Sampling**: Intelligent log sampling for high-volume services
5. **Real-time Alerting**: Integration with alerting systems like PagerDuty

## Conclusion

The AURA Structured Error Handling and Logging System provides a comprehensive foundation for reliable, observable, and maintainable services. By following the patterns and best practices outlined in this document, services can achieve consistent error handling, detailed observability, and improved reliability through automatic recovery mechanisms.