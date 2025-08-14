import React from 'react';
import { Message } from '@/types';
import { cn } from '@/lib/utils';
import { formatDistanceToNow } from 'date-fns';
import { User, Bot } from 'lucide-react';

interface MessageBubbleProps {
  message: Message;
  showTimestamp?: boolean;
}

export const MessageBubble: React.FC<MessageBubbleProps> = ({ 
  message, 
  showTimestamp = false 
}) => {
  const isUser = message.role === 'user';
  const isSystem = message.role === 'system';

  const timeAgo = React.useMemo(() => {
    return formatDistanceToNow(new Date(message.timestamp), { addSuffix: true });
  }, [message.timestamp]);

  return (
    <div className={cn(
      "flex w-full mb-4",
      isUser ? "justify-end" : "justify-start"
    )}>
      <div className={cn(
        "flex max-w-[70%] gap-3",
        isUser ? "flex-row-reverse" : "flex-row"
      )}>
        {/* Avatar */}
        <div className={cn(
          "flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center",
          isUser 
            ? "bg-blue-500 text-white" 
            : isSystem 
              ? "bg-gray-500 text-white"
              : "bg-gray-200 text-gray-600"
        )}>
          {isUser ? (
            <User className="w-4 h-4" />
          ) : (
            <Bot className="w-4 h-4" />
          )}
        </div>

        {/* Message Content */}
        <div className={cn(
          "flex flex-col",
          isUser ? "items-end" : "items-start"
        )}>
          <div className={cn(
            "px-4 py-2 rounded-2xl font-inter text-sm leading-relaxed",
            isUser 
              ? "bg-blue-500 text-white rounded-br-md" 
              : isSystem
                ? "bg-yellow-100 text-yellow-800 border border-yellow-200 rounded-bl-md"
                : "bg-gray-100 text-gray-900 rounded-bl-md"
          )}>
            <div className="whitespace-pre-wrap break-words">
              {message.content}
            </div>
            
            {/* File attachments preview */}
            {message.metadata?.files && message.metadata.files.length > 0 && (
              <div className="mt-2 space-y-1">
                {message.metadata.files.map((file) => (
                  <div 
                    key={file.id}
                    className="text-xs opacity-75 bg-black/10 rounded px-2 py-1"
                  >
                    📎 {file.name}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Timestamp */}
          {showTimestamp && (
            <div className={cn(
              "text-xs text-gray-500 mt-1 px-1",
              isUser ? "text-right" : "text-left"
            )}>
              {timeAgo}
            </div>
          )}

          {/* Processing metadata */}
          {message.metadata?.processingTime && (
            <div className="text-xs text-gray-400 mt-1 px-1">
              {message.metadata.processingTime}ms
              {message.metadata.tokens && ` • ${message.metadata.tokens} tokens`}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};