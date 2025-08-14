/**
 * Dependency Graph Visualization Component
 * 
 * Interactive visualization of service dependency relationships using D3.js
 * Features:
 * - Interactive dependency graph with D3.js
 * - Filtering and zooming capabilities
 * - Color coding based on dependency types and criticality
 * - Critical path highlighting
 * - Node and link tooltips with detailed information
 * - Drag and drop functionality
 * - Legend and controls
 */

import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as d3 from 'd3';
import styles from './DependencyGraphVisualization.module.css';

interface GraphNode {
  id: string;
  label: string;
  type: string;
  criticality: number;
  status: string;
  color: string;
  size: number;
  metadata: any;
  isCritical?: boolean;
  borderWidth?: number;
  borderColor?: string;
}

interface GraphLink {
  source: string;
  target: string;
  type: string;
  criticality: number;
  color: string;
  strokeWidth: number;
  style: string;
  metadata: any;
  isCriticalPath?: boolean;
  opacity?: number;
}

interface DependencyGraphData {
  nodes: GraphNode[];
  links: GraphLink[];
}

interface DependencyGraphVisualizationProps {
  data?: DependencyGraphData;
  width?: number;
  height?: number;
  onNodeClick?: (node: GraphNode) => void;
  onLinkClick?: (link: GraphLink) => void;
  highlightCriticalPaths?: boolean;
  showFilters?: boolean;
  enableZoom?: boolean;
  enableDrag?: boolean;
}

