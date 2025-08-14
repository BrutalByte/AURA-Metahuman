/**
 * Suggestion Panel
 * 
 * Enhanced interface for reviewing and managing dependency suggestions from adaptive learning.
 * Provides detailed evidence views, approval workflows, and comprehensive suggestion management.
 */

import React, { useState, useEffect, useCallback } from 'react';

interface DependencySuggestion {
  suggestion_id: string;
  dependent: string;
  dependency: string;
  current_type?: string;
  suggested_type?: string;
  current_criticality?: number;
  suggested_criticality?: number;
  confidence: number;
  evidence: any;
  action: string;
  status: string;
  created_at: string;
}

interface LearningStatistics {
  pattern_counts: {
    total: number;
    high_frequency: number;
    medium_frequency: number;
    low_frequency: number;
  };
  suggestion_counts: {
    total: number;
    by_action: {
      add: number;
      modify: number;
      remove: number;
    };
    by_status: {
      pending: number;
      approved: number;
      rejected: number;
    };
  };
  avg_confidence: number;
  observation_period_hours: number;
  suggestion_confidence_threshold: number;
  last_learning_time?: string;
}

interface SuggestionPanelProps {
  healthMonitoringServiceUrl: string;
  onSuggestionApplied?: () => void;
}

interface ApprovalModalProps {
  suggestion: DependencySuggestion;
  isOpen: boolean;
  onClose: () => void;
  onConfirm: (suggestionId: string, reason?: string) => void;
  loading: boolean;
}

interface RejectionModalProps {
  suggestion: DependencySuggestion;
  isOpen: boolean;
  onClose: () => void;
  onConfirm: (suggestionId: string, reason: string) => void;
  loading: boolean;
}

// Approval confirmation modal
const ApprovalModal: React.FC<ApprovalModalProps> = ({ 
  suggestion, 
  isOpen, 
  onClose, 
  onConfirm, 
  loading 
}) => {
  const [reason, setReason] = useState('');

  if (!isOpen) return null;

  return (
    <div style={{
      position: 'fixed',
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      backgroundColor: 'rgba(0, 0, 0, 0.5)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 1000
    }}>
      <div style={{
        backgroundColor: 'white',
        borderRadius: '8px',
        padding: '24px',
        maxWidth: '500px',
        width: '90%',
        maxHeight: '80vh',
        overflow: 'auto'
      }}>
        <h3 style={{ margin: '0 0 16px 0', color: '#28a745' }}>
          ✓ Approve Suggestion
        </h3>
        
        <div style={{ marginBottom: '16px' }}>
          <strong>Action:</strong> {suggestion.action.toUpperCase()} dependency
        </div>
        <div style={{ marginBottom: '16px' }}>
          <strong>Services:</strong> {suggestion.dependent} → {suggestion.dependency}
        </div>
        <div style={{ marginBottom: '16px' }}>
          <strong>Confidence:</strong> {(suggestion.confidence * 100).toFixed(0)}%
        </div>
        
        <div style={{ marginBottom: '16px' }}>
          <label style={{ display: 'block', marginBottom: '8px', fontWeight: 'bold' }}>
            Approval Reason (Optional):
          </label>
          <textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Add a note about why you're approving this suggestion..."
            style={{
              width: '100%',
              minHeight: '80px',
              padding: '8px',
              border: '1px solid #ddd',
              borderRadius: '4px',
              resize: 'vertical'
            }}
          />
        </div>

        <div style={{ display: 'flex', gap: '12px', justifyContent: 'flex-end' }}>
          <button
            onClick={onClose}
            disabled={loading}
            style={{
              padding: '8px 16px',
              border: '1px solid #ddd',
              background: 'white',
              borderRadius: '4px',
              cursor: loading ? 'not-allowed' : 'pointer'
            }}
          >
            Cancel
          </button>
          <button
            onClick={() => onConfirm(suggestion.suggestion_id, reason)}
            disabled={loading}
            style={{
              padding: '8px 16px',
              background: loading ? '#ccc' : '#28a745',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              cursor: loading ? 'not-allowed' : 'pointer'
            }}
          >
            {loading ? 'Approving...' : 'Approve'}
          </button>
        </div>
      </div>
    </div>
  );
};

