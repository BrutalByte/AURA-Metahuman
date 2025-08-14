"""
Dependency Visualizer - Visualization tools for service dependency relationships.

Provides tools for generating visual representations of service dependency graphs
in various formats including Mermaid diagrams and D3.js compatible JSON.
"""

import logging
import json
from typing import Dict, List, Any, Optional, Set, Tuple
import colorsys

from .enhanced_dependency_models import (
    GraphNode,
    GraphEdge,
    DependencyGraph
)
from .dependency_manager import (
    DependencyTypeEnum,
    ImpactLevelEnum
)
from .interfaces import ServiceStatusEnum


logger = logging.getLogger(__name__)


class DependencyVisualizer:
    """Visualizer for dependency relationships."""
    
    def __init__(self, dependency_manager):
        """Initialize the dependency visualizer."""
        self.dependency_manager = dependency_manager
        self.logger = logging.getLogger(__name__)
        
        # Color schemes for different visualization formats
        self.status_colors = {
            ServiceStatusEnum.HEALTHY: "#66FF66",  # Green
            ServiceStatusEnum.DEGRADED: "#FFCC66",  # Orange
            ServiceStatusEnum.FAILED: "#FF6666",    # Red
            ServiceStatusEnum.RECOVERING: "#66CCFF", # Blue
            ServiceStatusEnum.UNKNOWN: "#CCCCCC"    # Gray
        }
        
        self.dependency_type_styles = {
            DependencyTypeEnum.HARD: {
                "color": "#FF0000",  # Red
                "stroke_width": 2,
                "style": "solid"
            },
            DependencyTypeEnum.SOFT: {
                "color": "#0000FF",  # Blue
                "stroke_width": 1.5,
                "style": "dashed"
            },
            DependencyTypeEnum.OPTIONAL: {
                "color": "#999999",  # Gray
                "stroke_width": 1,
                "style": "dotted"
            }
        }
    
    async def generate_graph_data(self) -> DependencyGraph:
        """Generate graph data structure for visualization."""
        return await self.dependency_manager.get_dependency_graph()
    
    async def generate_mermaid_diagram(self, 
                                     highlight_critical: bool = True, 
                                     diagram_type: str = "graph",
                                     direction: str = "TD") -> str:
        """Generate a Mermaid.js compatible diagram string.
        
        Args:
            highlight_critical: Whether to highlight critical services and bottlenecks
            diagram_type: Type of diagram ('graph', 'flowchart', 'gitgraph')
            direction: Direction of the diagram ('TD', 'LR', 'BT', 'RL')
        """
        graph = await self.generate_graph_data()
        
        # Start the graph definition with specified type and direction
        if diagram_type == "flowchart":
            mermaid = f"flowchart {direction}\n"
        else:
            mermaid = f"graph {direction}\n"
        
        # Identify critical services and bottlenecks if highlighting is enabled
        critical_services = set()
        bottlenecks = set()
        
        if highlight_critical:
            critical_services, bottlenecks = await self._identify_critical_services(graph)
        
        # Add nodes with styling
        for node in graph.nodes:
            node_style = self._get_mermaid_node_style(node, 
                                                    is_critical=node.id in critical_services,
                                                    is_bottleneck=node.id in bottlenecks)
            
            # Add criticality indicator to label
            criticality_indicator = self._get_criticality_indicator(node.criticality)
            
            # Add bottleneck indicator if applicable
            bottleneck_indicator = "⚠️ " if node.id in bottlenecks else ""
            
            # Add node with ID and label
            mermaid += f"    {node.id}[\"{bottleneck_indicator}{criticality_indicator}{node.label}\"]\n"
            
            # Add styling
            if node_style:
                mermaid += f"    {node_style}\n"
        
        # Add edges with styling
        for edge in graph.edges:
            edge_style = self._get_mermaid_edge_style(edge, 
                                                    is_critical_path=edge.target in critical_services)
            
            # Add edge with styling
            mermaid += f"    {edge.source} {edge_style} {edge.target}\n"
        
        # Add legend
        mermaid += self._generate_mermaid_legend()
        
        return mermaid
    
    async def generate_simplified_mermaid_diagram(self, max_nodes: int = 20) -> str:
        """Generate a simplified Mermaid diagram for large dependency graphs."""
        graph = await self.generate_graph_data()
        
        # If the graph is small enough, return the full diagram
        if len(graph.nodes) <= max_nodes:
            return await self.generate_mermaid_diagram()
        
        # For large graphs, show only the most critical services
        critical_services, bottlenecks = await self._identify_critical_services(graph)
        
        # Select nodes to include: critical services, bottlenecks, and high-criticality nodes
        selected_nodes = set()
        selected_nodes.update(critical_services)
        selected_nodes.update(bottlenecks)
        
        # Add high-criticality nodes until we reach max_nodes
        remaining_slots = max_nodes - len(selected_nodes)
        if remaining_slots > 0:
            high_crit_nodes = [node for node in graph.nodes 
                             if node.criticality > 0.7 and node.id not in selected_nodes]
            high_crit_nodes.sort(key=lambda x: x.criticality, reverse=True)
            
            for node in high_crit_nodes[:remaining_slots]:
                selected_nodes.add(node.id)
        
        # Filter graph to include only selected nodes and their direct relationships
        filtered_nodes = [node for node in graph.nodes if node.id in selected_nodes]
        filtered_edges = [edge for edge in graph.edges 
                         if edge.source in selected_nodes and edge.target in selected_nodes]
        
        # Create simplified graph
        simplified_graph = DependencyGraph(nodes=filtered_nodes, edges=filtered_edges)
        
        # Generate Mermaid diagram
        mermaid = "graph TD\n"
        mermaid += "    %% Simplified view showing most critical services only\n"
        
        # Add nodes
        for node in simplified_graph.nodes:
            is_critical = node.id in critical_services
            is_bottleneck = node.id in bottlenecks
            
            node_style = self._get_mermaid_node_style(node, is_critical, is_bottleneck)
            criticality_indicator = self._get_criticality_indicator(node.criticality)
            bottleneck_indicator = "⚠️ " if is_bottleneck else ""
            
            mermaid += f"    {node.id}[\"{bottleneck_indicator}{criticality_indicator}{node.label}\"]\n"
            if node_style:
                mermaid += f"    {node_style}\n"
        
        # Add edges
        for edge in simplified_graph.edges:
            edge_style = self._get_mermaid_edge_style(edge, edge.target in critical_services)
            mermaid += f"    {edge.source} {edge_style} {edge.target}\n"
        
        # Add note about simplification
        mermaid += "\n    %% Note: This is a simplified view\n"
        mermaid += f"    Note[\"Showing {len(selected_nodes)} of {len(graph.nodes)} services\"]\n"
        mermaid += "    style Note fill:#FFFFCC,stroke:#CCCC00\n"
        
        return mermaid
    
    async def generate_clustered_mermaid_diagram(self, cluster_by: str = "type") -> str:
        """Generate a Mermaid diagram with services grouped into clusters."""
        graph = await self.generate_graph_data()
        
        # Group services by the specified attribute
        clusters = {}
        for node in graph.nodes:
            if cluster_by == "type":
                cluster_key = node.type or "Unknown"
            elif cluster_by == "criticality":
                if node.criticality > 0.8:
                    cluster_key = "High Criticality"
                elif node.criticality > 0.5:
                    cluster_key = "Medium Criticality"
                else:
                    cluster_key = "Low Criticality"
            elif cluster_by == "status":
                cluster_key = node.status.value
            else:
                cluster_key = "All Services"
            
            if cluster_key not in clusters:
                clusters[cluster_key] = []
            clusters[cluster_key].append(node)
        
        # Generate Mermaid diagram with subgraphs
        mermaid = "graph TD\n"
        
        # Identify critical services and bottlenecks
        critical_services, bottlenecks = await self._identify_critical_services(graph)
        
        # Add clustered nodes
        for cluster_name, nodes in clusters.items():
            # Sanitize cluster name for Mermaid
            cluster_id = cluster_name.replace(" ", "_").replace("-", "_")
            
            mermaid += f"    subgraph {cluster_id}[\"{cluster_name}\"]\n"
            
            for node in nodes:
                is_critical = node.id in critical_services
                is_bottleneck = node.id in bottlenecks
                
                criticality_indicator = self._get_criticality_indicator(node.criticality)
                bottleneck_indicator = "⚠️ " if is_bottleneck else ""
                
                mermaid += f"        {node.id}[\"{bottleneck_indicator}{criticality_indicator}{node.label}\"]\n"
                
                # Add node styling
                node_style = self._get_mermaid_node_style(node, is_critical, is_bottleneck)
                if node_style:
                    mermaid += f"        {node_style}\n"
            
            mermaid += "    end\n"
        
        # Add edges between services
        for edge in graph.edges:
            edge_style = self._get_mermaid_edge_style(edge, edge.target in critical_services)
            mermaid += f"    {edge.source} {edge_style} {edge.target}\n"
        
        # Add legend
        mermaid += self._generate_mermaid_legend()
        
        return mermaid
    
    def _get_mermaid_node_style(self, node: GraphNode, is_critical: bool = False, is_bottleneck: bool = False) -> str:
        """Get Mermaid style string for a node."""
        fill_color = self.status_colors.get(node.status, "#CCCCCC")
        stroke_color = self._darken_color(fill_color, 0.3)
        
        # Adjust stroke width based on criticality and special status
        stroke_width = 1
        if is_critical or node.criticality > 0.8:
            stroke_width = 4
            stroke_color = "#FF0000"  # Red for critical services
        elif is_bottleneck or node.criticality > 0.5:
            stroke_width = 3
            stroke_color = "#FF8800"  # Orange for bottlenecks
        elif node.criticality > 0.3:
            stroke_width = 2
        
        # Add special styling for critical services
        if is_critical:
            fill_color = self._lighten_color(fill_color, 0.2)  # Slightly lighter fill
        
        return f"style {node.id} fill:{fill_color},stroke:{stroke_color},stroke-width:{stroke_width}px"
    
    def _get_mermaid_edge_style(self, edge: GraphEdge, is_critical_path: bool = False) -> str:
        """Get Mermaid style string for an edge."""
        if edge.dependency_type == DependencyTypeEnum.HARD:
            if is_critical_path:
                return "===>"  # Extra thick arrow for critical hard dependency
            return "==>"  # Thick arrow for hard dependency
        elif edge.dependency_type == DependencyTypeEnum.SOFT:
            if is_critical_path:
                return "--->"  # Thicker dashed arrow for critical soft dependency
            return "-->"  # Dashed arrow for soft dependency
        else:
            return "-.->."  # Dotted arrow for optional dependency
    
    def _generate_mermaid_legend(self) -> str:
        """Generate a legend for the Mermaid diagram."""
        legend = "\n    %% Legend\n"
        legend += "    subgraph Legend[\"Dependency Graph Legend\"]\n"
        
        # Status legend
        legend += "        StatusLegend[\"Service Status\"]\n"
        for status, color in self.status_colors.items():
            legend += f"        {status.name}[\"● {status.value}\"]\n"
            legend += f"        style {status.name} fill:{color},stroke:{self._darken_color(color, 0.3)}\n"
        
        # Dependency type legend
        legend += "        DependencyLegend[\"Dependency Types\"]\n"
        legend += "        HARD_DEP[\"==> Hard Dependency\"]\n"
        legend += "        SOFT_DEP[\"--> Soft Dependency\"]\n"
        legend += "        OPTIONAL_DEP[\"-.->.Optional Dependency\"]\n"
        
        # Criticality legend
        legend += "        CriticalityLegend[\"Criticality Levels\"]\n"
        legend += "        HIGH_CRIT[\"🔴 High (>0.8)\"]\n"
        legend += "        MED_CRIT[\"🟠 Medium (0.3-0.8)\"]\n"
        legend += "        LOW_CRIT[\"🟢 Low (<0.3)\"]\n"
        
        # Special indicators legend
        legend += "        SpecialLegend[\"Special Indicators\"]\n"
        legend += "        BOTTLENECK[\"⚠️ Potential Bottleneck\"]\n"
        legend += "        CRITICAL_BORDER[\"Red Border: Critical Service\"]\n"
        legend += "        THICK_EDGE[\"Thick Edge: Critical Path\"]\n"
        
        # Style the legend items
        legend += "        style StatusLegend fill:#E6F3FF,stroke:#0066CC\n"
        legend += "        style DependencyLegend fill:#FFF2E6,stroke:#CC6600\n"
        legend += "        style CriticalityLegend fill:#E6FFE6,stroke:#00CC00\n"
        legend += "        style SpecialLegend fill:#FFE6E6,stroke:#CC0000\n"
        legend += "        style BOTTLENECK fill:#FFEEAA,stroke:#FF8800\n"
        legend += "        style CRITICAL_BORDER fill:#FFCCCC,stroke:#FF0000,stroke-width:3px\n"
        
        legend += "    end\n"
        
        return legend
    
    def _get_criticality_indicator(self, criticality: float) -> str:
        """Get a visual indicator for criticality level."""
        if criticality > 0.8:
            return "🔴 "  # Red circle for high criticality
        elif criticality > 0.5:
            return "🟠 "  # Orange circle for medium criticality
        else:
            return "🟢 "  # Green circle for low criticality
    
    def _darken_color(self, hex_color: str, factor: float = 0.3) -> str:
        """Darken a hex color by the given factor."""
        # Convert hex to RGB
        hex_color = hex_color.lstrip('#')
        r, g, b = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        
        # Convert RGB to HSV
        h, s, v = colorsys.rgb_to_hsv(r/255, g/255, b/255)
        
        # Darken by reducing value
        v = max(0, v * (1 - factor))
        
        # Convert back to RGB
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        
        # Convert to hex
        return f"#{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}"
    
    def _lighten_color(self, hex_color: str, factor: float = 0.2) -> str:
        """Lighten a hex color by the given factor."""
        # Convert hex to RGB
        hex_color = hex_color.lstrip('#')
        r, g, b = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        
        # Convert RGB to HSV
        h, s, v = colorsys.rgb_to_hsv(r/255, g/255, b/255)
        
        # Lighten by increasing value
        v = min(1.0, v + factor)
        
        # Convert back to RGB
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        
        # Convert to hex
        return f"#{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}"
    
    async def _identify_critical_services(self, graph: DependencyGraph) -> Tuple[Set[str], Set[str]]:
        """Identify critical services and potential bottlenecks."""
        critical_services = set()
        bottlenecks = set()
        
        # Count dependents for each service
        dependents_count = {}
        for edge in graph.edges:
            target = edge.target
            if target not in dependents_count:
                dependents_count[target] = 0
            dependents_count[target] += 1
        
        # Identify critical services and bottlenecks
        for node in graph.nodes:
            # High criticality services
            if node.criticality > 0.8:
                critical_services.add(node.id)
            
            # Services with many dependents (potential bottlenecks)
            if node.id in dependents_count and dependents_count[node.id] > 2:
                bottlenecks.add(node.id)
                
            # Services that are both critical and bottlenecks are extra critical
            if node.id in critical_services and node.id in bottlenecks:
                critical_services.add(node.id)  # Ensure it's marked as critical
        
        return critical_services, bottlenecks
    
    async def generate_d3_json(self) -> Dict[str, Any]:
        """Generate D3.js compatible JSON for interactive visualizations."""
        graph = await self.generate_graph_data()
        
        # Convert to D3 format
        d3_data = {
            "nodes": [],
            "links": []
        }
        
        # Add nodes
        for node in graph.nodes:
            d3_node = {
                "id": node.id,
                "label": node.label,
                "type": node.type,
                "criticality": node.criticality,
                "status": node.status.value,
                "color": self.status_colors.get(node.status, "#CCCCCC"),
                "size": 10 + (node.criticality * 10),  # Size based on criticality
                "metadata": node.metadata
            }
            d3_data["nodes"].append(d3_node)
        
        # Add links (edges)
        for edge in graph.edges:
            style = self.dependency_type_styles.get(edge.dependency_type, {})
            d3_link = {
                "source": edge.source,
                "target": edge.target,
                "type": edge.dependency_type.value,
                "criticality": edge.criticality,
                "color": style.get("color", "#999999"),
                "strokeWidth": style.get("stroke_width", 1),
                "style": style.get("style", "solid"),
                "metadata": edge.metadata
            }
            d3_data["links"].append(d3_link)
        
        return d3_data
    
    async def highlight_critical_paths(self, graph_data: Dict[str, Any]) -> Dict[str, Any]:
        """Highlight critical paths and potential bottlenecks in the graph."""
        # Make a copy of the graph data to avoid modifying the original
        highlighted_graph = json.loads(json.dumps(graph_data))
        
        # Find critical services (high criticality or many dependents)
        critical_services = set()
        service_dependents_count = {}
        
        # Count dependents for each service
        for link in highlighted_graph["links"]:
            target = link["target"]
            if target not in service_dependents_count:
                service_dependents_count[target] = 0
            service_dependents_count[target] += 1
        
        # Identify critical services
        for node in highlighted_graph["nodes"]:
            # High criticality services
            if node["criticality"] > 0.8:
                critical_services.add(node["id"])
            
            # Services with many dependents (potential bottlenecks)
            if node["id"] in service_dependents_count and service_dependents_count[node["id"]] > 2:
                critical_services.add(node["id"])
        
        # Highlight critical services
        for node in highlighted_graph["nodes"]:
            if node["id"] in critical_services:
                node["isCritical"] = True
                node["borderWidth"] = 3
                node["borderColor"] = "#FF0000"  # Red border
            else:
                node["isCritical"] = False
        
        # Highlight links in critical paths
        for link in highlighted_graph["links"]:
            if link["target"] in critical_services:
                link["isCriticalPath"] = True
                link["strokeWidth"] = link.get("strokeWidth", 1) + 1
                link["opacity"] = 1.0
            else:
                link["isCriticalPath"] = False
                link["opacity"] = 0.7
        
        return highlighted_graph
    
    async def generate_dependency_matrix(self) -> Dict[str, Any]:
        """Generate a dependency matrix representation."""
        graph = await self.generate_graph_data()
        
        # Get all service names
        service_names = [node.id for node in graph.nodes]
        service_names.sort()  # Sort for consistent ordering
        
        # Create empty matrix
        matrix = []
        for i in range(len(service_names)):
            row = []
            for j in range(len(service_names)):
                row.append(None)
            matrix.append(row)
        
        # Fill matrix with dependency relationships
        for edge in graph.edges:
            source_idx = service_names.index(edge.source)
            target_idx = service_names.index(edge.target)
            
            # Matrix[i][j] means service i depends on service j
            matrix[source_idx][target_idx] = {
                "type": edge.dependency_type.value,
                "criticality": edge.criticality
            }
        
        return {
            "services": service_names,
            "matrix": matrix
        }
    
    async def generate_dependency_stats(self) -> Dict[str, Any]:
        """Generate statistics about the dependency graph."""
        graph = await self.generate_graph_data()
        
        # Basic stats
        stats = {
            "total_services": len(graph.nodes),
            "total_dependencies": len(graph.edges),
            "avg_dependencies_per_service": len(graph.edges) / len(graph.nodes) if len(graph.nodes) > 0 else 0
        }
        
        # Count by dependency type
        dependency_types = {}
        for edge in graph.edges:
            dep_type = edge.dependency_type.value
            if dep_type not in dependency_types:
                dependency_types[dep_type] = 0
            dependency_types[dep_type] += 1
        stats["dependency_types"] = dependency_types
        
        # Count by service status
        service_status = {}
        for node in graph.nodes:
            status = node.status.value
            if status not in service_status:
                service_status[status] = 0
            service_status[status] += 1
        stats["service_status"] = service_status
        
        # Criticality distribution
        criticality_ranges = {"low": 0, "medium": 0, "high": 0}
        for node in graph.nodes:
            if node.criticality < 0.3:
                criticality_ranges["low"] += 1
            elif node.criticality < 0.7:
                criticality_ranges["medium"] += 1
            else:
                criticality_ranges["high"] += 1
        stats["criticality_distribution"] = criticality_ranges
        
        # Find potential bottlenecks (services with many dependents)
        dependents_count = {}
        for edge in graph.edges:
            target = edge.target
            if target not in dependents_count:
                dependents_count[target] = 0
            dependents_count[target] += 1
        
        bottlenecks = []
        for service, count in dependents_count.items():
            if count > 2:  # Services with more than 2 dependents
                bottlenecks.append({
                    "service": service,
                    "dependents_count": count
                })
        stats["potential_bottlenecks"] = sorted(bottlenecks, key=lambda x: x["dependents_count"], reverse=True)
        
        return stats