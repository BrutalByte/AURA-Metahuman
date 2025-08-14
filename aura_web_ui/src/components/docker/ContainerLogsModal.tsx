import React, { useState, useEffect, useRef } from 'react';
import './ContainerLogsModal.css';

interface ContainerLogsModalProps {
  containerId: string;
  containerName: string;
  onClose: () => void;
}

interface LogEntry {
  timestamp: string;
  message: string;
  level?: string;
}

const ContainerLogsModal: React.FC<ContainerLogsModalProps> = ({
  containerId,
  containerName,
  onClose
}) => {
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tailLines, setTailLines] = useState(100);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const logsEndRef = useRef<HTMLDivElement>(null);
  const intervalRef = useRef<NodeJS.Timeout | null>(null);

  const fetchLogs = async (tail: number = tailLines) => {
    try {
      setLoading(true);
      const response = await fetch(`/v1/docker/containers/${containerId}/logs?tail=${tail}`);
      
      if (response.ok) {
        const data = await response.json();
        
        // Parse logs - handle both string and structured formats
        let parsedLogs: LogEntry[];
        if (Array.isArray(data.logs)) {
          parsedLogs = data.logs;
        } else if (typeof data.logs === 'string') {
          // Parse plain text logs
          parsedLogs = data.logs.split('\n')
            .filter(line => line.trim())
            .map((line, index) => ({
              timestamp: new Date().toISOString(),
              message: line,
              level: 'info'
            }));
        } else {
          parsedLogs = [];
        }
        
        setLogs(parsedLogs);
        setError(null);
      } else {
        throw new Error('Failed to fetch logs');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  const scrollToBottom = () => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleTailLinesChange = (newTailLines: number) => {
    setTailLines(newTailLines);
    fetchLogs(newTailLines);
  };

  const toggleAutoRefresh = () => {
    setAutoRefresh(!autoRefresh);
  };

  const downloadLogs = () => {
    const logsText = logs.map(log => 
      `[${log.timestamp}] ${log.message}`
    ).join('\n');
    
    const blob = new Blob([logsText], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${containerName}-logs-${new Date().toISOString().split('T')[0]}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const getLogLevelColor = (level?: string): string => {
    switch (level?.toLowerCase()) {
      case 'error': return '#f44336';
      case 'warn': case 'warning': return '#FF9800';
      case 'info': return '#2196F3';
      case 'debug': return '#9E9E9E';
      default: return '#333';
    }
  };

  const filteredLogs = logs.filter(log =>
    !searchTerm || 
    log.message.toLowerCase().includes(searchTerm.toLowerCase()) ||
    log.timestamp.toLowerCase().includes(searchTerm.toLowerCase())
  );

  useEffect(() => {
    fetchLogs();
  }, [containerId]);

  useEffect(() => {
    if (autoRefresh) {
      intervalRef.current = setInterval(() => {
        fetchLogs();
      }, 5000);
    } else {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    }

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  }, [autoRefresh, tailLines]);

  useEffect(() => {
    scrollToBottom();
  }, [logs]);

  return (
    <div className="logs-modal-overlay" onClick={onClose}>
      <div className="logs-modal" onClick={(e) => e.stopPropagation()}>
        <div className="logs-modal-header">
          <div className="logs-modal-title">
            <h3>Container Logs: {containerName}</h3>
            <span className="container-id">ID: {containerId.substring(0, 12)}</span>
          </div>
          <button onClick={onClose} className="logs-modal-close">✕</button>
        </div>

        <div className="logs-modal-controls">
          <div className="logs-controls-left">
            <div className="control-group">
              <label htmlFor="tail-lines">Lines:</label>
              <select
                id="tail-lines"
                value={tailLines}
                onChange={(e) => handleTailLinesChange(Number(e.target.value))}
                className="tail-select"
              >
                <option value={50}>50</option>
                <option value={100}>100</option>
                <option value={200}>200</option>
                <option value={500}>500</option>
                <option value={1000}>1000</option>
              </select>
            </div>

            <div className="control-group">
              <label htmlFor="search-logs">Search:</label>
              <input
                id="search-logs"
                type="text"
                placeholder="Search logs..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="search-input"
              />
            </div>
          </div>

          <div className="logs-controls-right">
            <button
              onClick={toggleAutoRefresh}
              className={`auto-refresh-btn ${autoRefresh ? 'active' : ''}`}
            >
              {autoRefresh ? '⏸️' : '▶️'} Auto Refresh
            </button>
            <button onClick={() => fetchLogs()} className="refresh-btn" disabled={loading}>
              🔄 Refresh
            </button>
            <button onClick={downloadLogs} className="download-btn">
              💾 Download
            </button>
          </div>
        </div>

        <div className="logs-modal-content">
          {loading && (
            <div className="logs-loading">
              <div className="loading-spinner"></div>
              <p>Loading logs...</p>
            </div>
          )}

          {error && (
            <div className="logs-error">
              <span className="error-icon">⚠️</span>
              <span>{error}</span>
              <button onClick={() => fetchLogs()} className="retry-btn">
                🔄 Retry
              </button>
            </div>
          )}

          {!loading && !error && (
            <>
              <div className="logs-info">
                <span>Showing {filteredLogs.length} of {logs.length} log entries</span>
                {searchTerm && (
                  <span className="search-info">
                    (filtered by: "{searchTerm}")
                  </span>
                )}
              </div>

              <div className="logs-container">
                {filteredLogs.length === 0 ? (
                  <div className="no-logs">
                    {searchTerm ? 'No logs match your search.' : 'No logs available.'}
                  </div>
                ) : (
                  <div className="logs-content">
                    {filteredLogs.map((log, index) => (
                      <div key={index} className="log-entry">
                        <span className="log-timestamp">
                          {new Date(log.timestamp).toLocaleTimeString()}
                        </span>
                        {log.level && (
                          <span 
                            className="log-level"
                            style={{ color: getLogLevelColor(log.level) }}
                          >
                            [{log.level.toUpperCase()}]
                          </span>
                        )}
                        <span className="log-message">{log.message}</span>
                      </div>
                    ))}
                    <div ref={logsEndRef} />
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default ContainerLogsModal;