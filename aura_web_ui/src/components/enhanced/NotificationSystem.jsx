import React, { useState, useEffect, createContext, useContext } from 'react';
import { 
  CheckCircleIcon, 
  ExclamationTriangleIcon, 
  InformationCircleIcon, 
  XCircleIcon,
  XMarkIcon
} from '@heroicons/react/24/outline';

// Notification Context
const NotificationContext = createContext();

export const useNotifications = () => {
  const context = useContext(NotificationContext);
  if (!context) {
    throw new Error('useNotifications must be used within a NotificationProvider');
  }
  return context;
};

// Notification types
const NOTIFICATION_TYPES = {
  SUCCESS: 'success',
  ERROR: 'error',
  WARNING: 'warning',
  INFO: 'info'
};

// Notification component
const Notification = ({ notification, onDismiss }) => {
  const { id, type, title, message, actions, persistent, progress } = notification;

  const getIcon = () => {
    switch (type) {
      case NOTIFICATION_TYPES.SUCCESS:
        return <CheckCircleIcon className="h-6 w-6 text-green-400" />;
      case NOTIFICATION_TYPES.ERROR:
        return <XCircleIcon className="h-6 w-6 text-red-400" />;
      case NOTIFICATION_TYPES.WARNING:
        return <ExclamationTriangleIcon className="h-6 w-6 text-yellow-400" />;
      case NOTIFICATION_TYPES.INFO:
      default:
        return <InformationCircleIcon className="h-6 w-6 text-blue-400" />;
    }
  };

  const getBackgroundColor = () => {
    switch (type) {
      case NOTIFICATION_TYPES.SUCCESS:
        return 'bg-green-50 border-green-200';
      case NOTIFICATION_TYPES.ERROR:
        return 'bg-red-50 border-red-200';
      case NOTIFICATION_TYPES.WARNING:
        return 'bg-yellow-50 border-yellow-200';
      case NOTIFICATION_TYPES.INFO:
      default:
        return 'bg-blue-50 border-blue-200';
    }
  };

  return (
    <div className={`max-w-sm w-full ${getBackgroundColor()} border rounded-lg shadow-lg pointer-events-auto ring-1 ring-black ring-opacity-5 overflow-hidden`}>
      <div className="p-4">
        <div className="flex items-start">
          <div className="flex-shrink-0">
            {getIcon()}
          </div>
          <div className="ml-3 w-0 flex-1 pt-0.5">
            {title && (
              <p className="text-sm font-medium text-gray-900">
                {title}
              </p>
            )}
            {message && (
              <p className={`text-sm text-gray-500 ${title ? 'mt-1' : ''}`}>
                {message}
              </p>
            )}
            {actions && actions.length > 0 && (
              <div className="mt-3 flex space-x-2">
                {actions.map((action, index) => (
                  <button
                    key={index}
                    onClick={() => {
                      action.onClick();
                      if (action.dismissOnClick !== false) {
                        onDismiss(id);
                      }
                    }}
                    className={`text-sm font-medium ${
                      action.primary
                        ? 'text-blue-600 hover:text-blue-500'
                        : 'text-gray-600 hover:text-gray-500'
                    }`}
                  >
                    {action.label}
                  </button>
                ))}
              </div>
            )}
          </div>
          {!persistent && (
            <div className="ml-4 flex-shrink-0 flex">
              <button
                className="bg-white rounded-md inline-flex text-gray-400 hover:text-gray-500 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
                onClick={() => onDismiss(id)}
              >
                <span className="sr-only">Close</span>
                <XMarkIcon className="h-5 w-5" />
              </button>
            </div>
          )}
        </div>
      </div>
      {progress !== undefined && (
        <div className="bg-gray-200 h-1">
          <div
            className="bg-blue-600 h-1 transition-all duration-300"
            style={{ width: `${progress}%` }}
          />
        </div>
      )}
    </div>
  );
};

// Notification container
const NotificationContainer = ({ notifications, onDismiss }) => {
  return (
    <div
      aria-live="assertive"
      className="fixed inset-0 flex items-end justify-center px-4 py-6 pointer-events-none sm:p-6 sm:items-start sm:justify-end z-50"
    >
      <div className="w-full flex flex-col items-center space-y-4 sm:items-end">
        {notifications.map((notification) => (
          <div
            key={notification.id}
            className="transform transition-all duration-300 ease-in-out"
          >
            <Notification
              notification={notification}
              onDismiss={onDismiss}
            />
          </div>
        ))}
      </div>
    </div>
  );
};

