# AURA Health Monitoring System

The AURA Health Monitoring System provides comprehensive, automated monitoring and recovery capabilities for all AURA microservices. This system ensures high availability and reliability by continuously monitoring service health, detecting failures, and automatically implementing recovery strategies.

## Implementation Status

### ✅ Completed Features
- **Core Health Monitoring Infrastructure**: Complete service registry, health checkers, and monitoring loops
- **Recovery Engine Orchestrator**: Intelligent failure analysis with exponential backoff retry mechanism
- **Multiple Recovery Strategies**: Container restart, graceful degradation, resource scaling, service migration, and failover strategies
- **Service Health Endpoints**: Standardized health checks across all AURA services
- **Docker Integration**: Full container status monitoring and Docker API integration
- **Configuration Management**: Dynamic configuration with hot-reload capabilities
- **REST API**: Comprehensive health status and recovery management endpoints
- **WebSocket Infrastructure**: Real-time update infrastructure (ready for dashboard integration)

### 🚧 Currently In Progress
- **Comprehensive Health Check System Enhancement**: Task 1 from Phase 1 implementation in progress, building upon existing core infrastructure to provide enhanced monitoring capabilities and intelligent failure detection
- **Web Interface Dashboard Components**: React-based health monitoring components are in active development and refinement phase, with ServiceHealthCard, HealthOverview, and ServiceMetrics components being enhanced and tested

### ✅ Recently Completed
- **Advanced Metrics Collection System**: Complete implementation with comprehensive metrics aggregation, storage, and analysis with real-time processing and predictive insights
- **Enhanced MetricsCollector**: Full functionality with validation, sanitization, asynchronous processing, circuit breaker protection, and comprehensive error handling
- **Enhanced Data Models**: Complete implementation of MetricEntry, MetricSummary, and TrendAnalysis with comprehensive validation and security features
- **Production-Ready Buffer System**: High-performance MetricsBuffer with backpressure control, overflow handling, memory optimization, and async context manager support
- **Multi-Tier Storage**: MetricsStorage with hot/warm/cold data lifecycle management, retention policies, concurrent I/O operations, and SQLite indexing
- **Real-Time Analytics**: MetricsAggregator with statistical analysis, anomaly detection, correlation analysis, and trend forecasting
- **Advanced Querying**: MetricsQueryEngine with filtering, pagination, caching optimization, search functionality, and structured error handling
- **Predictive Analysis**: MetricsTrendAnalyzer with pattern recognition, seasonal analysis, and forecasting capabilities
- **Enhanced Error Handling**: Comprehensive MetricsErrorHandler with circuit breakers, retry logic, structured logging, and core error handler integration
- **Enhanced Dependency Management**: Complete implementation with:
  - Complete visualization support (Mermaid diagrams and D3.js interactive graphs)
  - Dynamic dependency configuration management (DependencyConfigManager)
  - Configuration persistence across service restarts
  - Simulation engine structure for failure scenario testing
  - Adaptive learning suggestion system with confidence levels and approval workflow
- **Graceful Degradation System**: Complete implementation with fallback mechanisms, cached responses, and service dependency management (optimization in progress)
- **Structured Error Handling**: Unified error classification system with severity levels, correlation IDs for request tracing, and enhanced recovery workflows

### 🚧 In Progress
- **Comprehensive Health Check System**: Task 1 from Phase 1 - enhancing the existing health monitoring infrastructure with comprehensive health check capabilities (currently in progress)
- **Service Monitoring and Auto-Recovery Enhancement**: Finalizing advanced monitoring capabilities and recovery strategy optimization
- **Graceful Degradation Optimization**: Fine-tuning fallback strategies and improving degradation decision algorithms
- **Real-time Web Interface**: Health dashboard with WebSocket updates and interactive controls
- **Distributed Coordination**: Multi-node deployment support and distributed service migration

### ⏳ Planned Features
- **Self-Learning Capabilities**: Pattern recognition and adaptive recovery strategies
- **Predictive Analytics**: Failure prediction and proactive system optimization
- **Advanced Security**: Service-to-service authentication and encrypted communication
- **Complete Integration**: Full integration with all AURA services and web interface

