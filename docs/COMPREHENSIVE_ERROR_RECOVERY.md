# AURA Comprehensive Error Recovery System

## Overview

The AURA Comprehensive Error Recovery System provides advanced error recovery capabilities including retry mechanisms with exponential backoff, recovery workflows for common failure scenarios, and automatic error reporting with alerting. This system builds upon the structured error handling foundation to provide intelligent, automated recovery from various types of failures.

## Components

### 1. Retry Mechanisms (`RetryMechanism`)

Implements various retry strategies with configurable parameters for handling transient failures.

**Supported Strategies:**
- **Exponential Backoff**: Delay increases exponentially with each retry
- **Linear Backoff**: Delay increases linearly with each retry  
- **Fixed Delay**: Constant delay between retries
- **Immediate**: No delay between retries
- **Custom**: User-defined delay calculation

**Key Features:**
- Configurable maximum attempts and delays
- Jitter support to avoid thundering herd problems
- Per-attempt timeouts
- Exception filtering (retry on specific exceptions, stop on others)
- Comprehensive logging of retry attempts

### 2. Recovery Workflows (`RecoveryWorkflowManager`)

Manages and executes recovery workflows that define step-by-step recovery procedures for specific error patterns.

**Key Features:**
- Pattern-based error matching
- Priority-based workflow selection
- Multi-step recovery procedures
- Success rate tracking
- Workflow statistics and monitoring

### 3. Automatic Error Reporting (`AutomaticErrorReporter`)

Provides automatic error reporting and alerting based on configurable thresholds.

**Key Features:**
- Threshold-based alerting (error count over time window)
- Multiple alert handlers (email, Slack, logging, etc.)
- Alert cooldowns to prevent spam
- Error history tracking and cleanup

### 4. Comprehensive Recovery System (`ComprehensiveRecoverySystem`)

Main coordinator that integrates all recovery components and provides a unified interface.

## Configuration

### RetryConfig

```python
from core_modules.recovery_system import RetryConfig, RetryStrategy

retry_config = RetryConfig(
    max_attempts=5,                    # Maximum number of retry attempts
    strategy=RetryStrategy.EXPONENTIAL_BACKOFF,  # Retry strategy
    base_delay=1.0,                   # Base delay in seconds
    max_delay=60.0,                   # Maximum delay in seconds
    backoff_multiplier=2.0,           # Multiplier for exponential backoff
    jitter=True,                      # Enable jitter
    jitter_range=0.1,                 # ±10% jitter
    timeout=30.0,                     # Per-attempt timeout
    retry_on_exceptions=[ConnectionError, TimeoutError],  # Retry on these exceptions
    stop_on_exceptions=[ValueError]    # Stop retrying on these exceptions
)
```

### Recovery Workflow

```python
from core_modules.recovery_system import RecoveryWorkflow, RetryConfig
from core_modules.error_handler import ErrorCategory

async def custom_recovery_step(error, recovery_data):
    """Custom recovery step implementation"""
    # Perform recovery action
    success = await attempt_recovery()
    
    # Update recovery data
    recovery_data["custom_step_executed"] = True
    
    return success  # Return True if recovery successful

workflow = RecoveryWorkflow(
    workflow_id="custom_service_recovery",
    name="Custom Service Recovery",
    description="Recovery workflow for custom service failures",
    error_patterns=[
        {"category": ErrorCategory.SERVICE, "exception_types": ["ConnectionError"]},
        {"service_patterns": ["custom_service"], "message_patterns": ["connection"]}
    ],
    recovery_steps=[custom_recovery_step],
    retry_config=RetryConfig(max_attempts=3, base_delay=2.0),
    priority=2,
    enabled=True
)
```

## Usage Patterns

### 1. Retry Decorator

```python
from core_modules.recovery_system import with_retry, RetryConfig, RetryStrategy

@with_retry(RetryConfig(
    max_attempts=3,
    strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
    base_delay=1.0
))
async def unreliable_operation():
    # Operation that might fail
    result = await external_api_call()
    return result

# Usage
try:
    result = await unreliable_operation()
    print(f"Success: {result}")
except Exception as e:
    print(f"Failed after all retries: {e}")
```

### 2. Manual Retry Mechanism

```python
from core_modules.recovery_system import RetryMechanism, RetryConfig

async def manual_retry_example():
    retry_config = RetryConfig(max_attempts=5, base_delay=2.0)
    retry_mechanism = RetryMechanism(retry_config)
    
    async def risky_operation():
        # Your operation here
        return await some_api_call()
    
    try:
        result = await retry_mechanism.execute_with_retry(
            risky_operation,
            operation_name="api_call"
        )
        return result
    except Exception as e:
        print(f"Operation failed after all retries: {e}")
        raise
```

### 3. Service Integration with Retry

