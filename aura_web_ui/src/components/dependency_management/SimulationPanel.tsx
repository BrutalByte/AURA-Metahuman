/**
 * Simulation Panel
 * 
 * Interface for running failure simulations and viewing results
 */

import React, { useState, useEffect } from 'react';

interface SimulationResult {
  scenario_name: string;
  failed_services: string[];
  affected_services: { [key: string]: string };
  cascade_path: string[][];
  recovery_plan: any;
  metrics: any;
  simulation_time: string;
}

interface SimulationPanelProps {
  healthMonitoringServiceUrl: string;
}

const SimulationPanel: React.FC<SimulationPanelProps> = ({
  healthMonitoringServiceUrl
}) => {
  const [simulations, setSimulations] = useState<SimulationResult[]>([]);
  const [services, setServices] = useState<string[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedSimulation, setSelectedSimulation] = useState<SimulationResult | null>(null);
  const [showRunForm, setShowRunForm] = useState<boolean>(false);

  // Form state for running simulations
  const [formData, setFormData] = useState({
    failed_services: [] as string[],
    scenario_name: ''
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

  // Fetch simulation results
  const fetchSimulations = async () => {
    setLoading(true);
    setError(null);
    
    try {
      const response = await fetch(`${healthMonitoringServiceUrl}/api/v1/dependencies/simulations`);
      if (!response.ok) throw new Error('Failed to fetch simulations');
      const data = await response.json();
      setSimulations(data.simulations || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch simulations');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchServices();
    fetchSimulations();
  }, [healthMonitoringServiceUrl]);

  const handleRunSimulation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (formData.failed_services.length === 0) {
      setError('Please select at least one service to simulate failure');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const response = await fetch(`${healthMonitoringServiceUrl}/api/v1/dependencies/simulate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(formData),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to run simulation');
      }

      const result = await response.json();
      
      // Reset form and refresh simulations
      setFormData({
        failed_services: [],
        scenario_name: ''
      });
      setShowRunForm(false);
      
      await fetchSimulations();
      
      // Select the new simulation
      setSelectedSimulation(result);
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to run simulation');
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteSimulation = async (scenarioName: string) => {
    if (!confirm(`Are you sure you want to delete the simulation "${scenarioName}"?`)) {
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const response = await fetch(
        `${healthMonitoringServiceUrl}/api/v1/dependencies/simulations/${scenarioName}`,
        { method: 'DELETE' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to delete simulation');
      }

      await fetchSimulations();
      
      // Clear selection if deleted simulation was selected
      if (selectedSimulation?.scenario_name === scenarioName) {
        setSelectedSimulation(null);
      }
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete simulation');
    } finally {
      setLoading(false);
    }
  };

  const toggleServiceSelection = (service: string) => {
    setFormData(prev => ({
      ...prev,
      failed_services: prev.failed_services.includes(service)
        ? prev.failed_services.filter(s => s !== service)
        : [...prev.failed_services, service]
    }));
  };

  const getImpactColor = (impact: string) => {
    switch (impact.toLowerCase()) {
      case 'critical': return '#dc3545';
      case 'degraded': return '#fd7e14';
      case 'minimal': return '#ffc107';
      case 'none': return '#28a745';
      default: return '#6c757d';
    }
  };

  return (
    <div className="simulation-panel">
      <div style={{ marginBottom: '20px' }}>
        <h3 style={{ margin: '0 0 10px 0' }}>Failure Simulations</h3>
        <p style={{ margin: '0', color: '#666', fontSize: '14px' }}>
          Run failure simulations to analyze impact and test recovery strategies.
        </p>
      </div>

      {/* Run New Simulation Button */}
      <div style={{ marginBottom: '20px' }}>
        <button
          onClick={() => setShowRunForm(!showRunForm)}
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
          {showRunForm ? '✕ Cancel' : '🧪 Run New Simulation'}
        </button>
      </div>

      {/* Run Simulation Form */}
      {showRunForm && (
        <div style={{
          background: '#f9f9f9',
          border: '1px solid #ddd',
          borderRadius: '4px',
          padding: '20px',
          marginBottom: '20px'
        }}>
          <h4 style={{ margin: '0 0 15px 0' }}>Run Failure Simulation</h4>
          
          <form onSubmit={handleRunSimulation}>
            <div style={{ marginBottom: '15px' }}>
              <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
                Scenario Name (optional):
              </label>
              <input
                type="text"
                value={formData.scenario_name}
                onChange={(e) => setFormData({ ...formData, scenario_name: e.target.value })}
                placeholder="e.g., Database Failure Test"
                style={{
                  width: '100%',
                  padding: '8px',
                  border: '1px solid #ddd',
                  borderRadius: '4px'
                }}
              />
            </div>

            <div style={{ marginBottom: '15px' }}>
              <label style={{ display: 'block', marginBottom: '10px', fontWeight: 'bold' }}>
                Select Services to Simulate Failure:
              </label>
              <div style={{ 
                display: 'grid', 
                gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', 
                gap: '8px',
                maxHeight: '200px',
                overflowY: 'auto',
                border: '1px solid #ddd',
                borderRadius: '4px',
                padding: '10px'
              }}>
                {services.map(service => (
                  <label
                    key={service}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      padding: '4px',
                      cursor: 'pointer'
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={formData.failed_services.includes(service)}
                      onChange={() => toggleServiceSelection(service)}
                      style={{ marginRight: '8px' }}
                    />
                    <span style={{ fontSize: '14px' }}>{service}</span>
                  </label>
                ))}
              </div>
              <div style={{ fontSize: '12px', color: '#666', marginTop: '5px' }}>
                Selected: {formData.failed_services.length} service(s)
              </div>
            </div>

            <div style={{ display: 'flex', gap: '10px' }}>
              <button
                type="submit"
                disabled={loading || formData.failed_services.length === 0}
                style={{
                  padding: '10px 20px',
                  background: loading || formData.failed_services.length === 0 ? '#ccc' : '#28a745',
                  color: 'white',
                  border: 'none',
                  borderRadius: '4px',
                  cursor: loading || formData.failed_services.length === 0 ? 'not-allowed' : 'pointer'
                }}
              >
                {loading ? 'Running...' : 'Run Simulation'}
              </button>
              
              <button
                type="button"
                onClick={() => setShowRunForm(false)}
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

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '20px' }}>
        {/* Simulations List */}
        <div>
          <h4 style={{ margin: '0 0 15px 0' }}>Simulation Results</h4>
          
          {loading && simulations.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '40px', color: '#666' }}>
              Loading simulations...
            </div>
          ) : simulations.length === 0 ? (
            <div style={{ 
              textAlign: 'center', 
              padding: '40px', 
              background: '#f9f9f9', 
              borderRadius: '4px',
              color: '#666'
            }}>
              No simulations run yet. Create your first simulation above.
            </div>
          ) : (
            <div style={{ display: 'grid', gap: '10px' }}>
              {simulations.map((sim, index) => (
                <div
                  key={index}
                  onClick={() => setSelectedSimulation(sim)}
                  style={{
                    border: selectedSimulation?.scenario_name === sim.scenario_name ? '2px solid #007bff' : '1px solid #ddd',
                    borderRadius: '4px',
                    padding: '12px',
                    cursor: 'pointer',
                    background: selectedSimulation?.scenario_name === sim.scenario_name ? '#f0f8ff' : 'white',
                    transition: 'all 0.2s ease'
                  }}
                >
                  <div style={{ fontWeight: 'bold', marginBottom: '4px' }}>
                    {sim.scenario_name}
                  </div>
                  <div style={{ fontSize: '12px', color: '#666', marginBottom: '4px' }}>
                    {new Date(sim.simulation_time).toLocaleString()}
                  </div>
                  <div style={{ fontSize: '12px' }}>
                    Failed: {sim.failed_services.join(', ')}
                  </div>
                  <div style={{ fontSize: '12px' }}>
                    Affected: {Object.keys(sim.affected_services).length} services
                  </div>
                  
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDeleteSimulation(sim.scenario_name);
                    }}
                    style={{
                      position: 'absolute',
                      top: '8px',
                      right: '8px',
                      background: '#dc3545',
                      color: 'white',
                      border: 'none',
                      borderRadius: '4px',
                      padding: '4px 8px',
                      fontSize: '12px',
                      cursor: 'pointer'
                    }}
                  >
                    Delete
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Simulation Details */}
        <div>
          <h4 style={{ margin: '0 0 15px 0' }}>Simulation Details</h4>
          
          {selectedSimulation ? (
            <div style={{
              border: '1px solid #ddd',
              borderRadius: '4px',
              padding: '16px',
              background: 'white'
            }}>
              <div style={{ marginBottom: '20px' }}>
                <h5 style={{ margin: '0 0 8px 0' }}>{selectedSimulation.scenario_name}</h5>
                <div style={{ fontSize: '12px', color: '#666' }}>
                  Run on: {new Date(selectedSimulation.simulation_time).toLocaleString()}
                </div>
              </div>

              {/* Failed Services */}
              <div style={{ marginBottom: '20px' }}>
                <h6 style={{ margin: '0 0 8px 0' }}>Initially Failed Services:</h6>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px' }}>
                  {selectedSimulation.failed_services.map(service => (
                    <span
                      key={service}
                      style={{
                        background: '#dc3545',
                        color: 'white',
                        padding: '4px 8px',
                        borderRadius: '12px',
                        fontSize: '12px',
                        fontWeight: 'bold'
                      }}
                    >
                      {service}
                    </span>
                  ))}
                </div>
              </div>

              {/* Affected Services */}
              <div style={{ marginBottom: '20px' }}>
                <h6 style={{ margin: '0 0 8px 0' }}>Affected Services:</h6>
                <div style={{ display: 'grid', gap: '4px' }}>
                  {Object.entries(selectedSimulation.affected_services).map(([service, impact]) => (
                    <div
                      key={service}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        padding: '4px 8px',
                        background: '#f8f9fa',
                        borderRadius: '4px'
                      }}
                    >
                      <span style={{ fontSize: '14px' }}>{service}</span>
                      <span style={{
                        background: getImpactColor(impact),
                        color: 'white',
                        padding: '2px 6px',
                        borderRadius: '8px',
                        fontSize: '11px',
                        fontWeight: 'bold'
                      }}>
                        {impact.toUpperCase()}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Cascade Path */}
              <div style={{ marginBottom: '20px' }}>
                <h6 style={{ margin: '0 0 8px 0' }}>Cascade Path:</h6>
                <div style={{ display: 'grid', gap: '8px' }}>
                  {selectedSimulation.cascade_path.map((level, index) => (
                    <div key={index} style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span style={{
                        background: '#007bff',
                        color: 'white',
                        padding: '4px 8px',
                        borderRadius: '50%',
                        fontSize: '12px',
                        fontWeight: 'bold',
                        minWidth: '24px',
                        textAlign: 'center'
                      }}>
                        {index + 1}
                      </span>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px' }}>
                        {level.map(service => (
                          <span
                            key={service}
                            style={{
                              background: index === 0 ? '#dc3545' : '#fd7e14',
                              color: 'white',
                              padding: '2px 8px',
                              borderRadius: '8px',
                              fontSize: '12px'
                            }}
                          >
                            {service}
                          </span>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Metrics */}
              {selectedSimulation.metrics && (
                <div>
                  <h6 style={{ margin: '0 0 8px 0' }}>Simulation Metrics:</h6>
                  <div style={{ 
                    background: '#f8f9fa', 
                    padding: '12px', 
                    borderRadius: '4px',
                    fontSize: '14px'
                  }}>
                    <div>Total Affected Services: {selectedSimulation.metrics.total_affected_services}</div>
                    <div>Cascade Depth: {selectedSimulation.metrics.cascade_depth} levels</div>
                    <div>Impact Score: {selectedSimulation.metrics.impact_score?.toFixed(2)}</div>
                    {selectedSimulation.recovery_plan?.estimated_total_time && (
                      <div>Estimated Recovery Time: {selectedSimulation.recovery_plan.estimated_total_time.toFixed(0)} seconds</div>
                    )}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div style={{
              textAlign: 'center',
              padding: '40px',
              background: '#f9f9f9',
              borderRadius: '4px',
              color: '#666'
            }}>
              Select a simulation from the list to view details
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default SimulationPanel;