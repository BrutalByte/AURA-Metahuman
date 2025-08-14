# AURA Dependency Manager Enhancements

## Overview

The AURA Dependency Manager Enhancements provide advanced capabilities for managing, visualizing, and analyzing service dependencies within the AURA ecosystem. These enhancements build upon the existing health monitoring system to offer predictive analysis, failure simulation, adaptive learning, and comprehensive visualization tools.

## Current Implementation Status

**Overall Progress**: 85% complete with core features operational

### ✅ Completed Components
- **Workflow Engine**: Complete orchestration system with task scheduling and dependency management
- **Advanced Configuration Manager**: Dynamic configuration with hot-reloading, validation, and encryption
- **Security Middleware**: Comprehensive request protection, rate limiting, and security headers
- **Authentication Manager**: Multi-method authentication with RBAC and session management
- **Test Framework**: Duplicate test suite issues resolved, test implementations in active progress
- **Dependency Visualization**: Complete graph generation with Mermaid and D3.js support
- **Predictive Analysis Engine**: Core structure and risk assessment capabilities
- **Simulation Engine**: Failure scenario testing and impact analysis
- **Adaptive Learning Module**: Pattern recognition and suggestion system

### 🚧 In Active Development
- **Security Component Integration**: Integrating new security components with existing services
- **Test Method Implementations**: Completing missing test method bodies and assertions
- **Database Migration**: Moving authentication operations to new database managers
- **Configuration Validation Integration**: Full integration of ConfigValidator with AdvancedConfigManager

### ❌ Pending Implementation
- **Production Deployment**: Awaiting completion of critical security integration
- **Web UI Integration**: Configuration management interface
- **Advanced ML Features**: Enhanced predictive capabilities

## Table of Contents

