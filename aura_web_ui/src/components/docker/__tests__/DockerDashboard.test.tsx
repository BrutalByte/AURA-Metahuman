/**
 * Tests for DockerDashboard component
 */

import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import DockerDashboard from '../DockerDashboard';

// Mock fetch globally
global.fetch = jest.fn();

const mockFetch = fetch as jest.MockedFunction<typeof fetch>;

// Mock child components
jest.mock('../ContainerGrid', () => {
  return function MockContainerGrid() {
    return <div data-testid="container-grid">Container Grid</div>;
  };
});

jest.mock('../DockerMetrics', () => {
  return function MockDockerMetrics() {
    return <div data-testid="docker-metrics">Docker Metrics</div>;
  };
});

jest.mock('../MCPConnectionStatus', () => {
  return function MockMCPConnectionStatus() {
    return <div data-testid="mcp-connection-status">MCP Connection Status</div>;
  };
});

jest.mock('../DockerResourceMonitor', () => {
  return function MockDockerResourceMonitor() {
    return <div data-testid="docker-resource-monitor">Docker Resource Monitor</div>;
  };
});

describe('DockerDashboard', () => {
  beforeEach(() => {
    mockFetch.mockClear();
    jest.clearAllTimers();
    jest.useFakeTimers();
  });

  afterEach(() => {
    jest.resetAllMocks();
    jest.useRealTimers();
  });

  const mockContainersResponse = {
    total_count: 5,
    running_count: 3,
    aura_services_count: 2
  };

  const mockMCPResponse = {
    status: 'connected'
  };

  const mockDiscoveryResponse = {
    docker_available: true
  };

  it('renders the dashboard with title and refresh button', () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerDashboard />);

    expect(screen.getByText('Docker Management Dashboard')).toBeInTheDocument();
    expect(screen.getByText('🔄 Refresh')).toBeInTheDocument();
  });

  it('displays loading state initially', () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerDashboard />);

    expect(screen.getByText('Loading Docker dashboard...')).toBeInTheDocument();
  });

  it('fetches and displays dashboard stats', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerDashboard />);

    await waitFor(() => {
      expect(screen.getByText('5')).toBeInTheDocument(); // Total containers
      expect(screen.getByText('3')).toBeInTheDocument(); // Running containers
      expect(screen.getByText('2')).toBeInTheDocument(); // AURA services
      expect(screen.getByText('Connected')).toBeInTheDocument(); // MCP status
    });

    expect(mockFetch).toHaveBeenCalledWith('/v1/docker/containers');
    expect(mockFetch).toHaveBeenCalledWith('/v1/mcp/connection');
    expect(mockFetch).toHaveBeenCalledWith('/v1/discovery/status');
  });

  it('handles API errors gracefully', async () => {
    mockFetch.mockRejectedValueOnce(new Error('Network error'));

    render(<DockerDashboard />);

    await waitFor(() => {
      expect(screen.getByText(/Network error/)).toBeInTheDocument();
    });
  });

  it('displays error banner with close button', async () => {
    mockFetch.mockRejectedValueOnce(new Error('API Error'));

    render(<DockerDashboard />);

    await waitFor(() => {
      expect(screen.getByText('API Error')).toBeInTheDocument();
      expect(screen.getByText('✕')).toBeInTheDocument();
    });

    // Click close button
    fireEvent.click(screen.getByText('✕'));
    expect(screen.queryByText('API Error')).not.toBeInTheDocument();
  });

  it('switches between tabs correctly', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerDashboard />);

    await waitFor(() => {
      expect(screen.getByTestId('container-grid')).toBeInTheDocument();
    });

    // Switch to metrics tab
    fireEvent.click(screen.getByText('Metrics'));
    expect(screen.getByTestId('docker-metrics')).toBeInTheDocument();
    expect(screen.queryByTestId('container-grid')).not.toBeInTheDocument();

    // Switch to resources tab
    fireEvent.click(screen.getByText('Resources'));
    expect(screen.getByTestId('docker-resource-monitor')).toBeInTheDocument();
    expect(screen.queryByTestId('docker-metrics')).not.toBeInTheDocument();

    // Switch back to containers tab
    fireEvent.click(screen.getByText('Containers'));
    expect(screen.getByTestId('container-grid')).toBeInTheDocument();
    expect(screen.queryByTestId('docker-resource-monitor')).not.toBeInTheDocument();
  });

  it('applies correct CSS classes to active tab', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerDashboard />);

    await waitFor(() => {
      const containersTab = screen.getByText('Containers');
      expect(containersTab).toHaveClass('active');
    });

    // Switch to metrics tab
    fireEvent.click(screen.getByText('Metrics'));
    const metricsTab = screen.getByText('Metrics');
    expect(metricsTab).toHaveClass('active');
    expect(screen.getByText('Containers')).not.toHaveClass('active');
  });

  it('handles refresh button click', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ ...mockContainersResponse, total_count: 6 }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerDashboard />);

    await waitFor(() => {
      expect(screen.getByText('5')).toBeInTheDocument();
    });

    // Click refresh button
    fireEvent.click(screen.getByText('🔄 Refresh'));

    await waitFor(() => {
      expect(screen.getByText('6')).toBeInTheDocument();
    });

    expect(mockFetch).toHaveBeenCalledTimes(6); // 3 initial + 3 refresh calls
  });

  it('displays correct MCP connection status styling', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ status: 'disconnected' }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Disconnected')).toBeInTheDocument();
      const mcpCard = screen.getByText('Disconnected').closest('.stat-card');
      expect(mcpCard).toHaveClass('disconnected');
    });
  });

  it('handles missing optional API responses', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockRejectedValueOnce(new Error('MCP not available'))
      .mockRejectedValueOnce(new Error('Discovery not available'));

    render(<DockerDashboard />);

    await waitFor(() => {
      expect(screen.getByText('5')).toBeInTheDocument(); // Should still show container stats
      expect(screen.getByText('Disconnected')).toBeInTheDocument(); // Should default to disconnected
    });
  });

  it('sets up periodic refresh interval', async () => {
    mockFetch
      .mockResolvedValue({ ok: true, json: async () => mockContainersResponse } as Response);

    render(<DockerDashboard refreshInterval={5000} />);

    // Fast-forward 5 seconds
    jest.advanceTimersByTime(5000);

    await waitFor(() => {
      // Should have made initial calls + one refresh cycle
      expect(mockFetch).toHaveBeenCalledTimes(6); // 3 initial + 3 refresh
    });
  });

  it('cleans up interval on unmount', async () => {
    mockFetch
      .mockResolvedValue({ ok: true, json: async () => mockContainersResponse } as Response);

    const { unmount } = render(<DockerDashboard />);

    // Unmount component
    unmount();

    // Fast-forward time
    jest.advanceTimersByTime(10000);

    // Should not make additional calls after unmount
    expect(mockFetch).toHaveBeenCalledTimes(3); // Only initial calls
  });

  it('displays all required stat cards', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerDashboard />);

    await waitFor(() => {
      expect(screen.getByText('Total Containers')).toBeInTheDocument();
      expect(screen.getByText('Running')).toBeInTheDocument();
      expect(screen.getByText('AURA Services')).toBeInTheDocument();
      expect(screen.getByText('MCP Status')).toBeInTheDocument();
    });
  });

  it('renders MCP connection status component', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerDashboard />);

    await waitFor(() => {
      expect(screen.getByTestId('mcp-connection-status')).toBeInTheDocument();
    });
  });
});