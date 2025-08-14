// Core data types for AURA Frontend Interface

// Message types
export interface Message {
  id: string;
  conversationId: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: Date;
  metadata?: {
    tokens?: number;
    processingTime?: number;
    searchResults?: SearchResult[];
    audioUrl?: string;
    files?: FileAttachment[];
  };
}

export interface SearchResult {
  title: string;
  url: string;
  snippet: string;
  relevanceScore: number;
  publishedDate?: string;
  favicon?: string;
}

export interface FileAttachment {
  id: string;
  name: string;
  type: string;
  size: number;
  url: string;
  thumbnail?: string;
}

// System monitoring types
export interface ServiceStatus {
  name: string;
  status: 'healthy' | 'degraded' | 'unhealthy' | 'unknown';
  responseTime: number;
  lastCheck: Date;
  uptime: string;
  errorMessage?: string;
  endpoint: string;
}

export interface SystemMetrics {
  timestamp: Date;
  cpu: number;
  memory: number;
  disk: number;
  requestsPerMinute: number;
  averageResponseTime: number;
  errorRate: number;
  activeConnections: number;
}

// Settings types
export interface UserSettings {
  appearance: {
    theme: 'light' | 'dark' | 'auto';
    fontSize: 'small' | 'medium' | 'large';
    compactMode: boolean;
    animations: boolean;
  };
  chat: {
    autoScroll: boolean;
    showTimestamps: boolean;
    responseFormat: 'detailed' | 'concise';
    enableSearch: boolean;
    enableVoice: boolean;
  };
  system: {
    apiEndpoints: Record<string, string>;
    timeoutMs: number;
    debugMode: boolean;
    maxRetries: number;
  };
  privacy: {
    retainHistory: boolean;
    retentionDays: number;
    shareAnalytics: boolean;
  };
}

// UI State types
export interface UIState {
  sidebarOpen: boolean;
  currentPage: 'chat' | 'knowledge' | 'system' | 'settings';
  isLoading: boolean;
  connectionStatus: 'connected' | 'disconnected' | 'reconnecting';
  notifications: Notification[];
}

export interface Notification {
  id: string;
  type: 'success' | 'error' | 'warning' | 'info';
  title: string;
  message: string;
  timestamp: Date;
  duration?: number;
}

// Chat state types
export interface ChatState {
  messages: Message[];
  currentConversationId: string;
  conversations: Conversation[];
  isStreaming: boolean;
  typingIndicator: boolean;
}

export interface Conversation {
  id: string;
  title: string;
  createdAt: Date;
  lastActivity: Date;
  messageCount: number;
  preview?: string;
}

// App state combining all states
export interface AppState {
  chat: ChatState;
  settings: UserSettings;
  ui: UIState;
  services: ServiceStatus[];
  metrics?: SystemMetrics;
}

// API Response types
export interface ApiResponse<T = any> {
  success: boolean;
  data?: T;
  error?: string;
  timestamp: Date;
}

export interface ChatResponse {
  message: Message;
  conversationId: string;
  searchResults?: SearchResult[];
}

// WebSocket event types
export interface WebSocketEvents {
  'message_stream': (chunk: string) => void;
  'message_complete': (message: Message) => void;
  'typing_start': () => void;
  'typing_stop': () => void;
  'service_status': (status: ServiceStatus) => void;
  'system_metrics': (metrics: SystemMetrics) => void;
  'error': (error: string) => void;
}

// Storage keys for persistence
export const STORAGE_KEYS = {
  SETTINGS: 'aura_settings',
  CONVERSATION: 'aura_current_conversation',
  CONVERSATIONS: 'aura_conversations',
  UI_STATE: 'aura_ui_state',
} as const;

// Default values
export const DEFAULT_SETTINGS: UserSettings = {
  appearance: {
    theme: 'auto',
    fontSize: 'medium',
    compactMode: false,
    animations: true,
  },
  chat: {
    autoScroll: true,
    showTimestamps: false,
    responseFormat: 'detailed',
    enableSearch: true,
    enableVoice: true,
  },
  system: {
    apiEndpoints: {
      chat: 'http://localhost:8080',
      search: 'http://localhost:8091',
      memory: 'http://localhost:8001',
      knowledge: 'http://localhost:8092',
      health: 'http://localhost:8097',
      neo4j: 'http://localhost:7474',
    },
    timeoutMs: 30000,
    debugMode: false,
    maxRetries: 3,
  },
  privacy: {
    retainHistory: true,
    retentionDays: 30,
    shareAnalytics: false,
  },
};

export const DEFAULT_UI_STATE: UIState = {
  sidebarOpen: true,
  currentPage: 'chat',
  isLoading: false,
  connectionStatus: 'disconnected',
  notifications: [],
};

export const DEFAULT_CHAT_STATE: ChatState = {
  messages: [],
  currentConversationId: '',
  conversations: [],
  isStreaming: false,
  typingIndicator: false,
};