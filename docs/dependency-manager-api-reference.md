# Dependency Manager API Reference

## Overview

This document provides a comprehensive reference for all API endpoints, data models, and interfaces in the enhanced Dependency Manager system.

## Base URL

All API endpoints are relative to the Health Monitoring Service base URL:
```
http://localhost:8097/api/v1/dependencies
```

## Authentication

All endpoints require authentication via JWT token in the Authorization header:
```
Authorization: Bearer <jwt_token>
```

## Error Handling

All endpoints follow a consistent error response format:

```json
{
  "error": "error_code",
  "message": "Human readable error message",
  "details": "Additional error details",
  "timestamp": "2024-01-01T12:00:00Z",
  "request_id": "uuid-123"
}
```

### Common Error Codes

- `validation_error`: Request validation failed
- `not_found`: Requested resource not found
- `unauthorized`: Authentication required
- `forbidden`: Insufficient permissions
- `internal_error`: Internal server error
- `service_unavailable`: Service temporarily unavailable

## Endpoints

### Dependency Graph Endpoints

#### GET /graph

Get the complete dependency graph data for visualization.

**Parameters:**
- `format` (query, optional): Response format (`json`, `mermaid`, `d3`)
- `include_metadata` (query, optional): Include additional metadata (default: `false`)
- `filter_criticality` (query, optional): Minimum criticality level (0.0-1.0)

**Response:**
```json
{
  "nodes": [
    {
      "id": "service_name",
      "label": "Service Display Name",
      "type": "service_type",
      "status": "healthy|degraded|unhealthy",
      "criticality": 0.8,
      "metadata": {
        "uptime": 99.9,
        "last_restart": "2024-01-01T10:00:00Z",
        "version": "1.2.3"
      }
    }
  ],
  "edges": [
    {
      "source": "dependent_service",
      "target": "dependency_service",
      "dependency_type": "HARD|SOFT|OPTIONAL",
      "criticality": 0.9,
      "metadata": {
        "established": "2024-01-01T08:00:00Z",
        "last_validated": "2024-01-01T11:30:00Z"
      }
    }
  ],
  "metadata": {
    "total_nodes": 15,
    "total_edges": 23,
    "critical_services": ["service_a", "service_b"],
    "generated_at": "2024-01-01T12:00:00Z"
  }
}
```

**Status Codes:**
- `200`: Success
- `400`: Invalid parameters
- `500`: Internal server error

---

#### GET /graph/mermaid

Get dependency graph as a Mermaid.js compatible diagram.

**Parameters:**
- `direction` (query, optional): Graph direction (`TD`, `LR`, `BT`, `RL`) (default: `TD`)
- `include_labels` (query, optional): Include service labels (default: `true`)
- `highlight_critical` (query, optional): Highlight critical paths (default: `false`)

**Response:**
```json
{
  "diagram": "graph TD\n    A[Service A] -->|HARD| B[Service B]\n    B -->|SOFT| C[Service C]",
  "metadata": {
    "direction": "TD",
    "node_count": 15,
    "edge_count": 23,
    "critical_paths": [["A", "B", "C"]]
  }
}
```

---

#### GET /graph/d3

Get dependency graph as D3.js compatible JSON.

**Parameters:**
- `layout` (query, optional): Layout algorithm (`force`, `hierarchical`, `circular`) (default: `force`)
- `width` (query, optional): Canvas width for layout calculation (default: `800`)
- `height` (query, optional): Canvas height for layout calculation (default: `600`)

**Response:**
```json
{
  "nodes": [
    {
      "id": "service_a",
      "label": "Service A",
      "type": "api",
      "criticality": 0.9,
      "status": "healthy",
      "x": 400,
      "y": 300,
      "color": "#28a745",
      "size": 20
    }
  ],
  "links": [
    {
      "source": "service_a",
      "target": "service_b",
      "type": "HARD",
      "criticality": 0.8,
      "strength": 0.9,
      "color": "#dc3545"
    }
  ],
  "layout": {
    "algorithm": "force",
    "width": 800,
    "height": 600,
    "iterations": 100
  }
}
```

