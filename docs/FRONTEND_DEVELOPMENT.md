# AURA Frontend Development Guide

## Overview

AURA's frontend is built with modern web technologies optimized for AI-powered development tools and rapid prototyping. The technology stack is specifically chosen to work seamlessly with AI development assistants like v0, Cursor, Bolt.new, and similar platforms.

## Technology Stack

### Core Framework
- **React 18+**: Modern React with concurrent features and improved performance
- **TypeScript**: Type safety and enhanced developer experience
- **Vite**: Fast build tool with hot module replacement and optimized bundling

### Styling and UI
- **Tailwind CSS**: Utility-first CSS framework for rapid UI development
- **shadcn/ui**: High-quality, accessible React components built on Radix UI
- **Framer Motion**: Smooth animations and transitions (optional)

### State Management
- **Zustand**: Simple, scalable state management without boilerplate
- **React Query (TanStack Query)**: Server state management and caching

### Communication
- **Fetch API**: Modern HTTP client with interceptors
- **WebSocket**: Real-time communication for live updates
- **Socket.io Client**: Enhanced WebSocket with fallbacks

### Development Tools
- **Vitest**: Fast unit testing framework
- **Playwright**: End-to-end testing
- **ESLint + Prettier**: Code quality and formatting
- **TypeScript**: Static type checking

## Development Approach

### Test-Driven Development with AI Code Generation

AURA's frontend development follows a **test-driven, incremental approach** specifically designed for AI-powered code generation tools. Each feature is implemented through a series of focused prompts that build upon previous work, ensuring no orphaned code and complete integration.

#### Implementation Strategy
- **Incremental Prompts**: Each task builds on previous implementations
- **Test-First Approach**: Write tests before implementation for reliable AI generation
- **No Big Jumps**: Complexity increases gradually to maintain AI tool effectiveness
- **Complete Integration**: Every component is wired into the existing system
- **Code-Only Focus**: Tasks concentrate exclusively on writing, modifying, and testing code

### Component-First Architecture
```typescript
// Example component structure optimized for AI development
src/
├── components/
│   ├── ui/                 # shadcn/ui components (AI-friendly)
│   ├── chat/              # Chat-specific components
│   ├── layout/            # Layout components
│   └── common/            # Shared components
├── hooks/                 # Custom React hooks
├── stores/                # Zustand stores
├── types/                 # TypeScript type definitions
├── utils/                 # Utility functions
└── pages/                 # Page components
```

### AI-Optimized Development Workflow
1. **Foundation Phase**: Project setup, layout, and state management
   - ✅ Task 1: Next.js project initialization complete
   - ⚠️ Task 2: Responsive layout with sidebar navigation - **IN PROGRESS**
   - ✅ Task 3: State management and API foundation complete
2. **Core Features**: Essential chat functionality with rich content
3. **Integration Phase**: Real-time features and external services
4. **Advanced Features**: Knowledge graphs and complex interactions
5. **Quality Assurance**: Testing, performance, and accessibility
6. **Enhancement Phase**: Advanced voice, management, and optimization

### Mobile-First Responsive Design
```css
/* Tailwind CSS responsive design optimized for AI tools */
<div className="
  w-full 
  px-4 sm:px-6 lg:px-8 
  py-4 sm:py-6 
  grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 
  gap-4 sm:gap-6
">
```

### Progressive Enhancement
- Core functionality works without JavaScript
- Enhanced features layer on top
- Graceful degradation for older browsers
- AI-generated components follow accessibility patterns

## Key Components

### 1. Chat Interface
```typescript
// ChatContainer.tsx
import { useState, useEffect } from 'react';
import { useChatStore } from '@/stores/chat';
import { MessageList } from './MessageList';
import { ChatInput } from './ChatInput';

export function ChatContainer() {
  const { messages, sendMessage, isLoading } = useChatStore();
  
  return (
    <div className="flex flex-col h-full">
      <MessageList messages={messages} />
      <ChatInput onSend={sendMessage} disabled={isLoading} />
    </div>
  );
}
```

### 2. Real-Time Updates
```typescript
// useWebSocket.ts
import { useEffect, useRef } from 'react';
import { useChatStore } from '@/stores/chat';

export function useWebSocket(url: string) {
  const ws = useRef<WebSocket>();
  const { addMessage } = useChatStore();
  
  useEffect(() => {
    ws.current = new WebSocket(url);
    
    ws.current.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'chat_response') {
        addMessage(data.message);
      }
    };
    
    return () => ws.current?.close();
  }, [url]);
  
  return ws.current;
}
```

