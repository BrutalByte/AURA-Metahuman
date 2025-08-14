/**
 * Demo component for DependencyGraphVisualization
 * Shows how to use the enhanced dependency graph visualization component
 */

import React, { useState, useEffect } from 'react';
import DependencyGraphVisualization from './DependencyGraphVisualization';

// Mock data generator for demonstration
const generateMockData = () => {
  const services = [
    { id: 'web-server', label: 'Web Server', type: 'web', criticality: 0.9 },
    { id: 'api-gateway', label: 'API Gateway', type: 'gateway', criticality: 0.8 },
    { id: 'auth-service', label: 'Auth Service', type: 'auth', criticality: 0.7 },
    { id: 'user-db', label: 'User Database', type: 'database', criticality: 0.9 },
    { id: 'cache-redis', label: 'Redis Cache', type: 'cache', criticality: 0.6 },
    { id: 'message-queue', label: 'Message Queue', type: 'queue', criticality: 0.7 },
    { id: 'notification-service', label: 'Notification Service', type: 'service', criticality: 0.5 },
    { id: 'analytics-db', label: 'Analytics DB', type: 'database', criticality: 0.4 },
    { id: 'file-storage', label: 'File Storage', type: 'storage', criticality: 0.6 },
    { id: 'monitoring', label: 'Monitoring', type: 'monitoring', criticality: 0.3 }
  ];

  const statuses = ['healthy', 'degraded', 'failed', 'recovering'];
  const statusColors = {
    healthy: '#66FF66',
    degraded: '#FFCC66',
    failed: '#FF6666',
    recovering: '#66CCFF'
  };

  const nodes = services.map(service => ({
    ...service,
    status: statuses[Math.floor(Math.random() * statuses.length)],
    color: statusColors[statuses[Math.floor(Math.random() * statuses.length)] as keyof typeof statusColors],
    size: 15 + service.criticality * 15,
    isCritical: service.criticality > 0.8,
    borderWidth: service.criticality > 0.8 ? 3 : 2,
    borderColor: service.criticality > 0.8 ? '#FF0000' : '#fff',
    metadata: {
      uptime: Math.random() * 100,
      responseTime: Math.random() * 1000,
      errorRate: Math.random() * 0.1
    }
  }));

  const dependencyTypes = ['hard', 'soft', 'optional'];
  const typeColors = {
    hard: '#FF0000',
    soft: '#0000FF',
    optional: '#999999'
  };

  const links = [
    { source: 'web-server', target: 'api-gateway', type: 'hard' },
    { source: 'api-gateway', target: 'auth-service', type: 'hard' },
    { source: 'api-gateway', target: 'user-db', type: 'hard' },
    { source: 'auth-service', target: 'user-db', type: 'hard' },
    { source: 'api-gateway', target: 'cache-redis', type: 'soft' },
    { source: 'api-gateway', target: 'message-queue', type: 'soft' },
    { source: 'message-queue', target: 'notification-service', type: 'soft' },
    { source: 'api-gateway', target: 'analytics-db', type: 'optional' },
    { source: 'web-server', target: 'file-storage', type: 'soft' },
    { source: 'notification-service', target: 'file-storage', type: 'optional' },
    { source: 'monitoring', target: 'web-server', type: 'optional' },
    { source: 'monitoring', target: 'api-gateway', type: 'optional' },
    { source: 'monitoring', target: 'user-db', type: 'optional' }
  ].map(link => ({
    ...link,
    criticality: Math.random(),
    color: typeColors[link.type as keyof typeof typeColors],
    strokeWidth: link.type === 'hard' ? 3 : link.type === 'soft' ? 2 : 1,
    style: link.type === 'hard' ? 'solid' : link.type === 'soft' ? 'dashed' : 'dotted',
    opacity: link.type === 'hard' ? 1 : link.type === 'soft' ? 0.8 : 0.6,
    isCriticalPath: link.type === 'hard' && Math.random() > 0.5,
    metadata: {
      latency: Math.random() * 100,
      throughput: Math.random() * 1000,
      errorRate: Math.random() * 0.05
    }
  }));

  return { nodes, links };
};

