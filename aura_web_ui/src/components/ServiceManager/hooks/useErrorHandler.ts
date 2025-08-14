import { useState, useCallback } from 'react';

export interface ErrorInfo {
  message: string;
  code?: string;
  timestamp: Date;
  context?: Record<string, unknown>;
}

export const useErrorHandler = () => {
  const [errors, setErrors] = useState<ErrorInfo[]>([]);

  const addError = useCallback((error: Error | string, context?: Record<string, unknown>) => {
    const errorInfo: ErrorInfo = {
      message: error instanceof Error ? error.message : error,
      code: error instanceof Error ? error.name : undefined,
      timestamp: new Date(),
      context,
    };

    setErrors(prev => [...prev, errorInfo]);

    // Auto-remove error after 10 seconds
    setTimeout(() => {
      setErrors(prev => prev.filter(e => e !== errorInfo));
    }, 10000);
  }, []);

  const removeError = useCallback((error: ErrorInfo) => {
    setErrors(prev => prev.filter(e => e !== error));
  }, []);

  const clearErrors = useCallback(() => {
    setErrors([]);
  }, []);

  const handleAsyncError = useCallback(async <T>(
    operation: () => Promise<T>,
    context?: Record<string, unknown>
  ): Promise<T | null> => {
    try {
      return await operation();
    } catch (error) {
      addError(error instanceof Error ? error : new Error(String(error)), context);
      return null;
    }
  }, [addError]);

  return {
    errors,
    addError,
    removeError,
    clearErrors,
    handleAsyncError,
  };
};