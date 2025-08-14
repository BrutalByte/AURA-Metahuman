# AURA Dependency Manager - API Reference

## Overview

This document provides comprehensive API reference for the AURA Dependency Manager Enhancements. All endpoints are RESTful and return JSON responses.

## Base URL

```
http://localhost:8097/api/v1/dependencies
```

## Authentication

Most endpoints require authentication via Bearer token:

```http
Authorization: Bearer <your-token>
```

## API Endpoints

### Graph Visualization

#### GET /graph

Get the complete dependency graph data for visualization.

**Request:**
```http
GET /api/v1/dependencies/graph
```

**Response:**
```json
{
  "nodes": [
    {
      "id": "llm_service",
      "label": "LLM Service",
      "type": "service",
      "criticality": 0.9,
      "status": "healthy",
      "metadata": {
        "cpu_usage": 45.2,
        "memory_usage": 67.8,
        "response_time": 120.5
      }
    }
  ],
  "edges": [
    {
      "source": "memory_service",
      "target": "llm_service",
      "dependency_type": "hard",
      "criticality": 0.8,
      "metadata": {
        "observed_frequency": 0.95,
        "avg_response_time": 50.2
      }
    }
  ],
  "metadata": {
    "total_nodes": 12,
    "total_edges": 18,
    "critical_paths": 3,
    "generated_at": "2024-01-20T14:30:00Z"
  }
}
```

**Status Codes:**
- `200 OK`: Success
- `500 Internal Server Error`: Failed to generate graph

#### GET /graph/mermaid

Get dependency graph as Mermaid.js diagram.

**Request:**
```http
GET /api/v1/dependencies/graph/mermaid
```

**Response:**
```json
{
  "diagram": "graph TD\n    A[LLM Service] --> B[Memory Service]\n    B --> C[Knowledge Service]",
  "metadata": {
    "format": "mermaid",
    "generated_at": "2024-01-20T14:30:00Z"
  }
}
```

#### GET /graph/d3

Get dependency graph in D3.js compatible format.

**Request:**
```http
GET /api/v1/dependencies/graph/d3
```

**Response:**
```json
{
  "nodes": [
    {
      "id": "llm_service",
      "group": 1,
      "size": 20,
      "color": "#28a745"
    }
  ],
  "links": [
    {
      "source": "memory_service",
      "target": "llm_service",
      "value": 0.8,
      "type": "hard"
    }
  ]
}
```

### Configuration Management

#### GET /service/{service_name}

Get dependency configuration for a specific service.

**Request:**
```http
GET /api/v1/dependencies/service/llm_service
```

**Response:**
```json
{
  "service_name": "llm_service",
  "dependencies": [
    {
      "dependency": "memory_service",
      "dependency_type": "hard",
      "criticality": 0.8,
      "fallback_strategy": "circuit_breaker",
      "timeout_seconds": 30,
      "observed_frequency": 0.95,
      "confidence_level": 0.9,
      "last_updated": "2024-01-20T14:30:00Z"
    }
  ],
  "dependents": [
    {
      "dependent": "web_service",
      "dependency_type": "soft",
      "criticality": 0.6
    }
  ]
}
```

**Status Codes:**
- `200 OK`: Success
- `404 Not Found`: Service not found

#### PUT /relation

Update or create a dependency relationship.

**Request:**
```http
PUT /api/v1/dependencies/relation
Content-Type: application/json
Authorization: Bearer <token>

{
  "dependent": "web_service",
  "dependency": "llm_service",
  "dependency_type": "soft",
  "criticality": 0.7,
  "fallback_strategy": "cached_response",
  "timeout_seconds": 45
}
```

**Response:**
```json
{
  "success": true,
  "message": "Dependency relationship updated successfully",
  "relation": {
    "dependent": "web_service",
    "dependency": "llm_service",
    "dependency_type": "soft",
    "criticality": 0.7,
    "fallback_strategy": "cached_response",
    "timeout_seconds": 45,
    "last_updated": "2024-01-20T14:30:00Z"
  }
}
```

**Status Codes:**
- `200 OK`: Successfully updated
- `400 Bad Request`: Invalid request data
- `401 Unauthorized`: Authentication required
- `404 Not Found`: Service not found

