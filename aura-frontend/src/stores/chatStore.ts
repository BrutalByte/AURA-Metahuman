import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { 
  ChatState, 
  Message, 
  Conversation, 
  DEFAULT_CHAT_STATE,
  STORAGE_KEYS 
} from '@/types';

interface ChatActions {
  // Message actions
  addMessage: (message: Message) => void;
  updateMessage: (messageId: string, updates: Partial<Message>) => void;
  clearMessages: () => void;
  
  // Conversation actions
  setCurrentConversation: (conversationId: string) => void;
  createConversation: (title?: string) => string;
  updateConversation: (conversationId: string, updates: Partial<Conversation>) => void;
  deleteConversation: (conversationId: string) => void;
  loadConversation: (conversationId: string) => void;
  
  // Streaming actions
  setStreaming: (isStreaming: boolean) => void;
  setTypingIndicator: (typing: boolean) => void;
  
  // Utility actions
  getConversationById: (conversationId: string) => Conversation | undefined;
  getMessagesByConversation: (conversationId: string) => Message[];
}

type ChatStore = ChatState & ChatActions;

export const useChatStore = create<ChatStore>()(
  persist(
    (set, get) => ({
      // Initial state
      ...DEFAULT_CHAT_STATE,
      
      // Message actions
      addMessage: (message: Message) => {
        set((state) => {
          const newMessages = [...state.messages, message];
          
          // Update conversation metadata
          const conversation = state.conversations.find(
            (c) => c.id === message.conversationId
          );
          
          if (conversation) {
            conversation.lastActivity = new Date();
            conversation.messageCount = newMessages.filter(
              (m) => m.conversationId === message.conversationId
            ).length;
            conversation.preview = message.content.slice(0, 100);
          }
          
          return {
            messages: newMessages,
            conversations: [...state.conversations],
          };
        });
      },
      
      updateMessage: (messageId: string, updates: Partial<Message>) => {
        set((state) => ({
          messages: state.messages.map((message) =>
            message.id === messageId ? { ...message, ...updates } : message
          ),
        }));
      },
      
      clearMessages: () => {
        set({ messages: [] });
      },
      
      // Conversation actions
      setCurrentConversation: (conversationId: string) => {
        set({ currentConversationId: conversationId });
      },
      
      createConversation: (title?: string) => {
        const conversationId = `conv_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
        const newConversation: Conversation = {
          id: conversationId,
          title: title || `Conversation ${new Date().toLocaleDateString()}`,
          createdAt: new Date(),
          lastActivity: new Date(),
          messageCount: 0,
        };
        
        set((state) => ({
          conversations: [...state.conversations, newConversation],
          currentConversationId: conversationId,
        }));
        
        return conversationId;
      },
      
      updateConversation: (conversationId: string, updates: Partial<Conversation>) => {
        set((state) => ({
          conversations: state.conversations.map((conv) =>
            conv.id === conversationId ? { ...conv, ...updates } : conv
          ),
        }));
      },
      
      deleteConversation: (conversationId: string) => {
        set((state) => {
          const filteredConversations = state.conversations.filter(
            (conv) => conv.id !== conversationId
          );
          const filteredMessages = state.messages.filter(
            (msg) => msg.conversationId !== conversationId
          );
          
          // If deleting current conversation, switch to another or create new
          let newCurrentId = state.currentConversationId;
          if (state.currentConversationId === conversationId) {
            newCurrentId = filteredConversations.length > 0 
              ? filteredConversations[0]?.id || ''
              : '';
          }
          
          return {
            conversations: filteredConversations,
            messages: filteredMessages,
            currentConversationId: newCurrentId,
          };
        });
      },
      
      loadConversation: (conversationId: string) => {
        const conversation = get().getConversationById(conversationId);
        if (conversation) {
          set({ currentConversationId: conversationId });
        }
      },
      
      // Streaming actions
      setStreaming: (isStreaming: boolean) => {
        set({ isStreaming });
      },
      
      setTypingIndicator: (typing: boolean) => {
        set({ typingIndicator: typing });
      },
      
      // Utility actions
      getConversationById: (conversationId: string) => {
        return get().conversations.find((conv) => conv.id === conversationId);
      },
      
      getMessagesByConversation: (conversationId: string) => {
        return get().messages.filter((msg) => msg.conversationId === conversationId);
      },
    }),
    {
      name: STORAGE_KEYS.CONVERSATION,
      storage: createJSONStorage(() => sessionStorage),
      partialize: (state) => ({
        messages: state.messages,
        currentConversationId: state.currentConversationId,
        conversations: state.conversations,
      }),
    }
  )
);