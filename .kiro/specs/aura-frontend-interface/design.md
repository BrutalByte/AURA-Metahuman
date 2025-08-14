# AURA Frontend Interface Design Document

## Overview

This design document outlines the architecture, components, and technical implementation for the AURA frontend interface. The design follows modern React patterns with Next.js 14+, emphasizing real-time communication, multi-modal interaction, and comprehensive system monitoring.

## Architecture

### High-Level Architecture

```mermaid
graph TB
    subgraph "Frontend Application"
        UI[React UI Components]
        State[Zustand State Management]
        Query[React Query Cache]
        Socket[Socket.io Client]
        Audio[Web Audio API]
    end
    
    subgraph "AURA Backend Services"
        LLM[LLM Service :8080]
        Search[Search Service :8091]
        Memory[Memory Service :8001]
        Knowledge[Knowledge Service :8092]
        Health[Health Monitor :8097]
        Neo4j[Neo4j Database :7474]
    end
    
    UI --> State
    UI --> Query
    UI --> Socket
    UI --> Audio
    
    Socket --> LLM
    Query --> Search
    Query --> Memory
    Query --> Knowledge
    Query --> Health
    Query --> Neo4j
```

### Technology Stack

- **Framework**: Next.js 14+ with App Router and TypeScript
- **UI Library**: React 18+ with shadcn/ui components
- **Styling**: Tailwind CSS with CSS variables for theming
- **State Management**: Zustand for client state, React Query for server state
- **Real-time**: Socket.io for WebSocket communication
- **Visualization**: D3.js for knowledge graphs, Recharts for monitoring
- **Audio**: Web Audio API with MediaRecorder for voice features
- **Build**: Next.js with Turbopack for fast development

## Components and Interfaces

### Core Component Hierarchy

```
App
├── Layout
│   ├── Sidebar
│   │   ├── NavigationItem
│   │   └── StatusIndicator
│   ├── Header
│   │   ├── ThemeToggle
│   │   └── UserMenu
│   └── MainContent
├── ChatPage
│   ├── ChatContainer
│   │   ├── MessageList
│   │   │   └── MessageBubble
│   │   │       ├── TextMessage
│   │   │       ├── CodeBlock
│   │   │       └── SearchResults
│   │   └── ChatInput
│   │       ├── TextArea
│   │       ├── VoiceRecorder
│   │       ├── FileUpload
│   │       └── SendButton
├── KnowledgePage
│   ├── KnowledgeGraph
│   │   ├── GraphCanvas
│   │   ├── NodeDetails
│   │   └── GraphControls
│   └── SearchOverlay
├── SystemPage
│   ├── SystemDashboard
│   │   ├── ServiceGrid
│   │   │   └── ServiceCard
│   │   ├── MetricsCharts
│   │   └── LogViewer
└── SettingsPage
    ├── SettingsPanel
    │   ├── AppearanceSettings
    │   ├── ChatSettings
    │   ├── SystemSettings
    │   └── PrivacySettings
```

### Component Specifications

#### ChatContainer
```typescript
interface ChatContainerProps {
  conversationId: string;
  onMessageSent: (message: Message) => void;
}

const ChatContainer: React.FC<ChatContainerProps> = ({
  conversationId,
  onMessageSent
}) => {
  const { messages, isStreaming } = useChatStream(conversationId);
  const { sendMessage } = useChatActions();
  
  return (
    <div className="flex flex-col h-full">
      <MessageList messages={messages} isStreaming={isStreaming} />
      <ChatInput onSend={sendMessage} disabled={isStreaming} />
    </div>
  );
};
```

#### VoiceRecorder
```typescript
interface VoiceRecorderProps {
  onRecordingComplete: (audioBlob: Blob) => void;
  onTranscription: (text: string) => void;
}

const VoiceRecorder: React.FC<VoiceRecorderProps> = ({
  onRecordingComplete,
  onTranscription
}) => {
  const {
    isRecording,
    audioLevel,
    startRecording,
    stopRecording
  } = useVoiceRecorder();
  
  return (
    <Button
      variant={isRecording ? "destructive" : "outline"}
      size="icon"
      onClick={isRecording ? stopRecording : startRecording}
    >
      <Mic className={cn("h-4 w-4", isRecording && "animate-pulse")} />
      {isRecording && (
        <div className="absolute inset-0 rounded-full border-2 border-red-500 animate-ping" />
      )}
    </Button>
  );
};
```

#### KnowledgeGraph
```typescript
interface KnowledgeGraphProps {
  data: GraphData;
  onNodeSelect: (node: GraphNode) => void;
  searchQuery?: string;
}

const KnowledgeGraph: React.FC<KnowledgeGraphProps> = ({
  data,
  onNodeSelect,
  searchQuery
}) => {
  const svgRef = useRef<SVGSVGElement>(null);
  const { simulation, nodes, links } = useD3ForceSimulation(data);
  
  useEffect(() => {
    if (!svgRef.current) return;
    
    const svg = d3.select(svgRef.current);
    // D3.js graph rendering logic
    renderGraph(svg, nodes, links, simulation);
  }, [data, nodes, links, simulation]);
  
  return (
    <div className="relative w-full h-full">
      <svg ref={svgRef} className="w-full h-full" />
      <GraphControls onZoom={handleZoom} onReset={handleReset} />
    </div>
  );
};
```

