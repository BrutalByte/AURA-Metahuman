# AURA API Reference

## Overview

AURA provides a comprehensive REST API for interacting with all system components. This document covers all available endpoints, request/response formats, authentication, and usage examples.

The API is designed to work seamlessly with modern frontend technologies including React 18+, TypeScript, and AI-powered code generation tools like v0, Cursor, and Bolt.new. All endpoints support the test-driven, incremental development approach outlined in the [AI Frontend Development Guide](AI_FRONTEND_DEVELOPMENT.md).

## Table of Contents

- [Authentication](#authentication)
- [Base URLs and Versioning](#base-urls-and-versioning)
- [Common Response Formats](#common-response-formats)
- [Error Handling](#error-handling)
- [Rate Limiting](#rate-limiting)
- [API Endpoints](#api-endpoints)
- [WebSocket API](#websocket-api)
- [SDK Examples](#sdk-examples)

## Authentication

AURA supports multiple authentication methods:

### 1. API Key Authentication

Include the API key in the request header:

```http
Authorization: Bearer your-api-key-here
```

### 2. JWT Token Authentication

For session-based authentication:

```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### 3. No Authentication (Local Mode)

When running locally, authentication can be disabled in configuration.

## Base URLs and Versioning

- **Base URL**: `http://localhost:8090/api`
- **Current Version**: `v1`
- **Full Base URL**: `http://localhost:8090/api/v1`
- **Health Monitoring**: `http://localhost:8097/api/v1`

All API endpoints are versioned. The current version is `v1`.

## Common Response Formats

### Success Response

```json
{
  "success": true,
  "data": {
    // Response data here
  },
  "timestamp": "2024-01-20T14:30:00Z",
  "version": "v1"
}
```

### Error Response

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid request parameters",
    "details": "The 'prompt' field is required",
    "timestamp": "2024-01-20T14:30:00Z"
  }
}
```

## Error Handling

### HTTP Status Codes

- `200 OK`: Request successful
- `201 Created`: Resource created successfully
- `400 Bad Request`: Invalid request parameters
- `401 Unauthorized`: Authentication required
- `403 Forbidden`: Insufficient permissions
- `404 Not Found`: Resource not found
- `429 Too Many Requests`: Rate limit exceeded
- `500 Internal Server Error`: Server error
- `503 Service Unavailable`: Service temporarily unavailable

### Error Codes

- `VALIDATION_ERROR`: Request validation failed
- `AUTHENTICATION_ERROR`: Authentication failed
- `AUTHORIZATION_ERROR`: Insufficient permissions
- `RESOURCE_NOT_FOUND`: Requested resource not found
- `RATE_LIMIT_EXCEEDED`: Too many requests
- `SERVICE_UNAVAILABLE`: Service temporarily unavailable
- `INTERNAL_ERROR`: Internal server error

## Rate Limiting

API requests are rate-limited to prevent abuse:

- **Default Limit**: 100 requests per minute per IP
- **Authenticated Users**: 1000 requests per minute
- **WebSocket Connections**: 10 concurrent connections per IP

Rate limit headers are included in responses:

```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1642694400
```

## API Endpoints

### Health and Status

#### GET /health

Get system health status.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-20T14:30:00Z",
  "version": "1.0.0",
  "services": {
    "llm": "healthy",
    "speech": "healthy",
    "memory": "healthy",
    "knowledge": "healthy",
    "search": "healthy"
  },
  "uptime": 3600,
  "system": {
    "cpu_usage": 45.2,
    "memory_usage": 67.8,
    "disk_usage": 23.1
  }
}
```

#### GET /status

Get detailed system status.

**Response:**
```json
{
  "system": {
    "version": "1.0.0",
    "environment": "production",
    "uptime": 3600,
    "started_at": "2024-01-20T10:30:00Z"
  },
  "services": [
    {
      "name": "llm-service",
      "status": "healthy",
      "url": "http://llm-service:8080",
      "response_time": 120,
      "last_check": "2024-01-20T14:29:00Z"
    }
  ],
  "resources": {
    "cpu_cores": 8,
    "memory_total": "32GB",
    "memory_available": "16GB",
    "disk_total": "1TB",
    "disk_available": "800GB"
  }
}
```

### LLM Service

#### POST /llm/generate

Generate text using the language model.

**Request:**
```json
{
  "prompt": "What is artificial intelligence?",
  "max_tokens": 150,
  "temperature": 0.7,
  "top_p": 0.9,
  "stop": ["\n\n"],
  "stream": false
}
```

**Response:**
```json
{
  "text": "Artificial intelligence (AI) is a branch of computer science...",
  "tokens_used": 142,
  "finish_reason": "stop",
  "model": "microsoft/DialoGPT-medium",
  "generation_time": 1.23
}
```

#### POST /llm/chat

Chat with the language model.

**Request:**
```json
{
  "messages": [
    {
      "role": "user",
      "content": "Hello, how are you?"
    }
  ],
  "max_tokens": 150,
  "temperature": 0.7,
  "stream": false
}
```

**Response:**
```json
{
  "message": {
    "role": "assistant",
    "content": "Hello! I'm doing well, thank you for asking. How can I help you today?"
  },
  "tokens_used": 23,
  "finish_reason": "stop",
  "model": "microsoft/DialoGPT-medium"
}
```

#### GET /llm/models

List available language models.

**Response:**
```json
{
  "models": [
    {
      "id": "microsoft/DialoGPT-medium",
      "name": "DialoGPT Medium",
      "description": "Conversational AI model",
      "size": "345M",
      "loaded": true
    },
    {
      "id": "microsoft/DialoGPT-large",
      "name": "DialoGPT Large", 
      "description": "Large conversational AI model",
      "size": "762M",
      "loaded": false
    }
  ]
}
```

#### POST /llm/models/{model_id}/load

Load a specific model.

**Response:**
```json
{
  "model_id": "microsoft/DialoGPT-large",
  "status": "loading",
  "estimated_time": 30
}
```

### Speech Service

#### POST /speech/transcribe

Transcribe audio to text.

**Request:**
```http
POST /api/v1/speech/transcribe
Content-Type: multipart/form-data

audio: [audio file]
language: en
model: base
```

**Response:**
```json
{
  "text": "Hello, this is a test transcription.",
  "language": "en",
  "confidence": 0.95,
  "duration": 3.2,
  "segments": [
    {
      "start": 0.0,
      "end": 3.2,
      "text": "Hello, this is a test transcription."
    }
  ]
}
```

#### POST /speech/synthesize

Convert text to speech.

**Request:**
```json
{
  "text": "Hello, this is a test.",
  "voice": "default",
  "speed": 1.0,
  "pitch": 1.0,
  "format": "wav"
}
```

**Response:**
```http
Content-Type: audio/wav
Content-Length: 12345

[Binary audio data]
```

#### GET /speech/voices

List available voices.

**Response:**
```json
{
  "voices": [
    {
      "id": "default",
      "name": "Default Voice",
      "language": "en",
      "gender": "neutral",
      "sample_rate": 22050
    },
    {
      "id": "custom_voice_1",
      "name": "Custom Voice 1",
      "language": "en",
      "gender": "female",
      "sample_rate": 22050
    }
  ]
}
```

#### POST /speech/clone

Clone a voice from audio samples.

**Request:**
```http
POST /api/v1/speech/clone
Content-Type: multipart/form-data

name: "My Custom Voice"
audio_samples: [audio files]
```

**Response:**
```json
{
  "voice_id": "custom_voice_123",
  "name": "My Custom Voice",
  "status": "training",
  "estimated_time": 300
}
```

### Memory Service

#### POST /memory/store

Store information in memory.

**Request:**
```json
{
  "text": "The capital of France is Paris.",
  "metadata": {
    "source": "user_input",
    "timestamp": "2024-01-20T14:30:00Z",
    "category": "geography"
  },
  "embedding_model": "sentence-transformers/all-MiniLM-L6-v2"
}
```

**Response:**
```json
{
  "memory_id": "mem_123456",
  "stored": true,
  "embedding_dimension": 384
}
```

#### POST /memory/search

Search memory using semantic similarity.

**Request:**
```json
{
  "query": "What is the capital of France?",
  "limit": 5,
  "threshold": 0.7,
  "filters": {
    "category": "geography"
  }
}
```

**Response:**
```json
{
  "results": [
    {
      "memory_id": "mem_123456",
      "text": "The capital of France is Paris.",
      "score": 0.95,
      "metadata": {
        "source": "user_input",
        "timestamp": "2024-01-20T14:30:00Z",
        "category": "geography"
      }
    }
  ],
  "total_results": 1
}
```

#### GET /memory/stats

Get memory statistics.

**Response:**
```json
{
  "total_memories": 1500,
  "total_size": "45MB",
  "categories": {
    "geography": 150,
    "history": 200,
    "science": 300,
    "other": 850
  },
  "embedding_models": {
    "sentence-transformers/all-MiniLM-L6-v2": 1200,
    "sentence-transformers/all-mpnet-base-v2": 300
  }
}
```

### Knowledge Service

#### POST /knowledge/query

Query the knowledge graph.

**Request:**
```json
{
  "query": "MATCH (p:Person)-[:WORKS_FOR]->(c:Company) RETURN p.name, c.name LIMIT 10",
  "parameters": {}
}
```

**Response:**
```json
{
  "results": [
    {
      "p.name": "John Doe",
      "c.name": "ACME Corp"
    },
    {
      "p.name": "Jane Smith", 
      "c.name": "Tech Inc"
    }
  ],
  "execution_time": 0.05
}
```

#### POST /knowledge/entities

Extract entities from text.

**Request:**
```json
{
  "text": "John Doe works for ACME Corp in New York.",
  "extract_relationships": true
}
```

**Response:**
```json
{
  "entities": [
    {
      "text": "John Doe",
      "label": "PERSON",
      "start": 0,
      "end": 8
    },
    {
      "text": "ACME Corp",
      "label": "ORG",
      "start": 19,
      "end": 28
    },
    {
      "text": "New York",
      "label": "GPE",
      "start": 32,
      "end": 40
    }
  ],
  "relationships": [
    {
      "subject": "John Doe",
      "predicate": "WORKS_FOR",
      "object": "ACME Corp"
    }
  ]
}
```

#### POST /knowledge/facts

Add facts to the knowledge graph.

**Request:**
```json
{
  "facts": [
    {
      "subject": "Paris",
      "predicate": "IS_CAPITAL_OF",
      "object": "France"
    }
  ]
}
```

**Response:**
```json
{
  "added": 1,
  "skipped": 0,
  "errors": []
}
```

### Search Service

#### POST /search/web

Search the web for information.

**Request:**
```json
{
  "query": "latest developments in artificial intelligence",
  "limit": 10,
  "safe_search": true,
  "time_range": "week"
}
```

**Response:**
```json
{
  "results": [
    {
      "title": "Latest AI Developments in 2024",
      "url": "https://example.com/ai-developments",
      "snippet": "Recent breakthroughs in artificial intelligence...",
      "published": "2024-01-19T10:00:00Z",
      "source": "Tech News"
    }
  ],
  "total_results": 1500,
  "search_time": 0.45
}
```

#### POST /search/extract

Extract information from a URL.

**Request:**
```json
{
  "url": "https://example.com/article",
  "extract_text": true,
  "extract_metadata": true
}
```

**Response:**
```json
{
  "title": "Article Title",
  "text": "Full article text content...",
  "metadata": {
    "author": "John Author",
    "published": "2024-01-20T10:00:00Z",
    "tags": ["ai", "technology"]
  },
  "word_count": 1500,
  "reading_time": 6
}
```

### Avatar Service

#### GET /avatar/status

Get avatar service status.

**Response:**
```json
{
  "status": "ready",
  "current_avatar": "default",
  "available_avatars": ["default", "professional", "casual"],
  "features": {
    "lip_sync": true,
    "emotion_display": true,
    "gesture_support": false
  }
}
```

#### POST /avatar/speak

Make avatar speak with lip sync.

**Request:**
```json
{
  "text": "Hello, how can I help you today?",
  "avatar": "default",
  "emotion": "friendly",
  "voice_settings": {
    "speed": 1.0,
    "pitch": 1.0
  }
}
```

**Response:**
```json
{
  "animation_id": "anim_123456",
  "duration": 3.2,
  "lip_sync_data": [
    {"time": 0.0, "viseme": "sil"},
    {"time": 0.1, "viseme": "PP"},
    {"time": 0.2, "viseme": "AA"}
  ]
}
```

### Dependency Management Service

The dependency management service provides advanced features for visualizing, configuring, predicting, and optimizing service dependencies. **Status**: 85% complete - core visualization, prediction, and simulation features are operational.

#### GET /dependencies/graph

Get the complete dependency graph data for visualization.

**Response:**
```json
{
  "nodes": [
    {
      "id": "llm-service",
      "label": "LLM Service",
      "type": "core",
      "criticality": 0.9,
      "status": "healthy",
      "metadata": {
        "cpu_usage": 45.2,
        "memory_usage": 67.8
      }
    }
  ],
  "edges": [
    {
      "source": "web-server",
      "target": "llm-service",
      "dependency_type": "hard",
      "criticality": 0.8,
      "metadata": {
        "observed_frequency": 0.75,
        "avg_response_time": 120.5
      }
    }
  ]
}
```

#### GET /dependencies/graph/mermaid

Get dependency graph as a Mermaid diagram.

**Response:**
```json
{
  "mermaid": "graph TD\n    A[Web Server] -->|hard| B[LLM Service]\n    B -->|soft| C[Memory Service]"
}
```

#### GET /dependencies/graph/d3

Get dependency graph as D3.js compatible JSON.

**Response:**
```json
{
  "nodes": [
    {
      "id": "llm-service",
      "group": 1,
      "size": 20,
      "color": "#4CAF50"
    }
  ],
  "links": [
    {
      "source": "web-server",
      "target": "llm-service",
      "value": 0.8,
      "type": "hard"
    }
  ]
}
```

#### GET /dependencies/service/{service_name}

Get dependencies for a specific service.

**Response:**
```json
{
  "service": "llm-service",
  "dependencies": ["memory-service", "knowledge-service"],
  "dependents": ["web-server", "speech-service"],
  "dependency_status": {
    "memory-service": "healthy",
    "knowledge-service": "degraded"
  }
}
```

#### PUT /dependencies/relation

Update a dependency relationship.

**Request:**
```json
{
  "dependent": "web-server",
  "dependency": "llm-service",
  "dependency_type": "hard",
  "criticality": 0.8,
  "fallback_strategy": "circuit_breaker",
  "timeout_seconds": 30.0
}
```

**Response:**
```json
{
  "message": "Dependency relation updated successfully",
  "dependent": "web-server",
  "dependency": "llm-service"
}
```

#### POST /dependencies/relation

Add a new dependency relationship.

**Request:**
```json
{
  "dependent": "new-service",
  "dependency": "llm-service",
  "dependency_type": "soft",
  "criticality": 0.6,
  "fallback_strategy": "graceful_degradation",
  "timeout_seconds": 15.0
}
```

**Response:**
```json
{
  "message": "Dependency relation added successfully",
  "dependent": "new-service",
  "dependency": "llm-service"
}
```

#### DELETE /dependencies/relation/{dependent}/{dependency}

Remove a dependency relationship.

**Response:**
```json
{
  "message": "Dependency relation removed successfully",
  "dependent": "old-service",
  "dependency": "llm-service"
}
```

#### GET /dependencies/predictions

Get current failure predictions.

**Response:**
```json
{
  "predictions": [
    {
      "service_name": "memory-service",
      "probability": 0.75,
      "confidence": 0.85,
      "time_frame": "next_hour",
      "potential_impact": "medium",
      "affected_services": ["llm-service", "knowledge-service"],
      "evidence": {
        "cpu_trend": "increasing",
        "memory_usage": 0.89,
        "error_rate": 0.05
      },
      "recommended_actions": [
        "Scale up memory allocation",
        "Enable circuit breaker"
      ]
    }
  ],
  "count": 1
}
```

#### POST /dependencies/simulate

Run a failure simulation.

**Request:**
```json
{
  "failed_services": ["memory-service"],
  "scenario_name": "memory_failure_test"
}
```

**Response:**
```json
{
  "scenario_name": "memory_failure_test",
  "failed_services": ["memory-service"],
  "affected_services": {
    "llm-service": "degraded",
    "knowledge-service": "failed",
    "web-server": "degraded"
  },
  "recovery_time_estimate": 180.0,
  "impact_level": "high",
  "simulation_time": "2024-01-20T14:30:00Z"
}
```

#### GET /dependencies/suggestions

Get dependency model improvement suggestions.

**Query Parameters:**
- `status` (optional): Filter by status (pending, approved, rejected)

**Response:**
```json
{
  "suggestions": [
    {
      "suggestion_id": "suggestion-123",
      "dependent": "web-server",
      "dependency": "cache-service",
      "current_type": "soft",
      "suggested_type": "hard",
      "current_criticality": 0.5,
      "suggested_criticality": 0.8,
      "confidence": 0.85,
      "evidence": {
        "interaction_count": 150,
        "interaction_frequency": 0.75,
        "success_rate": 0.95,
        "failure_count": 2
      },
      "action": "modify",
      "status": "pending"
    }
  ],
  "count": 1
}
```

#### POST /dependencies/suggestions/{suggestion_id}/approve

Approve and apply a dependency suggestion.

**Response:**
```json
{
  "message": "Suggestion suggestion-123 approved and applied successfully"
}
```

#### POST /dependencies/suggestions/{suggestion_id}/reject

Reject a dependency suggestion.

**Response:**
```json
{
  "message": "Suggestion suggestion-123 rejected successfully"
}
```

### Security and Authentication Service

The security service provides comprehensive authentication, authorization, and security middleware capabilities.

#### POST /auth/login

Authenticate user with username and password.

**Request:**
```json
{
  "username": "admin",
  "password": "secure_password",
  "remember_me": false
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "session_id": "sess_abc123",
    "user": {
      "id": "user_123",
      "username": "admin",
      "email": "admin@example.com",
      "roles": ["admin"],
      "permissions": ["system:admin", "user:management"]
    },
    "expires_at": "2024-01-21T14:30:00Z"
  }
}
```

#### POST /auth/logout

Logout user and invalidate session.

**Request:**
```json
{
  "session_id": "sess_abc123"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Successfully logged out"
}
```

#### POST /auth/token

Generate JWT token for authenticated user.

**Request:**
```json
{
  "session_id": "sess_abc123"
}
```

**Response:**
```json
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "expires_at": "2024-01-20T15:30:00Z",
  "token_type": "Bearer"
}
```

#### POST /auth/api-keys

Create new API key for authenticated user.

**Request:**
```json
{
  "name": "My API Key",
  "permissions": ["api:read", "api:write"],
  "expires_at": "2024-12-31T23:59:59Z",
  "rate_limit": 1000
}
```

**Response:**
```json
{
  "key_id": "key_abc123",
  "api_key": "aura_live_abc123def456...",
  "name": "My API Key",
  "permissions": ["api:read", "api:write"],
  "expires_at": "2024-12-31T23:59:59Z",
  "rate_limit": 1000
}
```

#### GET /auth/profile

Get current user profile information.

**Response:**
```json
{
  "user": {
    "id": "user_123",
    "username": "admin",
    "email": "admin@example.com",
    "full_name": "System Administrator",
    "roles": ["admin"],
    "permissions": ["system:admin", "user:management"],
    "created_at": "2024-01-01T00:00:00Z",
    "last_login": "2024-01-20T14:30:00Z"
  }
}
```

#### GET /auth/sessions

List active sessions for current user.

**Response:**
```json
{
  "sessions": [
    {
      "session_id": "sess_abc123",
      "created_at": "2024-01-20T14:30:00Z",
      "last_accessed": "2024-01-20T14:35:00Z",
      "expires_at": "2024-01-21T14:30:00Z",
      "ip_address": "192.168.1.100",
      "user_agent": "Mozilla/5.0...",
      "is_current": true
    }
  ]
}
```

#### DELETE /auth/sessions/{session_id}

Invalidate specific session.

**Response:**
```json
{
  "success": true,
  "message": "Session invalidated successfully"
}
```

### Configuration Management Service

The configuration service provides dynamic configuration management with hot-reloading and validation.

#### GET /config/{config_name}

Get configuration by name.

**Response:**
```json
{
  "name": "database",
  "data": {
    "host": "localhost",
    "port": 5432,
    "database": "aura",
    "pool_size": 10
  },
  "scope": "global",
  "last_modified": "2024-01-20T14:30:00Z"
}
```

#### PUT /config/{config_name}

Update configuration.

**Request:**
```json
{
  "data": {
    "host": "db.example.com",
    "port": 5432,
    "database": "aura_prod",
    "pool_size": 20
  },
  "scope": "global"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Configuration updated successfully",
  "validation_result": {
    "valid": true,
    "warnings": []
  }
}
```

#### GET /config/templates

List available configuration templates.

**Response:**
```json
{
  "templates": [
    {
      "name": "database",
      "description": "Database connection configuration",
      "required_fields": ["host", "database", "username"],
      "default_values": {
        "host": "localhost",
        "port": 5432,
        "pool_size": 10
      }
    }
  ]
}
```

#### POST /config/validate

Validate configuration data against template.

**Request:**
```json
{
  "template": "database",
  "data": {
    "host": "localhost",
    "port": "invalid_port",
    "database": "test"
  }
}
```

**Response:**
```json
{
  "valid": false,
  "errors": [
    "Port must be an integer between 1 and 65535"
  ],
  "warnings": [
    "Username not specified, using default"
  ]
}
```

### Model Context Protocol (MCP) Configuration

AURA supports Model Context Protocol (MCP) servers for enhanced functionality and tool integration. MCP configuration is managed through workspace-level and user-level configuration files.

#### MCP Configuration Files

**Workspace Configuration**: `.kiro/settings/mcp.json`
```json
{
  "mcpServers": {
    "fetch": {
      "command": "uvx",
      "args": ["mcp-server-fetch"],
      "env": {},
      "disabled": false,
      "autoApprove": []
    },
    "docker": {
      "command": "uvx",
      "args": ["docker-mcp-server"],
      "env": {
        "DOCKER_HOST": "unix:///var/run/docker.sock"
      },
      "disabled": false,
      "autoApprove": ["list_containers", "get_container_info"]
    }
  }
}
```

**User Configuration**: `~/.kiro/settings/mcp.json` (global settings)

#### MCP Server Management

**GET /api/v1/mcp/servers**

List configured MCP servers and their status.

**Response:**
```json
{
  "servers": [
    {
      "name": "fetch",
      "status": "connected",
      "command": "uvx",
      "args": ["mcp-server-fetch"],
      "disabled": false,
      "tools": ["fetch_url", "search_web"],
      "last_connected": "2024-01-20T14:30:00Z"
    }
  ]
}
```

**POST /api/v1/mcp/servers/{server_name}/reconnect**

Reconnect to a specific MCP server.

**Response:**
```json
{
  "success": true,
  "server": "fetch",
  "status": "connected",
  "tools_available": 2
}
```

**GET /api/v1/mcp/tools**

List all available MCP tools from connected servers.

**Response:**
```json
{
  "tools": [
    {
      "name": "fetch_url",
      "server": "fetch",
      "description": "Fetch content from a URL",
      "parameters": {
        "url": {"type": "string", "required": true}
      }
    }
  ]
}
```

#### MCP Configuration Options

- **command**: Command to run the MCP server (typically "uvx")
- **args**: Arguments for the MCP server command
- **env**: Environment variables for the server
- **disabled**: Whether the server is disabled (true/false)
- **autoApprove**: List of tools to automatically approve without user confirmation

#### Common MCP Servers

**Fetch Server** (Web content retrieval):
```json
{
  "fetch": {
    "command": "uvx",
    "args": ["mcp-server-fetch"],
    "disabled": false
  }
}
```

**Docker MCP Server** (Container management):
```json
{
  "docker": {
    "command": "uvx", 
    "args": ["docker-mcp-server"],
    "env": {
      "DOCKER_HOST": "unix:///var/run/docker.sock"
    },
    "disabled": false
  }
}
```

**File System Server** (File operations):
```json
{
  "filesystem": {
    "command": "uvx",
    "args": ["mcp-server-filesystem", "--base-path", "/safe/directory"],
    "disabled": false
  }
}
```

### Implementation Status

The security and configuration management system is currently **in critical development phase** with the following status:

**Security Components:**
- ✅ **Core Security Infrastructure**: Complete authentication manager, security middleware, and supporting components
- ✅ **Authentication Methods**: Local, JWT, API key authentication fully implemented
- ✅ **Authorization System**: Role-based access control with granular permissions
- ✅ **Database Layer**: Optimized database manager with connection pooling
- ✅ **Input Validation**: Comprehensive validation utilities for all security inputs
- ✅ **Security Constants**: Centralized configuration and constants management
- ✅ **Test Framework Fixes**: Duplicate test suite definition resolved
- 🚧 **Database Migration**: Authentication system migration to AuthDatabaseManager in progress
- 🚧 **Integration Testing**: Test method implementations and assertions in active progress
- 🚧 **Component Integration**: Security component integration with existing services
- ❌ **Production Deployment**: Pending completion of critical fixes

**Configuration Management:**
- ✅ **Core Configuration Manager**: Dynamic configuration with hot-reloading
- ✅ **Template System**: Built-in templates for common configurations
- ✅ **Validation Framework**: JSON schema and custom rule validation
- ✅ **ConfigValidator Integration**: Enhanced integration with new validation components complete
- 🚧 **Security Integration**: Authentication and authorization for config endpoints
- ❌ **Web UI Integration**: Configuration management interface not implemented

**Current Priority**: Critical security and infrastructure improvements to address test framework issues and complete component integration before feature development.

The dependency management API is currently **85% complete** with the following status:

- ✅ **Graph Visualization Endpoints**: Fully operational (`/graph`, `/graph/mermaid`, `/graph/d3`)
- ✅ **Prediction Engine**: Complete predictive analysis with failure prediction algorithms
- ✅ **Simulation Engine**: Core simulation capabilities operational
- ✅ **Suggestion System**: Framework complete with data models and approval workflow
- 🚧 **Configuration Endpoints**: Partially implemented (`/service/{service_name}`, `/relation`) - security integration in progress
- 🚧 **Adaptive Learning**: Service interaction observation and pattern recognition in progress
- 🚧 **Security Integration**: Critical security component integration and test framework fixes in progress
- ❌ **Configuration Persistence**: Not yet implemented

**Available Now**: Graph visualization, failure predictions, simulations, and suggestion framework
**In Development**: Security component integration, test framework fixes, and dynamic configuration management
**Current Priority**: Critical security and infrastructure improvements before feature development

### User Interface Components

AURA includes enhanced web interface components for improved user experience:

#### Setup Wizard API

**GET /api/v1/setup/status**

Get setup wizard status and configuration.

**Response:**
```json
{
  "setup_required": false,
  "completed_steps": ["environment", "services", "configuration"],
  "current_step": null,
  "system_ready": true
}
```

**POST /api/v1/setup/validate**

Validate setup configuration.

**Request:**
```json
{
  "step": "environment",
  "data": {
    "api_keys": {
      "brave_api_key": "your_key_here",
      "hf_token": "your_token_here"
    }
  }
}
```

**Response:**
```json
{
  "valid": true,
  "errors": [],
  "warnings": ["HF_TOKEN not provided - some features may be limited"]
}
```

#### Service Management API

**GET /api/v1/services/status**

Get detailed service status information.

**Response:**
```json
{
  "services": [
    {
      "name": "llm_service",
      "status": "healthy",
      "uptime": 3600,
      "cpu_usage": 45.2,
      "memory_usage": 67.8,
      "last_check": "2024-01-20T14:30:00Z"
    }
  ],
  "system_health": "healthy"
}
```

**POST /api/v1/services/{service_name}/restart**

Restart a specific service.

**Response:**
```json
{
  "success": true,
  "message": "Service llm_service restarted successfully",
  "estimated_startup_time": 30
}
```

## WebSocket API

### Connection

Connect to the WebSocket endpoint:

```javascript
const ws = new WebSocket('ws://localhost:8080/ws');
```

### Message Format

All WebSocket messages use JSON format:

```json
{
  "type": "message_type",
  "data": {
    // Message data
  },
  "timestamp": "2024-01-20T14:30:00Z",
  "id": "msg_123456"
}
```

### Message Types

#### 1. Chat Messages

**Client to Server:**
```json
{
  "type": "chat_message",
  "data": {
    "message": "Hello, how are you?",
    "conversation_id": "conv_123"
  }
}
```

**Server to Client:**
```json
{
  "type": "chat_response",
  "data": {
    "message": "Hello! I'm doing well, thank you for asking.",
    "conversation_id": "conv_123",
    "tokens_used": 15
  }
}
```

#### 2. Voice Messages

**Client to Server:**
```json
{
  "type": "voice_message",
  "data": {
    "audio_data": "base64_encoded_audio",
    "format": "wav",
    "sample_rate": 16000
  }
}
```

**Server to Client:**
```json
{
  "type": "voice_response",
  "data": {
    "transcription": "Hello, how are you?",
    "response_text": "I'm doing well, thank you!",
    "audio_data": "base64_encoded_response_audio"
  }
}
```

#### 3. System Events

**Server to Client:**
```json
{
  "type": "system_event",
  "data": {
    "event": "service_status_change",
    "service": "llm-service",
    "status": "healthy",
    "details": "Service recovered successfully"
  }
}
```

#### 4. Streaming Responses

**Server to Client:**
```json
{
  "type": "stream_chunk",
  "data": {
    "chunk": "This is a partial response...",
    "is_final": false,
    "stream_id": "stream_123"
  }
}
```

## SDK Examples

### Python SDK

```python
import aiohttp
import asyncio

class AURAClient:
    def __init__(self, base_url: str, api_key: str = None):
        self.base_url = base_url
        self.headers = {}
        if api_key:
            self.headers['Authorization'] = f'Bearer {api_key}'
    
    async def generate_text(self, prompt: str, **kwargs) -> str:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.base_url}/llm/generate",
                json={"prompt": prompt, **kwargs},
                headers=self.headers
            ) as response:
                data = await response.json()
                return data['text']
    
    async def transcribe_audio(self, audio_file: bytes) -> str:
        async with aiohttp.ClientSession() as session:
            data = aiohttp.FormData()
            data.add_field('audio', audio_file, content_type='audio/wav')
            
            async with session.post(
                f"{self.base_url}/speech/transcribe",
                data=data,
                headers=self.headers
            ) as response:
                result = await response.json()
                return result['text']

# Usage
async def main():
    client = AURAClient("http://localhost:8080/api/v1")
    
    # Generate text
    response = await client.generate_text(
        "What is artificial intelligence?",
        max_tokens=100
    )
    print(response)
    
    # Transcribe audio
    with open("audio.wav", "rb") as f:
        transcription = await client.transcribe_audio(f.read())
    print(transcription)

asyncio.run(main())
```

### TypeScript/JavaScript SDK

```typescript
// Modern TypeScript SDK optimized for React 18+ and AI development tools
interface AURAClientConfig {
  baseUrl: string;
  apiKey?: string;
  timeout?: number;
}

interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp?: string;
}

interface APIResponse<T> {
  success: boolean;
  data?: T;
  error?: {
    code: string;
    message: string;
    details?: string;
  };
}

class AURAClient {
  private baseUrl: string;
  private headers: Record<string, string>;
  
  constructor(config: AURAClientConfig) {
    this.baseUrl = config.baseUrl;
    this.headers = {
      'Content-Type': 'application/json',
    };
    
    if (config.apiKey) {
      this.headers['Authorization'] = `Bearer ${config.apiKey}`;
    }
  }
  
  private async request<T>(
    endpoint: string, 
    options?: RequestInit
  ): Promise<APIResponse<T>> {
    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      headers: this.headers,
      ...options,
    });
    
    return response.json();
  }
  
  // Chat API
  async sendChatMessage(message: string): Promise<string> {
    const response = await this.request<{ message: string }>('/llm/chat', {
      method: 'POST',
      body: JSON.stringify({
        messages: [{ role: 'user', content: message }]
      }),
    });
    
    if (!response.success) {
      throw new Error(response.error?.message || 'Chat request failed');
    }
    
    return response.data?.message || '';
  }
  
  // Speech API
  async transcribeAudio(audioBlob: Blob): Promise<string> {
    const formData = new FormData();
    formData.append('audio', audioBlob);
    
    const response = await fetch(`${this.baseUrl}/speech/transcribe`, {
      method: 'POST',
      body: formData,
      headers: {
        'Authorization': this.headers['Authorization'],
      },
    });
    
    const data = await response.json();
    return data.text;
  }
  
  // Memory API
  async searchMemory(query: string, limit = 5): Promise<any[]> {
    const response = await this.request<{ results: any[] }>('/memory/search', {
      method: 'POST',
      body: JSON.stringify({ query, limit }),
    });
    
    return response.data?.results || [];
  }
  
  // Health API
  async getSystemHealth(): Promise<any> {
    const response = await this.request<any>('/health');
    return response.data;
  }
}

// React Hook for AURA Client
import { useState, useEffect, useCallback } from 'react';

export function useAURAClient(config: AURAClientConfig) {
  const [client] = useState(() => new AURAClient(config));
  const [isConnected, setIsConnected] = useState(false);
  
  const checkConnection = useCallback(async () => {
    try {
      await client.getSystemHealth();
      setIsConnected(true);
    } catch (error) {
      setIsConnected(false);
    }
  }, [client]);
  
  useEffect(() => {
    checkConnection();
    const interval = setInterval(checkConnection, 30000); // Check every 30s
    return () => clearInterval(interval);
  }, [checkConnection]);
  
  return { client, isConnected };
}

// Usage in React Component
function ChatComponent() {
  const { client, isConnected } = useAURAClient({
    baseUrl: 'http://localhost:8090/api/v1'
  });
  
  const [message, setMessage] = useState('');
  const [response, setResponse] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  
  const handleSend = async () => {
    if (!message.trim() || !isConnected) return;
    
    setIsLoading(true);
    try {
      const aiResponse = await client.sendChatMessage(message);
      setResponse(aiResponse);
    } catch (error) {
      console.error('Failed to send message:', error);
    } finally {
      setIsLoading(false);
    }
  };
  
  return (
    <div className="flex flex-col space-y-4 p-4">
      <div className="flex items-center space-x-2">
        <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500' : 'bg-red-500'}`} />
        <span className="text-sm text-gray-600">
          {isConnected ? 'Connected' : 'Disconnected'}
        </span>
      </div>
      
      <textarea
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        placeholder="Type your message..."
        className="w-full p-3 border rounded-lg resize-none"
        rows={3}
      />
      
      <button
        onClick={handleSend}
        disabled={!message.trim() || !isConnected || isLoading}
        className="px-4 py-2 bg-blue-500 text-white rounded-lg disabled:opacity-50"
      >
        {isLoading ? 'Sending...' : 'Send'}
      </button>
      
      {response && (
        <div className="p-3 bg-gray-100 rounded-lg">
          <p className="text-sm text-gray-600 mb-1">AI Response:</p>
          <p>{response}</p>
        </div>
      )}
    </div>
  );
}
```

### WebSocket Integration for Real-Time Features

```typescript
// WebSocket hook for real-time updates
import { useEffect, useRef, useState } from 'react';

interface WebSocketMessage {
  type: string;
  data: any;
  timestamp: string;
}

export function useWebSocket(url: string) {
  const ws = useRef<WebSocket>();
  const [connectionState, setConnectionState] = useState<'connecting' | 'connected' | 'disconnected'>('connecting');
  const [lastMessage, setLastMessage] = useState<WebSocketMessage | null>(null);
  
  useEffect(() => {
    ws.current = new WebSocket(url);
    
    ws.current.onopen = () => {
      setConnectionState('connected');
    };
    
    ws.current.onclose = () => {
      setConnectionState('disconnected');
    };
    
    ws.current.onmessage = (event) => {
      const message: WebSocketMessage = JSON.parse(event.data);
      setLastMessage(message);
    };
    
    return () => {
      ws.current?.close();
    };
  }, [url]);
  
  const sendMessage = (type: string, data: any) => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify({ type, data }));
    }
  };
  
  return { connectionState, lastMessage, sendMessage };
}

