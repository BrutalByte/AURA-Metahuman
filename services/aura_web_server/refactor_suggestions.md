# Web Server Refactoring Suggestions

## 1. Split Large File into Modules

### Current Issues:
- 818+ lines in single file
- Multiple responsibilities mixed together
- Hard to test individual components

### Recommended Structure:
```
services/aura_web_server/
├── main.py                    # Entry point only
├── core/
│   ├── __init__.py
│   ├── lifespan.py           # Application lifespan management
│   ├── websocket_manager.py  # WebSocket connection management
│   └── service_registry.py   # Service registry pattern
├── api/
│   ├── __init__.py
│   ├── proxy.py              # Generic proxy functionality
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── health.py         # Health check routes
│   │   ├── docker.py         # Docker MCP routes
│   │   ├── speech.py         # Speech service routes
│   │   └── containers.py     # Enhanced container routes
│   └── middleware.py         # CORS and other middleware
└── utils/
    ├── __init__.py
    └── message_handlers.py    # WebSocket message handling
```

## 2. Remove Code Duplication

### Duplicate Proxy Routes:
Lines 300-350 define proxy routes in PROXY_ROUTES dict, but then lines 400-450 redefine the same routes as individual functions.

**Fix**: Remove the individual function definitions and rely only on the dynamic registration.

## 3. Improve Error Handling

### Current Issues:
- Generic exception handling loses context
- No structured error responses
- Missing timeout handling for some operations

### Recommendations:
- Create custom exception classes
- Implement structured error response format
- Add circuit breaker pattern for failing services