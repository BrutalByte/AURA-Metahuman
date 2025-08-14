# AURA Graceful Degradation System

## Overview

The AURA Web Server now includes comprehensive graceful degradation capabilities that allow the system to continue operating with reduced functionality when backend services become unavailable. This implementation includes response caching, circuit breakers, fallback endpoints, and intelligent feature management.

## Components

### 1. Graceful Degradation Manager Integration

The web server integrates with the core graceful degradation system (`core_modules/graceful_degradation.py`) to:

- Monitor feature availability based on service health
- Provide user-friendly notifications about system limitations
- Automatically adjust system capabilities based on service status
- Broadcast degradation status to connected WebSocket clients

### 2. Response Cache System

**File**: `services/aura_web_server/main.py` (ResponseCache class)

- **Purpose**: Cache successful responses for fallback when services are unavailable
- **Features**:
  - In-memory LRU cache with configurable size limits
  - Automatic cache key generation based on request method, path, and parameters
  - TTL-based cache management
  - Automatic eviction of oldest entries when cache is full

**Usage**:
```python
# Automatic caching of successful GET responses
cached_response = response_cache.get("GET", "/api/models", {"param": "value"})
response_cache.set("GET", "/api/models", response_data, {"param": "value"})
```

### 3. Circuit Breaker Integration

**File**: `services/aura_web_server/circuit_breaker.py`

- **Purpose**: Prevent cascading failures by temporarily stopping requests to failing services
- **States**: CLOSED (normal), OPEN (failing), HALF_OPEN (testing recovery)
- **Configuration**: Per-service failure thresholds and recovery timeouts

**Service Configuration**:
```python
service_circuit_breakers = {
    "llm_service": CircuitBreaker(failure_threshold=3, recovery_timeout=30.0),
    "speech_service": CircuitBreaker(failure_threshold=5, recovery_timeout=60.0),
    # ... other services
}
```

### 4. Fallback Response System

**File**: `services/aura_web_server/fallback_responses.py`

- **Purpose**: Provide intelligent fallback responses when services are unavailable
- **Features**:
  - Static responses for common endpoints (models, voices, containers)
  - Dynamic chat responses based on message content and degraded features
  - Context-aware responses that inform users about current limitations

**Response Types**:
- **Static Responses**: Pre-defined responses for endpoints like `/api/models`
- **Dynamic Chat**: Intelligent responses based on user message patterns
- **Service-Specific**: Tailored fallbacks for memory, knowledge, search, etc.

### 5. Enhanced Proxy System

The `proxy_request` function now includes:

- **Circuit Breaker Integration**: Automatic circuit breaker checks before making requests
- **Intelligent Caching**: Automatic caching of successful responses and fallback to cache on failures
- **Graceful Error Handling**: Multiple fallback strategies for different error types
- **Service Identification**: Circuit breakers are service-specific for better isolation

## API Endpoints

### Status and Monitoring

#### `GET /api/status/comprehensive`
Returns complete system status including:
- Service health information
- Graceful degradation status
- Circuit breaker states
- Cache statistics

#### `GET /api/status/capabilities`
Returns current system capability information:
- System capability level (full/reduced/minimal/offline)
- Feature availability status
- User notifications about limitations

#### `GET /api/status/capabilities/report`
Returns detailed capability report with:
- Feature dependencies
- Service requirements
- Degradation reasons

#### `GET /api/status/feature/{feature_name}`
Returns status of a specific feature

### Circuit Breaker Management

#### `GET /api/circuit-breaker/status`
Returns status of all circuit breakers

#### `POST /api/circuit-breaker/{service_name}/reset`
Manually reset a circuit breaker for a specific service

### Fallback Endpoints

#### `GET /api/models/fallback`
Fallback model information when LLM service is unavailable

#### `POST /api/chat/fallback`
Fallback chat responses with context-aware messaging

#### `GET /api/memory/fallback`
Fallback for memory search queries

#### `GET /api/knowledge/fallback`
Fallback for knowledge graph queries