#### DELETE /relation/{dependent}/{dependency}

Remove a dependency relationship.

**Request:**
```http
DELETE /api/v1/dependencies/relation/web_service/llm_service
Authorization: Bearer <token>
```

**Response:**
```json
{
  "success": true,
  "message": "Dependency relationship removed successfully"
}
```

**Status Codes:**
- `200 OK`: Successfully deleted
- `401 Unauthorized`: Authentication required
- `404 Not Found`: Relationship not found

### Predictions and Risk Assessment

#### GET /predictions

Get current failure predictions.

**Request:**
```http
GET /api/v1/dependencies/predictions
```

**Response:**
```json
{
  "predictions": [
    {
      "service_name": "llm_service",
      "probability": 0.75,
      "confidence": 0.85,
      "time_frame": "within 30 minutes",
      "potential_impact": "critical",
      "affected_services": ["memory_service", "knowledge_service"],
      "evidence": {
        "cpu_trend": "increasing",
        "memory_usage": 0.89,
        "error_rate": 0.05
      },
      "recommended_actions": [
        "Scale up resources",
        "Enable circuit breaker",
        "Prepare fallback services"
      ],
      "prediction_time": "2024-01-20T14:30:00Z"
    }
  ],
  "metadata": {
    "total_predictions": 1,
    "high_risk_count": 1,
    "generated_at": "2024-01-20T14:30:00Z"
  }
}
```

#### GET /risk-assessment

Get system-wide risk assessment.

**Request:**
```http
GET /api/v1/dependencies/risk-assessment
```

**Response:**
```json
{
  "timestamp": "2024-01-20T14:30:00Z",
  "overall_risk": 0.6,
  "risk_level": "medium",
  "service_risk_scores": {
    "llm_service": 0.8,
    "memory_service": 0.4,
    "knowledge_service": 0.3
  },
  "high_risk_services": ["llm_service"],
  "critical_dependencies": [
    {
      "dependent": "memory_service",
      "dependency": "llm_service",
      "criticality": 0.9
    }
  ],
  "active_predictions": 1,
  "risk_factors": {
    "resource_utilization": 0.7,
    "error_rates": 0.3,
    "dependency_health": 0.8
  }
}
```

#### GET /recommendations

Get recommended actions based on current system state.

**Request:**
```http
GET /api/v1/dependencies/recommendations
```

**Response:**
```json
{
  "recommendations": [
    {
      "priority": "high",
      "action": "Scale LLM Service",
      "description": "Increase resources for LLM service to handle current load",
      "service": "llm_service",
      "estimated_impact": "Reduce failure probability by 40%",
      "implementation_time": "5 minutes"
    },
    {
      "priority": "medium",
      "action": "Update Dependency Configuration",
      "description": "Adjust timeout for memory_service -> llm_service dependency",
      "dependent": "memory_service",
      "dependency": "llm_service",
      "suggested_changes": {
        "timeout_seconds": 60,
        "fallback_strategy": "circuit_breaker"
      }
    }
  ],
  "metadata": {
    "total_recommendations": 2,
    "high_priority": 1,
    "medium_priority": 1,
    "generated_at": "2024-01-20T14:30:00Z"
  }
}
```

### Simulation

#### POST /simulate

Run a failure simulation scenario.

**Request:**
```http
POST /api/v1/dependencies/simulate
Content-Type: application/json

{
  "scenario_name": "Database Failure Test",
  "failed_services": ["memory_service", "knowledge_service"],
  "simulation_parameters": {
    "cascade_enabled": true,
    "recovery_enabled": true,
    "max_cascade_depth": 5
  }
}
```

