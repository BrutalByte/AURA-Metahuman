# AURA Dependency Manager - Complete Tutorial

## Introduction

This tutorial will walk you through all the features of the AURA Dependency Manager Enhancements with practical, real-world examples. By the end of this tutorial, you'll be able to effectively manage, visualize, and optimize your service dependencies.

## Table of Contents

1. [Setting Up Your Environment](#setting-up-your-environment)
2. [Understanding Your Current Dependencies](#understanding-your-current-dependencies)
3. [Visualizing Dependencies](#visualizing-dependencies)
4. [Managing Dependencies Dynamically](#managing-dependencies-dynamically)
5. [Predictive Analysis and Monitoring](#predictive-analysis-and-monitoring)
6. [Failure Simulation and Planning](#failure-simulation-and-planning)
7. [Adaptive Learning and Optimization](#adaptive-learning-and-optimization)
8. [Advanced Scenarios](#advanced-scenarios)
9. [Best Practices](#best-practices)

## Setting Up Your Environment

### Prerequisites Check

First, ensure your AURA Health Monitoring Service is running:

```bash
# Check if the service is healthy
curl http://localhost:8097/health

# Expected response:
# {
#   "status": "healthy",
#   "service": "health_monitoring_service",
#   "timestamp": 1703123456.789,
#   "details": "Health monitoring service is operational"
# }
```

### Verify Dependencies Feature

Check that the dependency enhancements are available:

```bash
curl http://localhost:8097/api/v1/dependencies/graph/stats
```

If you get a successful response with statistics, you're ready to proceed!

## Understanding Your Current Dependencies

### Step 1: Get an Overview

Let's start by understanding what services are currently in your system:

```bash
# Get basic service list
curl http://localhost:8097/api/v1/services

# Get dependency statistics
curl http://localhost:8097/api/v1/dependencies/graph/stats
```

**Example Response:**
```json
{
  "total_services": 8,
  "total_dependencies": 12,
  "dependency_types": {
    "hard": 8,
    "soft": 3,
    "optional": 1
  },
  "criticality_distribution": {
    "high": 3,
    "medium": 3,
    "low": 2
  },
  "potential_bottlenecks": [
    {
      "service": "database",
      "dependents_count": 4
    }
  ]
}
```

**What this tells us:**
- We have 8 services with 12 dependency relationships
- Most dependencies are "hard" (critical)
- The database is a potential bottleneck with 4 services depending on it

### Step 2: Examine Specific Service Dependencies

Let's look at a specific service's dependencies:

```bash
# Check what the web server depends on
curl http://localhost:8097/api/v1/dependencies/service/aura_web_server
```

**Example Response:**
```json
{
  "service": "aura_web_server",
  "dependencies": ["llm_service", "memory_service"],
  "dependents": [],
  "dependency_status": {
    "llm_service": {
      "status": "healthy",
      "dependency_type": "hard",
      "criticality": 0.9,
      "consecutive_failures": 0
    },
    "memory_service": {
      "status": "healthy",
      "dependency_type": "hard",
      "criticality": 0.8,
      "consecutive_failures": 0
    }
  }
}
```

## Visualizing Dependencies

### Step 3: Create Visual Representations

#### Generate a Mermaid Diagram

```bash
curl http://localhost:8097/api/v1/dependencies/graph/mermaid
```

**Example Output:**
```mermaid
graph TD
    🔴aura_web_server["🔴 AURA Web Server"]
    🔴llm_service["🔴 LLM Service"]
    🟠memory_service["🟠 Memory Service"]
    🟠speech_service["🟠 Speech Service"]
    🟢cache["🟢 Cache"]
    
    aura_web_server ==> llm_service
    aura_web_server ==> memory_service
    speech_service ==> llm_service
    speech_service --> cache
    
    style aura_web_server fill:#FF6666,stroke:#FF0000,stroke-width:3px
    style llm_service fill:#FF6666,stroke:#FF0000,stroke-width:3px
```

**How to use this:**
1. Copy the output
2. Paste it into [Mermaid Live Editor](https://mermaid.live/)
3. Save the diagram for documentation
4. Share with your team for architecture discussions

#### Generate Interactive Data

For web applications, get D3.js compatible data:

```bash
curl http://localhost:8097/api/v1/dependencies/graph/d3
```

This returns JSON that can be used with D3.js for interactive visualizations.

#### Create a Dependency Matrix

For analysis purposes, generate a matrix view:

```bash
curl http://localhost:8097/api/v1/dependencies/graph/matrix
```

**Example Response:**
```json
{
  "services": ["web_server", "llm_service", "database", "cache"],
  "matrix": [
    [null, {"type": "hard", "criticality": 0.9}, {"type": "hard", "criticality": 0.8}, null],
    [null, null, null, {"type": "soft", "criticality": 0.3}],
    [null, null, null, null],
    [null, null, null, null]
  ]
}
```

## Managing Dependencies Dynamically

### Step 4: Add New Dependencies

Scenario: You've deployed a new authentication service and need to add it as a dependency.

```bash
# Add auth service as a soft dependency for web server
curl -X POST http://localhost:8097/api/v1/dependencies/relation \
  -H "Content-Type: application/json" \
  -d '{
    "dependent": "aura_web_server",
    "dependency": "auth_service",
    "dependency_type": "soft",
    "criticality": 0.6,
    "fallback_strategy": "anonymous_mode",
    "timeout_seconds": 10.0
  }'
```

**Response:**
```json
{
  "message": "Dependency relation added successfully",
  "dependent": "aura_web_server",
  "dependency": "auth_service"
}
```

### Step 5: Update Existing Dependencies

Scenario: Based on operational experience, you want to increase the criticality of the database dependency.

```bash
# Update database criticality
curl -X PUT http://localhost:8097/api/v1/dependencies/relation \
  -H "Content-Type: application/json" \
  -d '{
    "dependent": "aura_web_server",
    "dependency": "database",
    "dependency_type": "hard",
    "criticality": 0.95,
    "fallback_strategy": "read_only_mode",
    "timeout_seconds": 30.0
  }'
```

### Step 6: Remove Obsolete Dependencies

Scenario: You've decommissioned an old cache service.

```bash
# Remove old cache dependency
curl -X DELETE http://localhost:8097/api/v1/dependencies/relation/web_server/old_cache
```

### Step 7: Track Configuration Changes

View your configuration history:

```bash
curl http://localhost:8097/api/v1/dependencies/config/history
```

**Example Response:**
```json
{
  "history": [
    {
      "filename": "dependency_config_20241220_143022.json",
      "timestamp": "2024-12-20T14:30:22",
      "size_bytes": 2048
    },
    {
      "filename": "dependency_config_20241220_142015.json",
      "timestamp": "2024-12-20T14:20:15",
      "size_bytes": 1856
    }
  ]
}
```

## Predictive Analysis and Monitoring

### Step 8: Monitor Service Health Predictions

Check for potential issues before they become problems:

```bash
# Get all current predictions
curl http://localhost:8097/api/v1/dependencies/predictions
```

**Example Response:**
```json
{
  "predictions": [
    {
      "service_name": "database",
      "probability": 0.75,
      "confidence": 0.8,
      "time_frame": "next_24_hours",
      "potential_impact": "critical",
      "affected_services": ["web_server", "api_service", "auth_service"],
      "evidence": {
        "cascade_risk": 0.85,
        "recovery_priority": 10,
        "estimated_recovery_time": 180.0
      },
      "recommended_actions": [
        "Monitor database closely",
        "Check database resource usage",
        "Prepare failover systems"
      ]
    }
  ]
}
```

**What to do with this information:**
1. **High probability (>0.7)**: Take immediate preventive action
2. **Medium probability (0.5-0.7)**: Increase monitoring frequency
3. **Low probability (<0.5)**: Continue routine monitoring

### Step 9: System-Wide Risk Assessment

Get an overall view of system health:

```bash
curl http://localhost:8097/api/v1/dependencies/risk-assessment
```

**Example Response:**
```json
{
  "timestamp": "2024-12-20T14:30:00",
  "overall_risk": 0.65,
  "risk_level": "medium",
  "service_risk_scores": {
    "database": 0.8,
    "web_server": 0.6,
    "cache": 0.3
  },
  "high_risk_services": ["database"],
  "critical_dependencies": [
    {
      "dependent": "web_server",
      "dependency": "database",
      "criticality": 0.95
    }
  ]
}
```

### Step 10: Get Actionable Recommendations

```bash
curl http://localhost:8097/api/v1/dependencies/recommendations
```

**Example Response:**
```json
{
  "recommendations": [
    {
      "priority": "high",
      "action": "Implement database redundancy",
      "description": "Database is a critical bottleneck affecting multiple services",
      "service": "database"
    },
    {
      "priority": "medium",
      "action": "Monitor web_server closely",
      "description": "Service shows elevated risk indicators",
      "service": "web_server"
    }
  ]
}
```

## Failure Simulation and Planning

### Step 11: Run Basic Failure Simulations

Test what happens when critical services fail:

```bash
# Simulate database failure
curl -X POST http://localhost:8097/api/v1/dependencies/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "failed_services": ["database"],
    "scenario_name": "database_failure_scenario"
  }'
```

**Key parts of the response:**
```json
{
  "scenario_name": "database_failure_scenario",
  "failed_services": ["database"],
  "affected_services": {
    "web_server": "critical",
    "api_service": "critical",
    "auth_service": "degraded"
  },
  "cascade_path": [
    ["database"],
    ["web_server", "api_service"],
    ["frontend"]
  ],
  "recovery_plan": {
    "services": ["database", "web_server", "api_service", "frontend"],
    "estimated_total_time": 240.0
  }
}
```

### Step 12: Generate Detailed Reports

Get comprehensive analysis of the simulation:

```bash
curl http://localhost:8097/api/v1/dependencies/simulations/database_failure_scenario/report
```

**Key sections in the report:**
- **Summary**: High-level impact metrics
- **Impact Analysis**: Detailed breakdown of affected services
- **Cascade Analysis**: How the failure propagates
- **Recovery Analysis**: Optimal recovery strategy
- **Recommendations**: Actionable improvements

### Step 13: Test Multiple Failure Scenarios

Simulate more complex disasters:

```bash
# Simulate infrastructure failure
curl -X POST http://localhost:8097/api/v1/dependencies/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "failed_services": ["database", "cache", "auth_service"],
    "scenario_name": "infrastructure_disaster"
  }'
```

### Step 14: Compare Scenarios

After running multiple simulations, compare their impacts:

```bash
# Get all simulation results
curl http://localhost:8097/api/v1/dependencies/simulations
```

Use the comparison data to:
1. Identify worst-case scenarios
2. Prioritize infrastructure improvements
3. Plan disaster recovery procedures

## Adaptive Learning and Optimization

### Step 15: Review AI-Generated Suggestions

The system learns from actual service behavior and suggests improvements:

```bash
# Get current suggestions
curl http://localhost:8097/api/v1/dependencies/suggestions
```

**Example Response:**
```json
{
  "suggestions": [
    {
      "suggestion_id": "abc123",
      "dependent": "web_server",
      "dependency": "monitoring_service",
      "current_type": null,
      "suggested_type": "optional",
      "suggested_criticality": 0.3,
      "confidence": 0.8,
      "evidence": {
        "interaction_count": 45,
        "interaction_frequency": 0.5,
        "success_rate": 0.98
      },
      "action": "add",
      "status": "pending"
    }
  ]
}
```

### Step 16: Evaluate and Apply Suggestions

Review the evidence and apply good suggestions:

```bash
# Get detailed information about a suggestion
curl http://localhost:8097/api/v1/dependencies/suggestions/abc123

# If the suggestion looks good, approve it
curl -X POST http://localhost:8097/api/v1/dependencies/suggestions/abc123/approve

# If not appropriate, reject it
curl -X POST http://localhost:8097/api/v1/dependencies/suggestions/abc123/reject
```

### Step 17: Monitor Learning Progress

Track how the system is learning:

```bash
curl http://localhost:8097/api/v1/dependencies/learning/statistics
```

**Example Response:**
```json
{
  "pattern_counts": {
    "total": 25,
    "high_frequency": 8,
    "medium_frequency": 12,
    "low_frequency": 5
  },
  "suggestion_counts": {
    "total": 6,
    "by_action": {
      "add": 3,
      "modify": 2,
      "remove": 1
    },
    "by_status": {
      "pending": 4,
      "approved": 1,
      "rejected": 1
    }
  },
  "avg_confidence": 0.75
}
```

## Advanced Scenarios

### Scenario 1: Preparing for a Major Deployment

Before deploying a new version of your application:

```bash
# 1. Check current system health
curl http://localhost:8097/api/v1/dependencies/risk-assessment

# 2. Simulate potential issues with the new deployment
curl -X POST http://localhost:8097/api/v1/dependencies/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "failed_services": ["new_service"],
    "scenario_name": "deployment_impact"
  }'

# 3. Add the new service dependencies
curl -X POST http://localhost:8097/api/v1/dependencies/relation \
  -H "Content-Type: application/json" \
  -d '{
    "dependent": "web_server",
    "dependency": "new_service",
    "dependency_type": "soft",
    "criticality": 0.5
  }'

# 4. Monitor predictions after deployment
curl http://localhost:8097/api/v1/dependencies/predictions
```

### Scenario 2: Investigating a Service Outage

When a service is experiencing issues:

```bash
# 1. Check the service's dependencies
curl http://localhost:8097/api/v1/dependencies/service/problematic_service

# 2. Look for failure predictions
curl http://localhost:8097/api/v1/dependencies/predictions/problematic_service

# 3. Simulate the failure to understand impact
curl -X POST http://localhost:8097/api/v1/dependencies/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "failed_services": ["problematic_service"],
    "scenario_name": "outage_analysis"
  }'

# 4. Get recovery recommendations
curl http://localhost:8097/api/v1/dependencies/simulations/outage_analysis/report
```

### Scenario 3: Optimizing System Architecture

Use the dependency manager to optimize your architecture:

```bash
# 1. Identify bottlenecks
curl http://localhost:8097/api/v1/dependencies/graph/stats

# 2. Review AI suggestions for improvements
curl http://localhost:8097/api/v1/dependencies/suggestions

# 3. Test architectural changes with simulation
curl -X POST http://localhost:8097/api/v1/dependencies/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "failed_services": ["bottleneck_service"],
    "scenario_name": "bottleneck_impact"
  }'

# 4. Implement changes based on analysis
# (Add redundancy, change dependency types, etc.)
```

## Best Practices

### 1. Regular Health Checks

Create a monitoring script:

```bash
#!/bin/bash
# daily_dependency_check.sh

echo "=== Daily Dependency Health Check ==="
echo "Date: $(date)"

# Check for high-risk services
RISK_DATA=$(curl -s http://localhost:8097/api/v1/dependencies/risk-assessment)
HIGH_RISK_COUNT=$(echo $RISK_DATA | jq '.high_risk_services | length')

if [ $HIGH_RISK_COUNT -gt 0 ]; then
    echo "⚠️  WARNING: $HIGH_RISK_COUNT high-risk services detected"
    echo $RISK_DATA | jq '.high_risk_services'
else
    echo "✅ No high-risk services detected"
fi

# Check for failure predictions
PREDICTIONS=$(curl -s http://localhost:8097/api/v1/dependencies/predictions)
PREDICTION_COUNT=$(echo $PREDICTIONS | jq '.predictions | length')

if [ $PREDICTION_COUNT -gt 0 ]; then
    echo "🔮 $PREDICTION_COUNT failure predictions active"
    echo $PREDICTIONS | jq '.predictions[] | {service: .service_name, probability: .probability}'
else
    echo "✅ No active failure predictions"
fi

# Check for pending suggestions
SUGGESTIONS=$(curl -s http://localhost:8097/api/v1/dependencies/suggestions?status=pending)
SUGGESTION_COUNT=$(echo $SUGGESTIONS | jq '.suggestions | length')

if [ $SUGGESTION_COUNT -gt 0 ]; then
    echo "💡 $SUGGESTION_COUNT pending AI suggestions"
    echo "Review at: http://localhost:8097/api/v1/dependencies/suggestions"
fi

echo "=== End of Check ==="
```

### 2. Configuration Management

- **Version Control**: Keep dependency configurations in version control
- **Change Approval**: Implement approval processes for critical dependency changes
- **Testing**: Always test configuration changes in staging first
- **Documentation**: Document the reasoning behind dependency configurations

### 3. Simulation Strategy

- **Regular Testing**: Run simulations monthly or after major changes
- **Scenario Planning**: Test various failure scenarios including worst-case
- **Recovery Validation**: Ensure recovery plans are realistic and tested
- **Documentation**: Document simulation results for disaster recovery planning

### 4. Learning Management

- **Review Cycle**: Review AI suggestions weekly
- **Evidence Validation**: Always review evidence before approving suggestions
- **Impact Testing**: Use simulation to test suggested changes
- **Feedback Loop**: Monitor system behavior after applying suggestions

### 5. Performance Optimization

- **Batch Operations**: Group multiple configuration changes together
- **Monitoring**: Monitor API response times and system resource usage
- **Cleanup**: Regularly clean up old simulation results and configuration backups
- **Scaling**: Consider performance implications for large service deployments

## Conclusion

You now have a comprehensive understanding of the AURA Dependency Manager Enhancements. The key to success is:

1. **Start Simple**: Begin with visualization and basic configuration
2. **Build Gradually**: Add predictive monitoring and simulation over time
3. **Learn Continuously**: Use adaptive learning to improve your system
4. **Stay Proactive**: Regular monitoring prevents issues before they occur

Remember that dependency management is an ongoing process. As your system evolves, continue to refine your dependency model using the tools and techniques covered in this tutorial.

For additional support, refer to the [full documentation](DEPENDENCY_MANAGER_ENHANCEMENTS.md) or contact the AURA development team.