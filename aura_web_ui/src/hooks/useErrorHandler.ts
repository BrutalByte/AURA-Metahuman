import { useState, useCallback } from 'react';

interface ErrorInfo {
  message: string;
  details?: string;
  timestamp: Date;
  severity: 'error' | 'warning' | 'info';
  actionable: boolean;
}

export const useErrorHandler = () => {
  const [errors, setErrors] = useState<ErrorInfo[]>([]);

  const addError = useCallback((
    message: string,
    details?: string,
    severity: 'error' | 'warning' | 'info' = 'error'
  ) => {
    const error: ErrorInfo = {
      message,
      details,
      timestamp: new Date(),
      severity,
      actionable: true,
    };

    setErrors(prev => [...prev, error]);

    // Auto-remove info messages after 5 seconds
    if (severity === 'info') {
      setTimeout(() => {
        setErrors(prev => prev.filter(e => e !== error));
      }, 5000);
    }
  }, []);

  const removeError = useCallback((index: number) => {
    setErrors(prev => prev.filter((_, i) => i !== index));
  }, []);

  const clearErrors = useCallback(() => {
    setErrors([]);
  }, []);

  const handleAsyncError = useCallback(async <T>(
    asyncFn: () => Promise<T>,
    errorMessage?: string
  ): Promise<T | null> => {
    try {
      return await asyncFn();
    } catch (error) {
      const message = errorMessage || 'An unexpected error occurred';
      const details = error instanceof Error ? error.message : String(error);
      addError(message, details);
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