// Usage in React component
function RealTimeChatComponent() {
  const { connectionState, lastMessage, sendMessage } = useWebSocket('ws://localhost:8080/ws');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  
  useEffect(() => {
    if (lastMessage?.type === 'chat_response') {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: lastMessage.data.message,
        timestamp: lastMessage.timestamp,
      }]);
    }
  }, [lastMessage]);
  
  const handleSendMessage = (content: string) => {
    // Add user message immediately
    setMessages(prev => [...prev, {
      role: 'user',
      content,
      timestamp: new Date().toISOString(),
    }]);
    
    // Send via WebSocket
    sendMessage('chat_message', { message: content });
  };
  
  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.map((msg, index) => (
          <div
            key={index}
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-xs lg:max-w-md px-4 py-2 rounded-lg ${
                msg.role === 'user'
                  ? 'bg-blue-500 text-white'
                  : 'bg-gray-200 text-gray-800'
              }`}
            >
              {msg.content}
            </div>
          </div>
        ))}
      </div>
      
      <div className="p-4 border-t">
        <div className="flex items-center space-x-2 mb-2">
          <div className={`w-2 h-2 rounded-full ${
            connectionState === 'connected' ? 'bg-green-500' : 
            connectionState === 'connecting' ? 'bg-yellow-500' : 'bg-red-500'
          }`} />
          <span className="text-sm text-gray-600 capitalize">
            {connectionState}
          </span>
        </div>
        
        <ChatInput 
          onSend={handleSendMessage}
          disabled={connectionState !== 'connected'}
        />
      </div>
    </div>
  );
}
```

### Zustand Store Integration

```typescript
// Store for managing AURA state
import { create } from 'zustand';

interface AURAState {
  // Chat state
  messages: ChatMessage[];
  isTyping: boolean;
  
  // System state
  services: ServiceStatus[];
  systemHealth: 'healthy' | 'degraded' | 'unhealthy';
  
  // Actions
  addMessage: (message: ChatMessage) => void;
  setTyping: (typing: boolean) => void;
  updateServiceStatus: (services: ServiceStatus[]) => void;
  setSystemHealth: (health: 'healthy' | 'degraded' | 'unhealthy') => void;
}

export const useAURAStore = create<AURAState>((set) => ({
  messages: [],
  isTyping: false,
  services: [],
  systemHealth: 'healthy',
  
  addMessage: (message) =>
    set((state) => ({
      messages: [...state.messages, message],
    })),
    
  setTyping: (typing) =>
    set({ isTyping: typing }),
    
  updateServiceStatus: (services) =>
    set({ services }),
    
  setSystemHealth: (health) =>
    set({ systemHealth: health }),
}));

// Usage in component
function SystemDashboard() {
  const { services, systemHealth, updateServiceStatus } = useAURAStore();
  const { client } = useAURAClient({ baseUrl: '/api/v1' });
  
  useEffect(() => {
    const fetchServiceStatus = async () => {
      try {
        const health = await client.getSystemHealth();
        updateServiceStatus(health.services);
      } catch (error) {
        console.error('Failed to fetch service status:', error);
      }
    };
    
    fetchServiceStatus();
    const interval = setInterval(fetchServiceStatus, 5000);
    return () => clearInterval(interval);
  }, [client, updateServiceStatus]);
  
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {services.map((service) => (
        <ServiceCard key={service.name} service={service} />
      ))}
    </div>
  );
}
```

### Vite Configuration for AURA

```typescript
// vite.config.ts
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

export default defineConfig({
  plugins: [react()],
  
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8090',
        changeOrigin: true,
      },
      '/ws': {
        target: 'ws://localhost:8080',
        ws: true,
      },
    },
  },
  
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ['react', 'react-dom'],
          ui: ['@radix-ui/react-dialog', '@radix-ui/react-dropdown-menu'],
          utils: ['zustand', '@tanstack/react-query'],
        },
      },
    },
  },
});
```

This SDK is optimized for modern React development with TypeScript, Tailwind CSS, and AI-powered development tools like v0, Cursor, and Bolt.new.

### Legacy JavaScript SDK

```javascript
class AURAClient {
    constructor(baseUrl, apiKey = null) {
        this.baseUrl = baseUrl;
        this.headers = {
            'Content-Type': 'application/json'
        };
        if (apiKey) {
            this.headers['Authorization'] = `Bearer ${apiKey}`;
        }
    }
    
    async generateText(prompt, options = {}) {
        const response = await fetch(`${this.baseUrl}/llm/generate`, {
            method: 'POST',
            headers: this.headers,
            body: JSON.stringify({ prompt, ...options })
        });
        const data = await response.json();
        return data.text;
    }
    
    async searchMemory(query, options = {}) {
        const response = await fetch(`${this.baseUrl}/memory/search`, {
            method: 'POST',
            headers: this.headers,
            body: JSON.stringify({ query, ...options })
        });
        const data = await response.json();
        return data.results;
    }
    
    // WebSocket connection
    connectWebSocket() {
        const ws = new WebSocket(`ws://${this.baseUrl.replace('http://', '')}/ws`);
        
        ws.onopen = () => {
            console.log('Connected to AURA WebSocket');
        };
        
        ws.onmessage = (event) => {
            const message = JSON.parse(event.data);
            this.handleMessage(message);
        };
        
        return ws;
    }
    
    handleMessage(message) {
        switch (message.type) {
            case 'chat_response':
                console.log('Chat response:', message.data.message);
                break;
            case 'system_event':
                console.log('System event:', message.data);
                break;
        }
    }
}

