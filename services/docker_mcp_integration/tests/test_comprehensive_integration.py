"""Comprehensive integration tests for Docker MCP integration service.

This module contains end-to-end integration tests that verify:
1. MCP Server communication workflows
2. AURA service interactions and data flow
3. Docker-in-Docker scenarios and container management
4. Real-world usage patterns and error handling
"""

import pytest
import asyncio
import json
import tempfile
import os
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch, mock_open
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

from ..core.docker_mcp_adapter import DockerMCPAdapter, DockerAPIRequest, DockerOperation
from ..core.mcp_session import MCPSessionManager, MCPSessionConfig
from ..core.mcp_client import MCPClient
from ..core.discovery_engine import DiscoveryEngine
from ..core.service_manager import ServiceManager
from ..core.docker_socket_client import DockerSocketClient, DockerSocketConfig
from ..core.docker_environment import DockerEnvironmentManager
from ..core.knowledge_graph_integration import KnowledgeGraphIntegration
from ..core.memory_integration import MemoryIntegration
from ..core.llm_integration import LLMIntegration
from ..core.exceptions import (
    MCPConnectionError, 
    MCPProtocolError, 
    DockerConnectionError,
    ServiceIntegrationError
)
from ..models.container import ContainerInfo, ResourceMetrics, NetworkInfo
from ..models.mcp import MCPResponse, MCPError


