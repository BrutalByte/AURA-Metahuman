"""Integration tests for AURA service interactions with Docker MCP integration."""

import pytest
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta
from typing import Dict, Any, List

from ..core.service_manager import ServiceManager
from ..core.knowledge_graph_integration import KnowledgeGraphIntegration
from ..core.memory_integration import MemoryIntegration
from ..core.llm_integration import LLMIntegration
from ..core.docker_mcp_adapter import DockerMCPAdapter, DockerAPIRequest, DockerOperation
from ..core.exceptions import ServiceIntegrationError


@pytest.mark.integration
class TestKnowledgeGraphIntegration:
    """Test integration with AURA's knowledge graph service."""
    
    @pytest.fixture
    async def mock_knowledge_service(self):
        """Mock knowledge graph service."""
        
        class MockKnowledgeService:
            def __init__(self):
                self.stored_data = {}
                self.relationships = []
                self.queries_executed = []
            
            async def store_container_topology(self, containers: List[Dict[str, Any]]) -> Dict[str, Any]:
                """Store container topology in knowledge graph."""
                for container in containers:
                    self.stored_data[container["Id"]] = container
                
                # Create relationships based on labels and networks
                for container in containers:
                    if "depends_on" in container.get("Labels", {}):
                        dependency = container["Labels"]["depends_on"]
                        self.relationships.append({
                            "from": container["Id"],
                            "to": dependency,
                            "type": "depends_on"
                        })
                
                return {"success": True, "stored_containers": len(containers)}
            
            async def query_container_relationships(self, container_id: str) -> Dict[str, Any]:
                """Query container relationships."""
                query = f"MATCH (c:Container {{id: '{container_id}'}})-[r]-(related) RETURN related, r"
                self.queries_executed.append(query)
                
                related = [r for r in self.relationships if r["from"] == container_id or r["to"] == container_id]
                return {"relationships": related, "query": query}
            
            async def update_container_status(self, container_id: str, status: str) -> Dict[str, Any]:
                """Update container status."""
                if container_id in self.stored_data:
                    self.stored_data[container_id]["State"] = status
                    return {"success": True, "updated": container_id}
                return {"success": False, "error": "Container not found"}
            
            async def get_aura_service_topology(self) -> Dict[str, Any]:
                """Get AURA service topology."""
                aura_containers = {k: v for k, v in self.stored_data.items() if "aura-" in v.get("Names", [""])[0]}
                
                topology = {
                    "services": list(aura_containers.keys()),
                    "relationships": [r for r in self.relationships if any("aura-" in c for c in [r["from"], r["to"]])],
                    "health_status": {k: v.get("State", "unknown") for k, v in aura_containers.items()}
                }
                
                return topology
        
        service = MockKnowledgeService()
        yield service
    
    @pytest.fixture
    async def knowledge_integration(self, mock_knowledge_service):
        """Create knowledge graph integration."""
        integration = KnowledgeGraphIntegration()
        integration.knowledge_client = mock_knowledge_service
        yield integration
    
    @pytest.mark.asyncio
    async def test_store_aura_container_topology(self, knowledge_integration, mock_knowledge_service):
        """Test storing AURA container topology in knowledge graph."""
        
        containers = [
            {
                "Id": "aura-web-server-123",
                "Names": ["/aura-web-server"],
                "Image": "aura/web-server:latest",
                "State": "running",
                "Labels": {
                    "service": "web",
                    "component": "frontend",
                    "depends_on": "aura-llm-service-456"
                },
                "NetworkSettings": {
                    "Networks": {
                        "aura_internal": {"IPAddress": "172.20.0.2"}
                    }
                }
            },
            {
                "Id": "aura-llm-service-456",
                "Names": ["/aura-llm-service"],
                "Image": "aura/llm-service:latest",
                "State": "running",
                "Labels": {
                    "service": "llm",
                    "component": "ai",
                    "depends_on": "aura-memory-service-789"
                },
                "NetworkSettings": {
                    "Networks": {
                        "aura_internal": {"IPAddress": "172.20.0.3"}
                    }
                }
            },
            {
                "Id": "aura-memory-service-789",
                "Names": ["/aura-memory-service"],
                "Image": "aura/memory-service:latest",
                "State": "running",
                "Labels": {
                    "service": "memory",
                    "component": "storage"
                },
                "NetworkSettings": {
                    "Networks": {
                        "aura_internal": {"IPAddress": "172.20.0.4"}
                    }
                }
            }
        ]
        
        result = await knowledge_integration.store_container_topology(containers)
        
        assert result["success"] is True
        assert result["stored_containers"] == 3
        
        # Verify data was stored
        assert len(mock_knowledge_service.stored_data) == 3
        assert "aura-web-server-123" in mock_knowledge_service.stored_data
        
        # Verify relationships were created
        assert len(mock_knowledge_service.relationships) == 2
        web_dependency = next(r for r in mock_knowledge_service.relationships if r["from"] == "aura-web-server-123")
        assert web_dependency["to"] == "aura-llm-service-456"
        assert web_dependency["type"] == "depends_on"
    
    @pytest.mark.asyncio
    async def test_query_aura_service_dependencies(self, knowledge_integration, mock_knowledge_service):
        """Test querying AURA service dependencies."""
        
        # Pre-populate with data
        await mock_knowledge_service.store_container_topology([
            {
                "Id": "aura-web-server-123",
                "Names": ["/aura-web-server"],
                "Labels": {"depends_on": "aura-llm-service-456"}
            },
            {
                "Id": "aura-llm-service-456",
                "Names": ["/aura-llm-service"],
                "Labels": {}
            }
        ])
        
        # Query dependencies
        result = await knowledge_integration.query_service_dependencies("aura-web-server-123")
        
        assert "relationships" in result
        assert len(result["relationships"]) == 1
        assert result["relationships"][0]["to"] == "aura-llm-service-456"
        
        # Verify query was executed
        assert len(mock_knowledge_service.queries_executed) == 1
        assert "aura-web-server-123" in mock_knowledge_service.queries_executed[0]
    
    @pytest.mark.asyncio
    async def test_update_container_health_status(self, knowledge_integration, mock_knowledge_service):
        """Test updating container health status in knowledge graph."""
        
        # Pre-populate with container
        await mock_knowledge_service.store_container_topology([
            {
                "Id": "aura-web-server-123",
                "Names": ["/aura-web-server"],
                "State": "running"
            }
        ])
        
        # Update status
        result = await knowledge_integration.update_container_health("aura-web-server-123", "unhealthy")
        
        assert result["success"] is True
        assert result["updated"] == "aura-web-server-123"
        
        # Verify status was updated
        container = mock_knowledge_service.stored_data["aura-web-server-123"]
        assert container["State"] == "unhealthy"
    
    @pytest.mark.asyncio
    async def test_get_aura_system_overview(self, knowledge_integration, mock_knowledge_service):
        """Test getting AURA system overview from knowledge graph."""
        
        # Pre-populate with AURA services
        await mock_knowledge_service.store_container_topology([
            {
                "Id": "aura-web-server-123",
                "Names": ["/aura-web-server"],
                "State": "running",
                "Labels": {"depends_on": "aura-llm-service-456"}
            },
            {
                "Id": "aura-llm-service-456",
                "Names": ["/aura-llm-service"],
                "State": "running"
            },
            {
                "Id": "non-aura-container-789",
                "Names": ["/other-service"],
                "State": "running"
            }
        ])
        
        # Get system overview
        overview = await knowledge_integration.get_system_overview()
        
        assert "services" in overview
        assert "relationships" in overview
        assert "health_status" in overview
        
        # Should only include AURA services
        assert len(overview["services"]) == 2
        assert "aura-web-server-123" in overview["services"]
        assert "aura-llm-service-456" in overview["services"]
        assert "non-aura-container-789" not in overview["services"]
        
        # Should include health status
        assert overview["health_status"]["aura-web-server-123"] == "running"
        assert overview["health_status"]["aura-llm-service-456"] == "running"