const DependencyGraphVisualization: React.FC<DependencyGraphVisualizationProps> = ({
  data,
  width = 800,
  height = 600,
  onNodeClick,
  onLinkClick,
  highlightCriticalPaths = true,
  showFilters = true,
  enableZoom = true,
  enableDrag = true
}) => {
  const svgRef = useRef<SVGSVGElement>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [hoveredNode, setHoveredNode] = useState<GraphNode | null>(null);
  const [filteredData, setFilteredData] = useState<DependencyGraphData | null>(null);
  const [filters, setFilters] = useState({
    showHealthy: true,
    showDegraded: true,
    showFailed: true,
    showRecovering: true,
    showHardDeps: true,
    showSoftDeps: true,
    showOptionalDeps: true,
    minCriticality: 0,
    maxCriticality: 1
  });

  // Filter data based on current filters
  const applyFilters = useCallback((data: DependencyGraphData): DependencyGraphData => {
    if (!data) return { nodes: [], links: [] };

    const filteredNodes = data.nodes.filter(node => {
      // Filter by status
      const statusMap: { [key: string]: boolean } = {
        'healthy': filters.showHealthy,
        'degraded': filters.showDegraded,
        'failed': filters.showFailed,
        'recovering': filters.showRecovering
      };
      
      if (!statusMap[node.status.toLowerCase()]) return false;
      
      // Filter by criticality
      if (node.criticality < filters.minCriticality || node.criticality > filters.maxCriticality) {
        return false;
      }
      
      return true;
    });

    const nodeIds = new Set(filteredNodes.map(n => n.id));
    
    const filteredLinks = data.links.filter(link => {
      // Only include links where both nodes are visible
      if (!nodeIds.has(link.source as string) || !nodeIds.has(link.target as string)) {
        return false;
      }
      
      // Filter by dependency type
      const typeMap: { [key: string]: boolean } = {
        'hard': filters.showHardDeps,
        'soft': filters.showSoftDeps,
        'optional': filters.showOptionalDeps
      };
      
      return typeMap[link.type.toLowerCase()] !== false;
    });

    return { nodes: filteredNodes, links: filteredLinks };
  }, [filters]);

  // Update filtered data when data or filters change
  useEffect(() => {
    if (data) {
      setFilteredData(applyFilters(data));
    }
  }, [data, filters, applyFilters]);

  useEffect(() => {
    if (!filteredData || !svgRef.current) return;

    try {
      // Clear previous visualization
      d3.select(svgRef.current).selectAll('*').remove();

    const svg = d3.select(svgRef.current);
    const container = svg.append('g');

    // Add zoom behavior (if enabled)
    let zoom: d3.ZoomBehavior<SVGSVGElement, unknown> | null = null;
    if (enableZoom) {
      zoom = d3.zoom<SVGSVGElement, unknown>()
        .scaleExtent([0.1, 4])
        .on('zoom', (event) => {
          container.attr('transform', event.transform);
        });

      svg.call(zoom);
    }

    // Create simulation
    const simulation = d3.forceSimulation(filteredData.nodes as any)
      .force('link', d3.forceLink(filteredData.links).id((d: any) => d.id).distance(100))
      .force('charge', d3.forceManyBody().strength(-300))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collision', d3.forceCollide().radius((d: any) => d.size + 5));

    // Create arrow markers for directed edges
    const defs = svg.append('defs');
    
    // Define different arrow types for different dependency types
    const arrowTypes = [
      { id: 'arrow-hard', color: '#FF0000' },
      { id: 'arrow-soft', color: '#0000FF' },
      { id: 'arrow-optional', color: '#999999' }
    ];

    arrowTypes.forEach(arrow => {
      defs.append('marker')
        .attr('id', arrow.id)
        .attr('viewBox', '0 -5 10 10')
        .attr('refX', 15)
        .attr('refY', 0)
        .attr('markerWidth', 6)
        .attr('markerHeight', 6)
        .attr('orient', 'auto')
        .append('path')
        .attr('d', 'M0,-5L10,0L0,5')
        .attr('fill', arrow.color);
    });

    // Create links
    const link = container.append('g')
      .attr('class', 'links')
      .selectAll('line')
      .data(filteredData.links)
      .enter().append('line')
      .attr('stroke', (d: GraphLink) => d.color)
      .attr('stroke-width', (d: GraphLink) => d.strokeWidth)
      .attr('stroke-opacity', (d: GraphLink) => d.opacity || 0.7)
      .attr('stroke-dasharray', (d: GraphLink) => {
        if (d.style === 'dashed') return '5,5';
        if (d.style === 'dotted') return '2,2';
        return null;
      })
      .attr('marker-end', (d: GraphLink) => {
        if (d.type === 'hard') return 'url(#arrow-hard)';
        if (d.type === 'soft') return 'url(#arrow-soft)';
        return 'url(#arrow-optional)';
      })
      .style('cursor', 'pointer')
      .on('click', (event, d) => {
        event.stopPropagation();
        if (onLinkClick) onLinkClick(d);
      })
      .on('mouseover', function(event, d) {
        // Highlight link on hover
        d3.select(this).attr('stroke-opacity', 1);
        
        // Show tooltip
        const tooltip = d3.select('body').append('div')
          .attr('class', 'dependency-tooltip')
          .style('position', 'absolute')
          .style('background', 'rgba(0, 0, 0, 0.8)')
          .style('color', 'white')
          .style('padding', '8px')
          .style('border-radius', '4px')
          .style('font-size', '12px')
          .style('pointer-events', 'none')
          .style('z-index', '1000')
          .html(`
            <strong>${d.source} → ${d.target}</strong><br/>
            Type: ${d.type}<br/>
            Criticality: ${(d.criticality * 100).toFixed(0)}%
          `);

        tooltip.style('left', (event.pageX + 10) + 'px')
          .style('top', (event.pageY - 10) + 'px');
      })
      .on('mouseout', function(event, d) {
        d3.select(this).attr('stroke-opacity', d.opacity || 0.7);
        d3.selectAll('.dependency-tooltip').remove();
      });

    // Create nodes
    const nodeSelection = container.append('g')
      .attr('class', 'nodes')
      .selectAll('circle')
      .data(filteredData.nodes)
      .enter().append('circle')
      .attr('r', (d: GraphNode) => d.size)
      .attr('fill', (d: GraphNode) => d.color)
      .attr('stroke', (d: GraphNode) => d.borderColor || '#fff')
      .attr('stroke-width', (d: GraphNode) => d.borderWidth || 2)
      .style('cursor', 'pointer');

    // Add drag behavior (if enabled)
    if (enableDrag) {
      nodeSelection.call(d3.drag<SVGCircleElement, GraphNode>()
        .on('start', (event, d) => {
          if (!event.active) simulation.alphaTarget(0.3).restart();
          d.fx = d.x;
          d.fy = d.y;
        })
        .on('drag', (event, d) => {
          d.fx = event.x;
          d.fy = event.y;
        })
        .on('end', (event, d) => {
          if (!event.active) simulation.alphaTarget(0);
          d.fx = null;
          d.fy = null;
        })
      );
    }

    const node = nodeSelection
      .on('click', (event, d) => {
        event.stopPropagation();
        setSelectedNode(d);
        if (onNodeClick) onNodeClick(d);
      })
      .on('mouseover', (event, d) => {
        setHoveredNode(d);
        
        // Show tooltip
        const tooltip = d3.select('body').append('div')
          .attr('class', 'node-tooltip')
          .style('position', 'absolute')
          .style('background', 'rgba(0, 0, 0, 0.8)')
          .style('color', 'white')
          .style('padding', '8px')
          .style('border-radius', '4px')
          .style('font-size', '12px')
          .style('pointer-events', 'none')
          .style('z-index', '1000')
          .html(`
            <strong>${d.label}</strong><br/>
            Status: ${d.status}<br/>
            Type: ${d.type}<br/>
            Criticality: ${(d.criticality * 100).toFixed(0)}%
          `);

        tooltip.style('left', (event.pageX + 10) + 'px')
          .style('top', (event.pageY - 10) + 'px');
      })
      .on('mouseout', () => {
        setHoveredNode(null);
        d3.selectAll('.node-tooltip').remove();
      });

    // Add labels
    const labels = container.append('g')
      .attr('class', 'labels')
      .selectAll('text')
      .data(filteredData.nodes)
      .enter().append('text')
      .text((d: GraphNode) => d.label)
      .attr('font-size', '12px')
      .attr('font-family', 'Arial, sans-serif')
      .attr('text-anchor', 'middle')
      .attr('dy', '.35em')
      .attr('fill', '#333')
      .style('pointer-events', 'none');

    // Update positions on simulation tick
    simulation.on('tick', () => {
      link
        .attr('x1', (d: any) => d.source.x)
        .attr('y1', (d: any) => d.source.y)
        .attr('x2', (d: any) => d.target.x)
        .attr('y2', (d: any) => d.target.y);

      node
        .attr('cx', (d: any) => d.x)
        .attr('cy', (d: any) => d.y);

      labels
        .attr('x', (d: any) => d.x)
        .attr('y', (d: any) => d.y + d.size + 15);
    });

    // Cleanup function
      return () => {
        simulation.stop();
        d3.selectAll('.dependency-tooltip').remove();
        d3.selectAll('.node-tooltip').remove();
      };
    } catch (error) {
      console.error('Error rendering dependency graph:', error);
    }
  }, [filteredData, width, height, onNodeClick, onLinkClick, highlightCriticalPaths, enableZoom, enableDrag]);

  return (
    <div className={styles.container}>
      <svg
        ref={svgRef}
        width={width}
        height={height}
        className={styles.svg}
        role="img"
        aria-label="Dependency graph visualization"
      />
      
      {/* Legend */}
      <div className={styles.legend}>
        <div className={styles.legendTitle}>Legend</div>
        
        <div className={styles.legendItem}>
          <span className={styles.legendIcon} style={{ color: '#66FF66' }}>●</span>
          Healthy
        </div>
        <div className={styles.legendItem}>
          <span className={styles.legendIcon} style={{ color: '#FFCC66' }}>●</span>
          Degraded
        </div>
        <div className={styles.legendItem}>
          <span className={styles.legendIcon} style={{ color: '#FF6666' }}>●</span>
          Failed
        </div>
        <div className={styles.legendItem}>
          <span className={styles.legendIcon} style={{ color: '#66CCFF' }}>●</span>
          Recovering
        </div>
        
        <hr className={styles.legendSeparator} />
        
        <div className={styles.legendItem}>
          <span className={styles.legendIcon} style={{ color: '#FF0000' }}>—</span>
          Hard Dependency
        </div>
        <div className={styles.legendItem}>
          <span className={styles.legendIcon} style={{ color: '#0000FF' }}>- -</span>
          Soft Dependency
        </div>
        <div className={styles.legendItem}>
          <span className={styles.legendIcon} style={{ color: '#999999' }}>···</span>
          Optional Dependency
        </div>
      </div>

      {/* Controls */}
      <div className={styles.controls}>
        {enableZoom && (
          <button
            className={styles.controlButton}
            onClick={() => {
              const svg = d3.select(svgRef.current);
              svg.transition().duration(750).call(
                d3.zoom<SVGSVGElement, unknown>().transform,
                d3.zoomIdentity
              );
            }}
          >
            Reset Zoom
          </button>
        )}
        <button
          className={styles.controlButton}
          onClick={() => setSelectedNode(null)}
        >
          Clear Selection
        </button>
      </div>

      {/* Filter Controls */}
      {showFilters && (
        <div className={styles.filters}>
          <div className={styles.filtersTitle}>Filters</div>
          
          {/* Status Filters */}
          <div className={styles.filterSection}>
            <div className={styles.filterSectionTitle}>Status:</div>
            <div className={styles.filterOptions}>
              {[
                { key: 'showHealthy', label: 'Healthy', color: '#66FF66' },
                { key: 'showDegraded', label: 'Degraded', color: '#FFCC66' },
                { key: 'showFailed', label: 'Failed', color: '#FF6666' },
                { key: 'showRecovering', label: 'Recovering', color: '#66CCFF' }
              ].map(({ key, label, color }) => (
                <label key={key} className={styles.filterOption}>
                  <input
                    type="checkbox"
                    checked={filters[key as keyof typeof filters] as boolean}
                    onChange={(e) => setFilters(prev => ({ ...prev, [key]: e.target.checked }))}
                    className={styles.filterCheckbox}
                  />
                  <span className={styles.filterIcon} style={{ color }}>●</span>
                  {label}
                </label>
              ))}
            </div>
          </div>

          {/* Dependency Type Filters */}
          <div className={styles.filterSection}>
            <div className={styles.filterSectionTitle}>Dependencies:</div>
            <div className={styles.filterOptions}>
              {[
                { key: 'showHardDeps', label: 'Hard', color: '#FF0000' },
                { key: 'showSoftDeps', label: 'Soft', color: '#0000FF' },
                { key: 'showOptionalDeps', label: 'Optional', color: '#999999' }
              ].map(({ key, label, color }) => (
                <label key={key} className={styles.filterOption}>
                  <input
                    type="checkbox"
                    checked={filters[key as keyof typeof filters] as boolean}
                    onChange={(e) => setFilters(prev => ({ ...prev, [key]: e.target.checked }))}
                    className={styles.filterCheckbox}
                  />
                  <span className={styles.filterIcon} style={{ color }}>—</span>
                  {label}
                </label>
              ))}
            </div>
          </div>

          {/* Criticality Range */}
          <div className={styles.filterSection}>
            <div className={styles.filterSectionTitle}>Criticality Range:</div>
            <div className={styles.rangeContainer}>
              <input
                type="range"
                min="0"
                max="1"
                step="0.1"
                value={filters.minCriticality}
                onChange={(e) => setFilters(prev => ({ ...prev, minCriticality: parseFloat(e.target.value) }))}
                className={styles.rangeSlider}
              />
              <span className={styles.rangeValue}>{(filters.minCriticality * 100).toFixed(0)}%</span>
              <span>-</span>
              <input
                type="range"
                min="0"
                max="1"
                step="0.1"
                value={filters.maxCriticality}
                onChange={(e) => setFilters(prev => ({ ...prev, maxCriticality: parseFloat(e.target.value) }))}
                className={styles.rangeSlider}
              />
              <span className={styles.rangeValue}>{(filters.maxCriticality * 100).toFixed(0)}%</span>
            </div>
          </div>
        </div>
      )}

      {/* Selected Node Info */}
      {selectedNode && (
        <div className={styles.selectedNodeInfo}>
          <div className={styles.selectedNodeTitle}>
            {selectedNode.label}
          </div>
          <div className={styles.selectedNodeDetails}>
            <div className={styles.selectedNodeDetail}>
              Status:
              <span className={styles.selectedNodeStatus} style={{ color: selectedNode.color }}>●</span>
              {selectedNode.status}
            </div>
            <div className={styles.selectedNodeDetail}>
              Type: {selectedNode.type}
            </div>
            <div className={styles.selectedNodeDetail}>
              Criticality: {(selectedNode.criticality * 100).toFixed(0)}%
            </div>
            {selectedNode.isCritical && (
              <div className={styles.criticalWarning}>
                ⚠ Critical Service
              </div>
            )}
          </div>
          <button
            className={styles.closeButton}
            onClick={() => setSelectedNode(null)}
            aria-label="Close"
          >
            ×
          </button>
        </div>
      )}
    </div>
  );
};

export default DependencyGraphVisualization;