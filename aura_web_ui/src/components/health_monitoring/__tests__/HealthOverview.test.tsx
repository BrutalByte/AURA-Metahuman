import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import HealthOverview from '../HealthOverview';
import { HealthOverviewData, ServiceStatusEnum, NodeTypeEnum } from '../../../types/health-monitoring';

// Mock the ServiceHealthCard component
jest.mock('../ServiceHealthCard', () => {
  return function MockServiceHealthCard({ healthStatus, onViewDetails, onTriggerRecovery }: any) {
    return (
      <div data-testid={`service-card-${healthStatus.service_name}`}>
        <span>{healthStatus.service_name}</span>
        <span>{healthStatus.status}</span>
        {onViewDetails && (
          <button onClick={() => onViewDetails(healthStatus.service_name)}>
            View Details
          </button>
        )}
        {onTriggerRecovery && (
          <button onClick={() => onTriggerRecovery(healthStatus.service_name)}>
            Trigger Recovery
          </button>
        )}
      </div>
    );
  };
});

describe('HealthOverview', () => {
  const mockData: HealthOverviewData = {
    system_status: ServiceStatusEnum.HEALTHY,
    total_services: 5,
    healthy_services: 4,
    degraded_services: 1,
    failed_services: 0,
    services: [
      {
        service_name: 'llm-service',
        status: ServiceStatusEnum.HEALTHY,
        last_check: '2025-01-19T10:00:00Z',
        response_time: 0.5
      },
      {
        service_name: 'memory-service',
        status: ServiceStatusEnum.DEGRADED,
        last_check: '2025-01-19T10:00:00Z',
        response_time: 2.1
      }
    ],
    nodes: [
      {
        node_id: 'node-123',
        node_type: NodeTypeEnum.PRIMARY,
        address: '192.168.1.100',
        capabilities: ['llm', 'memory'],
        resource_capacity: { cpu_cores: 8, memory_gb: 32 },
        current_load: 0.45,
        health_status: ServiceStatusEnum.HEALTHY,
        last_heartbeat: '2025-01-19T10:00:00Z'
      }
    ]
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders loading state when no data is provided', () => {
    render(<HealthOverview />);
    
    expect(screen.getByText('Loading health overview...')).toBeInTheDocument();
  });

  it('displays system health overview with correct statistics', () => {
    render(<HealthOverview data={mockData} />);
    
    expect(screen.getByText('System Health Overview')).toBeInTheDocument();
    expect(screen.getByText('✓ Healthy')).toBeInTheDocument();
    expect(screen.getByText('5')).toBeInTheDocument(); // Total services
    expect(screen.getByText('4')).toBeInTheDocument(); // Healthy services
    expect(screen.getByText('1')).toBeInTheDocument(); // Degraded services
    expect(screen.getByText('0')).toBeInTheDocument(); // Failed services
  });

  it('shows distributed nodes statistics when nodes are present', () => {
    render(<HealthOverview data={mockData} />);
    
    expect(screen.getByText('Distributed Nodes')).toBeInTheDocument();
    expect(screen.getByText('Healthy Nodes')).toBeInTheDocument();
  });

  it('renders service cards for each service', () => {
    render(<HealthOverview data={mockData} />);
    
    expect(screen.getByTestId('service-card-llm-service')).toBeInTheDocument();
    expect(screen.getByTestId('service-card-memory-service')).toBeInTheDocument();
  });

  it('displays message when no services are available', () => {
    const emptyData = { ...mockData, services: [] };
    render(<HealthOverview data={emptyData} />);
    
    expect(screen.getByText('No services discovered yet.')).toBeInTheDocument();
    expect(screen.getByText('Services will appear here once health monitoring is active.')).toBeInTheDocument();
  });

  it('calls onRefresh when refresh button is clicked', () => {
    const mockOnRefresh = jest.fn();
    render(<HealthOverview data={mockData} onRefresh={mockOnRefresh} />);
    
    fireEvent.click(screen.getByText('Refresh'));
    expect(mockOnRefresh).toHaveBeenCalled();
  });

  it('toggles auto-refresh when checkbox is clicked', () => {
    const mockOnRefresh = jest.fn();
    render(<HealthOverview data={mockData} onRefresh={mockOnRefresh} />);
    
    const autoRefreshCheckbox = screen.getByRole('checkbox');
    expect(autoRefreshCheckbox).toBeChecked();
    
    fireEvent.click(autoRefreshCheckbox);
    expect(autoRefreshCheckbox).not.toBeChecked();
  });

  it('calls onViewServiceDetails when service details are requested', () => {
    const mockOnViewServiceDetails = jest.fn();
    render(
      <HealthOverview 
        data={mockData} 
        onViewServiceDetails={mockOnViewServiceDetails} 
      />
    );
    
    fireEvent.click(screen.getAllByText('View Details')[0]);
    expect(mockOnViewServiceDetails).toHaveBeenCalledWith('llm-service');
  });

  it('calls onTriggerRecovery when recovery is triggered', () => {
    const mockOnTriggerRecovery = jest.fn();
    render(
      <HealthOverview 
        data={mockData} 
        onTriggerRecovery={mockOnTriggerRecovery} 
      />
    );
    
    fireEvent.click(screen.getAllByText('Trigger Recovery')[0]);
    expect(mockOnTriggerRecovery).toHaveBeenCalledWith('llm-service');
  });

  it('updates last update time when refresh is called', async () => {
    const mockOnRefresh = jest.fn();
    render(<HealthOverview data={mockData} onRefresh={mockOnRefresh} />);
    
    const initialTime = screen.getByText(/Last updated:/);
    
    fireEvent.click(screen.getByText('Refresh'));
    
    await waitFor(() => {
      const updatedTime = screen.getByText(/Last updated:/);
      expect(updatedTime).toBeInTheDocument();
    });
  });

  it('renders node details as service cards', () => {
    render(<HealthOverview data={mockData} />);
    
    expect(screen.getByText('Node Details')).toBeInTheDocument();
    // The node should be rendered as a service card with the node name format
    expect(screen.getByText(/Node: node-123/)).toBeInTheDocument();
  });

  it('displays correct system status colors', () => {
    const degradedData = { ...mockData, system_status: ServiceStatusEnum.DEGRADED };
    const { rerender } = render(<HealthOverview data={degradedData} />);
    
    expect(screen.getByText('⚠ Degraded')).toBeInTheDocument();
    
    const failedData = { ...mockData, system_status: ServiceStatusEnum.FAILED };
    rerender(<HealthOverview data={failedData} />);
    
    expect(screen.getByText('✗ Failed')).toBeInTheDocument();
  });

  it('handles auto-refresh interval correctly', async () => {
    jest.useFakeTimers();
    const mockOnRefresh = jest.fn();
    
    render(<HealthOverview data={mockData} onRefresh={mockOnRefresh} />);
    
    // Fast-forward time by 30 seconds
    jest.advanceTimersByTime(30000);
    
    await waitFor(() => {
      expect(mockOnRefresh).toHaveBeenCalled();
    });
    
    jest.useRealTimers();
  });
});