### 3. State Management
```typescript
// stores/chat.ts
import { create } from 'zustand';

interface Message {
  id: string;
  content: string;
  role: 'user' | 'assistant';
  timestamp: Date;
}

interface ChatState {
  messages: Message[];
  isLoading: boolean;
  addMessage: (message: Omit<Message, 'id' | 'timestamp'>) => void;
  sendMessage: (content: string) => Promise<void>;
}

export const useChatStore = create<ChatState>((set, get) => ({
  messages: [],
  isLoading: false,
  
  addMessage: (message) => {
    const newMessage: Message = {
      ...message,
      id: crypto.randomUUID(),
      timestamp: new Date(),
    };
    set((state) => ({
      messages: [...state.messages, newMessage],
    }));
  },
  
  sendMessage: async (content) => {
    set({ isLoading: true });
    
    // Add user message
    get().addMessage({ content, role: 'user' });
    
    try {
      const response = await fetch('/api/v1/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: content }),
      });
      
      const data = await response.json();
      get().addMessage({ content: data.response, role: 'assistant' });
    } catch (error) {
      console.error('Failed to send message:', error);
    } finally {
      set({ isLoading: false });
    }
  },
}));
```

## AI-Powered Development

### Optimized for Code Generation LLMs

The codebase is specifically structured for AI-powered development tools with a focus on **incremental, test-driven implementation**:

#### 1. Prompt-Driven Development
```typescript
// Each component is designed to be generated through focused prompts
// Example prompt structure:
// "Create a ChatMessageBubble component that displays user/AI messages 
//  with proper styling, integrates with existing chat store, and includes tests"

interface ComponentProps {
  // Props are clearly typed for AI understanding
  title: string;
  onAction: (data: ActionData) => void;
  className?: string;
}

export function Component({ title, onAction, className }: ComponentProps) {
  // Implementation follows predictable patterns
  return (
    <div className={cn("base-styles", className)}>
      <h2>{title}</h2>
      {/* Clear, semantic structure */}
    </div>
  );
}
```

#### 2. Test-First Implementation
```typescript
// Tests are written first to guide AI code generation
describe('ChatMessageBubble', () => {
  it('renders user message with correct alignment', () => {
    render(<ChatMessageBubble message={userMessage} />);
    expect(screen.getByTestId('user-message')).toHaveClass('ml-auto');
  });
  
  it('integrates with chat store for message updates', () => {
    // Test implementation guides AI to create proper integration
  });
});
```

#### 3. Incremental Complexity
```typescript
// Phase 1: Basic component structure
export function ChatInput() {
  return <textarea placeholder="Type message..." />;
}

// Phase 2: Add state management
export function ChatInput() {
  const [message, setMessage] = useState('');
  const { sendMessage } = useChatStore();
  // Implementation builds incrementally
}

// Phase 3: Add multi-modal features
export function ChatInput() {
  // Voice recording, file upload, etc. added in separate prompts
}
```

#### 4. Integration-Focused Architecture
```typescript
// Every component is designed to integrate with existing systems
export function NewComponent() {
  // Always connects to existing stores, hooks, and utilities
  const { existingState } = useExistingStore();
  const { existingFunction } = useExistingHook();
  
  // No orphaned or standalone code
  return <div>{/* Integrated implementation */}</div>;
}
```

## Current Development Status

### Task 2: Responsive Layout Implementation Status ⚠️

**Current Status**: Task 2 "Build Responsive Layout with Sidebar Navigation" is currently **IN PROGRESS** - layout foundation being implemented and needs completion.

**Required Components**:
- MainLayout component with fixed sidebar (240px width)
- Responsive mobile hamburger menu for small screens
- Sidebar component with navigation items (Chat, Knowledge, System, Settings)
- Header component with theme toggle (light/dark/auto)
- Next.js App Router pages for all navigation sections

**Implementation Requirements**:
```typescript
// MainLayout.tsx - Required structure
export function MainLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-screen bg-background">
      {/* Desktop sidebar - hidden on mobile */}
      <aside className="hidden md:flex md:w-60 md:flex-col">
        <Sidebar />
      </aside>
      
      {/* Mobile sidebar overlay */}
      <MobileSidebar />
      
      {/* Main content area */}
      <div className="flex flex-1 flex-col overflow-hidden">
        <Header />
        <main className="flex-1 overflow-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
```

**Responsive Breakpoints**:
- **Mobile** (<768px): Stacked layout with hamburger menu
- **Tablet** (768px-1024px): Collapsible sidebar
- **Desktop** (>1024px): Full sidebar always visible

**Next Steps for Completion**:
1. Implement MainLayout component with proper responsive behavior
2. Create Sidebar component with shadcn/ui navigation components
3. Add Header component with theme toggle functionality
4. Set up Next.js App Router pages for all navigation sections
5. Test responsive behavior across all breakpoints
6. Integrate with existing state management (Task 3)

### Development Workflow with AI Tools

