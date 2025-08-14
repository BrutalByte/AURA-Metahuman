import React, { useState, useEffect } from 'react';
import LoadingIndicator from './LoadingIndicator';
import ErrorMessage from './ErrorMessage';
import { useServiceHealth } from '../hooks/useServiceHealth';

interface ServiceInfo {
  name: string;
  status: 'healthy' | 'degraded' | 'unhealthy' | 'unknown' | 'stopped';
  lastCheck: string;
  responseTime?: number;
  errorCount?: number;
  uptime?: number;
  memoryUsage?: number;
  cpuUsage?: number;
  restartCount?: number;
  version?: string;
  port?: number;
  logs?: string[];
}

interface ServiceAction {
  id: string;
  name: string;
  icon: string;
  description: string;
  dangerous?: boolean;
}

interface ServiceManagerProps {
  refreshInterval?: number;
}

const ServiceManager: React.FC<ServiceManagerProps> = ({
  refreshInterval = 10000, // 10 seconds
}) => {
  const [services, setServices] = useState<ServiceInfo[]>([]);
  const [selectedService, setSelectedService] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [logs, setLogs] = useState<Record<string, string[]>>({});
  const [showLogs, setShowLogs] = useState<string | null>(null);

  const { health } = useServiceHealth({ refreshInterval, autoRefresh: true });

  useEffect(() => {
    fetchServices();
  }, [health]);

  const fetchServices = async () => {
    try {
      setLoading(true);
      const response = await fetch('/api/v1/services/status');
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
          errorCount: info.error_count || 0,
          uptime: info.uptime,
          memoryUsage: info.memory_usage,
          cpuUsage: info.cpu_usage,
          restartCount: info.restart_count || 0,
          version: info.version,
          port: info.port,
        })
      );
      
      setServices(serviceList);
      setError(null);
    } catch (err) {
      console.error('Failed to fetch services:', err);
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  const executeServiceAction = async (serviceName: string, action: string) => {
    setActionLoading(`${serviceName}-${action}`);
    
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
      
      // Refresh services after action
      setTimeout(fetchServices, 2000);
      
      return result;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed');
      throw err;
    } finally {
      setActionLoading(null);
    }
  };

  const fetchServiceLogs = async (serviceName: string) => {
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
      setError(err instanceof Error ? err.message : 'Failed to fetch logs');
    }
  };

  const getServiceActions = (service: ServiceInfo): ServiceAction[] => {
    const actions: ServiceAction[] = [];

    if (service.status === 'stopped' || service.status === 'unhealthy') {
      actions.push({
        id: 'start',
        name: 'Start',
        icon: '▶️',
        description: 'Start the service'
      });
    }

    if (service.status === 'healthy' || service.status === 'degraded') {
      actions.push({
        id: 'stop',
        name: 'Stop',
        icon: '⏹️',
        description: 'Stop the service',
        dangerous: true
      });
      
      actions.push({
        id: 'restart',
        name: 'Restart',
        icon: '🔄',
        description: 'Restart the service'
      });
    }

    actions.push({
      id: 'logs',
      name: 'View Logs',
      icon: '📋',
      description: 'View service logs'
    });

    return actions;
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'healthy':
        return '#4CAF50';
      case 'degraded':
        return '#FF9800';
      case 'unhealthy':
        return '#F44336';
      case 'stopped':
        return '#9E9E9E';
      default:
        return '#9E9E9E';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'healthy':
        return '✅';
      case 'degraded':
        return '⚠️';
      case 'unhealthy':
        return '❌';
      case 'stopped':
        return '⏹️';
      default:
        return '❓';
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

  const formatMemoryUsage = (bytes?: number) => {
    if (!bytes) return 'N/A';
    
    const mb = bytes / (1024 * 1024);
    if (mb < 1024) {
      return `${Math.round(mb)}MB`;
    } else {
      return `${(mb / 1024).toFixed(1)}GB`;
    }
  };

  if (loading && services.length === 0) {
    return (
      <div className="service-manager">
        <LoadingIndicator message="Loading service information..." />
      </div>
    );
  }

  return (
    <div className="service-manager">
      <div className="service-manager-header">
        <h2>Service Management</h2>
        <div className="header-actions">
          <button 
            onClick={fetchServices} 
            className="btn btn-secondary"
            disabled={loading}
          >
            {loading ? 'Refreshing...' : 'Refresh'}
          </button>
        </div>
      </div>

      {error && (
        <ErrorMessage
          message={error}
          severity="error"
          onDismiss={() => setError(null)}
        />
      )}

      <div className="services-overview">
        <div className="overview-stats">
          <div className="stat-card">
            <div className="stat-value">
              {services.filter(s => s.status === 'healthy').length}
            </div>
            <div className="stat-label">Healthy</div>
          </div>
          
          <div className="stat-card">
            <div className="stat-value">
              {services.filter(s => s.status === 'degraded').length}
            </div>
            <div className="stat-label">Degraded</div>
          </div>
          
          <div className="stat-card">
            <div className="stat-value">
              {services.filter(s => s.status === 'unhealthy').length}
            </div>
            <div className="stat-label">Unhealthy</div>
          </div>
          
          <div className="stat-card">
            <div className="stat-value">
              {services.filter(s => s.status === 'stopped').length}
            </div>
            <div className="stat-label">Stopped</div>
          </div>
        </div>
      </div>

      <div className="services-grid">
        {services.map((service) => (
          <div 
            key={service.name} 
            className={`service-card ${selectedService === service.name ? 'selected' : ''}`}
            onClick={() => setSelectedService(
              selectedService === service.name ? null : service.name
            )}
          >
            <div className="service-card-header">
              <div className="service-info">
                <div className="service-name">{service.name}</div>
                <div 
                  className="service-status"
                  style={{ color: getStatusColor(service.status) }}
                >
                  {getStatusIcon(service.status)} {service.status}
                </div>
              </div>
              
              {service.version && (
                <div className="service-version">v{service.version}</div>
              )}
            </div>

            <div className="service-metrics">
              <div className="metric">
                <span className="metric-label">Uptime:</span>
                <span className="metric-value">{formatUptime(service.uptime)}</span>
              </div>
              
              <div className="metric">
                <span className="metric-label">Response Time:</span>
                <span className="metric-value">
                  {service.responseTime ? `${Math.round(service.responseTime)}ms` : 'N/A'}
                </span>
              </div>
              
              {service.memoryUsage && (
                <div className="metric">
                  <span className="metric-label">Memory:</span>
                  <span className="metric-value">{formatMemoryUsage(service.memoryUsage)}</span>
                </div>
              )}
              
              {service.cpuUsage !== undefined && (
                <div className="metric">
                  <span className="metric-label">CPU:</span>
                  <span className="metric-value">{service.cpuUsage.toFixed(1)}%</span>
                </div>
              )}
              
              <div className="metric">
                <span className="metric-label">Errors:</span>
                <span className="metric-value">{service.errorCount}</span>
              </div>
              
              <div className="metric">
                <span className="metric-label">Restarts:</span>
                <span className="metric-value">{service.restartCount}</span>
              </div>
            </div>

            {selectedService === service.name && (
              <div className="service-actions">
                <div className="actions-grid">
                  {getServiceActions(service).map((action) => (
                    <button
                      key={action.id}
                      className={`action-btn ${action.dangerous ? 'dangerous' : ''}`}
                      onClick={async (e) => {
                        e.stopPropagation();
                        
                        if (action.id === 'logs') {
                          await fetchServiceLogs(service.name);
                          setShowLogs(service.name);
                        } else {
                          try {
                            await executeServiceAction(service.name, action.id);
                          } catch (err) {
                            // Error is already handled in executeServiceAction
                          }
                        }
                      }}
                      disabled={actionLoading === `${service.name}-${action.id}`}
                      title={action.description}
                    >
                      {actionLoading === `${service.name}-${action.id}` ? (
                        <span className="loading-spinner-small"></span>
                      ) : (
                        <>
                          <span className="action-icon">{action.icon}</span>
                          <span className="action-name">{action.name}</span>
                        </>
                      )}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        ))}
      </div>

      {services.length === 0 && !loading && (
        <div className="no-services">
          <div className="no-services-content">
            <h3>No Services Found</h3>
            <p>No AURA services are currently running or accessible.</p>
            <button className="btn btn-primary" onClick={fetchServices}>
              Retry
            </button>
          </div>
        </div>
      )}

      {/* Logs Modal */}
      {showLogs && (
        <div className="logs-modal-overlay" onClick={() => setShowLogs(null)}>
          <div className="logs-modal" onClick={(e) => e.stopPropagation()}>
            <div className="logs-modal-header">
              <h3>Logs: {showLogs}</h3>
              <button 
                className="close-btn"
                onClick={() => setShowLogs(null)}
              >
                ×
              </button>
            </div>
            
            <div className="logs-content">
              {logs[showLogs] ? (
                <div className="logs-container">
                  {logs[showLogs].map((line, index) => (
                    <div key={index} className="log-line">
                      {line}
                    </div>
                  ))}
                </div>
              ) : (
                <LoadingIndicator message="Loading logs..." />
              )}
            </div>
            
            <div className="logs-modal-actions">
              <button 
                className="btn btn-secondary"
                onClick={() => fetchServiceLogs(showLogs)}
              >
                Refresh Logs
              </button>
              <button 
                className="btn btn-primary"
                onClick={() => setShowLogs(null)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ServiceManager;