---

### Service Configuration Endpoints

#### GET /service/{service_name}

Get dependency configuration for a specific service.

**Path Parameters:**
- `service_name` (required): Name of the service

**Response:**
```json
{
  "service_name": "llm_service",
  "dependencies": [
    {
      "dependency": "memory_service",
      "type": "HARD",
      "criticality": 0.9,
      "fallback_strategy": "circuit_breaker",
      "timeout_seconds": 30.0,
      "retry_count": 3,
      "last_updated": "2024-01-01T10:00:00Z"
    }
  ],
  "dependents": [
    {
      "dependent": "chat_service",
      "type": "HARD",
      "criticality": 0.8,
      "established": "2024-01-01T08:00:00Z"
    }
  ],
  "metadata": {
    "total_dependencies": 3,
    "total_dependents": 5,
    "criticality_score": 0.85,
    "last_health_check": "2024-01-01T11:59:00Z"
  }
}
```

**Status Codes:**
- `200`: Success
- `404`: Service not found
- `500`: Internal server error

---

#### PUT /relation

Update or create a dependency relationship.

**Request Body:**
```json
{
  "dependent": "service_a",
  "dependency": "service_b",
  "dependency_type": "HARD|SOFT|OPTIONAL",
  "criticality": 0.8,
  "fallback_strategy": "circuit_breaker|retry|failover|none",
  "timeout_seconds": 30.0,
  "retry_count": 3,
  "health_check_interval": 60
}
```

**Response:**
```json
{
  "success": true,
  "message": "Dependency relationship updated successfully",
  "relation": {
    "dependent": "service_a",
    "dependency": "service_b",
    "dependency_type": "HARD",
    "criticality": 0.8,
    "updated_at": "2024-01-01T12:00:00Z"
  },
  "validation_warnings": [
    "High criticality dependency may cause cascading failures"
  ],
  "impact_analysis": {
    "affected_services": ["service_c", "service_d"],
    "cascade_risk_change": 0.1
  }
}
```

**Status Codes:**
- `200`: Successfully updated
- `201`: Successfully created
- `400`: Validation error
- `409`: Circular dependency detected
- `500`: Internal server error

---

#### DELETE /relation

Remove a dependency relationship.

**Request Body:**
```json
{
  "dependent": "service_a",
  "dependency": "service_b"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Dependency relationship removed successfully",
  "removed_relation": {
    "dependent": "service_a",
    "dependency": "service_b",
    "removed_at": "2024-01-01T12:00:00Z"
  }
}
```

---

### Prediction Endpoints

#### GET /predictions

Get failure predictions for all services.

**Parameters:**
- `time_window` (query, optional): Prediction time window in minutes (default: `60`)
- `min_probability` (query, optional): Minimum failure probability (0.0-1.0) (default: `0.1`)
- `min_confidence` (query, optional): Minimum prediction confidence (0.0-1.0) (default: `0.5`)
- `services` (query, optional): Comma-separated list of services to analyze

**Response:**
```json
{
  "predictions": [
    {
      "service_name": "llm_service",
      "probability": 0.75,
      "confidence": 0.85,
      "time_frame": "within 30 minutes",
      "potential_impact": "critical|degraded|minimal|none",
      "affected_services": ["memory_service", "knowledge_service"],
      "evidence": {
        "high_cpu_usage": 0.95,
        "memory_pressure": 0.8,
        "error_rate_increase": 0.3,
        "dependency_failures": 1
      },
      "recommended_actions": [
        "Scale up resources immediately",
        "Enable circuit breaker",
        "Prepare rollback plan"
      ],
      "prediction_time": "2024-01-01T12:00:00Z",
      "model_version": "1.2.0"
    }
  ],
  "metadata": {
    "total_predictions": 3,
    "high_risk_count": 1,
    "medium_risk_count": 2,
    "analysis_time_ms": 150,
    "model_accuracy": 0.89
  }
}
```

---

#### GET /predictions/{service_name}

Get failure prediction for a specific service.

**Path Parameters:**
- `service_name` (required): Name of the service

