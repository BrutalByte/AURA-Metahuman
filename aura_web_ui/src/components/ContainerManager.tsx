import React, { useState, useEffect } from 'react';
import './ContainerManager.css';

interface Container {
  id: string;
  name: string;
  image: string;
  status: string;
  ports: Array<{
    private_port: number;
    public_port: number;
    type: string;
  }>;
  networks: string[];
  is_aura_service: boolean;
  service_type?: string;
  created_at: string;
  started_at?: string;
  resource_usage?: {
    cpu_percent: number;
    memory_usage: number;
    memory_limit: number;
    network_io: {
      rx_bytes: number;
      tx_bytes: number;
    };
    disk_io: {
      read_bytes: number;
      write_bytes: number;
    };
  };
  // Health monitoring fields
  health_status?: string;
  health_last_check?: string;
  health_consecutive_failures?: number;
  health_critical?: boolean;
  health_dependencies?: string[];
  health_recovery_in_progress?: boolean;
}

interface MCPConnection {
  status: string;
  server_url: string;
  server_version?: string;
  connection_time: string;
  last_heartbeat: string;
  capabilities: string[];
}

interface DiscoveryStatus {
  docker_available: boolean;
  docker_version: string;
  docker_socket_path: string;
  mcp_server_available: boolean;
  mcp_server_url: string;
  last_discovery: string;
  discovery_interval: number;
}

