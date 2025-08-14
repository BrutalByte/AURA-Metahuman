/**
 * Real-Time Observability Dashboard
 * 
 * Provides real-time monitoring of distributed traces, metrics, and system health
 */

import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Line, Bar, Doughnut } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
  Filler
} from 'chart.js';

// Register Chart.js components
ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

interface TraceData {
  trace_id: string;
  span_id: string;
  operation_name: string;
  service_name: string;
  start_time: number;
  duration: number;
  status: 'ok' | 'error' | 'timeout';
  tags: Record<string, string>;
  logs: Array<{
    timestamp: number;
    fields: Record<string, any>;
  }>;
}

interface MetricData {
  timestamp: number;
  metric_name: string;
  value: number;
  labels: Record<string, string>;
}

interface SystemHealth {
  overall_status: 'healthy' | 'degraded' | 'unhealthy';
  components: Record<string, {
    status: 'healthy' | 'degraded' | 'unhealthy';
    last_check: number;
    details?: string;
  }>;
  metrics: {
    cpu_usage: number;
    memory_usage: number;
    disk_usage: number;
    network_io: number;
    active_traces: number;
    error_rate: number;
    response_time_p95: number;
  };
}

interface RealTimeDashboardProps {
  healthMonitoringServiceUrl: string;
  refreshInterval?: number;
  maxDataPoints?: number;
}

