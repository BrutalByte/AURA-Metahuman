# AURA AI-Powered Frontend Development Guide

## Current Development Status

### Overview
AURA's frontend is being developed using a **test-driven, AI-powered development methodology** specifically designed for code generation LLMs like v0, Cursor, Bolt.new, and similar tools. The implementation follows an incremental approach where each task builds upon previous work without creating orphaned code.

### Implementation Progress

#### ✅ Completed Tasks

**Task 1: Initialize Next.js Project with Core Dependencies**
- ✅ Next.js 14+ project with TypeScript, Tailwind CSS, and App Router
- ✅ shadcn/ui components installed and configured (Button, Input, Textarea, Card, Dialog)
- ✅ Project structure established: `src/components/{ui,chat,layout,common}`, `src/hooks`, `src/stores`, `src/types`, `src/utils`
- ✅ ESLint, Prettier, and TypeScript strict mode configured
- ✅ Initial layout component with semantic HTML structure

**Task 3: Implement State Management and API Foundation**
- ✅ Zustand stores for chat state, settings, and UI state
- ✅ React Query (TanStack Query) with caching and error handling
- ✅ TypeScript interfaces for Message, UserSettings, ServiceStatus, AppState
- ✅ Custom hooks: useChatStore, useSettings, useApiError with toast notifications
- ✅ localStorage persistence for settings and sessionStorage for conversations

#### ⚠️ Current Task: Task 2 - Responsive Layout with Sidebar Navigation

**Status**: IN PROGRESS - Layout foundation being implemented, requires completion before proceeding to core chat features

**Required Implementation**:

```typescript
// src/components/layout/MainLayout.tsx
import { useState } from 'react';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import { MobileSidebar } from './MobileSidebar';

export function MainLayout({ children }: { children: React.ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="flex h-screen bg-background">
      {/* Desktop sidebar - hidden on mobile */}
      <aside className="hidden md:flex md:w-60 md:flex-col md:border-r">
        <Sidebar />
      </aside>
      
      {/* Mobile sidebar overlay */}
      <MobileSidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      
      {/* Main content area */}
      <div className="flex flex-1 flex-col overflow-hidden">
        <Header onMenuClick={() => setSidebarOpen(true)} />
        <main className="flex-1 overflow-auto p-4">
          {children}
        </main>
      </div>
    </div>
  );
}
```

```typescript
// src/components/layout/Sidebar.tsx
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { MessageCircle, Network, Activity, Settings } from 'lucide-react';
import { cn } from '@/lib/utils';

const navigation = [
  { name: 'Chat', href: '/chat', icon: MessageCircle },
  { name: 'Knowledge', href: '/knowledge', icon: Network },
  { name: 'System', href: '/system', icon: Activity },
  { name: 'Settings', href: '/settings', icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center h-16 px-4 border-b">
        <h1 className="text-xl font-semibold">AURA</h1>
      </div>
      
      <nav className="flex-1 px-2 py-4 space-y-1">
        {navigation.map((item) => {
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.name}
              href={item.href}
              className={cn(
                'flex items-center px-2 py-2 text-sm font-medium rounded-md transition-colors',
                isActive
                  ? 'bg-primary text-primary-foreground'
                  : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground'
              )}
            >
              <item.icon className="mr-3 h-4 w-4" />
              {item.name}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
```

```typescript
// src/components/layout/Header.tsx
import { Button } from '@/components/ui/button';
import { Menu, Sun, Moon, Monitor } from 'lucide-react';
import { useTheme } from 'next-themes';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';

interface HeaderProps {
  onMenuClick: () => void;
}

export function Header({ onMenuClick }: HeaderProps) {
  const { setTheme } = useTheme();

  return (
    <header className="flex items-center justify-between h-16 px-4 border-b bg-background">
      <div className="flex items-center">
        <Button
          variant="ghost"
          size="sm"
          className="md:hidden"
          onClick={onMenuClick}
        >
          <Menu className="h-4 w-4" />
        </Button>
        <h1 className="ml-2 text-lg font-semibold md:hidden">AURA</h1>
      </div>

      <div className="flex items-center space-x-2">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="sm">
              <Sun className="h-4 w-4 rotate-0 scale-100 transition-all dark:-rotate-90 dark:scale-0" />
              <Moon className="absolute h-4 w-4 rotate-90 scale-0 transition-all dark:rotate-0 dark:scale-100" />
              <span className="sr-only">Toggle theme</span>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onClick={() => setTheme('light')}>
              <Sun className="mr-2 h-4 w-4" />
              Light
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => setTheme('dark')}>
              <Moon className="mr-2 h-4 w-4" />
              Dark
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => setTheme('system')}>
              <Monitor className="mr-2 h-4 w-4" />
              System
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
```

**Required App Router Pages**:
- `src/app/chat/page.tsx` - Chat interface page
- `src/app/knowledge/page.tsx` - Knowledge graph page  
- `src/app/system/page.tsx` - System monitoring page
- `src/app/settings/page.tsx` - Settings management page

