/**
 * Tests for DependencyConfigurationPanel component
 */

import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import DependencyConfigurationPanel from '../DependencyConfigurationPanel';

// Mock fetch globally
global.fetch = jest.fn();

const mockFetch = fetch as jest.MockedFunction<typeof fetch>;

describe('DependencyConfigurationPanel', () => {
  const defaultProps = {
    healthMonitoringServiceUrl: 'http://localhost:8000',
    onConfigurationChange: jest.fn()
  };

  beforeEach(() => {
    mockFetch.mockClear();
    defaultProps.onConfigurationChange.mockClear();
  });

  afterEach(() => {
    jest.resetAllMocks();
  });

  it('renders the component with title and description', () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services: ['service1', 'service2'] })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    expect(screen.getByText('Dependency Configuration')).toBeInTheDocument();
    expect(screen.getByText(/Manage service dependency relationships/)).toBeInTheDocument();
    expect(screen.getByText('+ Add Dependency')).toBeInTheDocument();
  });

  it('fetches services and dependencies on mount', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services: ['llm_service', 'memory_service'] })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith('http://localhost:8000/api/v1/services');
      expect(mockFetch).toHaveBeenCalledWith('http://localhost:8000/api/v1/dependencies/config/summary');
    });
  });

  it('shows add dependency form when button is clicked', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services: ['service1', 'service2'] })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    const addButton = screen.getByText('+ Add Dependency');
    fireEvent.click(addButton);

    await waitFor(() => {
      expect(screen.getByText('Add New Dependency')).toBeInTheDocument();
      expect(screen.getByLabelText(/Dependent Service/)).toBeInTheDocument();
      expect(screen.getByLabelText(/Dependency Service/)).toBeInTheDocument();
      expect(screen.getByLabelText(/Dependency Type/)).toBeInTheDocument();
    });
  });

  it('populates service dropdowns correctly', async () => {
    const services = ['llm_service', 'memory_service', 'knowledge_service'];
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    const addButton = screen.getByText('+ Add Dependency');
    fireEvent.click(addButton);

    await waitFor(() => {
      const dependentSelect = screen.getByLabelText(/Dependent Service/) as HTMLSelectElement;
      const dependencySelect = screen.getByLabelText(/Dependency Service/) as HTMLSelectElement;

      // Check that all services are in the dependent dropdown
      services.forEach(service => {
        expect(dependentSelect.querySelector(`option[value="${service}"]`)).toBeInTheDocument();
      });

      // Initially dependency dropdown should have all services
      services.forEach(service => {
        expect(dependencySelect.querySelector(`option[value="${service}"]`)).toBeInTheDocument();
      });
    });
  });

  it('filters dependency dropdown based on selected dependent service', async () => {
    const services = ['service1', 'service2', 'service3'];
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    const addButton = screen.getByText('+ Add Dependency');
    fireEvent.click(addButton);

    await waitFor(() => {
      const dependentSelect = screen.getByLabelText(/Dependent Service/) as HTMLSelectElement;
      fireEvent.change(dependentSelect, { target: { value: 'service1' } });

      const dependencySelect = screen.getByLabelText(/Dependency Service/) as HTMLSelectElement;
      
      // service1 should not be in dependency dropdown
      expect(dependencySelect.querySelector('option[value="service1"]')).not.toBeInTheDocument();
      expect(dependencySelect.querySelector('option[value="service2"]')).toBeInTheDocument();
      expect(dependencySelect.querySelector('option[value="service3"]')).toBeInTheDocument();
    });
  });

  it('updates criticality display when slider changes', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services: ['service1', 'service2'] })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    const addButton = screen.getByText('+ Add Dependency');
    fireEvent.click(addButton);

    await waitFor(() => {
      const criticalitySlider = screen.getByDisplayValue('0.5') as HTMLInputElement;
      fireEvent.change(criticalitySlider, { target: { value: '0.8' } });

      expect(screen.getByText(/Criticality \(80%\)/)).toBeInTheDocument();
    });
  });

  it('submits form with correct data', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services: ['service1', 'service2'] })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ success: true })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    const addButton = screen.getByText('+ Add Dependency');
    fireEvent.click(addButton);

    await waitFor(() => {
      // Fill out form
      fireEvent.change(screen.getByLabelText(/Dependent Service/), { target: { value: 'service1' } });
      fireEvent.change(screen.getByLabelText(/Dependency Service/), { target: { value: 'service2' } });
      fireEvent.change(screen.getByLabelText(/Dependency Type/), { target: { value: 'hard' } });
      fireEvent.change(screen.getByDisplayValue('0.5'), { target: { value: '0.9' } });
      fireEvent.change(screen.getByLabelText(/Timeout/), { target: { value: '60' } });
      fireEvent.change(screen.getByLabelText(/Fallback Strategy/), { target: { value: 'circuit_breaker' } });

      // Submit form
      fireEvent.click(screen.getByText('Add'));
    });

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith(
        'http://localhost:8000/api/v1/dependencies/relation',
        expect.objectContaining({
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            dependent: 'service1',
            dependency: 'service2',
            dependency_type: 'hard',
            criticality: 0.9,
            fallback_strategy: 'circuit_breaker',
            timeout_seconds: 60
          })
        })
      );
    });
  });

  it('handles form submission errors', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services: ['service1', 'service2'] })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response)
      .mockResolvedValueOnce({
        ok: false,
        json: async () => ({ detail: 'Dependency already exists' })
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    const addButton = screen.getByText('+ Add Dependency');
    fireEvent.click(addButton);

    await waitFor(() => {
      fireEvent.change(screen.getByLabelText(/Dependent Service/), { target: { value: 'service1' } });
      fireEvent.change(screen.getByLabelText(/Dependency Service/), { target: { value: 'service2' } });
      fireEvent.click(screen.getByText('Add'));
    });

    await waitFor(() => {
      expect(screen.getByText(/Error: Dependency already exists/)).toBeInTheDocument();
    });
  });

  it('calls onConfigurationChange after successful submission', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services: ['service1', 'service2'] })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ success: true })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    const addButton = screen.getByText('+ Add Dependency');
    fireEvent.click(addButton);

    await waitFor(() => {
      fireEvent.change(screen.getByLabelText(/Dependent Service/), { target: { value: 'service1' } });
      fireEvent.change(screen.getByLabelText(/Dependency Service/), { target: { value: 'service2' } });
      fireEvent.click(screen.getByText('Add'));
    });

    await waitFor(() => {
      expect(defaultProps.onConfigurationChange).toHaveBeenCalled();
    });
  });

  it('cancels form and resets state', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services: ['service1', 'service2'] })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    const addButton = screen.getByText('+ Add Dependency');
    fireEvent.click(addButton);

    await waitFor(() => {
      // Fill out some form data
      fireEvent.change(screen.getByLabelText(/Dependent Service/), { target: { value: 'service1' } });
      
      // Cancel
      fireEvent.click(screen.getByText('Cancel'));
      
      // Form should be hidden
      expect(screen.queryByText('Add New Dependency')).not.toBeInTheDocument();
      
      // Button should show "Add Dependency" again
      expect(screen.getByText('+ Add Dependency')).toBeInTheDocument();
    });
  });

  it('shows empty state when no dependencies exist', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services: ['service1', 'service2'] })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    await waitFor(() => {
      expect(screen.getByText(/No dependencies configured yet/)).toBeInTheDocument();
    });
  });

  it('handles service fetch errors gracefully', async () => {
    mockFetch
      .mockRejectedValueOnce(new Error('Network error'))
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    // Should not throw error
    render(<DependencyConfigurationPanel {...defaultProps} />);

    await waitFor(() => {
      expect(screen.getByText('+ Add Dependency')).toBeInTheDocument();
    });
  });

  it('validates required fields', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ services: ['service1', 'service2'] })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({})
      } as Response);

    render(<DependencyConfigurationPanel {...defaultProps} />);

    const addButton = screen.getByText('+ Add Dependency');
    fireEvent.click(addButton);

    await waitFor(() => {
      // Try to submit without filling required fields
      fireEvent.click(screen.getByText('Add'));
      
      // Form should not be submitted (no API call made beyond initial fetches)
      expect(mockFetch).toHaveBeenCalledTimes(2);
    });
  });
});