```python
from core_modules.service_integration import get_service_integration
from core_modules.recovery_system import RetryConfig, RetryStrategy

integration = get_service_integration("my_service")

@integration.service_endpoint(
    retry_config=RetryConfig(
        max_attempts=3,
        strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
        base_delay=1.0,
        max_delay=30.0
    )
)
async def my_endpoint():
    # Endpoint with automatic retry on failures
    return await process_request()
```

### 4. Custom Recovery Workflow

```python
from core_modules.recovery_system import register_recovery_workflow, RecoveryWorkflow

async def reconnect_database(error, recovery_data):
    """Attempt database reconnection"""
    try:
        await database.reconnect()
        recovery_data["database_reconnected"] = True
        return True
    except Exception:
        return False

async def switch_to_replica(error, recovery_data):
    """Switch to read replica"""
    database.switch_to_replica()
    recovery_data["using_replica"] = True
    return True

# Register workflow
workflow = RecoveryWorkflow(
    workflow_id="database_recovery",
    name="Database Recovery",
    description="Recover from database connection failures",
    error_patterns=[
        {"category": ErrorCategory.SERVICE, "exception_types": ["DatabaseError"]},
        {"service_patterns": ["database"], "message_patterns": ["connection"]}
    ],
    recovery_steps=[reconnect_database, switch_to_replica],
    retry_config=RetryConfig(max_attempts=3, base_delay=2.0),
    priority=3
)

register_recovery_workflow(workflow)
```

### 5. Custom Alert Handlers

```python
from core_modules.recovery_system import add_alert_handler

async def slack_alert_handler(alert_data):
    """Send alert to Slack"""
    message = f"🚨 ALERT: {alert_data['alert_type']}\n"
    message += f"Severity: {alert_data['severity']}\n"
    message += f"Error Count: {alert_data['error_count']}\n"
    message += f"Time Window: {alert_data['time_window_seconds']}s"
    
    await slack_client.send_message(channel="#alerts", text=message)

def email_alert_handler(alert_data):
    """Send alert via email"""
    subject = f"AURA Alert: {alert_data['alert_type']}"
    body = f"Alert Details:\n{json.dumps(alert_data, indent=2)}"
    
    email_client.send_email(
        to="admin@example.com",
        subject=subject,
        body=body
    )

# Register alert handlers
add_alert_handler(slack_alert_handler)
add_alert_handler(email_alert_handler)
```

## Error Pattern Matching

Recovery workflows use pattern matching to determine which errors they can handle:

### Category Matching
```python
{"category": ErrorCategory.SERVICE}  # Match all service errors
{"category": ErrorCategory.NETWORK}  # Match all network errors
```

### Exception Type Matching
```python
{"exception_types": ["ConnectionError", "TimeoutError"]}
```

### Service Pattern Matching
```python
{"service_patterns": ["database", "cache"]}  # Match services containing these terms
```

### Message Pattern Matching
```python
{"message_patterns": ["connection", "timeout"]}  # Match error messages containing these terms
```

### Combined Patterns
```python
{
    "category": ErrorCategory.SERVICE,
    "exception_types": ["ConnectionError"],
    "service_patterns": ["database"],
    "message_patterns": ["connection lost"]
}
```

## Default Recovery Workflows

The system includes several built-in recovery workflows:

### 1. Service Connection Recovery
- **Triggers**: Service connection errors, network errors
- **Steps**: Wait and retry → Check service health → Restart connection → Fallback to cached data
- **Priority**: 2

### 2. Database Recovery
- **Triggers**: Database errors, storage service errors
- **Steps**: Reconnect database → Check health → Clear connection pool → Fallback to read replica
- **Priority**: 3

### 3. Model Loading Recovery
- **Triggers**: Model loading errors, file not found errors
- **Steps**: Clear model cache → Download missing model → Try alternative model → Fallback to basic model
- **Priority**: 1

### 4. Configuration Recovery
- **Triggers**: Configuration errors, validation errors
- **Steps**: Reload configuration → Validate → Reset to defaults → Create minimal config
- **Priority**: 2

## Alert Thresholds

Default alert thresholds are configured based on error severity:

```python
{
    ErrorSeverity.CRITICAL: {"count": 1, "time_window": 60},    # 1 critical error in 1 minute
    ErrorSeverity.HIGH: {"count": 5, "time_window": 300},       # 5 high errors in 5 minutes  
    ErrorSeverity.MEDIUM: {"count": 20, "time_window": 600},    # 20 medium errors in 10 minutes
}
```

## Monitoring and Statistics

### System Statistics
```python
from core_modules.recovery_system import get_recovery_system

recovery_system = get_recovery_system()
stats = recovery_system.get_system_statistics()

print(f"Total workflows: {stats['workflow_statistics']['total_workflows']}")
print(f"Active sessions: {stats['active_recovery_sessions']}")
print(f"Error history: {stats['error_history_count']}")
```

