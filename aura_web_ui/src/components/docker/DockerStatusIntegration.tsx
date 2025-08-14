/**
 * Docker Status Integration Component
 * 
 * Provides real-time Docker status updates for integration with AURA's main interface
 */

import React, { useState, useEffect } from 'react';

interface DockerStatus {
  dockerAvailable: boolean;
  mcpConnected: boolean;
  totalContainers: number;
  runningContainers: number;
  auraServices: number;
  healthyServices: number;
  lastUpdate: string;
}

interface ContainerAlert {
  id: string;
  name: string;
  type: 'warning' | 'error' | 'info';
  message: string;
  timestamp: string;
}

interface DockerStatusIntegrationProps {
  refreshInterval?: number;
  showAlerts?: boolean;
  compact?: boolean;
}

const DockerStatusIntegration: React.FC<DockerStatusIntegrationProps> = ({
  refreshInterval = 30000,
  showAlerts = true,
  compact = false
}) => {
  const [status, setStatus] = useState<DockerStatus | null>(null);
  const [alerts, setAlerts] = useState<ContainerAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  // Fetch Docker status
  const fetchDockerStatus = async () => {
    try {
      const [containersResponse, mcpResponse, discoveryResponse] = await Promise.all([
        fetch('/v1/docker/containers'),
        fetch('/v1/mcp/connection').catch(() => null),
        fetch('/v1/discovery/status').catch(() => null)
      ]);

      if (containersResponse.ok) {
        const containersData = await containersResponse.json();
        const mcpData = mcpResponse?.ok ? await mcpResponse.json() : null;
        const discoveryData = discoveryResponse?.ok ? await discoveryResponse.json() : null;

        const newStatus: DockerStatus = {
          dockerAvailable: discoveryData?.docker_available || false,
          mcpConnected: mcpData?.status === 'connected',
          totalContainers: containersData.total_count || 0,
          runningContainers: containersData.running_count || 0,
          auraServices: containersData.aura_services_count || 0,
          healthyServices: containersData.healthy_services_count || 0,
          lastUpdate: new Date().toISOString()
        };

        setStatus(newStatus);
        
        // Generate alerts based on status changes
        generateAlerts(newStatus, containersData.containers || []);
      } else {
        throw new Error('Failed to fetch Docker status');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  // Generate alerts based on container status
  const generateAlerts = (currentStatus: DockerStatus, containers: any[]) => {
    const newAlerts: ContainerAlert[] = [];

    // Docker availability alert
    if (!currentStatus.dockerAvailable) {
      newAlerts.push({
        id: 'docker-unavailable',
        name: 'Docker System',
        type: 'error',
        message: 'Docker is not available or not responding',
        timestamp: new Date().toISOString()
      });
    }

    // MCP connection alert
    if (!currentStatus.mcpConnected) {
      newAlerts.push({
        id: 'mcp-disconnected',
        name: 'MCP Server',
        type: 'warning',
        message: 'MCP server connection is lost',
        timestamp: new Date().toISOString()
      });
    }

    // Container health alerts
    containers.forEach(container => {
      if (container.is_aura_service) {
        if (container.status !== 'running') {
          newAlerts.push({
            id: `container-${container.id}`,
            name: container.name,
            type: 'error',
            message: `AURA service is ${container.status}`,
            timestamp: new Date().toISOString()
          });
        } else if (container.health_status === 'failed') {
          newAlerts.push({
            id: `health-${container.id}`,
            name: container.name,
            type: 'error',
            message: 'Health check failed',
            timestamp: new Date().toISOString()
          });
        } else if (container.health_consecutive_failures > 2) {
          newAlerts.push({
            id: `health-warning-${container.id}`,
            name: container.name,
            type: 'warning',
            message: `${container.health_consecutive_failures} consecutive health check failures`,
            timestamp: new Date().toISOString()
          });
        }
      }
    });

    // Update alerts (keep only recent ones)
    const recentAlerts = newAlerts.filter(alert => {
      const alertTime = new Date(alert.timestamp);
      const now = new Date();
      return (now.getTime() - alertTime.getTime()) < 300000; // 5 minutes
    });

    setAlerts(recentAlerts);
  };

  // Setup WebSocket connection for real-time updates
  useEffect(() => {
    const wsUrl = `ws://${window.location.host}/ws/docker`;
    let ws: WebSocket;

    const connectWebSocket = () => {
      try {
        ws = new WebSocket(wsUrl);
        
        ws.onopen = () => {
          setWsConnected(true);
          console.log('Docker WebSocket connected');
        };

        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            
            if (data.type === 'container_status_update') {
              // Refresh status when container status changes
              fetchDockerStatus();
            } else if (data.type === 'mcp_connection_update') {
              // Update MCP connection status
              setStatus(prev => prev ? {
                ...prev,
                mcpConnected: data.connected,
                lastUpdate: new Date().toISOString()
              } : null);
            }
          } catch (err) {
            console.error('Error parsing WebSocket message:', err);
          }
        };

        ws.onclose = () => {
          setWsConnected(false);
          console.log('Docker WebSocket disconnected');
          
          // Attempt to reconnect after 5 seconds
          setTimeout(connectWebSocket, 5000);
        };

        ws.onerror = (error) => {
          console.error('Docker WebSocket error:', error);
          setWsConnected(false);
        };
      } catch (err) {
        console.error('Failed to connect to Docker WebSocket:', err);
        setWsConnected(false);
      }
    };

    connectWebSocket();

    return () => {
      if (ws) {
        ws.close();
      }
    };
  }, []);

  // Setup periodic refresh
  useEffect(() => {
    fetchDockerStatus();
    const interval = setInterval(fetchDockerStatus, refreshInterval);
    return () => clearInterval(interval);
  }, [refreshInterval]);

  // Dismiss alert
  const dismissAlert = (alertId: string) => {
    setAlerts(prev => prev.filter(alert => alert.id !== alertId));
  };

  if (loading) {
    return (
      <div className={`docker-status-integration ${compact ? 'compact' : ''}`}>
        <div className="status-loading">Loading Docker status...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className={`docker-status-integration ${compact ? 'compact' : ''}`}>
        <div className="status-error">
          <span className="error-icon">⚠️</span>
          <span>Docker status unavailable</span>
        </div>
      </div>
    );
  }

  if (!status) {
    return null;
  }

  return (
    <div className={`docker-status-integration ${compact ? 'compact' : ''}`}>
      {/* Status Overview */}
      <div className="docker-status-overview">
        <div className="status-header">
          <h3>🐳 Docker Status</h3>
          <div className="status-indicators">
            <div className={`indicator ${status.dockerAvailable ? 'healthy' : 'error'}`}>
              Docker: {status.dockerAvailable ? '✅' : '❌'}
            </div>
            <div className={`indicator ${status.mcpConnected ? 'healthy' : 'warning'}`}>
              MCP: {status.mcpConnected ? '🔗' : '🔌'}
            </div>
            <div className={`indicator ${wsConnected ? 'healthy' : 'warning'}`}>
              Live: {wsConnected ? '📡' : '📴'}
            </div>
          </div>
        </div>

        {!compact && (
          <div className="status-metrics">
            <div className="metric">
              <span className="metric-value">{status.totalContainers}</span>
              <span className="metric-label">Total Containers</span>
            </div>
            <div className="metric">
              <span className="metric-value">{status.runningContainers}</span>
              <span className="metric-label">Running</span>
            </div>
            <div className="metric">
              <span className="metric-value">{status.auraServices}</span>
              <span className="metric-label">AURA Services</span>
            </div>
            <div className="metric">
              <span className="metric-value">{status.healthyServices}</span>
              <span className="metric-label">Healthy</span>
            </div>
          </div>
        )}

        <div className="status-footer">
          <span className="last-update">
            Last updated: {new Date(status.lastUpdate).toLocaleTimeString()}
          </span>
        </div>
      </div>

      {/* Alerts */}
      {showAlerts && alerts.length > 0 && (
        <div className="docker-alerts">
          <h4>🚨 Docker Alerts</h4>
          <div className="alerts-list">
            {alerts.map(alert => (
              <div key={alert.id} className={`alert alert-${alert.type}`}>
                <div className="alert-content">
                  <div className="alert-header">
                    <span className="alert-name">{alert.name}</span>
                    <span className="alert-time">
                      {new Date(alert.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                  <div className="alert-message">{alert.message}</div>
                </div>
                <button 
                  className="alert-dismiss"
                  onClick={() => dismissAlert(alert.id)}
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      <style jsx>{`
        .docker-status-integration {
          background: white;
          border: 1px solid #e9ecef;
          border-radius: 8px;
          padding: 16px;
          margin: 16px 0;
        }

        .docker-status-integration.compact {
          padding: 12px;
          margin: 8px 0;
        }

        .docker-status-overview {
          margin-bottom: 16px;
        }

        .status-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 12px;
        }

        .status-header h3 {
          margin: 0;
          color: #333;
          font-size: 18px;
        }

        .status-indicators {
          display: flex;
          gap: 8px;
        }

        .indicator {
          padding: 4px 8px;
          border-radius: 4px;
          font-size: 12px;
          font-weight: bold;
        }

        .indicator.healthy {
          background: #d4edda;
          color: #155724;
        }

        .indicator.warning {
          background: #fff3cd;
          color: #856404;
        }

        .indicator.error {
          background: #f8d7da;
          color: #721c24;
        }

        .status-metrics {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(100px, 1fr));
          gap: 16px;
          margin-bottom: 12px;
        }

        .metric {
          text-align: center;
          padding: 12px;
          background: #f8f9fa;
          border-radius: 6px;
        }

        .metric-value {
          display: block;
          font-size: 24px;
          font-weight: bold;
          color: #007bff;
        }

        .metric-label {
          display: block;
          font-size: 12px;
          color: #666;
          margin-top: 4px;
        }

        .status-footer {
          text-align: center;
          padding-top: 8px;
          border-top: 1px solid #eee;
        }

        .last-update {
          font-size: 12px;
          color: #666;
        }

        .status-loading, .status-error {
          text-align: center;
          padding: 20px;
          color: #666;
        }

        .status-error {
          color: #dc3545;
        }

        .error-icon {
          margin-right: 8px;
        }

        .docker-alerts {
          border-top: 1px solid #eee;
          padding-top: 16px;
        }

        .docker-alerts h4 {
          margin: 0 0 12px 0;
          color: #dc3545;
          font-size: 16px;
        }

        .alerts-list {
          display: flex;
          flex-direction: column;
          gap: 8px;
        }

        .alert {
          display: flex;
          justify-content: space-between;
          align-items: flex-start;
          padding: 12px;
          border-radius: 6px;
          border-left: 4px solid;
        }

        .alert-error {
          background: #f8d7da;
          border-left-color: #dc3545;
          color: #721c24;
        }

        .alert-warning {
          background: #fff3cd;
          border-left-color: #ffc107;
          color: #856404;
        }

        .alert-info {
          background: #d1ecf1;
          border-left-color: #17a2b8;
          color: #0c5460;
        }

        .alert-content {
          flex: 1;
        }

        .alert-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 4px;
        }

        .alert-name {
          font-weight: bold;
        }

        .alert-time {
          font-size: 12px;
          opacity: 0.8;
        }

        .alert-message {
          font-size: 14px;
        }

        .alert-dismiss {
          background: none;
          border: none;
          font-size: 16px;
          cursor: pointer;
          opacity: 0.6;
          margin-left: 12px;
        }

        .alert-dismiss:hover {
          opacity: 1;
        }

        .compact .status-header h3 {
          font-size: 16px;
        }

        .compact .indicator {
          font-size: 11px;
          padding: 3px 6px;
        }

        .compact .docker-alerts h4 {
          font-size: 14px;
        }
      `}</style>
    </div>
  );
};

export default DockerStatusIntegration;