# Dependency Manager Enhancements - Developer Guide

## Overview

This guide provides comprehensive documentation for developers working with the enhanced Dependency Manager in AURA. The enhanced system provides advanced capabilities for dependency visualization, dynamic configuration, predictive failure analysis, failure simulation, and adaptive dependency learning.

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [API Endpoints](#api-endpoints)
3. [Data Models](#data-models)
4. [Core Components](#core-components)
5. [Frontend Components](#frontend-components)
6. [Development Setup](#development-setup)
7. [Testing](#testing)
8. [Contributing](#contributing)
9. [Troubleshooting](#troubleshooting)

## Architecture Overview

The enhanced Dependency Manager follows a modular architecture with the following components:

```mermaid
graph TD
    A[Core Dependency Manager] --> B[Dependency Visualizer]
    A --> C[Configuration Manager]
    A --> D[Predictive Analysis Engine]
    A --> E[Simulation Engine]
    A --> F[Adaptive Learning Module]
    
    B --> G[Visualization API]
    C --> H[Config Validation]
    D --> I[Alert Generator]
    E --> J[Simulation Reports]
    F --> K[Dependency Suggestions]
    
    L[Service Registry] --> A
    M[Metrics Collector] --> D
    M --> F
    N[Health Monitor] --> D
    N --> F
```

### Component Responsibilities

- **Core Dependency Manager**: Manages dependency relationships and provides basic impact analysis
- **Dependency Visualizer**: Generates visual representations of the dependency graph
- **Configuration Manager**: Handles dynamic dependency configuration
- **Predictive Analysis Engine**: Analyzes patterns and predicts potential failures
- **Simulation Engine**: Simulates failure scenarios and their impacts
- **Adaptive Learning Module**: Monitors behavior and suggests dependency improvements

## API Endpoints

### Dependency Graph Endpoints

#### GET /api/v1/dependencies/graph
Returns the complete dependency graph data for visualization.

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
      "metadata": {}
    }
  ],
  "edges": [
    {
      "source": "dependent_service",
      "target": "dependency_service",
      "dependency_type": "HARD|SOFT|OPTIONAL",
      "criticality": 0.9,
      "metadata": {}
    }
  ]
}
```

#### GET /api/v1/dependencies/graph/mermaid
Returns a Mermaid.js compatible diagram string.

**Response:**
```json
{
  "diagram": "graph TD\n    A[Service A] --> B[Service B]\n    B --> C[Service C]"
}
```

#### GET /api/v1/dependencies/graph/d3
Returns D3.js compatible JSON for interactive visualizations.

**Response:**
```json
{
  "nodes": [...],
  "links": [...],
  "metadata": {
    "layout": "force",
    "colors": {...}
  }
}
```

### Configuration Endpoints

#### GET /api/v1/dependencies/service/{service_name}
Get dependencies for a specific service.

**Response:**
```json
{
  "service_name": "llm_service",
  "dependencies": [
    {
      "dependency": "memory_service",
      "type": "HARD",
      "criticality": 0.9,
      "fallback_strategy": "circuit_breaker"
    }
  ],
  "dependents": [
    {
      "dependent": "chat_service",
      "type": "HARD",
      "criticality": 0.8
    }
  ]
}
```

#### PUT /api/v1/dependencies/relation
Update a dependency relationship.

**Request:**
```json
{
  "dependent": "service_a",
  "dependency": "service_b",
  "dependency_type": "HARD|SOFT|OPTIONAL",
  "criticality": 0.8,
  "fallback_strategy": "circuit_breaker",
  "timeout_seconds": 30.0
}
```

**Response:**
```json
{
  "success": true,
  "message": "Dependency relationship updated successfully",
  "validation_warnings": []
}
```

### Prediction Endpoints

#### GET /api/v1/dependencies/predictions
Get failure predictions based on current system state.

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
        "error_rate_increase": 0.3
      },
      "recommended_actions": [
        "Scale up resources",
        "Enable circuit breaker"
      ],
      "prediction_time": "2024-01-01T12:00:00Z"
    }
  ]
}
```

#### GET /api/v1/dependencies/risk-assessment
Get overall system risk assessment.

**Response:**
```json
{
  "timestamp": "2024-01-01T12:00:00Z",
  "overall_risk": 0.6,
  "risk_level": "high|medium|low",
  "service_risk_scores": {
    "llm_service": 0.8,
    "memory_service": 0.4
  },
  "high_risk_services": ["llm_service"],
  "critical_dependencies": [
    {
      "dependent": "memory_service",
      "dependency": "llm_service",
      "criticality": 0.9
    }
  ],
  "active_predictions": 3
}
```

### Simulation Endpoints

#### POST /api/v1/dependencies/simulate
Run a failure simulation.

**Request:**
```json
{
  "scenario_name": "Database Failure Test",
  "failed_services": ["memory_service", "knowledge_service"],
  "simulation_parameters": {
    "cascade_depth": 5,
    "time_limit": 300
  }
}
```

**Response:**
```json
{
  "scenario_name": "Database Failure Test",
  "failed_services": ["memory_service"],
  "affected_services": {
    "llm_service": "degraded",
    "knowledge_service": "critical"
  },
  "cascade_path": [
    ["memory_service"],
    ["llm_service", "knowledge_service"]
  ],
  "recovery_plan": {
    "steps": [...],
    "estimated_total_time": 120
  },
  "metrics": {
    "total_affected_services": 3,
    "cascade_depth": 2,
    "impact_score": 0.75
  },
  "simulation_time": "2024-01-01T12:00:00Z"
}
```

#### GET /api/v1/dependencies/simulations
Get list of previous simulation results.

**Response:**
```json
{
  "simulations": [
    {
      "scenario_name": "Database Failure Test",
      "simulation_time": "2024-01-01T12:00:00Z",
      "summary": {
        "failed_services": 1,
        "affected_services": 3,
        "impact_score": 0.75
      }
    }
  ]
}
```

### Suggestion Endpoints

#### GET /api/v1/dependencies/suggestions
Get dependency model improvement suggestions.

**Response:**
```json
{
  "suggestions": [
    {
      "suggestion_id": "uuid-123",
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
        "interaction_frequency": 0.3
      },
      "action": "modify",
      "status": "pending"
    }
  ]
}
```

#### POST /api/v1/dependencies/suggestions/{suggestion_id}/approve
Approve a dependency suggestion.

**Response:**
```json
{
  "success": true,
  "message": "Suggestion approved and applied",
  "applied_changes": {
    "dependent": "service_a",
    "dependency": "service_b",
    "old_type": "HARD",
    "new_type": "SOFT"
  }
}
```

## Data Models

### Core Models

#### EnhancedDependencyRelation
```python
@dataclass
class EnhancedDependencyRelation:
    dependent: str
    dependency: str
    dependency_type: DependencyTypeEnum
    criticality: float  # 0.0 to 1.0
    fallback_strategy: Optional[str] = None
    timeout_seconds: Optional[float] = None
    observed_frequency: float = 0.0
    confidence_level: float = 1.0
    last_updated: Optional[datetime] = None
    suggested_changes: List[Dict[str, Any]] = field(default_factory=list)
```

#### GraphNode
```python
@dataclass
class GraphNode:
    id: str
    label: str
    type: str
    criticality: float
    status: ServiceStatusEnum
    metadata: Dict[str, Any] = field(default_factory=dict)
```

#### GraphEdge
```python
@dataclass
class GraphEdge:
    source: str
    target: str
    dependency_type: DependencyTypeEnum
    criticality: float
    metadata: Dict[str, Any] = field(default_factory=dict)
```

### Prediction Models

#### FailurePrediction
```python
@dataclass
class FailurePrediction:
    service_name: str
    probability: float  # 0.0 to 1.0
    confidence: float  # 0.0 to 1.0
    time_frame: str
    potential_impact: ImpactLevelEnum
    affected_services: List[str]
    evidence: Dict[str, Any]
    recommended_actions: List[str]
```

#### SimulationResult
```python
@dataclass
class SimulationResult:
    scenario_name: str
    failed_services: List[str]
    affected_services: Dict[str, ImpactLevelEnum]
    cascade_path: List[List[str]]
    recovery_plan: RecoveryPlan
    metrics: Dict[str, Any]
```

#### DependencySuggestion
```python
@dataclass
class DependencySuggestion:
    suggestion_id: str
    dependent: str
    dependency: str
    current_type: Optional[DependencyTypeEnum]
    suggested_type: Optional[DependencyTypeEnum]
    current_criticality: Optional[float]
    suggested_criticality: Optional[float]
    confidence: float
    evidence: Dict[str, Any]
    action: str  # "add", "remove", "modify"
    status: str  # "pending", "approved", "rejected"
```

## Core Components

### DependencyManager

The main class that orchestrates all dependency management functionality.

```python
class DependencyManager:
    def __init__(self, service_registry: IServiceRegistry, 
                 metrics_collector: IMetricsCollector):
        self.service_registry = service_registry
        self.metrics_collector = metrics_collector
        self.visualizer = DependencyVisualizer(self)
        self.config_manager = DependencyConfigManager(self)
        self.prediction_engine = PredictiveAnalysisEngine(self, metrics_collector)
        self.simulation_engine = SimulationEngine(self)
        self.learning_module = AdaptiveLearningModule(self, metrics_collector)
    
    async def get_dependency_graph(self) -> Dict[str, Any]:
        """Get complete dependency graph for visualization."""
        pass
    
    async def update_dependency_relation(self, dependent: str, dependency: str, 
                                      relation_type: DependencyTypeEnum, 
                                      criticality: float) -> bool:
        """Update a dependency relationship configuration."""
        pass
```

### DependencyVisualizer

Handles generation of dependency graph visualizations.

```python
class DependencyVisualizer:
    def __init__(self, dependency_manager: DependencyManager):
        self.dependency_manager = dependency_manager
    
    async def generate_graph_data(self) -> Dict[str, Any]:
        """Generate graph data structure for visualization."""
        # Implementation details...
        pass
    
    async def generate_mermaid_diagram(self) -> str:
        """Generate Mermaid.js compatible diagram."""
        # Implementation details...
        pass
    
    async def generate_d3_json(self) -> Dict[str, Any]:
        """Generate D3.js compatible JSON."""
        # Implementation details...
        pass
```

### PredictiveAnalysisEngine

Analyzes dependency patterns and predicts potential failures.

```python
class PredictiveAnalysisEngine:
    def __init__(self, dependency_manager: DependencyManager, 
                 metrics_collector: IMetricsCollector):
        self.dependency_manager = dependency_manager
        self.metrics_collector = metrics_collector
        self.prediction_models = {}
    
    async def analyze_service_health(self, service_name: str) -> Dict[str, Any]:
        """Analyze service health and identify warning signs."""
        # Implementation details...
        pass
    
    async def predict_cascade_failures(self, service_name: str) -> Dict[str, Any]:
        """Predict potential cascade failures."""
        # Implementation details...
        pass
```

### SimulationEngine

Simulates failure scenarios and their impacts.

```python
class SimulationEngine:
    def __init__(self, dependency_manager: DependencyManager):
        self.dependency_manager = dependency_manager
    
    async def simulate_service_failure(self, simulation_model: Dict[str, Any], 
                                    failed_services: List[str]) -> Dict[str, Any]:
        """Simulate the impact of specified service failures."""
        # Implementation details...
        pass
    
    async def generate_simulation_report(self, simulation_result: Dict[str, Any]) -> Dict[str, Any]:
        """Generate detailed report from simulation results."""
        # Implementation details...
        pass
```

## Frontend Components

### DependencyManagementDashboard

Main dashboard component that orchestrates all dependency management features.

```typescript
interface DependencyManagementDashboardProps {
  healthMonitoringServiceUrl?: string;
}

const DependencyManagementDashboard: React.FC<DependencyManagementDashboardProps> = ({
  healthMonitoringServiceUrl = DEFAULT_HEALTH_MONITORING_URL
}) => {
  const [activeTab, setActiveTab] = useState<TabId>('visualization');
  const { graphData, loading, error, refetch } = useDependencyData(healthMonitoringServiceUrl);
  
  // Component implementation...
};
```

### DependencyGraphVisualization

Interactive D3.js-based dependency graph visualization.

```typescript
interface DependencyGraphVisualizationProps {
  data: GraphData;
  width: number;
  height: number;
  onNodeClick?: (node: GraphNode) => void;
  onLinkClick?: (link: GraphLink) => void;
  highlightCriticalPaths?: boolean;
}

const DependencyGraphVisualization: React.FC<DependencyGraphVisualizationProps> = ({
  data, width, height, onNodeClick, onLinkClick, highlightCriticalPaths = false
}) => {
  // D3.js visualization implementation...
};
```

### PredictionPanel

Interface for viewing failure predictions and risk assessments.

```typescript
interface PredictionPanelProps {
  healthMonitoringServiceUrl: string;
}

const PredictionPanel: React.FC<PredictionPanelProps> = ({
  healthMonitoringServiceUrl
}) => {
  const [predictions, setPredictions] = useState<FailurePrediction[]>([]);
  const [riskAssessment, setRiskAssessment] = useState<RiskAssessment | null>(null);
  const [activeView, setActiveView] = useState<string>('predictions');
  
  // Component implementation...
};
```

### SimulationPanel

Interface for running failure simulations and viewing results.

```typescript
interface SimulationPanelProps {
  healthMonitoringServiceUrl: string;
}

const SimulationPanel: React.FC<SimulationPanelProps> = ({
  healthMonitoringServiceUrl
}) => {
  const [simulations, setSimulations] = useState<SimulationResult[]>([]);
  const [selectedSimulation, setSelectedSimulation] = useState<SimulationResult | null>(null);
  const [showRunForm, setShowRunForm] = useState<boolean>(false);
  
  // Component implementation...
};
```

## Development Setup

### Prerequisites

- Python 3.10+
- Node.js 16+
- Docker and Docker Compose
- Git

### Backend Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd aura
```

2. Create virtual environment:
```bash
python -m venv .venv_aura
source .venv_aura/bin/activate  # Linux/macOS
.venv_aura\Scripts\activate.bat  # Windows
```

3. Install dependencies:
```bash
pip install -r requirements-desktop.txt
```

4. Start services:
```bash
docker-compose up -d
```

### Frontend Setup

1. Navigate to web UI directory:
```bash
cd aura_web_ui
```

2. Install dependencies:
```bash
npm install
```

3. Start development server:
```bash
npm run dev
```

### Environment Configuration

Create a `.env` file with the following variables:

```env
# Health Monitoring Service
HEALTH_MONITORING_SERVICE_URL=http://localhost:8097

# Database Configuration
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password

# Metrics Configuration
METRICS_RETENTION_DAYS=30
PREDICTION_CONFIDENCE_THRESHOLD=0.7

# Feature Toggles
ENABLE_DEPENDENCY_VISUALIZATION=true
ENABLE_FAILURE_PREDICTION=true
ENABLE_SIMULATION_ENGINE=true
ENABLE_ADAPTIVE_LEARNING=true
```

## Testing

### Running Tests

#### Backend Tests
```bash
# Run all tests
python scripts/run_tests.py --all

# Run specific test categories
python scripts/run_tests.py --unit
python scripts/run_tests.py --integration
python scripts/run_tests.py --performance
```

#### Frontend Tests
```bash
cd aura_web_ui

# Run all tests
npm test

# Run tests in watch mode
npm test -- --watch

# Run tests with coverage
npm test -- --coverage
```

### Test Structure

#### Backend Test Organization
```
tests/
├── unit/
│   ├── test_dependency_manager.py
│   ├── test_dependency_visualizer.py
│   ├── test_prediction_engine.py
│   ├── test_simulation_engine.py
│   └── test_adaptive_learning.py
├── integration/
│   ├── test_api_endpoints.py
│   ├── test_component_interactions.py
│   └── test_end_to_end_workflows.py
└── performance/
    ├── test_visualization_performance.py
    └── test_simulation_performance.py
```

#### Frontend Test Organization
```
src/components/dependency_management/__tests__/
├── DependencyGraphVisualization.test.tsx
├── DependencyConfigurationPanel.test.tsx
├── PredictionPanel.test.tsx
├── SimulationPanel.test.tsx
└── SuggestionPanel.test.tsx
```

### Writing Tests

#### Backend Test Example
```python
@pytest.mark.asyncio
async def test_dependency_visualization():
    """Test dependency graph visualization generation."""
    # Setup
    dependency_manager = create_test_dependency_manager()
    visualizer = DependencyVisualizer(dependency_manager)
    
    # Execute
    graph_data = await visualizer.generate_graph_data()
    
    # Verify
    assert len(graph_data["nodes"]) > 0
    assert len(graph_data["edges"]) > 0
    assert any(node["criticality"] > 0.8 for node in graph_data["nodes"])
```

#### Frontend Test Example
```typescript
describe('PredictionPanel', () => {
  it('displays predictions correctly', async () => {
    mockFetch.mockResolvedValueOnce({ 
      ok: true, 
      json: async () => ({ predictions: mockPredictions }) 
    });

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      expect(screen.getByText('llm_service')).toBeInTheDocument();
      expect(screen.getByText('75% probability')).toBeInTheDocument();
    });
  });
});
```

## Contributing

### Code Style

#### Python
- Follow PEP 8 style guidelines
- Use type hints for all function parameters and return values
- Use docstrings for all public methods
- Maximum line length: 100 characters

#### TypeScript/React
- Use TypeScript strict mode
- Follow React functional component patterns
- Use CSS modules for styling
- Prefer hooks over class components

### Commit Guidelines

Use conventional commit format:
```
type(scope): description

[optional body]

[optional footer]
```

Types:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes
- `refactor`: Code refactoring
- `test`: Test additions or modifications
- `chore`: Build process or auxiliary tool changes

### Pull Request Process

1. Create a feature branch from `main`
2. Make your changes with appropriate tests
3. Ensure all tests pass
4. Update documentation if needed
5. Submit pull request with clear description
6. Address review feedback

### Code Review Checklist

- [ ] Code follows style guidelines
- [ ] All tests pass
- [ ] New functionality has tests
- [ ] Documentation is updated
- [ ] No breaking changes without migration path
- [ ] Performance impact considered
- [ ] Security implications reviewed

## Troubleshooting

### Common Issues

#### Backend Issues

**Issue**: Dependency graph visualization not loading
```
Error: Failed to fetch dependency graph data
```

**Solution**: 
1. Check if health monitoring service is running
2. Verify database connectivity
3. Check service registry for registered services

**Issue**: Predictions not generating
```
Error: Insufficient data for prediction analysis
```

**Solution**:
1. Ensure metrics collector is gathering data
2. Wait for sufficient historical data (minimum 24 hours)
3. Check prediction confidence threshold settings

**Issue**: Simulation fails with timeout
```
Error: Simulation exceeded maximum execution time
```

**Solution**:
1. Reduce simulation complexity (fewer services)
2. Increase timeout limits in configuration
3. Check for circular dependencies

#### Frontend Issues

**Issue**: Components not rendering
```
Error: Cannot read property 'map' of undefined
```

**Solution**:
1. Check API endpoint responses
2. Verify data structure matches expected format
3. Add proper loading states and error handling

**Issue**: D3.js visualization performance issues
```
Warning: Slow rendering with large datasets
```

**Solution**:
1. Implement data pagination
2. Use canvas rendering for large graphs
3. Add zoom and filter controls

### Debugging

#### Backend Debugging
```python
import logging

# Enable debug logging
logging.basicConfig(level=logging.DEBUG)

# Add debug statements
logger = logging.getLogger(__name__)
logger.debug(f"Processing dependency graph with {len(nodes)} nodes")
```

#### Frontend Debugging
```typescript
// Enable React DevTools
// Add console logging for debugging
console.log('Graph data:', graphData);

// Use browser network tab to inspect API calls
// Check Redux DevTools for state changes
```

### Performance Optimization

#### Backend Optimization
- Use database indexes for dependency queries
- Implement caching for frequently accessed data
- Use async/await for non-blocking operations
- Profile code with cProfile for bottlenecks

#### Frontend Optimization
- Use React.memo for expensive components
- Implement virtual scrolling for large lists
- Debounce user input events
- Use Web Workers for heavy computations

### Monitoring and Logging

#### Backend Monitoring
```python
# Add metrics collection
from prometheus_client import Counter, Histogram

prediction_requests = Counter('prediction_requests_total', 'Total prediction requests')
simulation_duration = Histogram('simulation_duration_seconds', 'Simulation execution time')

@simulation_duration.time()
async def run_simulation(self, scenario):
    prediction_requests.inc()
    # Simulation logic...
```

#### Frontend Monitoring
```typescript
// Add error boundary for crash reporting
// Use performance API for timing metrics
// Implement user analytics for feature usage

const performanceObserver = new PerformanceObserver((list) => {
  list.getEntries().forEach((entry) => {
    console.log(`${entry.name}: ${entry.duration}ms`);
  });
});
```

## Additional Resources

### Documentation Links
- [AURA Architecture Overview](../architecture.md)
- [API Reference](../api-reference.md)
- [Deployment Guide](../deployment.md)
- [User Guide](../user-guide.md)

### External Resources
- [D3.js Documentation](https://d3js.org/)
- [React Testing Library](https://testing-library.com/docs/react-testing-library/intro/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Neo4j Python Driver](https://neo4j.com/docs/python-manual/current/)

### Community
- [GitHub Issues](https://github.com/aura/issues)
- [Discord Community](https://discord.gg/aura)
- [Developer Forum](https://forum.aura.dev)

---

For additional support or questions, please refer to the community resources or create an issue in the GitHub repository.