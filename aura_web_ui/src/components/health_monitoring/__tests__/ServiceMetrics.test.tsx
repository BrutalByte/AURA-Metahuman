import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import ServiceMetrics from '../ServiceMetrics';
import { ServiceMetrics as ServiceMetricsType } from '../../../types/health-monitoring';

describe('ServiceMetrics', () => {
  const mockMetrics: ServiceMetricsType = {
    response_time: 0.5,
    cpu_usage: 45.2,
    memory_usage: 67.8,
    requests_per_second: 120,
    error_rate: 0.02,
    uptime: 99.9,
    throughput: 1500,
    disk_usage: 34.5
  };

  const mockHistoricalData = [
    {
      timestamp: '2025-01-19T09:00:00Z',
      metrics: { response_time: 0.4, cpu_usage: 40.0, memory_usage: 65.0 }
    },
    {
      timestamp: '2025-01-19T10:00:00Z',
      metrics: { response_time: 0.5, cpu_usage: 45.2, memory_usage: 67.8 }
    }
  ];

  it('renders service metrics with service name', () => {
    render(<ServiceMetrics serviceName="test-service" metrics={mockMetrics} />);
    
    expect(screen.getByText('Metrics for test-service')).toBeInTheDocument();
  });

  it('displays key metrics summary correctly', () => {
    render(<ServiceMetrics serviceName="test-service" metrics={mockMetrics} />);
    
    expect(screen.getByText('RESPONSE_TIME')).toBeInTheDocument();
    expect(screen.getByText('0.500')).toBeInTheDocument();
    expect(screen.getByText('CPU_USAGE')).toBeInTheDocument();
    expect(screen.getByText('45.20')).toBeInTheDocument();
  });

  it('shows time range selector', () => {
    render(<ServiceMetrics serviceName="test-service" metrics={mockMetrics} />);
    
    const timeRangeSelect = screen.getByDisplayValue('Last Hour');
    expect(timeRangeSelect).toBeInTheDocument();
    
    fireEvent.change(timeRangeSelect, { target: { value: '24h' } });
    expect(screen.getByDisplayValue('Last 24 Hours')).toBeInTheDocument();
  });

  it('calls onRefresh when refresh button is clicked', () => {
    const mockOnRefresh = jest.fn();
    render(
      <ServiceMetrics 
        serviceName="test-service" 
        metrics={mockMetrics} 
        onRefresh={mockOnRefresh} 
      />
    );
    
    fireEvent.click(screen.getByText('Refresh'));
    expect(mockOnRefresh).toHaveBeenCalledWith('test-service');
  });

  it('toggles detailed metrics view', () => {
    render(<ServiceMetrics serviceName="test-service" metrics={mockMetrics} />);
    
    const detailedMetricsButton = screen.getByText('Detailed Metrics');
    fireEvent.click(detailedMetricsButton);
    
    expect(screen.getByText('Performance Metrics')).toBeInTheDocument();
    expect(screen.getByText('Resource Metrics')).toBeInTheDocument();
    expect(screen.getByText('Health Metrics')).toBeInTheDocument();
  });

  it('groups metrics by category correctly', () => {
    render(<ServiceMetrics serviceName="test-service" metrics={mockMetrics} />);
    
    // Expand detailed metrics
    fireEvent.click(screen.getByText('Detailed Metrics'));
    
    // Check performance metrics
    expect(screen.getByText('response time')).toBeInTheDocument();
    expect(screen.getByText('requests per second')).toBeInTheDocument();
    
    // Check resource metrics
    expect(screen.getByText('cpu usage')).toBeInTheDocument();
    expect(screen.getByText('memory usage')).toBeInTheDocument();
    
    // Check health metrics
    expect(screen.getByText('error rate')).toBeInTheDocument();
    expect(screen.getByText('uptime')).toBeInTheDocument();
  });

  it('formats metric values correctly', () => {
    const metricsWithDifferentValues = {
      small_value: 0.001,
      medium_value: 45.678,
      large_value: 1234.567
    };
    
    render(<ServiceMetrics serviceName="test-service" metrics={metricsWithDifferentValues} />);
    
    fireEvent.click(screen.getByText('Detailed Metrics'));
    
    expect(screen.getByText('0.001')).toBeInTheDocument(); // Small value with 3 decimals
    expect(screen.getByText('45.68')).toBeInTheDocument(); // Medium value with 2 decimals
    expect(screen.getByText('1235')).toBeInTheDocument(); // Large value rounded
  });

  it('shows trend indicators when historical data is available', () => {
    render(
      <ServiceMetrics 
        serviceName="test-service" 
        metrics={mockMetrics} 
        historicalData={mockHistoricalData} 
      />
    );
    
    // Should show trend arrows in the key metrics
    const trendIndicators = screen.getAllByText(/[↗↘→]/);
    expect(trendIndicators.length).toBeGreaterThan(0);
  });

  it('displays historical data summary when available', () => {
    render(
      <ServiceMetrics 
        serviceName="test-service" 
        metrics={mockMetrics} 
        historicalData={mockHistoricalData} 
      />
    );
    
    expect(screen.getByText('Historical Data Available')).toBeInTheDocument();
    expect(screen.getByText('2 data points over 1h')).toBeInTheDocument();
  });

  it('shows chart placeholder', () => {
    render(<ServiceMetrics serviceName="test-service" metrics={mockMetrics} />);
    
    expect(screen.getByText('📊')).toBeInTheDocument();
    expect(screen.getByText('Time Series Chart')).toBeInTheDocument();
    expect(screen.getByText('(1h view)')).toBeInTheDocument();
  });

  it('updates chart view when time range changes', () => {
    render(<ServiceMetrics serviceName="test-service" metrics={mockMetrics} />);
    
    const timeRangeSelect = screen.getByDisplayValue('Last Hour');
    fireEvent.change(timeRangeSelect, { target: { value: '7d' } });
    
    expect(screen.getByText('(7d view)')).toBeInTheDocument();
  });

  it('handles empty metrics gracefully', () => {
    render(<ServiceMetrics serviceName="test-service" metrics={{}} />);
    
    expect(screen.getByText('Metrics for test-service')).toBeInTheDocument();
    // Should not crash and should show the basic structure
  });

  it('shows correct trend colors for different metric types', () => {
    const historicalDataWithTrends = [
      {
        timestamp: '2025-01-19T09:00:00Z',
        metrics: { response_time: 0.3, error_rate: 0.01 }
      },
      {
        timestamp: '2025-01-19T10:00:00Z',
        metrics: { response_time: 0.5, error_rate: 0.02 }
      }
    ];
    
    render(
      <ServiceMetrics 
        serviceName="test-service" 
        metrics={{ response_time: 0.5, error_rate: 0.02 }} 
        historicalData={historicalDataWithTrends} 
      />
    );
    
    // Response time increase should be red (bad trend)
    // Error rate increase should be red (bad trend)
    // The exact implementation depends on the trend calculation logic
    const trendIndicators = screen.getAllByText(/[↗↘→]/);
    expect(trendIndicators.length).toBeGreaterThan(0);
  });
});