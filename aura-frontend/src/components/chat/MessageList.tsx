import React, { useEffect, useRef } from 'react';
import { Message } from '@/types';
import { MessageBubble } from './MessageBubble';
import { TypingIndicator } from './TypingIndicator';
import { useSettings } from '@/hooks/useSettings';

interface MessageListProps {
  messages: Message[];
  isStreaming?: boolean;
  typingIndicator?: boolean;
}

export const MessageList: React.FC<MessageListProps> = ({
  messages,
  isStreaming = false,
  typingIndicator = false
}) => {
  const scrollRef = useRef<HTMLDivElement>(null);
  const { settings } = useSettings();
  const shouldAutoScroll = settings.chat.autoScroll;
  const showTimestamps = settings.chat.showTimestamps;

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    if (shouldAutoScroll && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, isStreaming, typingIndicator, shouldAutoScroll]);

  // Smooth scroll to bottom on initial load
  useEffect(() => {
    if (scrollRef.current && messages.length > 0) {
      scrollRef.current.scrollTo({
        top: scrollRef.current.scrollHeight,
        behavior: 'smooth'
      });
    }
  }, []);

  return (
    <div 
      ref={scrollRef}
      className="flex-1 overflow-y-auto px-4 py-6 space-y-1 scroll-smooth"
      style={{ 
        scrollBehavior: 'smooth',
        // Custom scrollbar styling
        scrollbarWidth: 'thin',
        scrollbarColor: '#cbd5e1 transparent'
      }}
    >
      {messages.length === 0 ? (
        <div className="flex items-center justify-center h-full">
          <div className="text-center text-gray-500">
            <div className="text-4xl mb-4">💬</div>
            <h3 className="text-lg font-medium mb-2">Start a conversation</h3>
            <p className="text-sm">
              Type a message below to begin chatting with AURA
            </p>
          </div>
        </div>
      ) : (
        <>
          {messages.map((message) => (
            <MessageBubble
              key={message.id}
              message={message}
              showTimestamp={showTimestamps}
            />
          ))}
          
          {/* Typing indicator */}
          {(typingIndicator || isStreaming) && (
            <TypingIndicator />
          )}
        </>
      )}
    </div>
  );
};