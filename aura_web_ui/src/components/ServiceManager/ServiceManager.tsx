import React from 'react';
import LoadingIndicator from '../LoadingIndicator';
import ErrorMessage from '../ErrorMessage';
import ServiceCard from './ServiceCard';
import AccessibleModal from './components/AccessibleModal';
import { useServiceManager } from './hooks/useServiceManager';
import { useErrorHandler } from './hooks/useErrorHandler';
import { ServiceManagerProps } from './types';
import { sanitizeLogLines } from './utils/validation';

const ServiceManager: React.FC<ServiceManagerProps> = ({
  refreshInterval = 10000,
}) => {
  const {
    services,
    selectedService,
    setSelectedService,
    loading,
    error,
    setError,
    actionLoading,
    logs,
    showLogs,
    setShowLogs,
    serviceStats,
    fetchServices,
    executeServiceAction,
    fetchServiceLogs,
  } = useServiceManager({ refreshInterval });

  const { errors, addError, removeError } = useErrorHandler();

  const handleServiceSelect = (serviceName: string) => {
    setSelectedService(selectedService === serviceName ? null : serviceName);
  };

  const handleServiceAction = async (serviceName: string, action: string) => {
    try {
      await executeServiceAction(serviceName, action);
    } catch (err) {
      addError(err instanceof Error ? err : new Error('Action failed'), {
        service: serviceName,
        action,
      });
    }
  };

  const handleShowLogs = async (serviceName: string) => {
    try {
      await fetchServiceLogs(serviceName);
      setShowLogs(serviceName);
    } catch (err) {
      addError(err instanceof Error ? err : new Error('Failed to fetch logs'), {
        service: serviceName,
      });
    }
  };

  if (loading && services.length === 0) {
    return (
      <div className="service-manager" role="main" aria-label="Service Manager">
        <LoadingIndicator message="Loading service information..." />
      </div>
    );
  }

  return (
    <div className="service-manager" role="main" aria-label="Service Manager">
      <div className="service-manager-header">
        <h2>Service Management</h2>
        <div className="header-actions">
          <button 
            onClick={fetchServices} 
            className="btn btn-secondary"
            disabled={loading}
            aria-label="Refresh service information"
          >
            {loading ? 'Refreshing...' : 'Refresh'}
          </button>
        </div>
      </div>

      {/* Display errors */}
      {error && (
        <ErrorMessage
          message={error}
          severity="error"
          onDismiss={() => setError(null)}
        />
      )}

      {errors.map((errorInfo, index) => (
        <ErrorMessage
          key={`${errorInfo.timestamp.getTime()}-${index}`}
          message={errorInfo.message}
          severity="error"
          onDismiss={() => removeError(errorInfo)}
        />
      ))}

      <div className="services-overview">
        <div className="overview-stats" role="region" aria-label="Service Statistics">
          <div className="stat-card">
            <div className="stat-value" aria-label={`${serviceStats.healthy} healthy services`}>
              {serviceStats.healthy}
            </div>
            <div className="stat-label">Healthy</div>
          </div>
          
          <div className="stat-card">
            <div className="stat-value" aria-label={`${serviceStats.degraded} degraded services`}>
              {serviceStats.degraded}
            </div>
            <div className="stat-label">Degraded</div>
          </div>
          
          <div className="stat-card">
            <div className="stat-value" aria-label={`${serviceStats.unhealthy} unhealthy services`}>
              {serviceStats.unhealthy}
            </div>
            <div className="stat-label">Unhealthy</div>
          </div>
          
          <div className="stat-card">
            <div className="stat-value" aria-label={`${serviceStats.stopped} stopped services`}>
              {serviceStats.stopped}
            </div>
            <div className="stat-label">Stopped</div>
          </div>
        </div>
      </div>

      <div className="services-grid" role="region" aria-label="Service List">
        {services.map((service) => (
          <ServiceCard
            key={service.name}
            service={service}
            isSelected={selectedService === service.name}
            onSelect={handleServiceSelect}
            onAction={handleServiceAction}
            actionLoading={actionLoading}
            onShowLogs={handleShowLogs}
          />
        ))}
      </div>

      {services.length === 0 && !loading && (
        <div className="no-services" role="region" aria-label="No services found">
          <div className="no-services-content">
            <h3>No Services Found</h3>
            <p>No AURA services are currently running or accessible.</p>
            <button 
              className="btn btn-primary" 
              onClick={fetchServices}
              aria-label="Retry loading services"
            >
              Retry
            </button>
          </div>
        </div>
      )}

      {/* Logs Modal */}
      <AccessibleModal
        isOpen={!!showLogs}
        onClose={() => setShowLogs(null)}
        title={`Logs: ${showLogs || ''}`}
      >
        <div className="logs-content">
          {showLogs && logs[showLogs] ? (
            <div className="logs-container" role="log" aria-live="polite">
              {sanitizeLogLines(logs[showLogs]).map((line, index) => (
                <div key={index} className="log-line">
                  {line}
                </div>
              ))}
            </div>
          ) : (
            <LoadingIndicator message="Loading logs..." />
          )}
        </div>
        
        <div className="logs-modal-actions">
          <button 
            className="btn btn-secondary"
            onClick={() => showLogs && fetchServiceLogs(showLogs)}
            disabled={!showLogs}
          >
            Refresh Logs
          </button>
          <button 
            className="btn btn-primary"
            onClick={() => setShowLogs(null)}
          >
            Close
          </button>
        </div>
      </AccessibleModal>
    </div>
  );
};

export default ServiceManager;