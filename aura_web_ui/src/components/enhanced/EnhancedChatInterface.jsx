import React, { useState, useRef, useEffect } from 'react';
import { 
  PaperAirplaneIcon, 
  MicrophoneIcon, 
  StopIcon,
  DocumentTextIcon,
  PhotoIcon,
  Cog6ToothIcon,
  TrashIcon,
  ArrowPathIcon
} from '@heroicons/react/24/outline';
import { useNotifications } from './NotificationSystem';
import { useLoading, LoadingSpinner } from './LoadingSystem';

const EnhancedChatInterface = () => {
  const [messages, setMessages] = useState([]);
  const [inputValue, setInputValue] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const [settings, setSettings] = useState({
    voiceEnabled: true,
    autoSpeak: false,
    theme: 'light',
    fontSize: 'medium'
  });

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);
  const fileInputRef = useRef(null);
  const mediaRecorderRef = useRef(null);

  const { showError, showSuccess, showWarning } = useNotifications();
  const { setLoading, isLoading } = useLoading();

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Initialize conversation
  useEffect(() => {
    initializeConversation();
  }, []);

  const initializeConversation = async () => {
    try {
      const response = await fetch('/api/v1/conversations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: 'New Conversation' })
      });
      
      if (response.ok) {
        const data = await response.json();
        setConversationId(data.id);
      }
    } catch (error) {
      showError('Failed to initialize conversation', error.message);
    }
  };

  const sendMessage = async (content, type = 'text') => {
    if (!content.trim() && type === 'text') return;

    const userMessage = {
      id: Date.now(),
      role: 'user',
      content,
      type,
      timestamp: new Date().toISOString()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
    setIsTyping(true);
    setLoading('chat-response', true);

    try {
      const response = await fetch('/api/v1/llm/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: [...messages, userMessage].map(msg => ({
            role: msg.role,
            content: msg.content
          })),
          conversation_id: conversationId,
          stream: false
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      
      const assistantMessage = {
        id: Date.now() + 1,
        role: 'assistant',
        content: data.choices[0].message.content,
        type: 'text',
        timestamp: new Date().toISOString(),
        usage: data.usage
      };

      setMessages(prev => [...prev, assistantMessage]);

      // Auto-speak if enabled
      if (settings.autoSpeak && settings.voiceEnabled) {
        speakText(assistantMessage.content);
      }

    } catch (error) {
      showError('Failed to send message', error.message);
      
      // Add error message to chat
      const errorMessage = {
        id: Date.now() + 1,
        role: 'system',
        content: 'Sorry, I encountered an error processing your message. Please try again.',
        type: 'error',
        timestamp: new Date().toISOString()
      };
      
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsTyping(false);
      setLoading('chat-response', false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendMessage(inputValue);
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      const audioChunks = [];

      mediaRecorder.ondataavailable = (event) => {
        audioChunks.push(event.data);
      };

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(audioChunks, { type: 'audio/wav' });
        await processAudioInput(audioBlob);
        stream.getTracks().forEach(track => track.stop());
      };

      mediaRecorderRef.current = mediaRecorder;
      mediaRecorder.start();
      setIsRecording(true);
      
    } catch (error) {
      showError('Microphone access denied', 'Please allow microphone access to use voice input.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  };

  const processAudioInput = async (audioBlob) => {
    setLoading('speech-recognition', true);
    
    try {
      const formData = new FormData();
      formData.append('audio', audioBlob, 'recording.wav');
      formData.append('language', 'en');

      const response = await fetch('/api/v1/speech/asr', {
        method: 'POST',
        body: formData
      });

      if (!response.ok) {
        throw new Error('Speech recognition failed');
      }

      const data = await response.json();
      
      if (data.text && data.text.trim()) {
        setInputValue(data.text);
        showSuccess('Speech recognized', `Confidence: ${Math.round(data.confidence * 100)}%`);
      } else {
        showWarning('No speech detected', 'Please try speaking more clearly.');
      }

    } catch (error) {
      showError('Speech recognition failed', error.message);
    } finally {
      setLoading('speech-recognition', false);
    }
  };

  const speakText = async (text) => {
    try {
      const response = await fetch('/api/v1/speech/tts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text,
          voice: 'default',
          speed: 1.0
        })
      });

      if (response.ok) {
        const data = await response.json();
        const audio = new Audio(data.audio_url);
        audio.play();
      }
    } catch (error) {
      console.error('Text-to-speech failed:', error);
    }
  };

  const handleFileUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    const maxSize = 10 * 1024 * 1024; // 10MB
    if (file.size > maxSize) {
      showError('File too large', 'Please select a file smaller than 10MB.');
      return;
    }

    setLoading('file-upload', true);

    try {
      const formData = new FormData();
      formData.append('file', file);

      const response = await fetch('/api/v1/documents/upload', {
        method: 'POST',
        body: formData
      });

      if (!response.ok) {
        throw new Error('File upload failed');
      }

      const data = await response.json();
      
      // Send file content as message
      sendMessage(`I've uploaded a file: ${file.name}. ${data.summary || ''}`, 'file');
      showSuccess('File uploaded', `${file.name} has been processed.`);

    } catch (error) {
      showError('File upload failed', error.message);
    } finally {
      setLoading('file-upload', false);
      event.target.value = '';
    }
  };

  const clearConversation = async () => {
    if (window.confirm('Are you sure you want to clear this conversation?')) {
      setMessages([]);
      await initializeConversation();
      showSuccess('Conversation cleared', 'Started a new conversation.');
    }
  };

  const regenerateResponse = async () => {
    if (messages.length < 2) return;

    const lastUserMessage = [...messages].reverse().find(msg => msg.role === 'user');
    if (!lastUserMessage) return;

    // Remove the last assistant message
    setMessages(prev => prev.filter(msg => 
      !(msg.role === 'assistant' && msg.timestamp > lastUserMessage.timestamp)
    ));

    // Regenerate response
    await sendMessage(lastUserMessage.content, lastUserMessage.type);
  };

  const formatMessage = (message) => {
    if (message.type === 'error') {
      return (
        <div className="bg-red-50 border border-red-200 rounded-lg p-3">
          <div className="text-red-800">{message.content}</div>
        </div>
      );
    }

    // Format code blocks, links, etc.
    return (
      <div className="prose prose-sm max-w-none">
        {message.content.split('\n').map((line, index) => (
          <p key={index} className="mb-2 last:mb-0">
            {line}
          </p>
        ))}
      </div>
    );
  };

  return (
    <div className="flex flex-col h-full bg-white">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-gray-200">
        <h1 className="text-lg font-semibold text-gray-900">AURA Chat</h1>
        <div className="flex items-center space-x-2">
          <button
            onClick={regenerateResponse}
            disabled={messages.length < 2}
            className="p-2 text-gray-400 hover:text-gray-600 disabled:opacity-50 disabled:cursor-not-allowed"
            title="Regenerate last response"
          >
            <ArrowPathIcon className="h-5 w-5" />
          </button>
          <button
            onClick={clearConversation}
            className="p-2 text-gray-400 hover:text-gray-600"
            title="Clear conversation"
          >
            <TrashIcon className="h-5 w-5" />
          </button>
          <button
            onClick={() => setSettings(prev => ({ ...prev, voiceEnabled: !prev.voiceEnabled }))}
            className={`p-2 ${settings.voiceEnabled ? 'text-blue-600' : 'text-gray-400'} hover:text-blue-700`}
            title="Toggle voice features"
          >
            <Cog6ToothIcon className="h-5 w-5" />
          </button>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 && (
          <div className="text-center text-gray-500 mt-8">
            <div className="text-4xl mb-4">👋</div>
            <h2 className="text-xl font-semibold mb-2">Welcome to AURA</h2>
            <p>Start a conversation by typing a message or using voice input.</p>
          </div>
        )}

        {messages.map((message) => (
          <div
            key={message.id}
            className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-xs lg:max-w-md px-4 py-2 rounded-lg ${
                message.role === 'user'
                  ? 'bg-blue-600 text-white'
                  : message.role === 'system'
                  ? 'bg-gray-100 text-gray-800'
                  : 'bg-gray-100 text-gray-800'
              }`}
            >
              {formatMessage(message)}
              <div className="text-xs opacity-70 mt-1">
                {new Date(message.timestamp).toLocaleTimeString()}
              </div>
            </div>
          </div>
        ))}

        {isTyping && (
          <div className="flex justify-start">
            <div className="bg-gray-100 rounded-lg px-4 py-2">
              <div className="flex items-center space-x-1">
                <div className="flex space-x-1">
                  <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"></div>
                  <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0.1s' }}></div>
                  <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0.2s' }}></div>
                </div>
                <span className="text-sm text-gray-600 ml-2">AURA is thinking...</span>
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="border-t border-gray-200 p-4">
        <form onSubmit={handleSubmit} className="flex items-end space-x-2">
          <div className="flex-1">
            <textarea
              ref={inputRef}
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder="Type your message..."
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 resize-none"
              rows="1"
              style={{ minHeight: '40px', maxHeight: '120px' }}
              disabled={isLoading('chat-response')}
            />
          </div>

          <div className="flex items-center space-x-1">
            {/* File Upload */}
            <input
              ref={fileInputRef}
              type="file"
              onChange={handleFileUpload}
              className="hidden"
              accept=".txt,.pdf,.doc,.docx,.md"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isLoading('file-upload')}
              className="p-2 text-gray-400 hover:text-gray-600 disabled:opacity-50"
              title="Upload file"
            >
              {isLoading('file-upload') ? (
                <LoadingSpinner size="sm" />
              ) : (
                <DocumentTextIcon className="h-5 w-5" />
              )}
            </button>

            {/* Voice Input */}
            {settings.voiceEnabled && (
              <button
                type="button"
                onClick={isRecording ? stopRecording : startRecording}
                disabled={isLoading('speech-recognition')}
                className={`p-2 ${
                  isRecording 
                    ? 'text-red-600 hover:text-red-700' 
                    : 'text-gray-400 hover:text-gray-600'
                } disabled:opacity-50`}
                title={isRecording ? 'Stop recording' : 'Start voice input'}
              >
                {isLoading('speech-recognition') ? (
                  <LoadingSpinner size="sm" />
                ) : isRecording ? (
                  <StopIcon className="h-5 w-5" />
                ) : (
                  <MicrophoneIcon className="h-5 w-5" />
                )}
              </button>
            )}

            {/* Send Button */}
            <button
              type="submit"
              disabled={!inputValue.trim() || isLoading('chat-response')}
              className="p-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
              title="Send message"
            >
              {isLoading('chat-response') ? (
                <LoadingSpinner size="sm" color="white" />
              ) : (
                <PaperAirplaneIcon className="h-5 w-5" />
              )}
            </button>
          </div>
        </form>

        {/* Status Indicators */}
        <div className="flex items-center justify-between mt-2 text-xs text-gray-500">
          <div className="flex items-center space-x-4">
            {settings.voiceEnabled && (
              <span className="flex items-center">
                <div className="w-2 h-2 bg-green-400 rounded-full mr-1"></div>
                Voice enabled
              </span>
            )}
            {conversationId && (
              <span>Conversation: {conversationId.slice(-8)}</span>
            )}
          </div>
          <div>
            Press Enter to send, Shift+Enter for new line
          </div>
        </div>
      </div>
    </div>
  );
};

export default EnhancedChatInterface;