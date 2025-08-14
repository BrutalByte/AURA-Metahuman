
import { useState, useEffect } from 'react';
import { AuraNode } from '../../core_modules/distributed_coordinator'; // Adjust path as needed

const HEALTH_MONITOR_WEBSOCKET_URL = 'ws://localhost:8000/ws/health'; // Placeholder URL

export const useHealthMonitor = () => {
  const [nodes, setNodes] = useState<AuraNode[]>([]);
  const [isConnected, setIsConnected] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const ws = new WebSocket(HEALTH_MONITOR_WEBSOCKET_URL);

    ws.onopen = () => {
      console.log('WebSocket connected to health monitor.');
      setIsConnected(true);
      setError(null);
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        // Assuming the data is an array of AuraNode objects (or can be parsed into them)
        // Need to ensure AuraNode.from_dict is available or adapt parsing
        const receivedNodes: AuraNode[] = data.nodes.map((nodeData: any) => {
            // Basic parsing, ideally use AuraNode.from_dict if it were a JS/TS class
            return {
                node_id: nodeData.node_id,
                node_type: nodeData.node_type,
                address: nodeData.address,
                capabilities: nodeData.capabilities,
                resource_capacity: nodeData.resource_capacity,
                current_load: nodeData.current_load,
                health_status: nodeData.health_status,
                last_heartbeat: nodeData.last_heartbeat,
                services: nodeData.services,
            } as AuraNode;
        });
        setNodes(receivedNodes);
      } catch (e) {
        console.error('Failed to parse WebSocket message:', e);
        setError('Failed to parse health data.');
      }
    };

    ws.onclose = () => {
      console.log('WebSocket disconnected from health monitor.');
      setIsConnected(false);
      // Implement re-connection logic if needed
    };

    ws.onerror = (err) => {
      console.error('WebSocket error:', err);
      setError('WebSocket connection error.');
    };

    return () => {
      ws.close();
    };
  }, []);

  return { nodes, isConnected, error };
};
