/**
 * Tests for DockerChatIntegration component
 */

import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import DockerChatIntegration from '../DockerChatIntegration';

describe('DockerChatIntegration', () => {
  const mockOnSendMessage = jest.fn();
  const mockOnCommandExecuted = jest.fn();

  beforeEach(() => {
    mockOnSendMessage.mockClear();
    mockOnCommandExecuted.mockClear();
  });

  it('renders quick action buttons', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    expect(screen.getByText('📦 Containers')).toBeInTheDocument();
    expect(screen.getByText('🐳 Status')).toBeInTheDocument();
    expect(screen.getByText('💿 Images')).toBeInTheDocument();
    expect(screen.getByText('📋 Commands')).toBeInTheDocument();
  });

  it('sends message when quick action button is clicked', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    fireEvent.click(screen.getByText('📦 Containers'));
    expect(mockOnSendMessage).toHaveBeenCalledWith('list containers');

    fireEvent.click(screen.getByText('🐳 Status'));
    expect(mockOnSendMessage).toHaveBeenCalledWith('docker status');

    fireEvent.click(screen.getByText('💿 Images'));
    expect(mockOnSendMessage).toHaveBeenCalledWith('list images');
  });

  it('shows commands panel when commands button is clicked', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    fireEvent.click(screen.getByText('📋 Commands'));
    expect(screen.getByText('Docker Commands')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('Search commands...')).toBeInTheDocument();
  });

  it('hides commands panel when close button is clicked', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    // Open commands panel
    fireEvent.click(screen.getByText('📋 Commands'));
    expect(screen.getByText('Docker Commands')).toBeInTheDocument();

    // Close commands panel
    fireEvent.click(screen.getByText('✕'));
    expect(screen.queryByText('Docker Commands')).not.toBeInTheDocument();
  });

  it('filters commands by search term', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    // Open commands panel
    fireEvent.click(screen.getByText('📋 Commands'));

    // Search for container commands
    const searchInput = screen.getByPlaceholderText('Search commands...');
    fireEvent.change(searchInput, { target: { value: 'container' } });

    // Should show container-related commands
    expect(screen.getByText('list containers')).toBeInTheDocument();
    expect(screen.getByText('start container <name>')).toBeInTheDocument();
    
    // Should not show image commands
    expect(screen.queryByText('list images')).not.toBeInTheDocument();
  });

  it('filters commands by category', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    // Open commands panel
    fireEvent.click(screen.getByText('📋 Commands'));

    // Filter by container category
    fireEvent.click(screen.getByText('📦 Containers'));

    // Should show container commands
    expect(screen.getByText('list containers')).toBeInTheDocument();
    expect(screen.getByText('start container <name>')).toBeInTheDocument();
    
    // Should not show image commands
    expect(screen.queryByText('list images')).not.toBeInTheDocument();
  });

  it('sends command when command item is clicked', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    // Open commands panel
    fireEvent.click(screen.getByText('📋 Commands'));

    // Click on a command
    fireEvent.click(screen.getByText('list containers'));

    expect(mockOnSendMessage).toHaveBeenCalledWith('list containers');
    
    // Commands panel should close after clicking a command
    expect(screen.queryByText('Docker Commands')).not.toBeInTheDocument();
  });

  it('displays help text', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    expect(screen.getByText(/You can use natural language Docker commands/)).toBeInTheDocument();
    expect(screen.getByText(/show me all containers/)).toBeInTheDocument();
  });

  it('shows all categories in filter buttons', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    // Open commands panel
    fireEvent.click(screen.getByText('📋 Commands'));

    expect(screen.getByText('📋 All Commands')).toBeInTheDocument();
    expect(screen.getByText('📦 Containers')).toBeInTheDocument();
    expect(screen.getByText('💿 Images')).toBeInTheDocument();
    expect(screen.getByText('🌐 Networks')).toBeInTheDocument();
    expect(screen.getByText('⚙️ System')).toBeInTheDocument();
  });

  it('applies active class to selected category', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    // Open commands panel
    fireEvent.click(screen.getByText('📋 Commands'));

    // All Commands should be active by default
    const allCommandsBtn = screen.getByText('📋 All Commands');
    expect(allCommandsBtn).toHaveClass('active');

    // Click on Containers category
    const containersBtn = screen.getByText('📦 Containers');
    fireEvent.click(containersBtn);

    expect(containersBtn).toHaveClass('active');
    expect(allCommandsBtn).not.toHaveClass('active');
  });

  it('shows no commands message when search yields no results', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    // Open commands panel
    fireEvent.click(screen.getByText('📋 Commands'));

    // Search for non-existent command
    const searchInput = screen.getByPlaceholderText('Search commands...');
    fireEvent.change(searchInput, { target: { value: 'nonexistent' } });

    expect(screen.getByText('No commands found matching your criteria.')).toBeInTheDocument();
  });

  it('displays command details correctly', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
        onCommandExecuted={mockOnCommandExecuted}
      />
    );

    // Open commands panel
    fireEvent.click(screen.getByText('📋 Commands'));

    // Check that command details are displayed
    expect(screen.getByText('Show all Docker containers')).toBeInTheDocument();
    expect(screen.getByText('Example:')).toBeInTheDocument();
    expect(screen.getByText('container')).toBeInTheDocument(); // category badge
  });

  it('handles empty onCommandExecuted prop', () => {
    render(
      <DockerChatIntegration 
        onSendMessage={mockOnSendMessage}
      />
    );

    // Should not crash when onCommandExecuted is not provided
    fireEvent.click(screen.getByText('📦 Containers'));
    expect(mockOnSendMessage).toHaveBeenCalledWith('list containers');
  });
});