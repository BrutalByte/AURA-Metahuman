/**
 * Prediction Panel
 * 
 * Interface for viewing failure predictions and risk assessments
 */

import React, { useState, useEffect } from 'react';

interface FailurePrediction {
  service_name: string;
  probability: number;
  confidence: number;
  time_frame: string;
  potential_impact: string;
  affected_services: string[];
  evidence: any;
  recommended_actions: string[];
  prediction_time: string;
}

interface RiskAssessment {
  timestamp: string;
  overall_risk: number;
  risk_level: string;
  service_risk_scores: { [key: string]: number };
  high_risk_services: string[];
  critical_dependencies: Array<{
    dependent: string;
    dependency: string;
    criticality: number;
  }>;
  active_predictions: number;
}

interface Recommendation {
  priority: string;
  action: string;
  description: string;
  service?: string;
  dependent?: string;
  dependency?: string;
}

interface PredictionPanelProps {
  healthMonitoringServiceUrl: string;
}

const PredictionPanel: React.FC<PredictionPanelProps> = ({
  healthMonitoringServiceUrl
}) => {
  const [predictions, setPredictions] = useState<FailurePrediction[]>([]);
  const [riskAssessment, setRiskAssessment] = useState<RiskAssessment | null>(null);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [activeView, setActiveView] = useState<string>('predictions');

  // Fetch predictions
  const fetchPredictions = async () => {
    try {
      const response = await fetch(`${healthMonitoringServiceUrl}/api/v1/dependencies/predictions`);
      if (!response.ok) throw new Error('Failed to fetch predictions');
      const data = await response.json();
      setPredictions(data.predictions || []);
    } catch (err) {
      console.error('Error fetching predictions:', err);
    }
  };

  // Fetch risk assessment
  const fetchRiskAssessment = async () => {
    try {
      const response = await fetch(`${healthMonitoringServiceUrl}/api/v1/dependencies/risk-assessment`);
      if (!response.ok) throw new Error('Failed to fetch risk assessment');
      const data = await response.json();
      setRiskAssessment(data);
    } catch (err) {
      console.error('Error fetching risk assessment:', err);
    }
  };

  // Fetch recommendations
  const fetchRecommendations = async () => {
    try {
      const response = await fetch(`${healthMonitoringServiceUrl}/api/v1/dependencies/recommendations`);
      if (!response.ok) throw new Error('Failed to fetch recommendations');
      const data = await response.json();
      setRecommendations(data.recommendations || []);
    } catch (err) {
      console.error('Error fetching recommendations:', err);
    }
  };

  // Fetch all data
  const fetchAllData = async () => {
    setLoading(true);
    setError(null);
    
    try {
      await Promise.all([
        fetchPredictions(),
        fetchRiskAssessment(),
        fetchRecommendations()
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch prediction data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAllData();
    
    // Set up auto-refresh every 30 seconds
    const interval = setInterval(fetchAllData, 30000);
    return () => clearInterval(interval);
  }, [healthMonitoringServiceUrl]);

  const getRiskLevelColor = (level: string) => {
    switch (level.toLowerCase()) {
      case 'high': return '#dc3545';
      case 'medium': return '#ffc107';
      case 'low': return '#28a745';
      default: return '#6c757d';
    }
  };

  const getImpactLevelColor = (impact: string) => {
    switch (impact.toLowerCase()) {
      case 'critical': return '#dc3545';
      case 'degraded': return '#fd7e14';
      case 'minimal': return '#ffc107';
      case 'none': return '#28a745';
      default: return '#6c757d';
    }
  };

  const getPriorityColor = (priority: string) => {
    switch (priority.toLowerCase()) {
      case 'high': return '#dc3545';
      case 'medium': return '#ffc107';
      case 'low': return '#28a745';
      default: return '#6c757d';
    }
  };

  return (
    <div className="prediction-panel">
      <div style={{ marginBottom: '20px' }}>
        <h3 style={{ margin: '0 0 10px 0' }}>Failure Predictions & Risk Assessment</h3>
        <p style={{ margin: '0', color: '#666', fontSize: '14px' }}>
          Monitor predicted failures, assess system risk, and view recommended actions.
        </p>
      </div>

      {/* View Selector */}
      <div style={{ marginBottom: '20px', display: 'flex', gap: '10px' }}>
        {[
          { id: 'predictions', label: 'Predictions', icon: '🔮' },
          { id: 'risk', label: 'Risk Assessment', icon: '⚠️' },
          { id: 'recommendations', label: 'Recommendations', icon: '💡' }
        ].map(view => (
          <button
            key={view.id}
            onClick={() => setActiveView(view.id)}
            style={{
              padding: '8px 16px',
              border: '1px solid #ddd',
              background: activeView === view.id ? '#007bff' : 'white',
              color: activeView === view.id ? 'white' : '#333',
              borderRadius: '4px',
              cursor: 'pointer',
              fontSize: '14px'
            }}
          >
            {view.icon} {view.label}
          </button>
        ))}
      </div>

      {/* Refresh Button */}
      <div style={{ marginBottom: '20px', textAlign: 'right' }}>
        <button
          onClick={fetchAllData}
          disabled={loading}
          style={{
            padding: '8px 16px',
            border: '1px solid #007bff',
            background: loading ? '#f0f0f0' : 'white',
            color: loading ? '#999' : '#007bff',
            borderRadius: '4px',
            cursor: loading ? 'not-allowed' : 'pointer',
            fontSize: '14px'
          }}
        >
          {loading ? '🔄 Loading...' : '🔄 Refresh'}
        </button>
      </div>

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

      {/* Predictions View */}
      {activeView === 'predictions' && (
        <div>
          <h4 style={{ margin: '0 0 15px 0' }}>Active Failure Predictions</h4>
          
          {predictions.length === 0 ? (
            <div style={{
              textAlign: 'center',
              padding: '40px',
              background: '#f9f9f9',
              borderRadius: '4px',
              color: '#666'
            }}>
              <div style={{ fontSize: '24px', marginBottom: '10px' }}>✅</div>
              <div>No failure predictions at this time</div>
            </div>
          ) : (
            <div style={{ display: 'grid', gap: '15px' }}>
              {predictions.map((prediction, index) => (
                <div
                  key={index}
                  style={{
                    border: '1px solid #ddd',
                    borderRadius: '8px',
                    padding: '16px',
                    background: 'white'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '12px' }}>
                    <div>
                      <h5 style={{ margin: '0 0 4px 0', color: '#333' }}>
                        {prediction.service_name}
                      </h5>
                      <div style={{ fontSize: '12px', color: '#666' }}>
                        Predicted {prediction.time_frame}
                      </div>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                      <div style={{
                        background: getImpactLevelColor(prediction.potential_impact),
                        color: 'white',
                        padding: '4px 8px',
                        borderRadius: '12px',
                        fontSize: '12px',
                        fontWeight: 'bold',
                        marginBottom: '4px'
                      }}>
                        {prediction.potential_impact.toUpperCase()}
                      </div>
                      <div style={{ fontSize: '12px', color: '#666' }}>
                        {(prediction.probability * 100).toFixed(0)}% probability
                      </div>
                    </div>
                  </div>

                  <div style={{ marginBottom: '12px' }}>
                    <div style={{ fontSize: '14px', marginBottom: '8px' }}>
                      <strong>Affected Services:</strong> {prediction.affected_services.join(', ')}
                    </div>
                    <div style={{ fontSize: '14px', marginBottom: '8px' }}>
                      <strong>Confidence:</strong> {(prediction.confidence * 100).toFixed(0)}%
                    </div>
                  </div>

                  <div>
                    <strong style={{ fontSize: '14px' }}>Recommended Actions:</strong>
                    <ul style={{ margin: '8px 0 0 0', paddingLeft: '20px' }}>
                      {prediction.recommended_actions.map((action, actionIndex) => (
                        <li key={actionIndex} style={{ fontSize: '14px', marginBottom: '4px' }}>
                          {action}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Risk Assessment View */}
      {activeView === 'risk' && riskAssessment && (
        <div>
          <h4 style={{ margin: '0 0 15px 0' }}>System Risk Assessment</h4>
          
          {/* Overall Risk */}
          <div style={{
            border: '1px solid #ddd',
            borderRadius: '8px',
            padding: '16px',
            marginBottom: '20px',
            background: 'white'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <h5 style={{ margin: '0 0 4px 0' }}>Overall System Risk</h5>
                <div style={{ fontSize: '12px', color: '#666' }}>
                  Last updated: {new Date(riskAssessment.timestamp).toLocaleString()}
                </div>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={{
                  background: getRiskLevelColor(riskAssessment.risk_level),
                  color: 'white',
                  padding: '8px 16px',
                  borderRadius: '20px',
                  fontSize: '16px',
                  fontWeight: 'bold',
                  marginBottom: '4px'
                }}>
                  {riskAssessment.risk_level.toUpperCase()}
                </div>
                <div style={{ fontSize: '14px', color: '#666' }}>
                  {(riskAssessment.overall_risk * 100).toFixed(1)}% risk score
                </div>
              </div>
            </div>
          </div>

          {/* High Risk Services */}
          {riskAssessment.high_risk_services.length > 0 && (
            <div style={{
              border: '1px solid #ddd',
              borderRadius: '8px',
              padding: '16px',
              marginBottom: '20px',
              background: 'white'
            }}>
              <h5 style={{ margin: '0 0 12px 0', color: '#dc3545' }}>
                ⚠️ High Risk Services
              </h5>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                {riskAssessment.high_risk_services.map(service => (
                  <span
                    key={service}
                    style={{
                      background: '#ffe6e6',
                      color: '#dc3545',
                      padding: '4px 12px',
                      borderRadius: '12px',
                      fontSize: '14px',
                      fontWeight: 'bold'
                    }}
                  >
                    {service}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Critical Dependencies */}
          {riskAssessment.critical_dependencies.length > 0 && (
            <div style={{
              border: '1px solid #ddd',
              borderRadius: '8px',
              padding: '16px',
              background: 'white'
            }}>
              <h5 style={{ margin: '0 0 12px 0' }}>Critical Dependencies</h5>
              <div style={{ display: 'grid', gap: '8px' }}>
                {riskAssessment.critical_dependencies.map((dep, index) => (
                  <div
                    key={index}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      padding: '8px 12px',
                      background: '#f8f9fa',
                      borderRadius: '4px'
                    }}
                  >
                    <span style={{ fontSize: '14px' }}>
                      <strong>{dep.dependent}</strong> → {dep.dependency}
                    </span>
                    <span style={{
                      background: '#dc3545',
                      color: 'white',
                      padding: '2px 8px',
                      borderRadius: '8px',
                      fontSize: '12px',
                      fontWeight: 'bold'
                    }}>
                      {(dep.criticality * 100).toFixed(0)}%
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Recommendations View */}
      {activeView === 'recommendations' && (
        <div>
          <h4 style={{ margin: '0 0 15px 0' }}>Recommended Actions</h4>
          
          {recommendations.length === 0 ? (
            <div style={{
              textAlign: 'center',
              padding: '40px',
              background: '#f9f9f9',
              borderRadius: '4px',
              color: '#666'
            }}>
              <div style={{ fontSize: '24px', marginBottom: '10px' }}>✅</div>
              <div>No recommendations at this time</div>
            </div>
          ) : (
            <div style={{ display: 'grid', gap: '12px' }}>
              {recommendations.map((rec, index) => (
                <div
                  key={index}
                  style={{
                    border: '1px solid #ddd',
                    borderRadius: '8px',
                    padding: '16px',
                    background: 'white',
                    borderLeft: `4px solid ${getPriorityColor(rec.priority)}`
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '8px' }}>
                    <div>
                      <h6 style={{ margin: '0 0 4px 0', color: '#333' }}>
                        {rec.action}
                      </h6>
                      {rec.service && (
                        <div style={{ fontSize: '12px', color: '#666' }}>
                          Service: {rec.service}
                        </div>
                      )}
                    </div>
                    <span style={{
                      background: getPriorityColor(rec.priority),
                      color: 'white',
                      padding: '4px 8px',
                      borderRadius: '12px',
                      fontSize: '12px',
                      fontWeight: 'bold'
                    }}>
                      {rec.priority.toUpperCase()}
                    </span>
                  </div>
                  <div style={{ fontSize: '14px', color: '#666' }}>
                    {rec.description}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default PredictionPanel;