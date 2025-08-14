# AURA Developer Guide

## Getting Started

This guide helps developers understand, extend, and customize AURA for their specific needs.

## Development Environment Setup

### Prerequisites

- **Python 3.10+**: Core runtime
- **Node.js 18+**: Web UI development
- **Docker & Docker Compose**: Container orchestration
- **Git**: Version control
- **NVIDIA GPU** (optional): For optimal LLM performance

### Quick Setup

```bash
# Clone the repository
git clone https://github.com/aura/aura.git
cd aura

# Run one-click setup
./scripts/one_click_setup.sh  # Linux/macOS
# or
scripts\one_click_setup.bat   # Windows

# Start development environment
docker-compose -f docker-compose.dev.yml up -d
```

### Manual Setup

```bash
# Create Python virtual environment
python -m venv .venv_aura
source .venv_aura/bin/activate  # Linux/macOS
# or
.venv_aura\Scripts\activate.bat  # Windows

# Install Python dependencies
pip install -r requirements-dev.txt

# Install Node.js dependencies
cd aura_web_ui
npm install
cd ..

# Setup environment variables
cp .env.example .env
# Edit .env with your configuration

# Initialize databases
python scripts/init_databases.py

# Start services
docker-compose up -d
```

## Project Structure

```
AURA/
├── services/                 # Microservices
│   ├── aura_web_server/     # API Gateway & Web Server
│   ├── llm_service/         # LLM Inference
│   ├── speech_service/      # Speech Recognition & TTS
│   ├── memory_service/      # Semantic Memory
│   ├── knowledge_service/   # Knowledge Graph
│   ├── search_service/      # Web Search
│   ├── security/            # Authentication & Security
│   ├── configuration/       # Configuration Management
│   └── common/              # Shared utilities
├── aura_web_ui/             # React Web Interface
├── core_modules/            # Shared Python modules
├── config/                  # Service configurations
├── scripts/                 # Development & deployment scripts
├── tests/                   # Test suites
├── docs/                    # Documentation
├── models/                  # AI model storage
└── docker-compose.yml       # Service orchestration
```

## Creating a New Service

### 1. Service Structure

```bash
# Create service directory
mkdir services/my_new_service
cd services/my_new_service

# Create basic files
touch main.py
touch Dockerfile
touch requirements.txt
touch README.md
touch test_my_new_service.py
```

### 2. Service Template

```python
# services/my_new_service/main.py
#!/usr/bin/env python3
"""
My New Service for AURA
Description of what this service does
"""

import asyncio
import logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from typing import Dict, Any, Optional

# Import AURA common modules
from ..common.error_handling import get_error_handler, with_error_handling
from ..common.health_check import HealthChecker
from ..common.metrics import MetricsCollector

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MyNewService:
    """My new service implementation."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.running = False
        
        # Initialize error handling
        self.error_handler = get_error_handler("my_new_service")
        
        # Initialize health checker
        self.health_checker = HealthChecker("my_new_service")
        
        # Initialize metrics
        self.metrics = MetricsCollector("my_new_service")
        
        logger.info("My new service initialized")
    
    async def start(self):
        """Start the service."""
        if self.running:
            return
        
        self.running = True
        logger.info("Starting my new service")
        
        # Initialize service components
        await self._initialize_components()
        
        logger.info("My new service started successfully")
    
    async def stop(self):
        """Stop the service."""
        if not self.running:
            return
        
        self.running = False
        logger.info("Stopping my new service")
        
        # Cleanup resources
        await self._cleanup_resources()
        
        logger.info("My new service stopped")
    
    async def _initialize_components(self):
        """Initialize service components."""
        # Add your initialization logic here
        pass
    
    async def _cleanup_resources(self):
        """Cleanup service resources."""
        # Add your cleanup logic here
        pass
    
    @with_error_handling("my_new_service", "process_request")
    async def process_request(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a request."""
        # Add your business logic here
        result = {
            "status": "success",
            "data": data,
            "processed_at": "2024-01-15T10:30:00Z"
        }
        
        # Record metrics
        self.metrics.record_request("process_request", success=True)
        
        return result
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get service health status."""
        return {
            "status": "healthy" if self.running else "stopped",
            "service": "my_new_service",
            "version": "1.0.0",
            "uptime": self.health_checker.get_uptime(),
            "metrics": self.metrics.get_summary()
        }

# FastAPI application
app = FastAPI(
    title="My New Service",
    description="Description of my new service",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global service instance
service = None

@app.on_event("startup")
async def startup_event():
    """Initialize service on startup."""
    global service
    config = {
        # Add your configuration here
    }
    service = MyNewService(config)
    await service.start()

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    global service
    if service:
        await service.stop()

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    if not service:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    return service.get_health_status()

@app.post("/api/v1/process")
async def process_endpoint(data: Dict[str, Any]):
    """Main processing endpoint."""
    if not service:
        raise HTTPException(status_code=503, detail="Service not available")
    
    try:
        result = await service.process_request(data)
        return result
    except Exception as e:
        logger.error(f"Processing error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        reload=True,
        log_level="info"
    )
```

