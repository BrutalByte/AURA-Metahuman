import React, { useState, useEffect } from 'react';
import LoadingIndicator from './LoadingIndicator';

interface ServiceInfo {
  name: string;
  status: 'healthy' | 'degraded' | 'unhealthy' | 'unknown';
  lastCheck: string;
  responseTime?: number;
  errorCount?: number;
  uptime?: number;
}

interface ServiceStatusProps {
  refreshInterval?: number;
  showDetails?: boolean;
}

const ServiceStatus: React.FC<ServiceStatusProps> = ({
  refreshInterval = 30000, // 30 seconds
  showDetails = true,
}) => {
  const [services, setServices] = useState<ServiceInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null);

  const fetchServiceStatus = async () => {
    try {
      const response = await fetch('/api/v1/health/status');
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      
      const data = await response.json();
      
      // Transform the data to match our interface
      const serviceList: ServiceInfo[] = Object.entries(data.services || {}).map(
        ([name, info]: [string, any]) => ({
          name,
          status: info.status || 'unknown',
          lastCheck: info.last_check || new Date().toISOString(),
          responseTime: info.response_time,
          errorCount: info.error_count,
          uptime: info.uptime,
        })
      );
      
      setServices(serviceList);
      setError(null);
      setLastUpdate(new Date());
    } catch (err) {
      console.error('Failed to fetch service status:', err);
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchServiceStatus();
    
    const interval = setInterval(fetchServiceStatus, refreshInterval);
    return () => clearInterval(interval);
  }, [refreshInterval]);

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'healthy':
        return '#4CAF50';
      case 'degraded':
        return '#FF9800';
      case 'unhealthy':
        return '#F44336';
      default:
        return '#9E9E9E';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'healthy':
        return '✓';
      case 'degraded':
        return '⚠';
      case 'unhealthy':
        return '✗';
      default:
        return '?';
    }
  };

  const formatUptime = (seconds?: number) => {
    if (!seconds) return 'Unknown';
    
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    
    if (days > 0) {
      return `${days}d ${hours}h ${minutes}m`;
    } else if (hours > 0) {
      return `${hours}h ${minutes}m`;
    } else {
      return `${minutes}m`;
    }
  };

  const formatResponseTime = (ms?: number) => {
    if (!ms) return 'N/A';
    return ms < 1000 ? `${Math.round(ms)}ms` : `${(ms / 1000).toFixed(2)}s`;
  };

  if (loading && services.length === 0) {
    return (
      <div className="service-status">
        <LoadingIndicator message="Loading service status..." />
      </div>
    );
  }

  return (
    <div className="service-status">
      <div className="service-status-header">
        <h3>Service Status</h3>
        <div className="status-controls">
          <button 
            onClick={fetchServiceStatus} 
            className="btn btn-small"
            disabled={loading}
          >
            {loading ? 'Refreshing...' : 'Refresh'}
          </button>
          {lastUpdate && (
            <span className="last-update">
              Last updated: {lastUpdate.toLocaleTimeString()}
            </span>
          )}
        </div>
      </div>

      {error && (
        <div className="error-message">
          <span className="error-icon">⚠</span>
          Failed to load service status: {error}
        </div>
      )}

      <div className="services-grid">
        {services.map((service) => (
          <div key={service.name} className="service-card">
            <div className="service-header">
              <div className="service-name">{service.name}</div>
              <div 
                className="service-status-indicator"
                style={{ color: getStatusColor(service.status) }}
              >
                {getStatusIcon(service.status)} {service.status}
              </div>
            </div>

            {showDetails && (
              <div className="service-details">
                <div className="detail-row">
                  <span className="detail-label">Response Time:</span>
                  <span className="detail-value">
                    {formatResponseTime(service.responseTime)}
                  </span>
                </div>
                
                <div className="detail-row">
                  <span className="detail-label">Uptime:</span>
                  <span className="detail-value">
                    {formatUptime(service.uptime)}
                  </span>
                </div>
                
                {service.errorCount !== undefined && (
                  <div className="detail-row">
                    <span className="detail-label">Errors:</span>
                    <span className="detail-value">
                      {service.errorCount}
                    </span>
                  </div>
                )}
                
                <div className="detail-row">
                  <span className="detail-label">Last Check:</span>
                  <span className="detail-value">
                    {new Date(service.lastCheck).toLocaleTimeString()}
                  </span>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>

      {services.length === 0 && !loading && (
        <div className="no-services">
          No services found. Make sure AURA services are running.
        </div>
      )}
    </div>
  );
};

export default ServiceStatus;