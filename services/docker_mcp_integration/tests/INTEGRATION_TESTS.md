# Docker MCP Integration - Integration Tests

This document describes the comprehensive integration test suite for the Docker MCP Integration service.

## Overview

The integration tests verify end-to-end functionality across three main areas:

1. **MCP Server Communication** - Tests for Docker Desktop MCP Server integration
2. **AURA Service Interactions** - Tests for integration with existing AURA services  
3. **Docker-in-Docker Scenarios** - Tests for container management from within containers

## Test Structure

### Test Files

- `test_mcp_server_integration.py` - End-to-end MCP Server communication tests
- `test_aura_service_interactions.py` - AURA service integration workflows
- `test_comprehensive_integration.py` - Comprehensive end-to-end scenarios
- `test_docker_in_docker_scenarios.py` - Docker-in-Docker specific tests
- `test_integration_docker_detection.py` - Docker environment detection tests

### Test Categories

#### MCP Server Communication Tests
- **Session Management**: Connection establishment, authentication, session recovery
- **Tool Discovery**: MCP tool enumeration and capability detection
- **Docker Operations**: Container listing, inspection, logs, events
- **Error Handling**: Connection failures, protocol errors, timeouts
- **Concurrent Operations**: Multiple simultaneous MCP requests
- **Performance**: Latency, throughput, resource usage

#### AURA Service Integration Tests
- **Knowledge Graph Integration**: Container topology storage and querying
- **Memory Service Integration**: Event storage, log indexing, semantic search
- **LLM Service Integration**: Intelligent analysis, command generation
- **Cross-Service Data Flow**: End-to-end data processing workflows
- **Real-time Updates**: Event streaming and processing
- **Service Resilience**: Failure handling and graceful degradation

#### Docker-in-Docker Tests
- **Container Visibility**: Discovery of host and AURA containers
- **Socket Access**: Docker socket mounting and permissions
- **Network Isolation**: Container network separation and communication
- **Volume Management**: Volume mounting and security
- **Resource Monitoring**: Cross-container resource tracking
- **Lifecycle Management**: Container creation, scaling, removal
- **Security Isolation**: Privilege separation and breach detection

## Running Tests

### Prerequisites

1. **Docker Environment**: Docker Desktop or Docker daemon running
2. **Python Environment**: Python 3.10+ with required dependencies
3. **AURA Services**: Mock or real AURA services for integration testing
4. **Network Access**: For MCP Server communication tests

### Test Execution

#### Run All Integration Tests
```bash
python tests/run_integration_tests.py --test-type all --verbose
```

#### Run Specific Test Categories
```bash
# MCP Server tests only
python tests/run_integration_tests.py --test-type mcp

# AURA service integration tests
python tests/run_integration_tests.py --test-type aura

# Docker-in-Docker scenarios
python tests/run_integration_tests.py --test-type docker-in-docker

# Comprehensive end-to-end tests
python tests/run_integration_tests.py --test-type comprehensive
```

#### Run with Coverage
```bash
python tests/run_integration_tests.py --test-type all --coverage
```

#### Run in Parallel
```bash
python tests/run_integration_tests.py --test-type all --parallel
```

### Direct Pytest Execution
```bash
# Run all integration tests
pytest tests/ -m integration -v

# Run specific test file
pytest tests/test_comprehensive_integration.py -v

# Run with specific markers
pytest tests/ -m "integration and mcp" -v

# Run with coverage
pytest tests/ -m integration --cov=core --cov=models --cov=api --cov-report=html
```

## Test Scenarios

### End-to-End MCP Server Communication

#### Container Discovery Workflow
1. Initialize MCP session with Docker Desktop
2. Discover available MCP tools
3. Execute container list operation
4. Parse and validate container data
5. Identify AURA containers vs host containers
6. Verify container metadata (networks, volumes, labels)

#### Container Management Workflow  
1. List all containers through MCP
2. Inspect specific AURA containers
3. Retrieve container logs with filtering
4. Monitor container events in real-time
5. Handle container lifecycle operations
6. Verify operation success and state changes

#### Error Handling and Recovery
1. Simulate MCP Server connection failures
2. Test session recovery mechanisms
3. Validate error message propagation
4. Verify fallback to Docker socket access
5. Test concurrent operation resilience

### AURA Service Integration Workflows

#### Complete Data Flow
1. **Discovery**: Detect Docker containers via MCP
2. **Knowledge Graph**: Store container topology and relationships
3. **Memory Service**: Index container events and logs
4. **LLM Analysis**: Generate intelligent insights and recommendations
5. **Real-time Updates**: Process container events as they occur
6. **Cross-Service Consistency**: Maintain data consistency across services

#### Service Resilience Testing
1. Simulate individual AURA service failures
2. Test graceful degradation mechanisms
3. Verify data consistency during failures
4. Test service recovery and catch-up
5. Validate error propagation and handling

### Docker-in-Docker Scenarios

