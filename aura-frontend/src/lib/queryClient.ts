import { QueryClient } from '@tanstack/react-query';

// Create a query client with optimized settings for AURA
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // Stale time: 5 minutes for most queries
      staleTime: 5 * 60 * 1000,
      // Cache time: 10 minutes
      gcTime: 10 * 60 * 1000,
      // Retry failed requests 3 times with exponential backoff
      retry: (failureCount, error: any) => {
        // Don't retry on 4xx errors (client errors)
        if (error?.response?.status >= 400 && error?.response?.status < 500) {
          return false;
        }
        return failureCount < 3;
      },
      retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 30000),
      // Refetch on window focus for real-time data
      refetchOnWindowFocus: true,
      // Don't refetch on reconnect by default (we'll handle this per query)
      refetchOnReconnect: false,
    },
    mutations: {
      // Retry mutations once
      retry: 1,
      retryDelay: 1000,
    },
  },
});

// Query keys factory for consistent key management
export const queryKeys = {
  // Chat related queries
  chat: {
    all: ['chat'] as const,
    conversations: () => [...queryKeys.chat.all, 'conversations'] as const,
    conversation: (id: string) => [...queryKeys.chat.all, 'conversation', id] as const,
    messages: (conversationId: string) => [...queryKeys.chat.all, 'messages', conversationId] as const,
  },
  
  // System monitoring queries
  system: {
    all: ['system'] as const,
    health: () => [...queryKeys.system.all, 'health'] as const,
    metrics: () => [...queryKeys.system.all, 'metrics'] as const,
    services: () => [...queryKeys.system.all, 'services'] as const,
    service: (name: string) => [...queryKeys.system.all, 'service', name] as const,
  },
  
  // Knowledge graph queries
  knowledge: {
    all: ['knowledge'] as const,
    graph: () => [...queryKeys.knowledge.all, 'graph'] as const,
    nodes: () => [...queryKeys.knowledge.all, 'nodes'] as const,
    node: (id: string) => [...queryKeys.knowledge.all, 'node', id] as const,
    search: (query: string) => [...queryKeys.knowledge.all, 'search', query] as const,
  },
  
  // Search queries
  search: {
    all: ['search'] as const,
    web: (query: string) => [...queryKeys.search.all, 'web', query] as const,
  },
} as const;

// Query client configuration for different data types
export const queryConfigs = {
  // Real-time data (system metrics, health status)
  realTime: {
    staleTime: 0,
    gcTime: 1 * 60 * 1000, // 1 minute
    refetchInterval: 30 * 1000, // 30 seconds
    refetchOnWindowFocus: true,
    refetchOnReconnect: true,
  },
  
  // Frequently changing data (chat messages, notifications)
  frequent: {
    staleTime: 30 * 1000, // 30 seconds
    gcTime: 5 * 60 * 1000, // 5 minutes
    refetchOnWindowFocus: true,
  },
  
  // Stable data (settings, user preferences)
  stable: {
    staleTime: 15 * 60 * 1000, // 15 minutes
    gcTime: 30 * 60 * 1000, // 30 minutes
    refetchOnWindowFocus: false,
  },
  
  // Static data (knowledge graph structure, service endpoints)
  static: {
    staleTime: 60 * 60 * 1000, // 1 hour
    gcTime: 2 * 60 * 60 * 1000, // 2 hours
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  },
} as const;