**Parameters:**
- `time_window` (query, optional): Prediction time window in minutes (default: `60`)
- `include_history` (query, optional): Include prediction history (default: `false`)

**Response:**
```json
{
  "service_name": "llm_service",
  "current_prediction": {
    "probability": 0.75,
    "confidence": 0.85,
    "time_frame": "within 30 minutes",
    "potential_impact": "critical",
    "evidence": {
      "cpu_trend": "increasing",
      "memory_usage": 0.85,
      "error_rate": 0.05,
      "response_time_p95": 2500
    },
    "recommended_actions": [
      "Scale up resources",
      "Enable circuit breaker"
    ]
  },
  "history": [
    {
      "timestamp": "2024-01-01T11:30:00Z",
      "probability": 0.65,
      "confidence": 0.80,
      "actual_outcome": "no_failure"
    }
  ],
  "model_performance": {
    "accuracy": 0.89,
    "precision": 0.85,
    "recall": 0.92,
    "last_trained": "2024-01-01T00:00:00Z"
  }
}
```

---

#### GET /risk-assessment

Get overall system risk assessment.

**Parameters:**
- `include_details` (query, optional): Include detailed analysis (default: `false`)

**Response:**
```json
{
  "timestamp": "2024-01-01T12:00:00Z",
  "overall_risk": 0.6,
  "risk_level": "high|medium|low",
  "risk_factors": {
    "service_failures": 0.2,
    "dependency_complexity": 0.3,
    "resource_utilization": 0.7,
    "error_rates": 0.1
  },
  "service_risk_scores": {
    "llm_service": 0.8,
    "memory_service": 0.4,
    "knowledge_service": 0.6
  },
  "high_risk_services": [
    {
      "service": "llm_service",
      "risk_score": 0.8,
      "primary_risk_factors": ["high_cpu", "memory_pressure"]
    }
  ],
  "critical_dependencies": [
    {
      "dependent": "memory_service",
      "dependency": "llm_service",
      "criticality": 0.9,
      "risk_contribution": 0.15
    }
  ],
  "active_predictions": 3,
  "recommendations": [
    {
      "priority": "high",
      "action": "Scale LLM Service",
      "description": "Increase resources for LLM service to handle load",
      "estimated_impact": 0.3
    }
  ]
}
```

---

### Simulation Endpoints

#### POST /simulate

Run a failure simulation scenario.

**Request Body:**
```json
{
  "scenario_name": "Database Failure Test",
  "description": "Test impact of primary database failure",
  "failed_services": ["primary_database", "cache_service"],
  "failure_types": {
    "primary_database": "complete_failure",
    "cache_service": "performance_degradation"
  },
  "simulation_parameters": {
    "duration_minutes": 60,
    "cascade_depth": 5,
    "recovery_strategies": {
      "primary_database": "failover",
      "cache_service": "restart"
    },
    "external_factors": {
      "high_traffic": {
        "start_time": 30,
        "duration": 30,
        "multiplier": 2.0
      }
    }
  }
}
```

**Response:**
```json
{
  "simulation_id": "sim-uuid-123",
  "scenario_name": "Database Failure Test",
  "status": "completed",
  "results": {
    "failed_services": ["primary_database"],
    "affected_services": {
      "llm_service": "degraded",
      "knowledge_service": "critical",
      "api_gateway": "minimal"
    },
    "cascade_path": [
      {
        "level": 0,
        "services": ["primary_database"],
        "time": 0
      },
      {
        "level": 1,
        "services": ["llm_service", "knowledge_service"],
        "time": 5
      }
    ],
    "recovery_timeline": [
      {
        "time": 15,
        "event": "failover_initiated",
        "service": "primary_database"
      },
      {
        "time": 45,
        "event": "service_recovered",
        "service": "primary_database"
      }
    ],
    "metrics": {
      "total_affected_services": 3,
      "cascade_depth": 2,
      "impact_score": 0.75,
      "recovery_time_minutes": 45,
      "user_impact_score": 0.6,
      "business_impact_score": 0.8
    }
  },
  "simulation_time": "2024-01-01T12:00:00Z",
  "execution_time_ms": 2500
}
```

