# AURA API Documentation

## Overview

AURA (Advanced Unified Responsive Assistant) provides a comprehensive REST API for interacting with all system components. This documentation covers all available endpoints, request/response formats, and usage examples.

## Base URL

```
http://localhost:8000/api/v1
```

## Authentication

AURA supports multiple authentication methods:

- **Session-based**: Use `/auth/login` to get a session token
- **JWT tokens**: Use `/auth/jwt` for stateless authentication  
- **API keys**: Use `X-API-Key` header for service-to-service communication

### Authentication Headers

```http
# Session-based
Cookie: session_id=your_session_token

# JWT token
Authorization: Bearer your_jwt_token

# API key
X-API-Key: your_api_key
```

## API Endpoints

### Authentication & User Management

#### POST /auth/login
Authenticate user and create session.

**Request:**
```json
{
  "username": "user@example.com",
  "password": "secure_password",
  "remember_me": false
}
```

**Response:**
```json
{
  "success": true,
  "session_id": "abc123...",
  "user": {
    "id": "user_123",
    "username": "user@example.com",
    "full_name": "John Doe",
    "roles": ["user"]
  },
  "expires_at": "2024-12-31T23:59:59Z"
}
```

#### POST /auth/logout
Logout user and invalidate session.

**Response:**
```json
{
  "success": true,
  "message": "Logged out successfully"
}
```

#### GET /auth/me
Get current user information.

**Response:**
```json
{
  "id": "user_123",
  "username": "user@example.com",
  "full_name": "John Doe",
  "roles": ["user"],
  "last_login": "2024-01-15T10:30:00Z",
  "is_active": true
}
```

#### POST /auth/users
Create new user (admin only).

**Request:**
```json
{
  "username": "newuser@example.com",
  "email": "newuser@example.com",
  "full_name": "New User",
  "password": "secure_password",
  "roles": ["user"]
}
```

### LLM Service

#### POST /llm/chat
Send chat message to LLM.

**Request:**
```json
{
  "messages": [
    {
      "role": "user",
      "content": "Hello, how are you?"
    }
  ],
  "model": "default",
  "max_tokens": 150,
  "temperature": 0.7,
  "stream": false
}
```

**Response:**
```json
{
  "id": "chat_123",
  "model": "llama-2-7b",
  "choices": [
    {
      "message": {
        "role": "assistant",
        "content": "Hello! I'm doing well, thank you for asking. How can I help you today?"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 12,
    "completion_tokens": 20,
    "total_tokens": 32
  }
}
```

#### GET /llm/models
List available LLM models.

**Response:**
```json
{
  "models": [
    {
      "id": "llama-2-7b",
      "name": "Llama 2 7B",
      "description": "Meta's Llama 2 7B parameter model",
      "context_length": 4096,
      "capabilities": ["chat", "completion"]
    }
  ]
}
```

### Speech Service

#### POST /speech/tts
Convert text to speech.

**Request:**
```json
{
  "text": "Hello, this is a test of the text to speech system.",
  "voice": "default",
  "speed": 1.0,
  "format": "wav"
}
```

**Response:**
```json
{
  "audio_url": "/api/v1/speech/audio/abc123.wav",
  "duration": 3.2,
  "format": "wav",
  "sample_rate": 22050
}
```

#### POST /speech/asr
Convert speech to text.

**Request:** (multipart/form-data)
```
audio: [audio file]
language: "en"
model: "whisper-base"
```

**Response:**
```json
{
  "text": "Hello, this is the transcribed text.",
  "confidence": 0.95,
  "language": "en",
  "duration": 3.2
}
```

### Memory Service

#### POST /memory/store
Store information in semantic memory.

**Request:**
```json
{
  "content": "The user prefers dark mode and uses Python for development.",
  "metadata": {
    "type": "user_preference",
    "user_id": "user_123",
    "timestamp": "2024-01-15T10:30:00Z"
  },
  "tags": ["preference", "ui", "programming"]
}
```

**Response:**
```json
{
  "id": "memory_456",
  "stored_at": "2024-01-15T10:30:00Z",
  "embedding_id": "emb_789"
}
```

#### POST /memory/query
Query semantic memory.

**Request:**
```json
{
  "query": "What are the user's programming preferences?",
  "limit": 5,
  "threshold": 0.7,
  "filters": {
    "type": "user_preference"
  }
}
```

**Response:**
```json
{
  "results": [
    {
      "id": "memory_456",
      "content": "The user prefers dark mode and uses Python for development.",
      "similarity": 0.89,
      "metadata": {
        "type": "user_preference",
        "user_id": "user_123"
      }
    }
  ],
  "total": 1
}
```

### Knowledge Service

#### GET /knowledge/graph/stats
Get knowledge graph statistics.

**Response:**
```json
{
  "nodes": 1250,
  "relationships": 3400,
  "node_types": {
    "Person": 150,
    "Concept": 800,
    "Document": 300
  },
  "last_updated": "2024-01-15T10:30:00Z"
}
```

