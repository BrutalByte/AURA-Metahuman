/**
 * Tests for SuggestionPanel component
 * 
 * Comprehensive test suite covering suggestion review UI, approval/rejection workflows,
 * evidence display, and user interactions.
 */

import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import '@testing-library/jest-dom';
import SuggestionPanel from '../SuggestionPanel';

// Mock fetch globally
const mockFetch = jest.fn();
global.fetch = mockFetch;

// Mock data
const mockSuggestions = [
  {
    suggestion_id: 'suggestion-1',
    dependent: 'service-a',
    dependency: 'service-b',
    current_type: 'SOFT',
    suggested_type: 'HARD',
    current_criticality: 0.5,
    suggested_criticality: 0.8,
    confidence: 0.85,
    evidence: {
      interaction_count: 150,
      interaction_frequency: 0.75,
      success_rate: 0.95,
      correlation_ratio: 0.8,
      failure_count: 5,
      avg_response_time: 120.5,
      observation_period_hours: 72,
      peak_usage_hours: [9, 10, 11, 14, 15, 16]
    },
    action: 'modify',
    status: 'pending',
    created_at: '2024-01-15T10:30:00Z'
  },
  {
    suggestion_id: 'suggestion-2',
    dependent: 'service-c',
    dependency: 'service-d',
    suggested_type: 'SOFT',
    suggested_criticality: 0.6,
    confidence: 0.72,
    evidence: {
      interaction_count: 80,
      interaction_frequency: 0.45,
      success_rate: 0.88,
      failure_count: 2
    },
    action: 'add',
    status: 'pending',
    created_at: '2024-01-14T15:20:00Z'
  },
  {
    suggestion_id: 'suggestion-3',
    dependent: 'service-e',
    dependency: 'service-f',
    current_type: 'HARD',
    current_criticality: 0.9,
    confidence: 0.65,
    evidence: {
      interaction_count: 10,
      interaction_frequency: 0.1,
      success_rate: 0.9
    },
    action: 'remove',
    status: 'approved',
    created_at: '2024-01-13T09:15:00Z'
  }
];

const mockStatistics = {
  pattern_counts: {
    total: 25,
    high_frequency: 8,
    medium_frequency: 12,
    low_frequency: 5
  },
  suggestion_counts: {
    total: 15,
    by_action: {
      add: 5,
      modify: 7,
      remove: 3
    },
    by_status: {
      pending: 8,
      approved: 4,
      rejected: 3
    }
  },
  avg_confidence: 0.75,
  observation_period_hours: 72,
  suggestion_confidence_threshold: 0.7,
  last_learning_time: '2024-01-15T12:00:00Z'
};

