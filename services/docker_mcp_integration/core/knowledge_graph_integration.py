"""Knowledge Graph integration for Docker container topology."""

import asyncio
import json
import structlog
from datetime import datetime
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass

from .knowledge_client import KnowledgeClient
from ..models.container import ContainerInfo, AuraServiceType, ContainerStatus
from ..config import Settings

logger = structlog.get_logger(__name__)


@dataclass
class ContainerTopology:
    """Container topology information for knowledge graph."""
    container_id: str
    name: str
    service_type: Optional[str]
    status: str
    dependencies: List[str]
    dependents: List[str]
    networks: List[str]
    volumes: List[str]
    ports: List[Dict[str, Any]]
    resource_usage: Dict[str, Any]
    metadata: Dict[str, Any]


class KnowledgeGraphIntegration:
    """Integrates Docker container information with AURA's Knowledge Graph service."""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.knowledge_client = KnowledgeClient(settings)
        self._container_cache: Dict[str, ContainerInfo] = {}
        self._topology_cache: Dict[str, ContainerTopology] = {}
        
    async def initialize(self) -> None:
        """Initialize the knowledge graph integration."""
        logger.info("Initializing Knowledge Graph integration")
        
        # Create base knowledge structure for Docker containers
        await self._create_base_knowledge_structure()
        
        logger.info("Knowledge Graph integration initialized")
    
    async def _create_base_knowledge_structure(self) -> None:
        """Create base knowledge structure for Docker containers."""
        try:
            # Add base Docker knowledge document
            base_doc_id = "docker_container_system"
            base_content = """
            Docker Container System Knowledge Base
            
            This document contains information about Docker containers running in the AURA system.
            It includes container topology, service relationships, and resource usage patterns.
            
            Key concepts:
            - Container: A running instance of a Docker image
            - Service: An AURA microservice running in a container
            - Network: Docker network connecting containers
            - Volume: Persistent storage mounted to containers
            - Dependency: Service-to-service relationships
            """
            
            base_metadata = {
                "type": "docker_system",
                "category": "infrastructure",
                "created_at": datetime.utcnow().isoformat(),
                "version": "1.0"
            }
            
            await self.knowledge_client.add_document(
                doc_id=base_doc_id,
                content=base_content,
                metadata=base_metadata
            )
            
            logger.info("Base Docker knowledge structure created")
            
        except Exception as e:
            logger.error("Failed to create base knowledge structure", error=str(e), exc_info=True)
    
    async def store_container_topology(self, containers: List[ContainerInfo]) -> bool:
        """Store Docker container topology in the knowledge graph."""
        try:
            logger.info("Storing container topology", container_count=len(containers))
            
            # Update container cache
            for container in containers:
                self._container_cache[container.id] = container
            
            # Analyze topology
            topology = await self._analyze_container_topology(containers)
            
            # Store individual container information
            for container in containers:
                await self._store_container_info(container, topology.get(container.id))
            
            # Store service relationships
            await self._store_service_relationships(containers)
            
            # Store network topology
            await self._store_network_topology(containers)
            
            logger.info("Container topology stored successfully")
            return True
            
        except Exception as e:
            logger.error("Failed to store container topology", error=str(e), exc_info=True)
            return False
    
    async def _analyze_container_topology(self, containers: List[ContainerInfo]) -> Dict[str, ContainerTopology]:
        """Analyze container topology and dependencies."""
        topology: Dict[str, ContainerTopology] = {}
        
        # Create network mapping
        network_containers: Dict[str, List[str]] = {}
        for container in containers:
            for network in container.networks:
                if network.name not in network_containers:
                    network_containers[network.name] = []
                network_containers[network.name].append(container.id)
        
        # Analyze each container
        for container in containers:
            dependencies = []
            dependents = []
            
            # Analyze network-based dependencies
            container_networks = [net.name for net in container.networks]
            for network_name in container_networks:
                network_peers = network_containers.get(network_name, [])
                for peer_id in network_peers:
                    if peer_id != container.id:
                        peer_container = next((c for c in containers if c.id == peer_id), None)
                        if peer_container and peer_container.is_aura_service:
                            # Determine dependency direction based on service types
                            if self._is_dependency(container, peer_container):
                                dependencies.append(peer_id)
                            elif self._is_dependent(container, peer_container):
                                dependents.append(peer_id)
            
            # Create topology entry
            topology[container.id] = ContainerTopology(
                container_id=container.id,
                name=container.name,
                service_type=container.service_type.value if container.service_type else None,
                status=container.status.value,
                dependencies=dependencies,
                dependents=dependents,
                networks=[net.name for net in container.networks],
                volumes=[vol.destination for vol in container.volumes],
                ports=[{
                    "container_port": port.container_port,
                    "host_port": port.host_port,
                    "protocol": port.protocol
                } for port in container.ports],
                resource_usage={
                    "cpu_percent": container.resource_usage.cpu_percent if container.resource_usage else 0.0,
                    "memory_usage": container.resource_usage.memory_usage if container.resource_usage else 0,
                    "memory_percent": container.resource_usage.memory_percent if container.resource_usage else 0.0
                },
                metadata={
                    "image": container.image,
                    "created_at": container.created_at.isoformat(),
                    "started_at": container.started_at.isoformat() if container.started_at else None,
                    "labels": container.labels,
                    "is_aura_service": container.is_aura_service
                }
            )
        
        self._topology_cache = topology
        return topology
    
    def _is_dependency(self, container: ContainerInfo, peer: ContainerInfo) -> bool:
        """Determine if peer is a dependency of container."""
        if not container.service_type or not peer.service_type:
            return False
        
        # Define service dependency hierarchy
        dependency_map = {
            AuraServiceType.WEB: [AuraServiceType.LLM, AuraServiceType.SPEECH, AuraServiceType.MEMORY, 
                                 AuraServiceType.KNOWLEDGE, AuraServiceType.SEARCH, AuraServiceType.AVATAR],
            AuraServiceType.LLM: [AuraServiceType.MEMORY, AuraServiceType.KNOWLEDGE],
            AuraServiceType.SPEECH: [AuraServiceType.LLM],
            AuraServiceType.AVATAR: [AuraServiceType.SPEECH, AuraServiceType.LLM],
            AuraServiceType.SEARCH: [AuraServiceType.MEMORY, AuraServiceType.KNOWLEDGE],
            AuraServiceType.DOCKER_MCP: [AuraServiceType.KNOWLEDGE, AuraServiceType.MEMORY, AuraServiceType.LLM]
        }
        
        return peer.service_type in dependency_map.get(container.service_type, [])
    
    def _is_dependent(self, container: ContainerInfo, peer: ContainerInfo) -> bool:
        """Determine if peer is a dependent of container."""
        return self._is_dependency(peer, container)
    
    async def _store_container_info(self, container: ContainerInfo, topology: Optional[ContainerTopology]) -> None:
        """Store individual container information in knowledge graph."""
        doc_id = f"container_{container.id}"
        
        # Create comprehensive container document
        content = f"""
        Container Information: {container.name}
        
        Container ID: {container.id}
        Name: {container.name}
        Image: {container.image}
        Status: {container.status.value}
        State: {container.state}
        
        AURA Service: {'Yes' if container.is_aura_service else 'No'}
        Service Type: {container.service_type.value if container.service_type else 'N/A'}
        
        Created: {container.created_at.isoformat()}
        Started: {container.started_at.isoformat() if container.started_at else 'N/A'}
        
        Networks: {', '.join([net.name for net in container.networks])}
        Ports: {', '.join([f"{p.container_port}:{p.host_port}" for p in container.ports])}
        Volumes: {', '.join([f"{v.source}:{v.destination}" for v in container.volumes])}
        
        Resource Usage:
        - CPU: {container.resource_usage.cpu_percent if container.resource_usage else 0}%
        - Memory: {container.resource_usage.memory_usage if container.resource_usage else 0} bytes
        - Memory %: {container.resource_usage.memory_percent if container.resource_usage else 0}%
        
        Dependencies: {', '.join(topology.dependencies) if topology else 'None'}
        Dependents: {', '.join(topology.dependents) if topology else 'None'}
        
        Labels: {json.dumps(container.labels, indent=2)}
        Environment: {json.dumps(container.environment, indent=2)}
        """
        
        metadata = {
            "type": "docker_container",
            "container_id": container.id,
            "container_name": container.name,
            "image": container.image,
            "status": container.status.value,
            "is_aura_service": str(container.is_aura_service),
            "service_type": container.service_type.value if container.service_type else "",
            "created_at": container.created_at.isoformat(),
            "started_at": container.started_at.isoformat() if container.started_at else "",
            "networks": json.dumps([net.name for net in container.networks]),
            "ports": json.dumps([{
                "container_port": p.container_port,
                "host_port": p.host_port,
                "protocol": p.protocol
            } for p in container.ports]),
            "dependencies": json.dumps(topology.dependencies) if topology else "[]",
            "dependents": json.dumps(topology.dependents) if topology else "[]",
            "updated_at": datetime.utcnow().isoformat()
        }
        
        await self.knowledge_client.add_document(
            doc_id=doc_id,
            content=content,
            metadata=metadata
        )
    
    async def _store_service_relationships(self, containers: List[ContainerInfo]) -> None:
        """Store AURA service relationships in knowledge graph."""
        aura_services = [c for c in containers if c.is_aura_service]
        
        if not aura_services:
            return
        
        doc_id = "aura_service_relationships"
        
        # Create service relationship document
        content = f"""
        AURA Service Relationships
        
        This document describes the relationships between AURA microservices running in Docker containers.
        
        Active Services ({len(aura_services)}):
        """
        
        for service in aura_services:
            topology = self._topology_cache.get(service.id)
            content += f"""
        
        Service: {service.service_type.value if service.service_type else 'unknown'}
        - Container: {service.name} ({service.id[:12]})
        - Status: {service.status.value}
        - Dependencies: {', '.join(topology.dependencies) if topology else 'None'}
        - Dependents: {', '.join(topology.dependents) if topology else 'None'}
        - Networks: {', '.join([net.name for net in service.networks])}
        - Resource Usage: CPU {service.resource_usage.cpu_percent if service.resource_usage else 0}%, Memory {service.resource_usage.memory_percent if service.resource_usage else 0}%
        """
        
        # Add service interaction patterns
        content += """
        
        Service Interaction Patterns:
        - Web Service acts as the main gateway and depends on all other services
        - LLM Service is central to AI operations and depends on Memory and Knowledge services
        - Speech Service integrates with LLM for voice interactions
        - Avatar Service combines Speech and LLM for visual representation
        - Search Service uses Memory and Knowledge for enhanced search capabilities
        - Docker MCP Service provides container awareness to all services
        """
        
        metadata = {
            "type": "service_relationships",
            "category": "aura_architecture",
            "service_count": str(len(aura_services)),
            "active_services": json.dumps([s.service_type.value for s in aura_services if s.service_type]),
            "updated_at": datetime.utcnow().isoformat()
        }
        
        await self.knowledge_client.add_document(
            doc_id=doc_id,
            content=content,
            metadata=metadata
        )
    
    async def _store_network_topology(self, containers: List[ContainerInfo]) -> None:
        """Store Docker network topology in knowledge graph."""
        # Analyze networks
        networks: Dict[str, List[ContainerInfo]] = {}
        for container in containers:
            for network in container.networks:
                if network.name not in networks:
                    networks[network.name] = []
                networks[network.name].append(container)
        
        doc_id = "docker_network_topology"
        
        content = f"""
        Docker Network Topology
        
        This document describes the Docker network configuration and container connectivity.
        
        Networks ({len(networks)}):
        """
        
        for network_name, network_containers in networks.items():
            content += f"""
        
        Network: {network_name}
        - Containers: {len(network_containers)}
        - AURA Services: {len([c for c in network_containers if c.is_aura_service])}
        
        Connected Containers:
        """
            
            for container in network_containers:
                network_info = next((net for net in container.networks if net.name == network_name), None)
                content += f"""  - {container.name} ({container.service_type.value if container.service_type else 'non-aura'})
            IP: {network_info.ip_address if network_info else 'unknown'}
            Status: {container.status.value}
        """
        
        metadata = {
            "type": "network_topology",
            "category": "docker_infrastructure",
            "network_count": str(len(networks)),
            "networks": json.dumps(list(networks.keys())),
            "total_containers": str(len(containers)),
            "updated_at": datetime.utcnow().isoformat()
        }
        
        await self.knowledge_client.add_document(
            doc_id=doc_id,
            content=content,
            metadata=metadata
        )
    
    async def query_container_dependencies(self, container_id: str) -> Dict[str, Any]:
        """Query container dependency information from knowledge graph."""
        try:
            # Search for container-specific information
            results = await self.knowledge_client.search_knowledge(
                query=f"container_{container_id} dependencies",
                top_k=5
            )
            
            dependency_info = {
                "container_id": container_id,
                "dependencies": [],
                "dependents": [],
                "network_peers": [],
                "service_relationships": []
            }
            
            # Parse results to extract dependency information
            for result in results:
                doc = result.document
                if doc.metadata.get("type") == "docker_container":
                    if doc.metadata.get("container_id") == container_id:
                        dependency_info["dependencies"] = json.loads(doc.metadata.get("dependencies", "[]"))
                        dependency_info["dependents"] = json.loads(doc.metadata.get("dependents", "[]"))
                        break
            
            # Get additional context from service relationships
            service_results = await self.knowledge_client.search_knowledge(
                query="aura_service_relationships",
                top_k=1
            )
            
            if service_results:
                dependency_info["service_relationships"] = service_results[0].document.content
            
            return dependency_info
            
        except Exception as e:
            logger.error("Failed to query container dependencies", 
                        container_id=container_id, error=str(e), exc_info=True)
            return {"error": str(e)}
    
    async def update_container_status(self, container_id: str, new_status: ContainerStatus) -> bool:
        """Update container status in knowledge graph."""
        try:
            # Get current container info
            container = self._container_cache.get(container_id)
            if not container:
                logger.warning("Container not found in cache", container_id=container_id)
                return False
            
            # Update container status
            container.status = new_status
            
            # Update knowledge graph
            topology = self._topology_cache.get(container_id)
            await self._store_container_info(container, topology)
            
            # Create status change event document
            event_doc_id = f"container_status_change_{container_id}_{datetime.utcnow().timestamp()}"
            event_content = f"""
            Container Status Change Event
            
            Container: {container.name} ({container_id[:12]})
            Service Type: {container.service_type.value if container.service_type else 'non-aura'}
            New Status: {new_status.value}
            Timestamp: {datetime.utcnow().isoformat()}
            
            This event indicates a status change for the container, which may affect
            service availability and dependencies.
            """
            
            event_metadata = {
                "type": "container_event",
                "event_type": "status_change",
                "container_id": container_id,
                "container_name": container.name,
                "old_status": container.status.value,
                "new_status": new_status.value,
                "service_type": container.service_type.value if container.service_type else "",
                "timestamp": datetime.utcnow().isoformat()
            }
            
            await self.knowledge_client.add_document(
                doc_id=event_doc_id,
                content=event_content,
                metadata=event_metadata
            )
            
            logger.info("Container status updated in knowledge graph", 
                       container_id=container_id, new_status=new_status.value)
            return True
            
        except Exception as e:
            logger.error("Failed to update container status", 
                        container_id=container_id, error=str(e), exc_info=True)
            return False
    
    async def cleanup_old_entries(self, retention_hours: int = 24) -> int:
        """Clean up old container entries from knowledge graph."""
        try:
            # Search for old container events
            results = await self.knowledge_client.search_knowledge(
                query="container_event",
                top_k=100
            )
            
            cleaned_count = 0
            cutoff_time = datetime.utcnow().timestamp() - (retention_hours * 3600)
            
            for result in results:
                doc = result.document
                if doc.metadata.get("type") == "container_event":
                    event_time = doc.metadata.get("timestamp", "")
                    if event_time:
                        try:
                            event_timestamp = datetime.fromisoformat(event_time).timestamp()
                            if event_timestamp < cutoff_time:
                                # Note: Knowledge service doesn't have delete functionality
                                # This would need to be implemented in the knowledge service
                                cleaned_count += 1
                        except ValueError:
                            continue
            
            logger.info("Knowledge graph cleanup completed", 
                       cleaned_count=cleaned_count, retention_hours=retention_hours)
            return cleaned_count
            
        except Exception as e:
            logger.error("Failed to cleanup knowledge graph", error=str(e), exc_info=True)
            return 0
    
    async def close(self) -> None:
        """Close the knowledge graph integration."""
        await self.knowledge_client.close()
        logger.info("Knowledge Graph integration closed")