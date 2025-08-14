import { useCallback } from 'react';
import { AxiosError } from 'axios';
import { toast } from 'sonner';
import { useUIStore, createErrorNotification, createWarningNotification } from '@/stores/uiStore';

interface ApiErrorOptions {
  showToast?: boolean;
  showNotification?: boolean;
  logError?: boolean;
  retryable?: boolean;
}

interface RetryOptions {
  maxRetries?: number;
  retryDelay?: number;
  exponentialBackoff?: boolean;
}

// Custom hook for handling API errors with toast notifications and retry logic
export const useApiError = () => {
  const { addNotification } = useUIStore();

  // Main error handler
  const handleError = useCallback((
    error: unknown,
    context?: string,
    options: ApiErrorOptions = {}
  ) => {
    const {
      showToast = true,
      showNotification = false,
      logError = true,
      retryable = false,
    } = options;

    let title = 'Error';
    let message = 'An unexpected error occurred';
    let errorType: 'error' | 'warning' = 'error';

    // Parse different error types
    if (error instanceof AxiosError) {
      const status = error.response?.status;
      const responseData = error.response?.data;

      // Determine error type and message based on status code
      if (status) {
        switch (true) {
          case status >= 400 && status < 500:
            errorType = 'warning';
            title = 'Client Error';
            message = responseData?.message || `Request failed (${status})`;
            break;
          case status >= 500:
            title = 'Server Error';
            message = responseData?.message || 'Server is experiencing issues';
            break;
          case status === 0:
            title = 'Connection Error';
            message = 'Unable to connect to the server';
            break;
          default:
            message = responseData?.message || error.message;
        }
      } else if (error.code === 'ECONNABORTED') {
        title = 'Timeout Error';
        message = 'Request timed out. Please try again.';
      } else if (error.code === 'ERR_NETWORK') {
        title = 'Network Error';
        message = 'Network connection failed. Check your connection.';
      } else {
        message = error.message || 'Request failed';
      }

      // Add context if provided
      if (context) {
        message = `${context}: ${message}`;
      }
    } else if (error instanceof Error) {
      message = error.message;
      if (context) {
        message = `${context}: ${message}`;
      }
    } else if (typeof error === 'string') {
      message = error;
    }

    // Log error if enabled
    if (logError) {
      console.error(`[API Error]${context ? ` [${context}]` : ''}`, error);
    }

    // Show toast notification
    if (showToast) {
      if (errorType === 'error') {
        toast.error(title, {
          description: message,
          duration: 5000,
          action: retryable ? {
            label: 'Retry',
            onClick: () => {
              // Retry callback will be handled by the calling component
              console.log('Retry requested');
            },
          } : undefined,
        });
      } else {
        toast.warning(title, {
          description: message,
          duration: 4000,
        });
      }
    }

    // Add to notification store
    if (showNotification) {
      const notification = errorType === 'error' 
        ? createErrorNotification(title, message, 8000)
        : createWarningNotification(title, message, 6000);
      
      addNotification(notification);
    }

    return {
      title,
      message,
      type: errorType,
      retryable,
    };
  }, [addNotification]);

  // Retry wrapper with exponential backoff
  const withRetry = useCallback(async <T>(
    operation: () => Promise<T>,
    options: RetryOptions = {}
  ): Promise<T> => {
    const {
      maxRetries = 3,
      retryDelay = 1000,
      exponentialBackoff = true,
    } = options;

    let lastError: unknown;
    
    for (let attempt = 0; attempt <= maxRetries; attempt++) {
      try {
        return await operation();
      } catch (error) {
        lastError = error;
        
        // Don't retry on the last attempt
        if (attempt === maxRetries) {
          break;
        }

        // Don't retry on client errors (4xx)
        if (error instanceof AxiosError && 
            error.response?.status && 
            error.response.status >= 400 && 
            error.response.status < 500) {
          break;
        }

        // Calculate delay for next retry
        const delay = exponentialBackoff 
          ? retryDelay * Math.pow(2, attempt)
          : retryDelay;

        // Wait before retrying
        await new Promise(resolve => setTimeout(resolve, delay));
        
        console.log(`Retrying operation (attempt ${attempt + 2}/${maxRetries + 1})`);
      }
    }

    // If we get here, all retries failed
    throw lastError;
  }, []);

  // Network status checker
  const checkNetworkStatus = useCallback(() => {
    if (!navigator.onLine) {
      handleError('You are currently offline. Please check your internet connection.', 'Network Status', {
        showToast: true,
        retryable: false,
      });
      return false;
    }
    return true;
  }, [handleError]);

  // Service availability checker
  const checkServiceAvailability = useCallback(async (serviceUrl: string, serviceName: string) => {
    try {
      const response = await fetch(`${serviceUrl}/health`, {
        method: 'GET',
        timeout: 5000,
      } as RequestInit);
      
      if (!response.ok) {
        throw new Error(`Service returned ${response.status}`);
      }
      
      return true;
    } catch {
      handleError(
        `${serviceName} service is not available`,
        'Service Check',
        {
          showToast: true,
          retryable: true,
        }
      );
      return false;
    }
  }, [handleError]);

  // Success handler for positive feedback
  const handleSuccess = useCallback((message: string, showToast = true) => {
    if (showToast) {
      toast.success('Success', {
        description: message,
        duration: 3000,
      });
    }
  }, []);

  // Warning handler for non-critical issues
  const handleWarning = useCallback((message: string, context?: string, showToast = true) => {
    const fullMessage = context ? `${context}: ${message}` : message;
    
    if (showToast) {
      toast.warning('Warning', {
        description: fullMessage,
        duration: 4000,
      });
    }
  }, []);

  return {
    handleError,
    handleSuccess,
    handleWarning,
    withRetry,
    checkNetworkStatus,
    checkServiceAvailability,
  };
};