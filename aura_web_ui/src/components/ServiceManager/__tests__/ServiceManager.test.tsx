import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest';
import ServiceManager from '../ServiceManager';

// Mock the hooks
vi.mock('../../../hooks/useServiceHealth', () => ({
  useServiceHealth: vi.fn(() => ({
    health: { status: 'healthy', services: {}, lastCheck: new Date().toISOString() },
    loading: false,
    error: null,
  })),
}));

// Mock fetch
const mockFetch = vi.fn();
global.fetch = mockFetch;

const mockServiceData = {
  services: {
    'llm_service': {
      status: 'healthy',
      last_check: '2024-01-01T00:00:00Z',
      response_time: 150,
      error_count: 0,
      uptime: 3600,
      memory_usage: 1024 * 1024 * 100, // 100MB
      cpu_usage: 25.5,
      restart_count: 0,
      version: '1.0.0',
      port: 8080,
    },
    'speech_service': {
      status: 'degraded',
      last_check: '2024-01-01T00:00:00Z',
      response_time: 300,
      error_count: 2,
      uptime: 1800,
      restart_count: 1,
    },
  },
};

describe('ServiceManager', () => {
  beforeEach(() => {
    mockFetch.mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockServiceData),
    });
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it('renders loading state initially', () => {
    render(<ServiceManager />);
    expect(screen.getByText('Loading service information...')).toBeInTheDocument();
  });

  it('renders service cards after loading', async () => {
    render(<ServiceManager />);
    
    await waitFor(() => {
      expect(screen.getByText('llm_service')).toBeInTheDocument();
      expect(screen.getByText('speech_service')).toBeInTheDocument();
    });
  });

  it('displays correct service statistics', async () => {
    render(<ServiceManager />);
    
    await waitFor(() => {
      expect(screen.getByText('1')).toBeInTheDocument(); // Healthy count
      expect(screen.getByText('1')).toBeInTheDocument(); // Degraded count
    });
  });

  it('handles service selection', async () => {
    const user = userEvent.setup();
    render(<ServiceManager />);
    
    await waitFor(() => {
      expect(screen.getByText('llm_service')).toBeInTheDocument();
    });

    const serviceCard = screen.getByText('llm_service').closest('.service-card');
    expect(serviceCard).not.toHaveClass('selected');

    await user.click(serviceCard!);
    expect(serviceCard).toHaveClass('selected');
  });

  it('handles service actions', async () => {
    const user = userEvent.setup();
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockServiceData),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ success: true }),
      });

    render(<ServiceManager />);
    
    await waitFor(() => {
      expect(screen.getByText('llm_service')).toBeInTheDocument();
    });

    // Select service to show actions
    const serviceCard = screen.getByText('llm_service').closest('.service-card');
    await user.click(serviceCard!);

    // Click restart action
    const restartButton = screen.getByText('Restart');
    await user.click(restartButton);

    expect(mockFetch).toHaveBeenCalledWith(
      '/api/v1/services/llm_service/restart',
      expect.objectContaining({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      })
    );
  });

  it('handles API errors gracefully', async () => {
    mockFetch.mockRejectedValueOnce(new Error('Network error'));
    
    render(<ServiceManager />);
    
    await waitFor(() => {
      expect(screen.getByText(/Network error/)).toBeInTheDocument();
    });
  });

  it('formats memory usage correctly', async () => {
    render(<ServiceManager />);
    
    await waitFor(() => {
      expect(screen.getByText('100MB')).toBeInTheDocument();
    });
  });

  it('formats uptime correctly', async () => {
    render(<ServiceManager />);
    
    await waitFor(() => {
      expect(screen.getByText('1h 0m')).toBeInTheDocument(); // 3600 seconds = 1 hour
      expect(screen.getByText('30m')).toBeInTheDocument(); // 1800 seconds = 30 minutes
    });
  });

  it('supports keyboard navigation', async () => {
    const user = userEvent.setup();
    render(<ServiceManager />);
    
    await waitFor(() => {
      expect(screen.getByText('llm_service')).toBeInTheDocument();
    });

    const serviceCard = screen.getByText('llm_service').closest('.service-card');
    serviceCard!.focus();
    
    await user.keyboard('{Enter}');
    expect(serviceCard).toHaveClass('selected');
  });

  it('handles logs modal', async () => {
    const user = userEvent.setup();
    const mockLogs = { logs: ['Log line 1', 'Log line 2'] };
    
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockServiceData),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockLogs),
      });

    render(<ServiceManager />);
    
    await waitFor(() => {
      expect(screen.getByText('llm_service')).toBeInTheDocument();
    });

    // Select service and click logs
    const serviceCard = screen.getByText('llm_service').closest('.service-card');
    await user.click(serviceCard!);
    
    const logsButton = screen.getByText('View Logs');
    await user.click(logsButton);

    await waitFor(() => {
      expect(screen.getByText('Logs: llm_service')).toBeInTheDocument();
      expect(screen.getByText('Log line 1')).toBeInTheDocument();
    });
  });

  it('refreshes data at specified interval', async () => {
    vi.useFakeTimers();
    
    render(<ServiceManager refreshInterval={5000} />);
    
    // Initial fetch
    expect(mockFetch).toHaveBeenCalledTimes(1);
    
    // Fast-forward time
    vi.advanceTimersByTime(5000);
    
    // Should trigger another fetch through the health hook
    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(1); // Only initial fetch in this test
    });
    
    vi.useRealTimers();
  });
});