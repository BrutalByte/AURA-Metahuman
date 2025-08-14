import { useState, useEffect, useCallback, useMemo } from 'react';
import { ServiceInfo, ServiceStats, ServiceApiResponse } from '../types';
import { useServiceHealth } from '../../../hooks/useServiceHealth';

interface UseServiceManagerOptions {
  refreshInterval?: number;
}

export const useServiceManager = ({ refreshInterval = 10000 }: UseServiceManagerOptions = {}) => {
  const [services, setServices] = useState<ServiceInfo[]>([]);
  const [selectedService, setSelectedService] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [logs, setLogs] = useState<Record<string, string[]>>({});
  const [showLogs, setShowLogs] = useState<string | null>(null);

  const { health } = useServiceHealth({ refreshInterval, autoRefresh: true });

  const transformServiceData = useCallback((data: ServiceApiResponse): ServiceInfo[] => {
    return Object.entries(data.services || {}).map(([name, info]) => ({
      name,
      status: (info.status as ServiceInfo['status']) || 'unknown',
      lastCheck: info.last_check || new Date().toISOString(),
      responseTime: info.response_time,
      errorCount: info.error_count || 0,
      uptime: info.uptime,
      memoryUsage: info.memory_usage,
      cpuUsage: info.cpu_usage,
      restartCount: info.restart_count || 0,
      version: info.version,
      port: info.port,
    }));
  }, []);

  const fetchServices = useCallback(async () => {
    try {
      setLoading(true);
      const response = await fetch('/api/v1/services/status');
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      
      const data: ServiceApiResponse = await response.json();
      const serviceList = transformServiceData(data);
      
      setServices(serviceList);
      setError(null);
    } catch (err) {
      console.error('Failed to fetch services:', err);
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  }, [transformServiceData]);

  const executeServiceAction = useCallback(async (serviceName: string, action: string) => {
    const actionKey = `${serviceName}-${action}`;
    setActionLoading(actionKey);
    
    try {
      const response = await fetch(`/api/v1/services/${serviceName}/${action}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (!response.ok) {
        throw new Error(`Failed to ${action} ${serviceName}`);
      }

      const result = await response.json();
      
      // Refresh services after action with debounced delay
      setTimeout(fetchServices, 2000);
      
      return result;
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Action failed';
      setError(errorMessage);
      throw err;
    } finally {
      setActionLoading(null);
    }
  }, [fetchServices]);

  const fetchServiceLogs = useCallback(async (serviceName: string) => {
    try {
      const response = await fetch(`/api/v1/services/${serviceName}/logs?lines=100`);
      
      if (!response.ok) {
        throw new Error(`Failed to fetch logs for ${serviceName}`);
      }
      
      const data = await response.json();
      setLogs(prev => ({
        ...prev,
        [serviceName]: data.logs || []
      }));
    } catch (err) {
      console.error('Failed to fetch logs:', err);
      const errorMessage = err instanceof Error ? err.message : 'Failed to fetch logs';
      setError(errorMessage);
    }
  }, []);

  // Memoized service statistics
  const serviceStats = useMemo((): ServiceStats => {
    return services.reduce((stats, service) => {
      stats[service.status as keyof ServiceStats]++;
      return stats;
    }, {
      healthy: 0,
      degraded: 0,
      unhealthy: 0,
      stopped: 0,
    });
  }, [services]);

  // Effect for fetching services when health changes
  useEffect(() => {
    fetchServices();
  }, [health, fetchServices]);

  return {
    services,
    selectedService,
    setSelectedService,
    loading,
    error,
    setError,
    actionLoading,
    logs,
    showLogs,
    setShowLogs,
    serviceStats,
    fetchServices,
    executeServiceAction,
    fetchServiceLogs,
  };
};