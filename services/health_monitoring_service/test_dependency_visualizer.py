"""
Unit tests for DependencyVisualizer.

Tests visualization generation for dependency relationships including
Mermaid diagrams, D3.js JSON, and dependency matrices.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
import json

from core.dependency_visualizer import DependencyVisualizer
from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.enhanced_dependency_models import (
    GraphNode,
    GraphEdge,
    DependencyGraph
)
from core.dependency_manager import (
    DependencyTypeEnum,
    ImpactLevelEnum
)
from core.interfaces import ServiceStatusEnum


class TestDependencyVisualizer:
    """Test cases for DependencyVisualizer."""
    
    @pytest.fixture
    def mock_dependency_manager(self):
        """Create a mock dependency manager."""
        manager = AsyncMock(spec=EnhancedDependencyManager)
        
        # Mock graph data
        nodes = [
            GraphNode(
                id="web_server",
                label="Web Server",
                type="gateway",
                criticality=0.9,
                status=ServiceStatusEnum.HEALTHY,
                metadata={"critical": True}
            ),
            GraphNode(
                id="database",
                label="Database",
                type="database",
                criticality=0.8,
                status=ServiceStatusEnum.HEALTHY,
                metadata={"critical": True}
            ),
            GraphNode(
                id="cache",
                label="Cache",
                type="cache",
                criticality=0.4,
                status=ServiceStatusEnum.DEGRADED,
                metadata={"critical": False}
            )
        ]
        
        edges = [
            GraphEdge(
                source="web_server",
                target="database",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.9,
                metadata={}
            ),
            GraphEdge(
                source="web_server",
                target="cache",
                dependency_type=DependencyTypeEnum.SOFT,
                criticality=0.4,
                metadata={}
            )
        ]
        
        graph = DependencyGraph(
            nodes=nodes,
            edges=edges,
            metadata={"timestamp": "2023-01-01T00:00:00"}
        )
        
        manager.get_dependency_graph.return_value = graph
        
        return manager
    
    @pytest.fixture
    def visualizer(self, mock_dependency_manager):
        """Create a DependencyVisualizer instance."""
        return DependencyVisualizer(mock_dependency_manager)
    
    @pytest.mark.asyncio
    async def test_generate_graph_data(self, visualizer, mock_dependency_manager):
        """Test graph data generation."""
        graph = await visualizer.generate_graph_data()
        
        # Verify the graph was retrieved from the dependency manager
        mock_dependency_manager.get_dependency_graph.assert_called_once()
        
        # Check graph structure
        assert isinstance(graph, DependencyGraph)
        assert len(graph.nodes) == 3
        assert len(graph.edges) == 2
        
        # Check node properties
        web_server_node = next((node for node in graph.nodes if node.id == "web_server"), None)
        assert web_server_node is not None
        assert web_server_node.label == "Web Server"
        assert web_server_node.criticality == 0.9
        
        # Check edge properties
        web_db_edge = next((edge for edge in graph.edges 
                          if edge.source == "web_server" and edge.target == "database"), None)
        assert web_db_edge is not None
        assert web_db_edge.dependency_type == DependencyTypeEnum.HARD
    
    @pytest.mark.asyncio
    async def test_generate_mermaid_diagram(self, visualizer):
        """Test Mermaid diagram generation."""
        mermaid = await visualizer.generate_mermaid_diagram()
        
        # Check basic structure
        assert isinstance(mermaid, str)
        assert mermaid.startswith("graph TD")
        
        # Check that all nodes are included
        assert "web_server" in mermaid
        assert "database" in mermaid
        assert "cache" in mermaid
        
        # Check for node styling
        assert "style web_server" in mermaid
        assert "style database" in mermaid
        assert "style cache" in mermaid
        
        # Check for edge connections
        assert "web_server ==>" in mermaid  # Hard dependency
        assert "web_server -->" in mermaid  # Soft dependency
        
        # Check for legend
        assert "Legend" in mermaid
    
    @pytest.mark.asyncio
    async def test_generate_d3_json(self, visualizer):
        """Test D3.js JSON generation."""
        d3_data = await visualizer.generate_d3_json()
        
        # Check basic structure
        assert "nodes" in d3_data
        assert "links" in d3_data
        assert len(d3_data["nodes"]) == 3
        assert len(d3_data["links"]) == 2
        
        # Check node properties
        web_server_node = next((node for node in d3_data["nodes"] if node["id"] == "web_server"), None)
        assert web_server_node is not None
        assert "color" in web_server_node
        assert "size" in web_server_node
        
        # Check link properties
        web_db_link = next((link for link in d3_data["links"] 
                          if link["source"] == "web_server" and link["target"] == "database"), None)
        assert web_db_link is not None
        assert "color" in web_db_link
        assert "strokeWidth" in web_db_link
        assert "style" in web_db_link
    
    @pytest.mark.asyncio
    async def test_highlight_critical_paths(self, visualizer):
        """Test critical path highlighting."""
        # First get the D3 data
        d3_data = await visualizer.generate_d3_json()
        
        # Then highlight critical paths
        highlighted = await visualizer.highlight_critical_paths(d3_data)
        
        # Check that critical services are marked
        web_server_node = next((node for node in highlighted["nodes"] if node["id"] == "web_server"), None)
        database_node = next((node for node in highlighted["nodes"] if node["id"] == "database"), None)
        
        assert web_server_node is not None
        assert database_node is not None
        assert "isCritical" in web_server_node
        assert "isCritical" in database_node
        
        # Both should be critical due to high criticality
        assert web_server_node["isCritical"] is True
        assert database_node["isCritical"] is True
        
        # Check that critical paths are marked
        web_db_link = next((link for link in highlighted["links"] 
                          if link["source"] == "web_server" and link["target"] == "database"), None)
        assert web_db_link is not None
        assert "isCriticalPath" in web_db_link
        assert web_db_link["isCriticalPath"] is True
    
    @pytest.mark.asyncio
    async def test_generate_dependency_matrix(self, visualizer):
        """Test dependency matrix generation."""
        matrix_data = await visualizer.generate_dependency_matrix()
        
        # Check basic structure
        assert "services" in matrix_data
        assert "matrix" in matrix_data
        assert len(matrix_data["services"]) == 3
        assert len(matrix_data["matrix"]) == 3
        
        # Check matrix values
        services = matrix_data["services"]
        matrix = matrix_data["matrix"]
        
        web_idx = services.index("web_server")
        db_idx = services.index("database")
        cache_idx = services.index("cache")
        
        # web_server depends on database (hard dependency)
        assert matrix[web_idx][db_idx] is not None
        assert matrix[web_idx][db_idx]["type"] == "hard"
        
        # web_server depends on cache (soft dependency)
        assert matrix[web_idx][cache_idx] is not None
        assert matrix[web_idx][cache_idx]["type"] == "soft"
        
        # database doesn't depend on anything
        assert matrix[db_idx][web_idx] is None
        assert matrix[db_idx][cache_idx] is None
    
    @pytest.mark.asyncio
    async def test_generate_dependency_stats(self, visualizer):
        """Test dependency statistics generation."""
        stats = await visualizer.generate_dependency_stats()
        
        # Check basic stats
        assert "total_services" in stats
        assert stats["total_services"] == 3
        assert "total_dependencies" in stats
        assert stats["total_dependencies"] == 2
        assert "avg_dependencies_per_service" in stats
        
        # Check dependency type counts
        assert "dependency_types" in stats
        assert "hard" in stats["dependency_types"]
        assert "soft" in stats["dependency_types"]
        assert stats["dependency_types"]["hard"] == 1
        assert stats["dependency_types"]["soft"] == 1
        
        # Check service status counts
        assert "service_status" in stats
        assert "healthy" in stats["service_status"]
        assert "degraded" in stats["service_status"]
        assert stats["service_status"]["healthy"] == 2
        assert stats["service_status"]["degraded"] == 1
        
        # Check criticality distribution
        assert "criticality_distribution" in stats
        assert "high" in stats["criticality_distribution"]
        assert stats["criticality_distribution"]["high"] == 2  # web_server and database
        
        # Check bottleneck detection
        assert "potential_bottlenecks" in stats
        assert len(stats["potential_bottlenecks"]) > 0
        # Database should be identified as a bottleneck (has web_server as dependent)
        database_bottleneck = next((b for b in stats["potential_bottlenecks"] if b["service"] == "database"), None)
        assert database_bottleneck is not None


if __name__ == "__main__":
    pytest.main([__file__])