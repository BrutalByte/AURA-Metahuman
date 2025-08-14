import { useState, useEffect, useCallback } from 'react';

interface ServiceHealth {
  status: 'healthy' | 'degraded' | 'unhealthy' | 'unknown';
  services: Record<string, any>;
  lastCheck: string;
  overallHealth: number;
}

interface UseServiceHealthOptions {
  refreshInterval?: number;
  autoRefresh?: boolean;
}

export const useServiceHealth = (options: UseServiceHealthOptions = {}) => {
  const { refreshInterval = 30000, autoRefresh = true } = options;
  
  const [health, setHealth] = useState<ServiceHealth | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchHealth = useCallback(async () => {
    try {
      setLoading(true);
      const response = await fetch('/api/v1/health/status');
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      
      const data = await response.json();
      setHealth(data);
      setError(null);
    } catch (err) {
      console.error('Failed to fetch service health:', err);
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchHealth();
    
    if (autoRefresh) {
      const interval = setInterval(fetchHealth, refreshInterval);
      return () => clearInterval(interval);
    }
  }, [fetchHealth, autoRefresh, refreshInterval]);

  return {
    health,
    loading,
    error,
    refresh: fetchHealth,
  };
};