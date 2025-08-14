import React from 'react';
import './ContainerFilters.css';

interface Container {
  id: string;
  name: string;
  image: string;
  status: string;
  is_aura_service: boolean;
  service_type?: string;
}

interface ContainerFilters {
  status: string;
  serviceType: string;
  showAuraOnly: boolean;
  searchTerm: string;
}

interface ContainerFiltersProps {
  filters: ContainerFilters;
  onFiltersChange: (filters: ContainerFilters) => void;
  containers: Container[];
}

const ContainerFilters: React.FC<ContainerFiltersProps> = ({
  filters,
  onFiltersChange,
  containers
}) => {
  const handleFilterChange = (key: keyof ContainerFilters, value: any) => {
    onFiltersChange({
      ...filters,
      [key]: value
    });
  };

  const clearFilters = () => {
    onFiltersChange({
      status: 'all',
      serviceType: 'all',
      showAuraOnly: false,
      searchTerm: ''
    });
  };

  // Get unique statuses from containers
  const uniqueStatuses = Array.from(new Set(containers.map(c => c.status)));
  
  // Get unique service types from AURA services
  const uniqueServiceTypes = Array.from(
    new Set(
      containers
        .filter(c => c.is_aura_service && c.service_type)
        .map(c => c.service_type!)
    )
  );

  const hasActiveFilters = 
    filters.status !== 'all' || 
    filters.serviceType !== 'all' || 
    filters.showAuraOnly || 
    filters.searchTerm !== '';

  return (
    <div className="container-filters">
      <div className="filters-row">
        <div className="filter-group">
          <label htmlFor="search-input">Search:</label>
          <input
            id="search-input"
            type="text"
            placeholder="Search containers..."
            value={filters.searchTerm}
            onChange={(e) => handleFilterChange('searchTerm', e.target.value)}
            className="search-input"
          />
        </div>

        <div className="filter-group">
          <label htmlFor="status-filter">Status:</label>
          <select
            id="status-filter"
            value={filters.status}
            onChange={(e) => handleFilterChange('status', e.target.value)}
            className="filter-select"
          >
            <option value="all">All Statuses</option>
            {uniqueStatuses.map(status => (
              <option key={status} value={status}>
                {status.charAt(0).toUpperCase() + status.slice(1)}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-group">
          <label htmlFor="service-type-filter">Service Type:</label>
          <select
            id="service-type-filter"
            value={filters.serviceType}
            onChange={(e) => handleFilterChange('serviceType', e.target.value)}
            className="filter-select"
            disabled={!filters.showAuraOnly && uniqueServiceTypes.length === 0}
          >
            <option value="all">All Types</option>
            {uniqueServiceTypes.map(type => (
              <option key={type} value={type}>
                {type.charAt(0).toUpperCase() + type.slice(1)}
              </option>
            ))}
          </select>
        </div>

        <div className="filter-group checkbox-group">
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={filters.showAuraOnly}
              onChange={(e) => handleFilterChange('showAuraOnly', e.target.checked)}
              className="filter-checkbox"
            />
            <span className="checkbox-text">AURA Services Only</span>
          </label>
        </div>

        {hasActiveFilters && (
          <div className="filter-group">
            <button onClick={clearFilters} className="clear-filters-btn">
              ✕ Clear Filters
            </button>
          </div>
        )}
      </div>

      {hasActiveFilters && (
        <div className="active-filters">
          <span className="active-filters-label">Active filters:</span>
          <div className="filter-tags">
            {filters.status !== 'all' && (
              <span className="filter-tag">
                Status: {filters.status}
                <button 
                  onClick={() => handleFilterChange('status', 'all')}
                  className="filter-tag-remove"
                >
                  ✕
                </button>
              </span>
            )}
            {filters.serviceType !== 'all' && (
              <span className="filter-tag">
                Type: {filters.serviceType}
                <button 
                  onClick={() => handleFilterChange('serviceType', 'all')}
                  className="filter-tag-remove"
                >
                  ✕
                </button>
              </span>
            )}
            {filters.showAuraOnly && (
              <span className="filter-tag">
                AURA Services Only
                <button 
                  onClick={() => handleFilterChange('showAuraOnly', false)}
                  className="filter-tag-remove"
                >
                  ✕
                </button>
              </span>
            )}
            {filters.searchTerm && (
              <span className="filter-tag">
                Search: "{filters.searchTerm}"
                <button 
                  onClick={() => handleFilterChange('searchTerm', '')}
                  className="filter-tag-remove"
                >
                  ✕
                </button>
              </span>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default ContainerFilters;