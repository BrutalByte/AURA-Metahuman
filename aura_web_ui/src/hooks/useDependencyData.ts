import { useState, useCallback } from 'react';

interface GraphNode {
  id: string;
  label: string;
  type: string;
  status: string;
  criticality: number;
  color: string;
  isCritical: boolean;
  x?: number;
  y?: number;
}

interface GraphLink {
  source: string;
  target: string;
  type: string;
  strength: number;
  isCritical: boolean;
  color: string;
}

interface DependencyGraphData {
  nodes: GraphNode[];
  links: GraphLink[];
}

interface UseDependencyDataReturn {
  graphData: DependencyGraphData | null;
  loading: boolean;
  error: string | null;
  fetchGraphData: () => Promise<void>;
  refetch: () => Promise<void>;
}

export const useDependencyData = (
  healthMonitoringServiceUrl: string
): UseDependencyDataReturn => {
  const [graphData, setGraphData] = useState<DependencyGraphData | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const fetchGraphData = useCallback(async () => {
    setLoading(true);
    setError(null);
    
    try {
      const response = await fetch(`${healthMonitoringServiceUrl}/api/v1/dependencies/graph/d3`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data: DependencyGraphData = await response.json();
      setGraphData(data);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to fetch graph data';
      setError(errorMessage);
      console.error('Error fetching graph data:', err);
    } finally {
      setLoading(false);
    }
  }, [healthMonitoringServiceUrl]);

  return {
    graphData,
    loading,
    error,
    fetchGraphData,
    refetch: fetchGraphData
  };
};