#### `GET /api/search/fallback`
Fallback for web search queries

#### `GET /api/speech/voices/fallback`
Fallback voice information

#### `GET /api/docker/containers/fallback`
Fallback container information

### Enhanced Endpoints

#### `POST /api/chat/enhanced`
Enhanced chat endpoint with degradation awareness:
- Checks feature availability before processing
- Modifies requests when memory is unavailable
- Provides fallback responses when chat is offline
- Adds degradation headers to responses

## Features and Capabilities

The system manages the following features:

1. **basic_chat**: Core chat functionality (requires LLM service)
2. **contextual_chat**: Chat with memory context (requires LLM + Memory services)
3. **voice_input**: Speech recognition (requires Speech service)
4. **voice_output**: Text-to-speech (requires Speech service)
5. **memory_search**: Semantic memory search (requires Memory service)
6. **knowledge_queries**: Knowledge graph queries (requires Knowledge service)
7. **web_search**: Web search capabilities (requires Search service)
8. **avatar_display**: Avatar visualization (requires Avatar service)

## Response Headers

The system adds special headers to indicate degradation status:

- `X-AURA-Cached: true` - Response served from cache
- `X-AURA-Reason: <reason>` - Reason for cached response (service-timeout, service-unavailable, etc.)
- `X-AURA-Degraded: <feature>` - Indicates which feature is degraded

## WebSocket Integration

The system broadcasts degradation status changes to connected WebSocket clients:

```json
{
  "type": "system_degradation",
  "payload": {
    "system_level": "reduced",
    "degraded_features": ["memory_search", "voice_output"],
    "user_notifications": ["Memory search is temporarily unavailable."]
  }
}
```

## Configuration

### Environment Variables

- `LOG_LEVEL`: Logging level (default: INFO)
- Service addresses for all backend services

### Cache Configuration

```python
response_cache = ResponseCache(max_size=1000)  # Configurable cache size
```

### Circuit Breaker Configuration

Each service has configurable:
- `failure_threshold`: Number of failures before opening circuit
- `recovery_timeout`: Time to wait before attempting recovery

## Testing

Use the provided test script to validate the graceful degradation system:

```bash
cd services/aura_web_server
python test_graceful_degradation.py
```

The test script validates:
- System status endpoints
- Capability reporting
- Fallback endpoint functionality
- Circuit breaker status
- Enhanced chat behavior
- Service health integration

## Implementation Details

### Startup Integration

The graceful degradation system is initialized during the FastAPI lifespan:

1. Initialize degradation manager
2. Set up degradation callbacks for WebSocket broadcasting
3. Configure circuit breakers for all services
4. Initialize response cache

### Error Handling Strategy

1. **Circuit Breaker Check**: Before making requests
2. **Service Request**: Attempt actual service call
3. **Cache Fallback**: On timeout or connection errors
4. **Static Fallback**: For specific endpoints when cache is empty
5. **Error Response**: As last resort with appropriate status codes

### Cache Strategy

- **Cache on Success**: All successful GET responses are cached
- **Cache Key**: Generated from method + path + parameters
- **Eviction**: LRU-based eviction when cache is full
- **Fallback Priority**: Cache > Static fallback > Error

## Benefits

1. **Improved Reliability**: System continues operating even when services fail
2. **Better User Experience**: Informative messages instead of generic errors
3. **Reduced Cascading Failures**: Circuit breakers prevent overloading failing services
4. **Intelligent Responses**: Context-aware fallback responses
5. **Monitoring Integration**: Comprehensive status reporting for operations
6. **Automatic Recovery**: Circuit breakers automatically test service recovery

## Future Enhancements

1. **Persistent Cache**: Store cache data to disk for persistence across restarts
2. **Advanced Fallback Logic**: More sophisticated response generation
3. **Predictive Degradation**: Proactive degradation based on performance metrics
4. **User Preferences**: Allow users to configure degradation behavior
5. **Metrics Integration**: Enhanced metrics collection for degradation events