import React from 'react';
import { MessageList } from './MessageList';
import { ChatInput } from './ChatInput';
import { useChatStore } from '@/hooks/useChatStore';
import { Message } from '@/types';

interface ChatContainerProps {
  conversationId: string;
  onMessageSent?: (message: Message) => void;
}

export const ChatContainer: React.FC<ChatContainerProps> = ({
  conversationId,
  onMessageSent
}) => {
  const { 
    messages, 
    isStreaming, 
    typingIndicator,
    addMessage,
    setStreaming,
    getMessagesByConversation 
  } = useChatStore();

  // Get messages for current conversation
  const conversationMessages = getMessagesByConversation(conversationId);

  const handleSendMessage = async (content: string, files?: File[]) => {
    // Create user message
    const userMessage: Message = {
      id: `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
      conversationId,
      role: 'user',
      content,
      timestamp: new Date(),
      metadata: files ? { files: [] } : undefined, // TODO: Handle file attachments
    };

    // Add user message to store
    addMessage(userMessage);
    
    // Notify parent component
    onMessageSent?.(userMessage);

    // TODO: Send message to API and handle response
    // This will be implemented in later tasks when we add API integration
    setStreaming(true);
    
    // Simulate AI response for now
    setTimeout(() => {
      const aiMessage: Message = {
        id: `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
        conversationId,
        role: 'assistant',
        content: `I received your message: "${content}". This is a placeholder response until the API integration is implemented.`,
        timestamp: new Date(),
      };
      
      addMessage(aiMessage);
      setStreaming(false);
    }, 1500);
  };

  return (
    <div className="flex flex-col h-full">
      <MessageList 
        messages={conversationMessages} 
        isStreaming={isStreaming}
        typingIndicator={typingIndicator}
      />
      <ChatInput 
        onSend={handleSendMessage} 
        disabled={isStreaming}
      />
    </div>
  );
};