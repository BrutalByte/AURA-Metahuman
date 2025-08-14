import React, { useState } from 'react';

interface ErrorMessageProps {
  title?: string;
  message: string;
  details?: string;
  actionable?: boolean;
  onRetry?: () => void;
  onDismiss?: () => void;
  severity?: 'error' | 'warning' | 'info';
}

const ErrorMessage: React.FC<ErrorMessageProps> = ({
  title = 'Error',
  message,
  details,
  actionable = false,
  onRetry,
  onDismiss,
  severity = 'error',
}) => {
  const [showDetails, setShowDetails] = useState(false);

  const getSeverityIcon = () => {
    switch (severity) {
      case 'error':
        return (
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        );
      case 'warning':
        return (
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L3.732 16.5c-.77.833.192 2.5 1.732 2.5z" />
          </svg>
        );
      case 'info':
        return (
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        );
      default:
        return (
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
        );
    }
  };

  const getSeverityClasses = () => {
    const baseClasses = "card p-4 border-l-4";
    switch (severity) {
      case 'error':
        return `${baseClasses} border-l-error-500 bg-error-50 text-error-800`;
      case 'warning':
        return `${baseClasses} border-l-warning-500 bg-warning-50 text-warning-800`;
      case 'info':
        return `${baseClasses} border-l-primary-500 bg-primary-50 text-primary-800`;
      default:
        return `${baseClasses} border-l-error-500 bg-error-50 text-error-800`;
    }
  };

  const getActionableGuidance = () => {
    if (!actionable) return null;

    const commonSolutions = [
      'Check your internet connection',
      'Verify that AURA services are running',
      'Try refreshing the page',
      'Check the browser console for additional errors',
    ];

    // Provide specific guidance based on error message
    let specificGuidance: string[] = [];
    
    if (message.toLowerCase().includes('network') || message.toLowerCase().includes('fetch')) {
      specificGuidance = [
        'Check if the AURA backend services are running',
        'Verify the service URLs in your configuration',
        'Check for firewall or proxy issues',
      ];
    } else if (message.toLowerCase().includes('timeout')) {
      specificGuidance = [
        'The service may be overloaded - try again in a moment',
        'Check if your system has sufficient resources',
        'Consider increasing timeout values in configuration',
      ];
    } else if (message.toLowerCase().includes('unauthorized') || message.toLowerCase().includes('403')) {
      specificGuidance = [
        'Check your authentication credentials',
        'Verify API keys are correctly configured',
        'Ensure you have the necessary permissions',
      ];
    }

    const allGuidance = specificGuidance.length > 0 ? specificGuidance : commonSolutions;

    return (
      <div className="error-guidance">
        <h4>Suggested Actions:</h4>
        <ul>
          {allGuidance.map((suggestion, index) => (
            <li key={index}>{suggestion}</li>
          ))}
        </ul>
      </div>
    );
  };

  return (
    <div className={getSeverityClasses()}>
      <div className="flex items-start gap-3">
        <div className="flex-shrink-0 mt-0.5">
          {getSeverityIcon()}
        </div>
        
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-lg font-semibold">{title}</h3>
            {onDismiss && (
              <button 
                onClick={onDismiss}
                className="flex-shrink-0 p-1 rounded-full hover:bg-black hover:bg-opacity-10 transition"
                aria-label="Dismiss"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            )}
          </div>

          <p className="text-sm mb-3 leading-relaxed">{message}</p>
          
          {details && (
            <div className="mb-3">
              <button
                onClick={() => setShowDetails(!showDetails)}
                className="flex items-center gap-2 text-sm font-medium hover:underline"
              >
                <svg 
                  className={`w-4 h-4 transition-transform ${showDetails ? 'rotate-90' : ''}`}
                  fill="none" 
                  stroke="currentColor" 
                  viewBox="0 0 24 24"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                </svg>
                Technical Details
              </button>
              {showDetails && (
                <div className="mt-2 p-3 bg-black bg-opacity-10 rounded-md">
                  <pre className="text-xs font-mono whitespace-pre-wrap break-words">{details}</pre>
                </div>
              )}
            </div>
          )}

          {getActionableGuidance()}

          {(onRetry || onDismiss) && (
            <div className="flex gap-2 mt-4">
              {onRetry && (
                <button className="btn btn-primary btn-sm" onClick={onRetry}>
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                  </svg>
                  Try Again
                </button>
              )}
              {onDismiss && !onRetry && (
                <button className="btn btn-secondary btn-sm" onClick={onDismiss}>
                  Dismiss
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default ErrorMessage;