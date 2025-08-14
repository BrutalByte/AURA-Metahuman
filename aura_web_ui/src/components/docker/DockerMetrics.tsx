import React, { useState, useEffect } from 'react';
import './DockerMetrics.css';

interface PerformanceMetrics {
  mcp_server_latency: {
    avg: number;
    min: number;
    max: number;
    p95: number;
  };
  docker_api_success_rate: number;
  cache_hit_rate: number;
  active_connections: number;
  total_requests: number;
  error_rate: number;
  uptime_seconds: number;
}

interface CacheStatistics {
  hit_rate: number;
  miss_rate: number;
  total_hits: number;
  total_misses: number;
  cache_size: number;
  max_size: number;
  evictions: number;
}

const DockerMetrics: React.FC = () => {
  const [metrics, setMetrics] = useState<PerformanceMetrics | null>(null);
  const [cacheStats, setCacheStats] = useState<CacheStatistics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchMetrics = async () => {
    try {
      const [metricsResponse, cacheResponse] = await Promise.all([
        fetch('/v1/performance/metrics'),
        fetch('/v1/cache/statistics').catch(() => null)
      ]);

      if (metricsResponse.ok) {
        const metricsData = await metricsResponse.json();
        setMetrics(metricsData);
      }

      if (cacheResponse?.ok) {
        const cacheData = await cacheResponse.json();
        setCacheStats(cacheData);
      }

      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch metrics');
    } finally {
      setLoading(false);
    }
  };

  const formatLatency = (ms: number): string => {
    if (ms < 1) return `${(ms * 1000).toFixed(0)}μs`;
    if (ms < 1000) return `${ms.toFixed(1)}ms`;
    return `${(ms / 1000).toFixed(2)}s`;
  };

  const formatPercentage = (value: number): string => {
    return `${(value * 100).toFixed(1)}%`;
  };

  const formatUptime = (seconds: number): string => {
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    
    if (days > 0) return `${days}d ${hours}h ${minutes}m`;
    if (hours > 0) return `${hours}h ${minutes}m`;
    return `${minutes}m`;
  };

  const formatBytes = (bytes: number): string => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const getHealthColor = (value: number, thresholds: { good: number; warning: number }): string => {
    if (value >= thresholds.good) return '#4CAF50';
    if (value >= thresholds.warning) return '#FF9800';
    return '#f44336';
  };

  useEffect(() => {
    fetchMetrics();
    const interval = setInterval(fetchMetrics, 15000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return (
      <div className="docker-metrics loading">
        <div className="loading-spinner"></div>
        <p>Loading performance metrics...</p>
      </div>
    );
  }

  return (
    <div className="docker-metrics">
      <div className="metrics-header">
        <h3>Performance Metrics</h3>
        <button onClick={fetchMetrics} className="refresh-btn" disabled={loading}>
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

      {metrics && (
        <>
          {/* Key Performance Indicators */}
          <div className="metrics-kpis">
            <div className="kpi-card">
              <div className="kpi-value" style={{ color: getHealthColor(metrics.docker_api_success_rate, { good: 0.95, warning: 0.9 }) }}>
                {formatPercentage(metrics.docker_api_success_rate)}
              </div>
              <div className="kpi-label">API Success Rate</div>
              <div className="kpi-trend">
                {metrics.docker_api_success_rate >= 0.95 ? '📈' : metrics.docker_api_success_rate >= 0.9 ? '📊' : '📉'}
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-value">
                {formatLatency(metrics.mcp_server_latency.avg)}
              </div>
              <div className="kpi-label">Avg MCP Latency</div>
              <div className="kpi-detail">
                P95: {formatLatency(metrics.mcp_server_latency.p95)}
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-value" style={{ color: getHealthColor(metrics.cache_hit_rate, { good: 0.8, warning: 0.6 }) }}>
                {formatPercentage(metrics.cache_hit_rate)}
              </div>
              <div className="kpi-label">Cache Hit Rate</div>
              <div className="kpi-trend">
                {metrics.cache_hit_rate >= 0.8 ? '🎯' : metrics.cache_hit_rate >= 0.6 ? '📊' : '🔄'}
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-value">{metrics.active_connections}</div>
              <div className="kpi-label">Active Connections</div>
              <div className="kpi-detail">
                Total: {metrics.total_requests.toLocaleString()}
              </div>
            </div>
          </div>

          {/* Detailed Metrics */}
          <div className="metrics-details">
            <div className="metrics-section">
              <h4>MCP Server Performance</h4>
              <div className="metrics-grid">
                <div className="metric-item">
                  <span className="metric-label">Average Latency:</span>
                  <span className="metric-value">{formatLatency(metrics.mcp_server_latency.avg)}</span>
                </div>
                <div className="metric-item">
                  <span className="metric-label">Min Latency:</span>
                  <span className="metric-value">{formatLatency(metrics.mcp_server_latency.min)}</span>
                </div>
                <div className="metric-item">
                  <span className="metric-label">Max Latency:</span>
                  <span className="metric-value">{formatLatency(metrics.mcp_server_latency.max)}</span>
                </div>
                <div className="metric-item">
                  <span className="metric-label">95th Percentile:</span>
                  <span className="metric-value">{formatLatency(metrics.mcp_server_latency.p95)}</span>
                </div>
              </div>
            </div>

            <div className="metrics-section">
              <h4>Service Health</h4>
              <div className="metrics-grid">
                <div className="metric-item">
                  <span className="metric-label">Success Rate:</span>
                  <span 
                    className="metric-value"
                    style={{ color: getHealthColor(metrics.docker_api_success_rate, { good: 0.95, warning: 0.9 }) }}
                  >
                    {formatPercentage(metrics.docker_api_success_rate)}
                  </span>
                </div>
                <div className="metric-item">
                  <span className="metric-label">Error Rate:</span>
                  <span 
                    className="metric-value"
                    style={{ color: metrics.error_rate > 0.05 ? '#f44336' : '#4CAF50' }}
                  >
                    {formatPercentage(metrics.error_rate)}
                  </span>
                </div>
                <div className="metric-item">
                  <span className="metric-label">Uptime:</span>
                  <span className="metric-value">{formatUptime(metrics.uptime_seconds)}</span>
                </div>
                <div className="metric-item">
                  <span className="metric-label">Total Requests:</span>
                  <span className="metric-value">{metrics.total_requests.toLocaleString()}</span>
                </div>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Cache Statistics */}
      {cacheStats && (
        <div className="cache-statistics">
          <h4>Cache Performance</h4>
          <div className="cache-overview">
            <div className="cache-usage">
              <div className="cache-usage-bar">
                <div 
                  className="cache-usage-fill"
                  style={{ width: `${(cacheStats.cache_size / cacheStats.max_size) * 100}%` }}
                ></div>
              </div>
              <div className="cache-usage-text">
                {formatBytes(cacheStats.cache_size)} / {formatBytes(cacheStats.max_size)}
              </div>
            </div>
          </div>
          
          <div className="metrics-grid">
            <div className="metric-item">
              <span className="metric-label">Hit Rate:</span>
              <span 
                className="metric-value"
                style={{ color: getHealthColor(cacheStats.hit_rate, { good: 0.8, warning: 0.6 }) }}
              >
                {formatPercentage(cacheStats.hit_rate)}
              </span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Miss Rate:</span>
              <span className="metric-value">{formatPercentage(cacheStats.miss_rate)}</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Total Hits:</span>
              <span className="metric-value">{cacheStats.total_hits.toLocaleString()}</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Total Misses:</span>
              <span className="metric-value">{cacheStats.total_misses.toLocaleString()}</span>
            </div>
            <div className="metric-item">
              <span className="metric-label">Evictions:</span>
              <span className="metric-value">{cacheStats.evictions.toLocaleString()}</span>
            </div>
          </div>
        </div>
      )}

      {/* Health Status Summary */}
      <div className="health-summary">
        <h4>System Health Summary</h4>
        <div className="health-indicators">
          <div className={`health-indicator ${metrics && metrics.docker_api_success_rate >= 0.95 ? 'healthy' : 'warning'}`}>
            <span className="health-icon">
              {metrics && metrics.docker_api_success_rate >= 0.95 ? '✅' : '⚠️'}
            </span>
            <span className="health-text">Docker API</span>
          </div>
          <div className={`health-indicator ${metrics && metrics.mcp_server_latency.avg < 100 ? 'healthy' : 'warning'}`}>
            <span className="health-icon">
              {metrics && metrics.mcp_server_latency.avg < 100 ? '✅' : '⚠️'}
            </span>
            <span className="health-text">MCP Latency</span>
          </div>
          <div className={`health-indicator ${metrics && metrics.cache_hit_rate >= 0.8 ? 'healthy' : 'warning'}`}>
            <span className="health-icon">
              {metrics && metrics.cache_hit_rate >= 0.8 ? '✅' : '⚠️'}
            </span>
            <span className="health-text">Cache Performance</span>
          </div>
          <div className={`health-indicator ${metrics && metrics.error_rate < 0.05 ? 'healthy' : 'warning'}`}>
            <span className="health-icon">
              {metrics && metrics.error_rate < 0.05 ? '✅' : '⚠️'}
            </span>
            <span className="health-text">Error Rate</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default DockerMetrics;