// Notification Provider
export const NotificationProvider = ({ children }) => {
  const [notifications, setNotifications] = useState([]);

  const addNotification = (notification) => {
    const id = Date.now().toString() + Math.random().toString(36).substr(2);
    const newNotification = {
      id,
      type: NOTIFICATION_TYPES.INFO,
      duration: 5000,
      persistent: false,
      ...notification
    };

    setNotifications(prev => [...prev, newNotification]);

    // Auto-dismiss if not persistent
    if (!newNotification.persistent && newNotification.duration > 0) {
      setTimeout(() => {
        dismissNotification(id);
      }, newNotification.duration);
    }

    return id;
  };

  const dismissNotification = (id) => {
    setNotifications(prev => prev.filter(notification => notification.id !== id));
  };

  const updateNotification = (id, updates) => {
    setNotifications(prev =>
      prev.map(notification =>
        notification.id === id
          ? { ...notification, ...updates }
          : notification
      )
    );
  };

  const clearAllNotifications = () => {
    setNotifications([]);
  };

  // Convenience methods
  const showSuccess = (title, message, options = {}) => {
    return addNotification({
      type: NOTIFICATION_TYPES.SUCCESS,
      title,
      message,
      ...options
    });
  };

  const showError = (title, message, options = {}) => {
    return addNotification({
      type: NOTIFICATION_TYPES.ERROR,
      title,
      message,
      duration: 8000, // Longer duration for errors
      ...options
    });
  };

  const showWarning = (title, message, options = {}) => {
    return addNotification({
      type: NOTIFICATION_TYPES.WARNING,
      title,
      message,
      duration: 6000,
      ...options
    });
  };

  const showInfo = (title, message, options = {}) => {
    return addNotification({
      type: NOTIFICATION_TYPES.INFO,
      title,
      message,
      ...options
    });
  };

  const showProgress = (title, message, options = {}) => {
    return addNotification({
      type: NOTIFICATION_TYPES.INFO,
      title,
      message,
      persistent: true,
      progress: 0,
      ...options
    });
  };

  const value = {
    notifications,
    addNotification,
    dismissNotification,
    updateNotification,
    clearAllNotifications,
    showSuccess,
    showError,
    showWarning,
    showInfo,
    showProgress,
    NOTIFICATION_TYPES
  };

  return (
    <NotificationContext.Provider value={value}>
      {children}
      <NotificationContainer
        notifications={notifications}
        onDismiss={dismissNotification}
      />
    </NotificationContext.Provider>
  );
};

// Hook for common notification patterns
export const useCommonNotifications = () => {
  const { showSuccess, showError, showWarning, showInfo, showProgress, updateNotification } = useNotifications();

  const notifyApiError = (error, context = '') => {
    const title = context ? `${context} Failed` : 'Operation Failed';
    const message = error.response?.data?.message || error.message || 'An unexpected error occurred';
    
    return showError(title, message, {
      actions: [
        {
          label: 'Retry',
          onClick: () => window.location.reload(),
          primary: true
        },
        {
          label: 'Report Issue',
          onClick: () => window.open('https://github.com/aura/aura/issues', '_blank')
        }
      ]
    });
  };

  const notifyConnectionError = () => {
    return showError(
      'Connection Error',
      'Unable to connect to AURA services. Please check your connection.',
      {
        persistent: true,
        actions: [
          {
            label: 'Retry',
            onClick: () => window.location.reload(),
            primary: true
          }
        ]
      }
    );
  };

  const notifySuccess = (message, context = '') => {
    const title = context ? `${context} Successful` : 'Success';
    return showSuccess(title, message);
  };

  const notifyProgress = (title, initialMessage = '') => {
    const id = showProgress(title, initialMessage);
    
    return {
      update: (progress, message) => {
        updateNotification(id, { progress, message });
      },
      complete: (message = 'Completed successfully') => {
        updateNotification(id, {
          type: NOTIFICATION_TYPES.SUCCESS,
          message,
          persistent: false,
          duration: 3000,
          progress: undefined
        });
      },
      error: (message = 'Operation failed') => {
        updateNotification(id, {
          type: NOTIFICATION_TYPES.ERROR,
          message,
          persistent: false,
          duration: 5000,
          progress: undefined
        });
      }
    };
  };

  return {
    notifyApiError,
    notifyConnectionError,
    notifySuccess,
    notifyProgress
  };
};

export default NotificationProvider;