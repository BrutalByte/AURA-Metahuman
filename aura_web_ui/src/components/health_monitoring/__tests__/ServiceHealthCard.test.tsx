import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import ServiceHealthCard from '../ServiceHealthCard';
import { HealthStatus, ServiceStatusEnum, RecoveryProgress, RecoveryStrategyEnum } from '../../../types/health-monitoring';

describe('ServiceHealthCard', () => {
  const mockHealthStatus: HealthStatus = {
    service_name: 'test-service',
    status: ServiceStatusEnum.HEALTHY,
    last_check: '2025-01-19T10:00:00Z',
    response_time: 0.5,
    metrics: {
      cpu_usage: 45.2,
      memory_usage: 67.8,
      requests_per_second: 120
    }
  };

  const mockRecoveryProgress: RecoveryProgress = {
    strategy: RecoveryStrategyEnum.RESTART,
    attempts: 1,
    max_attempts: 3,
    current_step: 'Restarting container',
    progress_percent: 50
  };

  it('renders service health card with basic information', () => {
    render(<ServiceHealthCard healthStatus={mockHealthStatus} />);
    
    expect(screen.getByText('test-service')).toBeInTheDocument();
    expect(screen.getByText('✓ Healthy')).toBeInTheDocument();
    expect(screen.getByText('500ms')).toBeInTheDocument();
  });

  it('displays different status colors and icons correctly', () => {
    const degradedStatus = { ...mockHealthStatus, status: ServiceStatusEnum.DEGRADED };
    const { rerender } = render(<ServiceHealthCard healthStatus={degradedStatus} />);
    
    expect(screen.getByText('⚠ Degraded')).toBeInTheDocument();
    
    const failedStatus = { ...mockHealthStatus, status: ServiceStatusEnum.FAILED };
    rerender(<ServiceHealthCard healthStatus={failedStatus} />);
    
    expect(screen.getByText('✗ Failed')).toBeInTheDocument();
  });

  it('shows recovery progress when provided', () => {
    render(
      <ServiceHealthCard 
        healthStatus={mockHealthStatus} 
        recoveryProgress={mockRecoveryProgress} 
      />
    );
    
    expect(screen.getByText('Recovery in progress: restart')).toBeInTheDocument();
    expect(screen.getByText('1/3')).toBeInTheDocument();
    expect(screen.getByText('Restarting container')).toBeInTheDocument();
  });

  it('displays error details when present', () => {
    const errorStatus = { 
      ...mockHealthStatus, 
      status: ServiceStatusEnum.FAILED,
      error_details: 'Connection timeout' 
    };
    
    render(<ServiceHealthCard healthStatus={errorStatus} />);
    
    expect(screen.getByText('Error:')).toBeInTheDocument();
    expect(screen.getByText('Connection timeout')).toBeInTheDocument();
  });

  it('shows recovery attempts count', () => {
    const statusWithRecovery = { ...mockHealthStatus, recovery_attempts: 2 };
    
    render(<ServiceHealthCard healthStatus={statusWithRecovery} />);
    
    expect(screen.getByText('Recovery attempts: 2')).toBeInTheDocument();
  });

  it('displays metrics correctly', () => {
    render(<ServiceHealthCard healthStatus={mockHealthStatus} />);
    
    expect(screen.getByText('cpu_usage:')).toBeInTheDocument();
    expect(screen.getByText('45.20')).toBeInTheDocument();
    expect(screen.getByText('memory_usage:')).toBeInTheDocument();
    expect(screen.getByText('67.80')).toBeInTheDocument();
  });

  it('calls onViewDetails when View Details button is clicked', () => {
    const mockOnViewDetails = jest.fn();
    
    render(
      <ServiceHealthCard 
        healthStatus={mockHealthStatus} 
        onViewDetails={mockOnViewDetails} 
      />
    );
    
    fireEvent.click(screen.getByText('View Details'));
    expect(mockOnViewDetails).toHaveBeenCalledWith('test-service');
  });

  it('calls onTriggerRecovery when Trigger Recovery button is clicked', () => {
    const mockOnTriggerRecovery = jest.fn();
    const failedStatus = { ...mockHealthStatus, status: ServiceStatusEnum.FAILED };
    
    render(
      <ServiceHealthCard 
        healthStatus={failedStatus} 
        onTriggerRecovery={mockOnTriggerRecovery} 
      />
    );
    
    fireEvent.click(screen.getByText('Trigger Recovery'));
    expect(mockOnTriggerRecovery).toHaveBeenCalledWith('test-service');
  });

  it('disables recovery button when service is recovering', () => {
    const recoveringStatus = { ...mockHealthStatus, status: ServiceStatusEnum.RECOVERING };
    const mockOnTriggerRecovery = jest.fn();
    
    render(
      <ServiceHealthCard 
        healthStatus={recoveringStatus} 
        onTriggerRecovery={mockOnTriggerRecovery} 
      />
    );
    
    const button = screen.getByText('Recovering...');
    expect(button).toBeDisabled();
  });

  it('formats response time correctly for different values', () => {
    const fastResponse = { ...mockHealthStatus, response_time: 0.05 };
    const { rerender } = render(<ServiceHealthCard healthStatus={fastResponse} />);
    
    expect(screen.getByText('50ms')).toBeInTheDocument();
    
    const slowResponse = { ...mockHealthStatus, response_time: 2.5 };
    rerender(<ServiceHealthCard healthStatus={slowResponse} />);
    
    expect(screen.getByText('2.50s')).toBeInTheDocument();
  });

  it('shows distributed nodes count when present', () => {
    const distributedStatus = { 
      ...mockHealthStatus, 
      distributed_nodes: ['node1', 'node2', 'node3'] 
    };
    
    render(<ServiceHealthCard healthStatus={distributedStatus} />);
    
    expect(screen.getByText('3 nodes')).toBeInTheDocument();
  });
});