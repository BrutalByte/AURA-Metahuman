# AURA Developer Guide

This comprehensive guide covers how to extend, customize, and contribute to the AURA system. Whether you're building plugins, adding new services, or contributing to the core platform, this guide will help you get started.

## Table of Contents

- [Overview](#overview)
- [Development Environment Setup](#development-environment-setup)
- [Architecture Deep Dive](#architecture-deep-dive)
- [Adding New Services](#adding-new-services)
- [Extending Existing Services](#extending-existing-services)
- [Plugin Development](#plugin-development)
- [Frontend Customization](#frontend-customization)
- [API Development](#api-development)
- [Testing and Quality Assurance](#testing-and-quality-assurance)
- [Contributing Guidelines](#contributing-guidelines)
- [Deployment and Distribution](#deployment-and-distribution)

## Overview

AURA is designed with extensibility in mind. The system provides multiple extension points:

- **Service Extensions**: Add new microservices to the ecosystem
- **Plugin System**: Extend functionality through the plugin framework
- **API Extensions**: Add new endpoints and capabilities
- **Frontend Components**: Create custom UI components
- **Model Integration**: Add support for new AI models
- **Data Connectors**: Integrate with external data sources

### Current Development Priority 🚧

**AURA is currently undergoing critical security and infrastructure improvements.** Before contributing new features, please review the [Development Status](DEVELOPMENT_STATUS.md) document for current priorities:

1. **Test Framework Fixes**: Resolving duplicate test suite issues
2. **Security Component Integration**: Integrating new validation and authentication systems
3. **Database Migration**: Updating authentication systems to use new database managers
4. **Missing Service Implementations**: Completing referenced but unimplemented service classes

Contributors are encouraged to focus on these critical issues before adding new functionality.

### Development Philosophy

AURA follows these core principles:

- **Modularity**: Each component should have a single, well-defined responsibility
- **Testability**: All code should be thoroughly tested with unit and integration tests
- **Documentation**: Code should be self-documenting with comprehensive docstrings
- **Performance**: Optimize for both development velocity and runtime performance
- **Security**: Follow security best practices and validate all inputs
- **Privacy**: Ensure user data remains local and secure

## Development Environment Setup

### Prerequisites

- Python 3.10+
- Node.js 18+
- Docker and Docker Compose
- Git with LFS support
- IDE with Python and TypeScript support (VS Code recommended)

### Setting Up the Development Environment

```bash
# Clone the repository
git clone https://github.com/your-org/aura.git
cd aura

# Set up Python development environment
python -m venv .venv_dev
source .venv_dev/bin/activate  # Linux/macOS
# or .venv_dev\Scripts\activate  # Windows

# Install development dependencies
pip install -r requirements-dev.txt

# Set up pre-commit hooks
pre-commit install

# Set up Node.js environment
cd aura_web_ui
npm install
npm run dev  # Start development server
cd ..

# Start development services
docker-compose -f docker-compose.dev.yml up -d
```

### Development Tools

#### Recommended VS Code Extensions

```json
{
  "recommendations": [
    "ms-python.python",
    "ms-python.black-formatter",
    "ms-python.flake8",
    "ms-python.mypy-type-checker",
    "bradlc.vscode-tailwindcss",
    "esbenp.prettier-vscode",
    "ms-vscode.vscode-typescript-next"
  ]
}
```

#### Code Quality Tools

- **Black**: Code formatting
- **Flake8**: Linting
- **MyPy**: Type checking
- **Pytest**: Testing framework
- **Pre-commit**: Git hooks for quality checks

## Architecture Deep Dive

### Service Architecture

AURA uses a microservices architecture with the following patterns:

#### Service Structure

Each service follows this standard structure:

```
services/[service_name]/
├── main.py                 # Service entry point
├── Dockerfile             # Container definition
├── requirements.txt       # Python dependencies
├── config/               # Configuration files
├── api/                  # API endpoints
├── core/                 # Business logic
├── models/               # Data models
├── tests/                # Test files
└── README.md             # Service documentation
```

#### Service Communication

Services communicate using:

1. **gRPC**: High-performance, type-safe communication
2. **HTTP REST**: Simple request/response operations
3. **Message Queues**: Asynchronous event processing (future)

#### Example Service Implementation

```python
# services/example_service/main.py
import asyncio
import logging
from fastapi import FastAPI
from core.service_base import ServiceBase
from api.routes import router

class ExampleService(ServiceBase):
    def __init__(self):
        super().__init__("example_service")
        self.app = FastAPI(title="Example Service")
        self.app.include_router(router)
    
    async def initialize(self):
        """Initialize service-specific components."""
        await super().initialize()
        # Add service-specific initialization
        
    async def health_check(self):
        """Service health check."""
        return {"status": "healthy", "service": "example_service"}

if __name__ == "__main__":
    service = ExampleService()
    asyncio.run(service.run())
```

### Data Models

AURA uses Pydantic for data validation and serialization:

```python
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class ServiceRequest(BaseModel):
    """Base request model for all services."""
    request_id: str = Field(..., description="Unique request identifier")
    timestamp: datetime = Field(default_factory=datetime.now)
    user_id: Optional[str] = None
    metadata: dict = Field(default_factory=dict)

class ServiceResponse(BaseModel):
    """Base response model for all services."""
    request_id: str
    status: str = Field(..., description="Response status")
    data: dict = Field(default_factory=dict)
    error: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)
```

## Adding New Services

### Step 1: Create Service Structure

```bash
# Create service directory
mkdir services/my_new_service
cd services/my_new_service

# Create basic structure
mkdir -p {api,core,models,tests,config}
touch main.py Dockerfile requirements.txt README.md
```

### Step 2: Implement Service Base

```python
# services/my_new_service/main.py
from core.service_base import ServiceBase
from fastapi import FastAPI
from api.routes import router

class MyNewService(ServiceBase):
    def __init__(self):
        super().__init__("my_new_service")
        self.app = FastAPI(title="My New Service")
        self.app.include_router(router)
        
    async def initialize(self):
        await super().initialize()
        # Service-specific initialization
        
    async def cleanup(self):
        await super().cleanup()
        # Service-specific cleanup
```

### Step 3: Define API Endpoints

```python
# services/my_new_service/api/routes.py
from fastapi import APIRouter, HTTPException
from models.requests import MyServiceRequest
from models.responses import MyServiceResponse
from core.business_logic import MyServiceLogic

router = APIRouter()
logic = MyServiceLogic()

@router.post("/process", response_model=MyServiceResponse)
async def process_request(request: MyServiceRequest):
    try:
        result = await logic.process(request)
        return MyServiceResponse(
            request_id=request.request_id,
            status="success",
            data=result
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

### Step 4: Add to Docker Compose

```yaml
# Add to docker-compose.yml
my_new_service:
  build: ./services/my_new_service
  ports:
    - "8098:8000"
  environment:
    - SERVICE_NAME=my_new_service
    - LOG_LEVEL=INFO
  depends_on:
    - health_monitoring_service
  networks:
    - aura_network
```

### Step 5: Register with Health Monitoring

```python
# In your service initialization
from core.health_client import HealthClient

class MyNewService(ServiceBase):
    async def initialize(self):
        await super().initialize()
        
        # Register with health monitoring
        self.health_client = HealthClient("my_new_service")
        await self.health_client.register()
```

## Extending Existing Services

### Adding New Endpoints

```python
# services/existing_service/api/new_endpoints.py
from fastapi import APIRouter
from core.existing_logic import ExistingLogic

router = APIRouter(prefix="/v2", tags=["new_features"])
logic = ExistingLogic()

@router.post("/new_feature")
async def new_feature(request: NewFeatureRequest):
    return await logic.handle_new_feature(request)

# Add to main router
# services/existing_service/api/routes.py
from .new_endpoints import router as new_router
main_router.include_router(new_router)
```

### Adding New Business Logic

```python
# services/existing_service/core/new_feature.py
from typing import Dict, Any
from .base_logic import BaseLogic

class NewFeatureLogic(BaseLogic):
    async def process_new_feature(self, data: Dict[str, Any]) -> Dict[str, Any]:
        # Implement new business logic
        result = await self.complex_processing(data)
        return {"processed_data": result}
        
    async def complex_processing(self, data: Dict[str, Any]) -> Any:
        # Complex processing logic
        pass
```

## Plugin Development

For detailed plugin development, see [PLUGIN_DEVELOPMENT.md](PLUGIN_DEVELOPMENT.md).

### Quick Plugin Example

```python
# plugins/weather_plugin.py
from core.plugin_base import AuraPlugin
from typing import Dict, Any

class WeatherPlugin(AuraPlugin):
    name = "weather"
    description = "Get weather information"
    version = "1.0.0"
    
    async def execute(self, command: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if command == "get_weather":
            location = args.get("location", "current")
            weather_data = await self.fetch_weather(location)
            return {"weather": weather_data}
    
    async def fetch_weather(self, location: str) -> Dict[str, Any]:
        # Implement weather API call
        pass
```

## Frontend Customization

### Adding New React Components

```typescript
// aura_web_ui/src/components/MyNewComponent.tsx
import React, { useState, useEffect } from 'react';
import { useAuraAPI } from '../hooks/useAuraAPI';

interface MyNewComponentProps {
  title: string;
  onUpdate?: (data: any) => void;
}

export const MyNewComponent: React.FC<MyNewComponentProps> = ({ 
  title, 
  onUpdate 
}) => {
  const [data, setData] = useState(null);
  const { apiCall } = useAuraAPI();
  
  useEffect(() => {
    const fetchData = async () => {
      const result = await apiCall('/api/my-endpoint');
      setData(result);
      onUpdate?.(result);
    };
    
    fetchData();
  }, []);
  
  return (
    <div className="my-new-component">
      <h2>{title}</h2>
      {data && <div>{JSON.stringify(data)}</div>}
    </div>
  );
};
```

### Adding New Pages

```typescript
// aura_web_ui/src/pages/MyNewPage.tsx
import React from 'react';
import { Layout } from '../components/Layout';
import { MyNewComponent } from '../components/MyNewComponent';

export const MyNewPage: React.FC = () => {
  return (
    <Layout title="My New Page">
      <MyNewComponent 
        title="My Feature"
        onUpdate={(data) => console.log('Updated:', data)}
      />
    </Layout>
  );
};

// Add to router
// aura_web_ui/src/App.tsx
import { MyNewPage } from './pages/MyNewPage';

// In your router configuration
<Route path="/my-new-page" element={<MyNewPage />} />
```

### Custom Hooks

```typescript
// aura_web_ui/src/hooks/useMyFeature.ts
import { useState, useEffect } from 'react';
import { useAuraAPI } from './useAuraAPI';

export const useMyFeature = (config: any) => {
  const [state, setState] = useState(null);
  const [loading, setLoading] = useState(false);
  const { apiCall } = useAuraAPI();
  
  const executeFeature = async (params: any) => {
    setLoading(true);
    try {
      const result = await apiCall('/api/my-feature', {
        method: 'POST',
        body: JSON.stringify(params)
      });
      setState(result);
      return result;
    } finally {
      setLoading(false);
    }
  };
  
  return { state, loading, executeFeature };
};
```

## API Development

### RESTful API Guidelines

1. **Use proper HTTP methods**:
   - GET: Retrieve data
   - POST: Create new resources
   - PUT: Update existing resources
   - DELETE: Remove resources

2. **Follow consistent URL patterns**:
   ```
   GET    /api/v1/resources          # List resources
   GET    /api/v1/resources/{id}     # Get specific resource
   POST   /api/v1/resources          # Create resource
   PUT    /api/v1/resources/{id}     # Update resource
   DELETE /api/v1/resources/{id}     # Delete resource
   ```

3. **Use proper status codes**:
   - 200: Success
   - 201: Created
   - 400: Bad Request
   - 401: Unauthorized
   - 404: Not Found
   - 500: Internal Server Error

### API Versioning

```python
from fastapi import APIRouter

# Version 1 API
v1_router = APIRouter(prefix="/api/v1", tags=["v1"])

@v1_router.get("/users")
async def get_users_v1():
    return {"version": "1.0", "users": []}

# Version 2 API with breaking changes
v2_router = APIRouter(prefix="/api/v2", tags=["v2"])

@v2_router.get("/users")
async def get_users_v2():
    return {"version": "2.0", "data": {"users": []}}
```

### Error Handling

```python
from fastapi import HTTPException
from typing import Dict, Any

class APIError(Exception):
    def __init__(self, status_code: int, detail: str, error_code: str = None):
        self.status_code = status_code
        self.detail = detail
        self.error_code = error_code

async def handle_api_error(request, exc: APIError):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.error_code,
                "message": exc.detail,
                "timestamp": datetime.now().isoformat()
            }
        }
    )
```

## Testing and Quality Assurance

### Unit Testing

```python
# tests/test_my_service.py
import pytest
from unittest.mock import AsyncMock, patch
from services.my_service.core.logic import MyServiceLogic

class TestMyServiceLogic:
    @pytest.fixture
    def logic(self):
        return MyServiceLogic()
    
    @pytest.mark.asyncio
    async def test_process_data(self, logic):
        # Arrange
        test_data = {"input": "test"}
        expected_output = {"processed": "test"}
        
        # Act
        result = await logic.process_data(test_data)
        
        # Assert
        assert result == expected_output
    
    @pytest.mark.asyncio
    async def test_process_data_with_error(self, logic):
        # Test error handling
        with pytest.raises(ValueError):
            await logic.process_data(None)
```

### Integration Testing

```python
# tests/integration/test_service_integration.py
import pytest
from httpx import AsyncClient
from services.my_service.main import app

@pytest.mark.asyncio
async def test_service_endpoint():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/api/process", json={"data": "test"})
        assert response.status_code == 200
        assert response.json()["status"] == "success"
```

### Frontend Testing

```typescript
// aura_web_ui/src/components/__tests__/MyComponent.test.tsx
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { MyComponent } from '../MyComponent';

describe('MyComponent', () => {
  test('renders correctly', () => {
    render(<MyComponent title="Test" />);
    expect(screen.getByText('Test')).toBeInTheDocument();
  });
  
  test('handles click events', () => {
    const handleClick = jest.fn();
    render(<MyComponent title="Test" onClick={handleClick} />);
    
    fireEvent.click(screen.getByRole('button'));
    expect(handleClick).toHaveBeenCalled();
  });
});
```

## Contributing Guidelines

### Code Style

1. **Python**: Follow PEP 8, use Black for formatting
2. **TypeScript**: Use Prettier, follow React best practices
3. **Documentation**: Write comprehensive docstrings and comments
4. **Type Hints**: Use type hints for all Python functions

### Git Workflow

```bash
# Create feature branch
git checkout -b feature/my-new-feature

# Make changes and commit
git add .
git commit -m "feat: add new feature"

# Push and create pull request
git push origin feature/my-new-feature
```

### Commit Message Format

```
type(scope): description

[optional body]

[optional footer]
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`

### Pull Request Process

1. Create feature branch from `main`
2. Implement changes with tests
3. Update documentation
4. Run quality checks: `pre-commit run --all-files`
5. Create pull request with detailed description
6. Address review feedback
7. Merge after approval

## Deployment and Distribution

### Building Docker Images

```bash
# Build specific service
docker build -t aura/my-service:latest services/my_service/

# Build all services
docker-compose build

# Push to registry
docker tag aura/my-service:latest registry.example.com/aura/my-service:latest
docker push registry.example.com/aura/my-service:latest
```

### Environment Configuration

```yaml
# config/production.yml
services:
  my_service:
    replicas: 3
    resources:
      limits:
        memory: 1G
        cpus: '0.5'
    environment:
      - LOG_LEVEL=WARNING
      - CACHE_SIZE=1000
```

### Monitoring and Observability

```python
# Add metrics to your service
from prometheus_client import Counter, Histogram, generate_latest

REQUEST_COUNT = Counter('requests_total', 'Total requests', ['method', 'endpoint'])
REQUEST_DURATION = Histogram('request_duration_seconds', 'Request duration')

@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    duration = time.time() - start_time
    
    REQUEST_COUNT.labels(method=request.method, endpoint=request.url.path).inc()
    REQUEST_DURATION.observe(duration)
    
    return response

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type="text/plain")
```

## Best Practices

### Performance

1. **Use async/await** for I/O operations
2. **Implement caching** for expensive operations
3. **Use connection pooling** for database connections
4. **Profile and optimize** critical paths
5. **Monitor resource usage** in production

### Security

1. **Validate all inputs** using Pydantic models
2. **Use parameterized queries** to prevent SQL injection
3. **Implement rate limiting** for public APIs
4. **Log security events** for monitoring
5. **Keep dependencies updated** for security patches

### Maintainability

1. **Write comprehensive tests** with good coverage
2. **Document all public APIs** with examples
3. **Use meaningful variable names** and comments
4. **Keep functions small** and focused
5. **Refactor regularly** to reduce technical debt

### Scalability

1. **Design for horizontal scaling** from the start
2. **Use message queues** for async processing
3. **Implement circuit breakers** for external dependencies
4. **Cache frequently accessed data**
5. **Monitor and optimize** database queries

## Resources

- [AURA API Reference](API_REFERENCE.md)
- [Architecture Documentation](ARCHITECTURE.md)
- [Plugin Development Guide](PLUGIN_DEVELOPMENT.md)
- [Troubleshooting Guide](TROUBLESHOOTING.md)
- [Contributing Guidelines](../CONTRIBUTING.md)

## Getting Help

- **Discord**: [Join our developer community](https://discord.gg/aura-dev)
- **GitHub Issues**: [Report bugs or request features](https://github.com/your-org/aura/issues)
- **Documentation**: [Browse all documentation](https://docs.aura-ai.dev)
- **Email**: [Contact the development team](mailto:dev@aura-ai.dev)

---

Happy coding! 🚀