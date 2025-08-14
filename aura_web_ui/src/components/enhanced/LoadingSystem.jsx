import React, { useState, useEffect, createContext, useContext } from 'react';
import { Transition } from '@headlessui/react';

// Loading Context
const LoadingContext = createContext();

export const useLoading = () => {
  const context = useContext(LoadingContext);
  if (!context) {
    throw new Error('useLoading must be used within a LoadingProvider');
  }
  return context;
};

// Loading Spinner Component
const LoadingSpinner = ({ size = 'md', color = 'blue' }) => {
  const sizeClasses = {
    sm: 'h-4 w-4',
    md: 'h-8 w-8',
    lg: 'h-12 w-12',
    xl: 'h-16 w-16'
  };

  const colorClasses = {
    blue: 'border-blue-600',
    gray: 'border-gray-600',
    white: 'border-white',
    green: 'border-green-600',
    red: 'border-red-600'
  };

  return (
    <div
      className={`animate-spin rounded-full border-2 border-t-transparent ${sizeClasses[size]} ${colorClasses[color]}`}
    />
  );
};

// Progress Bar Component
const ProgressBar = ({ progress, showPercentage = true, color = 'blue', height = 'sm' }) => {
  const heightClasses = {
    xs: 'h-1',
    sm: 'h-2',
    md: 'h-3',
    lg: 'h-4'
  };

  const colorClasses = {
    blue: 'bg-blue-600',
    green: 'bg-green-600',
    yellow: 'bg-yellow-600',
    red: 'bg-red-600'
  };

  return (
    <div className="w-full">
      <div className={`w-full bg-gray-200 rounded-full ${heightClasses[height]}`}>
        <div
          className={`${colorClasses[color]} ${heightClasses[height]} rounded-full transition-all duration-300 ease-out`}
          style={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
        />
      </div>
      {showPercentage && (
        <div className="text-sm text-gray-600 mt-1 text-center">
          {Math.round(progress)}%
        </div>
      )}
    </div>
  );
};

// Skeleton Loader Component
const SkeletonLoader = ({ lines = 3, className = '' }) => {
  return (
    <div className={`animate-pulse ${className}`}>
      {Array.from({ length: lines }).map((_, index) => (
        <div key={index} className="space-y-3">
          <div className="h-4 bg-gray-200 rounded w-3/4"></div>
          {index < lines - 1 && <div className="h-4 bg-gray-200 rounded w-1/2"></div>}
        </div>
      ))}
    </div>
  );
};

// Full Screen Loading Overlay
const LoadingOverlay = ({ isVisible, message, progress, onCancel }) => {
  return (
    <Transition
      show={isVisible}
      enter="transition-opacity duration-300"
      enterFrom="opacity-0"
      enterTo="opacity-100"
      leave="transition-opacity duration-300"
      leaveFrom="opacity-100"
      leaveTo="opacity-0"
    >
      <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
        <div className="bg-white rounded-lg p-8 max-w-sm w-full mx-4 text-center">
          <LoadingSpinner size="xl" />
          {message && (
            <p className="mt-4 text-gray-700 font-medium">{message}</p>
          )}
          {progress !== undefined && (
            <div className="mt-4">
              <ProgressBar progress={progress} />
            </div>
          )}
          {onCancel && (
            <button
              onClick={onCancel}
              className="mt-4 px-4 py-2 text-sm text-gray-600 hover:text-gray-800 transition-colors"
            >
              Cancel
            </button>
          )}
        </div>
      </div>
    </Transition>
  );
};

// Loading Button Component
const LoadingButton = ({ 
  children, 
  loading = false, 
  disabled = false, 
  onClick, 
  className = '',
  variant = 'primary',
  size = 'md',
  ...props 
}) => {
  const baseClasses = 'inline-flex items-center justify-center font-medium rounded-lg transition-colors focus:outline-none focus:ring-2 focus:ring-offset-2';
  
  const variantClasses = {
    primary: 'bg-blue-600 text-white hover:bg-blue-700 focus:ring-blue-500 disabled:bg-blue-300',
    secondary: 'bg-gray-600 text-white hover:bg-gray-700 focus:ring-gray-500 disabled:bg-gray-300',
    outline: 'border border-gray-300 text-gray-700 hover:bg-gray-50 focus:ring-blue-500 disabled:bg-gray-100',
    danger: 'bg-red-600 text-white hover:bg-red-700 focus:ring-red-500 disabled:bg-red-300'
  };

  const sizeClasses = {
    sm: 'px-3 py-1.5 text-sm',
    md: 'px-4 py-2 text-sm',
    lg: 'px-6 py-3 text-base'
  };

  const isDisabled = disabled || loading;

  return (
    <button
      onClick={onClick}
      disabled={isDisabled}
      className={`${baseClasses} ${variantClasses[variant]} ${sizeClasses[size]} ${className} ${
        isDisabled ? 'cursor-not-allowed' : 'cursor-pointer'
      }`}
      {...props}
    >
      {loading && (
        <LoadingSpinner 
          size="sm" 
          color={variant === 'outline' ? 'gray' : 'white'} 
        />
      )}
      <span className={loading ? 'ml-2' : ''}>{children}</span>
    </button>
  );
};

// Loading Provider
export const LoadingProvider = ({ children }) => {
  const [loadingStates, setLoadingStates] = useState({});
  const [globalLoading, setGlobalLoading] = useState({
    isLoading: false,
    message: '',
    progress: undefined,
    onCancel: null
  });

  const setLoading = (key, isLoading, options = {}) => {
    setLoadingStates(prev => ({
      ...prev,
      [key]: isLoading ? { isLoading: true, ...options } : undefined
    }));
  };

  const isLoading = (key) => {
    return loadingStates[key]?.isLoading || false;
  };

  const getLoadingState = (key) => {
    return loadingStates[key] || { isLoading: false };
  };

  const showGlobalLoading = (message, options = {}) => {
    setGlobalLoading({
      isLoading: true,
      message,
      ...options
    });
  };

  const hideGlobalLoading = () => {
    setGlobalLoading({
      isLoading: false,
      message: '',
      progress: undefined,
      onCancel: null
    });
  };

  const updateGlobalProgress = (progress, message) => {
    setGlobalLoading(prev => ({
      ...prev,
      progress,
      ...(message && { message })
    }));
  };

  const value = {
    setLoading,
    isLoading,
    getLoadingState,
    showGlobalLoading,
    hideGlobalLoading,
    updateGlobalProgress,
    globalLoading
  };

  return (
    <LoadingContext.Provider value={value}>
      {children}
      <LoadingOverlay
        isVisible={globalLoading.isLoading}
        message={globalLoading.message}
        progress={globalLoading.progress}
        onCancel={globalLoading.onCancel}
      />
    </LoadingContext.Provider>
  );
};

// Hook for async operations with loading states
export const useAsyncOperation = () => {
  const { setLoading, showGlobalLoading, hideGlobalLoading, updateGlobalProgress } = useLoading();

  const executeWithLoading = async (key, operation, options = {}) => {
    const { 
      globalLoading = false, 
      message = 'Loading...', 
      onError,
      onSuccess,
      onFinally 
    } = options;

    try {
      if (globalLoading) {
        showGlobalLoading(message);
      } else {
        setLoading(key, true, { message });
      }

      const result = await operation();
      
      if (onSuccess) {
        onSuccess(result);
      }
      
      return result;
    } catch (error) {
      if (onError) {
        onError(error);
      } else {
        throw error;
      }
    } finally {
      if (globalLoading) {
        hideGlobalLoading();
      } else {
        setLoading(key, false);
      }
      
      if (onFinally) {
        onFinally();
      }
    }
  };

  const executeWithProgress = async (operation, options = {}) => {
    const { message = 'Processing...', onProgress } = options;

    showGlobalLoading(message, { progress: 0 });

    try {
      const result = await operation((progress, progressMessage) => {
        updateGlobalProgress(progress, progressMessage);
        if (onProgress) {
          onProgress(progress, progressMessage);
        }
      });

      return result;
    } finally {
      hideGlobalLoading();
    }
  };

  return {
    executeWithLoading,
    executeWithProgress
  };
};

// Higher-order component for loading states
export const withLoading = (Component, loadingKey) => {
  return function WithLoadingComponent(props) {
    const { isLoading, getLoadingState } = useLoading();
    const loadingState = getLoadingState(loadingKey);

    if (loadingState.isLoading) {
      return (
        <div className="flex items-center justify-center p-8">
          <div className="text-center">
            <LoadingSpinner size="lg" />
            {loadingState.message && (
              <p className="mt-4 text-gray-600">{loadingState.message}</p>
            )}
          </div>
        </div>
      );
    }

    return <Component {...props} />;
  };
};

// Export components
export {
  LoadingSpinner,
  ProgressBar,
  SkeletonLoader,
  LoadingOverlay,
  LoadingButton
};

export default LoadingProvider;