// Usage
const client = new AURAClient('http://localhost:8080/api/v1');

// Generate text
client.generateText('Hello, how are you?').then(response => {
    console.log(response);
});

// Connect WebSocket
const ws = client.connectWebSocket();
ws.send(JSON.stringify({
    type: 'chat_message',
    data: { message: 'Hello!' }
}));
```

### cURL Examples

```bash
# Generate text
curl -X POST http://localhost:8080/api/v1/llm/generate \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-api-key" \
  -d '{
    "prompt": "What is artificial intelligence?",
    "max_tokens": 100,
    "temperature": 0.7
  }'

# Transcribe audio
curl -X POST http://localhost:8080/api/v1/speech/transcribe \
  -H "Authorization: Bearer your-api-key" \
  -F "audio=@audio.wav" \
  -F "language=en"

# Search memory
curl -X POST http://localhost:8080/api/v1/memory/search \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-api-key" \
  -d '{
    "query": "artificial intelligence",
    "limit": 5
  }'

# Query knowledge graph
curl -X POST http://localhost:8080/api/v1/knowledge/query \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-api-key" \
  -d '{
    "query": "MATCH (n) RETURN n LIMIT 10"
  }'
```

This API reference provides comprehensive documentation for integrating with AURA's services. For additional examples and advanced usage, see the [Developer Guide](./DEVELOPER_GUIDE.md).