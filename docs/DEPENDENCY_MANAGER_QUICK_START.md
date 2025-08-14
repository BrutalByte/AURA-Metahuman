# AURA Dependency Manager - Quick Start Guide

## 🚀 Get Started in 5 Minutes

This guide will help you quickly start using the AURA Dependency Manager Enhancements.

## Prerequisites

- AURA Health Monitoring Service running on `localhost:8097`
- Basic understanding of REST APIs
- `curl` or similar HTTP client

## Step 1: Verify Service is Running

```bash
curl http://localhost:8097/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "health_monitoring_service"
}
```

## Step 2: View Current Dependencies

```bash
curl http://localhost:8097/api/v1/dependencies/graph
```

This returns the complete dependency graph showing all services and their relationships.

## Step 3: Generate a Visual Diagram

```bash
curl http://localhost:8097/api/v1/dependencies/graph/mermaid
```

Copy the returned Mermaid diagram code and paste it into any Mermaid-compatible viewer (like GitHub, GitLab, or [Mermaid Live Editor](https://mermaid.live/)). *Note: Mermaid diagram generation is currently in progress.*

## Step 4: Check System Health Predictions

```bash
curl http://localhost:8097/api/v1/dependencies/predictions
```

This shows any active failure predictions for your services.

## Step 5: Run Your First Simulation

```bash
curl -X POST http://localhost:8097/api/v1/dependencies/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "failed_services": ["database"],
    "scenario_name": "my_first_simulation"
  }'
```

This simulates what happens if your database service fails.

## Step 6: View Simulation Results

```bash
# Basic simulation results
curl http://localhost:8097/api/v1/dependencies/simulations/my_first_simulation

# Detailed report with comprehensive analysis
curl http://localhost:8097/api/v1/dependencies/simulations/my_first_simulation/report
```

The detailed simulation report includes:
- Which services would be affected
- How failures would cascade
- Recovery strategies and timelines
- Actionable recommendations
- Comprehensive metrics and analysis

## Common Use Cases

### 🔍 Troubleshooting a Service Issue

1. **Check dependencies of the problematic service:**
   ```bash
   curl http://localhost:8097/api/v1/dependencies/service/your_service_name
   ```

2. **Look for failure predictions:**
   ```bash
   curl http://localhost:8097/api/v1/dependencies/predictions/your_service_name
   ```

3. **Get risk assessment:**
   ```bash
   curl http://localhost:8097/api/v1/dependencies/risk-assessment
   ```

### ⚙️ Adding a New Service Dependency

```bash
curl -X POST http://localhost:8097/api/v1/dependencies/relation \
  -H "Content-Type: application/json" \
  -d '{
    "dependent": "web_server",
    "dependency": "new_service",
    "dependency_type": "soft",
    "criticality": 0.6
  }'
```

### 🧪 Testing Disaster Scenarios

```bash
curl -X POST http://localhost:8097/api/v1/dependencies/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "failed_services": ["database", "cache", "auth_service"],
    "scenario_name": "disaster_scenario"
  }'
```

### 🤖 Reviewing AI Suggestions

```bash
# Get suggestions
curl http://localhost:8097/api/v1/dependencies/suggestions

# Approve a suggestion (replace {id} with actual suggestion ID)
curl -X POST http://localhost:8097/api/v1/dependencies/suggestions/{id}/approve
```

## Key Concepts

### Dependency Types
- **hard**: Service cannot function without this dependency
- **soft**: Service can function with reduced capability
- **optional**: Service can function normally without this dependency

### Criticality Levels
- **0.8-1.0**: High criticality (🔴)
- **0.5-0.7**: Medium criticality (🟠)
- **0.0-0.4**: Low criticality (🟢)

### Prediction Confidence
- **0.8-1.0**: Take immediate action
- **0.6-0.7**: Plan preventive measures
- **0.4-0.5**: Monitor closely

## Next Steps

1. **Read the full documentation**: [DEPENDENCY_MANAGER_ENHANCEMENTS.md](DEPENDENCY_MANAGER_ENHANCEMENTS.md)
2. **Set up monitoring**: Create scripts to regularly check predictions and risk assessments
3. **Plan disaster recovery**: Use simulations to create comprehensive disaster recovery plans
4. **Optimize your system**: Use adaptive learning suggestions to improve your dependency model

## Need Help?

- Check the [troubleshooting section](DEPENDENCY_MANAGER_ENHANCEMENTS.md#troubleshooting) in the full documentation
- Review the [API reference](DEPENDENCY_MANAGER_ENHANCEMENTS.md#api-reference) for detailed endpoint information
- Contact the AURA development team for support

## Example Workflow

Here's a complete workflow for managing dependencies:

```bash
# 1. Check current system status
curl http://localhost:8097/api/v1/dependencies/risk-assessment

# 2. View dependency graph
curl http://localhost:8097/api/v1/dependencies/graph/mermaid

# 3. Run a simulation
curl -X POST http://localhost:8097/api/v1/dependencies/simulate \
  -H "Content-Type: application/json" \
  -d '{"failed_services": ["critical_service"], "scenario_name": "test"}'

# 4. Get recommendations
curl http://localhost:8097/api/v1/dependencies/recommendations

# 5. Check for AI suggestions
curl http://localhost:8097/api/v1/dependencies/suggestions

# 6. Apply configuration changes if needed
curl -X PUT http://localhost:8097/api/v1/dependencies/relation \
  -H "Content-Type: application/json" \
  -d '{
    "dependent": "service_a",
    "dependency": "service_b",
    "dependency_type": "soft",
    "criticality": 0.7
  }'
```

You're now ready to use the AURA Dependency Manager Enhancements! 🎉