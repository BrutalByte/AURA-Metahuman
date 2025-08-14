
import React, { useState, useEffect } from 'react';
import { ServiceMetrics as ServiceMetricsType } from '../../types/health-monitoring';

interface ServiceMetricsProps {
  serviceName: string;
  metrics: ServiceMetricsType;
  historicalData?: Array<{ timestamp: string; metrics: ServiceMetricsType }>;
  onRefresh?: (serviceName: string) => void;
}

const ServiceMetrics: React.FC<ServiceMetricsProps> = ({ 
  serviceName, 
  metrics, 
  historicalData, 
  onRefresh 
}) => {
  const [selectedTimeRange, setSelectedTimeRange] = useState<string>('1h');
  const [expandedMetrics, setExpandedMetrics] = useState<boolean>(false);

  const formatMetricValue = (value: number | string): string => {
    if (typeof value === 'number') {
      // Format numbers based on their magnitude
      if (value < 1) {
        return value.toFixed(3);
      } else if (value < 100) {
        return value.toFixed(2);
      } else {
        return Math.round(value).toString();
      }
    }
    return String(value);
  };

  const getMetricTrend = (metricKey: string): 'up' | 'down' | 'stable' => {
    if (!historicalData || historicalData.length < 2) return 'stable';
    
    const recent = historicalData.slice(-2);
    const current = recent[1]?.metrics[metricKey];
    const previous = recent[0]?.metrics[metricKey];
    
    if (typeof current === 'number' && typeof previous === 'number') {
      const change = ((current - previous) / previous) * 100;
      if (Math.abs(change) < 5) return 'stable';
      return change > 0 ? 'up' : 'down';
    }
    
    return 'stable';
  };

  const getTrendIcon = (trend: 'up' | 'down' | 'stable'): string => {
    switch (trend) {
      case 'up': return '↗';
      case 'down': return '↘';
      case 'stable': return '→';
    }
  };

  const getTrendColor = (trend: 'up' | 'down' | 'stable', metricKey: string): string => {
    // Some metrics are better when higher (like uptime), others when lower (like response_time)
    const lowerIsBetter = ['response_time', 'error_rate', 'memory_usage', 'cpu_usage'].includes(metricKey);
    
    switch (trend) {
      case 'up': return lowerIsBetter ? 'text-red-500' : 'text-green-500';
      case 'down': return lowerIsBetter ? 'text-green-500' : 'text-red-500';
      case 'stable': return 'text-gray-500';
    }
  };

  const getMetricCategory = (key: string): 'performance' | 'resource' | 'health' | 'other' => {
    if (['response_time', 'throughput', 'requests_per_second'].includes(key)) return 'performance';
    if (['cpu_usage', 'memory_usage', 'disk_usage', 'network_io'].includes(key)) return 'resource';
    if (['uptime', 'error_rate', 'success_rate', 'health_score'].includes(key)) return 'health';
    return 'other';
  };

  const getCategoryColor = (category: string): string => {
    switch (category) {
      case 'performance': return 'bg-blue-50 border-blue-200';
      case 'resource': return 'bg-green-50 border-green-200';
      case 'health': return 'bg-purple-50 border-purple-200';
      default: return 'bg-gray-50 border-gray-200';
    }
  };

  const groupedMetrics = Object.entries(metrics).reduce((acc, [key, value]) => {
    const category = getMetricCategory(key);
    if (!acc[category]) acc[category] = [];
    acc[category].push([key, value]);
    return acc;
  }, {} as Record<string, Array<[string, number | string]>>);

  return (
    <div className="bg-white shadow-md rounded-lg p-4 mb-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-800">Metrics for {serviceName}</h3>
        <div className="flex items-center space-x-2">
          <select
            value={selectedTimeRange}
            onChange={(e) => setSelectedTimeRange(e.target.value)}
            className="text-sm border border-gray-300 rounded px-2 py-1"
          >
            <option value="1h">Last Hour</option>
            <option value="6h">Last 6 Hours</option>
            <option value="24h">Last 24 Hours</option>
            <option value="7d">Last 7 Days</option>
          </select>
          {onRefresh && (
            <button
              onClick={() => onRefresh(serviceName)}
              className="px-3 py-1 bg-blue-500 text-white rounded text-sm hover:bg-blue-600 transition-colors"
            >
              Refresh
            </button>
          )}
        </div>
      </div>

      {/* Key Metrics Summary */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
        {Object.entries(metrics).slice(0, 4).map(([key, value]) => {
          const trend = getMetricTrend(key);
          return (
            <div key={key} className="bg-gray-50 p-3 rounded-lg text-center">
              <div className="text-xs text-gray-600 mb-1">{key.replace(/_/g, ' ').toUpperCase()}</div>
              <div className="flex items-center justify-center space-x-1">
                <span className="text-lg font-bold text-gray-800">
                  {formatMetricValue(value)}
                </span>
                <span className={`text-sm ${getTrendColor(trend, key)}`}>
                  {getTrendIcon(trend)}
                </span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Detailed Metrics */}
      <div className="mb-4">
        <button
          onClick={() => setExpandedMetrics(!expandedMetrics)}
          className="flex items-center space-x-2 text-sm text-blue-600 hover:text-blue-800"
        >
          <span>{expandedMetrics ? '▼' : '▶'}</span>
          <span>Detailed Metrics</span>
        </button>
      </div>

      {expandedMetrics && (
        <div className="space-y-4">
          {Object.entries(groupedMetrics).map(([category, categoryMetrics]) => (
            <div key={category} className={`p-3 rounded-lg border ${getCategoryColor(category)}`}>
              <h4 className="text-sm font-semibold text-gray-700 mb-2 capitalize">
                {category} Metrics
              </h4>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {categoryMetrics.map(([key, value]) => {
                  const trend = getMetricTrend(key);
                  return (
                    <div key={key} className="flex justify-between items-center py-1">
                      <span className="text-sm text-gray-600">{key.replace(/_/g, ' ')}:</span>
                      <div className="flex items-center space-x-1">
                        <span className="text-sm font-medium text-gray-800">
                          {formatMetricValue(value)}
                        </span>
                        <span className={`text-xs ${getTrendColor(trend, key)}`}>
                          {getTrendIcon(trend)}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Chart Placeholder */}
      <div className="mt-4 bg-gray-100 h-32 rounded-lg flex items-center justify-center text-gray-400 border-2 border-dashed border-gray-300">
        <div className="text-center">
          <div className="text-lg mb-1">📊</div>
          <div className="text-sm">Time Series Chart</div>
          <div className="text-xs">({selectedTimeRange} view)</div>
        </div>
      </div>

      {/* Historical Data Summary */}
      {historicalData && historicalData.length > 0 && (
        <div className="mt-4 p-3 bg-blue-50 rounded-lg">
          <div className="text-sm text-blue-800 font-medium mb-1">
            Historical Data Available
          </div>
          <div className="text-xs text-blue-600">
            {historicalData.length} data points over {selectedTimeRange}
          </div>
        </div>
      )}
    </div>
  );
};

export default ServiceMetrics;