// Rejection confirmation modal
const RejectionModal: React.FC<RejectionModalProps> = ({ 
  suggestion, 
  isOpen, 
  onClose, 
  onConfirm, 
  loading 
}) => {
  const [reason, setReason] = useState('');

  if (!isOpen) return null;

  return (
    <div style={{
      position: 'fixed',
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      backgroundColor: 'rgba(0, 0, 0, 0.5)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      zIndex: 1000
    }}>
      <div style={{
        backgroundColor: 'white',
        borderRadius: '8px',
        padding: '24px',
        maxWidth: '500px',
        width: '90%',
        maxHeight: '80vh',
        overflow: 'auto'
      }}>
        <h3 style={{ margin: '0 0 16px 0', color: '#dc3545' }}>
          ✗ Reject Suggestion
        </h3>
        
        <div style={{ marginBottom: '16px' }}>
          <strong>Action:</strong> {suggestion.action.toUpperCase()} dependency
        </div>
        <div style={{ marginBottom: '16px' }}>
          <strong>Services:</strong> {suggestion.dependent} → {suggestion.dependency}
        </div>
        <div style={{ marginBottom: '16px' }}>
          <strong>Confidence:</strong> {(suggestion.confidence * 100).toFixed(0)}%
        </div>
        
        <div style={{ marginBottom: '16px' }}>
          <label style={{ display: 'block', marginBottom: '8px', fontWeight: 'bold' }}>
            Rejection Reason <span style={{ color: '#dc3545' }}>*</span>:
          </label>
          <textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Please explain why you're rejecting this suggestion..."
            style={{
              width: '100%',
              minHeight: '80px',
              padding: '8px',
              border: `1px solid ${reason.trim() ? '#ddd' : '#dc3545'}`,
              borderRadius: '4px',
              resize: 'vertical'
            }}
          />
          {!reason.trim() && (
            <div style={{ color: '#dc3545', fontSize: '12px', marginTop: '4px' }}>
              Rejection reason is required
            </div>
          )}
        </div>

        <div style={{ display: 'flex', gap: '12px', justifyContent: 'flex-end' }}>
          <button
            onClick={onClose}
            disabled={loading}
            style={{
              padding: '8px 16px',
              border: '1px solid #ddd',
              background: 'white',
              borderRadius: '4px',
              cursor: loading ? 'not-allowed' : 'pointer'
            }}
          >
            Cancel
          </button>
          <button
            onClick={() => onConfirm(suggestion.suggestion_id, reason)}
            disabled={loading || !reason.trim()}
            style={{
              padding: '8px 16px',
              background: loading || !reason.trim() ? '#ccc' : '#dc3545',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              cursor: loading || !reason.trim() ? 'not-allowed' : 'pointer'
            }}
          >
            {loading ? 'Rejecting...' : 'Reject'}
          </button>
        </div>
      </div>
    </div>
  );
};