@pytest.mark.integration
class TestMemoryServiceIntegration:
    """Test integration with AURA's memory service."""
    
    @pytest.fixture
    async def mock_memory_service(self):
        """Mock memory service."""
        
        class MockMemoryService:
            def __init__(self):
                self.stored_events = []
                self.stored_logs = []
                self.embeddings = {}
            
            async def store_container_events(self, events: List[Dict[str, Any]]) -> Dict[str, Any]:
                """Store container events with embeddings."""
                for event in events:
                    # Generate mock embedding
                    event_text = f"{event['Type']} {event['Action']} {event.get('Actor', {}).get('ID', '')}"
                    embedding = [0.1] * 384  # Mock 384-dimensional embedding
                    
                    event_with_embedding = {
                        **event,
                        "embedding": embedding,
                        "stored_at": datetime.utcnow().isoformat()
                    }
                    
                    self.stored_events.append(event_with_embedding)
                    self.embeddings[event.get("Actor", {}).get("ID", "")] = embedding
                
                return {"success": True, "stored_events": len(events)}
            
            async def store_container_logs(self, container_id: str, logs: str) -> Dict[str, Any]:
                """Store container logs with semantic indexing."""
                log_entries = logs.split('\n')
                
                for log_entry in log_entries:
                    if log_entry.strip():
                        # Generate mock embedding for log entry
                        embedding = [0.2] * 384
                        
                        log_with_embedding = {
                            "container_id": container_id,
                            "log_entry": log_entry,
                            "embedding": embedding,
                            "timestamp": datetime.utcnow().isoformat()
                        }
                        
                        self.stored_logs.append(log_with_embedding)
                
                return {"success": True, "stored_logs": len(log_entries)}
            
            async def search_container_events(self, query: str, limit: int = 10) -> Dict[str, Any]:
                """Search container events semantically."""
                # Mock semantic search
                query_embedding = [0.15] * 384
                
                # Simple similarity calculation (mock)
                results = []
                for event in self.stored_events:
                    if query.lower() in event.get("Action", "").lower():
                        similarity = 0.9  # Mock high similarity
                        results.append({
                            "event": event,
                            "similarity": similarity
                        })
                
                return {"results": results[:limit], "query": query}
            
            async def get_container_timeline(self, container_id: str) -> Dict[str, Any]:
                """Get container event timeline."""
                container_events = [e for e in self.stored_events if e.get("Actor", {}).get("ID") == container_id]
                container_logs = [l for l in self.stored_logs if l["container_id"] == container_id]
                
                timeline = sorted(
                    container_events + container_logs,
                    key=lambda x: x.get("time", x.get("timestamp", 0))
                )
                
                return {"timeline": timeline, "container_id": container_id}
        
        service = MockMemoryService()
        yield service
    
    @pytest.fixture
    async def memory_integration(self, mock_memory_service):
        """Create memory service integration."""
        integration = MemoryIntegration()
        integration.memory_client = mock_memory_service
        yield integration
    
    @pytest.mark.asyncio
    async def test_store_aura_container_events(self, memory_integration, mock_memory_service):
        """Test storing AURA container events in memory service."""
        
        events = [
            {
                "Type": "container",
                "Action": "start",
                "Actor": {
                    "ID": "aura-web-server-123",
                    "Attributes": {
                        "name": "aura-web-server",
                        "image": "aura/web-server:latest"
                    }
                },
                "time": datetime.utcnow().timestamp()
            },
            {
                "Type": "container",
                "Action": "health_status",
                "Actor": {
                    "ID": "aura-llm-service-456",
                    "Attributes": {
                        "name": "aura-llm-service",
                        "health": "healthy"
                    }
                },
                "time": datetime.utcnow().timestamp()
            }
        ]
        
        result = await memory_integration.store_container_events(events)
        
        assert result["success"] is True
        assert result["stored_events"] == 2
        
        # Verify events were stored with embeddings
        assert len(mock_memory_service.stored_events) == 2
        
        stored_event = mock_memory_service.stored_events[0]
        assert stored_event["Type"] == "container"
        assert stored_event["Action"] == "start"
        assert "embedding" in stored_event
        assert len(stored_event["embedding"]) == 384
    
    @pytest.mark.asyncio
    async def test_store_aura_service_logs(self, memory_integration, mock_memory_service):
        """Test storing AURA service logs in memory service."""
        
        logs = """
        2024-01-01 10:00:00 INFO Starting AURA web server
        2024-01-01 10:00:01 INFO Loading configuration
        2024-01-01 10:00:02 INFO Connecting to LLM service
        2024-01-01 10:00:03 INFO Server ready on port 8080
        2024-01-01 10:00:04 ERROR Failed to connect to memory service
        2024-01-01 10:00:05 INFO Retrying memory service connection
        """
        
        result = await memory_integration.store_container_logs("aura-web-server-123", logs)
        
        assert result["success"] is True
        assert result["stored_logs"] > 0
        
        # Verify logs were stored with embeddings
        web_server_logs = [l for l in mock_memory_service.stored_logs if l["container_id"] == "aura-web-server-123"]
        assert len(web_server_logs) > 0
        
        # Check specific log entries
        info_logs = [l for l in web_server_logs if "INFO" in l["log_entry"]]
        error_logs = [l for l in web_server_logs if "ERROR" in l["log_entry"]]
        
        assert len(info_logs) > 0
        assert len(error_logs) > 0
        
        # Verify embeddings
        for log in web_server_logs:
            assert "embedding" in log
            assert len(log["embedding"]) == 384
    
    @pytest.mark.asyncio
    async def test_semantic_search_container_events(self, memory_integration, mock_memory_service):
        """Test semantic search of container events."""
        
        # Pre-populate with events
        events = [
            {
                "Type": "container",
                "Action": "start",
                "Actor": {"ID": "aura-web-server-123"},
                "time": datetime.utcnow().timestamp()
            },
            {
                "Type": "container",
                "Action": "stop",
                "Actor": {"ID": "aura-llm-service-456"},
                "time": datetime.utcnow().timestamp()
            }
        ]
        
        await memory_integration.store_container_events(events)
        
        # Search for start events
        search_result = await memory_integration.search_events("start")
        
        assert "results" in search_result
        assert len(search_result["results"]) > 0
        
        # Should find the start event
        start_result = search_result["results"][0]
        assert start_result["event"]["Action"] == "start"
        assert start_result["similarity"] > 0.5
    
    @pytest.mark.asyncio
    async def test_get_aura_service_timeline(self, memory_integration, mock_memory_service):
        """Test getting AURA service timeline."""
        
        container_id = "aura-web-server-123"
        
        # Store events
        events = [
            {
                "Type": "container",
                "Action": "create",
                "Actor": {"ID": container_id},
                "time": datetime.utcnow().timestamp() - 3600  # 1 hour ago
            },
            {
                "Type": "container",
                "Action": "start",
                "Actor": {"ID": container_id},
                "time": datetime.utcnow().timestamp() - 3500  # 58 minutes ago
            }
        ]
        
        await memory_integration.store_container_events(events)
        
        # Store logs
        logs = "2024-01-01 10:00:00 INFO Service started successfully"
        await memory_integration.store_container_logs(container_id, logs)
        
        # Get timeline
        timeline = await memory_integration.get_container_timeline(container_id)
        
        assert "timeline" in timeline
        assert timeline["container_id"] == container_id
        assert len(timeline["timeline"]) >= 3  # 2 events + 1 log entry
        
        # Timeline should be sorted by time
        timestamps = [item.get("time", item.get("timestamp", 0)) for item in timeline["timeline"]]
        assert timestamps == sorted(timestamps)


