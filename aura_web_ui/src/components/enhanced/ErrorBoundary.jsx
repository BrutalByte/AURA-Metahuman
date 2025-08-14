import React from 'react';
import { ExclamationTriangleIcon, ArrowPathIcon, HomeIcon } from '@heroicons/react/24/outline';

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = {
      hasError: false,
      error: null,
      errorInfo: null,
      errorId: null
    };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      errorId: Date.now().toString(36) + Math.random().toString(36).substr(2)
    };
  }

  componentDidCatch(error, errorInfo) {
    this.setState({
      error,
      errorInfo
    });

    // Log error to console in development
    if (process.env.NODE_ENV === 'development') {
      console.error('Error caught by boundary:', error, errorInfo);
    }

    // Send error to monitoring service
    this.reportError(error, errorInfo);
  }

  reportError = async (error, errorInfo) => {
    try {
      await fetch('/api/v1/errors/report', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          error: {
            message: error.message,
            stack: error.stack,
            name: error.name
          },
          errorInfo,
          errorId: this.state.errorId,
          timestamp: new Date().toISOString(),
          userAgent: navigator.userAgent,
          url: window.location.href
        })
      });
    } catch (reportingError) {
      console.error('Failed to report error:', reportingError);
    }
  };

  handleRetry = () => {
    this.setState({
      hasError: false,
      error: null,
      errorInfo: null,
      errorId: null
    });
  };

  handleReload = () => {
    window.location.reload();
  };

  handleGoHome = () => {
    window.location.href = '/';
  };

  render() {
    if (this.state.hasError) {
      const { error, errorId } = this.state;
      const isNetworkError = error?.message?.includes('fetch') || error?.message?.includes('network');
      const isChunkError = error?.message?.includes('Loading chunk') || error?.message?.includes('ChunkLoadError');

      return (
        <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
          <div className="max-w-md w-full bg-white rounded-lg shadow-lg p-6">
            <div className="text-center">
              <ExclamationTriangleIcon className="mx-auto h-12 w-12 text-red-500 mb-4" />
              <h1 className="text-xl font-semibold text-gray-900 mb-2">
                {isNetworkError ? 'Connection Error' : 
                 isChunkError ? 'Loading Error' : 
                 'Something went wrong'}
              </h1>
              <p className="text-gray-600 mb-6">
                {isNetworkError ? 
                  'Unable to connect to AURA services. Please check your connection and try again.' :
                 isChunkError ?
                  'Failed to load application resources. This usually happens after an update.' :
                  'An unexpected error occurred. We\'ve been notified and are working to fix it.'}
              </p>
            </div>

            {/* Error Details (Development Only) */}
            {process.env.NODE_ENV === 'development' && error && (
              <div className="mb-6 p-3 bg-red-50 border border-red-200 rounded text-sm">
                <details>
                  <summary className="cursor-pointer font-medium text-red-800">
                    Error Details (Dev Mode)
                  </summary>
                  <div className="mt-2 text-red-700">
                    <div className="font-mono text-xs break-all">
                      {error.message}
                    </div>
                    {error.stack && (
                      <pre className="mt-2 text-xs overflow-auto max-h-32">
                        {error.stack}
                      </pre>
                    )}
                  </div>
                </details>
              </div>
            )}

            {/* Error ID for Support */}
            <div className="mb-6 p-3 bg-gray-50 border border-gray-200 rounded text-sm">
              <div className="font-medium text-gray-700 mb-1">Error ID:</div>
              <div className="font-mono text-xs text-gray-600 break-all">
                {errorId}
              </div>
              <div className="text-xs text-gray-500 mt-1">
                Include this ID when reporting the issue
              </div>
            </div>

            {/* Action Buttons */}
            <div className="space-y-3">
              {isChunkError ? (
                <button
                  onClick={this.handleReload}
                  className="w-full flex items-center justify-center px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
                >
                  <ArrowPathIcon className="h-4 w-4 mr-2" />
                  Reload Page
                </button>
              ) : (
                <button
                  onClick={this.handleRetry}
                  className="w-full flex items-center justify-center px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
                >
                  <ArrowPathIcon className="h-4 w-4 mr-2" />
                  Try Again
                </button>
              )}
              
              <button
                onClick={this.handleGoHome}
                className="w-full flex items-center justify-center px-4 py-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition-colors"
              >
                <HomeIcon className="h-4 w-4 mr-2" />
                Go to Home
              </button>
            </div>

            {/* Help Links */}
            <div className="mt-6 pt-4 border-t border-gray-200">
              <div className="text-sm text-gray-600 text-center">
                Need help?{' '}
                <a 
                  href="/docs/troubleshooting" 
                  className="text-blue-600 hover:text-blue-700"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  View troubleshooting guide
                </a>
                {' '}or{' '}
                <a 
                  href="https://github.com/aura/aura/issues" 
                  className="text-blue-600 hover:text-blue-700"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  report an issue
                </a>
              </div>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

// Higher-order component for functional components
export const withErrorBoundary = (Component, errorBoundaryProps = {}) => {
  return function WithErrorBoundaryComponent(props) {
    return (
      <ErrorBoundary {...errorBoundaryProps}>
        <Component {...props} />
      </ErrorBoundary>
    );
  };
};

// Hook for manual error reporting
export const useErrorReporting = () => {
  const reportError = async (error, context = {}) => {
    try {
      await fetch('/api/v1/errors/report', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          error: {
            message: error.message,
            stack: error.stack,
            name: error.name
          },
          context,
          errorId: Date.now().toString(36) + Math.random().toString(36).substr(2),
          timestamp: new Date().toISOString(),
          userAgent: navigator.userAgent,
          url: window.location.href
        })
      });
    } catch (reportingError) {
      console.error('Failed to report error:', reportingError);
    }
  };

  return { reportError };
};

export default ErrorBoundary;