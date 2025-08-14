/**
 * Tests for MCPConnectionStatus component
 */

import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import MCPConnectionStatus from '../MCPConnectionStatus';

// Mock fetch globally
global.fetch = jest.fn();

const mockFetch = fetch as jest.MockedFunction<typeof fetch>;

describe('MCPConnectionStatus', () => {
  beforeEach(() => {
    mockFetch.mockClear();
    jest.clearAllTimers();
    jest.useFakeTimers();
  });

  afterEach(() => {
    jest.resetAllMocks();
    jest.useRealTimers();
  });

  const mockConnectedStatus = {
    status: 'connected',
    server_url: 'http://localhost:3000',
    server_version: '1.0.0',
    connection_time: '2024-01-20T10:00:00Z',
    last_heartbeat: '2024-01-20T10:05:00Z',
    capabilities: ['containers', 'images', 'networks']
  };

  const mockDisconnectedStatus = {
    status: 'disconnected',
    server_url: 'http://localhost:3000',
    connection_time: null,
    last_heartbeat: null,
    capabilities: []
  };

  it('renders connected status correctly', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockConnectedStatus
    } as Response);

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('MCP Server Connection')).toBeInTheDocument();
      expect(screen.getByText('🟢 Connected')).toBeInTheDocument();
      expect(screen.getByText('http://localhost:3000')).toBeInTheDocument();
      expect(screen.getByText('v1.0.0')).toBeInTheDocument();
    });
  });

  it('renders disconnected status correctly', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockDisconnectedStatus
    } as Response);

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('🔴 Disconnected')).toBeInTheDocument();
      expect(screen.getByText('Reconnect')).toBeInTheDocument();
    });
  });

  it('displays capabilities when connected', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockConnectedStatus
    } as Response);

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('Capabilities:')).toBeInTheDocument();
      expect(screen.getByText('containers, images, networks')).toBeInTheDocument();
    });
  });

  it('displays connection time when connected', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockConnectedStatus
    } as Response);

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('Connected:')).toBeInTheDocument();
      // Should display formatted time
      expect(screen.getByText(/10:00:00/)).toBeInTheDocument();
    });
  });

  it('displays last heartbeat when connected', async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockConnectedStatus
    } as Response);

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('Last Heartbeat:')).toBeInTheDocument();
      expect(screen.getByText(/10:05:00/)).toBeInTheDocument();
    });
  });

  it('handles reconnect button click', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => mockDisconnectedStatus
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ success: true })
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => mockConnectedStatus
      } as Response);

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('Reconnect')).toBeInTheDocument();
    });

    // Click reconnect button
    fireEvent.click(screen.getByText('Reconnect'));

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledWith('/v1/mcp/reconnect', { method: 'POST' });
    });
  });

  it('handles API errors gracefully', async () => {
    mockFetch.mockRejectedValueOnce(new Error('Network error'));

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('🔴 Error')).toBeInTheDocument();
      expect(screen.getByText('Failed to fetch MCP status')).toBeInTheDocument();
    });
  });

  it('displays loading state initially', () => {
    mockFetch.mockImplementationOnce(() => new Promise(() => {})); // Never resolves

    render(<MCPConnectionStatus />);

    expect(screen.getByText('Loading MCP status...')).toBeInTheDocument();
  });

  it('handles reconnect errors', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => mockDisconnectedStatus
      } as Response)
      .mockResolvedValueOnce({
        ok: false,
        json: async () => ({ error: 'Reconnection failed' })
      } as Response);

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('Reconnect')).toBeInTheDocument();
    });

    // Click reconnect button
    fireEvent.click(screen.getByText('Reconnect'));

    await waitFor(() => {
      expect(screen.getByText('Failed to reconnect to MCP server')).toBeInTheDocument();
    });
  });

  it('sets up periodic refresh', async () => {
    mockFetch.mockResolvedValue({
      ok: true,
      json: async () => mockConnectedStatus
    } as Response);

    render(<MCPConnectionStatus refreshInterval={5000} />);

    // Initial call
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(1);
    });

    // Fast-forward 5 seconds
    jest.advanceTimersByTime(5000);

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(2);
    });
  });

  it('cleans up interval on unmount', async () => {
    mockFetch.mockResolvedValue({
      ok: true,
      json: async () => mockConnectedStatus
    } as Response);

    const { unmount } = render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(1);
    });

    unmount();

    // Fast-forward time
    jest.advanceTimersByTime(10000);

    // Should not make additional calls after unmount
    expect(mockFetch).toHaveBeenCalledTimes(1);
  });

  it('applies correct CSS classes based on connection status', async () => {
    const { rerender } = render(<MCPConnectionStatus />);

    // Test connected status
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockConnectedStatus
    } as Response);

    rerender(<MCPConnectionStatus />);

    await waitFor(() => {
      const statusElement = screen.getByText('🟢 Connected').closest('.mcp-status');
      expect(statusElement).toHaveClass('connected');
    });

    // Test disconnected status
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockDisconnectedStatus
    } as Response);

    rerender(<MCPConnectionStatus />);

    await waitFor(() => {
      const statusElement = screen.getByText('🔴 Disconnected').closest('.mcp-status');
      expect(statusElement).toHaveClass('disconnected');
    });
  });

  it('handles missing optional fields gracefully', async () => {
    const minimalStatus = {
      status: 'connected',
      server_url: 'http://localhost:3000'
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => minimalStatus
    } as Response);

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('🟢 Connected')).toBeInTheDocument();
      expect(screen.getByText('http://localhost:3000')).toBeInTheDocument();
      // Should not crash when optional fields are missing
    });
  });

  it('formats timestamps correctly', async () => {
    const statusWithTimestamp = {
      ...mockConnectedStatus,
      connection_time: '2024-01-20T14:30:45Z',
      last_heartbeat: '2024-01-20T14:35:30Z'
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => statusWithTimestamp
    } as Response);

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      // Should display formatted times (exact format may vary by locale)
      expect(screen.getByText(/14:30:45/)).toBeInTheDocument();
      expect(screen.getByText(/14:35:30/)).toBeInTheDocument();
    });
  });

  it('handles empty capabilities array', async () => {
    const statusWithoutCapabilities = {
      ...mockConnectedStatus,
      capabilities: []
    };

    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => statusWithoutCapabilities
    } as Response);

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('Capabilities:')).toBeInTheDocument();
      expect(screen.getByText('None')).toBeInTheDocument();
    });
  });

  it('disables reconnect button while reconnecting', async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: async () => mockDisconnectedStatus
      } as Response)
      .mockImplementationOnce(() => new Promise(() => {})); // Never resolves

    render(<MCPConnectionStatus />);

    await waitFor(() => {
      expect(screen.getByText('Reconnect')).toBeInTheDocument();
    });

    // Click reconnect button
    fireEvent.click(screen.getByText('Reconnect'));

    // Button should be disabled while reconnecting
    const reconnectButton = screen.getByText('Reconnecting...') as HTMLButtonElement;
    expect(reconnectButton.disabled).toBe(true);
  });
});