const DependencyGraphDemo: React.FC = () => {
  const [data, setData] = useState(generateMockData());
  const [selectedNode, setSelectedNode] = useState<any>(null);
  const [selectedLink, setSelectedLink] = useState<any>(null);

  // Simulate real-time updates
  useEffect(() => {
    const interval = setInterval(() => {
      setData(generateMockData());
    }, 10000); // Update every 10 seconds

    return () => clearInterval(interval);
  }, []);

  const handleNodeClick = (node: any) => {
    setSelectedNode(node);
    setSelectedLink(null);
    console.log('Node clicked:', node);
  };

  const handleLinkClick = (link: any) => {
    setSelectedLink(link);
    setSelectedNode(null);
    console.log('Link clicked:', link);
  };

  return (
    <div style={{ padding: '20px' }}>
      <h2>Dependency Graph Visualization Demo</h2>
      <p>
        This demo shows an interactive dependency graph with filtering, zooming, and detailed information.
        The graph updates every 10 seconds to simulate real-time data.
      </p>

      <div style={{ marginBottom: '20px' }}>
        <button 
          onClick={() => setData(generateMockData())}
          style={{
            padding: '8px 16px',
            marginRight: '10px',
            border: '1px solid #ddd',
            borderRadius: '4px',
            background: 'white',
            cursor: 'pointer'
          }}
        >
          Refresh Data
        </button>
        <button 
          onClick={() => {
            setSelectedNode(null);
            setSelectedLink(null);
          }}
          style={{
            padding: '8px 16px',
            border: '1px solid #ddd',
            borderRadius: '4px',
            background: 'white',
            cursor: 'pointer'
          }}
        >
          Clear Selection
        </button>
      </div>

      <div style={{ 
        border: '1px solid #ddd', 
        borderRadius: '8px', 
        padding: '10px',
        background: '#f9f9f9'
      }}>
        <DependencyGraphVisualization
          data={data}
          width={1000}
          height={700}
          onNodeClick={handleNodeClick}
          onLinkClick={handleLinkClick}
          highlightCriticalPaths={true}
          showFilters={true}
          enableZoom={true}
          enableDrag={true}
        />
      </div>

      {/* Selection Details */}
      {(selectedNode || selectedLink) && (
        <div style={{
          marginTop: '20px',
          padding: '15px',
          border: '1px solid #ddd',
          borderRadius: '4px',
          background: 'white'
        }}>
          <h3>Selection Details</h3>
          {selectedNode && (
            <div>
              <h4>Selected Node: {selectedNode.label}</h4>
              <p><strong>ID:</strong> {selectedNode.id}</p>
              <p><strong>Type:</strong> {selectedNode.type}</p>
              <p><strong>Status:</strong> {selectedNode.status}</p>
              <p><strong>Criticality:</strong> {(selectedNode.criticality * 100).toFixed(1)}%</p>
              <p><strong>Uptime:</strong> {selectedNode.metadata.uptime.toFixed(1)}%</p>
              <p><strong>Response Time:</strong> {selectedNode.metadata.responseTime.toFixed(0)}ms</p>
              <p><strong>Error Rate:</strong> {(selectedNode.metadata.errorRate * 100).toFixed(2)}%</p>
            </div>
          )}
          {selectedLink && (
            <div>
              <h4>Selected Dependency: {selectedLink.source} → {selectedLink.target}</h4>
              <p><strong>Type:</strong> {selectedLink.type}</p>
              <p><strong>Criticality:</strong> {(selectedLink.criticality * 100).toFixed(1)}%</p>
              <p><strong>Latency:</strong> {selectedLink.metadata.latency.toFixed(0)}ms</p>
              <p><strong>Throughput:</strong> {selectedLink.metadata.throughput.toFixed(0)} req/s</p>
              <p><strong>Error Rate:</strong> {(selectedLink.metadata.errorRate * 100).toFixed(2)}%</p>
            </div>
          )}
        </div>
      )}

      {/* Usage Instructions */}
      <div style={{
        marginTop: '20px',
        padding: '15px',
        border: '1px solid #e0e0e0',
        borderRadius: '4px',
        background: '#f5f5f5'
      }}>
        <h3>Usage Instructions</h3>
        <ul>
          <li><strong>Zoom:</strong> Use mouse wheel to zoom in/out, or use the "Reset Zoom" button</li>
          <li><strong>Pan:</strong> Click and drag on empty space to pan around the graph</li>
          <li><strong>Drag Nodes:</strong> Click and drag nodes to reposition them</li>
          <li><strong>Select:</strong> Click on nodes or links to see detailed information</li>
          <li><strong>Filter:</strong> Use the filter controls to show/hide different types of services and dependencies</li>
          <li><strong>Legend:</strong> Refer to the legend for color coding and symbols</li>
        </ul>
      </div>
    </div>
  );
};

export default DependencyGraphDemo;