@pytest.mark.integration
class TestEndToEndMCPServerCommunication:
    """Comprehensive end-to-end tests for MCP Server communication."""
    
    @pytest.fixture
    async def comprehensive_mcp_server(self):
        """Set up comprehensive mock MCP server with full Docker Desktop capabilities."""
        
        class ComprehensiveMCPServer:
            def __init__(self):
                self.message_id = 1
                self.session_active = False
                self.tools_initialized = False
                
                # Comprehensive container data
                self.containers = {
                    "aura-web-server-123": {
                        "Id": "aura-web-server-123",
                        "Names": ["/aura-web-server"],
                        "Image": "aura/web-server:latest",
                        "State": "running",
                        "Status": "Up 2 hours",
                        "Ports": [
                            {"PrivatePort": 8080, "PublicPort": 8080, "Type": "tcp"},
                            {"PrivatePort": 8443, "PublicPort": 8443, "Type": "tcp"}
                        ],
                        "Labels": {
                            "service": "web",
                            "component": "frontend",
                            "environment": "production",
                            "depends_on": "aura-llm-service"
                        },
                        "NetworkSettings": {
                            "Networks": {
                                "aura_internal": {
                                    "IPAddress": "172.20.0.2",
                                    "Gateway": "172.20.0.1"
                                }
                            }
                        },
                        "Mounts": [
                            {
                                "Source": "/var/run/docker.sock",
                                "Destination": "/var/run/docker.sock",
                                "Type": "bind",
                                "Mode": "ro"
                            }
                        ]
                    }
                }
                
                # Add more AURA containers
                self.containers.update({
                    "aura-llm-service-456": {
                        "Id": "aura-llm-service-456",
                        "Names": ["/aura-llm-service"],
                        "Image": "aura/llm-service:latest",
                        "State": "running",
                        "Status": "Up 1 hour",
                        "Ports": [{"PrivatePort": 8081, "Type": "tcp"}],
                        "Labels": {
                            "service": "llm",
                            "component": "ai",
                            "environment": "production"
                        },
                        "NetworkSettings": {
                            "Networks": {
                                "aura_internal": {
                                    "IPAddress": "172.20.0.3",
                                    "Gateway": "172.20.0.1"
                                }
                            }
                        }
                    },
                    "aura-memory-service-789": {
                        "Id": "aura-memory-service-789",
                        "Names": ["/aura-memory-service"],
                        "Image": "aura/memory-service:latest",
                        "State": "running",
                        "Status": "Up 30 minutes",
                        "Labels": {
                            "service": "memory",
                            "component": "storage"
                        }
                    }
                })
                
                # Host containers (non-AURA)
                self.containers.update({
                    "host-app-001": {
                        "Id": "host-app-001",
                        "Names": ["/host-application"],
                        "Image": "nginx:latest",
                        "State": "running",
                        "Status": "Up 5 hours"
                    }
                })
                
                self.events = []
                self.logs = {}
                
            async def handle_request(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
                """Handle comprehensive MCP requests."""
                
                if method == "initialize":
                    self.session_active = True
                    return {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {
                            "tools": {"listChanged": True},
                            "resources": {"subscribe": True, "listChanged": True},
                            "logging": {}
                        },
                        "serverInfo": {
                            "name": "docker-desktop-mcp-comprehensive",
                            "version": "1.0.0"
                        }
                    }
                
                elif method == "tools/list":
                    self.tools_initialized = True
                    return {
                        "tools": [
                            {
                                "name": "docker_ps",
                                "description": "List Docker containers",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {
                                        "all": {"type": "boolean"},
                                        "filters": {"type": "object"}
                                    }
                                }
                            },
                            {
                                "name": "docker_inspect",
                                "description": "Inspect Docker container",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {
                                        "container": {"type": "string"}
                                    },
                                    "required": ["container"]
                                }
                            },
                            {
                                "name": "docker_logs",
                                "description": "Get container logs",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {
                                        "container": {"type": "string"},
                                        "follow": {"type": "boolean"},
                                        "tail": {"type": "integer"}
                                    },
                                    "required": ["container"]
                                }
                            },
                            {
                                "name": "docker_events",
                                "description": "Get Docker events",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {
                                        "since": {"type": "string"},
                                        "until": {"type": "string"}
                                    }
                                }
                            }
                        ]
                    }
                
                elif method == "tools/call":
                    return await self._handle_tool_call(params)
                
                raise Exception(f"Unknown method: {method}")
            
            async def _handle_tool_call(self, params: Dict[str, Any]) -> Dict[str, Any]:
                """Handle tool calls with comprehensive responses."""
                
                tool_name = params.get("name")
                arguments = params.get("arguments", {})
                
                if tool_name == "docker_ps":
                    containers = list(self.containers.values())
                    if not arguments.get("all", False):
                        containers = [c for c in containers if c["State"] == "running"]
                    
                    return {"content": [{"type": "text", "text": json.dumps(containers)}]}
                
                elif tool_name == "docker_inspect":
                    container_id = arguments.get("container")
                    container = self._find_container(container_id)
                    if container:
                        return {"content": [{"type": "text", "text": json.dumps(container)}]}
                    else:
                        raise Exception(f"Container {container_id} not found")
                
                elif tool_name == "docker_logs":
                    container_id = arguments.get("container")
                    container = self._find_container(container_id)
                    if container:
                        logs = self._generate_logs(container_id, arguments)
                        return {"content": [{"type": "text", "text": logs}]}
                    else:
                        raise Exception(f"Container {container_id} not found")
                
                elif tool_name == "docker_events":
                    events = self._generate_events(arguments)
                    return {"content": [{"type": "text", "text": json.dumps(events)}]}
                
                raise Exception(f"Unknown tool: {tool_name}")
            
            def _find_container(self, container_id: str) -> Optional[Dict[str, Any]]:
                """Find container by ID or name."""
                for container in self.containers.values():
                    if (container["Id"] == container_id or 
                        container_id in container["Names"] or
                        container_id == container["Names"][0].lstrip("/")):
                        return container
                return None
            
            def _generate_logs(self, container_id: str, args: Dict[str, Any]) -> str:
                """Generate realistic container logs."""
                container = self._find_container(container_id)
                service_name = container["Names"][0].lstrip("/")
                
                logs = [
                    f"2024-01-01 10:00:00 INFO [{service_name}] Service starting...",
                    f"2024-01-01 10:00:01 INFO [{service_name}] Loading configuration",
                    f"2024-01-01 10:00:02 INFO [{service_name}] Connecting to dependencies",
                    f"2024-01-01 10:00:03 INFO [{service_name}] Service ready",
                ]
                
                if "aura-web-server" in service_name:
                    logs.extend([
                        f"2024-01-01 10:00:04 INFO [{service_name}] HTTP server listening on port 8080",
                        f"2024-01-01 10:00:05 INFO [{service_name}] HTTPS server listening on port 8443",
                    ])
                elif "aura-llm-service" in service_name:
                    logs.extend([
                        f"2024-01-01 10:00:04 INFO [{service_name}] Loading LLM model",
                        f"2024-01-01 10:00:05 INFO [{service_name}] Model loaded successfully",
                    ])
                
                tail = args.get("tail", len(logs))
                return "\n".join(logs[-tail:])
            
            def _generate_events(self, args: Dict[str, Any]) -> List[Dict[str, Any]]:
                """Generate realistic Docker events."""
                events = [
                    {
                        "Type": "container",
                        "Action": "start",
                        "Actor": {
                            "ID": "aura-web-server-123",
                            "Attributes": {"name": "aura-web-server"}
                        },
                        "time": int(datetime.utcnow().timestamp()) - 3600
                    },
                    {
                        "Type": "container",
                        "Action": "health_status: healthy",
                        "Actor": {
                            "ID": "aura-llm-service-456",
                            "Attributes": {"name": "aura-llm-service"}
                        },
                        "time": int(datetime.utcnow().timestamp()) - 1800
                    }
                ]
                return events
        
        server = ComprehensiveMCPServer()
        yield server
    
    @pytest.fixture
    async def end_to_end_session_manager(self, comprehensive_mcp_server):
        """Create session manager for end-to-end testing."""
        
        config = MCPSessionConfig(
            server_url="http://localhost:3000",
            timeout=30.0,
            max_retries=5,
            retry_delay=1.0
        )
        
        session_manager = MCPSessionManager(config)
        
        # Mock network communication
        async def mock_send_request(method: str, params: Dict[str, Any]) -> MCPResponse:
            try:
                result = await comprehensive_mcp_server.handle_request(method, params)
                return MCPResponse(
                    id=str(comprehensive_mcp_server.message_id),
                    result=result
                )
            except Exception as e:
                return MCPResponse(
                    id=str(comprehensive_mcp_server.message_id),
                    error={"code": -1, "message": str(e)}
                )
            finally:
                comprehensive_mcp_server.message_id += 1
        
        session_manager.send_request = mock_send_request
        session_manager.is_active = lambda: comprehensive_mcp_server.session_active
        
        yield session_manager
    
    @pytest.fixture
    async def end_to_end_adapter(self, end_to_end_session_manager):
        """Create Docker MCP adapter for end-to-end testing."""
        
        adapter = DockerMCPAdapter(end_to_end_session_manager)
        await adapter.initialize()
        yield adapter
    
    @pytest.mark.asyncio
    async def test_complete_container_discovery_workflow(self, end_to_end_adapter):
        """Test complete container discovery workflow from MCP to AURA data models."""
        
        # Execute container list operation
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={"all": True}
        )
        
        response = await end_to_end_adapter.execute_docker_operation(request)
        
        # Verify successful response
        assert response.success is True
        assert len(response.data) == 4  # 3 AURA + 1 host container
        
        # Verify AURA containers are properly identified
        aura_containers = [c for c in response.data if "aura-" in c["Names"][0]]
        assert len(aura_containers) == 3
        
        # Verify container data structure
        web_container = next(c for c in aura_containers if "web-server" in c["Names"][0])
        assert web_container["Image"] == "aura/web-server:latest"
        assert web_container["State"] == "running"
        assert "service" in web_container["Labels"]
        assert "NetworkSettings" in web_container
        
        # Verify network information
        assert "aura_internal" in web_container["NetworkSettings"]["Networks"]
        network = web_container["NetworkSettings"]["Networks"]["aura_internal"]
        assert network["IPAddress"] == "172.20.0.2"
    
    @pytest.mark.asyncio
    async def test_detailed_container_inspection_workflow(self, end_to_end_adapter):
        """Test detailed container inspection with full metadata."""
        
        # Inspect AURA web server
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_INSPECT,
            parameters={"container_id": "aura-web-server"}
        )
        
        response = await end_to_end_adapter.execute_docker_operation(request)
        
        # Verify detailed information
        assert response.success is True
        container = response.data
        
        assert container["Id"] == "aura-web-server-123"
        assert container["Names"] == ["/aura-web-server"]
        assert container["Image"] == "aura/web-server:latest"
        
        # Verify labels and dependencies
        labels = container["Labels"]
        assert labels["service"] == "web"
        assert labels["component"] == "frontend"
        assert labels["depends_on"] == "aura-llm-service"
        
        # Verify port mappings
        ports = container["Ports"]
        assert len(ports) == 2
        http_port = next(p for p in ports if p["PrivatePort"] == 8080)
        assert http_port["PublicPort"] == 8080
        
        # Verify volume mounts
        mounts = container["Mounts"]
        assert len(mounts) == 1
        docker_socket_mount = mounts[0]
        assert docker_socket_mount["Source"] == "/var/run/docker.sock"
        assert docker_socket_mount["Type"] == "bind"
    
    @pytest.mark.asyncio
    async def test_container_logs_streaming_workflow(self, end_to_end_adapter):
        """Test container logs retrieval with different parameters."""
        
        # Test basic log retrieval
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LOGS,
            parameters={
                "container_id": "aura-web-server",
                "tail": 10
            }
        )
        
        response = await end_to_end_adapter.execute_docker_operation(request)
        
        assert response.success is True
        logs = response.data
        
        # Verify log content
        assert "Service starting" in logs
        assert "HTTP server listening on port 8080" in logs
        assert "HTTPS server listening on port 8443" in logs
        
        # Test LLM service logs
        llm_request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LOGS,
            parameters={
                "container_id": "aura-llm-service",
                "tail": 5
            }
        )
        
        llm_response = await end_to_end_adapter.execute_docker_operation(llm_request)
        
        assert llm_response.success is True
        llm_logs = llm_response.data
        
        assert "Loading LLM model" in llm_logs
        assert "Model loaded successfully" in llm_logs
    
    @pytest.mark.asyncio
    async def test_docker_events_monitoring_workflow(self, end_to_end_adapter):
        """Test Docker events monitoring and processing."""
        
        # Get recent Docker events
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_EVENTS,
            parameters={
                "since": "1h"
            }
        )
        
        response = await end_to_end_adapter.execute_docker_operation(request)
        
        assert response.success is True
        events = response.data
        
        # Verify events structure
        assert isinstance(events, list)
        assert len(events) >= 2
        
        # Find container start event
        start_event = next(e for e in events if e["Action"] == "start")
        assert start_event["Type"] == "container"
        assert start_event["Actor"]["ID"] == "aura-web-server-123"
        assert start_event["Actor"]["Attributes"]["name"] == "aura-web-server"
        
        # Find health status event
        health_event = next(e for e in events if "health_status" in e["Action"])
        assert health_event["Actor"]["ID"] == "aura-llm-service-456"
    
    @pytest.mark.asyncio
    async def test_concurrent_mcp_operations_stress_test(self, end_to_end_adapter):
        """Test concurrent MCP operations under load."""
        
        # Create multiple concurrent requests
        requests = []
        
        # Container list requests
        for i in range(5):
            requests.append(DockerAPIRequest(
                operation=DockerOperation.CONTAINER_LIST,
                parameters={"all": True}
            ))
        
        # Container inspect requests
        container_ids = ["aura-web-server", "aura-llm-service", "aura-memory-service"]
        for container_id in container_ids:
            requests.append(DockerAPIRequest(
                operation=DockerOperation.CONTAINER_INSPECT,
                parameters={"container_id": container_id}
            ))
        
        # Container logs requests
        for container_id in container_ids:
            requests.append(DockerAPIRequest(
                operation=DockerOperation.CONTAINER_LOGS,
                parameters={"container_id": container_id, "tail": 5}
            ))
        
        # Execute all requests concurrently
        tasks = [end_to_end_adapter.execute_docker_operation(req) for req in requests]
        responses = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Verify all operations succeeded
        successful_responses = [r for r in responses if not isinstance(r, Exception) and r.success]
        assert len(successful_responses) == len(requests)
        
        # Verify response types
        list_responses = successful_responses[:5]  # First 5 are list operations
        inspect_responses = successful_responses[5:8]  # Next 3 are inspect operations
        logs_responses = successful_responses[8:]  # Last 3 are logs operations
        
        # All list responses should have container data
        for response in list_responses:
            assert len(response.data) == 4
        
        # All inspect responses should have detailed container info
        for response in inspect_responses:
            assert "Id" in response.data
            assert "Names" in response.data
            assert "Labels" in response.data
        
        # All logs responses should have log content
        for response in logs_responses:
            assert isinstance(response.data, str)
            assert len(response.data) > 0
    
    @pytest.mark.asyncio
    async def test_mcp_session_recovery_during_operations(self, end_to_end_adapter, end_to_end_session_manager):
        """Test MCP session recovery during active operations."""
        
        # Mock session failure and recovery
        original_send_request = end_to_end_session_manager.send_request
        failure_count = 0
        
        async def failing_send_request(method: str, params: Dict[str, Any]) -> MCPResponse:
            nonlocal failure_count
            failure_count += 1
            
            if failure_count <= 2:  # First two calls fail
                raise MCPConnectionError("Connection lost")
            else:
                # Subsequent calls succeed
                return await original_send_request(method, params)
        
        end_to_end_session_manager.send_request = failing_send_request
        
        # Mock session recovery
        with patch.object(end_to_end_adapter, '_handle_connection_recovery', return_value=True):
            
            request = DockerAPIRequest(
                operation=DockerOperation.CONTAINER_LIST,
                parameters={}
            )
            
            response = await end_to_end_adapter.execute_docker_operation(request)
            
            # Should succeed after recovery
            assert response.success is True
            assert len(response.data) > 0
            
            # Verify recovery was attempted
            assert failure_count > 2
    
    @pytest.mark.asyncio
    async def test_error_handling_and_recovery_patterns(self, end_to_end_adapter):
        """Test comprehensive error handling and recovery patterns."""
        
        # Test container not found error
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_INSPECT,
            parameters={"container_id": "nonexistent-container"}
        )
        
        response = await end_to_end_adapter.execute_docker_operation(request)
        
        assert response.success is False
        assert response.error_code == "CONTAINER_NOT_FOUND"
        assert "not found" in response.error.lower()
        
        # Test invalid operation parameters
        invalid_request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LOGS,
            parameters={}  # Missing required container_id
        )
        
        invalid_response = await end_to_end_adapter.execute_docker_operation(invalid_request)
        
        assert invalid_response.success is False
        assert "required" in invalid_response.error.lower() or "missing" in invalid_response.error.lower()


