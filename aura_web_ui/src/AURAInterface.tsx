// src/AURAInterface.tsx

import { useState, useEffect, useRef, useCallback } from 'react';
// import { GUISelector } from './components/GUISelector';
import AvatarDisplay from './components/AvatarDisplay';
import ContainerManager from './components/ContainerManager';
import DockerDashboard from './components/docker/DockerDashboard';
import HealthOverview from './components/health_monitoring/HealthOverview';
import NetworkTopology from './components/health_monitoring/NetworkTopology';
import DependencyManagementDashboard from './components/dependency_management/DependencyManagementDashboard';
import { useHealthMonitor } from './lib/useHealthMonitor';
// import { llmClient } from './lib/grpc-web-client';

export interface Message {
  id: string;
  type: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: Date;
}

export interface ServiceStatus {
  status: string;
  details: string;
  address: string;
}

export interface ConnectionStatus {
  websocket: boolean;
  services: {
    llm: boolean;
    speech: boolean;
    memory: boolean;
    knowledge: boolean;
    search: boolean;
    avatar: boolean;
  };
}

export type AIMode = 'JARVIS' | 'FRIDAY' | 'EDITH';

type ActiveView = 'chat' | 'containers' | 'docker' | 'settings' | 'health' | 'dependencies';

function AURAInterface() {
  // Navigation state
  const [activeView, setActiveView] = useState<ActiveView>('chat');
  
  // Chat state
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isConnected, setIsConnected] = useState(false);
  const [isInitialized, setIsInitialized] = useState(false);
  const [aiMode, setAiMode] = useState('ASSISTANT');
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [serviceStatuses, setServiceStatuses] = useState<Record<string, ServiceStatus>>({});
  
  // Health Monitor state
  const { nodes, isConnected: isHealthMonitorConnected, error: healthMonitorError } = useHealthMonitor();

  // Refs
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const [welcomeMessage, setWelcomeMessage] = useState("Welcome to AURA. How can I help you today?");
  
  // Use the variables to avoid TypeScript warnings (remove in production)
  if (process.env.NODE_ENV === 'development') {
    console.log('Speaking status:', isSpeaking);
    console.log('Welcome message setter available:', !!setWelcomeMessage);
  }

  // Scroll to bottom of messages
  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  // Add message to chat
  const addMessage = useCallback((type: Message['type'], content: string) => {
    const newMessage: Message = {
      id: Date.now().toString(),
      type,
      content,
      timestamp: new Date()
    };
    setMessages(prev => [...prev, newMessage]);
  }, []);

  // Send message to LLM
  const sendMessage = useCallback(async (message: string) => {
    if (!message.trim() || !isConnected) return;
    
    addMessage('user', message);
    setInputValue('');
    
    try {
      const response = await fetch('/api/v1/chat/completions', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          messages: [{ role: 'user', content: message }],
          model: 'default',
          temperature: 0.7,
          max_tokens: 150,
          stream: false
        })
      });

      if (response.ok) {
        const data = await response.json();
        if (data.choices && data.choices.length > 0) {
          addMessage('assistant', data.choices[0].message.content);
        }
      } else {
        addMessage('system', 'Error communicating with the LLM service.');
      }
    } catch (error) {
      console.error('Error sending message:', error);
      addMessage('system', 'Error communicating with the LLM service.');
    }
  }, [addMessage, isConnected]);

  // Handle input submission
  const handleSubmit = useCallback((e: React.FormEvent) => {
    e.preventDefault();
    if (inputValue.trim()) {
      sendMessage(inputValue);
    }
  }, [inputValue, sendMessage]);

  // Check service statuses
  const checkServiceStatuses = useCallback(async () => {
    try {
      const response = await fetch('/api/status/all');
      if (response.ok) {
        const statuses = await response.json();
        setServiceStatuses(statuses);
        
        // Consider connected if at least LLM service is healthy
        const llmHealthy = statuses.llm_service?.status === 'healthy';
        setIsConnected(llmHealthy);
      }
    } catch (error) {
      console.error('Error checking service statuses:', error);
      setIsConnected(false);
    }
  }, []);

  // Initialize WebSocket connection
  const initializeWebSocket = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const ws = new WebSocket(`ws://${window.location.host}/ws/aura`);
    
    ws.onopen = () => {
      console.log('WebSocket connected');
      setIsConnected(true);
    };
    
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        
        switch (data.type) {
          case 'asr_result':
            if (data.payload?.transcript) {
              // Handle speech recognition result
              console.log('ASR Result:', data.payload.transcript);
            }
            break;
          case 'tts_started':
            setIsSpeaking(true);
            break;
          case 'tts_finished':
            setIsSpeaking(false);
            break;
          case 'avatar_update':
            // Handle avatar updates
            break;
          default:
            console.log('Unknown WebSocket message:', data);
        }
      } catch (error) {
        console.error('Error parsing WebSocket message:', error);
      }
    };
    
    ws.onclose = () => {
      console.log('WebSocket disconnected');
      setIsConnected(false);
      // Attempt to reconnect after 3 seconds
      setTimeout(initializeWebSocket, 3000);
    };
    
    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
      setIsConnected(false);
    };
    
    wsRef.current = ws;
  }, []);

  // Voice controls
  const startListening = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'start_listening' }));
      setIsListening(true);
    }
  }, []);

  const stopListening = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'stop_listening' }));
      setIsListening(false);
    }
  }, []);

  // Initialize on mount
  useEffect(() => {
    const initialize = async () => {
      await checkServiceStatuses();
      initializeWebSocket();
      setIsInitialized(true);
    };

    initialize();

    // Set up periodic status checks
    const statusInterval = setInterval(checkServiceStatuses, 10000);

    return () => {
      clearInterval(statusInterval);
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [checkServiceStatuses, initializeWebSocket]);

  // Scroll to bottom when messages change
  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  // Show loading screen during initialization
  if (!isInitialized) {
    return (
      <div className="loading-screen">
        <div className="loading-content">
          <div className="loading-spinner"></div>
          <h2>Initializing AURA...</h2>
          <p>Connecting to services and preparing the interface.</p>
        </div>
      </div>
    );
  }

  const renderActiveView = () => {
    switch (activeView) {
      case 'containers':
        return <ContainerManager />;
      case 'docker':
        return <DockerDashboard />;
      case 'health':
        return (
          <div>
            <h2 className="text-xl font-bold mb-4">Health Monitoring Status</h2>
            {isHealthMonitorConnected ? (
              <p className="text-green-600">WebSocket Connected to Health Monitor</p>
            ) : (
              <p className="text-red-600">WebSocket Disconnected from Health Monitor {healthMonitorError && `(${healthMonitorError})`}</p>
            )}
            <HealthOverview nodes={nodes} />
            <NetworkTopology nodes={nodes} />
          </div>
        );
      case 'dependencies':
        return <DependencyManagementDashboard healthMonitoringServiceUrl="http://localhost:8097" />;
      case 'settings':
        return (
          <div className="settings-view">
            <h2>Settings</h2>
            <div className="settings-content">
              <div className="setting-group">
                <h3>AI Mode</h3>
                <select 
                  value={aiMode} 
                  onChange={(e) => setAiMode(e.target.value)}
                  className="setting-select"
                >
                  <option value="ASSISTANT">Assistant</option>
                  <option value="CREATIVE">Creative</option>
                  <option value="ANALYTICAL">Analytical</option>
                </select>
              </div>
              
              <div className="setting-group">
                <h3>Service Status</h3>
                <div className="service-status-grid">
                  {Object.entries(serviceStatuses).map(([service, status]) => (
                    <div key={service} className="service-status-item">
                      <span className="service-name">{service.replace('_', ' ')}</span>
                      <span className={`service-status ${status.status}`}>
                        {status.status}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        );
      case 'chat':
      default:
        return (
          <div className="chat-and-avatar-container">
            <div className="chat-window">
              <div className="messages-container">
                <div className="message-item system">
                  <div className="message-content">
                    <p>{welcomeMessage}</p>
                  </div>
                </div>
                {messages.map((msg) => (
                  <div key={msg.id} className={`message-item ${msg.type}`}>
                    <div className="message-content">
                      <p>{msg.content}</p>
                      <span className="message-timestamp">
                        {msg.timestamp.toLocaleTimeString()}
                      </span>
                    </div>
                  </div>
                ))}
                <div ref={messagesEndRef} />
              </div>
            </div>
            <div className="avatar-container">
              <AvatarDisplay />
            </div>
          </div>
        );
    }
  };

  return (
    <div className={`jarvis-container mode-${aiMode.toLowerCase()}`}>
      <div className="background-effects">
        <div className="grid-overlay"></div>
        <div className="particle-field"></div>
      </div>

      <aside className="left-sidebar">
        <div className="sidebar-header">
          <h1 className="app-title">AURA</h1>
          <div className={`connection-status ${isConnected ? 'connected' : 'disconnected'}`}>
            <span className="status-indicator"></span>
            {isConnected ? 'Connected' : 'Disconnected'}
          </div>
        </div>

        <nav className="sidebar-nav">
          <button 
            className={`nav-item ${activeView === 'chat' ? 'active' : ''}`}
            onClick={() => setActiveView('chat')}
          >
            <span className="nav-icon">💬</span>
            Chat
          </button>
          <button 
            className={`nav-item ${activeView === 'containers' ? 'active' : ''}`}
            onClick={() => setActiveView('containers')}
          >
            <span className="nav-icon">🐳</span>
            Containers
          </button>
          <button 
            className={`nav-item ${activeView === 'docker' ? 'active' : ''}`}
            onClick={() => setActiveView('docker')}
          >
            <span className="nav-icon">🚢</span>
            Docker MCP
          </button>
          <button 
            className={`nav-item ${activeView === 'settings' ? 'active' : ''}`}
            onClick={() => setActiveView('settings')}
          >
            <span className="nav-icon">⚙️</span>
            Settings
          </button>
          <button 
            className={`nav-item ${activeView === 'health' ? 'active' : ''}`}
            onClick={() => setActiveView('health')}
          >
            <span className="nav-icon">❤️</span>
            Health
          </button>
          <button 
            className={`nav-item ${activeView === 'dependencies' ? 'active' : ''}`}
            onClick={() => setActiveView('dependencies')}
          >
            <span className="nav-icon">🔗</span>
            Dependencies
          </button>
        </nav>

        <div className="sidebar-footer">
          {/* GUISelector component would go here if needed */}
        </div>
      </aside>

      <main className="main-content">
        {renderActiveView()}
        
        {activeView === 'chat' && (
          <div className="input-area">
            <form onSubmit={handleSubmit} className="input-form">
              <div className="input-container">
                <input
                  ref={inputRef}
                  type="text"
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  placeholder="Type your message..."
                  className="message-input"
                  disabled={!isConnected}
                />
                <button
                  type="button"
                  className={`voice-button ${isListening ? 'listening' : ''}`}
                  onClick={isListening ? stopListening : startListening}
                  disabled={!isConnected}
                >
                  🎤
                </button>
                <button
                  type="submit"
                  className="send-button"
                  disabled={!isConnected || !inputValue.trim()}
                >
                  Send
                </button>
              </div>
            </form>
          </div>
        )}
      </main>
    </div>
  );
}

export default AURAInterface;