**Status Codes:**
- `200`: Simulation completed successfully
- `202`: Simulation started (for long-running simulations)
- `400`: Invalid simulation parameters
- `429`: Too many concurrent simulations
- `500`: Simulation failed

---

#### GET /simulations

Get list of simulation results.

**Parameters:**
- `limit` (query, optional): Maximum number of results (default: `50`)
- `offset` (query, optional): Pagination offset (default: `0`)
- `status` (query, optional): Filter by status (`completed`, `running`, `failed`)
- `scenario_name` (query, optional): Filter by scenario name

**Response:**
```json
{
  "simulations": [
    {
      "simulation_id": "sim-uuid-123",
      "scenario_name": "Database Failure Test",
      "status": "completed",
      "created_at": "2024-01-01T12:00:00Z",
      "completed_at": "2024-01-01T12:05:00Z",
      "summary": {
        "failed_services": 1,
        "affected_services": 3,
        "impact_score": 0.75,
        "recovery_time_minutes": 45
      }
    }
  ],
  "pagination": {
    "total": 25,
    "limit": 50,
    "offset": 0,
    "has_more": false
  }
}
```

---

#### GET /simulations/{simulation_id}

Get detailed results for a specific simulation.

**Path Parameters:**
- `simulation_id` (required): Simulation identifier

**Response:**
```json
{
  "simulation_id": "sim-uuid-123",
  "scenario_name": "Database Failure Test",
  "description": "Test impact of primary database failure",
  "status": "completed",
  "created_at": "2024-01-01T12:00:00Z",
  "completed_at": "2024-01-01T12:05:00Z",
  "parameters": {
    "failed_services": ["primary_database"],
    "duration_minutes": 60,
    "recovery_strategies": {
      "primary_database": "failover"
    }
  },
  "results": {
    "detailed_timeline": [
      {
        "time": 0,
        "event": "simulation_started",
        "description": "Simulation initiated"
      },
      {
        "time": 1,
        "event": "service_failed",
        "service": "primary_database",
        "failure_type": "complete_failure"
      }
    ],
    "service_states": {
      "primary_database": {
        "final_status": "recovered",
        "downtime_minutes": 45,
        "recovery_strategy": "failover",
        "impact_level": "critical"
      }
    },
    "cascade_analysis": {
      "total_levels": 2,
      "propagation_speed": "fast",
      "bottleneck_services": ["primary_database"]
    },
    "recommendations": [
      "Implement database clustering for high availability",
      "Reduce dependency criticality where possible",
      "Improve failover automation"
    ]
  }
}
```

---

#### DELETE /simulations/{simulation_id}

Delete a simulation result.

**Path Parameters:**
- `simulation_id` (required): Simulation identifier

**Response:**
```json
{
  "success": true,
  "message": "Simulation deleted successfully",
  "simulation_id": "sim-uuid-123"
}
```

---

### Suggestion Endpoints

#### GET /suggestions

Get dependency model improvement suggestions.

**Parameters:**
- `status` (query, optional): Filter by status (`pending`, `approved`, `rejected`) (default: `pending`)
- `confidence_threshold` (query, optional): Minimum confidence level (0.0-1.0) (default: `0.7`)
- `limit` (query, optional): Maximum number of results (default: `50`)

**Response:**
```json
{
  "suggestions": [
    {
      "suggestion_id": "sug-uuid-123",
      "dependent": "service_a",
      "dependency": "service_b",
      "current_type": "HARD",
      "suggested_type": "SOFT",
      "current_criticality": 0.9,
      "suggested_criticality": 0.6,
      "confidence": 0.85,
      "evidence": {
        "observed_failures": 0,
        "fallback_success_rate": 0.95,
        "interaction_frequency": 0.3,
        "historical_data_points": 1000
      },
      "action": "modify",
      "reasoning": "Service A has successfully operated without Service B in 95% of cases over the past month",
      "potential_impact": {
        "risk_reduction": 0.2,
        "performance_improvement": 0.1,
        "affected_services": ["service_c"]
      },
      "status": "pending",
      "created_at": "2024-01-01T10:00:00Z",
      "expires_at": "2024-01-08T10:00:00Z"
    }
  ],
  "metadata": {
    "total_suggestions": 5,
    "pending_count": 3,
    "high_confidence_count": 2,
    "last_analysis": "2024-01-01T11:00:00Z"
  }
}
```

