
import React from 'react';
import { HealthStatus, ServiceStatusEnum, RecoveryProgress } from '../../types/health-monitoring';

interface ServiceHealthCardProps {
  healthStatus: HealthStatus;
  recoveryProgress?: RecoveryProgress;
  onViewDetails?: (serviceName: string) => void;
  onTriggerRecovery?: (serviceName: string) => void;
}

const ServiceHealthCard: React.FC<ServiceHealthCardProps> = ({ 
  healthStatus, 
  recoveryProgress, 
  onViewDetails, 
  onTriggerRecovery 
}) => {
  const getStatusColor = (status: ServiceStatusEnum): string => {
    switch (status) {
      case ServiceStatusEnum.HEALTHY:
        return 'bg-green-500 text-white';
      case ServiceStatusEnum.DEGRADED:
        return 'bg-yellow-500 text-white';
      case ServiceStatusEnum.FAILED:
        return 'bg-red-500 text-white';
      case ServiceStatusEnum.RECOVERING:
        return 'bg-blue-500 text-white';
      case ServiceStatusEnum.UNKNOWN:
      default:
        return 'bg-gray-500 text-white';
    }
  };

  const getStatusIcon = (status: ServiceStatusEnum): string => {
    switch (status) {
      case ServiceStatusEnum.HEALTHY:
        return '✓';
      case ServiceStatusEnum.DEGRADED:
        return '⚠';
      case ServiceStatusEnum.FAILED:
        return '✗';
      case ServiceStatusEnum.RECOVERING:
        return '↻';
      case ServiceStatusEnum.UNKNOWN:
      default:
        return '?';
    }
  };

  const formatResponseTime = (responseTime: number): string => {
    if (responseTime < 1) {
      return `${Math.round(responseTime * 1000)}ms`;
    }
    return `${responseTime.toFixed(2)}s`;
  };

  return (
    <div className="bg-white shadow-md rounded-lg p-4 mb-4 border-l-4 border-l-blue-500">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center space-x-2">
          <h3 className="text-lg font-semibold text-gray-800">{healthStatus.service_name}</h3>
          {healthStatus.distributed_nodes && healthStatus.distributed_nodes.length > 0 && (
            <span className="text-xs bg-gray-200 text-gray-600 px-2 py-1 rounded">
              {healthStatus.distributed_nodes.length} nodes
            </span>
          )}
        </div>
        <div className="flex items-center space-x-2">
          <span className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(healthStatus.status)}`}>
            {getStatusIcon(healthStatus.status)} {healthStatus.status.charAt(0).toUpperCase() + healthStatus.status.slice(1)}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 text-sm text-gray-600 mb-3">
        <div>
          <span className="font-medium">Last Check:</span>
          <div>{new Date(healthStatus.last_check).toLocaleString()}</div>
        </div>
        <div>
          <span className="font-medium">Response Time:</span>
          <div className={healthStatus.response_time > 5 ? 'text-red-600' : 'text-green-600'}>
            {formatResponseTime(healthStatus.response_time)}
          </div>
        </div>
      </div>

      {healthStatus.recovery_attempts && healthStatus.recovery_attempts > 0 && (
        <div className="mb-3 p-2 bg-yellow-50 border border-yellow-200 rounded">
          <span className="text-sm text-yellow-800">
            Recovery attempts: {healthStatus.recovery_attempts}
          </span>
        </div>
      )}

      {recoveryProgress && (
        <div className="mb-3 p-3 bg-blue-50 border border-blue-200 rounded">
          <div className="flex justify-between items-center mb-2">
            <span className="text-sm font-medium text-blue-800">
              Recovery in progress: {recoveryProgress.strategy}
            </span>
            <span className="text-sm text-blue-600">
              {recoveryProgress.attempts}/{recoveryProgress.max_attempts}
            </span>
          </div>
          <div className="w-full bg-blue-200 rounded-full h-2 mb-2">
            <div 
              className="bg-blue-600 h-2 rounded-full transition-all duration-300" 
              style={{ width: `${recoveryProgress.progress_percent}%` }}
            ></div>
          </div>
          <div className="text-xs text-blue-700">
            {recoveryProgress.current_step}
          </div>
        </div>
      )}

      {healthStatus.error_details && (
        <div className="mb-3 p-2 bg-red-50 border border-red-200 rounded">
          <span className="text-sm text-red-800 font-medium">Error:</span>
          <div className="text-sm text-red-700 mt-1">{healthStatus.error_details}</div>
        </div>
      )}

      {healthStatus.metrics && Object.keys(healthStatus.metrics).length > 0 && (
        <div className="mb-3">
          <span className="text-sm font-medium text-gray-700 mb-2 block">Key Metrics:</span>
          <div className="grid grid-cols-2 gap-2 text-xs">
            {Object.entries(healthStatus.metrics).slice(0, 4).map(([key, value]) => (
              <div key={key} className="flex justify-between bg-gray-50 px-2 py-1 rounded">
                <span className="text-gray-600">{key}:</span>
                <span className="font-medium text-gray-800">
                  {typeof value === 'number' ? value.toFixed(2) : String(value)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="flex space-x-2 pt-2 border-t border-gray-200">
        {onViewDetails && (
          <button
            onClick={() => onViewDetails(healthStatus.service_name)}
            className="flex-1 px-3 py-2 text-sm bg-gray-100 text-gray-700 rounded hover:bg-gray-200 transition-colors"
          >
            View Details
          </button>
        )}
        {onTriggerRecovery && healthStatus.status !== ServiceStatusEnum.HEALTHY && (
          <button
            onClick={() => onTriggerRecovery(healthStatus.service_name)}
            className="flex-1 px-3 py-2 text-sm bg-blue-500 text-white rounded hover:bg-blue-600 transition-colors"
            disabled={healthStatus.status === ServiceStatusEnum.RECOVERING}
          >
            {healthStatus.status === ServiceStatusEnum.RECOVERING ? 'Recovering...' : 'Trigger Recovery'}
          </button>
        )}
      </div>
    </div>
  );
};

export default ServiceHealthCard;