**Response:**
```json
{
  "scenario_name": "Database Failure Test",
  "simulation_id": "sim_20240120_143000",
  "failed_services": ["memory_service", "knowledge_service"],
  "affected_services": {
    "llm_service": "degraded",
    "web_service": "critical",
    "search_service": "minimal"
  },
  "cascade_path": [
    ["memory_service", "knowledge_service"],
    ["llm_service"],
    ["web_service", "search_service"]
  ],
  "recovery_plan": {
    "steps": [
      {
        "step": 1,
        "action": "Restart memory_service",
        "estimated_time": 30,
        "dependencies": []
      },
      {
        "step": 2,
        "action": "Restart knowledge_service",
        "estimated_time": 45,
        "dependencies": ["memory_service"]
      }
    ],
    "estimated_total_time": 120
  },
  "metrics": {
    "total_affected_services": 5,
    "cascade_depth": 3,
    "impact_score": 0.75,
    "recovery_complexity": "medium"
  },
  "simulation_time": "2024-01-20T14:30:00Z"
}
```

**Status Codes:**
- `200 OK`: Simulation completed successfully
- `400 Bad Request`: Invalid simulation parameters
- `500 Internal Server Error`: Simulation failed

#### GET /simulations

Get list of previous simulation results.

**Request:**
```http
GET /api/v1/dependencies/simulations?limit=10&offset=0
```

**Response:**
```json
{
  "simulations": [
    {
      "scenario_name": "Database Failure Test",
      "simulation_id": "sim_20240120_143000",
      "simulation_time": "2024-01-20T14:30:00Z",
      "failed_services": ["memory_service"],
      "total_affected": 3,
      "impact_score": 0.6
    }
  ],
  "pagination": {
    "total": 25,
    "limit": 10,
    "offset": 0,
    "has_more": true
  }
}
```

#### DELETE /simulations/{simulation_id}

Delete a simulation result.

**Request:**
```http
DELETE /api/v1/dependencies/simulations/sim_20240120_143000
Authorization: Bearer <token>
```

**Response:**
```json
{
  "success": true,
  "message": "Simulation result deleted successfully"
}
```

### Suggestions and Learning

#### GET /suggestions

Get dependency suggestions from the adaptive learning module.

**Request:**
```http
GET /api/v1/dependencies/suggestions?status=pending
```

**Response:**
```json
{
  "suggestions": [
    {
      "id": "sugg_001",
      "type": "add_dependency",
      "dependent": "web_service",
      "dependency": "cache_service",
      "suggested_config": {
        "dependency_type": "soft",
        "criticality": 0.4,
        "fallback_strategy": "skip_cache"
      },
      "evidence": {
        "observed_interactions": 150,
        "success_rate": 0.98,
        "avg_response_time": 25.5
      },
      "confidence": 0.85,
      "potential_benefit": "Improved performance and reliability",
      "status": "pending",
      "created_at": "2024-01-20T14:30:00Z"
    }
  ],
  "metadata": {
    "total_suggestions": 1,
    "pending": 1,
    "approved": 0,
    "rejected": 0
  }
}
```

#### POST /suggestions/{suggestion_id}/approve

Approve a dependency suggestion.

**Request:**
```http
POST /api/v1/dependencies/suggestions/sugg_001/approve
Authorization: Bearer <token>
```

**Response:**
```json
{
  "success": true,
  "message": "Suggestion approved and applied successfully",
  "applied_changes": {
    "dependent": "web_service",
    "dependency": "cache_service",
    "dependency_type": "soft",
    "criticality": 0.4
  }
}
```

#### POST /suggestions/{suggestion_id}/reject

Reject a dependency suggestion.

**Request:**
```http
POST /api/v1/dependencies/suggestions/sugg_001/reject
Content-Type: application/json
Authorization: Bearer <token>

{
  "reason": "Not applicable to current architecture"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Suggestion rejected successfully"
}
```

## Data Models

### DependencyRelation

```json
{
  "dependent": "string",
  "dependency": "string", 
  "dependency_type": "hard|soft|optional",
  "criticality": "number (0.0-1.0)",
  "fallback_strategy": "string (optional)",
  "timeout_seconds": "number (optional)",
  "observed_frequency": "number (0.0-1.0)",
  "confidence_level": "number (0.0-1.0)",
  "last_updated": "ISO 8601 datetime",
  "failure_count": "integer",
  "avg_response_time": "number (optional)"
}
```

### GraphNode

