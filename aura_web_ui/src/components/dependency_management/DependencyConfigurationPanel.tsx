/**
 * Dependency Configuration Panel
 * 
 * Interface for viewing and editing dependency relationships
 */

import React, { useState, useEffect } from 'react';

interface DependencyRelation {
  dependent: string;
  dependency: string;
  dependency_type: string;
  criticality: number;
  fallback_strategy?: string;
  timeout_seconds?: number;
  observed_frequency: number;
  confidence_level: number;
  last_updated?: string;
  failure_count: number;
  avg_response_time?: number;
}

interface DependencyConfigurationPanelProps {
  healthMonitoringServiceUrl: string;
  onConfigurationChange?: () => void;
}

const DependencyConfigurationPanel: React.FC<DependencyConfigurationPanelProps> = ({
  healthMonitoringServiceUrl,
  onConfigurationChange
}) => {
  const [dependencies, setDependencies] = useState<DependencyRelation[]>([]);
  const [services, setServices] = useState<string[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [editingDependency, setEditingDependency] = useState<DependencyRelation | null>(null);
  const [showAddForm, setShowAddForm] = useState<boolean>(false);

  // Form state for adding/editing dependencies
  const [formData, setFormData] = useState({
    dependent: '',
    dependency: '',
    dependency_type: 'soft',
    criticality: 0.5,
    fallback_strategy: '',
    timeout_seconds: 30
  });

  // Fetch services list
  const fetchServices = async () => {
    try {
      const response = await fetch(`${healthMonitoringServiceUrl}/api/v1/services`);
      if (!response.ok) throw new Error('Failed to fetch services');
      const data = await response.json();
      setServices(data.services || []);
    } catch (err) {
      console.error('Error fetching services:', err);
    }
  };

  // Fetch dependency configuration summary
  const fetchDependencies = async () => {
    setLoading(true);
    setError(null);
    
    try {
      const response = await fetch(`${healthMonitoringServiceUrl}/api/v1/dependencies/config/summary`);
      if (!response.ok) throw new Error('Failed to fetch dependencies');
      const data = await response.json();
      
      // Convert summary data to dependency relations format
      // This is a simplified approach - in a real implementation, 
      // you'd have a dedicated endpoint for listing all relations
      setDependencies([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch dependencies');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchServices();
    fetchDependencies();
  }, [healthMonitoringServiceUrl]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const url = editingDependency 
        ? `${healthMonitoringServiceUrl}/api/v1/dependencies/relation`
        : `${healthMonitoringServiceUrl}/api/v1/dependencies/relation`;
      
      const method = editingDependency ? 'PUT' : 'POST';
      
      const response = await fetch(url, {
        method,
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(formData),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to save dependency');
      }

      // Reset form and refresh data
      setFormData({
        dependent: '',
        dependency: '',
        dependency_type: 'soft',
        criticality: 0.5,
        fallback_strategy: '',
        timeout_seconds: 30
      });
      setEditingDependency(null);
      setShowAddForm(false);
      
      await fetchDependencies();
      if (onConfigurationChange) onConfigurationChange();
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save dependency');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (dependent: string, dependency: string) => {
    if (!confirm(`Are you sure you want to remove the dependency ${dependent} → ${dependency}?`)) {
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const response = await fetch(
        `${healthMonitoringServiceUrl}/api/v1/dependencies/relation/${dependent}/${dependency}`,
        { method: 'DELETE' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to delete dependency');
      }

      await fetchDependencies();
      if (onConfigurationChange) onConfigurationChange();
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete dependency');
    } finally {
      setLoading(false);
    }
  };

  const startEdit = (dependency: DependencyRelation) => {
    setEditingDependency(dependency);
    setFormData({
      dependent: dependency.dependent,
      dependency: dependency.dependency,
      dependency_type: dependency.dependency_type,
      criticality: dependency.criticality,
      fallback_strategy: dependency.fallback_strategy || '',
      timeout_seconds: dependency.timeout_seconds || 30
    });
    setShowAddForm(true);
  };

  const cancelEdit = () => {
    setEditingDependency(null);
    setShowAddForm(false);
    setFormData({
      dependent: '',
      dependency: '',
      dependency_type: 'soft',
      criticality: 0.5,
      fallback_strategy: '',
      timeout_seconds: 30
    });
  };

  return (
    <div className="dependency-configuration-panel">
      <div style={{ marginBottom: '20px' }}>
        <h3 style={{ margin: '0 0 10px 0' }}>Dependency Configuration</h3>
        <p style={{ margin: '0', color: '#666', fontSize: '14px' }}>
          Manage service dependency relationships, types, and criticality levels.
        </p>
      </div>

      {/* Add New Dependency Button */}
      <div style={{ marginBottom: '20px' }}>
        <button
          onClick={() => setShowAddForm(!showAddForm)}
          style={{
            padding: '10px 20px',
            background: '#007bff',
            color: 'white',
            border: 'none',
            borderRadius: '4px',
            cursor: 'pointer',
            fontSize: '14px'
          }}
        >
          {showAddForm ? '✕ Cancel' : '+ Add Dependency'}
        </button>
      </div>

      {/* Add/Edit Form */}
      {showAddForm && (
        <div style={{
          background: '#f9f9f9',
          border: '1px solid #ddd',
          borderRadius: '4px',
          padding: '20px',
          marginBottom: '20px'
        }}>
          <h4 style={{ margin: '0 0 15px 0' }}>
            {editingDependency ? 'Edit Dependency' : 'Add New Dependency'}
          </h4>
          
          <form onSubmit={handleSubmit}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '15px', marginBottom: '15px' }}>
              <div>
                <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
                  Dependent Service:
                </label>
                <select
                  value={formData.dependent}
                  onChange={(e) => setFormData({ ...formData, dependent: e.target.value })}
                  required
                  disabled={!!editingDependency}
                  style={{
                    width: '100%',
                    padding: '8px',
                    border: '1px solid #ddd',
                    borderRadius: '4px'
                  }}
                >
                  <option value="">Select service...</option>
                  {services.map(service => (
                    <option key={service} value={service}>{service}</option>
                  ))}
                </select>
              </div>

              <div>
                <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
                  Dependency Service:
                </label>
                <select
                  value={formData.dependency}
                  onChange={(e) => setFormData({ ...formData, dependency: e.target.value })}
                  required
                  disabled={!!editingDependency}
                  style={{
                    width: '100%',
                    padding: '8px',
                    border: '1px solid #ddd',
                    borderRadius: '4px'
                  }}
                >
                  <option value="">Select service...</option>
                  {services.filter(s => s !== formData.dependent).map(service => (
                    <option key={service} value={service}>{service}</option>
                  ))}
                </select>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '15px', marginBottom: '15px' }}>
              <div>
                <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
                  Dependency Type:
                </label>
                <select
                  value={formData.dependency_type}
                  onChange={(e) => setFormData({ ...formData, dependency_type: e.target.value })}
                  style={{
                    width: '100%',
                    padding: '8px',
                    border: '1px solid #ddd',
                    borderRadius: '4px'
                  }}
                >
                  <option value="hard">Hard (Critical)</option>
                  <option value="soft">Soft (Degraded)</option>
                  <option value="optional">Optional (Minimal Impact)</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
                  Criticality ({(formData.criticality * 100).toFixed(0)}%):
                </label>
                <input
                  type="range"
                  min="0"
                  max="1"
                  step="0.1"
                  value={formData.criticality}
                  onChange={(e) => setFormData({ ...formData, criticality: parseFloat(e.target.value) })}
                  style={{ width: '100%' }}
                />
              </div>

              <div>
                <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
                  Timeout (seconds):
                </label>
                <input
                  type="number"
                  min="1"
                  max="300"
                  value={formData.timeout_seconds}
                  onChange={(e) => setFormData({ ...formData, timeout_seconds: parseInt(e.target.value) })}
                  style={{
                    width: '100%',
                    padding: '8px',
                    border: '1px solid #ddd',
                    borderRadius: '4px'
                  }}
                />
              </div>
            </div>

            <div style={{ marginBottom: '15px' }}>
              <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
                Fallback Strategy (optional):
              </label>
              <input
                type="text"
                value={formData.fallback_strategy}
                onChange={(e) => setFormData({ ...formData, fallback_strategy: e.target.value })}
                placeholder="e.g., circuit_breaker, read_only_mode, local_cache"
                style={{
                  width: '100%',
                  padding: '8px',
                  border: '1px solid #ddd',
                  borderRadius: '4px'
                }}
              />
            </div>

            <div style={{ display: 'flex', gap: '10px' }}>
              <button
                type="submit"
                disabled={loading}
                style={{
                  padding: '10px 20px',
                  background: loading ? '#ccc' : '#28a745',
                  color: 'white',
                  border: 'none',
                  borderRadius: '4px',
                  cursor: loading ? 'not-allowed' : 'pointer'
                }}
              >
                {loading ? 'Saving...' : (editingDependency ? 'Update' : 'Add')}
              </button>
              
              <button
                type="button"
                onClick={cancelEdit}
                style={{
                  padding: '10px 20px',
                  background: '#6c757d',
                  color: 'white',
                  border: 'none',
                  borderRadius: '4px',
                  cursor: 'pointer'
                }}
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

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

      {/* Dependencies List */}
      <div>
        <h4 style={{ margin: '0 0 15px 0' }}>Current Dependencies</h4>
        
        {loading ? (
          <div style={{ textAlign: 'center', padding: '40px', color: '#666' }}>
            Loading dependencies...
          </div>
        ) : dependencies.length === 0 ? (
          <div style={{ 
            textAlign: 'center', 
            padding: '40px', 
            background: '#f9f9f9', 
            borderRadius: '4px',
            color: '#666'
          }}>
            No dependencies configured yet. Add your first dependency above.
          </div>
        ) : (
          <div style={{ 
            border: '1px solid #ddd', 
            borderRadius: '4px',
            overflow: 'hidden'
          }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ background: '#f8f9fa' }}>
                  <th style={{ padding: '12px', textAlign: 'left', borderBottom: '1px solid #ddd' }}>
                    Dependent → Dependency
                  </th>
                  <th style={{ padding: '12px', textAlign: 'left', borderBottom: '1px solid #ddd' }}>
                    Type
                  </th>
                  <th style={{ padding: '12px', textAlign: 'left', borderBottom: '1px solid #ddd' }}>
                    Criticality
                  </th>
                  <th style={{ padding: '12px', textAlign: 'left', borderBottom: '1px solid #ddd' }}>
                    Fallback
                  </th>
                  <th style={{ padding: '12px', textAlign: 'left', borderBottom: '1px solid #ddd' }}>
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody>
                {dependencies.map((dep, index) => (
                  <tr key={`${dep.dependent}-${dep.dependency}`} style={{
                    borderBottom: index < dependencies.length - 1 ? '1px solid #eee' : 'none'
                  }}>
                    <td style={{ padding: '12px' }}>
                      <strong>{dep.dependent}</strong> → {dep.dependency}
                    </td>
                    <td style={{ padding: '12px' }}>
                      <span style={{
                        padding: '4px 8px',
                        borderRadius: '12px',
                        fontSize: '12px',
                        fontWeight: 'bold',
                        background: dep.dependency_type === 'hard' ? '#ffe6e6' : 
                                   dep.dependency_type === 'soft' ? '#e6f3ff' : '#f0f0f0',
                        color: dep.dependency_type === 'hard' ? '#cc0000' : 
                               dep.dependency_type === 'soft' ? '#0066cc' : '#666'
                      }}>
                        {dep.dependency_type.toUpperCase()}
                      </span>
                    </td>
                    <td style={{ padding: '12px' }}>
                      {(dep.criticality * 100).toFixed(0)}%
                    </td>
                    <td style={{ padding: '12px' }}>
                      {dep.fallback_strategy || '—'}
                    </td>
                    <td style={{ padding: '12px' }}>
                      <button
                        onClick={() => startEdit(dep)}
                        style={{
                          padding: '4px 8px',
                          background: '#007bff',
                          color: 'white',
                          border: 'none',
                          borderRadius: '4px',
                          cursor: 'pointer',
                          fontSize: '12px',
                          marginRight: '8px'
                        }}
                      >
                        Edit
                      </button>
                      <button
                        onClick={() => handleDelete(dep.dependent, dep.dependency)}
                        style={{
                          padding: '4px 8px',
                          background: '#dc3545',
                          color: 'white',
                          border: 'none',
                          borderRadius: '4px',
                          cursor: 'pointer',
                          fontSize: '12px'
                        }}
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default DependencyConfigurationPanel;