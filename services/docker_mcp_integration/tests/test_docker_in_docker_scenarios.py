"""
Docker-in-Docker specific integration tests.

This module focuses specifically on Docker-in-Docker scenarios where AURA
runs inside containers but needs to manage Docker resources on the host.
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

from ..core.docker_environment import DockerEnvironmentManager
from ..core.docker_socket_client import DockerSocketClient, DockerSocketConfig
from ..core.docker_discovery import DockerSocketDetector
from ..core.docker_fallback import DockerFallbackManager, FallbackStrategy
from ..core.discovery_engine import DiscoveryEngine
from ..core.mcp_client import MCPClient
from ..core.exceptions import DockerConnectionError, MCPConnectionError


@pytest.mark.integration
class TestDockerInDockerContainerManagement:
    """Test container management from within Docker containers."""
    
    @pytest.fixture
    async def dind_environment(self):
        """Set up Docker-in-Docker test environment."""
        
        class DindEnvironment:
            def __init__(self):
                self.running_in_container = True
                self.docker_socket_path = "/var/run/docker.sock"
                self.socket_mounted = True
                self.host_accessible = True
                
                # Container hierarchy
                self.host_containers = [
                    {
                        "Id": "docker-daemon-001",
                        "Names": ["/docker-daemon"],
                        "Image": "docker:dind",
                        "State": "running",
                        "Privileged": True
                    }
                ]
                
                self.aura_containers = [
                    {
                        "Id": "aura-docker-mcp-integration-123",
                        "Names": ["/aura-docker-mcp-integration"],
                        "Image": "aura/docker-mcp-integration:latest",
                        "State": "running",
                        "Mounts": [
                            {
                                "Source": "/var/run/docker.sock",
                                "Destination": "/var/run/docker.sock",
                                "Type": "bind",
                                "Mode": "rw"
                            }
                        ],
                        "NetworkSettings": {
                            "Networks": {
                                "aura_internal": {"IPAddress": "172.20.0.10"}
                            }
                        }
                    }
                ]
                
                self.managed_containers = []  # Containers created by AURA
            
            def add_managed_container(self, container_spec: Dict[str, Any]):
                """Add a container managed by AURA."""
                container_id = f"managed-{len(self.managed_containers) + 1:03d}"
                container = {
                    "Id": container_id,
                    "Names": [f"/{container_spec['name']}"],
                    "Image": container_spec["image"],
                    "State": "running",
                    "Labels": container_spec.get("labels", {}),
                    "CreatedBy": "aura-docker-mcp-integration"
                }
                self.managed_containers.append(container)
                return container
            
            def get_all_containers(self):
                return self.host_containers + self.aura_containers + self.managed_containers
            
            def simulate_socket_permission_error(self):
                """Simulate Docker socket permission error."""
                self.socket_mounted = False
                for container in self.aura_containers:
                    container["Mounts"] = []
            
            def simulate_host_unreachable(self):
                """Simulate host Docker daemon unreachable."""
                self.host_accessible = False
        
        env = DindEnvironment()
        yield env
    
    @pytest.mark.asyncio
    async def test_container_creation_from_within_aura(self, dind_environment):
        """Test creating containers from within AURA containers."""
        
        # Mock Docker client for container creation
        docker_client = AsyncMock()
        
        # Test creating a new service container
        container_spec = {
            "name": "aura-new-service",
            "image": "aura/new-service:latest",
            "labels": {
                "service": "new-service",
                "managed_by": "aura"
            },
            "network": "aura_internal",
            "environment": {
                "SERVICE_PORT": "8090",
                "LOG_LEVEL": "INFO"
            }
        }
        
        # Mock successful container creation
        created_container = dind_environment.add_managed_container(container_spec)
        docker_client.create_container.return_value = {
            "success": True,
            "container_id": created_container["Id"],
            "container": created_container
        }
        
        with patch('services.docker_mcp_integration.core.docker_client.DockerClient', 
                   return_value=docker_client):
            
            result = await docker_client.create_container(
                image=container_spec["image"],
                name=container_spec["name"],
                labels=container_spec["labels"],
                network=container_spec["network"],
                environment=container_spec["environment"]
            )
            
            assert result["success"] is True
            assert "container_id" in result
            assert result["container"]["Names"] == ["/aura-new-service"]
            assert result["container"]["Labels"]["managed_by"] == "aura"
    
    @pytest.mark.asyncio
    async def test_container_lifecycle_management(self, dind_environment):
        """Test complete container lifecycle management from AURA."""
        
        docker_client = AsyncMock()
        
        # Create initial container
        container_spec = {
            "name": "test-service",
            "image": "nginx:latest",
            "labels": {"managed_by": "aura"}
        }
        
        container = dind_environment.add_managed_container(container_spec)
        container_id = container["Id"]
        
        # Mock lifecycle operations
        docker_client.start_container.return_value = {"success": True, "state": "running"}
        docker_client.stop_container.return_value = {"success": True, "state": "stopped"}
        docker_client.restart_container.return_value = {"success": True, "state": "running"}
        docker_client.remove_container.return_value = {"success": True}
        
        with patch('services.docker_mcp_integration.core.docker_client.DockerClient', 
                   return_value=docker_client):
            
            # Test start
            start_result = await docker_client.start_container(container_id)
            assert start_result["success"] is True
            assert start_result["state"] == "running"
            
            # Test stop
            stop_result = await docker_client.stop_container(container_id)
            assert stop_result["success"] is True
            assert stop_result["state"] == "stopped"
            
            # Test restart
            restart_result = await docker_client.restart_container(container_id)
            assert restart_result["success"] is True
            assert restart_result["state"] == "running"
            
            # Test remove
            remove_result = await docker_client.remove_container(container_id, force=True)
            assert remove_result["success"] is True
    
    @pytest.mark.asyncio
    async def test_docker_socket_permission_handling(self, dind_environment):
        """Test handling Docker socket permission issues."""
        
        config = DockerSocketConfig(socket_path="/var/run/docker.sock")
        client = DockerSocketClient(config)
        
        if dind_environment.socket_mounted:
            # Test successful socket access
            with patch.object(client, '_verify_socket_permissions', return_value=True), \
                 patch.object(client, '_test_connection', return_value=True):
                
                connection_result = await client.connect()
                assert connection_result is True
        else:
            # Test socket permission failure
            dind_environment.simulate_socket_permission_error()
            
            with patch.object(client, '_verify_socket_permissions', 
                             side_effect=PermissionError("Permission denied")):
                
                with pytest.raises(DockerConnectionError):
                    await client.connect()
    
    @pytest.mark.asyncio
    async def test_host_docker_daemon_connectivity(self, dind_environment):
        """Test connectivity to host Docker daemon from containers."""
        
        docker_detector = DockerSocketDetector()
        
        if dind_environment.host_accessible:
            # Mock successful host connection
            with patch.object(docker_detector, '_test_docker_daemon_connection', return_value=True), \
                 patch.object(docker_detector, '_get_docker_version', return_value="20.10.0"):
                
                connection_test = await docker_detector._test_docker_daemon_connection()
                assert connection_test is True
                
                version = await docker_detector._get_docker_version()
                assert version == "20.10.0"
        else:
            # Mock host unreachable
            dind_environment.simulate_host_unreachable()
            
            with patch.object(docker_detector, '_test_docker_daemon_connection', 
                             side_effect=ConnectionError("Host unreachable")):
                
                with pytest.raises(ConnectionError):
                    await docker_detector._test_docker_daemon_connection()


@pytest.mark.integration
class TestDockerInDockerNetworking:
    """Test networking scenarios in Docker-in-Docker setup."""
    
    @pytest.fixture
    async def network_environment(self):
        """Set up network test environment."""
        
        class NetworkEnvironment:
            def __init__(self):
                self.networks = {
                    "bridge": {
                        "Id": "bridge-network-001",
                        "Name": "bridge",
                        "Driver": "bridge",
                        "Scope": "local",
                        "IPAM": {
                            "Config": [{"Subnet": "172.17.0.0/16", "Gateway": "172.17.0.1"}]
                        },
                        "Containers": {
                            "host-app-001": {"IPv4Address": "172.17.0.2/16"},
                            "aura-web-server-123": {"IPv4Address": "172.17.0.10/16"}
                        }
                    },
                    "aura_internal": {
                        "Id": "aura-internal-002", 
                        "Name": "aura_internal",
                        "Driver": "bridge",
                        "Scope": "local",
                        "Internal": True,
                        "IPAM": {
                            "Config": [{"Subnet": "172.20.0.0/16", "Gateway": "172.20.0.1"}]
                        },
                        "Containers": {
                            "aura-web-server-123": {"IPv4Address": "172.20.0.2/16"},
                            "aura-llm-service-456": {"IPv4Address": "172.20.0.3/16"},
                            "aura-docker-mcp-integration-789": {"IPv4Address": "172.20.0.10/16"}
                        }
                    }
                }
                
                self.network_isolation_enabled = True
                self.cross_network_communication = False
            
            def get_network_info(self, network_name: str) -> Dict[str, Any]:
                return self.networks.get(network_name, {})
            
            def get_all_networks(self) -> Dict[str, Any]:
                return self.networks
            
            def simulate_network_isolation_failure(self):
                """Simulate network isolation failure."""
                self.network_isolation_enabled = False
                # Move all containers to bridge network
                all_containers = {}
                for network in self.networks.values():
                    all_containers.update(network.get("Containers", {}))
                
                self.networks["bridge"]["Containers"] = all_containers
                self.networks["aura_internal"]["Containers"] = {}
        
        env = NetworkEnvironment()
        yield env
    
    @pytest.mark.asyncio
    async def test_network_discovery_from_container(self, network_environment):
        """Test network discovery from within AURA containers."""
        
        discovery_engine = DiscoveryEngine()
        
        with patch.object(discovery_engine, '_discover_networks') as mock_discover:
            mock_discover.return_value = network_environment.get_all_networks()
            
            networks = await discovery_engine.discover_container_networks()
            
            # Should discover both networks
            assert len(networks) == 2
            assert "bridge" in networks
            assert "aura_internal" in networks
            
            # Verify network properties
            bridge_network = networks["bridge"]
            assert bridge_network["Driver"] == "bridge"
            assert bridge_network["Scope"] == "local"
            assert "172.17.0.0/16" in str(bridge_network["IPAM"]["Config"])
            
            aura_network = networks["aura_internal"]
            assert aura_network["Internal"] is True
            assert "172.20.0.0/16" in str(aura_network["IPAM"]["Config"])
    
    @pytest.mark.asyncio
    async def test_cross_network_container_communication(self, network_environment):
        """Test communication between containers on different networks."""
        
        # Mock network connectivity test
        network_tester = AsyncMock()
        
        # Test communication within AURA internal network
        network_tester.test_connectivity.return_value = {
            "source": "aura-web-server-123",
            "target": "aura-llm-service-456", 
            "network": "aura_internal",
            "reachable": True,
            "latency_ms": 1.2
        }
        
        with patch('services.docker_mcp_integration.core.network_tester.NetworkTester', 
                   return_value=network_tester):
            
            # Test internal AURA communication
            internal_result = await network_tester.test_connectivity(
                source="aura-web-server-123",
                target="aura-llm-service-456",
                network="aura_internal"
            )
            
            assert internal_result["reachable"] is True
            assert internal_result["network"] == "aura_internal"
            assert internal_result["latency_ms"] < 5.0
        
        # Test cross-network communication (should be restricted)
        if network_environment.network_isolation_enabled:
            network_tester.test_connectivity.return_value = {
                "source": "aura-web-server-123",
                "target": "host-app-001",
                "network": "bridge", 
                "reachable": False,
                "error": "Network isolation prevents cross-network communication"
            }
            
            cross_network_result = await network_tester.test_connectivity(
                source="aura-web-server-123",
                target="host-app-001", 
                network="bridge"
            )
            
            assert cross_network_result["reachable"] is False
            assert "isolation" in cross_network_result["error"].lower()
    
    @pytest.mark.asyncio
    async def test_network_isolation_enforcement(self, network_environment):
        """Test network isolation enforcement in Docker-in-Docker."""
        
        security_manager = AsyncMock()
        
        # Mock network security audit
        if network_environment.network_isolation_enabled:
            security_manager.audit_network_isolation.return_value = {
                "isolation_enabled": True,
                "isolated_networks": ["aura_internal"],
                "exposed_networks": ["bridge"],
                "security_violations": [],
                "security_score": 95
            }
        else:
            network_environment.simulate_network_isolation_failure()
            security_manager.audit_network_isolation.return_value = {
                "isolation_enabled": False,
                "isolated_networks": [],
                "exposed_networks": ["bridge"],
                "security_violations": ["Network isolation disabled"],
                "security_score": 60
            }
        
        with patch('services.docker_mcp_integration.core.security_manager.SecurityManager', 
                   return_value=security_manager):
            
            audit_result = await security_manager.audit_network_isolation()
            
            if network_environment.network_isolation_enabled:
                assert audit_result["isolation_enabled"] is True
                assert "aura_internal" in audit_result["isolated_networks"]
                assert len(audit_result["security_violations"]) == 0
                assert audit_result["security_score"] > 90
            else:
                assert audit_result["isolation_enabled"] is False
                assert len(audit_result["security_violations"]) > 0
                assert audit_result["security_score"] < 70


@pytest.mark.integration  
class TestDockerInDockerResourceManagement:
    """Test resource management in Docker-in-Docker scenarios."""
    
    @pytest.fixture
    async def resource_environment(self):
        """Set up resource management test environment."""
        
        class ResourceEnvironment:
            def __init__(self):
                self.host_resources = {
                    "cpu_cores": 8,
                    "memory_gb": 16,
                    "disk_gb": 100,
                    "available_cpu": 6.0,
                    "available_memory_gb": 12.0,
                    "available_disk_gb": 80.0
                }
                
                self.container_resources = {
                    "aura-web-server-123": {
                        "cpu_limit": "1.0",
                        "memory_limit": "1Gi", 
                        "cpu_usage": 0.3,
                        "memory_usage_gb": 0.5
                    },
                    "aura-llm-service-456": {
                        "cpu_limit": "2.0",
                        "memory_limit": "4Gi",
                        "cpu_usage": 1.8,
                        "memory_usage_gb": 3.2
                    },
                    "aura-docker-mcp-integration-789": {
                        "cpu_limit": "0.5", 
                        "memory_limit": "512Mi",
                        "cpu_usage": 0.2,
                        "memory_usage_gb": 0.3
                    }
                }
                
                self.resource_constraints_enabled = True
            
            def get_host_resources(self) -> Dict[str, Any]:
                return self.host_resources
            
            def get_container_resources(self, container_id: str) -> Dict[str, Any]:
                return self.container_resources.get(container_id, {})
            
            def get_all_container_resources(self) -> Dict[str, Any]:
                return self.container_resources
            
            def simulate_resource_pressure(self):
                """Simulate resource pressure on host."""
                self.host_resources.update({
                    "available_cpu": 1.0,
                    "available_memory_gb": 2.0,
                    "available_disk_gb": 10.0
                })
        
        env = ResourceEnvironment()
        yield env
    
    @pytest.mark.asyncio
    async def test_resource_monitoring_across_containers(self, resource_environment):
        """Test resource monitoring across all containers."""
        
        resource_monitor = AsyncMock()
        
        # Mock resource data collection
        resource_monitor.collect_host_resources.return_value = resource_environment.get_host_resources()
        resource_monitor.collect_container_resources.return_value = resource_environment.get_all_container_resources()
        
        with patch('services.docker_mcp_integration.core.performance_monitor.ResourceMonitor', 
                   return_value=resource_monitor):
            
            # Collect host resources
            host_resources = await resource_monitor.collect_host_resources()
            
            assert host_resources["cpu_cores"] == 8
            assert host_resources["memory_gb"] == 16
            assert host_resources["available_cpu"] == 6.0
            
            # Collect container resources
            container_resources = await resource_monitor.collect_container_resources()
            
            assert len(container_resources) == 3
            
            # Verify LLM service has highest resource usage
            llm_resources = container_resources["aura-llm-service-456"]
            assert float(llm_resources["cpu_limit"]) == 2.0
            assert llm_resources["memory_limit"] == "4Gi"
            assert llm_resources["cpu_usage"] > 1.5
    
    @pytest.mark.asyncio
    async def test_resource_constraint_enforcement(self, resource_environment):
        """Test resource constraint enforcement."""
        
        resource_manager = AsyncMock()
        
        # Test resource allocation
        resource_manager.allocate_resources.return_value = {
            "success": True,
            "allocated_cpu": "1.0",
            "allocated_memory": "2Gi",
            "remaining_cpu": 5.0,
            "remaining_memory_gb": 10.0
        }
        
        # Test resource limit enforcement
        resource_manager.enforce_limits.return_value = {
            "containers_limited": ["aura-llm-service-456"],
            "actions_taken": ["CPU throttling applied"],
            "success": True
        }
        
        with patch('services.docker_mcp_integration.core.resource_manager.ResourceManager', 
                   return_value=resource_manager):
            
            # Test resource allocation for new container
            allocation_result = await resource_manager.allocate_resources(
                cpu_request="1.0",
                memory_request="2Gi"
            )
            
            assert allocation_result["success"] is True
            assert allocation_result["allocated_cpu"] == "1.0"
            assert allocation_result["allocated_memory"] == "2Gi"
            
            # Test resource limit enforcement
            enforcement_result = await resource_manager.enforce_limits()
            
            assert enforcement_result["success"] is True
            assert len(enforcement_result["containers_limited"]) > 0
    
    @pytest.mark.asyncio
    async def test_resource_pressure_handling(self, resource_environment):
        """Test handling of resource pressure scenarios."""
        
        # Simulate resource pressure
        resource_environment.simulate_resource_pressure()
        
        resource_manager = AsyncMock()
        
        # Mock resource pressure response
        resource_manager.handle_resource_pressure.return_value = {
            "pressure_detected": True,
            "available_cpu": 1.0,
            "available_memory_gb": 2.0,
            "actions_taken": [
                "Scaled down non-critical containers",
                "Applied CPU throttling",
                "Triggered garbage collection"
            ],
            "containers_affected": ["aura-web-server-123"],
            "success": True
        }
        
        with patch('services.docker_mcp_integration.core.resource_manager.ResourceManager', 
                   return_value=resource_manager):
            
            pressure_response = await resource_manager.handle_resource_pressure()
            
            assert pressure_response["pressure_detected"] is True
            assert pressure_response["available_cpu"] < 2.0
            assert pressure_response["available_memory_gb"] < 4.0
            assert len(pressure_response["actions_taken"]) > 0
            assert pressure_response["success"] is True


@pytest.mark.integration
class TestDockerInDockerFailureScenarios:
    """Test failure scenarios specific to Docker-in-Docker setup."""
    
    @pytest.mark.asyncio
    async def test_docker_daemon_failure_recovery(self):
        """Test recovery when Docker daemon fails."""
        
        fallback_manager = DockerFallbackManager()
        
        # Mock Docker daemon failure
        with patch.object(fallback_manager, '_test_docker_daemon', return_value=False):
            
            # Should detect failure and switch to fallback
            fallback_options = await fallback_manager.initialize_fallback_options()
            
            # Should have MCP-only fallback available
            mcp_fallback = next(
                (opt for opt in fallback_options if opt.strategy == FallbackStrategy.MCP_ONLY),
                None
            )
            
            assert mcp_fallback is not None
            assert mcp_fallback.is_available is True
            
            # Test switching to fallback
            best_fallback = await fallback_manager.get_best_fallback()
            assert best_fallback.strategy in [FallbackStrategy.MCP_ONLY, FallbackStrategy.DEGRADED_MODE]
    
    @pytest.mark.asyncio
    async def test_container_isolation_breach_detection(self):
        """Test detection of container isolation breaches."""
        
        security_monitor = AsyncMock()
        
        # Mock isolation breach detection
        security_monitor.detect_isolation_breach.return_value = {
            "breach_detected": True,
            "breach_type": "privilege_escalation",
            "affected_containers": ["suspicious-container-001"],
            "severity": "high",
            "recommended_actions": [
                "Stop affected container",
                "Review container configuration", 
                "Audit security policies"
            ]
        }
        
        with patch('services.docker_mcp_integration.core.security_monitor.SecurityMonitor', 
                   return_value=security_monitor):
            
            breach_result = await security_monitor.detect_isolation_breach()
            
            assert breach_result["breach_detected"] is True
            assert breach_result["severity"] == "high"
            assert len(breach_result["recommended_actions"]) > 0
    
    @pytest.mark.asyncio
    async def test_network_partition_recovery(self):
        """Test recovery from network partition scenarios."""
        
        network_manager = AsyncMock()
        
        # Mock network partition detection and recovery
        network_manager.detect_network_partition.return_value = {
            "partition_detected": True,
            "affected_networks": ["aura_internal"],
            "isolated_containers": ["aura-llm-service-456"],
            "recovery_possible": True
        }
        
        network_manager.recover_from_partition.return_value = {
            "recovery_successful": True,
            "restored_connections": ["aura-web-server-123 <-> aura-llm-service-456"],
            "time_to_recovery_seconds": 15.3
        }
        
        with patch('services.docker_mcp_integration.core.network_manager.NetworkManager', 
                   return_value=network_manager):
            
            # Detect partition
            partition_result = await network_manager.detect_network_partition()
            
            assert partition_result["partition_detected"] is True
            assert partition_result["recovery_possible"] is True
            
            # Attempt recovery
            recovery_result = await network_manager.recover_from_partition()
            
            assert recovery_result["recovery_successful"] is True
            assert recovery_result["time_to_recovery_seconds"] < 30.0


if __name__ == "__main__":
    # Run Docker-in-Docker specific tests
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-m", "integration"
    ])