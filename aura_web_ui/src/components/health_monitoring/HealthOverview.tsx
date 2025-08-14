
import React, { useState, useEffect } from 'react';
import ServiceHealthCard from './ServiceHealthCard';
import { HealthOverviewData, ServiceStatusEnum, HealthStatus, AuraNode } from '../../types/health-monitoring';

interface HealthOverviewProps {
  data?: HealthOverviewData;
  onRefresh?: () => void;
  onViewServiceDetails?: (serviceName: string) => void;
  onTriggerRecovery?: (serviceName: string) => void;
}

const HealthOverview: React.FC<HealthOverviewProps> = ({ 
  data, 
  onRefresh, 
  onViewServiceDetails, 
  onTriggerRecovery 
}) => {
  const [lastUpdate, setLastUpdate] = useState<Date>(new Date());
  const [autoRefresh, setAutoRefresh] = useState<boolean>(true);

  useEffect(() => {
    if (autoRefresh && onRefresh) {
      const interval = setInterval(() => {
        onRefresh();
        setLastUpdate(new Date());
      }, 30000); // Refresh every 30 seconds

      return () => clearInterval(interval);
    }
  }, [autoRefresh, onRefresh]);

  const getSystemStatusColor = (status: ServiceStatusEnum): string => {
    switch (status) {
      case ServiceStatusEnum.HEALTHY:
        return 'text-green-600 bg-green-100';
      case ServiceStatusEnum.DEGRADED:
        return 'text-yellow-600 bg-yellow-100';
      case ServiceStatusEnum.FAILED:
        return 'text-red-600 bg-red-100';
      case ServiceStatusEnum.RECOVERING:
        return 'text-blue-600 bg-blue-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const getSystemStatusIcon = (status: ServiceStatusEnum): string => {
    switch (status) {
      case ServiceStatusEnum.HEALTHY:
        return '✓';
      case ServiceStatusEnum.DEGRADED:
        return '⚠';
      case ServiceStatusEnum.FAILED:
        return '✗';
      case ServiceStatusEnum.RECOVERING:
        return '↻';
      default:
        return '?';
    }
  };

  if (!data) {
    return (
      <div className="bg-gray-100 p-6 rounded-lg shadow-inner">
        <div className="flex items-center justify-center h-64">
          <div className="text-center">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500 mx-auto mb-4"></div>
            <p className="text-gray-600">Loading health overview...</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-gray-100 p-6 rounded-lg shadow-inner">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center space-x-4">
          <h2 className="text-2xl font-bold text-gray-800">System Health Overview</h2>
          <div className={`px-3 py-1 rounded-full text-sm font-medium ${getSystemStatusColor(data.system_status)}`}>
            {getSystemStatusIcon(data.system_status)} {data.system_status.charAt(0).toUpperCase() + data.system_status.slice(1)}
          </div>
        </div>
        <div className="flex items-center space-x-3">
          <div className="text-sm text-gray-600">
            Last updated: {lastUpdate.toLocaleTimeString()}
          </div>
          <label className="flex items-center space-x-2">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="rounded"
            />
            <span className="text-sm text-gray-600">Auto-refresh</span>
          </label>
          {onRefresh && (
            <button
              onClick={() => {
                onRefresh();
                setLastUpdate(new Date());
              }}
              className="px-3 py-1 bg-blue-500 text-white rounded text-sm hover:bg-blue-600 transition-colors"
            >
              Refresh
            </button>
          )}
        </div>
      </div>

      {/* Service Statistics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="bg-white p-4 rounded-lg text-center shadow-sm">
          <p className="text-3xl font-bold text-gray-800">{data.total_services}</p>
          <p className="text-gray-600 text-sm">Total Services</p>
        </div>
        <div className="bg-green-50 p-4 rounded-lg text-center shadow-sm">
          <p className="text-3xl font-bold text-green-700">{data.healthy_services}</p>
          <p className="text-green-600 text-sm">Healthy</p>
        </div>
        <div className="bg-yellow-50 p-4 rounded-lg text-center shadow-sm">
          <p className="text-3xl font-bold text-yellow-700">{data.degraded_services}</p>
          <p className="text-yellow-600 text-sm">Degraded</p>
        </div>
        <div className="bg-red-50 p-4 rounded-lg text-center shadow-sm">
          <p className="text-3xl font-bold text-red-700">{data.failed_services}</p>
          <p className="text-red-600 text-sm">Failed</p>
        </div>
      </div>

      {/* Node Statistics */}
      {data.nodes && data.nodes.length > 0 && (
        <div className="mb-6">
          <h3 className="text-lg font-semibold mb-3 text-gray-800">Distributed Nodes</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-green-50 p-4 rounded-lg text-center shadow-sm">
              <p className="text-2xl font-bold text-green-700">
                {data.nodes.filter(node => node.health_status === ServiceStatusEnum.HEALTHY).length}
              </p>
              <p className="text-green-600 text-sm">Healthy Nodes</p>
            </div>
            <div className="bg-yellow-50 p-4 rounded-lg text-center shadow-sm">
              <p className="text-2xl font-bold text-yellow-700">
                {data.nodes.filter(node => node.health_status === ServiceStatusEnum.DEGRADED).length}
              </p>
              <p className="text-yellow-600 text-sm">Degraded Nodes</p>
            </div>
            <div className="bg-red-50 p-4 rounded-lg text-center shadow-sm">
              <p className="text-2xl font-bold text-red-700">
                {data.nodes.filter(node => node.health_status === ServiceStatusEnum.FAILED).length}
              </p>
              <p className="text-red-600 text-sm">Failed Nodes</p>
            </div>
          </div>
        </div>
      )}

      {/* Service Details */}
      <div className="mb-6">
        <h3 className="text-lg font-semibold mb-3 text-gray-800">Service Status</h3>
        {data.services.length === 0 ? (
          <div className="bg-white p-8 rounded-lg text-center shadow-sm">
            <p className="text-gray-600">No services discovered yet.</p>
            <p className="text-sm text-gray-500 mt-2">Services will appear here once health monitoring is active.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
            {data.services.map(service => (
              <ServiceHealthCard
                key={service.service_name}
                healthStatus={service}
                onViewDetails={onViewServiceDetails}
                onTriggerRecovery={onTriggerRecovery}
              />
            ))}
          </div>
        )}
      </div>

      {/* Node Details */}
      {data.nodes && data.nodes.length > 0 && (
        <div>
          <h3 className="text-lg font-semibold mb-3 text-gray-800">Node Details</h3>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {data.nodes.map(node => {
              // Convert node to HealthStatus format for ServiceHealthCard
              const nodeHealthStatus: HealthStatus = {
                service_name: `Node: ${node.node_id.substring(0, 8)}... (${node.address})`,
                status: node.health_status,
                last_check: node.last_heartbeat,
                response_time: 0, // Nodes don't have response time
                metrics: {
                  node_type: node.node_type,
                  cpu_cores: node.resource_capacity?.cpu_cores || 'N/A',
                  memory_gb: node.resource_capacity?.memory_gb || 'N/A',
                  current_load: `${(node.current_load * 100).toFixed(1)}%`,
                  capabilities: node.capabilities.join(', ') || 'None',
                  services: node.services ? Object.keys(node.services).length : 0
                }
              };

              return (
                <ServiceHealthCard
                  key={node.node_id}
                  healthStatus={nodeHealthStatus}
                  onViewDetails={onViewServiceDetails}
                />
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};

export default HealthOverview;