---

#### GET /suggestions/{suggestion_id}

Get detailed information about a specific suggestion.

**Path Parameters:**
- `suggestion_id` (required): Suggestion identifier

**Response:**
```json
{
  "suggestion_id": "sug-uuid-123",
  "dependent": "service_a",
  "dependency": "service_b",
  "current_configuration": {
    "type": "HARD",
    "criticality": 0.9,
    "fallback_strategy": "none",
    "established": "2024-01-01T00:00:00Z"
  },
  "suggested_configuration": {
    "type": "SOFT",
    "criticality": 0.6,
    "fallback_strategy": "circuit_breaker",
    "reasoning": "Historical data shows high resilience to dependency failures"
  },
  "analysis": {
    "confidence": 0.85,
    "data_quality": "high",
    "observation_period_days": 30,
    "evidence": {
      "total_interactions": 10000,
      "failed_interactions": 50,
      "successful_fallbacks": 47,
      "cascade_prevention_potential": 0.3
    }
  },
  "impact_assessment": {
    "risk_change": -0.2,
    "performance_impact": "minimal",
    "affected_services": ["service_c", "service_d"],
    "rollback_complexity": "low"
  },
  "status": "pending",
  "created_at": "2024-01-01T10:00:00Z",
  "reviewed_by": null,
  "reviewed_at": null
}
```

---

#### POST /suggestions/{suggestion_id}/approve

Approve and apply a dependency suggestion.

**Path Parameters:**
- `suggestion_id` (required): Suggestion identifier

**Request Body:**
```json
{
  "reviewer_notes": "Approved based on strong evidence and low risk",
  "apply_immediately": true,
  "notification_channels": ["email", "slack"]
}
```

**Response:**
```json
{
  "success": true,
  "message": "Suggestion approved and applied successfully",
  "suggestion_id": "sug-uuid-123",
  "applied_changes": {
    "dependent": "service_a",
    "dependency": "service_b",
    "old_configuration": {
      "type": "HARD",
      "criticality": 0.9
    },
    "new_configuration": {
      "type": "SOFT",
      "criticality": 0.6
    }
  },
  "approval_details": {
    "approved_by": "admin_user",
    "approved_at": "2024-01-01T12:00:00Z",
    "reviewer_notes": "Approved based on strong evidence and low risk"
  },
  "rollback_info": {
    "rollback_id": "rb-uuid-456",
    "expires_at": "2024-01-08T12:00:00Z"
  }
}
```

---

#### POST /suggestions/{suggestion_id}/reject

Reject a dependency suggestion.

**Path Parameters:**
- `suggestion_id` (required): Suggestion identifier

**Request Body:**
```json
{
  "rejection_reason": "insufficient_evidence|too_risky|business_requirements|other",
  "reviewer_notes": "Insufficient observation period for this critical dependency",
  "feedback_for_learning": {
    "improve_confidence_calculation": true,
    "extend_observation_period": true
  }
}
```

**Response:**
```json
{
  "success": true,
  "message": "Suggestion rejected successfully",
  "suggestion_id": "sug-uuid-123",
  "rejection_details": {
    "rejected_by": "admin_user",
    "rejected_at": "2024-01-01T12:00:00Z",
    "reason": "insufficient_evidence",
    "reviewer_notes": "Insufficient observation period for this critical dependency"
  },
  "learning_feedback_applied": true
}
```

---

### Health and Status Endpoints

#### GET /health

Get health status of the dependency management system.

