import React, { useState, useEffect } from 'react';
import ContainerGrid from './ContainerGrid';
import DockerMetrics from './DockerMetrics';
import MCPConnectionStatus from './MCPConnectionStatus';
import DockerResourceMonitor from './DockerResourceMonitor';
import './DockerDashboard.css';

interface DockerDashboardProps {
  refreshInterval?: number;
}

interface DashboardStats {
  totalContainers: number;
  runningContainers: number;
  auraServices: number;
  mcpConnected: boolean;
  dockerAvailable: boolean;
}

const DockerDashboard: React.FC<DockerDashboardProps> = ({ 
  refreshInterval = 10000 
}) => {
  const [stats, setStats] = useState<DashboardStats>({
    totalContainers: 0,
    runningContainers: 0,
    auraServices: 0,
    mcpConnected: false,
    dockerAvailable: false
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'containers' | 'metrics' | 'resources'>('containers');

  const fetchDashboardStats = async () => {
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

        setStats({
          totalContainers: containersData.total_count || 0,
          runningContainers: containersData.running_count || 0,
          auraServices: containersData.aura_services_count || 0,
          mcpConnected: mcpData?.status === 'connected',
          dockerAvailable: discoveryData?.docker_available || false
        });
      } else {
        throw new Error('Failed to fetch dashboard data');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardStats();
    const interval = setInterval(fetchDashboardStats, refreshInterval);
    return () => clearInterval(interval);
  }, [refreshInterval]);

  if (loading) {
    return (
      <div className="docker-dashboard loading">
        <div className="loading-spinner"></div>
        <p>Loading Docker dashboard...</p>
      </div>
    );
  }

  return (
    <div className="docker-dashboard">
      <div className="dashboard-header">
        <h1>Docker Management Dashboard</h1>
        <div className="dashboard-actions">
          <button 
            onClick={fetchDashboardStats} 
            className="refresh-btn"
            disabled={loading}
          >
            🔄 Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="error-banner">
          <span className="error-icon">⚠️</span>
          <span className="error-text">{error}</span>
          <button onClick={() => setError(null)} className="error-close">✕</button>
        </div>
      )}

      {/* Quick Stats */}
      <div className="dashboard-stats">
        <div className="stat-card">
          <div className="stat-value">{stats.totalContainers}</div>
          <div className="stat-label">Total Containers</div>
          <div className="stat-icon">🐳</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{stats.runningContainers}</div>
          <div className="stat-label">Running</div>
          <div className="stat-icon">▶️</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{stats.auraServices}</div>
          <div className="stat-label">AURA Services</div>
          <div className="stat-icon">🤖</div>
        </div>
        <div className={`stat-card ${stats.mcpConnected ? 'connected' : 'disconnected'}`}>
          <div className="stat-value">{stats.mcpConnected ? 'Connected' : 'Disconnected'}</div>
          <div className="stat-label">MCP Status</div>
          <div className="stat-icon">{stats.mcpConnected ? '🔗' : '🔌'}</div>
        </div>
      </div>

      {/* MCP Connection Status */}
      <MCPConnectionStatus />

      {/* Tab Navigation */}
      <div className="dashboard-tabs">
        <button 
          className={`tab-btn ${activeTab === 'containers' ? 'active' : ''}`}
          onClick={() => setActiveTab('containers')}
        >
          Containers
        </button>
        <button 
          className={`tab-btn ${activeTab === 'metrics' ? 'active' : ''}`}
          onClick={() => setActiveTab('metrics')}
        >
          Metrics
        </button>
        <button 
          className={`tab-btn ${activeTab === 'resources' ? 'active' : ''}`}
          onClick={() => setActiveTab('resources')}
        >
          Resources
        </button>
      </div>

      {/* Tab Content */}
      <div className="dashboard-content">
        {activeTab === 'containers' && <ContainerGrid />}
        {activeTab === 'metrics' && <DockerMetrics />}
        {activeTab === 'resources' && <DockerResourceMonitor />}
      </div>
    </div>
  );
};

export default DockerDashboard;