import { useCallback } from 'react';
import { useChatStore as useZustandChatStore } from '@/stores/chatStore';
import { Message } from '@/types';

// Custom hook that wraps the Zustand chat store with additional functionality
export const useChatStore = () => {
  const store = useZustandChatStore();

  // Enhanced message handling with validation
  const addMessage = useCallback((message: Omit<Message, 'id' | 'timestamp'>) => {
    const fullMessage: Message = {
      ...message,
      id: `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
      timestamp: new Date(),
    };
    
    store.addMessage(fullMessage);
    return fullMessage;
  }, [store]);

  // Create a new conversation with auto-generated title
  const createNewConversation = useCallback((firstMessage?: string) => {
    const title = firstMessage 
      ? firstMessage.slice(0, 50) + (firstMessage.length > 50 ? '...' : '')
      : `Conversation ${new Date().toLocaleDateString()}`;
    
    return store.createConversation(title);
  }, [store]);

  // Get current conversation messages
  const getCurrentMessages = useCallback(() => {
    if (!store.currentConversationId) return [];
    return store.getMessagesByConversation(store.currentConversationId);
  }, [store.currentConversationId, store.messages]);

  // Get current conversation
  const getCurrentConversation = useCallback(() => {
    if (!store.currentConversationId) return undefined;
    return store.getConversationById(store.currentConversationId);
  }, [store.currentConversationId, store.conversations]);

  // Switch to conversation or create new one if none exists
  const ensureActiveConversation = useCallback(() => {
    if (!store.currentConversationId || store.conversations.length === 0) {
      return createNewConversation();
    }
    return store.currentConversationId;
  }, [store.currentConversationId, store.conversations.length, createNewConversation]);

  // Clear current conversation messages
  const clearCurrentConversation = useCallback(() => {
    if (store.currentConversationId) {
      const messages = store.getMessagesByConversation(store.currentConversationId);
      messages.forEach(msg => {
        store.updateMessage(msg.id, { content: '' });
      });
    }
  }, [store]);

  return {
    // State
    messages: store.messages,
    conversations: store.conversations,
    currentConversationId: store.currentConversationId,
    isStreaming: store.isStreaming,
    typingIndicator: store.typingIndicator,
    
    // Enhanced actions
    addMessage,
    createNewConversation,
    getCurrentMessages,
    getCurrentConversation,
    ensureActiveConversation,
    clearCurrentConversation,
    
    // Original actions
    updateMessage: store.updateMessage,
    clearMessages: store.clearMessages,
    setCurrentConversation: store.setCurrentConversation,
    createConversation: store.createConversation,
    updateConversation: store.updateConversation,
    deleteConversation: store.deleteConversation,
    loadConversation: store.loadConversation,
    setStreaming: store.setStreaming,
    setTypingIndicator: store.setTypingIndicator,
    getConversationById: store.getConversationById,
    getMessagesByConversation: store.getMessagesByConversation,
  };
};