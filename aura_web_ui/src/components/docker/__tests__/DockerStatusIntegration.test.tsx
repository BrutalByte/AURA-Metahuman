/**
 * Tests for DockerStatusIntegration component
 */

import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import DockerStatusIntegration from '../DockerStatusIntegration';

// Mock fetch globally
global.fetch = jest.fn();

const mockFetch = fetch as jest.MockedFunction<typeof fetch>;

// Mock WebSocket
class MockWebSocket {
  onopen: ((event: Event) => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: ((event: CloseEvent) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;

  constructor(public url: string) {
    // Simulate connection after a short delay
    setTimeout(() => {
      if (this.onopen) {
        this.onopen(new Event('open'));
      }
    }, 100);
  }

  close() {
    if (this.onclose) {
      this.onclose(new CloseEvent('close'));
    }
  }

  send(data: string) {
    // Mock send method
  }
}

// Replace global WebSocket
(global as any).WebSocket = MockWebSocket;

describe('DockerStatusIntegration', () => {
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
    aura_services_count: 2,
    healthy_services_count: 2,
    containers: [
      {
        id: 'container1',
        name: 'aura-llm-service',
        status: 'running',
        is_aura_service: true,
        health_status: 'healthy',
        health_consecutive_failures: 0
      },
      {
        id: 'container2',
        name: 'aura-memory-service',
        status: 'stopped',
        is_aura_service: true,
        health_status: 'failed',
        health_consecutive_failures: 3
      }
    ]
  };

  const mockMCPResponse = {
    status: 'connected'
  };

  const mockDiscoveryResponse = {
    docker_available: true
  };

  it('renders loading state initially', () => {
    mockFetch.mockImplementationOnce(() => new Promise(() => {})); // Never resolves

    render(<DockerStatusIntegration />);

    expect(screen.getByText('Loading Docker status...')).toBeInTheDocument();
  });

  it('displays Docker status correctly when loaded', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerStatusIntegration />);

    await waitFor(() => {
      expect(screen.getByText('🐳 Docker Status')).toBeInTheDocument();
      expect(screen.getByText('Docker: ✅')).toBeInTheDocument();
      expect(screen.getByText('MCP: 🔗')).toBeInTheDocument();
      expect(screen.getByText('5')).toBeInTheDocument(); // Total containers
      expect(screen.getByText('3')).toBeInTheDocument(); // Running containers
      expect(screen.getByText('2')).toBeInTheDocument(); // AURA services
    });
  });

  it('displays error state when API fails', async () => {
    mockFetch.mockRejectedValueOnce(new Error('Network error'));

    render(<DockerStatusIntegration />);

    await waitFor(() => {
      expect(screen.getByText('Docker status unavailable')).toBeInTheDocument();
    });
  });

  it('generates alerts for unhealthy containers', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ status: 'disconnected' }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ docker_available: false }) } as Response);

    render(<DockerStatusIntegration />);

    await waitFor(() => {
      expect(screen.getByText('🚨 Docker Alerts')).toBeInTheDocument();
      expect(screen.getByText('Docker is not available or not responding')).toBeInTheDocument();
      expect(screen.getByText('MCP server connection is lost')).toBeInTheDocument();
      expect(screen.getByText('AURA service is stopped')).toBeInTheDocument();
    });
  });

  it('allows dismissing alerts', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ status: 'disconnected' }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ docker_available: false }) } as Response);

    render(<DockerStatusIntegration />);

    await waitFor(() => {
      expect(screen.getByText('Docker is not available or not responding')).toBeInTheDocument();
    });

    // Find and click dismiss button for the Docker alert
    const dismissButtons = screen.getAllByText('✕');
    fireEvent.click(dismissButtons[0]);

    expect(screen.queryByText('Docker is not available or not responding')).not.toBeInTheDocument();
  });

  it('renders in compact mode', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerStatusIntegration compact={true} />);

    await waitFor(() => {
      const container = screen.getByText('🐳 Docker Status').closest('.docker-status-integration');
      expect(container).toHaveClass('compact');
    });
  });

  it('hides alerts when showAlerts is false', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ status: 'disconnected' }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ docker_available: false }) } as Response);

    render(<DockerStatusIntegration showAlerts={false} />);

    await waitFor(() => {
      expect(screen.getByText('🐳 Docker Status')).toBeInTheDocument();
    });

    expect(screen.queryByText('🚨 Docker Alerts')).not.toBeInTheDocument();
  });

  it('sets up periodic refresh', async () => {
    mockFetch
      .mockResolvedValue({ ok: true, json: async () => mockContainersResponse } as Response);

    render(<DockerStatusIntegration refreshInterval={5000} />);

    // Initial call
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(3); // containers, mcp, discovery
    });

    // Fast-forward 5 seconds
    jest.advanceTimersByTime(5000);

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(6); // 3 initial + 3 refresh
    });
  });

  it('establishes WebSocket connection', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerStatusIntegration />);

    await waitFor(() => {
      expect(screen.getByText('Live: 📡')).toBeInTheDocument();
    });
  });

  it('handles WebSocket messages', async () => {
    mockFetch
      .mockResolvedValue({ ok: true, json: async () => mockContainersResponse } as Response);

    render(<DockerStatusIntegration />);

    await waitFor(() => {
      expect(screen.getByText('🐳 Docker Status')).toBeInTheDocument();
    });

    // Simulate WebSocket message
    const wsInstance = (global as any).WebSocket.mock.instances[0];
    if (wsInstance && wsInstance.onmessage) {
      wsInstance.onmessage(new MessageEvent('message', {
        data: JSON.stringify({
          type: 'container_status_update',
          container_id: 'container1'
        })
      }));
    }

    // Should trigger a refresh
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(6); // 3 initial + 3 refresh
    });
  });

  it('displays correct status indicators', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerStatusIntegration />);

    await waitFor(() => {
      const dockerIndicator = screen.getByText('Docker: ✅').closest('.indicator');
      expect(dockerIndicator).toHaveClass('healthy');

      const mcpIndicator = screen.getByText('MCP: 🔗').closest('.indicator');
      expect(mcpIndicator).toHaveClass('healthy');
    });
  });

  it('shows warning indicators for disconnected services', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ status: 'disconnected' }) } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => ({ docker_available: false }) } as Response);

    render(<DockerStatusIntegration />);

    await waitFor(() => {
      const dockerIndicator = screen.getByText('Docker: ❌').closest('.indicator');
      expect(dockerIndicator).toHaveClass('error');

      const mcpIndicator = screen.getByText('MCP: 🔌').closest('.indicator');
      expect(mcpIndicator).toHaveClass('warning');
    });
  });

  it('displays last update timestamp', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockMCPResponse } as Response)
      .mockResolvedValueOnce({ ok: true, json: async () => mockDiscoveryResponse } as Response);

    render(<DockerStatusIntegration />);

    await waitFor(() => {
      expect(screen.getByText(/Last updated:/)).toBeInTheDocument();
    });
  });

  it('handles missing optional API responses gracefully', async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => mockContainersResponse } as Response)
      .mockRejectedValueOnce(new Error('MCP not available'))
      .mockRejectedValueOnce(new Error('Discovery not available'));

    render(<DockerStatusIntegration />);

    await waitFor(() => {
      expect(screen.getByText('🐳 Docker Status')).toBeInTheDocument();
      expect(screen.getByText('5')).toBeInTheDocument(); // Should still show container stats
    });
  });
});