### 3. Dockerfile

```dockerfile
# services/my_new_service/Dockerfile
FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy service code
COPY . .

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# Run the service
CMD ["python", "main.py"]
```

### 4. Add to Docker Compose

```yaml
# Add to docker-compose.yml
services:
  my-new-service:
    build: ./services/my_new_service
    ports:
      - "8080:8080"
    environment:
      - SERVICE_NAME=my_new_service
      - LOG_LEVEL=INFO
    depends_on:
      - redis
    networks:
      - aura-network
    restart: unless-stopped
```

## Extending Existing Services

### Adding New LLM Models

```python
# services/llm_service/models/my_custom_model.py
from .base_model import BaseLLMModel

class MyCustomModel(BaseLLMModel):
    """Custom LLM model implementation."""
    
    def __init__(self, model_path: str, config: Dict[str, Any]):
        super().__init__(model_path, config)
        self.model_name = "my-custom-model"
    
    async def load_model(self):
        """Load the custom model."""
        # Implement model loading logic
        pass
    
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text from prompt."""
        # Implement generation logic
        pass
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get model information."""
        return {
            "name": self.model_name,
            "type": "custom",
            "parameters": "7B",
            "context_length": 4096
        }

# Register the model
from ..model_registry import register_model
register_model("my-custom-model", MyCustomModel)
```

### Adding New Memory Types

```python
# services/memory_service/memory_types/my_memory_type.py
from .base_memory import BaseMemoryType

class MyMemoryType(BaseMemoryType):
    """Custom memory type implementation."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.memory_type = "my_memory_type"
    
    async def store(self, content: str, metadata: Dict[str, Any]) -> str:
        """Store memory with custom logic."""
        # Implement custom storage logic
        pass
    
    async def retrieve(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Retrieve memories with custom logic."""
        # Implement custom retrieval logic
        pass
```

## Web UI Development

### Adding New Components

```jsx
// aura_web_ui/src/components/MyNewComponent.jsx
import React, { useState, useEffect } from 'react';
import { useAuraAPI } from '../hooks/useAuraAPI';

const MyNewComponent = ({ data }) => {
  const [state, setState] = useState(null);
  const { apiCall, loading, error } = useAuraAPI();
  
  useEffect(() => {
    const fetchData = async () => {
      try {
        const result = await apiCall('/api/v1/my-endpoint', {
          method: 'POST',
          body: JSON.stringify(data)
        });
        setState(result);
      } catch (err) {
        console.error('Error fetching data:', err);
      }
    };
    
    fetchData();
  }, [data]);
  
  if (loading) return <div>Loading...</div>;
  if (error) return <div>Error: {error.message}</div>;
  
  return (
    <div className="my-new-component">
      <h2>My New Component</h2>
      {state && (
        <div>
          <pre>{JSON.stringify(state, null, 2)}</pre>
        </div>
      )}
    </div>
  );
};

export default MyNewComponent;
```