```json
{
  "id": "string",
  "label": "string",
  "type": "service|component|external",
  "criticality": "number (0.0-1.0)",
  "status": "healthy|degraded|critical|unknown",
  "metadata": {
    "cpu_usage": "number",
    "memory_usage": "number", 
    "response_time": "number",
    "error_rate": "number"
  }
}
```

### GraphEdge

```json
{
  "source": "string",
  "target": "string",
  "dependency_type": "hard|soft|optional",
  "criticality": "number (0.0-1.0)",
  "metadata": {
    "observed_frequency": "number",
    "avg_response_time": "number",
    "failure_count": "integer"
  }
}
```

### FailurePrediction

```json
{
  "service_name": "string",
  "probability": "number (0.0-1.0)",
  "confidence": "number (0.0-1.0)",
  "time_frame": "string",
  "potential_impact": "critical|degraded|minimal|none",
  "affected_services": ["string"],
  "evidence": "object",
  "recommended_actions": ["string"],
  "prediction_time": "ISO 8601 datetime"
}
```

### SimulationResult

```json
{
  "scenario_name": "string",
  "simulation_id": "string",
  "failed_services": ["string"],
  "affected_services": {
    "service_name": "impact_level"
  },
  "cascade_path": [["string"]],
  "recovery_plan": {
    "steps": [
      {
        "step": "integer",
        "action": "string",
        "estimated_time": "number",
        "dependencies": ["string"]
      }
    ],
    "estimated_total_time": "number"
  },
  "metrics": {
    "total_affected_services": "integer",
    "cascade_depth": "integer",
    "impact_score": "number",
    "recovery_complexity": "string"
  },
  "simulation_time": "ISO 8601 datetime"
}
```

## Error Responses

All error responses follow this format:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human readable error message",
    "details": "Additional error details (optional)",
    "timestamp": "ISO 8601 datetime"
  }
}
```

### Common Error Codes

- `VALIDATION_ERROR`: Request validation failed
- `SERVICE_NOT_FOUND`: Requested service does not exist
- `DEPENDENCY_NOT_FOUND`: Dependency relationship not found
- `UNAUTHORIZED`: Authentication required or invalid
- `FORBIDDEN`: Insufficient permissions
- `INTERNAL_ERROR`: Internal server error
- `SIMULATION_FAILED`: Simulation execution failed
- `PREDICTION_UNAVAILABLE`: Prediction service unavailable

## Rate Limiting

API endpoints are rate limited to prevent abuse:

- **Standard endpoints**: 100 requests per minute
- **Simulation endpoints**: 10 requests per minute
- **Configuration endpoints**: 50 requests per minute

Rate limit headers are included in responses:

```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1642694400
```

## WebSocket Events

For real-time updates, connect to the WebSocket endpoint:

```
ws://localhost:8097/ws/dependencies
```

### Event Types

#### dependency_updated

```json
{
  "event": "dependency_updated",
  "data": {
    "dependent": "web_service",
    "dependency": "llm_service",
    "change_type": "modified",
    "timestamp": "2024-01-20T14:30:00Z"
  }
}
```

#### prediction_generated

```json
{
  "event": "prediction_generated",
  "data": {
    "service_name": "llm_service",
    "probability": 0.75,
    "risk_level": "high",
    "timestamp": "2024-01-20T14:30:00Z"
  }
}
```

#### simulation_completed

```json
{
  "event": "simulation_completed",
  "data": {
    "simulation_id": "sim_20240120_143000",
    "scenario_name": "Database Failure Test",
    "impact_score": 0.75,
    "timestamp": "2024-01-20T14:30:00Z"
  }
}
```

## SDK Examples

### Python SDK

```python
import aiohttp
import asyncio

class DependencyManagerClient:
    def __init__(self, base_url: str, token: str = None):
        self.base_url = base_url
        self.token = token
        self.headers = {}
        if token:
            self.headers['Authorization'] = f'Bearer {token}'
    
    async def get_dependency_graph(self):
        """Get dependency graph data."""
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.base_url}/graph",
                headers=self.headers
            ) as response:
                return await response.json()
    
    async def update_dependency(self, dependent: str, dependency: str, 
                              dependency_type: str, criticality: float):
        """Update a dependency relationship."""
        data = {
            "dependent": dependent,
            "dependency": dependency,
            "dependency_type": dependency_type,
            "criticality": criticality
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.put(
                f"{self.base_url}/relation",
                json=data,
                headers=self.headers
            ) as response:
                return await response.json()
    
    async def run_simulation(self, scenario_name: str, failed_services: list):
        """Run a failure simulation."""
        data = {
            "scenario_name": scenario_name,
            "failed_services": failed_services
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.base_url}/simulate",
                json=data,
                headers=self.headers
            ) as response:
                return await response.json()

