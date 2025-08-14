/**
 * Tests for PredictionPanel component
 */

import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import PredictionPanel from '../PredictionPanel';

// Mock fetch globally
global.fetch = jest.fn();

const mockFetch = fetch as jest.MockedFunction<typeof fetch>;

describe('PredictionPanel', () => {
  const defaultProps = {
    healthMonitoringServiceUrl: 'http://localhost:8000'
  };

  beforeEach(() => {
    mockFetch.mockClear();
    jest.clearAllTimers();
    jest.useFakeTimers();
  });

  afterEach(() => {
    jest.resetAllMocks();
    jest.useRealTimers();
  });

  const mockPredictions = [
    {
      service_name: 'llm_service',
      probability: 0.75,
      confidence: 0.85,
      time_frame: 'within 30 minutes',
      potential_impact: 'critical',
      affected_services: ['memory_service', 'knowledge_service'],
      evidence: {},
      recommended_actions: ['Scale up resources', 'Enable circuit breaker'],
      prediction_time: '2024-01-01T12:00:00Z'
    }
  ];

  const mockRiskAssessment = {
    timestamp: '2024-01-01T12:00:00Z',
    overall_risk: 0.6,
    risk_level: 'medium',
    service_risk_scores: { 'llm_service': 0.8, 'memory_service': 0.4 },
    high_risk_services: ['llm_service'],
    critical_dependencies: [
      { dependent: 'memory_service', dependency: 'llm_service', criticality: 0.9 }
    ],
    active_predictions: 1
  };

  const mockRecommendations = [
    {
      priority: 'high',
      action: 'Scale LLM Service',
      description: 'Increase resources for LLM service to handle load',
      service: 'llm_service'
    }
  ];

  it('renders the component with title and description', () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    expect(screen.getByText('Failure Predictions & Risk Assessment')).toBeInTheDocument();
    expect(screen.getByText(/Monitor predicted failures/)).toBeInTheDocument();
  });

  it('fetches all data on mount', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith('http://localhost:8000/api/v1/dependencies/predictions');
      expect(mockFetch).toHaveBeenCalledWith('http://localhost:8000/api/v1/dependencies/risk-assessment');
      expect(mockFetch).toHaveBeenCalledWith('http://localhost:8000/api/v1/dependencies/recommendations');
    });
  });

  it('displays view selector buttons', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      expect(screen.getByText(/🔮 Predictions/)).toBeInTheDocument();
      expect(screen.getByText(/⚠️ Risk Assessment/)).toBeInTheDocument();
      expect(screen.getByText(/💡 Recommendations/)).toBeInTheDocument();
    });
  });

  it('switches between views when buttons are clicked', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      const riskButton = screen.getByText(/⚠️ Risk Assessment/);
      fireEvent.click(riskButton);
      expect(screen.getByText('System Risk Assessment')).toBeInTheDocument();

      const recommendationsButton = screen.getByText(/💡 Recommendations/);
      fireEvent.click(recommendationsButton);
      expect(screen.getByText('Recommended Actions')).toBeInTheDocument();
    });
  });

  it('displays predictions correctly', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: mockPredictions }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      expect(screen.getByText('llm_service')).toBeInTheDocument();
      expect(screen.getByText('within 30 minutes')).toBeInTheDocument();
      expect(screen.getByText('75% probability')).toBeInTheDocument();
      expect(screen.getByText('CRITICAL')).toBeInTheDocument();
      expect(screen.getByText('memory_service, knowledge_service')).toBeInTheDocument();
      expect(screen.getByText('Scale up resources')).toBeInTheDocument();
    });
  });

  it('displays empty state for predictions', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      expect(screen.getByText('No failure predictions at this time')).toBeInTheDocument();
    });
  });

  it('displays risk assessment correctly', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      const riskButton = screen.getByText(/⚠️ Risk Assessment/);
      fireEvent.click(riskButton);

      expect(screen.getByText('Overall System Risk')).toBeInTheDocument();
      expect(screen.getByText('MEDIUM')).toBeInTheDocument();
      expect(screen.getByText('60.0% risk score')).toBeInTheDocument();
      expect(screen.getByText('⚠️ High Risk Services')).toBeInTheDocument();
      expect(screen.getByText('Critical Dependencies')).toBeInTheDocument();
    });
  });

  it('displays recommendations correctly', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: mockRecommendations }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      const recommendationsButton = screen.getByText(/💡 Recommendations/);
      fireEvent.click(recommendationsButton);

      expect(screen.getByText('Scale LLM Service')).toBeInTheDocument();
      expect(screen.getByText('Increase resources for LLM service to handle load')).toBeInTheDocument();
      expect(screen.getByText('HIGH')).toBeInTheDocument();
    });
  });

  it('displays empty state for recommendations', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      const recommendationsButton = screen.getByText(/💡 Recommendations/);
      fireEvent.click(recommendationsButton);

      expect(screen.getByText('No recommendations at this time')).toBeInTheDocument();
    });
  });

  it('handles refresh button click', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      const refreshButton = screen.getByText(/🔄 Refresh/);
      fireEvent.click(refreshButton);
    });

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(6); // 3 initial + 3 refresh calls
    });
  });

  it('handles API errors gracefully', async () => {
    mockFetch
      .mockRejectedValueOnce(new Error('Network error'))
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      expect(screen.getByText(/Error: Failed to fetch prediction data/)).toBeInTheDocument();
    });
  });

  it('sets up auto-refresh interval', async () => {
    mockFetch
      .mockResolvedValue({ ok: true, json: async () => ({ predictions: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    // Fast-forward 30 seconds
    jest.advanceTimersByTime(30000);

    await waitFor(() => {
      // Should have made initial calls + one refresh cycle
      expect(mockFetch).toHaveBeenCalledTimes(6); // 3 initial + 3 refresh
    });
  });

  it('applies correct color coding for risk levels', async () => {
    const highRiskAssessment = { ...mockRiskAssessment, risk_level: 'high' };
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => highRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      const riskButton = screen.getByText(/⚠️ Risk Assessment/);
      fireEvent.click(riskButton);

      const highRiskElement = screen.getByText('HIGH');
      expect(highRiskElement).toHaveStyle('background: #dc3545');
    });
  });

  it('applies correct color coding for impact levels', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ predictions: mockPredictions }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockRiskAssessment } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ recommendations: [] }) } as Response);

    render(<PredictionPanel {...defaultProps} />);

    await waitFor(() => {
      const criticalElement = screen.getByText('CRITICAL');
      expect(criticalElement).toHaveStyle('background: #dc3545');
    });
  });
});