#### POST /knowledge/query
Query knowledge graph.

**Request:**
```json
{
  "query": "MATCH (n:Person)-[:KNOWS]->(m:Person) RETURN n.name, m.name LIMIT 10",
  "parameters": {},
  "include_metadata": true
}
```

**Response:**
```json
{
  "results": [
    {
      "n.name": "Alice",
      "m.name": "Bob"
    }
  ],
  "metadata": {
    "execution_time": 0.045,
    "result_count": 1
  }
}
```

### Search Service

#### POST /search
Perform web search.

**Request:**
```json
{
  "query": "latest developments in AI",
  "sources": ["web", "academic"],
  "limit": 10,
  "safe_search": true
}
```

**Response:**
```json
{
  "results": [
    {
      "title": "Latest AI Developments in 2024",
      "url": "https://example.com/ai-news",
      "snippet": "Recent breakthroughs in artificial intelligence...",
      "source": "web",
      "relevance": 0.92,
      "published_date": "2024-01-10T00:00:00Z"
    }
  ],
  "total": 1,
  "search_time": 0.234
}
```

### Health & Monitoring

#### GET /health
System health check.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00Z",
  "services": {
    "llm": "healthy",
    "speech": "healthy", 
    "memory": "healthy",
    "knowledge": "healthy",
    "search": "degraded"
  },
  "version": "1.0.0"
}
```

#### GET /metrics
System metrics (Prometheus format).

**Response:**
```
# HELP aura_requests_total Total number of requests
# TYPE aura_requests_total counter
aura_requests_total{service="llm",method="POST"} 1234

# HELP aura_response_time_seconds Response time in seconds
# TYPE aura_response_time_seconds histogram
aura_response_time_seconds_bucket{service="llm",le="0.1"} 100
```

## Error Handling

All API endpoints return consistent error responses:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid request parameters",
    "details": {
      "field": "username",
      "issue": "Username is required"
    }
  },
  "request_id": "req_123456"
}
```

### Common Error Codes

- `AUTHENTICATION_REQUIRED` (401): Authentication needed
- `PERMISSION_DENIED` (403): Insufficient permissions
- `NOT_FOUND` (404): Resource not found
- `VALIDATION_ERROR` (400): Invalid request data
- `RATE_LIMITED` (429): Too many requests
- `INTERNAL_ERROR` (500): Server error
- `SERVICE_UNAVAILABLE` (503): Service temporarily unavailable

## Rate Limiting

API endpoints are rate limited:

- **Authenticated users**: 1000 requests/hour
- **Anonymous users**: 100 requests/hour
- **API keys**: Custom limits per key

Rate limit headers are included in responses:

```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 999
X-RateLimit-Reset: 1642262400
```

## Pagination

List endpoints support pagination:

**Request:**
```
GET /api/v1/memory/entries?page=2&limit=50
```

**Response:**
```json
{
  "data": [...],
  "pagination": {
    "page": 2,
    "limit": 50,
    "total": 1250,
    "pages": 25,
    "has_next": true,
    "has_prev": true
  }
}
```

## WebSocket API

Real-time features use WebSocket connections:

```javascript
const ws = new WebSocket('ws://localhost:8000/ws');

// Send message
ws.send(JSON.stringify({
  type: 'chat',
  data: {
    message: 'Hello AURA'
  }
}));

// Receive response
ws.onmessage = (event) => {
  const response = JSON.parse(event.data);
  console.log(response);
};
```

## SDK Examples

### Python

```python
import aura_client

client = aura_client.Client(
    base_url="http://localhost:8000",
    api_key="your_api_key"
)

# Chat with LLM
response = client.llm.chat([
    {"role": "user", "content": "Hello!"}
])
print(response.choices[0].message.content)

# Store memory
client.memory.store(
    content="User likes Python",
    metadata={"type": "preference"}
)
```

### JavaScript

```javascript
import { AuraClient } from 'aura-js-client';

const client = new AuraClient({
  baseUrl: 'http://localhost:8000',
  apiKey: 'your_api_key'
});

// Chat with LLM
const response = await client.llm.chat([
  { role: 'user', content: 'Hello!' }
]);
console.log(response.choices[0].message.content);
```

### cURL

```bash
# Authenticate
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "user@example.com", "password": "password"}'

# Chat with LLM
curl -X POST http://localhost:8000/api/v1/llm/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your_api_key" \
  -d '{
    "messages": [{"role": "user", "content": "Hello!"}],
    "max_tokens": 150
  }'
```

## OpenAPI Specification

The complete OpenAPI 3.0 specification is available at:
- JSON: `/api/v1/openapi.json`
- YAML: `/api/v1/openapi.yaml`
- Interactive docs: `/docs`

## Support

For API support:
- Documentation: https://docs.aura.ai
- GitHub Issues: https://github.com/aura/aura/issues
- Community: https://discord.gg/aura