#### Task-Based Prompting
1. **Setup Tasks**: "Initialize Next.js project with TypeScript and Tailwind" ✅
2. **Foundation Tasks**: "Create responsive layout with sidebar navigation" ⚠️ **IN PROGRESS**
3. **Feature Tasks**: "Build chat interface with real-time messaging"
4. **Integration Tasks**: "Connect voice recording to speech service API"
5. **Testing Tasks**: "Write comprehensive test suite with >80% coverage"

#### Using v0 (Vercel)
```bash
# Generate components with specific requirements
npx v0 add chat-interface --with-tests --typescript
npx v0 add service-dashboard --responsive --accessible
```

#### Using Cursor
- Use Cmd+K with detailed, incremental prompts
- Reference existing components and patterns
- Build test suites alongside implementation
- Focus on integration with existing codebase

#### Using Bolt.new
- Import project structure and existing code
- Use natural language for incremental feature requests
- Leverage existing type definitions and patterns
- Ensure each addition integrates with previous work

### Code Generation Best Practices

#### 1. Minimal Viable Implementation
```typescript
// Start with absolute minimum functionality
export function ChatContainer() {
  return (
    <div className="flex flex-col h-full">
      <div>Messages will go here</div>
      <div>Input will go here</div>
    </div>
  );
}

// Then incrementally add features through separate prompts
```

#### 2. Clear Integration Points
```typescript
// Always specify how new code connects to existing systems
export function NewFeature() {
  // Connect to existing state management
  const { messages } = useChatStore();
  
  // Use existing API utilities
  const { sendRequest } = useApiClient();
  
  // Follow existing patterns
  return <div className="existing-pattern-classes">{/* ... */}</div>;
}
```

#### 3. Test-Driven Prompts
```typescript
// Include test requirements in every prompt
// "Create a VoiceRecorder component that:
// 1. Uses Web Audio API for recording
// 2. Shows visual feedback during recording
// 3. Integrates with existing chat input
// 4. Includes unit tests with >90% coverage
// 5. Follows existing component patterns"
```

## API Integration

### HTTP Client Setup
```typescript
// utils/api.ts
class APIClient {
  private baseURL = '/api/v1';
  
  async request<T>(endpoint: string, options?: RequestInit): Promise<T> {
    const response = await fetch(`${this.baseURL}${endpoint}`, {
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
      ...options,
    });
    
    if (!response.ok) {
      throw new Error(`API Error: ${response.statusText}`);
    }
    
    return response.json();
  }
  
  // Typed methods for specific endpoints
  async sendChatMessage(message: string) {
    return this.request<ChatResponse>('/chat', {
      method: 'POST',
      body: JSON.stringify({ message }),
    });
  }
}

export const api = new APIClient();
```

### WebSocket Integration
```typescript
// hooks/useRealTimeUpdates.ts
export function useRealTimeUpdates() {
  const [connectionStatus, setConnectionStatus] = useState<'connecting' | 'connected' | 'disconnected'>('connecting');
  
  useEffect(() => {
    const ws = new WebSocket('ws://localhost:8080/ws');
    
    ws.onopen = () => setConnectionStatus('connected');
    ws.onclose = () => setConnectionStatus('disconnected');
    
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      // Handle real-time updates
    };
    
    return () => ws.close();
  }, []);
  
  return { connectionStatus };
}
```

## Responsive Design

### Tailwind CSS Breakpoints
```typescript
// Responsive component example
export function ResponsiveLayout() {
  return (
    <div className="
      container mx-auto px-4
      grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3
      gap-4 md:gap-6 lg:gap-8
    ">
      <div className="
        col-span-1 md:col-span-2 lg:col-span-2
        bg-white dark:bg-gray-800
        rounded-lg shadow-sm
        p-4 md:p-6
      ">
        {/* Main content */}
      </div>
      
      <div className="
        col-span-1
        bg-white dark:bg-gray-800
        rounded-lg shadow-sm
        p-4 md:p-6
        order-first md:order-last
      ">
        {/* Sidebar */}
      </div>
    </div>
  );
}
```

### Mobile-First Approach
```css
/* Default styles for mobile */
.chat-container {
  @apply flex flex-col h-screen;
}

/* Tablet and up */
@screen md {
  .chat-container {
    @apply flex-row;
  }
}

/* Desktop and up */
@screen lg {
  .chat-container {
    @apply max-w-7xl mx-auto;
  }
}
```

## Testing Strategy

### Unit Testing with Vitest
```typescript
// __tests__/ChatMessage.test.tsx
import { render, screen } from '@testing-library/react';
import { ChatMessage } from '../ChatMessage';

describe('ChatMessage', () => {
  it('renders user message correctly', () => {
    render(
      <ChatMessage
        message={{
          id: '1',
          content: 'Hello, world!',
          role: 'user',
          timestamp: new Date().toISOString(),
        }}
      />
    );
    
    expect(screen.getByText('Hello, world!')).toBeInTheDocument();
    expect(screen.getByTestId('user-message')).toHaveClass('ml-auto');
  });
});
```