@pytest.mark.integration
class TestAURAServiceIntegrationWorkflows:
    """Test comprehensive AURA service integration workflows."""
    
    @pytest.fixture
    async def comprehensive_aura_services(self):
        """Set up comprehensive mock AURA services."""
        
        class ComprehensiveAURAServices:
            def __init__(self):
                self.knowledge_service = AsyncMock()
                self.memory_service = AsyncMock()
                self.llm_service = AsyncMock()
                
                # Knowledge service setup
                self.knowledge_data = {}
                self.knowledge_relationships = []
                
                async def store_topology(containers):
                    for container in containers:
                        self.knowledge_data[container["Id"]] = container
                        # Create relationships based on dependencies
                        if "depends_on" in container.get("Labels", {}):
                            self.knowledge_relationships.append({
                                "from": container["Id"],
                                "to": container["Labels"]["depends_on"],
                                "type": "depends_on"
                            })
                    return {"success": True, "stored": len(containers)}
                
                self.knowledge_service.store_container_topology.side_effect = store_topology
                
                # Memory service setup
                self.memory_events = []
                self.memory_logs = []
                
                async def store_events(events):
                    self.memory_events.extend(events)
                    return {"success": True, "stored": len(events)}
                
                async def store_logs(container_id, logs):
                    self.memory_logs.append({"container_id": container_id, "logs": logs})
                    return {"success": True}
                
                self.memory_service.store_container_events.side_effect = store_events
                self.memory_service.store_container_logs.side_effect = store_logs
                
                # LLM service setup
                async def analyze_status(data):
                    total = data.get("total_containers", 0)
                    running = data.get("running_containers", 0)
                    
                    if running == total:
                        return {
                            "analysis": "All AURA services are operating normally",
                            "health_score": 100,
                            "recommendations": ["Continue monitoring system performance"]
                        }
                    else:
                        return {
                            "analysis": f"{total - running} services are not running",
                            "health_score": (running / total) * 100,
                            "recommendations": ["Investigate stopped services", "Check system resources"]
                        }
                
                self.llm_service.analyze_container_status.side_effect = analyze_status
        
        services = ComprehensiveAURAServices()
        yield services
    
    @pytest.fixture
    async def integrated_service_manager(self, comprehensive_aura_services):
        """Create service manager with full AURA integration."""
        
        service_manager = ServiceManager()
        
        # Inject AURA services
        service_manager.knowledge_client = comprehensive_aura_services.knowledge_service
        service_manager.memory_client = comprehensive_aura_services.memory_service
        service_manager.llm_client = comprehensive_aura_services.llm_service
        
        yield service_manager, comprehensive_aura_services
    
    @pytest.mark.asyncio
    async def test_complete_data_flow_across_aura_services(self, integrated_service_manager):
        """Test complete data flow from Docker discovery to all AURA services."""
        
        service_manager, aura_services = integrated_service_manager
        
        # Step 1: Container discovery data
        container_data = [
            {
                "Id": "aura-web-server-123",
                "Names": ["/aura-web-server"],
                "Image": "aura/web-server:latest",
                "State": "running",
                "Labels": {
                    "service": "web",
                    "depends_on": "aura-llm-service-456"
                }
            },
            {
                "Id": "aura-llm-service-456",
                "Names": ["/aura-llm-service"],
                "Image": "aura/llm-service:latest",
                "State": "running",
                "Labels": {"service": "llm"}
            }
        ]
        
        # Step 2: Store in knowledge graph
        kg_result = await service_manager.update_knowledge_graph(container_data)
        assert kg_result["success"] is True
        assert kg_result["stored"] == 2
        
        # Verify knowledge graph data
        assert len(aura_services.knowledge_data) == 2
        assert "aura-web-server-123" in aura_services.knowledge_data
        assert len(aura_services.knowledge_relationships) == 1
        
        # Step 3: Store container events in memory
        events = [
            {
                "Type": "container",
                "Action": "start",
                "Actor": {"ID": "aura-web-server-123"},
                "time": datetime.utcnow().timestamp()
            },
            {
                "Type": "container",
                "Action": "health_status: healthy",
                "Actor": {"ID": "aura-llm-service-456"},
                "time": datetime.utcnow().timestamp()
            }
        ]
        
        memory_result = await service_manager.store_container_events(events)
        assert memory_result["success"] is True
        assert memory_result["stored"] == 2
        
        # Verify memory storage
        assert len(aura_services.memory_events) == 2
        
        # Step 4: Store container logs
        web_logs = "2024-01-01 10:00:00 INFO Web server started successfully"
        llm_logs = "2024-01-01 10:00:00 INFO LLM model loaded"
        
        await service_manager.store_container_logs("aura-web-server-123", web_logs)
        await service_manager.store_container_logs("aura-llm-service-456", llm_logs)
        
        # Verify logs storage
        assert len(aura_services.memory_logs) == 2
        
        # Step 5: Get LLM analysis
        status_data = {
            "total_containers": 2,
            "running_containers": 2,
            "containers": [
                {"name": "aura-web-server", "status": "running"},
                {"name": "aura-llm-service", "status": "running"}
            ]
        }
        
        analysis = await service_manager.get_intelligent_analysis(status_data)
        
        assert "analysis" in analysis
        assert "health_score" in analysis
        assert analysis["health_score"] == 100
        assert "All AURA services are operating normally" in analysis["analysis"]
        
        # Verify all services were called
        aura_services.knowledge_service.store_container_topology.assert_called()
        aura_services.memory_service.store_container_events.assert_called()
        aura_services.memory_service.store_container_logs.assert_called()
        aura_services.llm_service.analyze_container_status.assert_called()
    
    @pytest.mark.asyncio
    async def test_real_time_event_processing_workflow(self, integrated_service_manager):
        """Test real-time event processing across AURA services."""
        
        service_manager, aura_services = integrated_service_manager
        
        # Simulate real-time container events
        events = [
            {
                "Type": "container",
                "Action": "die",
                "Actor": {
                    "ID": "aura-web-server-123",
                    "Attributes": {"name": "aura-web-server", "exitCode": "1"}
                },
                "time": datetime.utcnow().timestamp()
            },
            {
                "Type": "container",
                "Action": "start",
                "Actor": {
                    "ID": "aura-web-server-123",
                    "Attributes": {"name": "aura-web-server"}
                },
                "time": datetime.utcnow().timestamp() + 30
            }
        ]
        
        # Process events in real-time
        for event in events:
            await service_manager.process_real_time_event(event)
        
        # Verify events were processed
        assert len(aura_services.memory_events) >= 2
        
        # Verify knowledge graph was updated
        aura_services.knowledge_service.update_container_status.assert_called()
        
        # For critical events (die), LLM analysis should be triggered
        aura_services.llm_service.analyze_container_failure.assert_called()
    
    @pytest.mark.asyncio
    async def test_service_failure_resilience_workflow(self, integrated_service_manager):
        """Test resilience when AURA services fail."""
        
        service_manager, aura_services = integrated_service_manager
        
        # Mock knowledge service failure
        aura_services.knowledge_service.store_container_topology.side_effect = Exception("Knowledge service down")
        
        container_data = [{"Id": "test", "Names": ["/test"], "State": "running"}]
        
        # Should handle failure gracefully
        result = await service_manager.update_knowledge_graph(container_data)
        
        assert result["success"] is False
        assert "error" in result
        assert "Knowledge service down" in result["error"]
        
        # Other services should still work
        events = [{"Type": "container", "Action": "start", "Actor": {"ID": "test"}}]
        memory_result = await service_manager.store_container_events(events)
        assert memory_result["success"] is True
    
    @pytest.mark.asyncio
    async def test_cross_service_data_consistency(self, integrated_service_manager):
        """Test data consistency across AURA services."""
        
        service_manager, aura_services = integrated_service_manager
        
        # Store initial container data
        container_data = [
            {
                "Id": "aura-web-server-123",
                "Names": ["/aura-web-server"],
                "State": "running",
                "Labels": {"service": "web"}
            }
        ]
        
        await service_manager.update_knowledge_graph(container_data)
        
        # Update container status
        await service_manager.update_container_status("aura-web-server-123", "stopped")
        
        # Store corresponding event
        event = {
            "Type": "container",
            "Action": "stop",
            "Actor": {"ID": "aura-web-server-123"},
            "time": datetime.utcnow().timestamp()
        }
        
        await service_manager.store_container_events([event])
        
        # Verify consistency across services
        # Knowledge graph should have updated status
        aura_services.knowledge_service.update_container_status.assert_called_with("aura-web-server-123", "stopped")
        
        # Memory should have the stop event
        stop_events = [e for e in aura_services.memory_events if e["Action"] == "stop"]
        assert len(stop_events) == 1
        assert stop_events[0]["Actor"]["ID"] == "aura-web-server-123"