**Response:**
```json
{
  "status": "healthy|degraded|unhealthy",
  "timestamp": "2024-01-01T12:00:00Z",
  "components": {
    "dependency_manager": {
      "status": "healthy",
      "last_check": "2024-01-01T11:59:30Z"
    },
    "prediction_engine": {
      "status": "healthy",
      "model_accuracy": 0.89,
      "last_training": "2024-01-01T00:00:00Z"
    },
    "simulation_engine": {
      "status": "healthy",
      "active_simulations": 0,
      "queue_size": 0
    },
    "learning_module": {
      "status": "healthy",
      "suggestions_generated": 5,
      "last_analysis": "2024-01-01T11:00:00Z"
    }
  },
  "metrics": {
    "total_services": 15,
    "total_dependencies": 23,
    "active_predictions": 3,
    "pending_suggestions": 5
  }
}
```

---

#### GET /metrics

Get system metrics and performance data.

**Parameters:**
- `time_range` (query, optional): Time range for metrics (`1h`, `24h`, `7d`, `30d`) (default: `1h`)
- `metrics` (query, optional): Comma-separated list of specific metrics

**Response:**
```json
{
  "time_range": "1h",
  "timestamp": "2024-01-01T12:00:00Z",
  "metrics": {
    "api_requests": {
      "total": 1500,
      "success_rate": 0.99,
      "avg_response_time_ms": 150,
      "p95_response_time_ms": 300
    },
    "predictions": {
      "total_generated": 50,
      "accuracy": 0.89,
      "false_positive_rate": 0.05,
      "false_negative_rate": 0.06
    },
    "simulations": {
      "total_run": 10,
      "avg_execution_time_ms": 2500,
      "success_rate": 1.0
    },
    "suggestions": {
      "generated": 5,
      "approved": 2,
      "rejected": 1,
      "pending": 2
    },
    "system_resources": {
      "cpu_usage": 0.45,
      "memory_usage": 0.67,
      "disk_usage": 0.23
    }
  }
}
```

## Data Models

### Core Models

#### DependencyRelation
```typescript
interface DependencyRelation {
  dependent: string;
  dependency: string;
  dependency_type: 'HARD' | 'SOFT' | 'OPTIONAL';
  criticality: number; // 0.0 to 1.0
  fallback_strategy?: string;
  timeout_seconds?: number;
  retry_count?: number;
  health_check_interval?: number;
  last_updated: string; // ISO 8601 timestamp
  metadata?: Record<string, any>;
}
```

#### ServiceNode
```typescript
interface ServiceNode {
  id: string;
  label: string;
  type: string;
  status: 'healthy' | 'degraded' | 'unhealthy';
  criticality: number;
  uptime: number;
  last_restart?: string;
  version?: string;
  metadata?: Record<string, any>;
}
```

### Prediction Models

#### FailurePrediction
```typescript
interface FailurePrediction {
  service_name: string;
  probability: number; // 0.0 to 1.0
  confidence: number; // 0.0 to 1.0
  time_frame: string;
  potential_impact: 'critical' | 'degraded' | 'minimal' | 'none';
  affected_services: string[];
  evidence: Record<string, number>;
  recommended_actions: string[];
  prediction_time: string;
  model_version: string;
}
```

#### RiskAssessment
```typescript
interface RiskAssessment {
  timestamp: string;
  overall_risk: number;
  risk_level: 'high' | 'medium' | 'low';
  risk_factors: Record<string, number>;
  service_risk_scores: Record<string, number>;
  high_risk_services: Array<{
    service: string;
    risk_score: number;
    primary_risk_factors: string[];
  }>;
  critical_dependencies: Array<{
    dependent: string;
    dependency: string;
    criticality: number;
    risk_contribution: number;
  }>;
  active_predictions: number;
  recommendations: Array<{
    priority: 'high' | 'medium' | 'low';
    action: string;
    description: string;
    estimated_impact: number;
  }>;
}
```

### Simulation Models

#### SimulationRequest
```typescript
interface SimulationRequest {
  scenario_name: string;
  description?: string;
  failed_services: string[];
  failure_types?: Record<string, string>;
  simulation_parameters: {
    duration_minutes: number;
    cascade_depth?: number;
    recovery_strategies?: Record<string, string>;
    external_factors?: Record<string, any>;
  };
}
```