#### Container Management from Within Containers
1. **Visibility**: Verify AURA can see host and peer containers
2. **Socket Access**: Test Docker socket mounting and permissions
3. **Network Communication**: Verify network isolation and connectivity
4. **Resource Management**: Monitor resources across container boundaries
5. **Lifecycle Operations**: Create, start, stop, remove containers
6. **Security Isolation**: Verify privilege separation and security

#### Failure Scenarios
1. **Docker Socket Failure**: Handle socket permission or mounting issues
2. **Network Partition**: Recover from network connectivity issues
3. **Resource Pressure**: Handle host resource constraints
4. **Security Breaches**: Detect and respond to isolation breaches
5. **Service Dependencies**: Handle dependency failures gracefully

## Test Data and Mocking

### Mock MCP Server
- Simulates Docker Desktop MCP Server responses
- Provides realistic container, image, and network data
- Supports all standard MCP protocol operations
- Includes error simulation capabilities

### Mock AURA Services
- **Knowledge Service**: Graph storage and querying simulation
- **Memory Service**: Vector storage and semantic search simulation  
- **LLM Service**: AI analysis and command generation simulation
- Configurable success/failure scenarios

### Test Containers
- Realistic AURA service container definitions
- Host container examples for comparison
- Network and volume configuration examples
- Resource usage and constraint scenarios

## Performance Benchmarks

### MCP Server Communication
- **Connection Time**: < 1 second for initial connection
- **Operation Latency**: < 100ms for standard operations
- **Concurrent Operations**: Support 10+ simultaneous requests
- **Throughput**: Handle 100+ operations per minute

### AURA Service Integration
- **Data Flow Latency**: < 500ms end-to-end processing
- **Event Processing**: < 100ms for real-time events
- **Cross-Service Calls**: < 200ms for service interactions
- **Batch Operations**: Process 100+ containers in < 5 seconds

### Docker-in-Docker Operations
- **Container Discovery**: < 2 seconds for full discovery
- **Lifecycle Operations**: < 5 seconds for container operations
- **Resource Monitoring**: < 1 second for resource collection
- **Network Operations**: < 3 seconds for network discovery

## Troubleshooting

### Common Issues

#### MCP Server Connection Failures
- Verify Docker Desktop is running and MCP Server is enabled
- Check network connectivity and firewall settings
- Validate MCP Server URL and authentication
- Review Docker Desktop MCP Server logs

#### Docker Socket Access Issues
- Verify Docker socket is mounted in container
- Check socket permissions and ownership
- Validate Docker daemon is accessible
- Review container security policies

#### AURA Service Integration Failures
- Verify AURA services are running and accessible
- Check service discovery and registration
- Validate network connectivity between services
- Review service-specific logs and health checks

#### Test Environment Issues
- Ensure all required dependencies are installed
- Verify Python environment and package versions
- Check Docker environment and container runtime
- Validate test data and mock configurations

### Debug Mode
Enable debug logging for detailed test execution information:

```bash
export LOG_LEVEL=DEBUG
python tests/run_integration_tests.py --test-type all --verbose
```

### Test Isolation
Each test is designed to be independent and can be run in isolation:

```bash
pytest tests/test_comprehensive_integration.py::TestEndToEndMCPServerCommunication::test_complete_container_discovery_workflow -v
```

## Continuous Integration

### CI Pipeline Integration
The integration tests are designed to run in CI/CD pipelines with:

- **Docker-in-Docker support** for containerized CI environments
- **Mock service dependencies** to avoid external service requirements
- **Configurable timeouts** for different CI environment speeds
- **Parallel execution** support for faster CI runs
- **Coverage reporting** integration with CI tools

### Environment Variables
Configure test behavior through environment variables:

```bash
# Test configuration
export DOCKER_MCP_TEST_TIMEOUT=30
export DOCKER_MCP_TEST_RETRIES=3
export DOCKER_MCP_MOCK_SERVICES=true

# Docker configuration  
export DOCKER_HOST=unix:///var/run/docker.sock
export DOCKER_API_VERSION=1.41

# MCP Server configuration
export MCP_SERVER_URL=http://localhost:3000
export MCP_SERVER_TIMEOUT=10
```

## Contributing

When adding new integration tests:

1. **Follow naming conventions**: `test_*_integration.py` for test files
2. **Use appropriate markers**: Mark tests with `@pytest.mark.integration`
3. **Include documentation**: Document test purpose and expected behavior
4. **Mock external dependencies**: Use mocks for external services
5. **Test error scenarios**: Include both success and failure cases
6. **Verify cleanup**: Ensure tests clean up resources properly
7. **Update this documentation**: Keep test documentation current

## Metrics and Reporting

### Test Metrics
- **Test Coverage**: Aim for >80% code coverage
- **Test Duration**: Monitor test execution time
- **Success Rate**: Track test reliability over time
- **Performance Benchmarks**: Monitor performance regression

### Reporting
- **HTML Coverage Reports**: Generated in `htmlcov/` directory
- **JUnit XML**: Compatible with CI/CD reporting tools
- **Performance Reports**: Execution time and resource usage
- **Integration Reports**: Service interaction success rates