
import React, { useState, useRef, useEffect } from 'react';
import { AuraNode, ServiceStatusEnum, NodeTypeEnum } from '../../types/health-monitoring';

interface NetworkTopologyProps {
  nodes: AuraNode[];
  onNodeSelect?: (node: AuraNode) => void;
  onNodeAction?: (nodeId: string, action: string) => void;
}

interface NodePosition {
  x: number;
  y: number;
  node: AuraNode;
}

const NetworkTopology: React.FC<NetworkTopologyProps> = ({ 
  nodes, 
  onNodeSelect, 
  onNodeAction 
}) => {
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<'grid' | 'topology'>('topology');
  const [nodePositions, setNodePositions] = useState<NodePosition[]>([]);
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    // Calculate node positions for topology view
    if (nodes.length > 0) {
      const positions = calculateNodePositions(nodes);
      setNodePositions(positions);
    }
  }, [nodes]);

  const calculateNodePositions = (nodes: AuraNode[]): NodePosition[] => {
    const positions: NodePosition[] = [];
    const centerX = 300;
    const centerY = 200;
    const radius = 120;

    // Separate nodes by type
    const primaryNodes = nodes.filter(n => n.node_type === NodeTypeEnum.PRIMARY);
    const secondaryNodes = nodes.filter(n => n.node_type === NodeTypeEnum.SECONDARY);
    const clientNodes = nodes.filter(n => n.node_type === NodeTypeEnum.CLIENT);
    const edgeNodes = nodes.filter(n => n.node_type === NodeTypeEnum.EDGE);

    // Position primary nodes in center
    primaryNodes.forEach((node, index) => {
      positions.push({
        x: centerX + (index - primaryNodes.length / 2) * 60,
        y: centerY - 40,
        node
      });
    });

    // Position secondary nodes in inner circle
    secondaryNodes.forEach((node, index) => {
      const angle = (index / secondaryNodes.length) * 2 * Math.PI;
      positions.push({
        x: centerX + Math.cos(angle) * (radius * 0.6),
        y: centerY + Math.sin(angle) * (radius * 0.6),
        node
      });
    });

    // Position client nodes in outer circle
    clientNodes.forEach((node, index) => {
      const angle = (index / clientNodes.length) * 2 * Math.PI;
      positions.push({
        x: centerX + Math.cos(angle) * radius,
        y: centerY + Math.sin(angle) * radius,
        node
      });
    });

    // Position edge nodes at the periphery
    edgeNodes.forEach((node, index) => {
      const angle = (index / edgeNodes.length) * 2 * Math.PI;
      positions.push({
        x: centerX + Math.cos(angle) * (radius * 1.3),
        y: centerY + Math.sin(angle) * (radius * 1.3),
        node
      });
    });

    return positions;
  };

  const getNodeColor = (status: ServiceStatusEnum): string => {
    switch (status) {
      case ServiceStatusEnum.HEALTHY:
        return '#10B981'; // green-500
      case ServiceStatusEnum.DEGRADED:
        return '#F59E0B'; // yellow-500
      case ServiceStatusEnum.FAILED:
        return '#EF4444'; // red-500
      case ServiceStatusEnum.RECOVERING:
        return '#3B82F6'; // blue-500
      default:
        return '#6B7280'; // gray-500
    }
  };

  const getNodeTypeIcon = (nodeType: NodeTypeEnum): string => {
    switch (nodeType) {
      case NodeTypeEnum.PRIMARY:
        return '🏢';
      case NodeTypeEnum.SECONDARY:
        return '🏬';
      case NodeTypeEnum.CLIENT:
        return '💻';
      case NodeTypeEnum.EDGE:
        return '📡';
      default:
        return '⚪';
    }
  };

  const handleNodeClick = (node: AuraNode) => {
    setSelectedNode(node.node_id);
    if (onNodeSelect) {
      onNodeSelect(node);
    }
  };

  const renderTopologyView = () => (
    <div className="relative">
      <svg
        ref={svgRef}
        width="600"
        height="400"
        className="border border-gray-200 rounded-lg bg-gray-50"
      >
        {/* Connection lines */}
        {nodePositions.map((position, index) => {
          if (position.node.node_type === NodeTypeEnum.PRIMARY) return null;
          
          // Find primary node to connect to
          const primaryPosition = nodePositions.find(p => p.node.node_type === NodeTypeEnum.PRIMARY);
          if (!primaryPosition) return null;

          return (
            <line
              key={`connection-${index}`}
              x1={position.x}
              y1={position.y}
              x2={primaryPosition.x}
              y2={primaryPosition.y}
              stroke="#D1D5DB"
              strokeWidth="1"
              strokeDasharray={position.node.health_status === ServiceStatusEnum.FAILED ? "5,5" : "none"}
            />
          );
        })}

        {/* Nodes */}
        {nodePositions.map((position, index) => (
          <g key={position.node.node_id}>
            <circle
              cx={position.x}
              cy={position.y}
              r="20"
              fill={getNodeColor(position.node.health_status)}
              stroke={selectedNode === position.node.node_id ? "#1F2937" : "#FFFFFF"}
              strokeWidth={selectedNode === position.node.node_id ? "3" : "2"}
              className="cursor-pointer hover:opacity-80 transition-opacity"
              onClick={() => handleNodeClick(position.node)}
            />
            <text
              x={position.x}
              y={position.y + 5}
              textAnchor="middle"
              className="text-xs font-bold fill-white pointer-events-none"
            >
              {getNodeTypeIcon(position.node.node_type)}
            </text>
            <text
              x={position.x}
              y={position.y + 35}
              textAnchor="middle"
              className="text-xs fill-gray-600 pointer-events-none"
            >
              {position.node.node_id.substring(0, 6)}...
            </text>
          </g>
        ))}
      </svg>

      {/* Legend */}
      <div className="mt-4 flex flex-wrap gap-4 text-sm">
        <div className="flex items-center space-x-2">
          <div className="w-4 h-4 bg-green-500 rounded-full"></div>
          <span>Healthy</span>
        </div>
        <div className="flex items-center space-x-2">
          <div className="w-4 h-4 bg-yellow-500 rounded-full"></div>
          <span>Degraded</span>
        </div>
        <div className="flex items-center space-x-2">
          <div className="w-4 h-4 bg-red-500 rounded-full"></div>
          <span>Failed</span>
        </div>
        <div className="flex items-center space-x-2">
          <div className="w-4 h-4 bg-blue-500 rounded-full"></div>
          <span>Recovering</span>
        </div>
      </div>
    </div>
  );

  const renderGridView = () => (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {nodes.map(node => (
        <div
          key={node.node_id}
          className={`border rounded-lg p-4 cursor-pointer transition-all ${
            selectedNode === node.node_id 
              ? 'border-blue-500 bg-blue-50' 
              : 'border-gray-200 hover:border-gray-300'
          }`}
          onClick={() => handleNodeClick(node)}
        >
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center space-x-2">
              <span className="text-lg">{getNodeTypeIcon(node.node_type)}</span>
              <span className="font-medium text-sm">
                {node.node_id.substring(0, 8)}...
              </span>
            </div>
            <span
              className="w-3 h-3 rounded-full"
              style={{ backgroundColor: getNodeColor(node.health_status) }}
            ></span>
          </div>
          
          <div className="space-y-1 text-xs text-gray-600">
            <div><strong>Type:</strong> {node.node_type}</div>
            <div><strong>Address:</strong> {node.address}</div>
            <div><strong>Load:</strong> {(node.current_load * 100).toFixed(1)}%</div>
            <div><strong>Last Heartbeat:</strong> {new Date(node.last_heartbeat).toLocaleTimeString()}</div>
          </div>

          {node.capabilities.length > 0 && (
            <div className="mt-2">
              <div className="text-xs text-gray-500 mb-1">Capabilities:</div>
              <div className="flex flex-wrap gap-1">
                {node.capabilities.slice(0, 3).map(capability => (
                  <span
                    key={capability}
                    className="px-2 py-1 bg-gray-100 text-gray-600 rounded text-xs"
                  >
                    {capability}
                  </span>
                ))}
                {node.capabilities.length > 3 && (
                  <span className="px-2 py-1 bg-gray-100 text-gray-600 rounded text-xs">
                    +{node.capabilities.length - 3}
                  </span>
                )}
              </div>
            </div>
          )}

          {onNodeAction && (
            <div className="mt-3 flex space-x-2">
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onNodeAction(node.node_id, 'restart');
                }}
                className="px-2 py-1 bg-blue-500 text-white rounded text-xs hover:bg-blue-600"
                disabled={node.health_status === ServiceStatusEnum.RECOVERING}
              >
                Restart
              </button>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onNodeAction(node.node_id, 'details');
                }}
                className="px-2 py-1 bg-gray-500 text-white rounded text-xs hover:bg-gray-600"
              >
                Details
              </button>
            </div>
          )}
        </div>
      ))}
    </div>
  );

  return (
    <div className="bg-white shadow-md rounded-lg p-4 mb-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-800">Network Topology</h3>
        <div className="flex items-center space-x-2">
          <button
            onClick={() => setViewMode('topology')}
            className={`px-3 py-1 rounded text-sm ${
              viewMode === 'topology' 
                ? 'bg-blue-500 text-white' 
                : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
            }`}
          >
            Topology
          </button>
          <button
            onClick={() => setViewMode('grid')}
            className={`px-3 py-1 rounded text-sm ${
              viewMode === 'grid' 
                ? 'bg-blue-500 text-white' 
                : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
            }`}
          >
            Grid
          </button>
        </div>
      </div>

      {nodes.length === 0 ? (
        <div className="text-center py-12">
          <div className="text-4xl mb-4">🌐</div>
          <p className="text-gray-500 mb-2">No nodes discovered yet</p>
          <p className="text-sm text-gray-400">
            Nodes will appear here once distributed coordination is active
          </p>
        </div>
      ) : (
        <>
          {viewMode === 'topology' ? renderTopologyView() : renderGridView()}
          
          {selectedNode && (
            <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg">
              <div className="text-sm text-blue-800 font-medium mb-1">
                Selected Node: {selectedNode.substring(0, 8)}...
              </div>
              <div className="text-xs text-blue-600">
                Click on other nodes to view their details, or use the action buttons to manage nodes.
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};

export default NetworkTopology;