@pytest.mark.integration
class TestLLMServiceIntegration:
    """Test integration with AURA's LLM service."""
    
    @pytest.fixture
    async def mock_llm_service(self):
        """Mock LLM service."""
        
        class MockLLMService:
            def __init__(self):
                self.analysis_history = []
                self.recommendations = []
            
            async def analyze_container_status(self, container_data: Dict[str, Any]) -> Dict[str, Any]:
                """Analyze container status and provide insights."""
                
                total_containers = container_data.get("total_containers", 0)
                running_containers = container_data.get("running_containers", 0)
                containers = container_data.get("containers", [])
                
                # Generate analysis based on data
                analysis = []
                recommendations = []
                
                if running_containers == total_containers:
                    analysis.append("All AURA services are running normally.")
                else:
                    stopped_count = total_containers - running_containers
                    analysis.append(f"{stopped_count} AURA services are not running.")
                    recommendations.append("Investigate stopped services and restart if necessary.")
                
                # Analyze resource usage
                high_cpu_services = [c for c in containers if c.get("cpu_usage", 0) > 80]
                if high_cpu_services:
                    analysis.append(f"{len(high_cpu_services)} services have high CPU usage.")
                    recommendations.append("Consider scaling high-usage services or optimizing performance.")
                
                high_memory_services = [c for c in containers if c.get("memory_usage", 0) / c.get("memory_limit", 1) > 0.8]
                if high_memory_services:
                    analysis.append(f"{len(high_memory_services)} services have high memory usage.")
                    recommendations.append("Monitor memory usage and consider increasing limits.")
                
                result = {
                    "analysis": " ".join(analysis),
                    "recommendations": recommendations,
                    "health_score": (running_containers / total_containers) * 100 if total_containers > 0 else 0,
                    "analyzed_at": datetime.utcnow().isoformat()
                }
                
                self.analysis_history.append(result)
                return result
            
            async def generate_docker_commands(self, intent: str, context: Dict[str, Any]) -> Dict[str, Any]:
                """Generate Docker commands based on natural language intent."""
                
                commands = []
                
                if "restart" in intent.lower():
                    if "service" in context:
                        service_name = context["service"]
                        commands.append(f"docker restart {service_name}")
                    else:
                        commands.append("docker restart $(docker ps -q)")
                
                elif "scale" in intent.lower():
                    if "service" in context and "replicas" in context:
                        service_name = context["service"]
                        replicas = context["replicas"]
                        commands.append(f"docker service scale {service_name}={replicas}")
                
                elif "logs" in intent.lower():
                    if "service" in context:
                        service_name = context["service"]
                        commands.append(f"docker logs -f {service_name}")
                
                return {
                    "commands": commands,
                    "intent": intent,
                    "confidence": 0.9 if commands else 0.1
                }
            
            async def analyze_container_failure(self, failure_data: Dict[str, Any]) -> Dict[str, Any]:
                """Analyze container failure and suggest remediation."""
                
                container_id = failure_data.get("container_id", "unknown")
                failure_reason = failure_data.get("reason", "unknown")
                exit_code = failure_data.get("exit_code", 0)
                
                analysis = f"Container {container_id} failed with exit code {exit_code}."
                remediation_steps = []
                
                if exit_code == 125:
                    analysis += " This indicates a Docker daemon error."
                    remediation_steps.extend([
                        "Check Docker daemon status",
                        "Verify container configuration",
                        "Check available resources"
                    ])
                elif exit_code == 126:
                    analysis += " This indicates the container command is not executable."
                    remediation_steps.extend([
                        "Check file permissions",
                        "Verify command path",
                        "Review Dockerfile CMD/ENTRYPOINT"
                    ])
                elif exit_code == 127:
                    analysis += " This indicates the container command was not found."
                    remediation_steps.extend([
                        "Verify command exists in container",
                        "Check PATH environment variable",
                        "Review container image"
                    ])
                else:
                    analysis += " This indicates an application-specific error."
                    remediation_steps.extend([
                        "Check application logs",
                        "Verify configuration",
                        "Check dependencies"
                    ])
                
                return {
                    "analysis": analysis,
                    "remediation_steps": remediation_steps,
                    "severity": "high" if exit_code != 0 else "low",
                    "analyzed_at": datetime.utcnow().isoformat()
                }
        
        service = MockLLMService()
        yield service
    
    @pytest.fixture
    async def llm_integration(self, mock_llm_service):
        """Create LLM service integration."""
        integration = LLMIntegration()
        integration.llm_client = mock_llm_service
        yield integration
    
    @pytest.mark.asyncio
    async def test_analyze_aura_system_health(self, llm_integration, mock_llm_service):
        """Test analyzing AURA system health with LLM."""
        
        container_data = {
            "total_containers": 3,
            "running_containers": 3,
            "stopped_containers": 0,
            "containers": [
                {
                    "name": "aura-web-server",
                    "status": "running",
                    "cpu_usage": 15.5,
                    "memory_usage": 256 * 1024 * 1024,
                    "memory_limit": 512 * 1024 * 1024
                },
                {
                    "name": "aura-llm-service",
                    "status": "running",
                    "cpu_usage": 45.2,
                    "memory_usage": 1024 * 1024 * 1024,
                    "memory_limit": 2048 * 1024 * 1024
                },
                {
                    "name": "aura-memory-service",
                    "status": "running",
                    "cpu_usage": 25.1,
                    "memory_usage": 512 * 1024 * 1024,
                    "memory_limit": 1024 * 1024 * 1024
                }
            ]
        }
        
        analysis = await llm_integration.analyze_system_health(container_data)
        
        assert "analysis" in analysis
        assert "recommendations" in analysis
        assert "health_score" in analysis
        
        # Should indicate healthy system
        assert "All AURA services are running normally" in analysis["analysis"]
        assert analysis["health_score"] == 100.0
        
        # Verify analysis was stored
        assert len(mock_llm_service.analysis_history) == 1
    
    @pytest.mark.asyncio
    async def test_generate_docker_management_commands(self, llm_integration, mock_llm_service):
        """Test generating Docker management commands from natural language."""
        
        test_cases = [
            {
                "intent": "restart the web server service",
                "context": {"service": "aura-web-server"},
                "expected_command": "docker restart aura-web-server"
            },
            {
                "intent": "scale the LLM service to 3 replicas",
                "context": {"service": "aura-llm-service", "replicas": 3},
                "expected_command": "docker service scale aura-llm-service=3"
            },
            {
                "intent": "show logs for memory service",
                "context": {"service": "aura-memory-service"},
                "expected_command": "docker logs -f aura-memory-service"
            }
        ]
        
        for test_case in test_cases:
            result = await llm_integration.generate_docker_commands(
                test_case["intent"],
                test_case["context"]
            )
            
            assert "commands" in result
            assert len(result["commands"]) > 0
            assert test_case["expected_command"] in result["commands"]
            assert result["confidence"] > 0.5
    
    @pytest.mark.asyncio
    async def test_analyze_container_failure_scenarios(self, llm_integration, mock_llm_service):
        """Test analyzing different container failure scenarios."""
        
        failure_scenarios = [
            {
                "container_id": "aura-web-server-123",
                "reason": "exit",
                "exit_code": 125,
                "expected_analysis": "Docker daemon error"
            },
            {
                "container_id": "aura-llm-service-456",
                "reason": "exit",
                "exit_code": 126,
                "expected_analysis": "not executable"
            },
            {
                "container_id": "aura-memory-service-789",
                "reason": "exit",
                "exit_code": 127,
                "expected_analysis": "not found"
            }
        ]
        
        for scenario in failure_scenarios:
            analysis = await llm_integration.analyze_container_failure(scenario)
            
            assert "analysis" in analysis
            assert "remediation_steps" in analysis
            assert "severity" in analysis
            
            # Check specific analysis content
            assert scenario["expected_analysis"] in analysis["analysis"]
            assert len(analysis["remediation_steps"]) > 0
            assert analysis["severity"] == "high"  # Non-zero exit codes are high severity
    
    @pytest.mark.asyncio
    async def test_intelligent_resource_optimization(self, llm_integration, mock_llm_service):
        """Test intelligent resource optimization recommendations."""
        
        # Scenario with resource constraints
        container_data = {
            "total_containers": 2,
            "running_containers": 2,
            "containers": [
                {
                    "name": "aura-web-server",
                    "status": "running",
                    "cpu_usage": 85.0,  # High CPU
                    "memory_usage": 400 * 1024 * 1024,
                    "memory_limit": 512 * 1024 * 1024
                },
                {
                    "name": "aura-llm-service",
                    "status": "running",
                    "cpu_usage": 30.0,
                    "memory_usage": 1800 * 1024 * 1024,  # High memory usage
                    "memory_limit": 2048 * 1024 * 1024
                }
            ]
        }
        
        analysis = await llm_integration.analyze_system_health(container_data)
        
        # Should detect resource issues
        assert "high CPU usage" in analysis["analysis"]
        assert "high memory usage" in analysis["analysis"]
        
        # Should provide optimization recommendations
        recommendations = analysis["recommendations"]
        assert any("scaling" in rec.lower() or "performance" in rec.lower() for rec in recommendations)
        assert any("memory" in rec.lower() for rec in recommendations)