const SuggestionPanel: React.FC<SuggestionPanelProps> = ({
  healthMonitoringServiceUrl,
  onSuggestionApplied
}) => {
  const [suggestions, setSuggestions] = useState<DependencySuggestion[]>([]);
  const [statistics, setStatistics] = useState<LearningStatistics | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('pending');
  const [selectedSuggestion, setSelectedSuggestion] = useState<DependencySuggestion | null>(null);
  const [approvalModal, setApprovalModal] = useState<{ isOpen: boolean; suggestion: DependencySuggestion | null }>({
    isOpen: false,
    suggestion: null
  });
  const [rejectionModal, setRejectionModal] = useState<{ isOpen: boolean; suggestion: DependencySuggestion | null }>({
    isOpen: false,
    suggestion: null
  });
  const [sortBy, setSortBy] = useState<'confidence' | 'created_at' | 'action'>('confidence');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');

  // Fetch suggestions
  const fetchSuggestions = async (status?: string) => {
    setLoading(true);
    setError(null);
    
    try {
      const url = status 
        ? `${healthMonitoringServiceUrl}/api/v1/dependencies/suggestions?status=${status}`
        : `${healthMonitoringServiceUrl}/api/v1/dependencies/suggestions`;
      
      const response = await fetch(url);
      if (!response.ok) throw new Error('Failed to fetch suggestions');
      const data = await response.json();
      setSuggestions(data.suggestions || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch suggestions');
    } finally {
      setLoading(false);
    }
  };

  // Fetch learning statistics
  const fetchStatistics = async () => {
    try {
      const response = await fetch(`${healthMonitoringServiceUrl}/api/v1/dependencies/learning/statistics`);
      if (!response.ok) throw new Error('Failed to fetch statistics');
      const data = await response.json();
      setStatistics(data);
    } catch (err) {
      console.error('Error fetching statistics:', err);
    }
  };

  useEffect(() => {
    fetchSuggestions(statusFilter);
    fetchStatistics();
  }, [healthMonitoringServiceUrl, statusFilter]);

  const handleApprove = useCallback(async (suggestionId: string, reason?: string) => {
    setLoading(true);
    setError(null);

    try {
      const body = reason ? JSON.stringify({ reason }) : undefined;
      const headers = reason ? { 'Content-Type': 'application/json' } : undefined;

      const response = await fetch(
        `${healthMonitoringServiceUrl}/api/v1/dependencies/suggestions/${suggestionId}/approve`,
        { 
          method: 'POST',
          headers,
          body
        }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to approve suggestion');
      }

      await fetchSuggestions(statusFilter);
      await fetchStatistics();
      
      setApprovalModal({ isOpen: false, suggestion: null });
      
      if (onSuggestionApplied) onSuggestionApplied();
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to approve suggestion');
    } finally {
      setLoading(false);
    }
  }, [healthMonitoringServiceUrl, statusFilter, onSuggestionApplied]);

  const handleReject = useCallback(async (suggestionId: string, reason: string) => {
    setLoading(true);
    setError(null);

    try {
      const response = await fetch(
        `${healthMonitoringServiceUrl}/api/v1/dependencies/suggestions/${suggestionId}/reject`,
        { 
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ reason })
        }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to reject suggestion');
      }

      await fetchSuggestions(statusFilter);
      await fetchStatistics();
      
      setRejectionModal({ isOpen: false, suggestion: null });
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reject suggestion');
    } finally {
      setLoading(false);
    }
  }, [healthMonitoringServiceUrl, statusFilter]);

  const getActionColor = (action: string) => {
    switch (action.toLowerCase()) {
      case 'add': return '#28a745';
      case 'modify': return '#007bff';
      case 'remove': return '#dc3545';
      default: return '#6c757d';
    }
  };

  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'pending': return '#ffc107';
      case 'approved': return '#28a745';
      case 'rejected': return '#dc3545';
      default: return '#6c757d';
    }
  };

  const formatEvidence = (evidence: any) => {
    if (!evidence) return 'No evidence available';
    
    const items = [];
    if (evidence.interaction_count) items.push(`${evidence.interaction_count} interactions`);
    if (evidence.interaction_frequency) items.push(`${(evidence.interaction_frequency * 100).toFixed(1)}% frequency`);
    if (evidence.success_rate) items.push(`${(evidence.success_rate * 100).toFixed(1)}% success rate`);
    if (evidence.correlation_ratio) items.push(`${(evidence.correlation_ratio * 100).toFixed(1)}% correlation`);
    if (evidence.failure_count) items.push(`${evidence.failure_count} failures`);
    
    return items.join(', ') || 'No specific evidence';
  };

  const formatDetailedEvidence = (evidence: any) => {
    if (!evidence) return { summary: 'No evidence available', details: {} };
    
    const details: Record<string, any> = {};
    const summaryItems = [];

    // Interaction patterns
    if (evidence.interaction_count !== undefined) {
      details['Interaction Count'] = evidence.interaction_count;
      summaryItems.push(`${evidence.interaction_count} interactions observed`);
    }
    
    if (evidence.interaction_frequency !== undefined) {
      details['Interaction Frequency'] = `${(evidence.interaction_frequency * 100).toFixed(1)}%`;
      summaryItems.push(`${(evidence.interaction_frequency * 100).toFixed(1)}% of the time`);
    }

    // Performance metrics
    if (evidence.success_rate !== undefined) {
      details['Success Rate'] = `${(evidence.success_rate * 100).toFixed(1)}%`;
      summaryItems.push(`${(evidence.success_rate * 100).toFixed(1)}% success rate`);
    }

    if (evidence.avg_response_time !== undefined) {
      details['Average Response Time'] = `${evidence.avg_response_time.toFixed(2)}ms`;
    }

    // Failure patterns
    if (evidence.failure_count !== undefined) {
      details['Failure Count'] = evidence.failure_count;
      if (evidence.failure_count > 0) {
        summaryItems.push(`${evidence.failure_count} failures detected`);
      }
    }

    if (evidence.correlation_ratio !== undefined) {
      details['Failure Correlation'] = `${(evidence.correlation_ratio * 100).toFixed(1)}%`;
      summaryItems.push(`${(evidence.correlation_ratio * 100).toFixed(1)}% correlation with failures`);
    }

    // Time-based patterns
    if (evidence.observation_period_hours !== undefined) {
      details['Observation Period'] = `${evidence.observation_period_hours} hours`;
    }

    if (evidence.peak_usage_hours) {
      details['Peak Usage Hours'] = evidence.peak_usage_hours.join(', ');
    }

    // Dependency strength indicators
    if (evidence.dependency_strength !== undefined) {
      details['Dependency Strength'] = `${(evidence.dependency_strength * 100).toFixed(1)}%`;
    }

    return {
      summary: summaryItems.length > 0 ? summaryItems.join(', ') : 'No specific evidence',
      details
    };
  };

  const sortSuggestions = useCallback((suggestions: DependencySuggestion[]) => {
    return [...suggestions].sort((a, b) => {
      let aValue: any, bValue: any;
      
      switch (sortBy) {
        case 'confidence':
          aValue = a.confidence;
          bValue = b.confidence;
          break;
        case 'created_at':
          aValue = new Date(a.created_at).getTime();
          bValue = new Date(b.created_at).getTime();
          break;
        case 'action':
          aValue = a.action;
          bValue = b.action;
          break;
        default:
          return 0;
      }

      if (sortOrder === 'asc') {
        return aValue < bValue ? -1 : aValue > bValue ? 1 : 0;
      } else {
        return aValue > bValue ? -1 : aValue < bValue ? 1 : 0;
      }
    });
  }, [sortBy, sortOrder]);

  return (
    <div className="suggestion-panel">
      <div style={{ marginBottom: '20px' }}>
        <h3 style={{ margin: '0 0 10px 0' }}>Dependency Suggestions</h3>
        <p style={{ margin: '0', color: '#666', fontSize: '14px' }}>
          Review and manage suggestions from the adaptive learning system.
        </p>
      </div>

      {/* Statistics Overview */}
      {statistics && (
        <div style={{
          background: '#f8f9fa',
          border: '1px solid #ddd',
          borderRadius: '8px',
          padding: '16px',
          marginBottom: '20px'
        }}>
          <h4 style={{ margin: '0 0 12px 0' }}>Learning Statistics</h4>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '16px' }}>
            <div>
              <div style={{ fontSize: '24px', fontWeight: 'bold', color: '#007bff' }}>
                {statistics.pattern_counts.total}
              </div>
              <div style={{ fontSize: '14px', color: '#666' }}>Observed Patterns</div>
            </div>
            <div>
              <div style={{ fontSize: '24px', fontWeight: 'bold', color: '#28a745' }}>
                {statistics.suggestion_counts.total}
              </div>
              <div style={{ fontSize: '14px', color: '#666' }}>Total Suggestions</div>
            </div>
            <div>
              <div style={{ fontSize: '24px', fontWeight: 'bold', color: '#ffc107' }}>
                {statistics.suggestion_counts.by_status.pending}
              </div>
              <div style={{ fontSize: '14px', color: '#666' }}>Pending Review</div>
            </div>
            <div>
              <div style={{ fontSize: '24px', fontWeight: 'bold', color: '#17a2b8' }}>
                {(statistics.avg_confidence * 100).toFixed(0)}%
              </div>
              <div style={{ fontSize: '14px', color: '#666' }}>Avg Confidence</div>
            </div>
          </div>
        </div>
      )}

      {/* Filters and Sorting */}
      <div style={{ 
        marginBottom: '20px', 
        display: 'flex', 
        gap: '20px', 
        alignItems: 'center',
        flexWrap: 'wrap'
      }}>
        {/* Status Filter */}
        <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
          <span style={{ fontSize: '14px', fontWeight: 'bold' }}>Filter by status:</span>
          {['pending', 'approved', 'rejected'].map(status => (
            <button
              key={status}
              onClick={() => setStatusFilter(status)}
              style={{
                padding: '6px 12px',
                border: '1px solid #ddd',
                background: statusFilter === status ? getStatusColor(status) : 'white',
                color: statusFilter === status ? 'white' : '#333',
                borderRadius: '4px',
                cursor: 'pointer',
                fontSize: '12px',
                textTransform: 'capitalize'
              }}
            >
              {status}
            </button>
          ))}
        </div>

        {/* Sorting Controls */}
        <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
          <span style={{ fontSize: '14px', fontWeight: 'bold' }}>Sort by:</span>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as 'confidence' | 'created_at' | 'action')}
            style={{
              padding: '4px 8px',
              border: '1px solid #ddd',
              borderRadius: '4px',
              fontSize: '12px'
            }}
          >
            <option value="confidence">Confidence</option>
            <option value="created_at">Date Created</option>
            <option value="action">Action Type</option>
          </select>
          <button
            onClick={() => setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc')}
            style={{
              padding: '4px 8px',
              border: '1px solid #ddd',
              background: 'white',
              borderRadius: '4px',
              cursor: 'pointer',
              fontSize: '12px'
            }}
          >
            {sortOrder === 'asc' ? '↑' : '↓'}
          </button>
        </div>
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

      {/* Suggestions List */}
      <div>
        <h4 style={{ margin: '0 0 15px 0' }}>
          {statusFilter.charAt(0).toUpperCase() + statusFilter.slice(1)} Suggestions
        </h4>
        
        {loading ? (
          <div style={{ textAlign: 'center', padding: '40px', color: '#666' }}>
            Loading suggestions...
          </div>
        ) : suggestions.length === 0 ? (
          <div style={{ 
            textAlign: 'center', 
            padding: '40px', 
            background: '#f9f9f9', 
            borderRadius: '4px',
            color: '#666'
          }}>
            No {statusFilter} suggestions found.
          </div>
        ) : (
          <div style={{ display: 'grid', gap: '16px' }}>
            {sortSuggestions(suggestions).map((suggestion) => {
              const evidenceData = formatDetailedEvidence(suggestion.evidence);
              return (
              <div
                key={suggestion.suggestion_id}
                style={{
                  border: '1px solid #ddd',
                  borderRadius: '8px',
                  padding: '16px',
                  background: 'white'
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '12px' }}>
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                      <span style={{
                        background: getActionColor(suggestion.action),
                        color: 'white',
                        padding: '4px 8px',
                        borderRadius: '12px',
                        fontSize: '12px',
                        fontWeight: 'bold'
                      }}>
                        {suggestion.action.toUpperCase()}
                      </span>
                      <span style={{
                        background: getStatusColor(suggestion.status),
                        color: 'white',
                        padding: '4px 8px',
                        borderRadius: '12px',
                        fontSize: '12px',
                        fontWeight: 'bold'
                      }}>
                        {suggestion.status.toUpperCase()}
                      </span>
                    </div>
                    <div style={{ fontSize: '16px', fontWeight: 'bold', color: '#333' }}>
                      {suggestion.dependent} → {suggestion.dependency}
                    </div>
                    <div style={{ fontSize: '12px', color: '#666' }}>
                      Created: {new Date(suggestion.created_at).toLocaleString()}
                    </div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontSize: '18px', fontWeight: 'bold', color: '#007bff' }}>
                      {(suggestion.confidence * 100).toFixed(0)}%
                    </div>
                    <div style={{ fontSize: '12px', color: '#666' }}>
                      Confidence
                    </div>
                  </div>
                </div>

                {/* Suggestion Details */}
                <div style={{ marginBottom: '12px' }}>
                  {suggestion.action === 'add' && (
                    <div style={{ fontSize: '14px' }}>
                      <strong>Add new dependency:</strong> {suggestion.suggested_type} 
                      ({(suggestion.suggested_criticality! * 100).toFixed(0)}% criticality)
                    </div>
                  )}
                  {suggestion.action === 'modify' && (
                    <div style={{ fontSize: '14px' }}>
                      <strong>Change:</strong> {suggestion.current_type} → {suggestion.suggested_type}
                      {suggestion.current_criticality !== suggestion.suggested_criticality && (
                        <span> ({(suggestion.current_criticality! * 100).toFixed(0)}% → {(suggestion.suggested_criticality! * 100).toFixed(0)}% criticality)</span>
                      )}
                    </div>
                  )}
                  {suggestion.action === 'remove' && (
                    <div style={{ fontSize: '14px' }}>
                      <strong>Remove dependency:</strong> {suggestion.current_type} 
                      ({(suggestion.current_criticality! * 100).toFixed(0)}% criticality)
                    </div>
                  )}
                </div>

                {/* Evidence Summary */}
                <div style={{ marginBottom: '12px' }}>
                  <strong style={{ fontSize: '14px' }}>Evidence Summary:</strong>
                  <div style={{ fontSize: '14px', color: '#666', marginTop: '4px' }}>
                    {evidenceData.summary}
                  </div>
                  {Object.keys(evidenceData.details).length > 0 && (
                    <div style={{ marginTop: '8px' }}>
                      <div style={{ 
                        display: 'grid', 
                        gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', 
                        gap: '8px',
                        fontSize: '12px'
                      }}>
                        {Object.entries(evidenceData.details).slice(0, 4).map(([key, value]) => (
                          <div key={key} style={{ 
                            background: '#f8f9fa', 
                            padding: '4px 8px', 
                            borderRadius: '4px',
                            border: '1px solid #e9ecef'
                          }}>
                            <div style={{ fontWeight: 'bold', color: '#495057' }}>{key}</div>
                            <div style={{ color: '#6c757d' }}>{value}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {/* Actions */}
                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  {suggestion.status === 'pending' && (
                    <>
                      <button
                        onClick={() => setApprovalModal({ isOpen: true, suggestion })}
                        disabled={loading}
                        style={{
                          padding: '8px 16px',
                          background: loading ? '#ccc' : '#28a745',
                          color: 'white',
                          border: 'none',
                          borderRadius: '4px',
                          cursor: loading ? 'not-allowed' : 'pointer',
                          fontSize: '14px'
                        }}
                      >
                        ✓ Approve
                      </button>
                      <button
                        onClick={() => setRejectionModal({ isOpen: true, suggestion })}
                        disabled={loading}
                        style={{
                          padding: '8px 16px',
                          background: loading ? '#ccc' : '#dc3545',
                          color: 'white',
                          border: 'none',
                          borderRadius: '4px',
                          cursor: loading ? 'not-allowed' : 'pointer',
                          fontSize: '14px'
                        }}
                      >
                        ✗ Reject
                      </button>
                    </>
                  )}
                  <button
                    onClick={() => setSelectedSuggestion(selectedSuggestion?.suggestion_id === suggestion.suggestion_id ? null : suggestion)}
                    style={{
                      padding: '8px 16px',
                      background: 'white',
                      color: '#007bff',
                      border: '1px solid #007bff',
                      borderRadius: '4px',
                      cursor: 'pointer',
                      fontSize: '14px'
                    }}
                  >
                    {selectedSuggestion?.suggestion_id === suggestion.suggestion_id ? 'Hide Details' : 'Show Details'}
                  </button>
                </div>

                {/* Detailed Evidence */}
                {selectedSuggestion?.suggestion_id === suggestion.suggestion_id && (
                  <div style={{
                    marginTop: '16px',
                    padding: '16px',
                    background: '#f8f9fa',
                    borderRadius: '8px',
                    border: '1px solid #e9ecef'
                  }}>
                    <h6 style={{ margin: '0 0 12px 0', color: '#495057' }}>Detailed Evidence Analysis</h6>
                    
                    {/* Structured Evidence Display */}
                    {Object.keys(evidenceData.details).length > 0 ? (
                      <div style={{ marginBottom: '16px' }}>
                        <div style={{ 
                          display: 'grid', 
                          gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))', 
                          gap: '12px'
                        }}>
                          {Object.entries(evidenceData.details).map(([key, value]) => (
                            <div key={key} style={{ 
                              background: 'white', 
                              padding: '12px', 
                              borderRadius: '6px',
                              border: '1px solid #dee2e6'
                            }}>
                              <div style={{ 
                                fontWeight: 'bold', 
                                color: '#495057', 
                                marginBottom: '4px',
                                fontSize: '14px'
                              }}>
                                {key}
                              </div>
                              <div style={{ 
                                color: '#6c757d', 
                                fontSize: '16px',
                                fontWeight: '500'
                              }}>
                                {value}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    ) : null}

                    {/* Raw Evidence (Collapsible) */}
                    <details style={{ marginTop: '12px' }}>
                      <summary style={{ 
                        cursor: 'pointer', 
                        fontWeight: 'bold',
                        color: '#6c757d',
                        fontSize: '14px',
                        marginBottom: '8px'
                      }}>
                        Raw Evidence Data
                      </summary>
                      <pre style={{
                        fontSize: '12px',
                        color: '#666',
                        margin: '8px 0 0 0',
                        whiteSpace: 'pre-wrap',
                        wordBreak: 'break-word',
                        background: 'white',
                        padding: '12px',
                        borderRadius: '4px',
                        border: '1px solid #dee2e6',
                        maxHeight: '300px',
                        overflow: 'auto'
                      }}>
                        {JSON.stringify(suggestion.evidence, null, 2)}
                      </pre>
                    </details>
                  </div>
                )}
              </div>
            );
            })}
          </div>
        )}
      </div>

      {/* Modals */}
      <ApprovalModal
        suggestion={approvalModal.suggestion!}
        isOpen={approvalModal.isOpen}
        onClose={() => setApprovalModal({ isOpen: false, suggestion: null })}
        onConfirm={handleApprove}
        loading={loading}
      />

      <RejectionModal
        suggestion={rejectionModal.suggestion!}
        isOpen={rejectionModal.isOpen}
        onClose={() => setRejectionModal({ isOpen: false, suggestion: null })}
        onConfirm={handleReject}
        loading={loading}
      />
    </div>
  );
};

export default SuggestionPanel;