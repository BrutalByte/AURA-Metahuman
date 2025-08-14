
import React from 'react';
import type { ConnectionStatus, Message, AIMode } from '../AURAInterface';
import './GUI.css';

interface GUISelectorProps {
  connectionStatus: ConnectionStatus;
  messages: Message[];
  aiMode: AIMode;
  setAiMode: (mode: AIMode) => void;
  onSendMessage: (message: string) => void;
  onToggleListening: () => void;
  isListening: boolean;
}

const ServiceStatusIndicator: React.FC<{ status: boolean; name: string }> = ({ status, name }) => (
  <div className={`service-status-item ${status ? 'online' : 'offline'}`}>
    <span className="status-light"></span>
    <span className="status-name">{name}</span>
  </div>
);

export const GUISelector: React.FC<GUISelectorProps> = ({
  connectionStatus,
  messages,
  aiMode,
  setAiMode,
  onSendMessage,
  onToggleListening,
  isListening,
}) => {
  const [inputValue, setInputValue] = React.useState('');
  const messagesEndRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setInputValue(e.target.value);
  };

  const handleSendMessage = () => {
    if (inputValue.trim()) {
      onSendMessage(inputValue);
      setInputValue('');
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      handleSendMessage();
    }
  };

  return (
    <div className={`jarvis-container mode-${aiMode.toLowerCase()}`}>
      <div className="background-effects">
        <div className="grid-overlay"></div>
        <div className="particle-field"></div>
      </div>

      <aside className="left-sidebar">
        <div className="logo-container">
          <h1 className="logo">AURA</h1>
          <p className="tagline">Advanced Unified Responsive Assistant</p>
        </div>
        <nav className="ai-mode-selector">
          <h2>SYSTEM MODE</h2>
          {(['JARVIS', 'FRIDAY', 'EDITH'] as AIMode[]).map((mode) => (
            <button
              key={mode}
              className={`mode-button ${aiMode === mode ? 'active' : ''}`}
              onClick={() => setAiMode(mode)}
            >
              {mode}
            </button>
          ))}
        </nav>
        <div className="service-status-panel">
          <h2>SERVICE STATUS</h2>
          <ServiceStatusIndicator status={connectionStatus.websocket} name="Gateway" />
          <ServiceStatusIndicator status={connectionStatus.services.llm} name="LLM" />
          <ServiceStatusIndicator status={connectionStatus.services.speech} name="Speech" />
          <ServiceStatusIndicator status={connectionStatus.services.memory} name="Memory" />
          <ServiceStatusIndicator status={connectionStatus.services.knowledge} name="Knowledge" />
          <ServiceStatusIndicator status={connectionStatus.services.search} name="Search" />
          <ServiceStatusIndicator status={connectionStatus.services.avatar} name="Avatar" />
        </div>
      </aside>

      <main className="main-content">
        <div className="chat-window">
          <div className="messages-container">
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
        <div className="input-area">
          <button 
            className={`mic-button ${isListening ? 'listening' : ''}`} 
            onClick={onToggleListening}
            aria-label={isListening ? 'Stop listening' : 'Start listening'}
          >
            <svg className="mic-icon" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
              <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/>
              <path d="M19 10v2a7 7 0 0 1-14 0v-2h2v2a5 5 0 0 0 10 0v-2z"/>
              <path d="M12 19a1 1 0 0 1-1-1v-4a1 1 0 1 1 2 0v4a1 1 0 0 1-1 1z"/>
            </svg>
          </button>
          <input
            type="text"
            className="message-input"
            placeholder="Type your message or command..."
            value={inputValue}
            onChange={handleInputChange}
            onKeyPress={handleKeyPress}
            disabled={!connectionStatus.websocket}
          />
          <button 
            className="send-button" 
            onClick={handleSendMessage} 
            disabled={!connectionStatus.websocket || !inputValue.trim()}
          >
            SEND
          </button>
        </div>
      </main>
    </div>
  );
};
