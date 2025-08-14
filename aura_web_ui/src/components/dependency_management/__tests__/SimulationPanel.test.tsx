/**
 * Tests for SimulationPanel component
 */

import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import SimulationPanel from '../SimulationPanel';

// Mock fetch globally
global.fetch = jest.fn();

const mockFetch = fetch as jest.MockedFunction<typeof fetch>;

// Mock window.confirm
Object.defineProperty(window, 'confirm', {
  writable: true,
  value: jest.fn()
});

const mockConfirm = window.confirm as jest.MockedFunction<typeof window.confirm>;

describe('SimulationPanel', () => {
  const defaultProps = {
    healthMonitoringServiceUrl: 'http://localhost:8000'
  };

  const mockServices = ['llm_service', 'memory_service', 'knowledge_service'];

  const mockSimulations = [
    {
      scenario_name: 'Database Failure Test',
      failed_services: ['memory_service'],
      affected_services: {
        'llm_service': 'degraded',
        'knowledge_service': 'critical'
      },
      cascade_path: [
        ['memory_service'],
        ['llm_service', 'knowledge_service']
      ],
      recovery_plan: {
        estimated_total_time: 120
      },
      metrics: {
        total_affected_services: 3,
        cascade_depth: 2,
        impact_score: 0.75
      },
      simulation_time: '2024-01-01T12:00:00Z'
    }
  ];

  beforeEach(() => {
    mockFetch.mockClear();
    mockConfirm.mockClear();
  });

  afterEach(() => {
    jest.resetAllMocks();
  });

  it('renders the component with title and description', () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    expect(screen.getByText('Failure Simulations')).toBeInTheDocument();
    expect(screen.getByText(/Run failure simulations to analyze impact/)).toBeInTheDocument();
    expect(screen.getByText('🧪 Run New Simulation')).toBeInTheDocument();
  });

  it('fetches services and simulations on mount', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith('http://localhost:8000/api/v1/services');
      expect(mockFetch).toHaveBeenCalledWith('http://localhost:8000/api/v1/dependencies/simulations');
    });
  });

  it('shows run simulation form when button is clicked', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    const runButton = screen.getByText('🧪 Run New Simulation');
    fireEvent.click(runButton);

    await waitFor(() => {
      expect(screen.getByText('Run Failure Simulation')).toBeInTheDocument();
      expect(screen.getByLabelText(/Scenario Name/)).toBeInTheDocument();
      expect(screen.getByText('Select Services to Simulate Failure:')).toBeInTheDocument();
    });
  });

  it('populates service checkboxes correctly', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    const runButton = screen.getByText('🧪 Run New Simulation');
    fireEvent.click(runButton);

    await waitFor(() => {
      mockServices.forEach(service => {
        expect(screen.getByLabelText(service)).toBeInTheDocument();
      });
    });
  });

  it('handles service selection correctly', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    const runButton = screen.getByText('🧪 Run New Simulation');
    fireEvent.click(runButton);

    await waitFor(() => {
      const checkbox = screen.getByLabelText('llm_service') as HTMLInputElement;
      fireEvent.click(checkbox);
      expect(checkbox.checked).toBe(true);
      expect(screen.getByText('Selected: 1 service(s)')).toBeInTheDocument();

      // Uncheck
      fireEvent.click(checkbox);
      expect(checkbox.checked).toBe(false);
      expect(screen.getByText('Selected: 0 service(s)')).toBeInTheDocument();
    });
  });

  it('submits simulation with correct data', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockSimulations[0] } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: mockSimulations }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    const runButton = screen.getByText('🧪 Run New Simulation');
    fireEvent.click(runButton);

    await waitFor(() => {
      // Fill out form
      fireEvent.change(screen.getByLabelText(/Scenario Name/), { 
        target: { value: 'Test Scenario' } 
      });
      fireEvent.click(screen.getByLabelText('llm_service'));
      fireEvent.click(screen.getByLabelText('memory_service'));

      // Submit form
      fireEvent.click(screen.getByText('Run Simulation'));
    });

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith(
        'http://localhost:8000/api/v1/dependencies/simulate',
        expect.objectContaining({
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            scenario_name: 'Test Scenario',
            failed_services: ['llm_service', 'memory_service']
          })
        })
      );
    });
  });

  it('prevents submission without selected services', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    const runButton = screen.getByText('🧪 Run New Simulation');
    fireEvent.click(runButton);

    await waitFor(() => {
      const submitButton = screen.getByText('Run Simulation') as HTMLButtonElement;
      expect(submitButton.disabled).toBe(true);
    });
  });

  it('handles simulation submission errors', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response)
      .mockResolvedValueOnce({
        ok: false,
        json: async () => ({ detail: 'Simulation failed' })
      } as Response);

    render(<SimulationPanel {...defaultProps} />);

    const runButton = screen.getByText('🧪 Run New Simulation');
    fireEvent.click(runButton);

    await waitFor(() => {
      fireEvent.click(screen.getByLabelText('llm_service'));
      fireEvent.click(screen.getByText('Run Simulation'));
    });

    await waitFor(() => {
      expect(screen.getByText(/Error: Simulation failed/)).toBeInTheDocument();
    });
  });

  it('displays simulation results correctly', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: mockSimulations }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    await waitFor(() => {
      expect(screen.getByText('Database Failure Test')).toBeInTheDocument();
      expect(screen.getByText('Failed: memory_service')).toBeInTheDocument();
      expect(screen.getByText('Affected: 2 services')).toBeInTheDocument();
    });
  });

  it('displays empty state when no simulations exist', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    await waitFor(() => {
      expect(screen.getByText(/No simulations run yet/)).toBeInTheDocument();
    });
  });

  it('selects simulation and shows details', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: mockSimulations }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    await waitFor(() => {
      const simulationCard = screen.getByText('Database Failure Test');
      fireEvent.click(simulationCard);

      expect(screen.getByText('Initially Failed Services:')).toBeInTheDocument();
      expect(screen.getByText('Affected Services:')).toBeInTheDocument();
      expect(screen.getByText('Cascade Path:')).toBeInTheDocument();
      expect(screen.getByText('Simulation Metrics:')).toBeInTheDocument();
    });
  });

  it('displays simulation details correctly', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: mockSimulations }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    await waitFor(() => {
      const simulationCard = screen.getByText('Database Failure Test');
      fireEvent.click(simulationCard);

      expect(screen.getByText('Total Affected Services: 3')).toBeInTheDocument();
      expect(screen.getByText('Cascade Depth: 2 levels')).toBeInTheDocument();
      expect(screen.getByText('Impact Score: 0.75')).toBeInTheDocument();
      expect(screen.getByText('Estimated Recovery Time: 120 seconds')).toBeInTheDocument();
    });
  });

  it('handles simulation deletion', async () => {
    mockConfirm.mockReturnValue(true);
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: mockSimulations }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({}) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    await waitFor(() => {
      const deleteButton = screen.getByText('Delete');
      fireEvent.click(deleteButton);
    });

    await waitFor(() => {
      expect(mockConfirm).toHaveBeenCalledWith(
        'Are you sure you want to delete the simulation "Database Failure Test"?'
      );
      expect(mockFetch).toHaveBeenCalledWith(
        'http://localhost:8000/api/v1/dependencies/simulations/Database Failure Test',
        { method: 'DELETE' }
      );
    });
  });

  it('cancels deletion when user declines', async () => {
    mockConfirm.mockReturnValue(false);
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: mockSimulations }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    await waitFor(() => {
      const deleteButton = screen.getByText('Delete');
      fireEvent.click(deleteButton);
    });

    expect(mockConfirm).toHaveBeenCalled();
    // Should not make delete API call
    expect(mockFetch).toHaveBeenCalledTimes(2);
  });

  it('handles deletion errors', async () => {
    mockConfirm.mockReturnValue(true);
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: mockSimulations }) } as Response)
      .mockResolvedValueOnce({
        ok: false,
        json: async () => ({ detail: 'Delete failed' })
      } as Response);

    render(<SimulationPanel {...defaultProps} />);

    await waitFor(() => {
      const deleteButton = screen.getByText('Delete');
      fireEvent.click(deleteButton);
    });

    await waitFor(() => {
      expect(screen.getByText(/Error: Delete failed/)).toBeInTheDocument();
    });
  });

  it('applies correct color coding for impact levels', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: mockSimulations }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    await waitFor(() => {
      const simulationCard = screen.getByText('Database Failure Test');
      fireEvent.click(simulationCard);

      const criticalElement = screen.getByText('CRITICAL');
      expect(criticalElement).toHaveStyle('background: #dc3545');

      const degradedElement = screen.getByText('DEGRADED');
      expect(degradedElement).toHaveStyle('background: #fd7e14');
    });
  });

  it('cancels form and resets state', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    const runButton = screen.getByText('🧪 Run New Simulation');
    fireEvent.click(runButton);

    await waitFor(() => {
      // Fill out some form data
      fireEvent.change(screen.getByLabelText(/Scenario Name/), { 
        target: { value: 'Test' } 
      });
      fireEvent.click(screen.getByLabelText('llm_service'));
      
      // Cancel
      fireEvent.click(screen.getByText('Cancel'));
      
      // Form should be hidden
      expect(screen.queryByText('Run Failure Simulation')).not.toBeInTheDocument();
      
      // Button should show "Run New Simulation" again
      expect(screen.getByText('🧪 Run New Simulation')).toBeInTheDocument();
    });
  });

  it('shows empty details state when no simulation selected', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ services: mockServices }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ simulations: [] }) } as Response);

    render(<SimulationPanel {...defaultProps} />);

    await waitFor(() => {
      expect(screen.getByText('Select a simulation from the list to view details')).toBeInTheDocument();
    });
  });
});