- [Features](#features)
- [Getting Started](#getting-started)
- [Dependency Visualization](#dependency-visualization)
- [Dynamic Configuration](#dynamic-configuration)
- [Predictive Analysis](#predictive-analysis)
- [Failure Simulation](#failure-simulation)
- [Adaptive Learning](#adaptive-learning)
- [API Reference](#api-reference)
- [Troubleshooting](#troubleshooting)

## Features

### 🎨 Dependency Visualization
- **Interactive Graphs**: Generate visual representations of service dependencies
- **Multiple Formats**: Support for Mermaid diagrams, D3.js JSON, and dependency matrices
- **Real-time Updates**: Live visualization of dependency changes
- **Critical Path Analysis**: Identify bottlenecks and critical services

### ⚙️ Dynamic Configuration
- **Live Updates**: Modify dependency relationships without service restarts
- **Validation**: Automatic validation of configuration changes
- **History Tracking**: Complete audit trail of all configuration changes
- **Rollback Support**: Easy rollback to previous configurations

### 🔮 Predictive Analysis (🚧 In Development)
- **Failure Prediction**: Proactive identification of potential service failures (core structure complete, algorithms in active development)
- **Early Warning System**: Detect degrading service health before failures occur
- **Risk Assessment**: System-wide risk analysis and recommendations (✅ Complete)
- **Cascade Analysis**: Predict potential cascade failure scenarios

### 🧪 Failure Simulation
- **Scenario Testing**: Simulate various failure scenarios safely
- **Impact Analysis**: Understand the full impact of service failures
- **Recovery Planning**: Generate optimal recovery strategies
- **Comparison Tools**: Compare different failure scenarios (🚧 In Development)
- **Detailed Reporting**: Comprehensive simulation reports with recommendations (🚧 In Development)

### 🤖 Adaptive Learning
- **Pattern Recognition**: Automatically learn from service interaction patterns
- **Dependency Suggestions**: AI-powered suggestions for dependency improvements
- **Failure Correlation**: Identify correlated failures across services
- **Continuous Improvement**: System learns and adapts over time

## Getting Started

### Prerequisites

- AURA Health Monitoring Service running
- Python 3.10+ environment
- Access to AURA service registry

### Installation

The dependency manager enhancements are included with the AURA Health Monitoring Service. No additional installation is required.

### Basic Usage

1. **Access the Web Interface**: Navigate to `http://localhost:8097/api/v1/dependencies/graph`
2. **View Dependencies**: Use the visualization endpoints to see current dependencies
3. **Configure Dependencies**: Use the configuration endpoints to modify relationships
4. **Monitor Predictions**: Check the predictions endpoint for failure forecasts

## Dependency Visualization

### Generating Dependency Graphs

#### Basic Graph Data
```bash
curl http://localhost:8097/api/v1/dependencies/graph
```

Returns a JSON representation of the complete dependency graph with nodes and edges.

#### Mermaid Diagram
```bash
curl http://localhost:8097/api/v1/dependencies/graph/mermaid
```

Returns a Mermaid.js compatible diagram string that can be rendered in documentation or web interfaces. (Implementation in progress)

#### D3.js Compatible JSON
```bash
curl http://localhost:8097/api/v1/dependencies/graph/d3
```

Returns JSON formatted for D3.js visualizations with node and link data optimized for interactive graphs.

#### Dependency Matrix
```bash
curl http://localhost:8097/api/v1/dependencies/graph/matrix
```

Returns a matrix representation showing all service-to-service dependencies.

### Understanding Visualizations

- **🔴 Red Indicators**: High criticality services (>0.8)
- **🟠 Orange Indicators**: Medium criticality services (0.5-0.8)
- **🟢 Green Indicators**: Low criticality services (<0.5)
- **Solid Lines**: Hard dependencies (service cannot function without dependency)
- **Dashed Lines**: Soft dependencies (service can function with reduced capability)
- **Dotted Lines**: Optional dependencies (service can function normally without dependency)

### Example Mermaid Output

```mermaid
graph TD
    🔴aura_web_server["🔴 AURA Web Server"]
    🔴llm_service["🔴 LLM Service"]
    🟠memory_service["🟠 Memory Service"]
    🟢cache["🟢 Cache"]
    
    aura_web_server ==> llm_service
    aura_web_server --> memory_service
    llm_service -.-> cache
    
    style aura_web_server fill:#FF6666,stroke:#FF0000,stroke-width:3px
    style llm_service fill:#FF6666,stroke:#FF0000,stroke-width:3px
    style memory_service fill:#FFCC66,stroke:#FF9900,stroke-width:2px
    style cache fill:#66FF66,stroke:#00CC00,stroke-width:1px
```

## Dynamic Configuration

### Managing Dependencies

#### Adding a New Dependency
```bash
curl -X POST http://localhost:8097/api/v1/dependencies/relation \
  -H "Content-Type: application/json" \
  -d '{
    "dependent": "web_server",
    "dependency": "auth_service",
    "dependency_type": "soft",
    "criticality": 0.6,
    "fallback_strategy": "anonymous_mode",
    "timeout_seconds": 10.0
  }'
```

#### Updating an Existing Dependency
```bash
curl -X PUT http://localhost:8097/api/v1/dependencies/relation \
  -H "Content-Type: application/json" \
  -d '{
    "dependent": "web_server",
    "dependency": "database",
    "dependency_type": "hard",
    "criticality": 0.9,
    "fallback_strategy": "read_only_mode",
    "timeout_seconds": 30.0
  }'
```

#### Removing a Dependency
```bash
curl -X DELETE http://localhost:8097/api/v1/dependencies/relation/web_server/cache
```

### Dependency Types

- **Hard**: Service cannot function without this dependency
- **Soft**: Service can function with reduced capability
- **Optional**: Service can function normally without this dependency

### Criticality Levels

- **0.0-0.3**: Low criticality - minimal impact if dependency fails
- **0.4-0.7**: Medium criticality - noticeable impact if dependency fails
- **0.8-1.0**: High criticality - severe impact if dependency fails

### Configuration Validation

The system automatically validates all configuration changes:

- **Circular Dependency Detection**: Prevents creation of dependency loops
- **Service Existence**: Ensures both services exist in the registry
- **Value Ranges**: Validates criticality (0.0-1.0) and timeout values
- **Consistency Checks**: Ensures configuration remains consistent

### Configuration History

View configuration change history:
```bash
curl http://localhost:8097/api/v1/dependencies/config/history
```

All changes are automatically backed up and can be reviewed for audit purposes.

## Predictive Analysis

> **Implementation Status**: PredictiveAnalysisEngine class core structure is complete with basic analysis methods implemented. Failure prediction algorithms (Task 4.2) are currently in active development. Risk assessment and alerting capabilities are fully operational.

### Failure Predictions

#### Getting Current Predictions
```bash
curl http://localhost:8097/api/v1/dependencies/predictions
```

Returns active failure predictions with:
- **Probability**: Likelihood of failure (0.0-1.0)
- **Confidence**: Confidence in the prediction (0.0-1.0)
- **Time Frame**: Expected time window for potential failure
- **Impact Level**: Expected impact (critical, degraded, minimal, none)
- **Affected Services**: List of services that would be impacted
- **Recommended Actions**: Suggested preventive actions

#### Service-Specific Predictions
```bash
curl http://localhost:8097/api/v1/dependencies/predictions/llm_service
```

### Risk Assessment

#### System-Wide Risk Assessment
```bash
curl http://localhost:8097/api/v1/dependencies/risk-assessment
```

Provides:
- **Overall Risk Score**: System-wide risk level (0.0-1.0)
- **Risk Level**: Categorical risk (low, medium, high)
- **Service Risk Scores**: Individual service risk scores
- **High-Risk Services**: Services requiring immediate attention
- **Critical Dependencies**: Dependencies with high failure impact

#### Recommended Actions
```bash
curl http://localhost:8097/api/v1/dependencies/recommendations
```

Returns prioritized recommendations based on current risk assessment.

### Understanding Predictions

#### Prediction Confidence Levels
- **0.9-1.0**: Very High - Take immediate action
- **0.7-0.8**: High - Plan preventive measures
- **0.5-0.6**: Medium - Monitor closely
- **0.3-0.4**: Low - Routine monitoring sufficient

#### Impact Levels
- **Critical**: Complete service failure expected
- **Degraded**: Reduced functionality expected
- **Minimal**: Minor impact expected
- **None**: No significant impact expected

## Failure Simulation

### Running Simulations

#### Basic Failure Simulation
```bash
curl -X POST http://localhost:8097/api/v1/dependencies/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "failed_services": ["database"],
    "scenario_name": "database_failure_test"
  }'
```

#### Multiple Service Failure
```bash
curl -X POST http://localhost:8097/api/v1/dependencies/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "failed_services": ["database", "cache"],
    "scenario_name": "infrastructure_failure"
  }'
```

### Simulation Results

#### Viewing Simulation Results
```bash
curl http://localhost:8097/api/v1/dependencies/simulations
```

#### Detailed Simulation Report (🚧 In Development)
```bash
curl http://localhost:8097/api/v1/dependencies/simulations/database_failure_test/report
```
*Note: Detailed reporting functionality is currently under development.*

### Understanding Simulation Output

#### Cascade Path
Shows how failures propagate through the system:
```json
{
  "cascade_path": [
    ["database"],           // Initial failure
    ["web_server", "api"],  // First level impact
    ["frontend"]            // Second level impact
  ]
}
```

#### Recovery Plan
Provides optimal recovery strategy:
```json
{
  "recovery_plan": {
    "services": ["database", "web_server", "api", "frontend"],
    "parallel_groups": [
      ["database"],
      ["web_server", "api"],
      ["frontend"]
    ],
    "estimated_total_time": 180.0,
    "critical_path": ["database", "web_server", "frontend"]
  }
}
```

#### Recommendations
Actionable recommendations based on simulation results:
- **Critical Service Protection**: Implement redundancy for critical services
- **Bottleneck Mitigation**: Reduce dependencies on bottleneck services
- **Cascade Prevention**: Break dependency chains to prevent cascades
- **Recovery Optimization**: Improve recovery processes

### Best Practices for Simulation

1. **Regular Testing**: Run simulations regularly to validate system resilience
2. **Scenario Planning**: Test various failure scenarios including worst-case
3. **Recovery Validation**: Verify that recovery plans are realistic and achievable
4. **Documentation**: Document simulation results for disaster recovery planning

## Adaptive Learning

### Understanding Adaptive Learning

The system continuously learns from actual service behavior and suggests improvements to the dependency model.

#### Getting Learning Statistics
```bash
curl http://localhost:8097/api/v1/dependencies/learning/statistics
```

### Dependency Suggestions

#### Viewing Suggestions
```bash
curl http://localhost:8097/api/v1/dependencies/suggestions
```

#### Filtering Suggestions by Status
```bash
curl http://localhost:8097/api/v1/dependencies/suggestions?status=pending
```

Available statuses: `pending`, `approved`, `rejected`

#### Approving Suggestions
```bash
curl -X POST http://localhost:8097/api/v1/dependencies/suggestions/{suggestion_id}/approve
```

#### Rejecting Suggestions
```bash
curl -X POST http://localhost:8097/api/v1/dependencies/suggestions/{suggestion_id}/reject
```

### Types of Suggestions

#### New Dependencies
Based on observed service interactions:
```json
{
  "action": "add",
  "dependent": "web_server",
  "dependency": "auth_service",
  "suggested_type": "soft",
  "suggested_criticality": 0.6,
  "confidence": 0.8,
  "evidence": {
    "interaction_count": 150,
    "interaction_frequency": 2.5,
    "success_rate": 0.95
  }
}
```

#### Dependency Modifications
Based on usage patterns:
```json
{
  "action": "modify",
  "dependent": "api_service",
  "dependency": "cache",
  "current_type": "hard",
  "suggested_type": "soft",
  "confidence": 0.7,
  "evidence": {
    "observed_frequency": 0.2,
    "failure_count": 0
  }
}
```

#### Dependency Removal
For unused dependencies:
```json
{
  "action": "remove",
  "dependent": "old_service",
  "dependency": "deprecated_service",
  "confidence": 0.9,
  "evidence": {
    "interaction_frequency": 0.001,
    "last_interaction": "2024-01-01T00:00:00Z"
  }
}
```

### Best Practices for Adaptive Learning

1. **Review Regularly**: Check suggestions weekly or monthly
2. **Validate Evidence**: Review the evidence before approving suggestions
3. **Test Changes**: Use simulation to test suggested changes before approval
4. **Monitor Impact**: Monitor system behavior after applying suggestions

## API Reference

### Base URL
```
http://localhost:8097/api/v1/dependencies
```

### Authentication
Currently, the API uses the same authentication as the main health monitoring service. Ensure you have appropriate access credentials.

### Endpoints Summary

#### Visualization Endpoints
- `GET /graph` - Get dependency graph data
- `GET /graph/mermaid` - Get Mermaid diagram
- `GET /graph/d3` - Get D3.js compatible JSON
- `GET /graph/matrix` - Get dependency matrix
- `GET /graph/stats` - Get dependency statistics

#### Configuration Endpoints
- `GET /service/{service_name}` - Get service dependencies
- `POST /relation` - Add dependency relationship
- `PUT /relation` - Update dependency relationship
- `DELETE /relation/{dependent}/{dependency}` - Remove dependency relationship
- `GET /config/summary` - Get configuration summary
- `GET /config/history` - Get configuration history

#### Prediction Endpoints
- `GET /predictions` - Get all failure predictions
- `GET /predictions/{service_name}` - Get service-specific prediction
- `GET /risk-assessment` - Get system risk assessment
- `GET /recommendations` - Get recommended actions

#### Simulation Endpoints
- `POST /simulate` - Run failure simulation
- `GET /simulations` - Get all simulation results
- `GET /simulations/{scenario_name}` - Get specific simulation result
- `GET /simulations/{scenario_name}/report` - Get detailed simulation report
- `DELETE /simulations/{scenario_name}` - Delete simulation result

#### Learning Endpoints
- `GET /suggestions` - Get dependency suggestions
- `GET /suggestions/{suggestion_id}` - Get specific suggestion
- `POST /suggestions/{suggestion_id}/approve` - Approve suggestion
- `POST /suggestions/{suggestion_id}/reject` - Reject suggestion
- `GET /learning/statistics` - Get learning statistics

### Error Handling

The API returns standard HTTP status codes:

- `200 OK` - Request successful
- `400 Bad Request` - Invalid request parameters
- `404 Not Found` - Resource not found
- `500 Internal Server Error` - Server error
- `503 Service Unavailable` - Service not available

Error responses include detailed error messages:
```json
{
  "detail": "Service web_server not found in registry"
}
```

## Troubleshooting

### Common Issues

#### 1. Service Not Found Errors
**Problem**: Getting 404 errors when trying to configure dependencies.
**Solution**: Ensure both services are registered in the service registry.
```bash
curl http://localhost:8097/api/v1/services
```

#### 2. Circular Dependency Errors
**Problem**: Configuration changes rejected due to circular dependencies.
**Solution**: Review the dependency graph and remove circular references.
```bash
curl http://localhost:8097/api/v1/dependencies/graph
```

#### 3. No Predictions Generated
**Problem**: Prediction endpoint returns empty results.
**Solution**: Ensure sufficient health data is available and confidence thresholds are appropriate.

#### 4. Simulation Takes Too Long
**Problem**: Simulations timeout or take excessive time.
**Solution**: Reduce the number of failed services or check for performance issues.

#### 5. Learning Suggestions Not Generated
**Problem**: No adaptive learning suggestions are generated.
**Solution**: Ensure sufficient interaction data is recorded and confidence thresholds are set appropriately.

### Performance Optimization

#### 1. Large Dependency Graphs
For systems with many services (>100):
- Use pagination for large result sets
- Consider filtering by service type or criticality
- Monitor memory usage during visualization generation

#### 2. Frequent Configuration Changes
- Batch configuration changes when possible
- Monitor backup directory size
- Consider archiving old configuration backups

#### 3. Prediction Performance
- Adjust confidence thresholds to reduce noise
- Limit historical data retention
- Monitor prediction engine memory usage

### Debugging

#### Enable Debug Logging
Set the log level to DEBUG in the health monitoring service configuration:
```bash
export LOG_LEVEL=debug
```

#### Check Service Health
Verify the health monitoring service is running properly:
```bash
curl http://localhost:8097/health
```

#### Validate Configuration
Check for configuration issues:
```bash
curl http://localhost:8097/api/v1/dependencies/config/summary
```

### Getting Help

1. **Check Logs**: Review the health monitoring service logs for error details
2. **Validate Input**: Ensure all API requests have valid parameters
3. **Test Connectivity**: Verify network connectivity to all services
4. **Review Documentation**: Check this documentation for usage examples
5. **Contact Support**: Reach out to the AURA development team for assistance

## Advanced Usage

### Custom Visualization Integration

The D3.js JSON output can be integrated into custom web applications:

```javascript
// Fetch dependency graph data
fetch('/api/v1/dependencies/graph/d3')
  .then(response => response.json())
  .then(data => {
    // Use data.nodes and data.links for D3.js visualization
    createDependencyVisualization(data);
  });
```

### Automated Monitoring Scripts

Create scripts to monitor system health:

```bash
#!/bin/bash
# Check for high-risk services
RISK_RESPONSE=$(curl -s http://localhost:8097/api/v1/dependencies/risk-assessment)
HIGH_RISK_COUNT=$(echo $RISK_RESPONSE | jq '.high_risk_services | length')

if [ $HIGH_RISK_COUNT -gt 0 ]; then
  echo "Warning: $HIGH_RISK_COUNT high-risk services detected"
  # Send alert or take action
fi
```

### Integration with CI/CD

Include dependency validation in your deployment pipeline:

```yaml
# Example GitHub Actions workflow
- name: Validate Dependencies
  run: |
    curl -f http://localhost:8097/api/v1/dependencies/graph/stats
    curl -f http://localhost:8097/api/v1/dependencies/risk-assessment
```

This documentation provides comprehensive guidance for using the AURA Dependency Manager Enhancements. For additional support or feature requests, please contact the AURA development team.