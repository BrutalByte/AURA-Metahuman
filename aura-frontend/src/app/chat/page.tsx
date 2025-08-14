'use client';

import React, { useEffect } from 'react';
import { ChatContainer } from '@/components/chat';
import { useChatStore } from '@/hooks/useChatStore';
import { MessageCircle } from 'lucide-react';

export default function ChatPage() {
  const { 
    currentConversationId, 
    conversations,
    createConversation,
    setCurrentConversation 
  } = useChatStore();

  // Initialize conversation if none exists
  useEffect(() => {
    if (!currentConversationId && conversations.length === 0) {
      const newConversationId = createConversation('New Chat');
      setCurrentConversation(newConversationId);
    } else if (!currentConversationId && conversations.length > 0) {
      setCurrentConversation(conversations[0].id);
    }
  }, [currentConversationId, conversations, createConversation, setCurrentConversation]);

  if (!currentConversationId) {
    return (
      <div className="h-full flex items-center justify-center">
        <div className="text-center">
          <MessageCircle className="h-12 w-12 mx-auto mb-4 text-muted-foreground" />
          <p className="text-muted-foreground">
            Initializing chat...
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      {/* Chat Header */}
      <div className="border-b bg-white px-6 py-4 flex-shrink-0">
        <div className="flex items-center gap-3">
          <MessageCircle className="h-5 w-5 text-blue-500" />
          <div>
            <h1 className="text-lg font-semibold">Chat with AURA</h1>
            <p className="text-sm text-muted-foreground">
              Your privacy-first AI assistant
            </p>
          </div>
        </div>
      </div>

      {/* Chat Container */}
      <div className="flex-1 min-h-0">
        <ChatContainer 
          conversationId={currentConversationId}
          onMessageSent={(message) => {
            console.log('Message sent:', message);
          }}
        />
      </div>
    </div>
  );
}