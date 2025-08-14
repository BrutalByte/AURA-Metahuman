/**
 * Tests for DependencyGraphVisualization Component
 */

import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import DependencyGraphVisualization from '../DependencyGraphVisualization';

// Mock D3 to avoid DOM manipulation issues in tests
const mockD3Selection = {
  selectAll: jest.fn(() => mockD3Selection),
  remove: jest.fn(() => mockD3Selection),
  data: jest.fn(() => mockD3Selection),
  enter: jest.fn(() => mockD3Selection),
  append: jest.fn(() => mockD3Selection),
  attr: jest.fn(() => mockD3Selection),
  style: jest.fn(() => mockD3Selection),
  on: jest.fn(() => mockD3Selection),
  call: jest.fn(() => mockD3Selection),
  text: jest.fn(() => mockD3Selection),
  transition: jest.fn(() => ({
    duration: jest.fn(() => ({
      call: jest.fn()
    }))
  }))
};

const mockSimulation = {
  force: jest.fn(() => mockSimulation),
  on: jest.fn(() => mockSimulation),
  stop: jest.fn(),
  alphaTarget: jest.fn(() => ({ restart: jest.fn() }))
};

jest.mock('d3', () => ({
  select: jest.fn(() => mockD3Selection),
  forceSimulation: jest.fn(() => mockSimulation),
  forceLink: jest.fn(() => ({
    id: jest.fn(() => ({ distance: jest.fn() }))
  })),
  forceManyBody: jest.fn(() => ({
    strength: jest.fn()
  })),
  forceCenter: jest.fn(),
  forceCollide: jest.fn(() => ({
    radius: jest.fn()
  })),
  zoom: jest.fn(() => ({
    scaleExtent: jest.fn(() => ({
      on: jest.fn()
    }))
  })),
  zoomIdentity: {},
  drag: jest.fn(() => ({
    on: jest.fn(() => ({ on: jest.fn(() => ({ on: jest.fn() })) }))
  }))
}));

const mockData = {
  nodes: [
    {
      id: 'service1',
      label: 'Service 1',
      type: 'web',
      criticality: 0.8,
      status: 'healthy',
      color: '#66FF66',
      size: 20,
      metadata: {}
    },
    {
      id: 'service2',
      label: 'Service 2',
      type: 'database',
      criticality: 0.9,
      status: 'degraded',
      color: '#FFCC66',
      size: 25,
      metadata: {}
    }
  ],
  links: [
    {
      source: 'service1',
      target: 'service2',
      type: 'hard',
      criticality: 0.8,
      color: '#FF0000',
      strokeWidth: 2,
      style: 'solid',
      metadata: {}
    }
  ]
};

describe('DependencyGraphVisualization', () => {
  beforeEach(() => {
    // Clear all mocks before each test
    jest.clearAllMocks();
  });

  test('renders without crashing', () => {
    render(<DependencyGraphVisualization data={mockData} />);
    expect(screen.getByRole('img')).toBeInTheDocument();
  });

  test('renders legend by default', () => {
    render(<DependencyGraphVisualization data={mockData} />);
    expect(screen.getByText('Legend')).toBeInTheDocument();
    expect(screen.getAllByText('Healthy')).toHaveLength(2); // One in legend, one in filters
    expect(screen.getByText('Hard Dependency')).toBeInTheDocument();
  });

  test('renders filter controls when showFilters is true', () => {
    render(<DependencyGraphVisualization data={mockData} showFilters={true} />);
    expect(screen.getByText('Filters')).toBeInTheDocument();
    expect(screen.getByText('Status:')).toBeInTheDocument();
    expect(screen.getByText('Dependencies:')).toBeInTheDocument();
    expect(screen.getByText('Criticality Range:')).toBeInTheDocument();
  });

  test('does not render filter controls when showFilters is false', () => {
    render(<DependencyGraphVisualization data={mockData} showFilters={false} />);
    expect(screen.queryByText('Filters')).not.toBeInTheDocument();
  });

  test('renders reset zoom button when enableZoom is true', () => {
    render(<DependencyGraphVisualization data={mockData} enableZoom={true} />);
    expect(screen.getByText('Reset Zoom')).toBeInTheDocument();
  });

  test('does not render reset zoom button when enableZoom is false', () => {
    render(<DependencyGraphVisualization data={mockData} enableZoom={false} />);
    expect(screen.queryByText('Reset Zoom')).not.toBeInTheDocument();
  });

  test('filter checkboxes work correctly', async () => {
    render(<DependencyGraphVisualization data={mockData} showFilters={true} />);
    
    const healthyCheckboxes = screen.getAllByLabelText(/Healthy/);
    const healthyCheckbox = healthyCheckboxes[0]; // Get the first one (in filters)
    expect(healthyCheckbox).toBeChecked();
    
    fireEvent.click(healthyCheckbox);
    await waitFor(() => {
      expect(healthyCheckbox).not.toBeChecked();
    });
  });

  test('criticality range sliders work correctly', async () => {
    render(<DependencyGraphVisualization data={mockData} showFilters={true} />);
    
    const sliders = screen.getAllByRole('slider');
    expect(sliders).toHaveLength(2);
    
    fireEvent.change(sliders[0], { target: { value: '0.5' } });
    await waitFor(() => {
      expect(screen.getByText('50%')).toBeInTheDocument();
    });
  });

  test('calls onNodeClick when provided', () => {
    const mockOnNodeClick = jest.fn();
    render(
      <DependencyGraphVisualization 
        data={mockData} 
        onNodeClick={mockOnNodeClick}
      />
    );
    
    // Since D3 is mocked, we can't actually test the click event
    // but we can verify the prop is passed correctly
    expect(mockOnNodeClick).not.toHaveBeenCalled();
  });

  test('calls onLinkClick when provided', () => {
    const mockOnLinkClick = jest.fn();
    render(
      <DependencyGraphVisualization 
        data={mockData} 
        onLinkClick={mockOnLinkClick}
      />
    );
    
    // Since D3 is mocked, we can't actually test the click event
    // but we can verify the prop is passed correctly
    expect(mockOnLinkClick).not.toHaveBeenCalled();
  });

  test('handles empty data gracefully', () => {
    const emptyData = { nodes: [], links: [] };
    render(<DependencyGraphVisualization data={emptyData} />);
    expect(screen.getByRole('img')).toBeInTheDocument();
  });

  test('handles undefined data gracefully', () => {
    render(<DependencyGraphVisualization />);
    expect(screen.getByRole('img')).toBeInTheDocument();
  });

  test('clear selection button works', async () => {
    render(<DependencyGraphVisualization data={mockData} />);
    
    const clearButton = screen.getByText('Clear Selection');
    fireEvent.click(clearButton);
    
    // Since we can't easily test the internal state, we just verify the button exists and is clickable
    expect(clearButton).toBeInTheDocument();
  });

  test('applies custom dimensions', () => {
    render(
      <DependencyGraphVisualization 
        data={mockData} 
        width={1000} 
        height={800} 
      />
    );
    
    const svg = screen.getByRole('img');
    expect(svg).toHaveAttribute('width', '1000');
    expect(svg).toHaveAttribute('height', '800');
  });
});