import React, { useState, useEffect } from 'react';
import './DockerResourceMonitor.css';

interface ContainerStats {
  container_id: string;
  container_name: string;
  stats: {
    cpu_percent: number;
    memory_usage: number;
    memory_limit: number;
    memory_percent: number;
    network_io: {
      rx_bytes: number;
      tx_bytes: number;
    };
    disk_io: {
      read_bytes: number;
      write_bytes: number;
    };
  };
}

interface SystemResources {
  total_containers: number;
  running_containers: number;
  total_cpu_usage: number;
  total_memory_usage: number;
  total_memory_limit: number;
  total_network_rx: number;
  total_network_tx: number;
  total_disk_read: number;
  total_disk_write: number;
}

const DockerResourceMonitor: React.FC = () => {
  const [containerStats, setContainerStats] = useState<ContainerStats[]>([]);
  const [systemResources, setSystemResources] = useState<SystemResources | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sortBy, setSortBy] = useState<'cpu' | 'memory' | 'name'>('cpu');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');

  const fetchResourceData = async () => {
    try {
      // Fetch container list first
      const containersResponse = await fetch('/v1/docker/containers');
      if (!containersResponse.ok) {
        throw new Error('Failed to fetch containers');
      }
      
      const containersData = await containersResponse.json();
      const containers = containersData.containers || [];

      // Fetch stats for each running container
      const statsPromises = containers
        .filter((container: any) => container.status === 'running')
        .map(async (container: any) => {
          try {
            const statsResponse = await fetch(`/v1/docker/containers/${container.id}/stats`);
            if (statsResponse.ok) {
              const statsData = await statsResponse.json();
              return {
                container_id: container.id,
                container_name: container.name,
                stats: statsData.stats
              };
            }
          } catch (err) {
            console.warn(`Failed to fetch stats for container ${container.name}:`, err);
          }
          return null;
        });

      const statsResults = await Promise.all(statsPromises);
      const validStats = statsResults.filter(stat => stat !== null) as ContainerStats[];
      
      setContainerStats(validStats);

      // Calculate system totals
      const systemTotals: SystemResources = {
        total_containers: containers.length,
        running_containers: containers.filter((c: any) => c.status === 'running').length,
        total_cpu_usage: validStats.reduce((sum, stat) => sum + stat.stats.cpu_percent, 0),
        total_memory_usage: validStats.reduce((sum, stat) => sum + stat.stats.memory_usage, 0),
        total_memory_limit: validStats.reduce((sum, stat) => sum + stat.stats.memory_limit, 0),
        total_network_rx: validStats.reduce((sum, stat) => sum + stat.stats.network_io.rx_bytes, 0),
        total_network_tx: validStats.reduce((sum, stat) => sum + stat.stats.network_io.tx_bytes, 0),
        total_disk_read: validStats.reduce((sum, stat) => sum + stat.stats.disk_io.read_bytes, 0),
        total_disk_write: validStats.reduce((sum, stat) => sum + stat.stats.disk_io.write_bytes, 0),
      };

      setSystemResources(systemTotals);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch resource data');
    } finally {
      setLoading(false);
    }
  };

  const formatBytes = (bytes: number): string => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const formatPercent = (value: number): string => {
    return `${value.toFixed(1)}%`;
  };

  const getCpuColor = (cpuPercent: number): string => {
    if (cpuPercent > 80) return '#f44336';
    if (cpuPercent > 60) return '#FF9800';
    if (cpuPercent > 40) return '#FFC107';
    return '#4CAF50';
  };

  const getMemoryColor = (memoryPercent: number): string => {
    if (memoryPercent > 90) return '#f44336';
    if (memoryPercent > 75) return '#FF9800';
    if (memoryPercent > 50) return '#FFC107';
    return '#4CAF50';
  };

  const sortContainers = (containers: ContainerStats[]): ContainerStats[] => {
    return [...containers].sort((a, b) => {
      let aValue: number | string;
      let bValue: number | string;

      switch (sortBy) {
        case 'cpu':
          aValue = a.stats.cpu_percent;
          bValue = b.stats.cpu_percent;
          break;
        case 'memory':
          aValue = a.stats.memory_percent;
          bValue = b.stats.memory_percent;
          break;
        case 'name':
          aValue = a.container_name.toLowerCase();
          bValue = b.container_name.toLowerCase();
          break;
        default:
          return 0;
      }

      if (typeof aValue === 'string' && typeof bValue === 'string') {
        return sortOrder === 'asc' ? aValue.localeCompare(bValue) : bValue.localeCompare(aValue);
      }

      const numA = aValue as number;
      const numB = bValue as number;
      return sortOrder === 'asc' ? numA - numB : numB - numA;
    });
  };

  const handleSort = (newSortBy: 'cpu' | 'memory' | 'name') => {
    if (sortBy === newSortBy) {
      setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
    } else {
      setSortBy(newSortBy);
      setSortOrder('desc');
    }
  };

  useEffect(() => {
    fetchResourceData();
    const interval = setInterval(fetchResourceData, 10000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return (
      <div className="docker-resource-monitor loading">
        <div className="loading-spinner"></div>
        <p>Loading resource data...</p>
      </div>
    );
  }

  const sortedContainers = sortContainers(containerStats);

  return (
    <div className="docker-resource-monitor">
      <div className="resource-monitor-header">
        <h3>Resource Monitor</h3>
        <button onClick={fetchResourceData} className="refresh-btn" disabled={loading}>
          🔄 Refresh
        </button>
      </div>

      {error && (
        <div className="error-message">
          <span className="error-icon">⚠️</span>
          <span>{error}</span>
          <button onClick={() => setError(null)} className="error-close">✕</button>
        </div>
      )}

      {/* System Overview */}
      {systemResources && (
        <div className="system-overview">
          <h4>System Overview</h4>
          <div className="overview-cards">
            <div className="overview-card">
              <div className="overview-value">{systemResources.running_containers}</div>
              <div className="overview-label">Running Containers</div>
              <div className="overview-detail">
                {systemResources.total_containers} total
              </div>
            </div>
            
            <div className="overview-card">
              <div className="overview-value">
                {formatPercent(systemResources.total_cpu_usage)}
              </div>
              <div className="overview-label">Total CPU Usage</div>
              <div className="overview-detail">
                Across all containers
              </div>
            </div>
            
            <div className="overview-card">
              <div className="overview-value">
                {formatBytes(systemResources.total_memory_usage)}
              </div>
              <div className="overview-label">Total Memory</div>
              <div className="overview-detail">
                {systemResources.total_memory_limit > 0 && 
                  `${formatPercent((systemResources.total_memory_usage / systemResources.total_memory_limit) * 100)} used`
                }
              </div>
            </div>
            
            <div className="overview-card">
              <div className="overview-value">
                {formatBytes(systemResources.total_network_rx + systemResources.total_network_tx)}
              </div>
              <div className="overview-label">Network I/O</div>
              <div className="overview-detail">
                ↓{formatBytes(systemResources.total_network_rx)} ↑{formatBytes(systemResources.total_network_tx)}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Container Resource Table */}
      <div className="container-resources">
        <div className="table-header">
          <h4>Container Resources</h4>
          <div className="sort-controls">
            <span className="sort-label">Sort by:</span>
            <button 
              className={`sort-btn ${sortBy === 'name' ? 'active' : ''}`}
              onClick={() => handleSort('name')}
            >
              Name {sortBy === 'name' && (sortOrder === 'asc' ? '↑' : '↓')}
            </button>
            <button 
              className={`sort-btn ${sortBy === 'cpu' ? 'active' : ''}`}
              onClick={() => handleSort('cpu')}
            >
              CPU {sortBy === 'cpu' && (sortOrder === 'asc' ? '↑' : '↓')}
            </button>
            <button 
              className={`sort-btn ${sortBy === 'memory' ? 'active' : ''}`}
              onClick={() => handleSort('memory')}
            >
              Memory {sortBy === 'memory' && (sortOrder === 'asc' ? '↑' : '↓')}
            </button>
          </div>
        </div>

        {sortedContainers.length === 0 ? (
          <div className="no-data">
            <div className="no-data-icon">📊</div>
            <h3>No resource data available</h3>
            <p>No running containers found or unable to fetch resource statistics.</p>
          </div>
        ) : (
          <div className="resource-table">
            <div className="resource-table-header">
              <div className="col-name">Container</div>
              <div className="col-cpu">CPU</div>
              <div className="col-memory">Memory</div>
              <div className="col-network">Network I/O</div>
              <div className="col-disk">Disk I/O</div>
            </div>
            
            {sortedContainers.map((container) => (
              <div key={container.container_id} className="resource-table-row">
                <div className="col-name">
                  <div className="container-name-cell">
                    <span className="container-name">{container.container_name}</span>
                    <span className="container-id">
                      {container.container_id.substring(0, 12)}
                    </span>
                  </div>
                </div>
                
                <div className="col-cpu">
                  <div className="resource-cell">
                    <div className="resource-bar">
                      <div 
                        className="resource-fill"
                        style={{ 
                          width: `${Math.min(container.stats.cpu_percent, 100)}%`,
                          backgroundColor: getCpuColor(container.stats.cpu_percent)
                        }}
                      ></div>
                    </div>
                    <span className="resource-text">
                      {formatPercent(container.stats.cpu_percent)}
                    </span>
                  </div>
                </div>
                
                <div className="col-memory">
                  <div className="resource-cell">
                    <div className="resource-bar">
                      <div 
                        className="resource-fill"
                        style={{ 
                          width: `${Math.min(container.stats.memory_percent, 100)}%`,
                          backgroundColor: getMemoryColor(container.stats.memory_percent)
                        }}
                      ></div>
                    </div>
                    <div className="resource-text">
                      <div>{formatBytes(container.stats.memory_usage)}</div>
                      <div className="resource-subtext">
                        {formatPercent(container.stats.memory_percent)}
                      </div>
                    </div>
                  </div>
                </div>
                
                <div className="col-network">
                  <div className="io-cell">
                    <div className="io-item">
                      <span className="io-label">RX:</span>
                      <span className="io-value">
                        {formatBytes(container.stats.network_io.rx_bytes)}
                      </span>
                    </div>
                    <div className="io-item">
                      <span className="io-label">TX:</span>
                      <span className="io-value">
                        {formatBytes(container.stats.network_io.tx_bytes)}
                      </span>
                    </div>
                  </div>
                </div>
                
                <div className="col-disk">
                  <div className="io-cell">
                    <div className="io-item">
                      <span className="io-label">Read:</span>
                      <span className="io-value">
                        {formatBytes(container.stats.disk_io.read_bytes)}
                      </span>
                    </div>
                    <div className="io-item">
                      <span className="io-label">Write:</span>
                      <span className="io-value">
                        {formatBytes(container.stats.disk_io.write_bytes)}
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default DockerResourceMonitor;