### Adding New Pages

```jsx
// aura_web_ui/src/pages/MyNewPage.jsx
import React from 'react';
import { Layout } from '../components/Layout';
import MyNewComponent from '../components/MyNewComponent';

const MyNewPage = () => {
  return (
    <Layout title="My New Page">
      <div className="container mx-auto px-4 py-8">
        <h1 className="text-3xl font-bold mb-6">My New Page</h1>
        <MyNewComponent data={{ example: 'data' }} />
      </div>
    </Layout>
  );
};

export default MyNewPage;
```

## Configuration Management

### Adding New Configuration Templates

```python
# services/configuration/templates/my_service_template.py
from ..advanced_config_manager import ConfigTemplate, ConfigValidationRule

def create_my_service_template():
    """Create configuration template for my service."""
    return ConfigTemplate(
        name="my_service",
        description="Configuration for my custom service",
        schema={
            "type": "object",
            "properties": {
                "enabled": {"type": "boolean"},
                "port": {"type": "integer", "minimum": 1024, "maximum": 65535},
                "host": {"type": "string"},
                "timeout": {"type": "number", "minimum": 0},
                "features": {
                    "type": "object",
                    "properties": {
                        "feature_a": {"type": "boolean"},
                        "feature_b": {"type": "string"}
                    }
                }
            },
            "required": ["enabled", "port", "host"]
        },
        default_values={
            "enabled": True,
            "port": 8080,
            "host": "0.0.0.0",
            "timeout": 30.0,
            "features": {
                "feature_a": True,
                "feature_b": "default"
            }
        },
        required_fields=["enabled", "port", "host"],
        validation_rules=[
            ConfigValidationRule(
                path="port",
                validator=lambda x: 1024 <= x <= 65535,
                message="Port must be between 1024 and 65535"
            ),
            ConfigValidationRule(
                path="timeout",
                validator=lambda x: x > 0,
                message="Timeout must be positive"
            )
        ]
    )
```

## Testing

### Unit Tests

```python
# tests/test_my_new_service.py
import pytest
import asyncio
from services.my_new_service.main import MyNewService

@pytest.fixture
async def service():
    """Create service instance for testing."""
    config = {
        "test_mode": True
    }
    service = MyNewService(config)
    await service.start()
    yield service
    await service.stop()

@pytest.mark.asyncio
async def test_process_request(service):
    """Test request processing."""
    test_data = {"test": "data"}
    result = await service.process_request(test_data)
    
    assert result["status"] == "success"
    assert result["data"] == test_data
    assert "processed_at" in result

@pytest.mark.asyncio
async def test_health_status(service):
    """Test health status."""
    health = service.get_health_status()
    
    assert health["status"] == "healthy"
    assert health["service"] == "my_new_service"
    assert "uptime" in health
```

### Integration Tests

```python
# tests/integration/test_service_integration.py
import pytest
import aiohttp
import asyncio

@pytest.mark.asyncio
async def test_service_communication():
    """Test communication between services."""
    async with aiohttp.ClientSession() as session:
        # Test service A
        async with session.post(
            "http://localhost:8080/api/v1/process",
            json={"test": "data"}
        ) as response:
            assert response.status == 200
            result_a = await response.json()
        
        # Test service B with result from A
        async with session.post(
            "http://localhost:8081/api/v1/process",
            json=result_a
        ) as response:
            assert response.status == 200
            result_b = await response.json()
        
        assert result_b["status"] == "success"
```

## Debugging

### Logging Configuration

