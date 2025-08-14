"""
Unit tests for Mermaid diagram generation functionality.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock

from core.dependency_visualizer import DependencyVisualizer
from core.enhanced_dependency_models import GraphNode, GraphEdge, DependencyGraph
from core.dependency_manager import DependencyTypeEnum, ImpactLevelEnum
from core.interfaces import ServiceStatusEnum


class TestMermaidGeneration:
    """Test cases for Mermaid diagram generation."""
    
    @pytest.fixture
    def mock_dependency_manager(self):
        """Create a mock dependency manager."""
        manager = Mock()
        return manager
    
    @pytest.fixture
    def visualizer(self, mock_dependency_manager):
        """Create a dependency visualizer instance."""
        return DependencyVisualizer(mock_dependency_manager)
    
    @pytest.fixture
    def sample_graph(self):
        """Create a sample dependency graph for testing."""
        nodes = [
            GraphNode(
                id="service_a",
                label="Service A",
                type="api",
                criticality=0.9,
                status=ServiceStatusEnum.HEALTHY,
                metadata={}
            ),
            GraphNode(
                id="service_b",
                label="Service B",
                type="database",
                criticality=0.7,
                status=ServiceStatusEnum.DEGRADED,
                metadata={}
            ),
            GraphNode(
                id="service_c",
                label="Service C",
                type="cache",
                criticality=0.3,
                status=ServiceStatusEnum.HEALTHY,
                metadata={}
            ),
            GraphNode(
                id="service_d",
                label="Service D",
                type="worker",
                criticality=0.4,
                status=ServiceStatusEnum.HEALTHY,
                metadata={}
            )
        ]
        
        edges = [
            GraphEdge(
                source="service_a",
                target="service_b",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                metadata={}
            ),
            GraphEdge(
                source="service_a",
                target="service_c",
                dependency_type=DependencyTypeEnum.SOFT,
                criticality=0.4,
                metadata={}
            ),
            GraphEdge(
                source="service_c",
                target="service_b",
                dependency_type=DependencyTypeEnum.OPTIONAL,
                criticality=0.2,
                metadata={}
            ),
            GraphEdge(
                source="service_d",
                target="service_b",
                dependency_type=DependencyTypeEnum.SOFT,
                criticality=0.3,
                metadata={}
            )
        ]
        
        return DependencyGraph(nodes=nodes, edges=edges)
    
    @pytest.mark.asyncio
    async def test_generate_basic_mermaid_diagram(self, visualizer, sample_graph):
        """Test basic Mermaid diagram generation."""
        # Mock the dependency manager to return our sample graph
        visualizer.dependency_manager.get_dependency_graph = AsyncMock(return_value=sample_graph)
        
        # Generate the diagram
        diagram = await visualizer.generate_mermaid_diagram()
        
        # Verify the diagram structure
        assert diagram.startswith("graph TD")
        assert "service_a" in diagram
        assert "service_b" in diagram
        assert "service_c" in diagram
        assert "Service A" in diagram
        assert "Service B" in diagram
        assert "Service C" in diagram
        
        # Verify edge styles
        assert "==>" in diagram  # Hard dependency
        assert "-->" in diagram  # Soft dependency
        assert "-.->." in diagram  # Optional dependency
        
        # Verify legend is included
        assert "Legend" in diagram
        assert "Service Status" in diagram
        assert "Dependency Types" in diagram
    
    @pytest.mark.asyncio
    async def test_generate_mermaid_with_highlighting(self, visualizer, sample_graph):
        """Test Mermaid diagram generation with critical service highlighting."""
        visualizer.dependency_manager.get_dependency_graph = AsyncMock(return_value=sample_graph)
        
        # Generate diagram with highlighting
        diagram = await visualizer.generate_mermaid_diagram(highlight_critical=True)
        
        # Verify critical service indicators
        assert "🔴" in diagram  # High criticality indicator for service_a
        assert "🟠" in diagram  # Medium criticality indicator for service_b
        assert "🟢" in diagram  # Low criticality indicator for service_c
        
        # Verify styling is applied
        assert "style service_a" in diagram
        assert "stroke-width:4px" in diagram  # Critical service styling
    
    @pytest.mark.asyncio
    async def test_generate_mermaid_different_directions(self, visualizer, sample_graph):
        """Test Mermaid diagram generation with different directions."""
        visualizer.dependency_manager.get_dependency_graph = AsyncMock(return_value=sample_graph)
        
        # Test different directions
        directions = ["TD", "LR", "BT", "RL"]
        
        for direction in directions:
            diagram = await visualizer.generate_mermaid_diagram(direction=direction)
            assert f"graph {direction}" in diagram
    
    @pytest.mark.asyncio
    async def test_generate_flowchart_diagram(self, visualizer, sample_graph):
        """Test flowchart diagram generation."""
        visualizer.dependency_manager.get_dependency_graph = AsyncMock(return_value=sample_graph)
        
        # Generate flowchart
        diagram = await visualizer.generate_mermaid_diagram(diagram_type="flowchart")
        
        assert diagram.startswith("flowchart TD")
    
    @pytest.mark.asyncio
    async def test_generate_simplified_mermaid_diagram(self, visualizer, sample_graph):
        """Test simplified Mermaid diagram generation."""
        visualizer.dependency_manager.get_dependency_graph = AsyncMock(return_value=sample_graph)
        
        # Generate simplified diagram
        diagram = await visualizer.generate_simplified_mermaid_diagram(max_nodes=2)
        
        # Should include most critical services
        assert "service_a" in diagram  # Highest criticality
        # service_b should be included as it's a bottleneck (has 2 dependents now)
        
        # Should include simplification note
        assert "Simplified view" in diagram
        assert "Showing" in diagram
    
    @pytest.mark.asyncio
    async def test_generate_clustered_mermaid_diagram(self, visualizer, sample_graph):
        """Test clustered Mermaid diagram generation."""
        visualizer.dependency_manager.get_dependency_graph = AsyncMock(return_value=sample_graph)
        
        # Generate clustered diagram by type
        diagram = await visualizer.generate_clustered_mermaid_diagram(cluster_by="type")
        
        # Verify subgraphs are created
        assert "subgraph api" in diagram
        assert "subgraph database" in diagram
        assert "subgraph cache" in diagram
        
        # Verify services are in their clusters
        assert "service_a" in diagram
        assert "service_b" in diagram
        assert "service_c" in diagram
    
    @pytest.mark.asyncio
    async def test_generate_clustered_by_criticality(self, visualizer, sample_graph):
        """Test clustering by criticality level."""
        visualizer.dependency_manager.get_dependency_graph = AsyncMock(return_value=sample_graph)
        
        # Generate clustered diagram by criticality
        diagram = await visualizer.generate_clustered_mermaid_diagram(cluster_by="criticality")
        
        # Verify criticality-based clusters
        assert "High_Criticality" in diagram
        assert "Medium_Criticality" in diagram
        assert "Low_Criticality" in diagram
    
    @pytest.mark.asyncio
    async def test_generate_clustered_by_status(self, visualizer, sample_graph):
        """Test clustering by service status."""
        visualizer.dependency_manager.get_dependency_graph = AsyncMock(return_value=sample_graph)
        
        # Generate clustered diagram by status
        diagram = await visualizer.generate_clustered_mermaid_diagram(cluster_by="status")
        
        # Verify status-based clusters
        assert "healthy" in diagram.lower()
        assert "degraded" in diagram.lower()
    
    def test_get_criticality_indicator(self, visualizer):
        """Test criticality indicator generation."""
        # Test high criticality
        indicator = visualizer._get_criticality_indicator(0.9)
        assert indicator == "🔴 "
        
        # Test medium criticality
        indicator = visualizer._get_criticality_indicator(0.6)
        assert indicator == "🟠 "
        
        # Test low criticality
        indicator = visualizer._get_criticality_indicator(0.2)
        assert indicator == "🟢 "
    
    def test_color_manipulation(self, visualizer):
        """Test color darkening and lightening functions."""
        # Test darkening
        dark_color = visualizer._darken_color("#FF0000", 0.3)
        assert dark_color.startswith("#")
        assert len(dark_color) == 7
        
        # Test lightening
        light_color = visualizer._lighten_color("#FF0000", 0.2)
        assert light_color.startswith("#")
        assert len(light_color) == 7
    
    @pytest.mark.asyncio
    async def test_identify_critical_services(self, visualizer, sample_graph):
        """Test critical service identification."""
        # Test the critical service identification logic
        critical_services, bottlenecks = await visualizer._identify_critical_services(sample_graph)
        
        # service_a should be critical (criticality > 0.8)
        assert "service_a" in critical_services
        
        # service_b should be a bottleneck (has 3 dependents: service_a, service_c, and service_d)
        assert "service_b" in bottlenecks
    
    def test_mermaid_edge_styles(self, visualizer):
        """Test Mermaid edge style generation."""
        # Create mock edges
        hard_edge = Mock()
        hard_edge.dependency_type = DependencyTypeEnum.HARD
        
        soft_edge = Mock()
        soft_edge.dependency_type = DependencyTypeEnum.SOFT
        
        optional_edge = Mock()
        optional_edge.dependency_type = DependencyTypeEnum.OPTIONAL
        
        # Test edge styles
        assert visualizer._get_mermaid_edge_style(hard_edge) == "==>"
        assert visualizer._get_mermaid_edge_style(soft_edge) == "-->"
        assert visualizer._get_mermaid_edge_style(optional_edge) == "-.->."
        
        # Test critical path styling
        assert visualizer._get_mermaid_edge_style(hard_edge, is_critical_path=True) == "===>"
        assert visualizer._get_mermaid_edge_style(soft_edge, is_critical_path=True) == "--->"
    
    @pytest.mark.asyncio
    async def test_empty_graph_handling(self, visualizer):
        """Test handling of empty dependency graphs."""
        empty_graph = DependencyGraph(nodes=[], edges=[])
        visualizer.dependency_manager.get_dependency_graph = AsyncMock(return_value=empty_graph)
        
        # Should not crash with empty graph
        diagram = await visualizer.generate_mermaid_diagram()
        assert "graph TD" in diagram
        assert "Legend" in diagram
    
    @pytest.mark.asyncio
    async def test_large_graph_simplification(self, visualizer):
        """Test automatic simplification for large graphs."""
        # Create a large graph with many nodes
        nodes = []
        edges = []
        
        for i in range(25):  # More than max_nodes default of 20
            nodes.append(GraphNode(
                id=f"service_{i}",
                label=f"Service {i}",
                type="api",
                criticality=0.1 + (i * 0.03),  # Varying criticality
                status=ServiceStatusEnum.HEALTHY,
                metadata={}
            ))
        
        large_graph = DependencyGraph(nodes=nodes, edges=edges)
        visualizer.dependency_manager.get_dependency_graph = AsyncMock(return_value=large_graph)
        
        # Generate simplified diagram
        diagram = await visualizer.generate_simplified_mermaid_diagram(max_nodes=10)
        
        # Should include simplification note
        assert "Simplified view" in diagram
        
        # Should prioritize high-criticality services
        assert "service_24" in diagram  # Highest criticality service


if __name__ == "__main__":
    pytest.main([__file__])