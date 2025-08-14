/**
 * Docker Chat Integration Component
 * 
 * Provides Docker command integration with AURA's chat interface
 */

import React, { useState, useEffect } from 'react';

interface DockerCommand {
  command: string;
  description: string;
  example: string;
  category: 'container' | 'image' | 'network' | 'volume' | 'system';
}

interface DockerChatIntegrationProps {
  onSendMessage: (message: string) => void;
  onCommandExecuted?: (command: string, result: any) => void;
}

const DockerChatIntegration: React.FC<DockerChatIntegrationProps> = ({
  onSendMessage,
  onCommandExecuted
}) => {
  const [showCommands, setShowCommands] = useState(false);
  const [selectedCategory, setSelectedCategory] = useState<string>('all');
  const [searchTerm, setSearchTerm] = useState('');

  const dockerCommands: DockerCommand[] = [
    // Container commands
    {
      command: 'list containers',
      description: 'Show all Docker containers',
      example: 'list containers',
      category: 'container'
    },
    {
      command: 'start container <name>',
      description: 'Start a specific container',
      example: 'start container aura-llm-service',
      category: 'container'
    },
    {
      command: 'stop container <name>',
      description: 'Stop a specific container',
      example: 'stop container aura-llm-service',
      category: 'container'
    },
    {
      command: 'restart container <name>',
      description: 'Restart a specific container',
      example: 'restart container aura-llm-service',
      category: 'container'
    },
    {
      command: 'container logs <name>',
      description: 'Show logs for a container',
      example: 'container logs aura-llm-service',
      category: 'container'
    },
    {
      command: 'container stats <name>',
      description: 'Show resource usage for a container',
      example: 'container stats aura-llm-service',
      category: 'container'
    },
    
    // Image commands
    {
      command: 'list images',
      description: 'Show all Docker images',
      example: 'list images',
      category: 'image'
    },
    {
      command: 'pull image <name>',
      description: 'Pull a Docker image',
      example: 'pull image nginx:latest',
      category: 'image'
    },
    {
      command: 'remove image <name>',
      description: 'Remove a Docker image',
      example: 'remove image nginx:latest',
      category: 'image'
    },
    
    // Network commands
    {
      command: 'list networks',
      description: 'Show all Docker networks',
      example: 'list networks',
      category: 'network'
    },
    {
      command: 'create network <name>',
      description: 'Create a Docker network',
      example: 'create network aura-network',
      category: 'network'
    },
    
    // System commands
    {
      command: 'docker status',
      description: 'Show Docker system status',
      example: 'docker status',
      category: 'system'
    },
    {
      command: 'docker info',
      description: 'Show Docker system information',
      example: 'docker info',
      category: 'system'
    },
    {
      command: 'cleanup docker',
      description: 'Clean up unused Docker resources',
      example: 'cleanup docker',
      category: 'system'
    }
  ];

  const categories = [
    { id: 'all', name: 'All Commands', icon: '📋' },
    { id: 'container', name: 'Containers', icon: '📦' },
    { id: 'image', name: 'Images', icon: '💿' },
    { id: 'network', name: 'Networks', icon: '🌐' },
    { id: 'system', name: 'System', icon: '⚙️' }
  ];

  const filteredCommands = dockerCommands.filter(cmd => {
    const matchesCategory = selectedCategory === 'all' || cmd.category === selectedCategory;
    const matchesSearch = searchTerm === '' || 
      cmd.command.toLowerCase().includes(searchTerm.toLowerCase()) ||
      cmd.description.toLowerCase().includes(searchTerm.toLowerCase());
    return matchesCategory && matchesSearch;
  });

  const handleCommandClick = (command: DockerCommand) => {
    onSendMessage(command.example);
    setShowCommands(false);
  };

  const handleQuickAction = (action: string) => {
    onSendMessage(action);
  };

  return (
    <div className="docker-chat-integration">
      {/* Quick Actions */}
      <div className="docker-quick-actions">
        <button 
          className="quick-action-btn"
          onClick={() => handleQuickAction('list containers')}
          title="List all containers"
        >
          📦 Containers
        </button>
        <button 
          className="quick-action-btn"
          onClick={() => handleQuickAction('docker status')}
          title="Docker system status"
        >
          🐳 Status
        </button>
        <button 
          className="quick-action-btn"
          onClick={() => handleQuickAction('list images')}
          title="List all images"
        >
          💿 Images
        </button>
        <button 
          className="quick-action-btn commands-btn"
          onClick={() => setShowCommands(!showCommands)}
          title="Show all Docker commands"
        >
          📋 Commands
        </button>
      </div>

      {/* Commands Panel */}
      {showCommands && (
        <div className="docker-commands-panel">
          <div className="commands-header">
            <h3>Docker Commands</h3>
            <button 
              className="close-btn"
              onClick={() => setShowCommands(false)}
            >
              ✕
            </button>
          </div>

          {/* Search and Filter */}
          <div className="commands-controls">
            <input
              type="text"
              placeholder="Search commands..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="command-search"
            />
            
            <div className="category-filters">
              {categories.map(category => (
                <button
                  key={category.id}
                  className={`category-btn ${selectedCategory === category.id ? 'active' : ''}`}
                  onClick={() => setSelectedCategory(category.id)}
                >
                  {category.icon} {category.name}
                </button>
              ))}
            </div>
          </div>

          {/* Commands List */}
          <div className="commands-list">
            {filteredCommands.length === 0 ? (
              <div className="no-commands">
                No commands found matching your criteria.
              </div>
            ) : (
              filteredCommands.map((cmd, index) => (
                <div 
                  key={index}
                  className="command-item"
                  onClick={() => handleCommandClick(cmd)}
                >
                  <div className="command-header">
                    <span className="command-text">{cmd.command}</span>
                    <span className={`command-category ${cmd.category}`}>
                      {cmd.category}
                    </span>
                  </div>
                  <div className="command-description">
                    {cmd.description}
                  </div>
                  <div className="command-example">
                    Example: <code>{cmd.example}</code>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Help Text */}
      <div className="docker-help-text">
        <p>
          💡 <strong>Tip:</strong> You can use natural language Docker commands in the chat. 
          Try saying "show me all containers" or "restart the LLM service".
        </p>
      </div>

      <style jsx>{`
        .docker-chat-integration {
          margin: 10px 0;
          padding: 15px;
          background: #f8f9fa;
          border-radius: 8px;
          border: 1px solid #e9ecef;
        }

        .docker-quick-actions {
          display: flex;
          gap: 8px;
          margin-bottom: 10px;
          flex-wrap: wrap;
        }

        .quick-action-btn {
          padding: 8px 12px;
          background: #007bff;
          color: white;
          border: none;
          border-radius: 4px;
          cursor: pointer;
          font-size: 12px;
          transition: background-color 0.2s;
        }

        .quick-action-btn:hover {
          background: #0056b3;
        }

        .commands-btn {
          background: #28a745;
        }

        .commands-btn:hover {
          background: #1e7e34;
        }

        .docker-commands-panel {
          position: absolute;
          top: 100%;
          left: 0;
          right: 0;
          background: white;
          border: 1px solid #ddd;
          border-radius: 8px;
          box-shadow: 0 4px 12px rgba(0,0,0,0.15);
          z-index: 1000;
          max-height: 400px;
          overflow: hidden;
        }

        .commands-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          padding: 15px;
          border-bottom: 1px solid #eee;
          background: #f8f9fa;
        }

        .commands-header h3 {
          margin: 0;
          color: #333;
        }

        .close-btn {
          background: none;
          border: none;
          font-size: 18px;
          cursor: pointer;
          color: #666;
        }

        .commands-controls {
          padding: 15px;
          border-bottom: 1px solid #eee;
        }

        .command-search {
          width: 100%;
          padding: 8px 12px;
          border: 1px solid #ddd;
          border-radius: 4px;
          margin-bottom: 10px;
        }

        .category-filters {
          display: flex;
          gap: 5px;
          flex-wrap: wrap;
        }

        .category-btn {
          padding: 6px 10px;
          background: #e9ecef;
          border: none;
          border-radius: 4px;
          cursor: pointer;
          font-size: 12px;
          transition: background-color 0.2s;
        }

        .category-btn.active {
          background: #007bff;
          color: white;
        }

        .category-btn:hover {
          background: #dee2e6;
        }

        .category-btn.active:hover {
          background: #0056b3;
        }

        .commands-list {
          max-height: 250px;
          overflow-y: auto;
          padding: 10px;
        }

        .command-item {
          padding: 12px;
          border: 1px solid #eee;
          border-radius: 4px;
          margin-bottom: 8px;
          cursor: pointer;
          transition: background-color 0.2s;
        }

        .command-item:hover {
          background: #f8f9fa;
          border-color: #007bff;
        }

        .command-header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 5px;
        }

        .command-text {
          font-weight: bold;
          color: #333;
        }

        .command-category {
          padding: 2px 6px;
          border-radius: 3px;
          font-size: 10px;
          text-transform: uppercase;
          font-weight: bold;
        }

        .command-category.container { background: #e3f2fd; color: #1976d2; }
        .command-category.image { background: #f3e5f5; color: #7b1fa2; }
        .command-category.network { background: #e8f5e8; color: #388e3c; }
        .command-category.system { background: #fff3e0; color: #f57c00; }

        .command-description {
          color: #666;
          font-size: 14px;
          margin-bottom: 5px;
        }

        .command-example {
          font-size: 12px;
          color: #888;
        }

        .command-example code {
          background: #f8f9fa;
          padding: 2px 4px;
          border-radius: 3px;
          font-family: monospace;
        }

        .no-commands {
          text-align: center;
          color: #666;
          padding: 20px;
        }

        .docker-help-text {
          margin-top: 10px;
          padding: 10px;
          background: #e7f3ff;
          border-radius: 4px;
          border-left: 4px solid #007bff;
        }

        .docker-help-text p {
          margin: 0;
          font-size: 13px;
          color: #0056b3;
        }
      `}</style>
    </div>
  );
};

export default DockerChatIntegration;