```python
# config/logging.yaml
version: 1
disable_existing_loggers: false

formatters:
  standard:
    format: '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
  detailed:
    format: '%(asctime)s [%(levelname)s] %(name)s:%(lineno)d: %(message)s'

handlers:
  console:
    class: logging.StreamHandler
    level: INFO
    formatter: standard
    stream: ext://sys.stdout
  
  file:
    class: logging.handlers.RotatingFileHandler
    level: DEBUG
    formatter: detailed
    filename: logs/aura.log
    maxBytes: 10485760  # 10MB
    backupCount: 5

loggers:
  aura:
    level: DEBUG
    handlers: [console, file]
    propagate: false
  
  my_new_service:
    level: DEBUG
    handlers: [console, file]
    propagate: false

root:
  level: INFO
  handlers: [console]
```

### Debug Mode

```bash
# Enable debug mode
export AURA_DEBUG=true
export AURA_LOG_LEVEL=DEBUG

# Start with debugging
python -m debugpy --listen 5678 --wait-for-client services/my_new_service/main.py
```

## Performance Optimization

### Profiling

```python
# Add profiling to your service
import cProfile
import pstats
from functools import wraps

def profile_function(func):
    """Decorator to profile function performance."""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        profiler = cProfile.Profile()
        profiler.enable()
        
        try:
            result = await func(*args, **kwargs)
            return result
        finally:
            profiler.disable()
            stats = pstats.Stats(profiler)
            stats.sort_stats('cumulative')
            stats.print_stats(10)  # Top 10 functions
    
    return wrapper

# Use the decorator
@profile_function
async def my_expensive_function():
    # Your code here
    pass
```

### Memory Optimization

```python
# Memory usage monitoring
import psutil
import gc

def monitor_memory():
    """Monitor memory usage."""
    process = psutil.Process()
    memory_info = process.memory_info()
    
    print(f"RSS: {memory_info.rss / 1024 / 1024:.2f} MB")
    print(f"VMS: {memory_info.vms / 1024 / 1024:.2f} MB")
    print(f"Memory percent: {process.memory_percent():.2f}%")
    
    # Force garbage collection
    gc.collect()
```

## Deployment

### Production Configuration

```yaml
# config/production.yaml
services:
  my_new_service:
    replicas: 3
    resources:
      limits:
        memory: 1Gi
        cpu: 500m
      requests:
        memory: 512Mi
        cpu: 250m
    environment:
      - LOG_LEVEL=INFO
      - WORKERS=4
    health_check:
      interval: 30s
      timeout: 10s
      retries: 3
```

### CI/CD Pipeline

```yaml
# .github/workflows/deploy.yml
name: Deploy AURA

on:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Run tests
        run: |
          python -m pytest tests/
          npm test
  
  build:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Build images
        run: |
          docker-compose build
          docker-compose push
  
  deploy:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - name: Deploy to production
        run: |
          docker-compose -f docker-compose.prod.yml up -d
```

## Best Practices

### Code Style

- Follow PEP 8 for Python code
- Use ESLint and Prettier for JavaScript/React
- Add type hints to all Python functions
- Write comprehensive docstrings
- Use meaningful variable and function names

### Error Handling

- Always use the error handling framework
- Provide meaningful error messages
- Log errors with appropriate severity levels
- Implement graceful degradation
- Use circuit breakers for external dependencies

### Security

- Validate all input data
- Use parameterized queries for databases
- Implement proper authentication and authorization
- Keep dependencies updated
- Follow OWASP security guidelines

### Performance

- Use async/await for I/O operations
- Implement caching where appropriate
- Monitor resource usage
- Optimize database queries
- Use connection pooling

## Contributing

### Development Workflow

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Run the test suite
6. Submit a pull request

### Code Review Process

- All changes require code review
- Tests must pass
- Documentation must be updated
- Security review for sensitive changes
- Performance impact assessment

## Resources

- **API Documentation**: `/docs/api/`
- **Architecture Guide**: `/docs/architecture/`
- **Troubleshooting**: `/docs/troubleshooting/`
- **Community**: https://discord.gg/aura
- **Issues**: https://github.com/aura/aura/issues

## Support

For development support:
- Check the documentation first
- Search existing issues
- Ask in the community Discord
- Create a detailed issue if needed

Happy coding! 🚀