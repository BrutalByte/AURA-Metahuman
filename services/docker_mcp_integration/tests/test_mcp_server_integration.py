"""Integration tests for end-to-end MCP Server communication."""

import pytest
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta
from typing import Dict, Any, List

from ..core.docker_mcp_adapter import DockerMCPAdapter, DockerAPIRequest, DockerOperation
from ..core.mcp_session import MCPSessionManager, MCPSessionConfig
from ..core.mcp_client import MCPClient, MCPMessage
from ..core.discovery_engine import DiscoveryEngine
from ..core.service_manager import ServiceManager
from ..core.exceptions import MCPConnectionError, MCPProtocolError


@pytest.mark.integration
class TestMCPServerEndToEndIntegration:
    """Test end-to-end integration with MCP Server."""
    
    @pytest.fixture
    async def mcp_test_server(self):
        """Set up a mock MCP test server for integration testing."""
        
        class MockMCPServer:
            def __init__(self):
                self.tools = {
                    "docker_ps": {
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
                    "docker_inspect": {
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
                    "docker_logs": {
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
                    }
                }
                
                self.containers = [
                    {
                        "Id": "aura-web-server-123",
                        "Names": ["/aura-web-server"],
                        "Image": "aura/web-server:latest",
                        "State": "running",
                        "Status": "Up 2 hours",
                        "Ports": [{"PrivatePort": 8080, "PublicPort": 8080, "Type": "tcp"}],
                        "Labels": {"service": "web", "environment": "production"}
                    },
                    {
                        "Id": "aura-llm-service-456",
                        "Names": ["/aura-llm-service"],
                        "Image": "aura/llm-service:latest",
                        "State": "running",
                        "Status": "Up 1 hour",
                        "Ports": [{"PrivatePort": 8081, "Type": "tcp"}],
                        "Labels": {"service": "llm", "environment": "production"}
                    }
                ]
                
                self.message_id_counter = 1
            
            async def handle_request(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
                """Handle MCP requests."""
                
                if method == "initialize":
                    return {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {
                            "tools": {"listChanged": True},
                            "resources": {"subscribe": True, "listChanged": True}
                        },
                        "serverInfo": {
                            "name": "docker-desktop-mcp-test",
                            "version": "1.0.0"
                        }
                    }
                
                elif method == "tools/list":
                    return {"tools": list(self.tools.values())}
                
                elif method == "tools/call":
                    tool_name = params.get("name")
                    arguments = params.get("arguments", {})
                    
                    if tool_name == "docker_ps":
                        return {"content": [{"type": "text", "text": json.dumps(self.containers)}]}
                    
                    elif tool_name == "docker_inspect":
                        container_id = arguments.get("container")
                        container = next(
                            (c for c in self.containers if c["Id"] == container_id or container_id in c["Names"]),
                            None
                        )
                        if container:
                            detailed_container = {
                                **container,
                                "Config": {"Env": ["PATH=/usr/local/bin"], "Cmd": ["/app/start.sh"]},
                                "NetworkSettings": {"IPAddress": "172.17.0.2"},
                                "Mounts": [{"Source": "/data", "Destination": "/app/data", "Type": "bind"}]
                            }
                            return {"content": [{"type": "text", "text": json.dumps(detailed_container)}]}
                        else:
                            raise Exception("Container not found")
                    
                    elif tool_name == "docker_logs":
                        container_id = arguments.get("container")
                        if any(c["Id"] == container_id or container_id in c["Names"] for c in self.containers):
                            logs = f"Log entry 1 for {container_id}\nLog entry 2 for {container_id}\n"
                            return {"content": [{"type": "text", "text": logs}]}
                        else:
                            raise Exception("Container not found")
                
                raise Exception(f"Unknown method: {method}")
        
        server = MockMCPServer()
        yield server
    
    @pytest.fixture
    async def integration_session_manager(self, mcp_test_server):
        """Create session manager connected to test server."""
        
        config = MCPSessionConfig(
            server_url="http://localhost:3000",
            timeout=10.0,
            max_retries=3
        )
        
        session_manager = MCPSessionManager(config)
        
        # Mock the actual network communication to use test server
        async def mock_send_request(method: str, params: Dict[str, Any]) -> MCPMessage:
            try:
                result = await mcp_test_server.handle_request(method, params)
                return MCPMessage(
                    id=mcp_test_server.message_id_counter,
                    result=result
                )
            except Exception as e:
                return MCPMessage(
                    id=mcp_test_server.message_id_counter,
                    error={"code": -1, "message": str(e)}
                )
            finally:
                mcp_test_server.message_id_counter += 1
        
        session_manager.send_request = mock_send_request
        session_manager.is_active = lambda: True
        
        yield session_manager
    
    @pytest.fixture
    async def integration_adapter(self, integration_session_manager):
        """Create Docker MCP adapter for integration testing."""
        
        adapter = DockerMCPAdapter(integration_session_manager)
        await adapter.initialize()
        yield adapter
    
    @pytest.mark.asyncio
    async def test_full_container_list_workflow(self, integration_adapter):
        """Test complete workflow for listing containers."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={"all": True}
        )
        
        response = await integration_adapter.execute_docker_operation(request)
        
        assert response.success is True
        assert len(response.data) == 2
        
        # Verify AURA containers are properly identified
        aura_containers = [c for c in response.data if "aura" in c["Names"][0]]
        assert len(aura_containers) == 2
        
        web_container = next(c for c in aura_containers if "web-server" in c["Names"][0])
        assert web_container["Image"] == "aura/web-server:latest"
        assert web_container["State"] == "running"
        assert web_container["Labels"]["service"] == "web"
    
    @pytest.mark.asyncio
    async def test_container_inspection_workflow(self, integration_adapter):
        """Test complete workflow for inspecting containers."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_INSPECT,
            parameters={"container_id": "aura-web-server-123"}
        )
        
        response = await integration_adapter.execute_docker_operation(request)
        
        assert response.success is True
        assert response.data["Id"] == "aura-web-server-123"
        assert response.data["Names"] == ["/aura-web-server"]
        
        # Verify detailed information is present
        assert "Config" in response.data
        assert "NetworkSettings" in response.data
        assert "Mounts" in response.data
        assert response.data["NetworkSettings"]["IPAddress"] == "172.17.0.2"
    
    @pytest.mark.asyncio
    async def test_container_logs_workflow(self, integration_adapter):
        """Test complete workflow for retrieving container logs."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LOGS,
            parameters={
                "container_id": "aura-llm-service-456",
                "tail": 100,
                "timestamps": True
            }
        )
        
        response = await integration_adapter.execute_docker_operation(request)
        
        assert response.success is True
        assert "Log entry 1" in response.data
        assert "Log entry 2" in response.data
        assert "aura-llm-service-456" in response.data
    
    @pytest.mark.asyncio
    async def test_error_handling_container_not_found(self, integration_adapter):
        """Test error handling when container is not found."""
        
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_INSPECT,
            parameters={"container_id": "nonexistent-container"}
        )
        
        response = await integration_adapter.execute_docker_operation(request)
        
        assert response.success is False
        assert response.error_code == "CONTAINER_NOT_FOUND"
        assert "not found" in response.error.lower()
    
    @pytest.mark.asyncio
    async def test_concurrent_operations(self, integration_adapter):
        """Test concurrent MCP operations."""
        
        # Create multiple concurrent requests
        requests = [
            DockerAPIRequest(operation=DockerOperation.CONTAINER_LIST, parameters={}),
            DockerAPIRequest(operation=DockerOperation.CONTAINER_INSPECT, parameters={"container_id": "aura-web-server-123"}),
            DockerAPIRequest(operation=DockerOperation.CONTAINER_LOGS, parameters={"container_id": "aura-llm-service-456"}),
        ]
        
        # Execute concurrently
        tasks = [integration_adapter.execute_docker_operation(req) for req in requests]
        responses = await asyncio.gather(*tasks)
        
        # All should succeed
        assert all(r.success for r in responses)
        
        # Verify specific responses
        list_response, inspect_response, logs_response = responses
        
        assert len(list_response.data) == 2
        assert inspect_response.data["Id"] == "aura-web-server-123"
        assert "Log entry" in logs_response.data
    
    @pytest.mark.asyncio
    async def test_session_recovery_during_operation(self, integration_adapter, integration_session_manager):
        """Test session recovery during operation execution."""
        
        # Simulate session failure during operation
        original_send_request = integration_session_manager.send_request
        call_count = 0
        
        async def failing_send_request(method: str, params: Dict[str, Any]) -> MCPMessage:
            nonlocal call_count
            call_count += 1
            
            if call_count == 1:
                # First call fails
                raise MCPConnectionError("Connection lost")
            else:
                # Subsequent calls succeed
                return await original_send_request(method, params)
        
        integration_session_manager.send_request = failing_send_request
        
        # Mock session recovery
        with patch.object(integration_adapter, '_handle_connection_recovery', return_value=True):
            
            request = DockerAPIRequest(
                operation=DockerOperation.CONTAINER_LIST,
                parameters={}
            )
            
            response = await integration_adapter.execute_docker_operation(request)
            
            # Should succeed after recovery
            assert response.success is True
            assert len(response.data) == 2


@pytest.mark.integration
class TestAURAServiceIntegration:
    """Test integration with existing AURA services."""
    
    @pytest.fixture
    async def mock_aura_services(self):
        """Set up mock AURA services for integration testing."""
        
        class MockAURAServices:
            def __init__(self):
                self.knowledge_service = AsyncMock()
                self.memory_service = AsyncMock()
                self.llm_service = AsyncMock()
                
                # Mock knowledge service responses
                self.knowledge_service.store_container_topology.return_value = {"success": True}
                self.knowledge_service.query_container_relationships.return_value = {
                    "containers": ["aura-web-server", "aura-llm-service"],
                    "relationships": [{"from": "aura-web-server", "to": "aura-llm-service", "type": "depends_on"}]
                }
                
                # Mock memory service responses
                self.memory_service.store_container_events.return_value = {"success": True}
                self.memory_service.search_container_logs.return_value = {
                    "results": [{"container": "aura-web-server", "log": "Application started"}]
                }
                
                # Mock LLM service responses
                self.llm_service.analyze_container_status.return_value = {
                    "analysis": "All AURA services are running normally",
                    "recommendations": ["Consider scaling web-server for better performance"]
                }
        
        services = MockAURAServices()
        yield services
    
    @pytest.fixture
    async def service_manager_with_aura(self, mock_aura_services):
        """Create service manager with AURA service integration."""
        
        service_manager = ServiceManager()
        
        # Register AURA services
        service_manager.knowledge_client = mock_aura_services.knowledge_service
        service_manager.memory_client = mock_aura_services.memory_service
        service_manager.llm_client = mock_aura_services.llm_service
        
        yield service_manager
    
    @pytest.mark.asyncio
    async def test_knowledge_graph_integration(self, service_manager_with_aura, mock_aura_services):
        """Test integration with knowledge graph service."""
        
        # Mock container data
        container_data = [
            {
                "Id": "aura-web-server-123",
                "Names": ["/aura-web-server"],
                "Image": "aura/web-server:latest",
                "State": "running",
                "Labels": {"service": "web", "component": "frontend"}
            },
            {
                "Id": "aura-llm-service-456",
                "Names": ["/aura-llm-service"],
                "Image": "aura/llm-service:latest",
                "State": "running",
                "Labels": {"service": "llm", "component": "ai"}
            }
        ]
        
        # Store container topology
        result = await service_manager_with_aura.update_knowledge_graph(container_data)
        
        assert result["success"] is True
        
        # Verify knowledge service was called
        mock_aura_services.knowledge_service.store_container_topology.assert_called_once()
        call_args = mock_aura_services.knowledge_service.store_container_topology.call_args[0][0]
        
        assert len(call_args) == 2
        assert any(c["Names"] == ["/aura-web-server"] for c in call_args)
        assert any(c["Names"] == ["/aura-llm-service"] for c in call_args)
    
    @pytest.mark.asyncio
    async def test_memory_service_integration(self, service_manager_with_aura, mock_aura_services):
        """Test integration with memory service."""
        
        # Mock container events
        container_events = [
            {
                "Type": "container",
                "Action": "start",
                "Actor": {"ID": "aura-web-server-123", "Attributes": {"name": "aura-web-server"}},
                "time": datetime.utcnow().timestamp()
            },
            {
                "Type": "container",
                "Action": "health_status",
                "Actor": {"ID": "aura-llm-service-456", "Attributes": {"name": "aura-llm-service"}},
                "time": datetime.utcnow().timestamp()
            }
        ]
        
        # Store events in memory
        result = await service_manager_with_aura.store_container_events(container_events)
        
        assert result["success"] is True
        
        # Verify memory service was called
        mock_aura_services.memory_service.store_container_events.assert_called_once()
        call_args = mock_aura_services.memory_service.store_container_events.call_args[0][0]
        
        assert len(call_args) == 2
        assert any(e["Action"] == "start" for e in call_args)
        assert any(e["Action"] == "health_status" for e in call_args)
    
    @pytest.mark.asyncio
    async def test_llm_service_integration(self, service_manager_with_aura, mock_aura_services):
        """Test integration with LLM service for intelligent analysis."""
        
        # Mock container status data
        container_status = {
            "total_containers": 2,
            "running_containers": 2,
            "stopped_containers": 0,
            "containers": [
                {"name": "aura-web-server", "status": "healthy", "cpu_usage": 15.5, "memory_usage": 256},
                {"name": "aura-llm-service", "status": "healthy", "cpu_usage": 45.2, "memory_usage": 1024}
            ]
        }
        
        # Get AI analysis
        analysis = await service_manager_with_aura.get_intelligent_analysis(container_status)
        
        assert "analysis" in analysis
        assert "recommendations" in analysis
        assert "All AURA services are running normally" in analysis["analysis"]
        
        # Verify LLM service was called
        mock_aura_services.llm_service.analyze_container_status.assert_called_once()
        call_args = mock_aura_services.llm_service.analyze_container_status.call_args[0][0]
        
        assert call_args["total_containers"] == 2
        assert call_args["running_containers"] == 2
    
    @pytest.mark.asyncio
    async def test_cross_service_data_flow(self, service_manager_with_aura, mock_aura_services):
        """Test data flow across multiple AURA services."""
        
        # Simulate complete workflow: Docker data -> Knowledge Graph -> Memory -> LLM Analysis
        
        # Step 1: Container discovery
        container_data = [
            {
                "Id": "aura-web-server-123",
                "Names": ["/aura-web-server"],
                "State": "running",
                "Labels": {"service": "web"}
            }
        ]
        
        # Step 2: Store in knowledge graph
        kg_result = await service_manager_with_aura.update_knowledge_graph(container_data)
        assert kg_result["success"] is True
        
        # Step 3: Store events in memory
        events = [{"Type": "container", "Action": "start", "Actor": {"ID": "aura-web-server-123"}}]
        memory_result = await service_manager_with_aura.store_container_events(events)
        assert memory_result["success"] is True
        
        # Step 4: Get LLM analysis
        status = {"total_containers": 1, "running_containers": 1}
        analysis = await service_manager_with_aura.get_intelligent_analysis(status)
        assert "analysis" in analysis
        
        # Verify all services were called in sequence
        mock_aura_services.knowledge_service.store_container_topology.assert_called_once()
        mock_aura_services.memory_service.store_container_events.assert_called_once()
        mock_aura_services.llm_service.analyze_container_status.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_service_failure_handling(self, service_manager_with_aura, mock_aura_services):
        """Test handling of AURA service failures."""
        
        # Mock knowledge service failure
        mock_aura_services.knowledge_service.store_container_topology.side_effect = Exception("Knowledge service unavailable")
        
        container_data = [{"Id": "test", "Names": ["/test"]}]
        
        # Should handle failure gracefully
        result = await service_manager_with_aura.update_knowledge_graph(container_data)
        
        assert result["success"] is False
        assert "error" in result
        assert "Knowledge service unavailable" in result["error"]
    
    @pytest.mark.asyncio
    async def test_real_time_updates_integration(self, service_manager_with_aura, mock_aura_services):
        """Test real-time updates across AURA services."""
        
        # Mock real-time container event
        event = {
            "Type": "container",
            "Action": "die",
            "Actor": {"ID": "aura-web-server-123", "Attributes": {"name": "aura-web-server"}},
            "time": datetime.utcnow().timestamp()
        }
        
        # Process real-time update
        await service_manager_with_aura.process_real_time_event(event)
        
        # Should update both knowledge graph and memory
        mock_aura_services.knowledge_service.update_container_status.assert_called_once()
        mock_aura_services.memory_service.store_container_events.assert_called_once()
        
        # Should trigger analysis if critical event
        if event["Action"] in ["die", "kill", "oom"]:
            mock_aura_services.llm_service.analyze_container_failure.assert_called_once()


@pytest.mark.integration
class TestDockerInDockerScenarios:
    """Test Docker-in-Docker integration scenarios."""
    
    @pytest.fixture
    async def docker_in_docker_environment(self):
        """Set up Docker-in-Docker test environment."""
        
        class MockDockerInDockerEnv:
            def __init__(self):
                self.host_containers = [
                    {"Id": "host-container-1", "Names": ["/host-app"], "State": "running"},
                    {"Id": "host-container-2", "Names": ["/host-db"], "State": "running"}
                ]
                
                self.aura_containers = [
                    {"Id": "aura-web-server-123", "Names": ["/aura-web-server"], "State": "running"},
                    {"Id": "aura-llm-service-456", "Names": ["/aura-llm-service"], "State": "running"}
                ]
                
                self.docker_socket_mounted = True
                self.mcp_server_accessible = True
            
            def get_all_containers(self):
                return self.host_containers + self.aura_containers
            
            def simulate_socket_mount_failure(self):
                self.docker_socket_mounted = False
            
            def simulate_mcp_server_unavailable(self):
                self.mcp_server_accessible = False
        
        env = MockDockerInDockerEnv()
        yield env
    
    @pytest.mark.asyncio
    async def test_container_visibility_from_within_aura(self, docker_in_docker_environment):
        """Test that AURA can see both its own containers and host containers."""
        
        # Mock discovery engine
        discovery_engine = DiscoveryEngine()
        
        with patch.object(discovery_engine, '_discover_containers') as mock_discover:
            mock_discover.return_value = docker_in_docker_environment.get_all_containers()
            
            discovered_containers = await discovery_engine.discover_all_containers()
            
            assert len(discovered_containers) == 4
            
            # Should see host containers
            host_containers = [c for c in discovered_containers if "host-" in c["Id"]]
            assert len(host_containers) == 2
            
            # Should see AURA containers
            aura_containers = [c for c in discovered_containers if "aura-" in c["Id"]]
            assert len(aura_containers) == 2
    
    @pytest.mark.asyncio
    async def test_docker_socket_access_from_container(self, docker_in_docker_environment):
        """Test Docker socket access from within AURA containers."""
        
        from ..core.docker_socket_client import DockerSocketClient, DockerSocketConfig
        
        config = DockerSocketConfig(socket_path="/var/run/docker.sock")
        client = DockerSocketClient(config)
        
        if docker_in_docker_environment.docker_socket_mounted:
            # Mock successful socket access
            with patch.object(client, '_verify_socket_permissions'), \
                 patch.object(client, '_test_connection', return_value=True), \
                 patch('aiohttp.UnixConnector'), \
                 patch('aiohttp.ClientSession'):
                
                result = await client.connect()
                assert result is True
        else:
            # Mock socket mount failure
            with patch.object(client, '_verify_socket_permissions', 
                             side_effect=Exception("Socket not accessible")):
                
                result = await client.connect()
                assert result is False
    
    @pytest.mark.asyncio
    async def test_network_isolation_and_communication(self, docker_in_docker_environment):
        """Test network isolation and communication in Docker-in-Docker setup."""
        
        # Mock network discovery
        network_info = {
            "aura_internal": {
                "containers": ["aura-web-server-123", "aura-llm-service-456"],
                "subnet": "172.20.0.0/16",
                "isolated": True
            },
            "bridge": {
                "containers": ["host-container-1", "host-container-2"],
                "subnet": "172.17.0.0/16",
                "isolated": False
            }
        }
        
        discovery_engine = DiscoveryEngine()
        
        with patch.object(discovery_engine, '_discover_networks') as mock_discover:
            mock_discover.return_value = network_info
            
            networks = await discovery_engine.discover_container_networks()
            
            # AURA should be on isolated network
            aura_network = networks["aura_internal"]
            assert aura_network["isolated"] is True
            assert len(aura_network["containers"]) == 2
            
            # Host containers on different network
            host_network = networks["bridge"]
            assert host_network["isolated"] is False
    
    @pytest.mark.asyncio
    async def test_volume_mount_detection(self, docker_in_docker_environment):
        """Test detection of volume mounts in Docker-in-Docker setup."""
        
        # Mock volume information
        volume_mounts = {
            "aura-web-server-123": [
                {"Source": "/var/run/docker.sock", "Destination": "/var/run/docker.sock", "Type": "bind"},
                {"Source": "aura_data", "Destination": "/app/data", "Type": "volume"}
            ],
            "aura-llm-service-456": [
                {"Source": "aura_models", "Destination": "/app/models", "Type": "volume"}
            ]
        }
        
        discovery_engine = DiscoveryEngine()
        
        with patch.object(discovery_engine, '_discover_volume_mounts') as mock_discover:
            mock_discover.return_value = volume_mounts
            
            mounts = await discovery_engine.discover_volume_mounts()
            
            # Verify Docker socket is mounted for web server
            web_mounts = mounts["aura-web-server-123"]
            docker_socket_mount = next(
                (m for m in web_mounts if "docker.sock" in m["Source"]), 
                None
            )
            assert docker_socket_mount is not None
            assert docker_socket_mount["Type"] == "bind"
    
    @pytest.mark.asyncio
    async def test_container_lifecycle_management_from_within(self, docker_in_docker_environment):
        """Test managing container lifecycle from within AURA containers."""
        
        from ..core.docker_mcp_adapter import DockerMCPAdapter
        from ..core.mcp_session import MCPSessionManager, MCPSessionConfig
        
        # Mock session manager
        session_config = MCPSessionConfig(server_url="http://host.docker.internal:3000")
        session_manager = MCPSessionManager(session_config)
        session_manager.is_active = lambda: True
        
        # Mock successful container operations
        async def mock_send_request(method: str, params: Dict[str, Any]):
            if method == "tools/call":
                tool_name = params.get("name")
                if tool_name == "docker_restart":
                    return MCPMessage(id=1, result={"success": True})
                elif tool_name == "docker_ps":
                    return MCPMessage(id=1, result={"content": [{"type": "text", "text": "[]"}]})
            return MCPMessage(id=1, result={})
        
        session_manager.send_request = mock_send_request
        
        adapter = DockerMCPAdapter(session_manager)
        
        # Test restarting AURA service from within
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_RESTART,
            parameters={"container_id": "aura-llm-service-456"}
        )
        
        # Add restart mapping
        from ..core.docker_mcp_adapter import MCPToolMapping
        adapter.tool_mappings[DockerOperation.CONTAINER_RESTART] = MCPToolMapping(
            docker_operation=DockerOperation.CONTAINER_RESTART,
            mcp_tool_name="docker_restart",
            parameter_mapping={"container_id": "container"}
        )
        
        response = await adapter.execute_docker_operation(request)
        
        # Should be able to restart its own services
        assert response.success is True
    
    @pytest.mark.asyncio
    async def test_resource_monitoring_across_containers(self, docker_in_docker_environment):
        """Test resource monitoring across all containers in Docker-in-Docker setup."""
        
        # Mock resource usage data
        resource_data = {
            "aura-web-server-123": {
                "cpu_percent": 15.5,
                "memory_usage": 256 * 1024 * 1024,  # 256MB
                "memory_limit": 512 * 1024 * 1024,  # 512MB
                "network_io": {"rx_bytes": 1024000, "tx_bytes": 2048000}
            },
            "aura-llm-service-456": {
                "cpu_percent": 45.2,
                "memory_usage": 1024 * 1024 * 1024,  # 1GB
                "memory_limit": 2048 * 1024 * 1024,  # 2GB
                "network_io": {"rx_bytes": 5120000, "tx_bytes": 1024000}
            },
            "host-container-1": {
                "cpu_percent": 5.1,
                "memory_usage": 128 * 1024 * 1024,  # 128MB
                "memory_limit": 256 * 1024 * 1024,  # 256MB
                "network_io": {"rx_bytes": 512000, "tx_bytes": 256000}
            }
        }
        
        discovery_engine = DiscoveryEngine()
        
        with patch.object(discovery_engine, '_collect_resource_metrics') as mock_collect:
            mock_collect.return_value = resource_data
            
            metrics = await discovery_engine.collect_all_container_metrics()
            
            # Should collect metrics for all containers
            assert len(metrics) == 3
            
            # AURA containers should have higher resource usage
            aura_metrics = {k: v for k, v in metrics.items() if "aura-" in k}
            assert len(aura_metrics) == 2
            
            # LLM service should have highest CPU usage
            llm_metrics = metrics["aura-llm-service-456"]
            assert llm_metrics["cpu_percent"] > 40