#### SystemDashboard
```typescript
interface SystemDashboardProps {
  services: ServiceStatus[];
  metrics: SystemMetrics;
}

const SystemDashboard: React.FC<SystemDashboardProps> = ({
  services,
  metrics
}) => {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-6">
      <ServiceGrid services={services} />
      <MetricsCharts metrics={metrics} />
      <LogViewer />
    </div>
  );
};
```

## Data Models

### Core Data Types

```typescript
// Message types
interface Message {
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

interface SearchResult {
  title: string;
  url: string;
  snippet: string;
  relevanceScore: number;
  publishedDate?: string;
  favicon?: string;
}

interface FileAttachment {
  id: string;
  name: string;
  type: string;
  size: number;
  url: string;
  thumbnail?: string;
}

// Knowledge graph types
interface GraphNode {
  id: string;
  label: string;
  type: string;
  properties: Record<string, any>;
  x?: number;
  y?: number;
  fx?: number;
  fy?: number;
}

interface GraphLink {
  source: string | GraphNode;
  target: string | GraphNode;
  type: string;
  strength: number;
  properties?: Record<string, any>;
}

interface GraphData {
  nodes: GraphNode[];
  links: GraphLink[];
}

// System monitoring types
interface ServiceStatus {
  name: string;
  status: 'healthy' | 'degraded' | 'unhealthy' | 'unknown';
  responseTime: number;
  lastCheck: Date;
  uptime: string;
  errorMessage?: string;
  endpoint: string;
}

interface SystemMetrics {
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
interface UserSettings {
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
```

## Error Handling

### Error Boundary Strategy

```typescript
class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { hasError: boolean; error?: Error }
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    console.error('Error caught by boundary:', error, errorInfo);
    // Send to error reporting service
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex flex-col items-center justify-center h-full p-8">
          <AlertTriangle className="h-12 w-12 text-red-500 mb-4" />
          <h2 className="text-xl font-semibold mb-2">Something went wrong</h2>
          <p className="text-muted-foreground mb-4">
            An unexpected error occurred. Please refresh the page.
          </p>
          <Button onClick={() => window.location.reload()}>
            Refresh Page
          </Button>
        </div>
      );
    }

    return this.props.children;
  }
}
```

### API Error Handling

```typescript
// Custom hook for API error handling
const useApiError = () => {
  const { toast } = useToast();
  
  const handleError = useCallback((error: unknown) => {
    if (error instanceof AxiosError) {
      const message = error.response?.data?.message || error.message;
      toast({
        title: "API Error",
        description: message,
        variant: "destructive",
      });
    } else if (error instanceof Error) {
      toast({
        title: "Error",
        description: error.message,
        variant: "destructive",
      });
    } else {
      toast({
        title: "Unknown Error",
        description: "An unexpected error occurred",
        variant: "destructive",
      });
    }
  }, [toast]);
  
  return { handleError };
};

// Retry logic with exponential backoff
const useRetryableRequest = <T>(
  requestFn: () => Promise<T>,
  maxRetries = 3
) => {
  const [attempt, setAttempt] = useState(0);
  const { handleError } = useApiError();
  
  const executeRequest = useCallback(async (): Promise<T> => {
    try {
      const result = await requestFn();
      setAttempt(0); // Reset on success
      return result;
    } catch (error) {
      if (attempt < maxRetries) {
        const delay = Math.pow(2, attempt) * 1000; // Exponential backoff
        await new Promise(resolve => setTimeout(resolve, delay));
        setAttempt(prev => prev + 1);
        return executeRequest();
      } else {
        handleError(error);
        throw error;
      }
    }
  }, [requestFn, attempt, maxRetries, handleError]);
  
  return { executeRequest, attempt };
};
```

## Testing Strategy

### Testing Pyramid

1. **Unit Tests (70%)**
   - Component logic and rendering
   - Custom hooks functionality
   - Utility functions
   - State management

2. **Integration Tests (20%)**
   - API integration
   - Component interactions
   - WebSocket communication
   - File upload/download

3. **End-to-End Tests (10%)**
   - Complete user workflows
   - Cross-browser compatibility
   - Performance testing
   - Accessibility testing

### Test Examples

