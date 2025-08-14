
import React, { useState, useEffect, useCallback } from 'react';

// Define interfaces for the health data
interface ServiceStatus {
    name: string;
    status: 'healthy' | 'degraded' | 'failed' | 'recovering';
    last_check: string;
    response_time?: number;
    error_details?: string;
    recovery_in_progress?: boolean;
    dependencies?: string[];
}

interface SystemStatus {
    total_services: number;
    healthy_services: number;
    failed_services: number;
    degraded_services: number;
    services: { [key: string]: ServiceStatus };
}

const HealthDashboard: React.FC = () => {
    const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [ws, setWs] = useState<WebSocket | null>(null);
    const [recoveryStatus, setRecoveryStatus] = useState<{ [key: string]: RecoveryStatus }>({});
    const handleRecover = async (serviceName: string) => {
        try {
            const response = await fetch(`/api/v1/services/${serviceName}/recover`, {
                method: 'POST',
            });
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            // Optionally, you can update the UI to show that recovery is in progress
        } catch (e) {
            if (e instanceof Error) {
                setError(e.message);
            } else {
                setError('An unknown error occurred while trying to recover the service.');
            }
        }
    };

    const fetchSystemStatus = useCallback(async () => {
        try {
            const response = await fetch('/api/v1/status');
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data: SystemStatus = await response.json();
            const serviceNames = Object.keys(data.services);
            for (const serviceName of serviceNames) {
                try {
                    const recoveryResponse = await fetch(`/api/v1/recovery/${serviceName}/status`);
                    if (recoveryResponse.ok) {
                        const recoveryData = await recoveryResponse.json();
                        data.services[serviceName].recovery_status = recoveryData.recovery_status;
                    }
                } catch (e) {
                    console.error(`Failed to fetch recovery status for ${serviceName}`, e);
                }
            }
            setSystemStatus(data);
        } catch (e) {
            if (e instanceof Error) {
                setError(e.message);
            } else {
                setError('An unknown error occurred.');
            }
        } finally {
            setIsLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchSystemStatus();
        const interval = setInterval(fetchSystemStatus, 5000); // Poll every 5 seconds

        const websocket = new WebSocket(`ws://${window.location.host}/ws/health`);
        setWs(websocket);

        websocket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.type === 'health_update') {
                setSystemStatus(prevStatus => {
                    if (!prevStatus) return null;
                    const newServices = { ...prevStatus.services };
                    newServices[data.service_name] = {
                        ...newServices[data.service_name],
                        ...data.status,
                        name: data.service_name,
                    };
                    return { ...prevStatus, services: newServices };
                });
            }
        };

        return () => {
            clearInterval(interval);
            websocket.close();
        };
    }, [fetchSystemStatus]);

    if (isLoading) {
        return <div>Loading...</div>;
    }

    if (error) {
        return <div>Error: {error}</div>;
    }

    if (!systemStatus) {
        return <div>No system status data available.</div>;
    }

    return (
        <div className="health-dashboard">
            <h1>AURA Health Status</h1>
            <div className="system-summary">
                <p>Total Services: {systemStatus.total_services}</p>
                <p>Healthy: {systemStatus.healthy_services}</p>
                <p>Degraded: {systemStatus.degraded_services}</p>
                <p>Failed: {systemStatus.failed_services}</p>
            </div>
            <div className="service-grid">
                {Object.values(systemStatus.services).map(service => (
                    <div key={service.name} className={`service-card ${service.status}`}>
                        <h2>{service.name}</h2>
                        <p>Status: {service.status}</p>
                        <p>Last Check: {new Date(service.last_check).toLocaleTimeString()}</p>
                        {service.response_time && <p>Response Time: {service.response_time.toFixed(2)}ms</p>}
                        {service.error_details && <p className="error-details">Error: {service.error_details}</p>}
                        {service.recovery_status && (
                            <div className="recovery-status">
                                <h4>Recovery Status</h4>
                                <p>Active: {service.recovery_status.active_recovery ? 'Yes' : 'No'}</p>
                                <p>In Backoff: {service.recovery_status.in_backoff ? 'Yes' : 'No'}</p>
                                {service.recovery_status.in_backoff && <p>Backoff Remaining: {service.recovery_status.backoff_remaining.toFixed(0)}s</p>}
                                <p>Attempts: {service.recovery_status.total_attempts}</p>
                                <p>Successful: {service.recovery_status.successful_attempts}</p>
                            </div>
                        )}
                        {service.status === 'failed' && (
                            <button onClick={() => handleRecover(service.name)}>Recover</button>
                        )}
                        {service.recovery_in_progress && <p>Recovery in progress...</p>}
                        {service.dependencies && service.dependencies.length > 0 && (
                            <div className="dependencies">
                                <h3>Dependencies:</h3>
                                <ul>
                                    {service.dependencies.map(dep => <li key={dep}>{dep}</li>)}
                                </ul>
                            </div>
                        )}
                    </div>
                ))}
            </div>
        </div>
    );
};

export default HealthDashboard;
