import React from 'react';
import { ServiceInfo, ServiceAction } from './types';
import ServiceMetrics from './ServiceMetrics';
import ServiceActions from './ServiceActions';

interface ServiceCardProps {
  service: ServiceInfo;
  isSelected: boolean;
  onSelect: (serviceName: string) => void;
  onAction: (serviceName: string, action: string) => Promise<void>;
  actionLoading: string | null;
  onShowLogs: (serviceName: string) => void;
}

const ServiceCard: React.FC<ServiceCardProps> = ({
  service,
  isSelected,
  onSelect,
  onAction,
  actionLoading,
  onShowLogs,
}) => {
  const getStatusColor = (status: string) => {
    const statusColors = {
      healthy: '#4CAF50',
      degraded: '#FF9800',
      unhealthy: '#F44336',
      stopped: '#9E9E9E',
    } as const;
    return statusColors[status as keyof typeof statusColors] || '#9E9E9E';
  };

  const getStatusIcon = (status: string) => {
    const statusIcons = {
      healthy: '✅',
      degraded: '⚠️',
      unhealthy: '❌',
      stopped: '⏹️',
    } as const;
    return statusIcons[status as keyof typeof statusIcons] || '❓';
  };

  return (
    <div 
      className={`service-card ${isSelected ? 'selected' : ''}`}
      onClick={() => onSelect(service.name)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onSelect(service.name);
        }
      }}
      aria-expanded={isSelected}
      aria-label={`Service ${service.name}, status: ${service.status}`}
    >
      <div className="service-card-header">
        <div className="service-info">
          <div className="service-name">{service.name}</div>
          <div 
            className="service-status"
            style={{ color: getStatusColor(service.status) }}
          >
            {getStatusIcon(service.status)} {service.status}
          </div>
        </div>
        
        {service.version && (
          <div className="service-version">v{service.version}</div>
        )}
      </div>

      <ServiceMetrics service={service} />

      {isSelected && (
        <ServiceActions
          service={service}
          onAction={onAction}
          actionLoading={actionLoading}
          onShowLogs={onShowLogs}
        />
      )}
    </div>
  );
};

export default ServiceCard;