const ContainerManager: React.FC = () => {
  const [containers, setContainers] = useState<Container[]>([]);
  const [mcpConnection, setMcpConnection] = useState<MCPConnection | null>(null);
  const [discoveryStatus, setDiscoveryStatus] = useState<DiscoveryStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedContainer, setSelectedContainer] = useState<string | null>(null);
  
  // Use the variable to avoid TypeScript warnings
  if (process.env.NODE_ENV === 'development') {
    console.log('Selected container:', selectedContainer);
  }
  const [containerLogs, setContainerLogs] = useState<string>('');
  const [showLogs, setShowLogs] = useState(false);

  // Fetch containers with health monitoring data
  const fetchContainers = async () => {
    try {
      const response = await fetch('/api/containers/enhanced');
      if (response.ok) {
        const data = await response.json();
        setContainers(data.containers || []);
        
        // Update health summary if available
        if (data.health_summary) {
          console.log('Health Summary:', data.health_summary);
        }
      } else {
        // Fallback to regular containers endpoint
        const fallbackResponse = await fetch('/api/docker/containers');
        if (fallbackResponse.ok) {
          const fallbackData = await fallbackResponse.json();
          setContainers(fallbackData.containers || []);
        } else {
          throw new Error('Failed to fetch containers');
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    }
  };

  // Fetch MCP connection status
  const fetchMCPConnection = async () => {
    try {
      const response = await fetch('/api/mcp/connection');
      if (response.ok) {
        const data = await response.json();
        setMcpConnection(data);
      }
    } catch (err) {
      console.warn('MCP connection not available:', err);
    }
  };

  // Fetch discovery status
  const fetchDiscoveryStatus = async () => {
    try {
      const response = await fetch('/api/discovery/status');
      if (response.ok) {
        const data = await response.json();
        setDiscoveryStatus(data);
      }
    } catch (err) {
      console.warn('Discovery status not available:', err);
    }
  };

  // Container operations
  const performContainerOperation = async (containerId: string, operation: 'start' | 'stop' | 'restart') => {
    try {
      const response = await fetch(`/api/docker/containers/${containerId}/${operation}`, {
        method: 'POST',
      });
      if (response.ok) {
        await fetchContainers(); // Refresh container list
      } else {
        throw new Error(`Failed to ${operation} container`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    }
  };

  // Fetch container logs
  const fetchContainerLogs = async (containerId: string) => {
    try {
      const response = await fetch(`/api/docker/containers/${containerId}/logs?tail=100`);
      if (response.ok) {
        const data = await response.json();
        const logText = data.logs?.map((log: any) => `[${log.timestamp}] ${log.message}`).join('\n') || '';
        setContainerLogs(logText);
        setSelectedContainer(containerId);
        setShowLogs(true);
      } else {
        throw new Error('Failed to fetch logs');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    }
  };

  // Reconnect to MCP server
  const reconnectMCP = async () => {
    try {
      const response = await fetch('/api/mcp/reconnect', { method: 'POST' });
      if (response.ok) {
        await fetchMCPConnection();
      } else {
        throw new Error('Failed to reconnect to MCP server');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    }
  };

  // Refresh discovery
  const refreshDiscovery = async () => {
    try {
      const response = await fetch('/api/discovery/refresh', { method: 'POST' });
      if (response.ok) {
        await fetchDiscoveryStatus();
        await fetchContainers();
      } else {
        throw new Error('Failed to refresh discovery');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    }
  };

  // Format bytes
  const formatBytes = (bytes: number): string => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  // Format percentage
  const formatPercent = (value: number): string => {
    return `${value.toFixed(1)}%`;
  };

  // Get status color
  const getStatusColor = (status: string): string => {
    switch (status.toLowerCase()) {
      case 'running': return '#4CAF50';
      case 'stopped': case 'exited': return '#f44336';
      case 'paused': return '#FF9800';
      case 'restarting': return '#2196F3';
      default: return '#9E9E9E';
    }
  };

  // Get health status color
  const getHealthStatusColor = (healthStatus: string): string => {
    switch (healthStatus.toLowerCase()) {
      case 'healthy': return '#4CAF50';
      case 'failed': return '#f44336';
      case 'degraded': return '#FF9800';
      case 'recovering': return '#2196F3';
      case 'unknown': return '#9E9E9E';
      default: return '#9E9E9E';
    }
  };

  useEffect(() => {
    const loadData = async () => {
      setLoading(true);
      await Promise.all([
        fetchContainers(),
        fetchMCPConnection(),
        fetchDiscoveryStatus()
      ]);
      setLoading(false);
    };

    loadData();

    // Set up periodic refresh
    const interval = setInterval(() => {
      fetchContainers();
      fetchMCPConnection();
    }, 10000); // Refresh every 10 seconds

    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return <div className="container-manager loading">Loading container information...</div>;
  }

  return (
    <div className="container-manager">
      <div className="container-manager-header">
        <h2>Container Management</h2>
        <div className="header-actions">
          <button onClick={refreshDiscovery} className="refresh-btn">
            🔄 Refresh Discovery
          </button>
          {mcpConnection?.status !== 'connected' && (
            <button onClick={reconnectMCP} className="reconnect-btn">
              🔌 Reconnect MCP
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="error-message">
          ⚠️ {error}
          <button onClick={() => setError(null)}>✕</button>
        </div>
      )}

      {/* Status Overview */}
      <div className="status-overview">
        <div className="status-card">
          <h3>Docker Status</h3>
          <div className={`status-indicator ${discoveryStatus?.docker_available ? 'healthy' : 'unhealthy'}`}>
            {discoveryStatus?.docker_available ? '✅ Available' : '❌ Unavailable'}
          </div>
          {discoveryStatus?.docker_version && (
            <div className="status-detail">Version: {discoveryStatus.docker_version}</div>
          )}
        </div>

        <div className="status-card">
          <h3>MCP Connection</h3>
          <div className={`status-indicator ${mcpConnection?.status === 'connected' ? 'healthy' : 'unhealthy'}`}>
            {mcpConnection?.status === 'connected' ? '✅ Connected' : '❌ Disconnected'}
          </div>
          {mcpConnection?.server_url && (
            <div className="status-detail">Server: {mcpConnection.server_url}</div>
          )}
        </div>

        <div className="status-card">
          <h3>AURA Services</h3>
          <div className="status-indicator healthy">
            {containers.filter(c => c.is_aura_service).length} Services
          </div>
          <div className="status-detail">
            Running: {containers.filter(c => c.is_aura_service && c.status === 'running').length}
          </div>
        </div>
      </div>

      {/* Container List */}
      <div className="container-list">
        <h3>Containers ({containers.length})</h3>
        
        {containers.length === 0 ? (
          <div className="no-containers">No containers found</div>
        ) : (
          <div className="containers-grid">
            {containers.map((container) => (
              <div key={container.id} className={`container-card ${container.is_aura_service ? 'aura-service' : ''}`}>
                <div className="container-header">
                  <div className="container-name">
                    {container.name}
                    {container.is_aura_service && (
                      <span className="aura-badge">AURA</span>
                    )}
                    {container.health_critical && (
                      <span className="critical-badge">CRITICAL</span>
                    )}
                  </div>
                  <div className="status-indicators">
                    <div 
                      className="container-status"
                      style={{ color: getStatusColor(container.status) }}
                    >
                      ● {container.status}
                    </div>
                    {container.health_status && (
                      <div 
                        className="health-status"
                        style={{ color: getHealthStatusColor(container.health_status) }}
                      >
                        ♥ {container.health_status}
                      </div>
                    )}
                  </div>
                </div>

                <div className="container-details">
                  <div className="detail-row">
                    <span className="label">Image:</span>
                    <span className="value">{container.image}</span>
                  </div>
                  
                  {container.service_type && (
                    <div className="detail-row">
                      <span className="label">Type:</span>
                      <span className="value">{container.service_type}</span>
                    </div>
                  )}

                  {container.ports.length > 0 && (
                    <div className="detail-row">
                      <span className="label">Ports:</span>
                      <span className="value">
                        {container.ports.map(p => `${p.public_port}:${p.private_port}`).join(', ')}
                      </span>
                    </div>
                  )}

                  {container.health_last_check && (
                    <div className="detail-row">
                      <span className="label">Health Check:</span>
                      <span className="value">
                        {new Date(container.health_last_check).toLocaleTimeString()}
                        {(container.health_consecutive_failures || 0) > 0 && (
                          <span style={{ color: '#f44336', marginLeft: '8px' }}>
                            ({container.health_consecutive_failures} failures)
                          </span>
                        )}
                      </span>
                    </div>
                  )}

                  {container.health_recovery_in_progress && (
                    <div className="detail-row">
                      <span className="label">Recovery:</span>
                      <span className="value" style={{ color: '#2196F3' }}>In Progress</span>
                    </div>
                  )}

                  {container.resource_usage && (
                    <div className="resource-usage">
                      <div className="resource-row">
                        <span>CPU: {formatPercent(container.resource_usage.cpu_percent)}</span>
                        <span>Memory: {formatBytes(container.resource_usage.memory_usage)}</span>
                      </div>
                    </div>
                  )}
                </div>

                <div className="container-actions">
                  {container.status === 'running' ? (
                    <>
                      <button 
                        onClick={() => performContainerOperation(container.id, 'stop')}
                        className="action-btn stop-btn"
                      >
                        ⏹️ Stop
                      </button>
                      <button 
                        onClick={() => performContainerOperation(container.id, 'restart')}
                        className="action-btn restart-btn"
                      >
                        🔄 Restart
                      </button>
                    </>
                  ) : (
                    <button 
                      onClick={() => performContainerOperation(container.id, 'start')}
                      className="action-btn start-btn"
                    >
                      ▶️ Start
                    </button>
                  )}
                  <button 
                    onClick={() => fetchContainerLogs(container.id)}
                    className="action-btn logs-btn"
                  >
                    📋 Logs
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Logs Modal */}
      {showLogs && (
        <div className="logs-modal">
          <div className="logs-modal-content">
            <div className="logs-modal-header">
              <h3>Container Logs</h3>
              <button onClick={() => setShowLogs(false)} className="close-btn">✕</button>
            </div>
            <div className="logs-content">
              <pre>{containerLogs || 'No logs available'}</pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ContainerManager;