### Workflow Statistics
```python
workflow_stats = stats['workflow_statistics']['workflows']

for workflow_id, workflow_info in workflow_stats.items():
    print(f"Workflow: {workflow_info['name']}")
    print(f"  Success Rate: {workflow_info['success_rate']:.2%}")
    print(f"  Total Sessions: {workflow_info['total_sessions']}")
    print(f"  Successful Sessions: {workflow_info['successful_sessions']}")
```

## Integration with FastAPI

```python
from fastapi import FastAPI
from core_modules.service_integration import create_fastapi_middleware

app = FastAPI()

# Add correlation middleware for request tracking
CorrelationMiddleware, integration = create_fastapi_middleware("my_service")
app.add_middleware(CorrelationMiddleware)

@app.get("/api/data")
@integration.service_endpoint(
    retry_config=RetryConfig(max_attempts=3, base_delay=1.0)
)
async def get_data():
    # Endpoint with automatic retry and error handling
    return await fetch_data()
```

## Best Practices

### 1. Retry Configuration
- Use exponential backoff for most scenarios to avoid overwhelming failing services
- Add jitter to prevent thundering herd problems
- Set reasonable maximum delays to avoid blocking operations too long
- Configure appropriate timeouts for each attempt

### 2. Recovery Workflows
- Design recovery steps from most specific to most general
- Include fallback steps that are likely to succeed (e.g., cached data)
- Keep recovery steps idempotent
- Log recovery attempts for debugging

### 3. Error Patterns
- Use specific patterns to avoid false matches
- Combine multiple pattern types for precise matching
- Test patterns with actual error scenarios
- Document pattern logic for maintenance

### 4. Alert Handling
- Implement multiple alert channels for redundancy
- Use appropriate alert thresholds to avoid noise
- Include relevant context in alert messages
- Implement alert escalation for critical issues

### 5. Monitoring
- Monitor recovery success rates
- Track recovery attempt frequency
- Alert on recovery system failures
- Review and tune recovery workflows based on statistics

## Testing

### Unit Testing
```python
import pytest
from core_modules.recovery_system import RetryMechanism, RetryConfig

@pytest.mark.asyncio
async def test_retry_mechanism():
    attempt_count = 0
    
    async def failing_operation():
        nonlocal attempt_count
        attempt_count += 1
        if attempt_count < 3:
            raise ConnectionError("Connection failed")
        return "success"
    
    retry_config = RetryConfig(max_attempts=5, base_delay=0.1)
    retry_mechanism = RetryMechanism(retry_config)
    
    result = await retry_mechanism.execute_with_retry(failing_operation)
    
    assert result == "success"
    assert attempt_count == 3
```

### Integration Testing
Use the provided test script:
```bash
cd tests
python test_comprehensive_recovery.py
```

### Example Service
Run the example service to see recovery in action:
```bash
cd examples
python service_with_recovery_example.py
```

## Performance Considerations

### 1. Retry Delays
- Balance between quick recovery and avoiding system overload
- Use jitter to distribute retry attempts
- Consider circuit breaker patterns for persistent failures

### 2. Recovery Workflows
- Keep recovery steps lightweight
- Avoid blocking operations in recovery steps
- Use timeouts for recovery operations

### 3. Error History
- Automatic cleanup of old error records
- Configurable history retention periods
- Memory usage monitoring

### 4. Alert Processing
- Asynchronous alert handling to avoid blocking
- Alert cooldowns to prevent spam
- Batch processing for high-volume scenarios

## Troubleshooting

### Common Issues

1. **Retries not working**: Check exception types in retry configuration
2. **Recovery workflows not triggered**: Verify error pattern matching
3. **Alerts not firing**: Check error thresholds and time windows
4. **High memory usage**: Review error history retention settings

### Debug Mode
Enable debug logging for detailed retry and recovery information:
```python
import logging
logging.getLogger("retry_mechanism").setLevel(logging.DEBUG)
logging.getLogger("recovery_workflow_manager").setLevel(logging.DEBUG)
```

### Statistics Monitoring
Regularly check system statistics for anomalies:
```python
stats = get_recovery_system().get_system_statistics()
# Monitor success rates, session counts, error patterns
```

## Future Enhancements

1. **Machine Learning**: Predictive failure detection and recovery suggestions
2. **Circuit Breakers**: Integration with circuit breaker patterns
3. **Distributed Recovery**: Coordination across multiple service instances
4. **Advanced Patterns**: More sophisticated error pattern matching
5. **Recovery Optimization**: Automatic tuning of recovery parameters

## Conclusion

The AURA Comprehensive Error Recovery System provides a robust foundation for handling failures in distributed systems. By combining retry mechanisms, recovery workflows, and automatic alerting, it enables services to automatically recover from common failure scenarios while providing visibility into system health and recovery effectiveness.

The system is designed to be extensible and configurable, allowing teams to customize recovery behavior for their specific use cases while maintaining consistent patterns across all AURA services.