### E2E Testing with Playwright
```typescript
// e2e/chat.spec.ts
import { test, expect } from '@playwright/test';

test('user can send a chat message', async ({ page }) => {
  await page.goto('/');
  
  // Wait for chat interface to load
  await page.waitForSelector('[data-testid="chat-input"]');
  
  // Send a message
  await page.fill('[data-testid="chat-input"]', 'Hello, AURA!');
  await page.click('[data-testid="send-button"]');
  
  // Verify message appears
  await expect(page.locator('[data-testid="user-message"]')).toContainText('Hello, AURA!');
  
  // Wait for AI response
  await expect(page.locator('[data-testid="assistant-message"]')).toBeVisible();
});
```

## Performance Optimization

### Code Splitting
```typescript
// Lazy load components
import { lazy, Suspense } from 'react';

const KnowledgeGraph = lazy(() => import('./KnowledgeGraph'));
const ServiceDashboard = lazy(() => import('./ServiceDashboard'));

export function App() {
  return (
    <Suspense fallback={<div>Loading...</div>}>
      <Routes>
        <Route path="/knowledge" element={<KnowledgeGraph />} />
        <Route path="/dashboard" element={<ServiceDashboard />} />
      </Routes>
    </Suspense>
  );
}
```

### Bundle Optimization
```typescript
// vite.config.ts
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ['react', 'react-dom'],
          ui: ['@radix-ui/react-dialog', '@radix-ui/react-dropdown-menu'],
          charts: ['recharts', 'd3'],
        },
      },
    },
  },
});
```

## Accessibility

### ARIA Labels and Semantic HTML
```typescript
export function ChatInput({ onSend, disabled }: ChatInputProps) {
  return (
    <form onSubmit={handleSubmit} role="form" aria-label="Send message">
      <textarea
        aria-label="Type your message"
        aria-describedby="char-count"
        placeholder="Type your message..."
        disabled={disabled}
      />
      <button
        type="submit"
        disabled={disabled}
        aria-label="Send message"
      >
        Send
      </button>
    </form>
  );
}
```

### Keyboard Navigation
```typescript
export function Modal({ isOpen, onClose, children }: ModalProps) {
  useEffect(() => {
    if (!isOpen) return;
    
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    
    document.addEventListener('keydown', handleEscape);
    return () => document.removeEventListener('keydown', handleEscape);
  }, [isOpen, onClose]);
  
  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        {children}
      </DialogContent>
    </Dialog>
  );
}
```

## Development Commands

### Setup
```bash
# Install dependencies
npm install

# Start development server
npm run dev

# Build for production
npm run build

# Preview production build
npm run preview
```

### Testing
```bash
# Run unit tests
npm run test

# Run tests in watch mode
npm run test:watch

# Run E2E tests
npm run test:e2e

# Generate coverage report
npm run test:coverage
```

### Code Quality
```bash
# Lint code
npm run lint

# Fix linting issues
npm run lint:fix

# Format code
npm run format

# Type check
npm run type-check
```

## Best Practices

### 1. Component Design
- Keep components small and focused
- Use TypeScript for all props and state
- Implement proper error boundaries
- Follow accessibility guidelines

### 2. State Management
- Use Zustand for global state
- Keep local state in components when possible
- Implement proper loading and error states
- Use React Query for server state

### 3. Styling
- Use Tailwind CSS utility classes
- Implement consistent spacing and typography
- Support dark/light themes
- Ensure responsive design

### 4. Performance
- Implement code splitting for large components
- Use React.memo for expensive components
- Optimize bundle size with proper imports
- Implement proper caching strategies

### 5. Testing
- Write tests for critical user flows
- Test accessibility features
- Mock external dependencies
- Maintain good test coverage

## Integration with AURA Services

### Service Communication
```typescript
// services/aura.ts
export class AURAService {
  async getChatResponse(message: string): Promise<string> {
    const response = await fetch('/api/v1/llm/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    });
    
    const data = await response.json();
    return data.response;
  }
  
  async getServiceHealth(): Promise<ServiceHealth[]> {
    const response = await fetch('/api/v1/health');
    return response.json();
  }
  
  async transcribeAudio(audioBlob: Blob): Promise<string> {
    const formData = new FormData();
    formData.append('audio', audioBlob);
    
    const response = await fetch('/api/v1/speech/transcribe', {
      method: 'POST',
      body: formData,
    });
    
    const data = await response.json();
    return data.text;
  }
}
```

This frontend development guide provides a comprehensive overview of AURA's modern web technology stack, optimized for AI-powered development tools and rapid prototyping while maintaining high code quality and user experience standards.