describe('SuggestionPanel', () => {
  const defaultProps = {
    healthMonitoringServiceUrl: 'http://localhost:8097',
    onSuggestionApplied: jest.fn()
  };

  beforeEach(() => {
    mockFetch.mockClear();
    defaultProps.onSuggestionApplied.mockClear();
  });

  afterEach(() => {
    jest.clearAllMocks();
  });

  const setupMockResponses = (suggestions = mockSuggestions, statistics = mockStatistics) => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ suggestions })
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => statistics
      });
  };

  describe('Component Rendering', () => {
    test('renders suggestion panel with title and description', async () => {
      setupMockResponses();

      render(<SuggestionPanel {...defaultProps} />);

      expect(screen.getByText('Dependency Suggestions')).toBeInTheDocument();
      expect(screen.getByText(/Review and manage suggestions from the adaptive learning system/)).toBeInTheDocument();
    });

    test('displays loading state initially', () => {
      mockFetch.mockImplementation(() => new Promise(() => { })); // Never resolves

      render(<SuggestionPanel {...defaultProps} />);

      expect(screen.getByText('Loading suggestions...')).toBeInTheDocument();
    });

    test('displays error state when fetch fails', async () => {
      mockFetch.mockRejectedValueOnce(new Error('Network error'));

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText(/Error:/)).toBeInTheDocument();
        expect(screen.getByText(/Failed to fetch suggestions/)).toBeInTheDocument();
      });
    });

    test('displays empty state when no suggestions', async () => {
      setupMockResponses([]);

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('No pending suggestions found.')).toBeInTheDocument();
      });
    });
  });

  describe('Statistics Display', () => {
    test('renders learning statistics correctly', async () => {
      setupMockResponses();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('Learning Statistics')).toBeInTheDocument();
        expect(screen.getByText('25')).toBeInTheDocument(); // Total patterns
        expect(screen.getByText('15')).toBeInTheDocument(); // Total suggestions
        expect(screen.getByText('8')).toBeInTheDocument(); // Pending
        expect(screen.getByText('75%')).toBeInTheDocument(); // Avg confidence
      });
    });
  });

  describe('Filtering and Sorting', () => {
    test('filters suggestions by status', async () => {
      setupMockResponses();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('suggestion-1')).toBeInTheDocument();
      });

      // Switch to approved filter
      const approvedButton = screen.getByRole('button', { name: /approved/i });
      fireEvent.click(approvedButton);

      await waitFor(() => {
        expect(mockFetch).toHaveBeenCalledWith(
          'http://localhost:8097/api/v1/dependencies/suggestions?status=approved'
        );
      });
    });

    test('sorts suggestions by confidence', async () => {
      setupMockResponses();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        const suggestions = screen.getAllByText(/→/);
        expect(suggestions).toHaveLength(2); // Only pending suggestions shown
      });

      // Check that suggestions are sorted by confidence (desc by default)
      const confidenceElements = screen.getAllByText(/%$/);
      const confidenceValues = confidenceElements.map(el => parseInt(el.textContent!));
      expect(confidenceValues[0]).toBeGreaterThanOrEqual(confidenceValues[1]);
    });

    test('changes sort order', async () => {
      setupMockResponses();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('suggestion-1')).toBeInTheDocument();
      });

      // Click sort order button
      const sortOrderButton = screen.getByRole('button', { name: /↓/ });
      fireEvent.click(sortOrderButton);

      expect(screen.getByRole('button', { name: /↑/ })).toBeInTheDocument();
    });

    test('changes sort field', async () => {
      setupMockResponses();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('suggestion-1')).toBeInTheDocument();
      });

      // Change sort field to date
      const sortSelect = screen.getByDisplayValue('Confidence');
      fireEvent.change(sortSelect, { target: { value: 'created_at' } });

      expect(screen.getByDisplayValue('Date Created')).toBeInTheDocument();
    });
  });

  describe('Suggestion Display', () => {
    test('displays suggestion details correctly', async () => {
      setupMockResponses();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        // Check suggestion 1 details
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
        expect(screen.getByText('MODIFY')).toBeInTheDocument();
        expect(screen.getByText('PENDING')).toBeInTheDocument();
        expect(screen.getByText('85%')).toBeInTheDocument(); // Confidence

        // Check suggestion 2 details
        expect(screen.getByText('service-c → service-d')).toBeInTheDocument();
        expect(screen.getByText('ADD')).toBeInTheDocument();
        expect(screen.getByText('72%')).toBeInTheDocument(); // Confidence
      });
    });

    test('displays evidence summary correctly', async () => {
      setupMockResponses();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText(/150 interactions observed/)).toBeInTheDocument();
        expect(screen.getByText(/75.0% of the time/)).toBeInTheDocument();
        expect(screen.getByText(/95.0% success rate/)).toBeInTheDocument();
      });
    });

    test('shows detailed evidence when expanded', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Click show details button
      const showDetailsButton = screen.getByRole('button', { name: /Show Details/ });
      await user.click(showDetailsButton);

      // Check detailed evidence display
      expect(screen.getByText('Detailed Evidence Analysis')).toBeInTheDocument();
      expect(screen.getByText('Interaction Count')).toBeInTheDocument();
      expect(screen.getByText('150')).toBeInTheDocument();
      expect(screen.getByText('Success Rate')).toBeInTheDocument();
      expect(screen.getByText('95.0%')).toBeInTheDocument();
    });
  });

  describe('Approval Workflow', () => {
    test('opens approval modal when approve button clicked', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Click approve button for the first suggestion
      const approveButtons = screen.getAllByRole('button', { name: /✓ Approve/ });
      await user.click(approveButtons[0]);

      // Check modal is open
      expect(screen.getByText('✓ Approve Suggestion')).toBeInTheDocument();
      expect(screen.getByText('MODIFY dependency')).toBeInTheDocument();
      expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
    });

    test('approves suggestion with reason', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      // Mock successful approval
      mockFetch
        .mockResolvedValueOnce({ ok: true, json: async () => ({ suggestions: mockSuggestions }) })
        .mockResolvedValueOnce({ ok: true, json: async () => mockStatistics })
        .mockResolvedValueOnce({ ok: true, json: async () => ({}) }) // Approval response
        .mockResolvedValueOnce({ ok: true, json: async () => ({ suggestions: [] }) }) // Refresh suggestions
        .mockResolvedValueOnce({ ok: true, json: async () => mockStatistics }); // Refresh statistics

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Open approval modal for the first suggestion
      const approveButtons = screen.getAllByRole('button', { name: /✓ Approve/ });
      await user.click(approveButtons[0]);

      // Add approval reason
      const reasonTextarea = screen.getByPlaceholderText(/Add a note about why you're approving/);
      await user.type(reasonTextarea, 'This dependency is critical for system stability');

      // Confirm approval
      const confirmButton = screen.getByRole('button', { name: /Approve/ });
      await user.click(confirmButton);

      await waitFor(() => {
        expect(mockFetch).toHaveBeenCalledWith(
          'http://localhost:8097/api/v1/dependencies/suggestions/suggestion-1/approve',
          {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reason: 'This dependency is critical for system stability' })
          }
        );
      });

      expect(defaultProps.onSuggestionApplied).toHaveBeenCalled();
    });

    test('approves suggestion without reason', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      // Mock successful approval
      mockFetch
        .mockResolvedValueOnce({ ok: true, json: async () => ({ suggestions: mockSuggestions }) })
        .mockResolvedValueOnce({ ok: true, json: async () => mockStatistics })
        .mockResolvedValueOnce({ ok: true, json: async () => ({}) })
        .mockResolvedValueOnce({ ok: true, json: async () => ({ suggestions: [] }) })
        .mockResolvedValueOnce({ ok: true, json: async () => mockStatistics });

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Open approval modal and confirm without reason
      const approveButton = screen.getByRole('button', { name: /✓ Approve/ });
      await user.click(approveButton);

      const confirmButton = screen.getByRole('button', { name: /Approve/ });
      await user.click(confirmButton);

      await waitFor(() => {
        expect(mockFetch).toHaveBeenCalledWith(
          'http://localhost:8097/api/v1/dependencies/suggestions/suggestion-1/approve',
          { method: 'POST' }
        );
      });
    });

    test('handles approval error', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      // Mock approval failure
      mockFetch
        .mockResolvedValueOnce({ ok: true, json: async () => ({ suggestions: mockSuggestions }) })
        .mockResolvedValueOnce({ ok: true, json: async () => mockStatistics })
        .mockResolvedValueOnce({
          ok: false,
          json: async () => ({ detail: 'Approval failed due to validation error' })
        });

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Try to approve the first suggestion
      const approveButtons = screen.getAllByRole('button', { name: /✓ Approve/ });
      await user.click(approveButtons[0]);

      const confirmButton = screen.getByRole('button', { name: /Approve/ });
      await user.click(confirmButton);

      await waitFor(() => {
        expect(screen.getByText(/Error:/)).toBeInTheDocument();
        expect(screen.getByText(/Approval failed due to validation error/)).toBeInTheDocument();
      });
    });
  });

  describe('Rejection Workflow', () => {
    test('opens rejection modal when reject button clicked', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Click reject button for the first suggestion
      const rejectButtons = screen.getAllByRole('button', { name: /✗ Reject/ });
      await user.click(rejectButtons[0]);

      // Check modal is open
      expect(screen.getByText('✗ Reject Suggestion')).toBeInTheDocument();
      expect(screen.getByText('MODIFY dependency')).toBeInTheDocument();
      expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      expect(screen.getByText('Rejection reason is required')).toBeInTheDocument();
    });

    test('requires rejection reason', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Open rejection modal for the first suggestion
      const rejectButtons = screen.getAllByRole('button', { name: /✗ Reject/ });
      await user.click(rejectButtons[0]);

      // Try to reject without reason
      const confirmButton = screen.getByRole('button', { name: /Reject/ });
      expect(confirmButton).toBeDisabled();
    });

    test('rejects suggestion with reason', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      // Mock successful rejection
      mockFetch
        .mockResolvedValueOnce({ ok: true, json: async () => ({ suggestions: mockSuggestions }) })
        .mockResolvedValueOnce({ ok: true, json: async () => mockStatistics })
        .mockResolvedValueOnce({ ok: true, json: async () => ({}) })
        .mockResolvedValueOnce({ ok: true, json: async () => ({ suggestions: [] }) })
        .mockResolvedValueOnce({ ok: true, json: async () => mockStatistics });

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Open rejection modal for the first suggestion
      const rejectButtons = screen.getAllByRole('button', { name: /✗ Reject/ });
      await user.click(rejectButtons[0]);

      // Add rejection reason
      const reasonTextarea = screen.getByPlaceholderText(/Please explain why you're rejecting/);
      await user.type(reasonTextarea, 'This dependency is not actually needed');

      // Confirm rejection
      const confirmButton = screen.getByRole('button', { name: /Reject/ });
      await user.click(confirmButton);

      await waitFor(() => {
        expect(mockFetch).toHaveBeenCalledWith(
          'http://localhost:8097/api/v1/dependencies/suggestions/suggestion-1/reject',
          {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reason: 'This dependency is not actually needed' })
          }
        );
      });
    });
  });

  describe('Modal Interactions', () => {
    test('closes approval modal when cancel clicked', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Open and close approval modal for the first suggestion
      const approveButtons = screen.getAllByRole('button', { name: /✓ Approve/ });
      await user.click(approveButtons[0]);

      expect(screen.getByText('✓ Approve Suggestion')).toBeInTheDocument();

      const cancelButton = screen.getByRole('button', { name: /Cancel/ });
      await user.click(cancelButton);

      expect(screen.queryByText('✓ Approve Suggestion')).not.toBeInTheDocument();
    });

    test('closes rejection modal when cancel clicked', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Open and close rejection modal for the first suggestion
      const rejectButtons = screen.getAllByRole('button', { name: /✗ Reject/ });
      await user.click(rejectButtons[0]);

      expect(screen.getByText('✗ Reject Suggestion')).toBeInTheDocument();

      const cancelButton = screen.getByRole('button', { name: /Cancel/ });
      await user.click(cancelButton);

      expect(screen.queryByText('✗ Reject Suggestion')).not.toBeInTheDocument();
    });
  });

  describe('Accessibility', () => {
    test('has proper ARIA labels and roles', async () => {
      setupMockResponses();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Check buttons have proper labels
      expect(screen.getAllByRole('button', { name: /✓ Approve/ })).toHaveLength(2); // Two pending suggestions
      expect(screen.getAllByRole('button', { name: /✗ Reject/ })).toHaveLength(2); // Two pending suggestions
      expect(screen.getAllByRole('button', { name: /Show Details/ })).toHaveLength(2); // Two suggestions total
    });

    test('supports keyboard navigation', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Tab to approve button and press Enter
      const approveButtons = screen.getAllByRole('button', { name: /✓ Approve/ });
      approveButtons[0].focus();
      await user.keyboard('{Enter}');

      expect(screen.getByText('✓ Approve Suggestion')).toBeInTheDocument();
    });
  });

  describe('Data Refresh', () => {
    test('refreshes data when status filter changes', async () => {
      setupMockResponses();
      const user = userEvent.setup();

      render(<SuggestionPanel {...defaultProps} />);

      await waitFor(() => {
        expect(screen.getByText('service-a → service-b')).toBeInTheDocument();
      });

      // Clear previous calls
      mockFetch.mockClear();

      // Setup new mock responses
      mockFetch
        .mockResolvedValueOnce({ ok: true, json: async () => ({ suggestions: [] }) })
        .mockResolvedValueOnce({ ok: true, json: async () => mockStatistics });

      // Change status filter
      const approvedButton = screen.getByRole('button', { name: /approved/i });
      await user.click(approvedButton);

      await waitFor(() => {
        expect(mockFetch).toHaveBeenCalledWith(
          'http://localhost:8097/api/v1/dependencies/suggestions?status=approved'
        );
      });
    });
  });
});