**Responsive Requirements**:
- **Mobile** (<768px): Hamburger menu with overlay sidebar
- **Tablet** (768px-1024px): Collapsible sidebar with toggle
- **Desktop** (>1024px): Fixed sidebar always visible

#### 📋 Pending Tasks (Blocked until Task 2 completion)

- Task 4: Create Core Chat Interface Components
- Task 5: Integrate Socket.io for Real-Time Communication
- Task 6: Add Multi-Modal Input Capabilities
- Task 7: Implement Rich Message Content and Formatting
- [... remaining 15 tasks]

## AI Development Methodology

### Test-Driven Incremental Development

AURA's frontend follows a **test-driven, incremental approach** specifically optimized for AI code generation tools:

#### 1. Prompt-Driven Development
Each task is designed as a focused prompt that:
- Builds incrementally on previous work
- Includes specific technical requirements
- Provides clear integration points
- Includes testing requirements
- Follows established patterns

#### 2. No Orphaned Code Policy
Every generated component must:
- Connect to existing state management
- Use established utility functions
- Follow existing design patterns
- Integrate with the broader system
- Include proper TypeScript types

#### 3. Component-First Architecture
```typescript
// Example of AI-optimized component structure
interface ComponentProps {
  // Clear, typed props for AI understanding
  title: string;
  onAction: (data: ActionData) => void;
  className?: string;
}

export function Component({ title, onAction, className }: ComponentProps) {
  // Connect to existing systems
  const { existingState } = useExistingStore();
  
  // Follow established patterns
  return (
    <div className={cn("established-pattern-classes", className)}>
      <h2>{title}</h2>
      {/* Clear, semantic structure */}
    </div>
  );
}

// Always include tests
describe('Component', () => {
  it('integrates with existing systems', () => {
    // Test implementation guides AI generation
  });
});
```

### AI Tool Compatibility

#### Using v0 (Vercel)
```bash
# Generate components with specific requirements
npx v0 add responsive-layout --with-sidebar --mobile-first
npx v0 add chat-interface --with-websocket --typescript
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

### Development Workflow

#### Phase 1: Foundation (Current)
1. ✅ Project initialization and core dependencies
2. ⚠️ **Responsive layout with sidebar navigation** (IN PROGRESS)
3. ✅ State management and API foundation

#### Phase 2: Core Chat Features
4. Core chat interface components
5. Real-time WebSocket communication
6. Multi-modal input capabilities
7. Rich message content and formatting

#### Phase 3: Integration Features
8. Web search integration
9. System health monitoring
10. Performance metrics dashboard
11. Knowledge graph visualization

#### Phase 4: Advanced Features
12. Settings management
13. Error handling and user feedback
14. Performance optimization
15. Accessibility implementation

#### Phase 5: Quality Assurance
16. Comprehensive testing
17. Security and validation
18. Mobile optimization and PWA

#### Phase 6: Enhancement
19. Advanced voice features
20. Knowledge graph interactions
21. Chat management features
22. Production deployment

## Next Steps

### Immediate Action Required

**Complete Task 2: Responsive Layout with Sidebar Navigation**

1. **Implement MainLayout component** with responsive behavior
2. **Create Sidebar component** with navigation items using shadcn/ui
3. **Add Header component** with theme toggle functionality
4. **Set up App Router pages** for all navigation sections
5. **Test responsive breakpoints** across mobile, tablet, desktop
6. **Integrate with existing state management** from Task 3

### AI Prompt for Task 2 Completion

```
Create a responsive layout system for AURA frontend with the following requirements:

1. MainLayout component with fixed 240px sidebar on desktop, hamburger menu on mobile
2. Sidebar component with navigation items (Chat, Knowledge, System, Settings) using shadcn/ui
3. Header component with theme toggle (light/dark/auto) using next-themes
4. MobileSidebar overlay component for mobile navigation
5. Responsive breakpoints: mobile (<768px) stacked, tablet (768-1024px) collapsible, desktop (>1024px) full sidebar
6. Next.js App Router pages for chat, knowledge, system, and settings
7. Integration with existing Zustand stores from Task 3
8. Proper TypeScript types and accessibility attributes
9. Unit tests for all components with >80% coverage
10. Mobile-first responsive design with Tailwind CSS

Use existing project structure and integrate with completed state management system.
```

### Success Criteria

Task 2 will be considered complete when:
- [ ] MainLayout renders correctly across all breakpoints
- [ ] Sidebar navigation works on desktop and mobile
- [ ] Theme toggle functions properly
- [ ] All App Router pages are accessible
- [ ] Components integrate with existing state management
- [ ] Unit tests pass with >80% coverage
- [ ] Responsive design works on mobile, tablet, desktop
- [ ] Accessibility requirements are met

Once Task 2 is complete, development can proceed to Task 4 (Core Chat Interface Components) following the same incremental, test-driven approach.

## Resources

- [AURA Frontend Requirements](../specs/aura-frontend-interface/requirements.md)
- [AURA Frontend Tasks](../specs/aura-frontend-interface/tasks.md)
- [Frontend Development Guide](FRONTEND_DEVELOPMENT.md)
- [Architecture Documentation](ARCHITECTURE.md)

---
*Last updated: 2025-01-28*