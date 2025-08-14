import React, { useState } from 'react';
import ContainerLogsModal from './ContainerLogsModal';
import './ContainerCard.css';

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
}

interface ContainerCardProps {
  container: Container;
  onOperation: (containerId: string, operation: 'start' | 'stop' | 'restart') => Promise<void>;
}

const ContainerCard: React.FC<ContainerCardProps> = ({ container, onOperation }) => {
  const [showLogs, setShowLogs] = useState(false);
  const [operationLoading, setOperationLoading] = useState<string | null>(null);

  const handleOperation = async (operation: 'start' | 'stop' | 'restart') => {
    setOperationLoading(operation);
    try {
      await onOperation(container.id, operation);
    } finally {
      setOperationLoading(null);
    }
  };

  const getStatusColor = (status: string): string => {
    switch (status.toLowerCase()) {
      case 'running': return '#4CAF50';
      case 'stopped': case 'exited': return '#f44336';
      case 'paused': return '#FF9800';
      case 'restarting': return '#2196F3';
      default: return '#9E9E9E';
    }
  };

  const formatBytes = (bytes: number): string => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const formatPercent = (value: number): string => {
    return `${value.toFixed(1)}%`;
  };

  const getServiceTypeIcon = (serviceType?: string): string => {
    switch (serviceType) {
      case 'llm': return '🧠';
      case 'speech': return '🎤';
      case 'memory': return '💾';
      case 'knowledge': return '📚';
      case 'search': return '🔍';
      case 'avatar': return '👤';
      case 'web': return '🌐';
      case 'auth': return '🔐';
      default: return '⚙️';
    }
  };

  return (
    <>
      <div className={`container-card ${container.is_aura_service ? 'aura-service' : ''}`}>
        <div className="container-card-header">
          <div className="container-name">
            {container.is_aura_service && (
              <span className="service-icon">
                {getServiceTypeIcon(container.service_type)}
              </span>
            )}
            <span className="name-text">{container.name}</span>
            {container.is_aura_service && (
              <span className="aura-badge">AURA</span>
            )}
          </div>
          <div 
            className="container-status"
            style={{ color: getStatusColor(container.status) }}
          >
            ● {container.status}
          </div>
        </div>

        <div className="container-details">
          <div className="detail-row">
            <span className="label">Image:</span>
            <span className="value" title={container.image}>
              {container.image.length > 30 
                ? `${container.image.substring(0, 30)}...` 
                : container.image
              }
            </span>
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
                {container.ports.slice(0, 2).map(p => `${p.public_port}:${p.private_port}`).join(', ')}
                {container.ports.length > 2 && ` +${container.ports.length - 2} more`}
              </span>
            </div>
          )}

          {container.networks.length > 0 && (
            <div className="detail-row">
              <span className="label">Networks:</span>
              <span className="value">
                {container.networks.slice(0, 2).join(', ')}
                {container.networks.length > 2 && ` +${container.networks.length - 2} more`}
              </span>
            </div>
          )}

          <div className="detail-row">
            <span className="label">Created:</span>
            <span className="value">
              {new Date(container.created_at).toLocaleDateString()}
            </span>
          </div>

          {container.started_at && (
            <div className="detail-row">
              <span className="label">Started:</span>
              <span className="value">
                {new Date(container.started_at).toLocaleString()}
              </span>
            </div>
          )}
        </div>

        {container.resource_usage && (
          <div className="resource-usage">
            <div className="resource-header">Resource Usage</div>
            <div className="resource-metrics">
              <div className="metric">
                <span className="metric-label">CPU:</span>
                <span className="metric-value">
                  {formatPercent(container.resource_usage.cpu_percent)}
                </span>
              </div>
              <div className="metric">
                <span className="metric-label">Memory:</span>
                <span className="metric-value">
                  {formatBytes(container.resource_usage.memory_usage)}
                </span>
              </div>
              {container.resource_usage.memory_limit > 0 && (
                <div className="metric">
                  <span className="metric-label">Limit:</span>
                  <span className="metric-value">
                    {formatBytes(container.resource_usage.memory_limit)}
                  </span>
                </div>
              )}
            </div>
            
            {container.resource_usage.network_io && (
              <div className="network-io">
                <div className="io-metric">
                  <span className="io-label">Network RX:</span>
                  <span className="io-value">
                    {formatBytes(container.resource_usage.network_io.rx_bytes)}
                  </span>
                </div>
                <div className="io-metric">
                  <span className="io-label">Network TX:</span>
                  <span className="io-value">
                    {formatBytes(container.resource_usage.network_io.tx_bytes)}
                  </span>
                </div>
              </div>
            )}
          </div>
        )}

        <div className="container-actions">
          {container.status === 'running' ? (
            <>
              <button 
                onClick={() => handleOperation('stop')}
                className="action-btn stop-btn"
                disabled={operationLoading === 'stop'}
              >
                {operationLoading === 'stop' ? '⏳' : '⏹️'} Stop
              </button>
              <button 
                onClick={() => handleOperation('restart')}
                className="action-btn restart-btn"
                disabled={operationLoading === 'restart'}
              >
                {operationLoading === 'restart' ? '⏳' : '🔄'} Restart
              </button>
            </>
          ) : (
            <button 
              onClick={() => handleOperation('start')}
              className="action-btn start-btn"
              disabled={operationLoading === 'start'}
            >
              {operationLoading === 'start' ? '⏳' : '▶️'} Start
            </button>
          )}
          <button 
            onClick={() => setShowLogs(true)}
            className="action-btn logs-btn"
          >
            📋 Logs
          </button>
        </div>
      </div>

      {showLogs && (
        <ContainerLogsModal
          containerId={container.id}
          containerName={container.name}
          onClose={() => setShowLogs(false)}
        />
      )}
    </>
  );
};

export default ContainerCard;