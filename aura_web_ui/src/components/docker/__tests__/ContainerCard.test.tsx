/**
 * Tests for ContainerCard component
 */

import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import ContainerCard from '../ContainerCard';

describe('ContainerCard', () => {
  const mockContainer = {
    id: 'container123',
    name: 'test-container',
    image: 'nginx:latest',
    status: 'running',
    ports: [
      { private_port: 80, public_port: 8080, type: 'tcp' }
    ],
    networks: ['bridge'],
    is_aura_service: false,
    created_at: '2024-01-20T10:00:00Z',
    started_at: '2024-01-20T10:01:00Z',
    resource_usage: {
      cpu_percent: 25.5,
      memory_usage: 134217728, // 128MB
      memory_limit: 268435456, // 256MB
      network_io: {
        rx_bytes: 1024,
        tx_bytes: 2048
      },
      disk_io: {
        read_bytes: 4096,
        write_bytes: 8192
      }
    }
  };

  const mockAuraService = {
    ...mockContainer,
    id: 'aura-service123',
    name: 'aura-llm-service',
    is_aura_service: true,
    service_type: 'llm',
    health_status: 'healthy',
    health_last_check: '2024-01-20T10:05:00Z',
    health_consecutive_failures: 0,
    health_critical: false
  };

  const mockOnAction = jest.fn();

  beforeEach(() => {
    mockOnAction.mockClear();
  });

  it('renders container information correctly', () => {
    render(<ContainerCard container={mockContainer} onAction={mockOnAction} />);

    expect(screen.getByText('test-container')).toBeInTheDocument();
    expect(screen.getByText('nginx:latest')).toBeInTheDocument();
    expect(screen.getByText('● running')).toBeInTheDocument();
    expect(screen.getByText('8080:80')).toBeInTheDocument();
  });

  it('displays AURA service badge for AURA services', () => {
    render(<ContainerCard container={mockAuraService} onAction={mockOnAction} />);

    expect(screen.getByText('AURA')).toBeInTheDocument();
    expect(screen.getByText('llm')).toBeInTheDocument();
  });

  it('displays health status for containers with health monitoring', () => {
    render(<ContainerCard container={mockAuraService} onAction={mockOnAction} />);

    expect(screen.getByText('♥ healthy')).toBeInTheDocument();
  });

  it('displays critical badge for critical containers', () => {
    const criticalContainer = {
      ...mockAuraService,
      health_critical: true,
      health_status: 'failed'
    };

    render(<ContainerCard container={criticalContainer} onAction={mockOnAction} />);

    expect(screen.getByText('CRITICAL')).toBeInTheDocument();
  });

  it('displays resource usage information', () => {
    render(<ContainerCard container={mockContainer} onAction={mockOnAction} />);

    expect(screen.getByText('CPU: 25.5%')).toBeInTheDocument();
    expect(screen.getByText('Memory: 128.00 MB')).toBeInTheDocument();
  });

  it('displays correct action buttons for running container', () => {
    render(<ContainerCard container={mockContainer} onAction={mockOnAction} />);

    expect(screen.getByText('⏹️ Stop')).toBeInTheDocument();
    expect(screen.getByText('🔄 Restart')).toBeInTheDocument();
    expect(screen.getByText('📋 Logs')).toBeInTheDocument();
  });

  it('displays start button for stopped container', () => {
    const stoppedContainer = { ...mockContainer, status: 'stopped' };
    render(<ContainerCard container={stoppedContainer} onAction={mockOnAction} />);

    expect(screen.getByText('▶️ Start')).toBeInTheDocument();
    expect(screen.queryByText('⏹️ Stop')).not.toBeInTheDocument();
    expect(screen.queryByText('🔄 Restart')).not.toBeInTheDocument();
  });

  it('calls onAction with correct parameters when buttons are clicked', () => {
    render(<ContainerCard container={mockContainer} onAction={mockOnAction} />);

    // Test stop button
    fireEvent.click(screen.getByText('⏹️ Stop'));
    expect(mockOnAction).toHaveBeenCalledWith('container123', 'stop');

    // Test restart button
    fireEvent.click(screen.getByText('🔄 Restart'));
    expect(mockOnAction).toHaveBeenCalledWith('container123', 'restart');

    // Test logs button
    fireEvent.click(screen.getByText('📋 Logs'));
    expect(mockOnAction).toHaveBeenCalledWith('container123', 'logs');
  });

  it('applies correct CSS classes based on container properties', () => {
    const { container } = render(<ContainerCard container={mockAuraService} onAction={mockOnAction} />);

    const cardElement = container.querySelector('.container-card');
    expect(cardElement).toHaveClass('aura-service');
  });

  it('displays health check information', () => {
    const containerWithFailures = {
      ...mockAuraService,
      health_consecutive_failures: 2,
      health_last_check: '2024-01-20T10:05:00Z'
    };

    render(<ContainerCard container={containerWithFailures} onAction={mockOnAction} />);

    expect(screen.getByText(/Health Check:/)).toBeInTheDocument();
    expect(screen.getByText(/(2 failures)/)).toBeInTheDocument();
  });

  it('displays recovery status when recovery is in progress', () => {
    const recoveringContainer = {
      ...mockAuraService,
      health_recovery_in_progress: true
    };

    render(<ContainerCard container={recoveringContainer} onAction={mockOnAction} />);

    expect(screen.getByText('Recovery:')).toBeInTheDocument();
    expect(screen.getByText('In Progress')).toBeInTheDocument();
  });

  it('handles containers without resource usage data', () => {
    const containerWithoutResources = {
      ...mockContainer,
      resource_usage: undefined
    };

    render(<ContainerCard container={containerWithoutResources} onAction={mockOnAction} />);

    expect(screen.queryByText(/CPU:/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Memory:/)).not.toBeInTheDocument();
  });

  it('handles containers without ports', () => {
    const containerWithoutPorts = {
      ...mockContainer,
      ports: []
    };

    render(<ContainerCard container={containerWithoutPorts} onAction={mockOnAction} />);

    expect(screen.queryByText(/Ports:/)).not.toBeInTheDocument();
  });

  it('displays multiple ports correctly', () => {
    const containerWithMultiplePorts = {
      ...mockContainer,
      ports: [
        { private_port: 80, public_port: 8080, type: 'tcp' },
        { private_port: 443, public_port: 8443, type: 'tcp' }
      ]
    };

    render(<ContainerCard container={containerWithMultiplePorts} onAction={mockOnAction} />);

    expect(screen.getByText('8080:80, 8443:443')).toBeInTheDocument();
  });

  it('applies correct status colors', () => {
    const { rerender } = render(<ContainerCard container={mockContainer} onAction={mockOnAction} />);

    // Test running status (green)
    let statusElement = screen.getByText('● running');
    expect(statusElement).toHaveStyle('color: #4CAF50');

    // Test stopped status (red)
    const stoppedContainer = { ...mockContainer, status: 'stopped' };
    rerender(<ContainerCard container={stoppedContainer} onAction={mockOnAction} />);
    statusElement = screen.getByText('● stopped');
    expect(statusElement).toHaveStyle('color: #f44336');

    // Test paused status (orange)
    const pausedContainer = { ...mockContainer, status: 'paused' };
    rerender(<ContainerCard container={pausedContainer} onAction={mockOnAction} />);
    statusElement = screen.getByText('● paused');
    expect(statusElement).toHaveStyle('color: #FF9800');
  });

  it('applies correct health status colors', () => {
    render(<ContainerCard container={mockAuraService} onAction={mockOnAction} />);

    const healthElement = screen.getByText('♥ healthy');
    expect(healthElement).toHaveStyle('color: #4CAF50');
  });

  it('formats bytes correctly', () => {
    const containerWithLargeMemory = {
      ...mockContainer,
      resource_usage: {
        ...mockContainer.resource_usage!,
        memory_usage: 1073741824 // 1GB
      }
    };

    render(<ContainerCard container={containerWithLargeMemory} onAction={mockOnAction} />);

    expect(screen.getByText('Memory: 1.00 GB')).toBeInTheDocument();
  });

  it('handles edge cases in resource formatting', () => {
    const containerWithZeroResources = {
      ...mockContainer,
      resource_usage: {
        cpu_percent: 0,
        memory_usage: 0,
        memory_limit: 0,
        network_io: { rx_bytes: 0, tx_bytes: 0 },
        disk_io: { read_bytes: 0, write_bytes: 0 }
      }
    };

    render(<ContainerCard container={containerWithZeroResources} onAction={mockOnAction} />);

    expect(screen.getByText('CPU: 0.0%')).toBeInTheDocument();
    expect(screen.getByText('Memory: 0 B')).toBeInTheDocument();
  });
});