# Usage example
async def main():
    client = DependencyManagerClient(
        "http://localhost:8097/api/v1/dependencies",
        token="your-auth-token"
    )
    
    # Get dependency graph
    graph = await client.get_dependency_graph()
    print(f"Graph has {len(graph['nodes'])} nodes")
    
    # Update dependency
    result = await client.update_dependency(
        "web_service", "llm_service", "soft", 0.7
    )
    print(f"Update result: {result['success']}")
    
    # Run simulation
    simulation = await client.run_simulation(
        "Test Scenario", ["memory_service"]
    )
    print(f"Simulation affected {simulation['metrics']['total_affected_services']} services")

if __name__ == "__main__":
    asyncio.run(main())
```

### JavaScript SDK

```javascript
class DependencyManagerClient {
    constructor(baseUrl, token = null) {
        this.baseUrl = baseUrl;
        this.token = token;
        this.headers = {
            'Content-Type': 'application/json'
        };
        if (token) {
            this.headers['Authorization'] = `Bearer ${token}`;
        }
    }
    
    async getDependencyGraph() {
        const response = await fetch(`${this.baseUrl}/graph`, {
            headers: this.headers
        });
        return await response.json();
    }
    
    async updateDependency(dependent, dependency, dependencyType, criticality) {
        const data = {
            dependent,
            dependency,
            dependency_type: dependencyType,
            criticality
        };
        
        const response = await fetch(`${this.baseUrl}/relation`, {
            method: 'PUT',
            headers: this.headers,
            body: JSON.stringify(data)
        });
        return await response.json();
    }
    
    async runSimulation(scenarioName, failedServices) {
        const data = {
            scenario_name: scenarioName,
            failed_services: failedServices
        };
        
        const response = await fetch(`${this.baseUrl}/simulate`, {
            method: 'POST',
            headers: this.headers,
            body: JSON.stringify(data)
        });
        return await response.json();
    }
    
    // WebSocket connection for real-time updates
    connectWebSocket(onMessage) {
        const wsUrl = this.baseUrl.replace('http', 'ws').replace('/api/v1/dependencies', '/ws/dependencies');
        const ws = new WebSocket(wsUrl);
        
        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            onMessage(data);
        };
        
        return ws;
    }
}

// Usage example
const client = new DependencyManagerClient(
    'http://localhost:8097/api/v1/dependencies',
    'your-auth-token'
);

// Get dependency graph
client.getDependencyGraph().then(graph => {
    console.log(`Graph has ${graph.nodes.length} nodes`);
});

// Set up real-time updates
const ws = client.connectWebSocket((event) => {
    console.log('Received event:', event.event, event.data);
});
```

## Best Practices

### API Usage

1. **Authentication**: Always include authentication tokens for write operations
2. **Rate Limiting**: Implement client-side rate limiting to avoid hitting limits
3. **Error Handling**: Always check response status codes and handle errors gracefully
4. **Caching**: Cache graph data when possible to reduce API calls
5. **WebSockets**: Use WebSocket connections for real-time updates instead of polling

### Performance

1. **Pagination**: Use pagination for large result sets
2. **Filtering**: Apply filters to reduce response size
3. **Compression**: Enable gzip compression for large responses
4. **Connection Pooling**: Reuse HTTP connections when making multiple requests

### Security

1. **HTTPS**: Always use HTTPS in production
2. **Token Management**: Securely store and rotate authentication tokens
3. **Input Validation**: Validate all input data before sending to API
4. **CORS**: Configure CORS properly for web applications

This API reference provides comprehensive documentation for integrating with the AURA Dependency Manager Enhancements. For additional support, refer to the developer guide or contact the development team.