@pytest.mark.integration
class TestCrossServiceWorkflows:
    """Test complete workflows across multiple AURA services."""
    
    @pytest.fixture
    async def integrated_service_manager(self):
        """Create service manager with all AURA service integrations."""
        
        service_manager = ServiceManager()
        
        # Mock all services
        service_manager.knowledge_client = AsyncMock()
        service_manager.memory_client = AsyncMock()
        service_manager.llm_client = AsyncMock()
        service_manager.docker_adapter = AsyncMock()
        
        # Configure mock responses
        service_manager.knowledge_client.store_container_topology.return_value = {"success": True}
        service_manager.memory_client.store_container_events.return_value = {"success": True}
        service_manager.llm_client.analyze_container_status.return_value = {
            "analysis": "System healthy",
            "recommendations": []
        }
        
        yield service_manager
    
    @pytest.mark.asyncio
    async def test_complete_container_discovery_workflow(self, integrated_service_manager):
        """Test complete container discovery and analysis workflow."""
        
        # Mock Docker container discovery
        containers = [
            {
                "Id": "aura-web-server-123",
                "Names": ["/aura-web-server"],
                "State": "running",
                "Labels": {"service": "web"}
            },
            {
                "Id": "aura-llm-service-456",
                "Names": ["/aura-llm-service"],
                "State": "running",
                "Labels": {"service": "llm"}
            }
        ]
        
        integrated_service_manager.docker_adapter.execute_docker_operation.return_value.success = True
        integrated_service_manager.docker_adapter.execute_docker_operation.return_value.data = containers
        
        # Execute complete workflow
        result = await integrated_service_manager.execute_discovery_workflow()
        
        # Verify all services were called in sequence
        integrated_service_manager.docker_adapter.execute_docker_operation.assert_called()
        integrated_service_manager.knowledge_client.store_container_topology.assert_called_with(containers)
        integrated_service_manager.llm_client.analyze_container_status.assert_called()
        
        assert result["success"] is True
        assert result["containers_discovered"] == 2
    
    @pytest.mark.asyncio
    async def test_container_failure_response_workflow(self, integrated_service_manager):
        """Test complete container failure response workflow."""
        
        # Mock container failure event
        failure_event = {
            "Type": "container",
            "Action": "die",
            "Actor": {
                "ID": "aura-web-server-123",
                "Attributes": {"name": "aura-web-server", "exitCode": "1"}
            },
            "time": datetime.utcnow().timestamp()
        }
        
        # Configure LLM analysis response
        integrated_service_manager.llm_client.analyze_container_failure.return_value = {
            "analysis": "Application error detected",
            "remediation_steps": ["Check logs", "Restart service"],
            "severity": "high"
        }
        
        # Execute failure response workflow
        result = await integrated_service_manager.handle_container_failure(failure_event)
        
        # Verify complete workflow execution
        integrated_service_manager.memory_client.store_container_events.assert_called_with([failure_event])
        integrated_service_manager.knowledge_client.update_container_status.assert_called_with(
            "aura-web-server-123", "failed"
        )
        integrated_service_manager.llm_client.analyze_container_failure.assert_called()
        
        assert result["success"] is True
        assert result["severity"] == "high"
        assert len(result["remediation_steps"]) > 0
    
    @pytest.mark.asyncio
    async def test_real_time_monitoring_workflow(self, integrated_service_manager):
        """Test real-time monitoring and alerting workflow."""
        
        # Mock real-time events
        events = [
            {
                "Type": "container",
                "Action": "health_status",
                "Actor": {"ID": "aura-web-server-123", "Attributes": {"health": "unhealthy"}},
                "time": datetime.utcnow().timestamp()
            },
            {
                "Type": "container",
                "Action": "oom",
                "Actor": {"ID": "aura-llm-service-456", "Attributes": {"name": "aura-llm-service"}},
                "time": datetime.utcnow().timestamp()
            }
        ]
        
        # Process events in real-time
        for event in events:
            await integrated_service_manager.process_real_time_event(event)
        
        # Verify events were processed
        assert integrated_service_manager.memory_client.store_container_events.call_count == 2
        assert integrated_service_manager.knowledge_client.update_container_status.call_count == 2
        
        # Critical events should trigger LLM analysis
        integrated_service_manager.llm_client.analyze_container_failure.assert_called()
    
    @pytest.mark.asyncio
    async def test_performance_optimization_workflow(self, integrated_service_manager):
        """Test performance optimization workflow."""
        
        # Mock performance data
        performance_data = {
            "containers": [
                {
                    "name": "aura-web-server",
                    "cpu_usage": 90.0,
                    "memory_usage": 450 * 1024 * 1024,
                    "memory_limit": 512 * 1024 * 1024,
                    "response_time": 2.5
                },
                {
                    "name": "aura-llm-service",
                    "cpu_usage": 95.0,
                    "memory_usage": 1900 * 1024 * 1024,
                    "memory_limit": 2048 * 1024 * 1024,
                    "response_time": 5.0
                }
            ]
        }
        
        # Configure optimization recommendations
        integrated_service_manager.llm_client.analyze_container_status.return_value = {
            "analysis": "High resource usage detected",
            "recommendations": [
                "Scale web server to 3 replicas",
                "Increase LLM service memory limit to 4GB",
                "Enable horizontal pod autoscaling"
            ],
            "optimization_score": 65
        }
        
        # Execute optimization workflow
        result = await integrated_service_manager.optimize_system_performance(performance_data)
        
        # Verify optimization analysis
        integrated_service_manager.llm_client.analyze_container_status.assert_called()
        
        assert result["success"] is True
        assert result["optimization_score"] == 65
        assert len(result["recommendations"]) == 3
        assert any("scale" in rec.lower() for rec in result["recommendations"])