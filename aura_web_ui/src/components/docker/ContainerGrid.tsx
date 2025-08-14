import React, { useState, useEffect } from 'react';
import ContainerCard from './ContainerCard';
import ContainerFilters from './ContainerFilters';
import './ContainerGrid.css';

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

interface ContainerFilters {
  status: string;
  serviceType: string;
  showAuraOnly: boolean;
  searchTerm: string;
}

const ContainerGrid: React.FC = () => {
  const [containers, setContainers] = useState<Container[]>([]);
  const [filteredContainers, setFilteredContainers] = useState<Container[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filters, setFilters] = useState<ContainerFilters>({
    status: 'all',
    serviceType: 'all',
    showAuraOnly: false,
    searchTerm: ''
  });

  const fetchContainers = async () => {
    try {
      const response = await fetch('/v1/docker/containers?all=true');
      if (response.ok) {
        const data = await response.json();
        setContainers(data.containers || []);
      } else {
        throw new Error('Failed to fetch containers');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  const applyFilters = () => {
    let filtered = containers;

    // Status filter
    if (filters.status !== 'all') {
      filtered = filtered.filter(container => container.status === filters.status);
    }

    // Service type filter
    if (filters.serviceType !== 'all') {
      filtered = filtered.filter(container => container.service_type === filters.serviceType);
    }

    // AURA services only
    if (filters.showAuraOnly) {
      filtered = filtered.filter(container => container.is_aura_service);
    }

    // Search term
    if (filters.searchTerm) {
      const searchLower = filters.searchTerm.toLowerCase();
      filtered = filtered.filter(container =>
        container.name.toLowerCase().includes(searchLower) ||
        container.image.toLowerCase().includes(searchLower) ||
        (container.service_type && container.service_type.toLowerCase().includes(searchLower))
      );
    }

    setFilteredContainers(filtered);
  };

  const handleContainerOperation = async (containerId: string, operation: 'start' | 'stop' | 'restart') => {
    try {
      const response = await fetch(`/v1/docker/containers/${containerId}/${operation}`, {
        method: 'POST',
      });
      
      if (response.ok) {
        // Refresh containers after operation
        await fetchContainers();
      } else {
        const errorData = await response.json();
        throw new Error(errorData.detail || `Failed to ${operation} container`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
      // Clear error after 5 seconds
      setTimeout(() => setError(null), 5000);
    }
  };

  useEffect(() => {
    fetchContainers();
    const interval = setInterval(fetchContainers, 10000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    applyFilters();
  }, [containers, filters]);

  if (loading) {
    return (
      <div className="container-grid loading">
        <div className="loading-spinner"></div>
        <p>Loading containers...</p>
      </div>
    );
  }

  return (
    <div className="container-grid">
      {error && (
        <div className="error-message">
          <span className="error-icon">⚠️</span>
          <span>{error}</span>
          <button onClick={() => setError(null)} className="error-close">✕</button>
        </div>
      )}

      <ContainerFilters 
        filters={filters} 
        onFiltersChange={setFilters}
        containers={containers}
      />

      <div className="container-grid-header">
        <h3>
          Containers ({filteredContainers.length})
          {filters.showAuraOnly && ' - AURA Services Only'}
        </h3>
        <button onClick={fetchContainers} className="refresh-btn" disabled={loading}>
          🔄 Refresh
        </button>
      </div>

      {filteredContainers.length === 0 ? (
        <div className="no-containers">
          <div className="no-containers-icon">🐳</div>
          <h3>No containers found</h3>
          <p>
            {containers.length === 0 
              ? 'No containers are currently available.'
              : 'No containers match the current filters.'
            }
          </p>
          {containers.length > 0 && (
            <button 
              onClick={() => setFilters({
                status: 'all',
                serviceType: 'all',
                showAuraOnly: false,
                searchTerm: ''
              })}
              className="clear-filters-btn"
            >
              Clear Filters
            </button>
          )}
        </div>
      ) : (
        <div className="containers-grid">
          {filteredContainers.map((container) => (
            <ContainerCard
              key={container.id}
              container={container}
              onOperation={handleContainerOperation}
            />
          ))}
        </div>
      )}
    </div>
  );
};

export default ContainerGrid;