```typescript
// Component unit test
describe('ChatInput', () => {
  it('should send message on Enter key press', async () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} />);
    
    const input = screen.getByPlaceholderText('Type your message...');
    await user.type(input, 'Hello AURA{enter}');
    
    expect(onSend).toHaveBeenCalledWith('Hello AURA');
  });
  
  it('should start voice recording on microphone click', async () => {
    const mockGetUserMedia = vi.fn().mockResolvedValue({});
    Object.defineProperty(navigator, 'mediaDevices', {
      value: { getUserMedia: mockGetUserMedia }
    });
    
    render(<ChatInput onSend={vi.fn()} />);
    
    const micButton = screen.getByRole('button', { name: /microphone/i });
    await user.click(micButton);
    
    expect(mockGetUserMedia).toHaveBeenCalledWith({ audio: true });
  });
});

// Integration test
describe('Chat Integration', () => {
  it('should send message and receive response', async () => {
    const mockSocket = {
      emit: vi.fn(),
      on: vi.fn(),
      disconnect: vi.fn()
    };
    
    vi.mocked(io).mockReturnValue(mockSocket as any);
    
    render(<ChatContainer conversationId="test-123" />);
    
    const input = screen.getByPlaceholderText('Type your message...');
    await user.type(input, 'Hello{enter}');
    
    expect(mockSocket.emit).toHaveBeenCalledWith('send_message', {
      message: 'Hello',
      conversationId: 'test-123'
    });
  });
});

// E2E test with Playwright
test('complete chat workflow', async ({ page }) => {
  await page.goto('/');
  
  // Send a message
  await page.fill('[placeholder="Type your message..."]', 'Hello AURA');
  await page.press('[placeholder="Type your message..."]', 'Enter');
  
  // Wait for response
  await page.waitForSelector('[data-testid="ai-message"]');
  
  // Verify message appears
  const messages = await page.locator('[data-testid="message"]').count();
  expect(messages).toBeGreaterThan(1);
});
```

## Performance Optimization

### Code Splitting Strategy

```typescript
// Lazy load heavy components
const KnowledgeGraph = lazy(() => import('./components/KnowledgeGraph'));
const SystemDashboard = lazy(() => import('./components/SystemDashboard'));
const SettingsPanel = lazy(() => import('./components/SettingsPanel'));

// Route-based code splitting
const ChatPage = lazy(() => import('./pages/ChatPage'));
const KnowledgePage = lazy(() => import('./pages/KnowledgePage'));
const SystemPage = lazy(() => import('./pages/SystemPage'));
```

### Virtual Scrolling for Messages

```typescript
const MessageList: React.FC<{ messages: Message[] }> = ({ messages }) => {
  const parentRef = useRef<HTMLDivElement>(null);
  
  const rowVirtualizer = useVirtualizer({
    count: messages.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => 100, // Estimated message height
    overscan: 5,
  });
  
  return (
    <div ref={parentRef} className="h-full overflow-auto">
      <div
        style={{
          height: `${rowVirtualizer.getTotalSize()}px`,
          width: '100%',
          position: 'relative',
        }}
      >
        {rowVirtualizer.getVirtualItems().map((virtualItem) => (
          <div
            key={virtualItem.key}
            style={{
              position: 'absolute',
              top: 0,
              left: 0,
              width: '100%',
              height: `${virtualItem.size}px`,
              transform: `translateY(${virtualItem.start}px)`,
            }}
          >
            <MessageBubble message={messages[virtualItem.index]} />
          </div>
        ))}
      </div>
    </div>
  );
};
```

### Memoization and Optimization

```typescript
// Memoize expensive calculations
const MessageBubble = memo<{ message: Message }>(({ message }) => {
  const formattedContent = useMemo(() => {
    return formatMessageContent(message.content);
  }, [message.content]);
  
  const timeAgo = useMemo(() => {
    return formatDistanceToNow(message.timestamp);
  }, [message.timestamp]);
  
  return (
    <div className={cn("message-bubble", message.role)}>
      <div dangerouslySetInnerHTML={{ __html: formattedContent }} />
      <span className="timestamp">{timeAgo}</span>
    </div>
  );
});

// Debounce search input
const useDebounce = <T>(value: T, delay: number): T => {
  const [debouncedValue, setDebouncedValue] = useState<T>(value);
  
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedValue(value);
    }, delay);
    
    return () => {
      clearTimeout(handler);
    };
  }, [value, delay]);
  
  return debouncedValue;
};
```

## Security Considerations

### Input Sanitization

```typescript
import DOMPurify from 'dompurify';

const sanitizeInput = (input: string): string => {
  return DOMPurify.sanitize(input, {
    ALLOWED_TAGS: ['b', 'i', 'em', 'strong', 'code', 'pre'],
    ALLOWED_ATTR: []
  });
};

const MessageContent: React.FC<{ content: string }> = ({ content }) => {
  const sanitizedContent = useMemo(() => {
    return sanitizeInput(content);
  }, [content]);
  
  return (
    <div dangerouslySetInnerHTML={{ __html: sanitizedContent }} />
  );
};
```

### API Security

```typescript
// Request interceptor for security headers
axios.interceptors.request.use((config) => {
  config.headers['X-Requested-With'] = 'XMLHttpRequest';
  config.headers['Content-Type'] = 'application/json';
  
  // Add CSRF token if available
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
  if (csrfToken) {
    config.headers['X-CSRF-Token'] = csrfToken;
  }
  
  return config;
});

// Response interceptor for error handling
axios.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // Handle unauthorized access
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);
```

This comprehensive design document provides a solid foundation for implementing the AURA frontend interface with all the advanced features specified in the requirements, including real-time communication, multi-modal input, knowledge visualization, and system monitoring.