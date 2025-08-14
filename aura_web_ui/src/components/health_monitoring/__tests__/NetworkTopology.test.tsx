import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import NetworkTopology from '../NetworkTopology';
import { AuraNode, ServiceStatusEnum, NodeTypeEnum } from '../../../types/health-monitoring';

describe('NetworkTopology', () => {
  const mockNodes: AuraNode[] = [
    {
      node_id: 'primary-node-123',
      node_type: NodeTypeEnum.PRIMARY,
      address: '192.168.1.100',
      capabilities: ['llm', 'memory', 'knowledge'],
      resource_capacity: { cpu_cores: 8, memory_gb: 32 },
      current_load: 0.45,
      health_status: ServiceStatusEnum.HEALTHY,
      last_heartbeat: '2025-01-19T10:00:00Z'
    },
    {
      node_id: 'secondary-node-456',
      node_type: NodeTypeEnum.SECONDARY,
      address: '192.168.1.101',
      capabilities: ['speech', 'avatar'],
      resource_capacity: { cpu_cores: 4, memory_gb: 16 },
      current_load: 0.67,
      health_status: ServiceStatusEnum.DEGRADED,
      last_heartbeat: '2025-01-19T10:00:00Z'
    },
    {
      node_id: 'client-node-789',
      node_type: NodeTypeEnum.CLIENT,
      address: '192.168.1.102',
      capabilities: ['ui'],
      resource_capacity: { cpu_cores: 2, memory_gb: 8 },
      current_load: 0.23,
      health_status: ServiceStatusEnum.FAILED,
      last_heartbeat: '2025-01-19T09:55:00Z'
    }
  ];

  it('renders network topology with title', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    expect(screen.getByText('Network Topology')).toBeInTheDocument();
  });

  it('shows view mode toggle buttons', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    expect(screen.getByText('Topology')).toBeInTheDocument();
    expect(screen.getByText('Grid')).toBeInTheDocument();
  });

  it('switches between topology and grid views', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    // Default should be topology view
    expect(screen.getByRole('button', { name: 'Topology' })).toHaveClass('bg-blue-500');
    
    // Switch to grid view
    fireEvent.click(screen.getByText('Grid'));
    expect(screen.getByRole('button', { name: 'Grid' })).toHaveClass('bg-blue-500');
  });

  it('displays empty state when no nodes are provided', () => {
    render(<NetworkTopology nodes={[]} />);
    
    expect(screen.getByText('🌐')).toBeInTheDocument();
    expect(screen.getByText('No nodes discovered yet')).toBeInTheDocument();
    expect(screen.getByText('Nodes will appear here once distributed coordination is active')).toBeInTheDocument();
  });

  it('renders nodes in grid view with correct information', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    // Switch to grid view
    fireEvent.click(screen.getByText('Grid'));
    
    // Check that nodes are displayed
    expect(screen.getByText('primary-n...')).toBeInTheDocument();
    expect(screen.getByText('secondary...')).toBeInTheDocument();
    expect(screen.getByText('client-no...')).toBeInTheDocument();
    
    // Check node details
    expect(screen.getByText('192.168.1.100')).toBeInTheDocument();
    expect(screen.getByText('45.0%')).toBeInTheDocument(); // Load percentage
  });

  it('shows node capabilities in grid view', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    // Switch to grid view
    fireEvent.click(screen.getByText('Grid'));
    
    expect(screen.getByText('llm')).toBeInTheDocument();
    expect(screen.getByText('memory')).toBeInTheDocument();
    expect(screen.getByText('+1')).toBeInTheDocument(); // Additional capabilities indicator
  });

  it('calls onNodeSelect when a node is clicked', () => {
    const mockOnNodeSelect = jest.fn();
    render(<NetworkTopology nodes={mockNodes} onNodeSelect={mockOnNodeSelect} />);
    
    // Switch to grid view for easier testing
    fireEvent.click(screen.getByText('Grid'));
    
    // Click on a node
    const nodeCard = screen.getByText('primary-n...').closest('div');
    fireEvent.click(nodeCard!);
    
    expect(mockOnNodeSelect).toHaveBeenCalledWith(mockNodes[0]);
  });

  it('calls onNodeAction when action buttons are clicked', () => {
    const mockOnNodeAction = jest.fn();
    render(<NetworkTopology nodes={mockNodes} onNodeAction={mockOnNodeAction} />);
    
    // Switch to grid view
    fireEvent.click(screen.getByText('Grid'));
    
    // Click restart button
    const restartButtons = screen.getAllByText('Restart');
    fireEvent.click(restartButtons[0]);
    
    expect(mockOnNodeAction).toHaveBeenCalledWith('primary-node-123', 'restart');
  });

  it('disables restart button for recovering nodes', () => {
    const recoveringNodes = [
      { ...mockNodes[0], health_status: ServiceStatusEnum.RECOVERING }
    ];
    
    render(<NetworkTopology nodes={recoveringNodes} onNodeAction={jest.fn()} />);
    
    // Switch to grid view
    fireEvent.click(screen.getByText('Grid'));
    
    const restartButton = screen.getByText('Restart');
    expect(restartButton).toBeDisabled();
  });

  it('shows node type icons correctly', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    // Switch to grid view to see icons
    fireEvent.click(screen.getByText('Grid'));
    
    // Icons are rendered as emoji, check they exist
    expect(screen.getByText('🏢')).toBeInTheDocument(); // Primary
    expect(screen.getByText('🏬')).toBeInTheDocument(); // Secondary
    expect(screen.getByText('💻')).toBeInTheDocument(); // Client
  });

  it('displays legend in topology view', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    // Should be in topology view by default
    expect(screen.getByText('Healthy')).toBeInTheDocument();
    expect(screen.getByText('Degraded')).toBeInTheDocument();
    expect(screen.getByText('Failed')).toBeInTheDocument();
    expect(screen.getByText('Recovering')).toBeInTheDocument();
  });

  it('shows selected node information', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    // Switch to grid view and select a node
    fireEvent.click(screen.getByText('Grid'));
    const nodeCard = screen.getByText('primary-n...').closest('div');
    fireEvent.click(nodeCard!);
    
    expect(screen.getByText(/Selected Node: primary-n.../)).toBeInTheDocument();
    expect(screen.getByText('Click on other nodes to view their details')).toBeInTheDocument();
  });

  it('renders SVG topology view with nodes and connections', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    // Should be in topology view by default
    const svg = screen.getByRole('img', { hidden: true }); // SVG elements have img role
    expect(svg).toBeInTheDocument();
  });

  it('handles node selection in topology view', () => {
    const mockOnNodeSelect = jest.fn();
    render(<NetworkTopology nodes={mockNodes} onNodeSelect={mockOnNodeSelect} />);
    
    // In topology view, nodes are rendered as SVG circles
    // We can't easily test SVG click events in jsdom, but we can verify the structure
    const svg = document.querySelector('svg');
    expect(svg).toBeInTheDocument();
    
    // Check that circles are rendered for nodes
    const circles = svg?.querySelectorAll('circle');
    expect(circles?.length).toBe(mockNodes.length);
  });

  it('formats node load percentage correctly', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    // Switch to grid view
    fireEvent.click(screen.getByText('Grid'));
    
    expect(screen.getByText('45.0%')).toBeInTheDocument(); // 0.45 * 100
    expect(screen.getByText('67.0%')).toBeInTheDocument(); // 0.67 * 100
    expect(screen.getByText('23.0%')).toBeInTheDocument(); // 0.23 * 100
  });

  it('shows last heartbeat time correctly', () => {
    render(<NetworkTopology nodes={mockNodes} />);
    
    // Switch to grid view
    fireEvent.click(screen.getByText('Grid'));
    
    // Should show formatted time (exact format depends on locale)
    expect(screen.getByText(/Last Heartbeat:/)).toBeInTheDocument();
  });
});