#### SimulationResult
```typescript
interface SimulationResult {
  simulation_id: string;
  scenario_name: string;
  status: 'completed' | 'running' | 'failed';
  created_at: string;
  completed_at?: string;
  results: {
    failed_services: string[];
    affected_services: Record<string, string>;
    cascade_path: Array<{
      level: number;
      services: string[];
      time: number;
    }>;
    recovery_timeline: Array<{
      time: number;
      event: string;
      service?: string;
      description?: string;
    }>;
    metrics: {
      total_affected_services: number;
      cascade_depth: number;
      impact_score: number;
      recovery_time_minutes: number;
      user_impact_score: number;
      business_impact_score: number;
    };
  };
  execution_time_ms: number;
}
```

### Suggestion Models

#### DependencySuggestion
```typescript
interface DependencySuggestion {
  suggestion_id: string;
  dependent: string;
  dependency: string;
  current_type?: 'HARD' | 'SOFT' | 'OPTIONAL';
  suggested_type?: 'HARD' | 'SOFT' | 'OPTIONAL';
  current_criticality?: number;
  suggested_criticality?: number;
  confidence: number;
  evidence: {
    observed_failures: number;
    fallback_success_rate: number;
    interaction_frequency: number;
    historical_data_points: number;
  };
  action: 'add' | 'remove' | 'modify';
  reasoning: string;
  potential_impact: {
    risk_reduction: number;
    performance_improvement: number;
    affected_services: string[];
  };
  status: 'pending' | 'approved' | 'rejected';
  created_at: string;
  expires_at: string;
}
```

## Rate Limits

API endpoints have the following rate limits:

- **Graph endpoints**: 100 requests per minute
- **Configuration endpoints**: 50 requests per minute
- **Prediction endpoints**: 200 requests per minute
- **Simulation endpoints**: 10 requests per minute (due to computational cost)
- **Suggestion endpoints**: 100 requests per minute

Rate limit headers are included in all responses:
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1640995200
```

## Webhooks

The system supports webhooks for real-time notifications:

### Webhook Events

- `prediction.high_risk`: High-risk failure prediction generated
- `simulation.completed`: Simulation completed
- `suggestion.generated`: New dependency suggestion available
- `dependency.updated`: Dependency configuration changed
- `system.health_change`: System health status changed

### Webhook Payload Format

```json
{
  "event": "prediction.high_risk",
  "timestamp": "2024-01-01T12:00:00Z",
  "data": {
    "service_name": "llm_service",
    "probability": 0.85,
    "confidence": 0.90,
    "recommended_actions": ["Scale up resources"]
  },
  "metadata": {
    "webhook_id": "wh-uuid-123",
    "delivery_attempt": 1
  }
}
```

## SDK Examples

### Python SDK Usage

```python
from aura_dependency_client import DependencyClient

client = DependencyClient(
    base_url="http://localhost:8097",
    api_key="your-api-key"
)

# Get dependency graph
graph = await client.get_dependency_graph(format="d3")

# Run simulation
simulation = await client.run_simulation({
    "scenario_name": "Test Scenario",
    "failed_services": ["database"],
    "simulation_parameters": {
        "duration_minutes": 60
    }
})

# Get predictions
predictions = await client.get_predictions(min_probability=0.7)
```

### JavaScript SDK Usage

```javascript
import { DependencyClient } from '@aura/dependency-client';

const client = new DependencyClient({
  baseUrl: 'http://localhost:8097',
  apiKey: 'your-api-key'
});

// Get dependency graph
const graph = await client.getDependencyGraph({ format: 'd3' });

// Update dependency
await client.updateDependencyRelation({
  dependent: 'service_a',
  dependency: 'service_b',
  dependency_type: 'SOFT',
  criticality: 0.7
});

// Get suggestions
const suggestions = await client.getSuggestions({ 
  status: 'pending',
  confidence_threshold: 0.8 
});
```

---

For additional information or support, please refer to the [Developer Guide](dependency-manager-enhancements-developer-guide.md) or contact the development team.