const RealTimeDashboard: React.FC<RealTimeDashboardProps> = ({
  healthMonitoringServiceUrl,
  refreshInterval = 5000,
  maxDataPoints = 100
}) => {
  const [traces, setTraces] = useState<TraceData[]>([]);
  const [metrics, setMetrics] = useState<MetricData[]>([]);
  const [systemHealth, setSystemHealth] = useState<SystemHealth | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [activeView, setActiveView] = useState<string>('overview');
  const [isConnected, setIsConnected] = useState<boolean>(false);
  
  // WebSocket connection for real-time updates
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const [reconnectAttempts, setReconnectAttempts] = useState<number>(0);

  // Chart data state
  const [responseTimeData, setResponseTimeData] = useState<any>({
    labels: [],
    datasets: []
  });
  const [errorRateData, setErrorRateData] = useState<any>({
    labels: [],
    datasets: []
  });
  const [throughputData, setThroughputData] = useState<any>({
    labels: [],
    datasets: []
  });

  // WebSocket connection management
  const connectWebSocket = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    const wsUrl = healthMonitoringServiceUrl.replace('http', 'ws') + '/ws/observability';
    const ws = new WebSocket(wsUrl);

    ws.onopen = () => {
      console.log('WebSocket connected');
      setIsConnected(true);
      setReconnectAttempts(0);
      setError(null);
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        handleRealtimeUpdate(data);
      } catch (err) {
        console.error('Failed to parse WebSocket message:', err);
      }
    };

    ws.onclose = () => {
      console.log('WebSocket disconnected');
      setIsConnected(false);
      
      // Attempt to reconnect with exponential backoff
      if (reconnectAttempts < 5) {
        const delay = Math.min(1000 * Math.pow(2, reconnectAttempts), 30000);
        reconnectTimeoutRef.current = setTimeout(() => {
          setReconnectAttempts(prev => prev + 1);
          connectWebSocket();
        }, delay);
      }
    };

    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
      setError('WebSocket connection failed');
    };

    wsRef.current = ws;
  }, [healthMonitoringServiceUrl, reconnectAttempts]);

  // Handle real-time updates from WebSocket
  const handleRealtimeUpdate = useCallback((data: any) => {
    switch (data.type) {
      case 'trace':
        setTraces(prev => {
          const updated = [data.payload, ...prev].slice(0, maxDataPoints);
          return updated;
        });
        break;
      
      case 'metric':
        setMetrics(prev => {
          const updated = [data.payload, ...prev].slice(0, maxDataPoints);
          updateChartData(updated);
          return updated;
        });
        break;
      
      case 'health':
        setSystemHealth(data.payload);
        break;
      
      default:
        console.log('Unknown message type:', data.type);
    }
  }, [maxDataPoints]);

  // Update chart data based on metrics
  const updateChartData = useCallback((metricsData: MetricData[]) => {
    const now = Date.now();
    const timeWindow = 5 * 60 * 1000; // 5 minutes
    const recentMetrics = metricsData.filter(m => now - m.timestamp < timeWindow);

    // Group metrics by type
    const responseTimeMetrics = recentMetrics.filter(m => m.metric_name === 'api_request_duration');
    const errorMetrics = recentMetrics.filter(m => m.metric_name === 'api_requests_total' && m.labels.status_code?.startsWith('5'));
    const throughputMetrics = recentMetrics.filter(m => m.metric_name === 'api_requests_total');

    // Update response time chart
    if (responseTimeMetrics.length > 0) {
      const labels = responseTimeMetrics.map(m => new Date(m.timestamp).toLocaleTimeString());
      const data = responseTimeMetrics.map(m => m.value * 1000); // Convert to ms

      setResponseTimeData({
        labels: labels.slice(-20), // Last 20 data points
        datasets: [{
          label: 'Response Time (ms)',
          data: data.slice(-20),
          borderColor: 'rgb(75, 192, 192)',
          backgroundColor: 'rgba(75, 192, 192, 0.2)',
          fill: true,
          tension: 0.4
        }]
      });
    }

    // Update error rate chart
    if (errorMetrics.length > 0) {
      const labels = errorMetrics.map(m => new Date(m.timestamp).toLocaleTimeString());
      const data = errorMetrics.map(m => m.value);

      setErrorRateData({
        labels: labels.slice(-20),
        datasets: [{
          label: 'Error Rate',
          data: data.slice(-20),
          borderColor: 'rgb(255, 99, 132)',
          backgroundColor: 'rgba(255, 99, 132, 0.2)',
          fill: true,
          tension: 0.4
        }]
      });
    }

    // Update throughput chart
    if (throughputMetrics.length > 0) {
      const labels = throughputMetrics.map(m => new Date(m.timestamp).toLocaleTimeString());
      const data = throughputMetrics.map(m => m.value);

      setThroughputData({
        labels: labels.slice(-20),
        datasets: [{
          label: 'Requests/sec',
          data: data.slice(-20),
          borderColor: 'rgb(54, 162, 235)',
          backgroundColor: 'rgba(54, 162, 235, 0.2)',
          fill: true,
          tension: 0.4
        }]
      });
    }
  }, []);

  // Fetch initial data
  const fetchInitialData = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      // Fetch recent traces
      const tracesResponse = await fetch(`${healthMonitoringServiceUrl}/api/v1/observability/traces?limit=50`);
      if (tracesResponse.ok) {
        const tracesData = await tracesResponse.json();
        setTraces(tracesData.traces || []);
      }

      // Fetch recent metrics
      const metricsResponse = await fetch(`${healthMonitoringServiceUrl}/api/v1/observability/metrics?time_range=5m`);
      if (metricsResponse.ok) {
        const metricsData = await metricsResponse.json();
        setMetrics(metricsData.metrics || []);
        updateChartData(metricsData.metrics || []);
      }

      // Fetch system health
      const healthResponse = await fetch(`${healthMonitoringServiceUrl}/api/v1/observability/health`);
      if (healthResponse.ok) {
        const healthData = await healthResponse.json();
        setSystemHealth(healthData);
      }

    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch initial data');
    } finally {
      setLoading(false);
    }
  }, [healthMonitoringServiceUrl, updateChartData]);

  // Initialize component
  useEffect(() => {
    fetchInitialData();
    connectWebSocket();

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
    };
  }, [fetchInitialData, connectWebSocket]);

  // Chart options
  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        position: 'top' as const,
      },
      title: {
        display: false,
      },
    },
    scales: {
      x: {
        display: true,
        title: {
          display: true,
          text: 'Time'
        }
      },
      y: {
        display: true,
        title: {
          display: true,
          text: 'Value'
        }
      }
    },
    animation: {
      duration: 0 // Disable animations for real-time updates
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'healthy': return '#28a745';
      case 'degraded': return '#ffc107';
      case 'unhealthy': return '#dc3545';
      case 'ok': return '#28a745';
      case 'error': return '#dc3545';
      case 'timeout': return '#fd7e14';
      default: return '#6c757d';
    }
  };

  const formatDuration = (duration: number) => {
    if (duration < 1000) {
      return `${duration.toFixed(2)}μs`;
    } else if (duration < 1000000) {
      return `${(duration / 1000).toFixed(2)}ms`;
    } else {
      return `${(duration / 1000000).toFixed(2)}s`;
    }
  };

  return (
    <div style={{ padding: '20px', background: '#f8f9fa', minHeight: '100vh' }}>
      {/* Header */}
      <div style={{ marginBottom: '20px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <h2 style={{ margin: '0 0 5px 0' }}>Real-Time Observability Dashboard</h2>
          <p style={{ margin: '0', color: '#666' }}>
            Live monitoring of distributed traces, metrics, and system health
          </p>
        </div>
        
        <div style={{ display: 'flex', alignItems: 'center', gap: '15px' }}>
          {/* Connection Status */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <div
              style={{
                width: '12px',
                height: '12px',
                borderRadius: '50%',
                backgroundColor: isConnected ? '#28a745' : '#dc3545',
                animation: isConnected ? 'pulse 2s infinite' : 'none'
              }}
            />
            <span style={{ fontSize: '14px', color: '#666' }}>
              {isConnected ? 'Connected' : 'Disconnected'}
            </span>
          </div>
          
          {/* Refresh Button */}
          <button
            onClick={fetchInitialData}
            disabled={loading}
            style={{
              padding: '8px 16px',
              border: '1px solid #007bff',
              background: loading ? '#f0f0f0' : 'white',
              color: loading ? '#999' : '#007bff',
              borderRadius: '4px',
              cursor: loading ? 'not-allowed' : 'pointer',
              fontSize: '14px'
            }}
          >
            {loading ? '🔄 Loading...' : '🔄 Refresh'}
          </button>
        </div>
      </div>

      {/* View Selector */}
      <div style={{ marginBottom: '20px', display: 'flex', gap: '10px' }}>
        {[
          { id: 'overview', label: 'Overview', icon: '📊' },
          { id: 'traces', label: 'Traces', icon: '🔍' },
          { id: 'metrics', label: 'Metrics', icon: '📈' },
          { id: 'health', label: 'Health', icon: '🏥' }
        ].map(view => (
          <button
            key={view.id}
            onClick={() => setActiveView(view.id)}
            style={{
              padding: '10px 20px',
              border: '1px solid #ddd',
              background: activeView === view.id ? '#007bff' : 'white',
              color: activeView === view.id ? 'white' : '#333',
              borderRadius: '4px',
              cursor: 'pointer',
              fontSize: '14px',
              display: 'flex',
              alignItems: 'center',
              gap: '8px'
            }}
          >
            <span>{view.icon}</span>
            {view.label}
          </button>
        ))}
      </div>

      {/* Error Display */}
      {error && (
        <div style={{
          background: '#ffe6e6',
          border: '1px solid #ff9999',
          borderRadius: '4px',
          padding: '12px',
          marginBottom: '20px',
          color: '#cc0000'
        }}>
          <strong>Error:</strong> {error}
        </div>
      )}

      {/* Overview Tab */}
      {activeView === 'overview' && (
        <div>
          {/* System Health Summary */}
          {systemHealth && (
            <div style={{
              background: 'white',
              borderRadius: '8px',
              padding: '20px',
              marginBottom: '20px',
              boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
            }}>
              <h3 style={{ margin: '0 0 15px 0' }}>System Health</h3>
              
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '15px' }}>
                <div style={{ textAlign: 'center' }}>
                  <div style={{
                    fontSize: '24px',
                    fontWeight: 'bold',
                    color: getStatusColor(systemHealth.overall_status),
                    marginBottom: '5px'
                  }}>
                    {systemHealth.overall_status.toUpperCase()}
                  </div>
                  <div style={{ fontSize: '14px', color: '#666' }}>Overall Status</div>
                </div>
                
                <div style={{ textAlign: 'center' }}>
                  <div style={{ fontSize: '24px', fontWeight: 'bold', marginBottom: '5px' }}>
                    {systemHealth.metrics.active_traces}
                  </div>
                  <div style={{ fontSize: '14px', color: '#666' }}>Active Traces</div>
                </div>
                
                <div style={{ textAlign: 'center' }}>
                  <div style={{ fontSize: '24px', fontWeight: 'bold', marginBottom: '5px' }}>
                    {(systemHealth.metrics.error_rate * 100).toFixed(2)}%
                  </div>
                  <div style={{ fontSize: '14px', color: '#666' }}>Error Rate</div>
                </div>
                
                <div style={{ textAlign: 'center' }}>
                  <div style={{ fontSize: '24px', fontWeight: 'bold', marginBottom: '5px' }}>
                    {systemHealth.metrics.response_time_p95.toFixed(0)}ms
                  </div>
                  <div style={{ fontSize: '14px', color: '#666' }}>P95 Response Time</div>
                </div>
              </div>
            </div>
          )}

          {/* Real-time Charts */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(400px, 1fr))', gap: '20px' }}>
            {/* Response Time Chart */}
            <div style={{
              background: 'white',
              borderRadius: '8px',
              padding: '20px',
              boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
            }}>
              <h4 style={{ margin: '0 0 15px 0' }}>Response Time</h4>
              <div style={{ height: '300px' }}>
                <Line data={responseTimeData} options={chartOptions} />
              </div>
            </div>

            {/* Error Rate Chart */}
            <div style={{
              background: 'white',
              borderRadius: '8px',
              padding: '20px',
              boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
            }}>
              <h4 style={{ margin: '0 0 15px 0' }}>Error Rate</h4>
              <div style={{ height: '300px' }}>
                <Line data={errorRateData} options={chartOptions} />
              </div>
            </div>

            {/* Throughput Chart */}
            <div style={{
              background: 'white',
              borderRadius: '8px',
              padding: '20px',
              boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
            }}>
              <h4 style={{ margin: '0 0 15px 0' }}>Throughput</h4>
              <div style={{ height: '300px' }}>
                <Line data={throughputData} options={chartOptions} />
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Traces Tab */}
      {activeView === 'traces' && (
        <div style={{
          background: 'white',
          borderRadius: '8px',
          padding: '20px',
          boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
        }}>
          <h3 style={{ margin: '0 0 15px 0' }}>Recent Traces</h3>
          
          {traces.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '40px', color: '#666' }}>
              No traces available
            </div>
          ) : (
            <div style={{ display: 'grid', gap: '10px' }}>
              {traces.slice(0, 20).map((trace, index) => (
                <div
                  key={trace.trace_id}
                  style={{
                    border: '1px solid #ddd',
                    borderRadius: '4px',
                    padding: '12px',
                    background: '#f9f9f9'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                    <div>
                      <strong>{trace.operation_name}</strong>
                      <span style={{ marginLeft: '10px', color: '#666', fontSize: '14px' }}>
                        {trace.service_name}
                      </span>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                      <span style={{
                        padding: '2px 8px',
                        borderRadius: '12px',
                        fontSize: '12px',
                        fontWeight: 'bold',
                        color: 'white',
                        background: getStatusColor(trace.status)
                      }}>
                        {trace.status.toUpperCase()}
                      </span>
                      <span style={{ fontSize: '14px', color: '#666' }}>
                        {formatDuration(trace.duration)}
                      </span>
                    </div>
                  </div>
                  
                  <div style={{ fontSize: '12px', color: '#666' }}>
                    <div>Trace ID: {trace.trace_id}</div>
                    <div>Started: {new Date(trace.start_time).toLocaleString()}</div>
                  </div>
                  
                  {Object.keys(trace.tags).length > 0 && (
                    <div style={{ marginTop: '8px' }}>
                      <div style={{ fontSize: '12px', fontWeight: 'bold', marginBottom: '4px' }}>Tags:</div>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px' }}>
                        {Object.entries(trace.tags).map(([key, value]) => (
                          <span
                            key={key}
                            style={{
                              background: '#e9ecef',
                              padding: '2px 6px',
                              borderRadius: '4px',
                              fontSize: '11px'
                            }}
                          >
                            {key}: {value}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Metrics Tab */}
      {activeView === 'metrics' && (
        <div style={{
          background: 'white',
          borderRadius: '8px',
          padding: '20px',
          boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
        }}>
          <h3 style={{ margin: '0 0 15px 0' }}>System Metrics</h3>
          
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '20px' }}>
            {/* Response Time Chart */}
            <div>
              <h4 style={{ margin: '0 0 10px 0' }}>Response Time Trend</h4>
              <div style={{ height: '250px' }}>
                <Line data={responseTimeData} options={chartOptions} />
              </div>
            </div>

            {/* Error Rate Chart */}
            <div>
              <h4 style={{ margin: '0 0 10px 0' }}>Error Rate Trend</h4>
              <div style={{ height: '250px' }}>
                <Line data={errorRateData} options={chartOptions} />
              </div>
            </div>

            {/* Throughput Chart */}
            <div>
              <h4 style={{ margin: '0 0 10px 0' }}>Throughput Trend</h4>
              <div style={{ height: '250px' }}>
                <Line data={throughputData} options={chartOptions} />
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Health Tab */}
      {activeView === 'health' && systemHealth && (
        <div>
          {/* Component Health */}
          <div style={{
            background: 'white',
            borderRadius: '8px',
            padding: '20px',
            marginBottom: '20px',
            boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
          }}>
            <h3 style={{ margin: '0 0 15px 0' }}>Component Health</h3>
            
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))', gap: '15px' }}>
              {Object.entries(systemHealth.components).map(([component, health]) => (
                <div
                  key={component}
                  style={{
                    border: '1px solid #ddd',
                    borderRadius: '4px',
                    padding: '15px',
                    background: '#f9f9f9'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                    <strong>{component}</strong>
                    <span style={{
                      padding: '4px 8px',
                      borderRadius: '12px',
                      fontSize: '12px',
                      fontWeight: 'bold',
                      color: 'white',
                      background: getStatusColor(health.status)
                    }}>
                      {health.status.toUpperCase()}
                    </span>
                  </div>
                  
                  <div style={{ fontSize: '12px', color: '#666' }}>
                    Last Check: {new Date(health.last_check).toLocaleString()}
                  </div>
                  
                  {health.details && (
                    <div style={{ fontSize: '12px', color: '#666', marginTop: '4px' }}>
                      {health.details}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* System Metrics */}
          <div style={{
            background: 'white',
            borderRadius: '8px',
            padding: '20px',
            boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
          }}>
            <h3 style={{ margin: '0 0 15px 0' }}>System Resources</h3>
            
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '20px' }}>
              {[
                { label: 'CPU Usage', value: systemHealth.metrics.cpu_usage, unit: '%', max: 100 },
                { label: 'Memory Usage', value: systemHealth.metrics.memory_usage, unit: '%', max: 100 },
                { label: 'Disk Usage', value: systemHealth.metrics.disk_usage, unit: '%', max: 100 },
                { label: 'Network I/O', value: systemHealth.metrics.network_io, unit: 'MB/s', max: null }
              ].map((metric, index) => (
                <div key={index} style={{ textAlign: 'center' }}>
                  <div style={{ fontSize: '24px', fontWeight: 'bold', marginBottom: '5px' }}>
                    {metric.value.toFixed(1)}{metric.unit}
                  </div>
                  <div style={{ fontSize: '14px', color: '#666', marginBottom: '10px' }}>
                    {metric.label}
                  </div>
                  {metric.max && (
                    <div style={{
                      width: '100%',
                      height: '8px',
                      background: '#e9ecef',
                      borderRadius: '4px',
                      overflow: 'hidden'
                    }}>
                      <div style={{
                        width: `${(metric.value / metric.max) * 100}%`,
                        height: '100%',
                        background: metric.value > 80 ? '#dc3545' : metric.value > 60 ? '#ffc107' : '#28a745',
                        transition: 'width 0.3s ease'
                      }} />
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      <style jsx>{`
        @keyframes pulse {
          0% { opacity: 1; }
          50% { opacity: 0.5; }
          100% { opacity: 1; }
        }
      `}</style>
    </div>
  );
};

export default RealTimeDashboard;