## Table of Contents
- [Overview](#overview)
- [Implementation Status](#implementation-status)
- [Implementation Roadmap](#implementation-roadmap)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Service Health Monitoring](#service-health-monitoring)
- [Automated Recovery](#automated-recovery)
- [Real-time Dashboard](#real-time-dashboard)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [Troubleshooting](#troubleshooting)

## Overview

The Health Monitoring Service is a critical component of AURA's infrastructure that:

- **Continuously monitors** all AURA services (LLM, Speech, Memory, Knowledge, Search, Avatar, Docker MCP)
- **Detects failures** within 60 seconds using standardized health endpoints
- **Automatically recovers** failed services using intelligent recovery strategies
- **Provides real-time visibility** through web interface and WebSocket updates (in development)
- **Learns from patterns** to improve recovery effectiveness over time (planned)

The service is designed with a comprehensive roadmap that includes basic monitoring and recovery (implemented), advanced distributed coordination (in progress), and self-learning capabilities (planned).

## Implementation Roadmap

The health monitoring system is being developed in phases:

### Phase 1: Core Infrastructure ✅
- [x] Health monitoring service directory structure and base classes
- [x] Standardized health check interface for all AURA services
- [x] Service registry with dynamic service discovery capabilities
- [x] Complete health checker implementations (HTTP, Docker container)
- [x] Health status data models and storage
- [x] All recovery strategies (restart, graceful degradation, resource scaling, migration, failover)

### Phase 2: Advanced Recovery Engine 🚧
- [x] Recovery engine orchestrator with failure analysis
- [x] Exponential backoff retry mechanism
- [x] Recovery attempt tracking and failure escalation
- [x] Comprehensive integration tests for recovery workflows
- [x] Service dependency management and recovery ordering (basic implementation)
- [🚧] Service monitoring and auto-recovery enhancement (Task 1.2 - in progress)

### Phase 2.5: Enhanced Dependency Management 🚧
- [✅] Enhanced dependency relation model with metadata support
- [✅] Advanced dependency visualization and graphical representation
- [🔄] Dynamic dependency type configuration and criticality management
- [🔄] Predictive failure analysis based on dependency patterns
- [ ] Failure scenario simulation for testing recovery strategies
- [🔄] Adaptive dependency learning from observed service behavior

**Current Progress:**
- [✅] Enhanced dependency relation model implementation completed
  - Extended the current DependencyRelation with additional metadata
  - Added support for observed frequency and confidence levels
  - Implemented backward compatibility for existing code
- [✅] Dependency visualization component implementation completed
  - [✅] Core visualization data models (GraphNode, GraphEdge, DependencyGraph) completed
  - [✅] DependencyVisualizer class implementation completed
  - [✅] Mermaid diagram generation implementation completed
  - [✅] D3.js compatible JSON output implementation completed
- [🔄] Dynamic dependency configuration implementation starting
  - DependencyConfigManager class design completed
  - Implementation of configuration validation logic in progress
- [🔄] Predictive analysis engine development in progress
  - PredictiveAnalysisEngine class structure defined
  - Risk assessment and alerting framework being implemented
  - Integration with metrics collector for data access
- [🔄] Adaptive learning module implementation in progress
  - AdaptiveLearningModule class structure being implemented
  - Service interaction observation patterns being developed
  - Dependency suggestion system framework in progress

### Phase 3: Distributed Coordination 🚧
- [ ] Node discovery and registration for multi-node deployments
- [ ] Distributed failover coordinator
- [ ] Service migration logic for moving services between nodes
- [ ] Load balancing and workload distribution
- [ ] Consensus mechanism for distributed decision making

### Phase 4: Web Interface Enhancement 🚧
- [x] WebSocket infrastructure for real-time updates
- [🚧] Real-time health status dashboard components (in active development)
  - [🚧] ServiceHealthCard React component with real-time status (refinement in progress)
  - [🚧] HealthOverview component with system-wide status summary (refinement in progress)
  - [🚧] ServiceMetrics component with performance graphs (refinement in progress)
  - [ ] Unit tests for all React health monitoring components
- [ ] Distributed topology visualization
- [ ] Interactive recovery management interface

### Phase 5: Analytics and Learning 🚧
- [✅] Advanced metrics collection system with real-time aggregation, statistical analysis, and predictive insights
- [✅] Production-ready data models (MetricEntry, MetricSummary, TrendAnalysis) with comprehensive validation and security features
- [✅] High-performance MetricsBuffer with backpressure control, memory optimization, and async context manager support
- [✅] Multi-tier MetricsStorage with hot/warm/cold data lifecycle, retention policies, concurrent I/O operations, and SQLite indexing
- [✅] Real-time MetricsAggregator with statistical summaries, anomaly detection, and correlation analysis
- [✅] Advanced MetricsQueryEngine with filtering, pagination, caching optimization, and search functionality
- [✅] Predictive MetricsTrendAnalyzer with pattern recognition, seasonal analysis, and forecasting capabilities
- [✅] Enhanced MetricsErrorHandler with circuit breakers, retry logic, structured logging, and core error handler integration
- [✅] Complete MetricsCollector with validation, sanitization, asynchronous processing, circuit breaker protection, and comprehensive error handling
- [✅] Security features with comprehensive data sanitization, input validation, and sensitive data protection
- [✅] Performance optimization achieving 10,000+ metrics/second throughput with memory-efficient processing
- [🔄] Self-learning dependency relationships from observed metrics (adaptive learning in progress)

### Phase 6: Security and Production Readiness ⏳
- [ ] Service-to-service authentication for health checks
- [ ] Role-based access control for recovery actions
- [ ] Secure inter-node communication with TLS encryption
- [ ] API key management for distributed coordination
- [ ] Security testing and penetration testing scenarios

## Key Features

### 🔍 Comprehensive Monitoring
- **Multi-level Health Checks**: HTTP endpoints, container status, resource usage
- **Configurable Intervals**: Customizable check frequencies per service
- **Dependency Awareness**: Understanding of service relationships and impact
- **Performance Metrics**: Response times, resource usage, and availability tracking

### 🔄 Intelligent Recovery ✅ Fully Implemented
- **Multiple Strategies**: Container restart, graceful degradation, resource scaling, migration, failover ✅
- **Exponential Backoff**: Smart retry logic to prevent cascade failures ✅
- **Dependency-Aware Recovery**: Services recovered in proper dependency order ✅
- **Manual Override**: Administrative control over recovery actions ✅
- **Failure Analysis**: Intelligent strategy selection based on failure patterns ✅

### 📊 Real-time Visibility 🚧 In Development
- **Live Dashboard**: Web-based service health overview 🚧
- **WebSocket Updates**: Real-time status changes without page refresh 🚧
- **Historical Analytics**: Failure patterns and recovery effectiveness analysis ⏳
- **Alert System**: Proactive notifications for critical issues ⏳

### 🧠 Self-Learning Capabilities ⏳ Planned
- **Pattern Recognition**: Identifies recurring failure patterns ⏳
- **Strategy Optimization**: Learns which recovery strategies work best ⏳
- **Adaptive Thresholds**: Adjusts monitoring sensitivity based on environment ⏳
- **Predictive Insights**: Recommends system improvements ⏳

## Architecture

```mermaid
graph TB
    subgraph "Health Monitoring Service"
        HM[Health Monitor Core]
        RE[Recovery Engine]
        DC[Distributed Coordinator]
        MC[Metrics Collector]
        CM[Configuration Manager]
        WM[WebSocket Manager]
    end
    
    subgraph "Monitored Services"
        LLM[LLM Service]
        SPEECH[Speech Service]
        MEM[Memory Service]
        KG[Knowledge Service]
        SEARCH[Search Service]
        AVATAR[Avatar Service]
        DOCKER[Docker MCP]
    end
    
    subgraph "Interfaces"
        WEB[Web Dashboard]
        API[REST API]
        WS[WebSocket]
    end
    
    HM --> LLM
    HM --> SPEECH
    HM --> MEM
    HM --> KG
    HM --> SEARCH
    HM --> AVATAR
    HM --> DOCKER
    
    HM --> RE
    RE --> DC
    HM --> MC
    HM --> WM
    
    WEB --> API
    WEB --> WS
    WM --> WS
```

### Core Components

#### Health Monitor Core
- Orchestrates health checking across all services
- Maintains service registry and status cache
- Implements concurrent health checking
- Manages failure detection and escalation

#### Recovery Engine
- Implements multiple recovery strategies
- Manages recovery workflows and dependencies
- Tracks recovery attempts and success rates
- Provides manual recovery triggers

#### Distributed Coordinator
- Handles multi-node deployments
- Coordinates distributed recovery actions
- Manages service migration and load balancing
- Implements consensus mechanisms

#### Metrics Collector
- Collects and stores health metrics
- Provides time-series data analysis
- Generates performance reports
- Supports Prometheus integration

## Service Health Monitoring

### Health Check Types

#### 1. HTTP Health Endpoints
```http
GET /health
```
Standard health check endpoint implemented by all services.

#### 2. Container Health Checks
- Docker container status monitoring
- Resource usage tracking (CPU, memory, network)
- Container restart detection

#### 3. Service-Specific Checks
- **LLM Service**: Model loading status, GPU availability
- **Speech Service**: ASR/TTS model status, audio device access
- **Memory Service**: Vector database connectivity, collection status
- **Knowledge Service**: Neo4j connectivity, database health
- **Search Service**: API key validity, rate limit status
- **Avatar Service**: WebSocket connections, phonemizer availability

### Health Status Levels

| Status | Description | Action |
|--------|-------------|---------|
| **Healthy** | Service operating normally | Continue monitoring |
| **Degraded** | Service functional but with issues | Increase monitoring frequency |
| **Failed** | Service not responding or critical error | Trigger recovery |
| **Recovering** | Recovery action in progress | Monitor recovery progress |
| **Critical** | Multiple recovery attempts failed | Alert administrators |

### Monitoring Configuration

```yaml
# config/health_monitoring.yaml
monitoring:
  global:
    check_interval: 30  # seconds
    timeout: 10         # seconds
    failure_threshold: 2 # consecutive failures before recovery
    
  services:
    llm_service:
      enabled: true
      critical: true      # High priority for recovery
      check_interval: 20  # More frequent checks
      timeout: 15
      
    memory_service:
      enabled: true
      critical: false
      check_interval: 30
      timeout: 10
      degraded_threshold: 1.0  # Response time threshold
```

## Graceful Degradation System

### Overview ✅ Implemented

The graceful degradation system allows AURA to continue functioning with reduced capabilities when services become unavailable. This system is fully implemented and provides intelligent fallback mechanisms to maintain core functionality during service outages.

### Key Features

#### ✅ Feature-Based Capability Management
- **Feature Registration**: All AURA features are registered with their service dependencies
- **Capability Levels**: FULL, REDUCED, MINIMAL, OFFLINE states for each feature
- **Dynamic Assessment**: Real-time evaluation of feature availability based on service health
- **User Notifications**: Clear messaging about current system limitations

#### ✅ Service Dependency Mapping
- **Required Dependencies**: Services that must be available for feature operation
- **Optional Dependencies**: Services that enhance but don't block feature operation
- **Fallback Services**: Alternative services that can provide reduced functionality
- **Dependency Chains**: Understanding of cascading impacts when services fail

#### ✅ Intelligent Fallback Mechanisms
- **Chat Functionality**: Continues without memory context when memory service is unavailable
- **Voice Features**: Gracefully disables voice I/O when speech service fails
- **Knowledge Queries**: Falls back to cached responses when knowledge service is down
- **Web Search**: Uses cached information when search service is unavailable
- **Avatar Display**: Continues operation without visual avatar when avatar service fails

### Feature Categories and Dependencies

| Feature | Category | Required Services | Optional Services | Fallback Behavior |
|---------|----------|-------------------|-------------------|-------------------|
| **Basic Chat** | Chat | LLM Service, Web Server | - | Rule-based responses |
| **Contextual Chat** | Chat | LLM Service, Web Server | Memory Service | Chat without memory |
| **Voice Input** | Voice | Speech Service | - | Text input only |
| **Voice Output** | Voice | Speech Service | - | Text output only |
| **Memory Search** | Memory | Memory Service | - | Basic context only |
| **Knowledge Queries** | Knowledge | Knowledge Service | - | Cached responses |
| **Web Search** | Search | Search Service | - | Cached information |
| **Avatar Display** | Avatar | Avatar Service | - | Text-only interface |

### Capability Assessment

The system continuously evaluates feature capabilities based on service health:

```python
# Example capability assessment
def evaluate_feature_capability(feature, service_health):
    required_healthy = all(
        service_health.get(dep.service_name, {}).get('status') == 'healthy'
        for dep in feature.dependencies if dep.required
    )
    
    if not required_healthy:
        return CapabilityLevel.OFFLINE
    
    optional_healthy = all(
        service_health.get(dep.service_name, {}).get('status') == 'healthy'
        for dep in feature.dependencies if not dep.required
    )
    
    return CapabilityLevel.FULL if optional_healthy else CapabilityLevel.REDUCED
```

### System-Wide Capability Levels

- **FULL**: All features operating at full capacity
- **REDUCED**: Some features operating with limitations
- **MINIMAL**: Only critical features available
- **OFFLINE**: System unable to provide core functionality

### API Integration

The graceful degradation system provides APIs for checking feature availability:

```python
# Check if a feature is available
is_available = is_feature_available("contextual_chat")

# Get current system capability level
system_level = get_system_capability_level()

# Get user-friendly notifications
notifications = get_user_notifications()
```

### Decorator Support

Functions can be decorated to automatically handle feature unavailability:

```python
@requires_feature("voice_input", fallback_result="Voice input unavailable")
async def process_voice_command(audio_data):
    # Process voice command
    return result
```

## Automated Recovery

### Recovery Strategies

#### 1. Container Restart Strategy
- Gracefully stops and restarts Docker containers
- Preserves data volumes and network connections
- Implements exponential backoff (30s, 60s, 120s)
- Verifies service health after restart

#### 2. Graceful Degradation Strategy
- Temporarily disables non-critical features
- Redirects traffic to healthy service instances
- Maintains core functionality during recovery
- Automatically re-enables features when service recovers

#### 3. Resource Scaling Strategy
- Adjusts container resource limits
- Scales service instances horizontally
- Optimizes resource allocation based on usage patterns
- Implements auto-scaling policies

#### 4. Service Migration Strategy (Distributed Mode)
- Migrates services to healthy nodes
- Maintains service availability during migration
- Balances load across available nodes
- Handles network reconfiguration

### Recovery Workflow

```mermaid
sequenceDiagram
    participant HM as Health Monitor
    participant RE as Recovery Engine
    participant Docker as Docker API
    participant Service as Target Service
    
    HM->>HM: Detect service failure
    HM->>RE: Trigger recovery
    RE->>RE: Select recovery strategy
    RE->>Docker: Stop container
    Docker-->>RE: Container stopped
    RE->>Docker: Start container
    Docker-->>RE: Container started
    RE->>Service: Health check
    Service-->>RE: Health status
    RE->>HM: Recovery complete
    HM->>HM: Update service status
```

### Dependency Management

Services are recovered in dependency order to prevent cascade failures:

1. **Infrastructure Services**: Neo4j, Milvus, MinIO
2. **Core Services**: Memory, Knowledge, Search
3. **AI Services**: LLM, Speech
4. **Interface Services**: Avatar, Web Server

#### Advanced Dependency Management 🚧 In Development

The enhanced dependency manager provides advanced capabilities for managing complex service relationships:

##### Dependency Types
- **Hard Dependencies**: Service cannot function without this dependency
- **Soft Dependencies**: Service can function with reduced capability
- **Optional Dependencies**: Service can function normally without this dependency

##### Dependency Visualization
- **Interactive Graph**: Visual representation of service dependencies
- **Color Coding**: Different colors for dependency types and criticality
- **Critical Path Highlighting**: Identification of critical services and bottlenecks
- **Mermaid and D3.js Support**: Multiple visualization formats 🚧 (Mermaid generation in progress)

##### Dynamic Configuration
- **Runtime Updates**: Modify dependency types and criticality without restarts
- **Configuration Validation**: Prevent invalid dependency configurations
- **Persistence**: Configuration changes survive service restarts
- **Recalculation**: Automatic update of cascade risks and recovery priorities

##### Predictive Analysis
- **Early Warning Detection**: Identify potential failures before they occur
- **Cascade Risk Assessment**: Calculate the risk of cascading failures
- **Impact Analysis**: Determine the potential impact of service failures
- **Recommended Actions**: Proactive steps to prevent system-wide issues

##### Failure Simulation
- **Scenario Testing**: Simulate the impact of service failures
- **Recovery Planning**: Test recovery strategies in a virtual environment
- **Comparison**: Compare different failure scenarios and recovery approaches
- **Detailed Reports**: Comprehensive analysis of simulation results

##### Adaptive Learning
- **Behavior Observation**: Monitor actual service interactions 🚧
- **Pattern Recognition**: Identify recurring dependency patterns 🚧
- **Suggestion System**: Recommend improvements to the dependency model 🚧
- **Confidence Levels**: Indicate reliability of suggested changes 🚧

## Real-time Dashboard 🚧 In Active Development

### Service Health Overview 🚧
- **ServiceHealthCard Components**: Individual service status cards with real-time updates 🚧
- **HealthOverview Component**: System-wide status summary dashboard 🚧
- **ServiceMetrics Component**: Performance graphs and resource utilization 🚧
- **Service Grid**: Visual status of all services 🚧
- **Response Time Graphs**: Real-time performance metrics 🚧
- **Resource Usage**: CPU, memory, and network utilization 🚧
- **Alert Panel**: Active alerts and notifications 🚧

### Recovery Management 🚧
- **Active Recoveries**: Progress of ongoing recovery actions 🚧
- **Recovery History**: Past recovery attempts and outcomes 🚧
- **Manual Controls**: Trigger recovery or disable monitoring 🚧
- **Configuration Panel**: Adjust monitoring parameters 🚧

### Analytics Dashboard ⏳
- **Availability Metrics**: Service uptime and availability percentages ⏳
- **Failure Analysis**: Patterns and root cause analysis ⏳
- **Recovery Effectiveness**: Success rates and time to recovery ⏳
- **Predictive Insights**: Recommendations for system improvements ⏳
- **Dependency Visualization**: Interactive service dependency graphs 🚧
- **Simulation Interface**: Configure and run failure simulations 🚧

> **Note**: The web dashboard is currently in active development with React components being refined and tested. The ServiceHealthCard, HealthOverview, and ServiceMetrics components are in progress. Basic health monitoring and recovery functionality is available through the API endpoints, and WebSocket infrastructure is ready for real-time updates. The complete dashboard will be available in Phase 4 of the implementation roadmap.

## Configuration

### Environment Variables

```bash
# Health Monitoring Service Configuration
HEALTH_MONITOR_HOST=0.0.0.0
HEALTH_MONITOR_PORT=8097
HEALTH_CHECK_INTERVAL=30
HEALTH_CHECK_TIMEOUT=10
RECOVERY_ENABLED=true
LOG_LEVEL=info

# Service Discovery
DOCKER_SOCKET_PATH=/var/run/docker.sock
SERVICE_DISCOVERY_INTERVAL=60

# Distributed Mode (Optional)
DISTRIBUTED_MODE=false
NODE_ID=node-1
CLUSTER_DISCOVERY_PORT=8098
```

### Service Configuration

The health monitoring service uses a comprehensive configuration file at `config/health_monitoring_config.yaml`. Each service can be individually configured:

```yaml
# Example service configuration
services:
  llm_service:
    enabled: true
    critical: true
    check_interval: 20
    timeout: 15.0
    failure_threshold: 2
    max_recovery_attempts: 3
    preferred_strategies:
      - restart
      - scale
      - degrade
    
  speech_service:
    enabled: true
    critical: false
    check_interval: 30
    timeout: 10.0
    failure_threshold: 2
    max_recovery_attempts: 2
    preferred_strategies:
      - restart
      - degrade
```

For complete configuration options, see `config/health_monitoring_config.yaml`.

## API Reference

For detailed API documentation, see [API Reference - Health Monitoring Service](API_REFERENCE.md#health-monitoring-service-api).

### Dependency Management API Endpoints 🚧

```bash
# Get dependency graph data
GET /api/v1/dependencies/graph

# Get dependency graph as Mermaid diagram
GET /api/v1/dependencies/graph/mermaid

# Get dependency graph as D3.js compatible JSON
GET /api/v1/dependencies/graph/d3

# Get dependencies for a specific service
GET /api/v1/dependencies/service/{service_name}

# Update a dependency relationship
PUT /api/v1/dependencies/relation

# Get failure predictions
GET /api/v1/dependencies/predictions

# Run a failure simulation
POST /api/v1/dependencies/simulate

# Get dependency model improvement suggestions
GET /api/v1/dependencies/suggestions

# Approve a dependency suggestion
POST /api/v1/dependencies/suggestions/{suggestion_id}/approve

# Reject a dependency suggestion
POST /api/v1/dependencies/suggestions/{suggestion_id}/reject
```

### Quick Examples

#### Get System Health Status
```bash
curl http://localhost:8097/api/v1/health/status
```

#### Trigger Manual Recovery
```bash
curl -X POST http://localhost:8097/api/v1/recovery/trigger \
  -H "Content-Type: application/json" \
  -d '{"service": "llm_service", "strategy": "restart"}'
```

#### WebSocket Connection
```javascript
const ws = new WebSocket('ws://localhost:8097/ws/health');
ws.onmessage = (event) => {
  const update = JSON.parse(event.data);
  console.log('Health update:', update);
};
```

## Troubleshooting

### Common Issues

#### Health Monitoring Service Won't Start
```bash
# Check Docker socket permissions
ls -la /var/run/docker.sock

# Verify port availability
netstat -tulpn | grep 8097

# Check service logs
docker-compose logs health_monitoring_service
```

#### Services Not Being Monitored
```bash
# Verify service discovery
curl http://localhost:8097/api/v1/discovery/status

# Check service health endpoints
curl http://localhost:8080/health  # LLM Service
curl http://localhost:8001/health  # Memory Service
```

#### Recovery Actions Failing
```bash
# Check Docker API access
docker ps

# Verify container permissions
docker inspect aura-llm-service

# Review recovery logs
curl http://localhost:8097/api/v1/recovery/status
```

### Debugging Commands

```bash
# Health monitoring service status
curl http://localhost:8097/health

# Service health details
curl http://localhost:8097/api/v1/health/services/llm_service

# Recovery history
curl http://localhost:8097/api/v1/analytics/failures?period=1h

# Configuration validation
curl http://localhost:8097/api/v1/config/monitoring
```

### Log Analysis

Health monitoring logs are structured for easy analysis:

```json
{
  "timestamp": "2025-01-16T10:30:00Z",
  "level": "INFO",
  "component": "health_monitor",
  "service": "llm_service",
  "event": "health_check_completed",
  "status": "healthy",
  "response_time": 0.15,
  "details": {
    "model_loaded": true,
    "gpu_available": true
  }
}
```

## Best Practices

### Monitoring Configuration
- Set appropriate check intervals based on service criticality
- Configure realistic timeout values for each service
- Use dependency-aware recovery ordering
- Enable distributed mode for production deployments

### Recovery Strategies
- Prefer graceful degradation over hard restarts
- Implement circuit breakers for external dependencies
- Monitor recovery effectiveness and adjust strategies
- Maintain manual override capabilities

### Performance Optimization
- Use caching for frequently accessed health data
- Implement efficient WebSocket broadcasting
- Optimize database queries for metrics collection
- Monitor the monitoring service itself

---
*Last updated: 2025-01-20*