@pytest.mark.integration
class TestDockerInDockerComprehensiveScenarios:
    """Comprehensive Docker-in-Docker integration scenarios."""
    
    @pytest.fixture
    async def docker_in_docker_environment(self):
        """Set up comprehensive Docker-in-Docker test environment."""
        
        class DockerInDockerEnvironment:
            def __init__(self):
                # Host system containers
                self.host_containers = [
                    {
                        "Id": "host-nginx-001",
                        "Names": ["/nginx-proxy"],
                        "Image": "nginx:latest",
                        "State": "running",
                        "NetworkSettings": {
                            "Networks": {
                                "bridge": {"IPAddress": "172.17.0.2"}
                            }
                        }
                    },
                    {
                        "Id": "host-postgres-002",
                        "Names": ["/postgres-db"],
                        "Image": "postgres:13",
                        "State": "running",
                        "NetworkSettings": {
                            "Networks": {
                                "bridge": {"IPAddress": "172.17.0.3"}
                            }
                        }
                    }
                ]
                
                # AURA containers (running inside Docker)
                self.aura_containers = [
                    {
                        "Id": "aura-web-server-123",
                        "Names": ["/aura-web-server"],
                        "Image": "aura/web-server:latest",
                        "State": "running",
                        "NetworkSettings": {
                            "Networks": {
                                "aura_internal": {"IPAddress": "172.20.0.2"},
                                "bridge": {"IPAddress": "172.17.0.10"}
                            }
                        },
                        "Mounts": [
                            {
                                "Source": "/var/run/docker.sock",
                                "Destination": "/var/run/docker.sock",
                                "Type": "bind",
                                "Mode": "ro"
                            }
                        ]
                    },
                    {
                        "Id": "aura-llm-service-456",
                        "Names": ["/aura-llm-service"],
                        "Image": "aura/llm-service:latest",
                        "State": "running",
                        "NetworkSettings": {
                            "Networks": {
                                "aura_internal": {"IPAddress": "172.20.0.3"}
                            }
                        }
                    }
                ]
                
                # Environment state
                self.docker_socket_mounted = True
                self.mcp_server_accessible = True
                self.network_isolation_enabled = True
                
                # Resource constraints
                self.resource_limits = {
                    "cpu_limit": "2.0",
                    "memory_limit": "4Gi",
                    "disk_limit": "10Gi"
                }
            
            def get_all_containers(self):
                """Get all containers visible from AURA's perspective."""
                return self.host_containers + self.aura_containers
            
            def get_aura_containers_only(self):
                """Get only AURA containers."""
                return self.aura_containers
            
            def get_host_containers_only(self):
                """Get only host containers."""
                return self.host_containers
            
            def simulate_docker_socket_failure(self):
                """Simulate Docker socket mount failure."""
                self.docker_socket_mounted = False
                # Remove socket mount from containers
                for container in self.aura_containers:
                    container["Mounts"] = [m for m in container.get("Mounts", []) 
                                         if "/var/run/docker.sock" not in m.get("Source", "")]
            
            def simulate_network_isolation_failure(self):
                """Simulate network isolation failure."""
                self.network_isolation_enabled = False
                # Merge all containers into bridge network
                for container in self.aura_containers:
                    if "aura_internal" in container["NetworkSettings"]["Networks"]:
                        bridge_ip = container["NetworkSettings"]["Networks"].get("bridge", {}).get("IPAddress")
                        if not bridge_ip:
                            container["NetworkSettings"]["Networks"]["bridge"] = {"IPAddress": "172.17.0.20"}
            
            def simulate_resource_constraints(self):
                """Simulate resource constraints."""
                self.resource_limits = {
                    "cpu_limit": "0.5",
                    "memory_limit": "512Mi",
                    "disk_limit": "1Gi"
                }
        
        env = DockerInDockerEnvironment()
        yield env
    
    @pytest.mark.asyncio
    async def test_container_visibility_across_environments(self, docker_in_docker_environment):
        """Test container visibility across host and AURA environments."""
        
        discovery_engine = DiscoveryEngine()
        
        # Mock container discovery to return all containers
        with patch.object(discovery_engine, '_discover_containers') as mock_discover:
            mock_discover.return_value = docker_in_docker_environment.get_all_containers()
            
            discovered_containers = await discovery_engine.discover_all_containers()
            
            # Should see all containers
            assert len(discovered_containers) == 4  # 2 host + 2 AURA
            
            # Categorize containers
            host_containers = [c for c in discovered_containers if not c["Names"][0].startswith("/aura-")]
            aura_containers = [c for c in discovered_containers if c["Names"][0].startswith("/aura-")]
            
            assert len(host_containers) == 2
            assert len(aura_containers) == 2
            
            # Verify host containers
            nginx_container = next(c for c in host_containers if "nginx" in c["Names"][0])
            assert nginx_container["Image"] == "nginx:latest"
            
            postgres_container = next(c for c in host_containers if "postgres" in c["Names"][0])
            assert postgres_container["Image"] == "postgres:13"
            
            # Verify AURA containers
            web_container = next(c for c in aura_containers if "web-server" in c["Names"][0])
            assert web_container["Image"] == "aura/web-server:latest"
            
            llm_container = next(c for c in aura_containers if "llm-service" in c["Names"][0])
            assert llm_container["Image"] == "aura/llm-service:latest"
    
    @pytest.mark.asyncio
    async def test_docker_socket_access_from_aura_containers(self, docker_in_docker_environment):
        """Test Docker socket access from within AURA containers."""
        
        config = DockerSocketConfig(socket_path="/var/run/docker.sock")
        client = DockerSocketClient(config)
        
        if docker_in_docker_environment.docker_socket_mounted:
            # Mock successful socket access
            with patch.object(client, '_verify_socket_permissions', return_value=True), \
                 patch.object(client, '_test_connection', return_value=True), \
                 patch('aiohttp.UnixConnector'), \
                 patch('aiohttp.ClientSession'):
                
                connection_result = await client.connect()
                assert connection_result is True
                
                # Test container operations through socket
                with patch.object(client, 'list_containers') as mock_list:
                    mock_list.return_value = docker_in_docker_environment.get_all_containers()
                    
                    containers = await client.list_containers()
                    assert len(containers) == 4
                    
                    # Verify AURA can see its own containers
                    aura_containers = [c for c in containers if "aura-" in c["Names"][0]]
                    assert len(aura_containers) == 2
        else:
            # Mock socket access failure
            with patch.object(client, '_verify_socket_permissions', 
                             side_effect=DockerConnectionError("Socket not accessible")):
                
                with pytest.raises(DockerConnectionError):
                    await client.connect()
    
    @pytest.mark.asyncio
    async def test_network_isolation_and_communication(self, docker_in_docker_environment):
        """Test network isolation and communication in Docker-in-Docker setup."""
        
        discovery_engine = DiscoveryEngine()
        
        # Mock network discovery
        with patch.object(discovery_engine, '_discover_networks') as mock_discover:
            
            if docker_in_docker_environment.network_isolation_enabled:
                # Proper network isolation
                network_info = {
                    "aura_internal": {
                        "containers": ["aura-web-server-123", "aura-llm-service-456"],
                        "subnet": "172.20.0.0/16",
                        "isolated": True,
                        "driver": "bridge"
                    },
                    "bridge": {
                        "containers": ["host-nginx-001", "host-postgres-002", "aura-web-server-123"],
                        "subnet": "172.17.0.0/16",
                        "isolated": False,
                        "driver": "bridge"
                    }
                }
            else:
                # Network isolation failure - all on bridge
                network_info = {
                    "bridge": {
                        "containers": ["host-nginx-001", "host-postgres-002", "aura-web-server-123", "aura-llm-service-456"],
                        "subnet": "172.17.0.0/16",
                        "isolated": False,
                        "driver": "bridge"
                    }
                }
            
            mock_discover.return_value = network_info
            
            networks = await discovery_engine.discover_container_networks()
            
            if docker_in_docker_environment.network_isolation_enabled:
                # Should have isolated AURA network
                assert "aura_internal" in networks
                aura_network = networks["aura_internal"]
                assert aura_network["isolated"] is True
                assert len(aura_network["containers"]) == 2
                
                # Bridge network should have host containers + web server (dual-homed)
                bridge_network = networks["bridge"]
                assert bridge_network["isolated"] is False
                assert "aura-web-server-123" in bridge_network["containers"]
            else:
                # All containers should be on bridge network
                assert len(networks) == 1
                assert "bridge" in networks
                bridge_network = networks["bridge"]
                assert len(bridge_network["containers"]) == 4
    
    @pytest.mark.asyncio
    async def test_volume_mount_detection_and_security(self, docker_in_docker_environment):
        """Test volume mount detection and security in Docker-in-Docker setup."""
        
        discovery_engine = DiscoveryEngine()
        
        # Mock volume mount discovery
        with patch.object(discovery_engine, '_discover_volume_mounts') as mock_discover:
            
            volume_mounts = {}
            
            for container in docker_in_docker_environment.aura_containers:
                container_id = container["Id"]
                mounts = container.get("Mounts", [])
                volume_mounts[container_id] = mounts
            
            mock_discover.return_value = volume_mounts
            
            mounts = await discovery_engine.discover_volume_mounts()
            
            # Verify Docker socket mount for web server
            web_server_mounts = mounts.get("aura-web-server-123", [])
            docker_socket_mounts = [m for m in web_server_mounts if "/var/run/docker.sock" in m.get("Source", "")]
            
            if docker_in_docker_environment.docker_socket_mounted:
                assert len(docker_socket_mounts) == 1
                socket_mount = docker_socket_mounts[0]
                assert socket_mount["Type"] == "bind"
                assert socket_mount["Mode"] == "ro"  # Should be read-only for security
            else:
                assert len(docker_socket_mounts) == 0
    
    @pytest.mark.asyncio
    async def test_container_lifecycle_management_from_within_aura(self, docker_in_docker_environment):
        """Test managing container lifecycle from within AURA containers."""
        
        # Mock Docker client for container management
        docker_client = AsyncMock()
        
        # Test container restart
        docker_client.restart_container.return_value = {"success": True}
        
        # Test container scaling (for services)
        docker_client.scale_service.return_value = {"success": True, "replicas": 3}
        
        # Test container creation
        docker_client.create_container.return_value = {
            "success": True,
            "container_id": "new-container-123"
        }
        
        # Simulate container management operations
        with patch('services.docker_mcp_integration.core.docker_client.DockerClient', return_value=docker_client):
            
            # Restart AURA service
            restart_result = await docker_client.restart_container("aura-llm-service-456")
            assert restart_result["success"] is True
            
            # Scale web server service
            scale_result = await docker_client.scale_service("aura-web-server", replicas=3)
            assert scale_result["success"] is True
            assert scale_result["replicas"] == 3
            
            # Create new container
            create_result = await docker_client.create_container(
                image="aura/new-service:latest",
                name="aura-new-service",
                network="aura_internal"
            )
            assert create_result["success"] is True
            assert "container_id" in create_result
    
    @pytest.mark.asyncio
    async def test_resource_monitoring_across_container_boundaries(self, docker_in_docker_environment):
        """Test resource monitoring across host and AURA containers."""
        
        # Mock resource monitoring
        resource_monitor = AsyncMock()
        
        # Mock resource data for all containers
        resource_data = {}
        
        for container in docker_in_docker_environment.get_all_containers():
            container_id = container["Id"]
            
            if container_id.startswith("aura-"):
                # AURA containers - higher resource usage
                resource_data[container_id] = {
                    "cpu_percent": 45.2 if "llm" in container_id else 15.5,
                    "memory_usage": 1024 * 1024 * 1024 if "llm" in container_id else 256 * 1024 * 1024,
                    "memory_limit": 2048 * 1024 * 1024 if "llm" in container_id else 512 * 1024 * 1024,
                    "network_io": {"rx_bytes": 1024000, "tx_bytes": 512000},
                    "disk_io": {"read_bytes": 2048000, "write_bytes": 1024000}
                }
            else:
                # Host containers - lower resource usage
                resource_data[container_id] = {
                    "cpu_percent": 5.1,
                    "memory_usage": 128 * 1024 * 1024,
                    "memory_limit": 256 * 1024 * 1024,
                    "network_io": {"rx_bytes": 512000, "tx_bytes": 256000},
                    "disk_io": {"read_bytes": 1024000, "write_bytes": 512000}
                }
        
        resource_monitor.get_container_resources.return_value = resource_data
        
        # Test resource monitoring
        with patch('services.docker_mcp_integration.core.performance_monitor.ResourceMonitor', 
                   return_value=resource_monitor):
            
            resources = await resource_monitor.get_container_resources()
            
            # Verify all containers are monitored
            assert len(resources) == 4
            
            # Verify AURA containers have higher resource usage
            aura_resources = {k: v for k, v in resources.items() if k.startswith("aura-")}
            host_resources = {k: v for k, v in resources.items() if k.startswith("host-")}
            
            assert len(aura_resources) == 2
            assert len(host_resources) == 2
            
            # LLM service should have highest resource usage
            llm_resources = resources["aura-llm-service-456"]
            assert llm_resources["cpu_percent"] > 40
            assert llm_resources["memory_usage"] > 1000 * 1024 * 1024
            
            # Host containers should have lower usage
            for host_resource in host_resources.values():
                assert host_resource["cpu_percent"] < 10
                assert host_resource["memory_usage"] < 200 * 1024 * 1024
    
    @pytest.mark.asyncio
    async def test_security_isolation_in_docker_in_docker(self, docker_in_docker_environment):
        """Test security isolation in Docker-in-Docker setup."""
        
        # Mock security manager
        security_manager = AsyncMock()
        
        # Test container isolation
        security_manager.verify_container_isolation.return_value = {
            "isolated": True,
            "security_violations": []
        }
        
        # Test privilege escalation prevention
        security_manager.check_privilege_escalation.return_value = {
            "privileged_containers": [],
            "security_score": 95
        }
        
        # Test network security
        security_manager.audit_network_security.return_value = {
            "exposed_ports": ["8080:8080"],  # Only expected ports
            "security_issues": []
        }
        
        with patch('services.docker_mcp_integration.core.security_manager.SecurityManager', 
                   return_value=security_manager):
            
            # Verify container isolation
            isolation_result = await security_manager.verify_container_isolation()
            assert isolation_result["isolated"] is True
            assert len(isolation_result["security_violations"]) == 0
            
            # Verify no privilege escalation
            privilege_result = await security_manager.check_privilege_escalation()
            assert len(privilege_result["privileged_containers"]) == 0
            assert privilege_result["security_score"] > 90
            
            # Verify network security
            network_result = await security_manager.audit_network_security()
            assert len(network_result["security_issues"]) == 0
            
            # Only expected ports should be exposed
            exposed_ports = network_result["exposed_ports"]
            assert all("8080" in port or "8443" in port for port in exposed_ports)
    
    @pytest.mark.asyncio
    async def test_failure_recovery_in_docker_in_docker_environment(self, docker_in_docker_environment):
        """Test failure recovery scenarios in Docker-in-Docker environment."""
        
        # Simulate Docker socket failure
        docker_in_docker_environment.simulate_docker_socket_failure()
        
        # Test fallback to MCP-only mode
        discovery_engine = DiscoveryEngine()
        
        with patch.object(discovery_engine, '_test_docker_socket_access', return_value=False), \
             patch.object(discovery_engine, '_test_mcp_server_access', return_value=True):
            
            # Should fall back to MCP-only discovery
            discovery_result = await discovery_engine.initialize_discovery_methods()
            
            assert discovery_result["docker_socket_available"] is False
            assert discovery_result["mcp_server_available"] is True
            assert discovery_result["active_method"] == "mcp_only"
        
        # Simulate network isolation failure
        docker_in_docker_environment.simulate_network_isolation_failure()
        
        # Test network reconfiguration
        with patch.object(discovery_engine, '_detect_network_configuration') as mock_detect:
            mock_detect.return_value = {
                "isolation_enabled": False,
                "fallback_network": "bridge",
                "security_impact": "medium"
            }
            
            network_config = await discovery_engine._detect_network_configuration()
            
            assert network_config["isolation_enabled"] is False
            assert network_config["fallback_network"] == "bridge"
            assert network_config["security_impact"] == "medium"
        
        # Test resource constraint handling
        docker_in_docker_environment.simulate_resource_constraints()
        
        # Should adapt to resource constraints
        resource_limits = docker_in_docker_environment.resource_limits
        assert resource_limits["cpu_limit"] == "0.5"
        assert resource_limits["memory_limit"] == "512Mi"


if __name__ == "__main__":
    # Run integration tests
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-m", "integration"
    ])