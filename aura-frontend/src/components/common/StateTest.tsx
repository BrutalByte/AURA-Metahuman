'use client';

import { useEffect } from 'react';
import { useChatStore, useSettings, useApiError } from '@/hooks';
import { useUIStore } from '@/stores';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

// Test component to verify state management is working
export function StateTest() {
  const { 
    currentConversationId, 
    addMessage, 
    createNewConversation,
    getCurrentMessages 
  } = useChatStore();
  
  const { 
    appearance, 
    chat, 
    setTheme, 
    setAutoScroll 
  } = useSettings();
  
  const { 
    sidebarOpen, 
    connectionStatus, 
    notifications,
    setSidebarOpen, 
    setConnectionStatus,
    addNotification 
  } = useUIStore();
  
  const { handleError, handleSuccess } = useApiError();

  // Initialize a conversation on mount
  useEffect(() => {
    if (!currentConversationId) {
      createNewConversation('Test Conversation');
    }
  }, [currentConversationId, createNewConversation]);

  const testAddMessage = () => {
    if (!currentConversationId) return;
    
    addMessage({
      conversationId: currentConversationId,
      role: 'user',
      content: `Test message at ${new Date().toLocaleTimeString()}`,
    });
  };

  const testAddAIMessage = () => {
    if (!currentConversationId) return;
    
    addMessage({
      conversationId: currentConversationId,
      role: 'assistant',
      content: `AI response at ${new Date().toLocaleTimeString()}`,
      metadata: {
        tokens: 42,
        processingTime: 1500,
      },
    });
  };

  const testNotification = () => {
    addNotification({
      type: 'success',
      title: 'Test Notification',
      message: 'This is a test notification from the state management system',
    });
  };

  const testError = () => {
    handleError(new Error('This is a test error'), 'State Test');
  };

  const testSuccess = () => {
    handleSuccess('State management is working correctly!');
  };

  const currentMessages = getCurrentMessages();

  return (
    <div className="p-6 space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>State Management Test</CardTitle>
          <CardDescription>
            Testing Zustand stores, React Query, and custom hooks
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Chat State Test */}
          <div className="space-y-2">
            <h3 className="text-lg font-semibold">Chat State</h3>
            <div className="grid grid-cols-2 gap-2">
              <Button onClick={testAddMessage} variant="outline">
                Add User Message
              </Button>
              <Button onClick={testAddAIMessage} variant="outline">
                Add AI Message
              </Button>
            </div>
            <div className="text-sm text-muted-foreground">
              Current Conversation: {currentConversationId || 'None'}
              <br />
              Messages: {currentMessages.length}
            </div>
          </div>

          {/* Settings State Test */}
          <div className="space-y-2">
            <h3 className="text-lg font-semibold">Settings State</h3>
            <div className="grid grid-cols-2 gap-2">
              <Button 
                onClick={() => setTheme(appearance.theme === 'light' ? 'dark' : 'light')}
                variant="outline"
              >
                Toggle Theme ({appearance.theme})
              </Button>
              <Button 
                onClick={() => setAutoScroll(!chat.autoScroll)}
                variant="outline"
              >
                Toggle Auto-scroll ({chat.autoScroll ? 'On' : 'Off'})
              </Button>
            </div>
          </div>

          {/* UI State Test */}
          <div className="space-y-2">
            <h3 className="text-lg font-semibold">UI State</h3>
            <div className="grid grid-cols-2 gap-2">
              <Button 
                onClick={() => setSidebarOpen(!sidebarOpen)}
                variant="outline"
              >
                Toggle Sidebar ({sidebarOpen ? 'Open' : 'Closed'})
              </Button>
              <Button 
                onClick={() => setConnectionStatus(
                  connectionStatus === 'connected' ? 'disconnected' : 'connected'
                )}
                variant="outline"
              >
                Toggle Connection ({connectionStatus})
              </Button>
            </div>
            <div className="text-sm text-muted-foreground">
              Notifications: {notifications.length}
            </div>
          </div>

          {/* Notification Tests */}
          <div className="space-y-2">
            <h3 className="text-lg font-semibold">Notifications & Toasts</h3>
            <div className="grid grid-cols-3 gap-2">
              <Button onClick={testNotification} variant="outline">
                Add Notification
              </Button>
              <Button onClick={testError} variant="outline">
                Test Error Toast
              </Button>
              <Button onClick={testSuccess} variant="outline">
                Test Success Toast
              </Button>
            </div>
          </div>

          {/* Recent Messages Display */}
          {currentMessages.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-lg font-semibold">Recent Messages</h3>
              <div className="max-h-40 overflow-y-auto space-y-1">
                {currentMessages.slice(-5).map((message) => (
                  <div 
                    key={message.id} 
                    className="text-sm p-2 bg-muted rounded"
                  >
                    <span className="font-medium">{message.role}:</span> {message.content}
                  </div>
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}