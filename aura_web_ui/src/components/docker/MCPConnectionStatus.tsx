import React, { useState, useEffect } from 'react';
import './MCPConnectionStatus.css';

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

const MCPConnectionStatus: React.FC = () => {
  const [mcpConnection, setMcpConnection] = useState<MCPConnection | null>(null);
  const [discoveryStatus, setDiscoveryStatus] = useState<DiscoveryStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reconnecting, setReconnecting] = useState(false);

  const fetchConnectionStatus = async () => {
    try {
      const [mcpResponse, discoveryResponse] = await Promise.all([
        fetch('/v1/mcp/connection').catch(() => null),
        fetch('/v1/discovery/status').catch(() => null)
      ]);

      if (mcpResponse?.ok) {
        const mcpData = await mcpResponse.json();
        setMcpConnection(mcpData);
      } else {
        setMcpConnection(null);
      }

      if (discoveryResponse?.ok) {
        const discoveryData = await discoveryResponse.json();
        setDiscoveryStatus(discoveryData);
      } else {
        setDiscoveryStatus(null);
      }

      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch connection status');
    } finally {
      setLoading(false);
    }
  };

  const handleReconnect = async () => {
    setReconnecting(true);
    try {
      const response = await fetch('/v1/mcp/reconnect', { method: 'POST' });
      if (response.ok) {
        await fetchConnectionStatus();
      } else {
        throw new Error('Reconnection failed');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reconnection failed');
    } finally {
      setReconnecting(false);
    }
  };

  const handleRefreshDiscovery = async () => {
    try {
      const response = await fetch('/v1/discovery/refresh', { method: 'POST' });
      if (response.ok) {
        await fetchConnectionStatus();
      } else {
        throw new Error('Discovery refresh failed');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Discovery refresh failed');
    }
  };

  const getConnectionStatusColor = (status: string): string => {
    switch (status.toLowerCase()) {
      case 'connected': return '#4CAF50';
      case 'connecting': return '#FF9800';
      case 'disconnected': return '#f44336';
      case 'error': return '#f44336';
      default: return '#9E9E9E';
    }
  };

  const formatTimestamp = (timestamp: string): string => {
    try {
      return new Date(timestamp).toLocaleString();
    } catch {
      return timestamp;
    }
  };

  useEffect(() => {
    fetchConnectionStatus();
    const interval = setInterval(fetchConnectionStatus, 10000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return (
      <div className="mcp-connection-status loading">
        <div className="loading-spinner"></div>
        <p>Loading connection status...</p>
      </div>
    );
  }

  return (
    <div className="mcp-connection-status">
      <div className="connection-status-header">
        <h3>Docker MCP Integration Status</h3>
        <div className="status-actions">
          <button onClick={fetchConnectionStatus} className="refresh-btn">
            🔄 Refresh
          </button>
          {discoveryStatus && (
            <button onClick={handleRefreshDiscovery} className="discovery-btn">
              🔍 Refresh Discovery
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="error-message">
          <span className="error-icon">⚠️</span>
          <span>{error}</span>
          <button onClick={() => setError(null)} className="error-close">✕</button>
        </div>
      )}

      <div className="connection-status-grid">
        {/* Docker Status */}
        <div className="status-card docker-status">
          <div className="status-card-header">
            <h4>Docker Environment</h4>
            <div className={`status-indicator ${discoveryStatus?.docker_available ? 'healthy' : 'unhealthy'}`}>
              {discoveryStatus?.docker_available ? '✅ Available' : '❌ Unavailable'}
            </div>
          </div>
          <div className="status-card-content">
            {discoveryStatus ? (
              <>
                <div className="status-detail">
                  <span className="label">Version:</span>
                  <span className="value">{discoveryStatus.docker_version || 'Unknown'}</span>
                </div>
                <div className="status-detail">
                  <span className="label">Socket Path:</span>
                  <span className="value">{discoveryStatus.docker_socket_path || 'Not found'}</span>
                </div>
                <div className="status-detail">
                  <span className="label">Last Discovery:</span>
                  <span className="value">{formatTimestamp(discoveryStatus.last_discovery)}</span>
                </div>
              </>
            ) : (
              <div className="status-unavailable">Docker status unavailable</div>
            )}
          </div>
        </div>

        {/* MCP Server Status */}
        <div className="status-card mcp-server-status">
          <div className="status-card-header">
            <h4>MCP Server</h4>
            <div className={`status-indicator ${discoveryStatus?.mcp_server_available ? 'healthy' : 'unhealthy'}`}>
              {discoveryStatus?.mcp_server_available ? '✅ Available' : '❌ Unavailable'}
            </div>
          </div>
          <div className="status-card-content">
            {discoveryStatus ? (
              <>
                <div className="status-detail">
                  <span className="label">Server URL:</span>
                  <span className="value">{discoveryStatus.mcp_server_url || 'Not configured'}</span>
                </div>
                <div className="status-detail">
                  <span className="label">Discovery Interval:</span>
                  <span className="value">{discoveryStatus.discovery_interval}s</span>
                </div>
              </>
            ) : (
              <div className="status-unavailable">MCP server status unavailable</div>
            )}
          </div>
        </div>

        {/* MCP Connection Status */}
        <div className="status-card mcp-connection">
          <div className="status-card-header">
            <h4>MCP Connection</h4>
            <div 
              className="status-indicator"
              style={{ color: getConnectionStatusColor(mcpConnection?.status || 'unknown') }}
            >
              ● {mcpConnection?.status || 'Unknown'}
            </div>
          </div>
          <div className="status-card-content">
            {mcpConnection ? (
              <>
                <div className="status-detail">
                  <span className="label">Server URL:</span>
                  <span className="value">{mcpConnection.server_url}</span>
                </div>
                {mcpConnection.server_version && (
                  <div className="status-detail">
                    <span className="label">Server Version:</span>
                    <span className="value">{mcpConnection.server_version}</span>
                  </div>
                )}
                <div className="status-detail">
                  <span className="label">Connected Since:</span>
                  <span className="value">{formatTimestamp(mcpConnection.connection_time)}</span>
                </div>
                <div className="status-detail">
                  <span className="label">Last Heartbeat:</span>
                  <span className="value">{formatTimestamp(mcpConnection.last_heartbeat)}</span>
                </div>
                {mcpConnection.capabilities.length > 0 && (
                  <div className="status-detail">
                    <span className="label">Capabilities:</span>
                    <div className="capabilities-list">
                      {mcpConnection.capabilities.map((capability, index) => (
                        <span key={index} className="capability-tag">
                          {capability}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </>
            ) : (
              <div className="status-unavailable">
                MCP connection unavailable
                <button 
                  onClick={handleReconnect} 
                  className="reconnect-btn"
                  disabled={reconnecting}
                >
                  {reconnecting ? '⏳ Reconnecting...' : '🔌 Reconnect'}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Connection Health Summary */}
      <div className="connection-health-summary">
        <h4>Integration Health</h4>
        <div className="health-indicators">
          <div className={`health-item ${discoveryStatus?.docker_available ? 'healthy' : 'unhealthy'}`}>
            <span className="health-icon">
              {discoveryStatus?.docker_available ? '✅' : '❌'}
            </span>
            <span className="health-label">Docker Available</span>
          </div>
          <div className={`health-item ${discoveryStatus?.mcp_server_available ? 'healthy' : 'unhealthy'}`}>
            <span className="health-icon">
              {discoveryStatus?.mcp_server_available ? '✅' : '❌'}
            </span>
            <span className="health-label">MCP Server Available</span>
          </div>
          <div className={`health-item ${mcpConnection?.status === 'connected' ? 'healthy' : 'unhealthy'}`}>
            <span className="health-icon">
              {mcpConnection?.status === 'connected' ? '✅' : '❌'}
            </span>
            <span className="health-label">MCP Connected</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default MCPConnectionStatus;