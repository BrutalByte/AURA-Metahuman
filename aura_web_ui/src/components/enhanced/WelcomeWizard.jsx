import React, { useState, useEffect } from 'react';
import { CheckCircleIcon, ExclamationTriangleIcon, InformationCircleIcon } from '@heroicons/react/24/outline';

const WelcomeWizard = ({ onComplete, onSkip }) => {
  const [currentStep, setCurrentStep] = useState(0);
  const [systemCheck, setSystemCheck] = useState({});
  const [userPreferences, setUserPreferences] = useState({
    theme: 'light',
    language: 'en',
    voice: 'default',
    notifications: true
  });
  const [isLoading, setIsLoading] = useState(false);

  const steps = [
    {
      id: 'welcome',
      title: 'Welcome to AURA',
      description: 'Your personal AI assistant that respects your privacy'
    },
    {
      id: 'system-check',
      title: 'System Check',
      description: 'Verifying your system meets the requirements'
    },
    {
      id: 'preferences',
      title: 'Preferences',
      description: 'Customize your AURA experience'
    },
    {
      id: 'models',
      title: 'AI Models',
      description: 'Configure AI models for optimal performance'
    },
    {
      id: 'complete',
      title: 'Setup Complete',
      description: 'You\'re ready to start using AURA!'
    }
  ];

  useEffect(() => {
    if (currentStep === 1) {
      performSystemCheck();
    }
  }, [currentStep]);

  const performSystemCheck = async () => {
    setIsLoading(true);
    try {
      const response = await fetch('/api/v1/system/check');
      const data = await response.json();
      setSystemCheck(data);
    } catch (error) {
      setSystemCheck({
        error: 'Failed to perform system check',
        requirements: {
          memory: { status: 'unknown', message: 'Could not check memory' },
          storage: { status: 'unknown', message: 'Could not check storage' },
          gpu: { status: 'unknown', message: 'Could not check GPU' }
        }
      });
    }
    setIsLoading(false);
  };

  const handleNext = () => {
    if (currentStep < steps.length - 1) {
      setCurrentStep(currentStep + 1);
    } else {
      onComplete(userPreferences);
    }
  };

  const handlePrevious = () => {
    if (currentStep > 0) {
      setCurrentStep(currentStep - 1);
    }
  };

  const renderStepContent = () => {
    switch (steps[currentStep].id) {
      case 'welcome':
        return (
          <div className="text-center space-y-6">
            <div className="mx-auto w-24 h-24 bg-blue-100 rounded-full flex items-center justify-center">
              <svg className="w-12 h-12 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
            </div>
            <div>
              <h2 className="text-2xl font-bold text-gray-900 mb-2">Welcome to AURA</h2>
              <p className="text-gray-600 max-w-md mx-auto">
                AURA is your personal AI assistant that runs entirely on your machine, 
                ensuring complete privacy and control over your data.
              </p>
            </div>
            <div className="bg-blue-50 p-4 rounded-lg">
              <h3 className="font-semibold text-blue-900 mb-2">Key Features:</h3>
              <ul className="text-sm text-blue-800 space-y-1">
                <li>• 100% local processing - your data never leaves your machine</li>
                <li>• Intelligent conversations with context awareness</li>
                <li>• Voice interaction with speech recognition and TTS</li>
                <li>• Semantic memory that learns your preferences</li>
                <li>• Knowledge base and web search capabilities</li>
              </ul>
            </div>
          </div>
        );

      case 'system-check':
        return (
          <div className="space-y-6">
            <div className="text-center">
              <h2 className="text-2xl font-bold text-gray-900 mb-2">System Check</h2>
              <p className="text-gray-600">
                We're checking if your system meets the requirements for optimal performance.
              </p>
            </div>
            
            {isLoading ? (
              <div className="flex justify-center">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
              </div>
            ) : (
              <div className="space-y-4">
                {systemCheck.requirements && Object.entries(systemCheck.requirements).map(([key, requirement]) => (
                  <div key={key} className="flex items-center space-x-3 p-3 border rounded-lg">
                    {requirement.status === 'pass' && (
                      <CheckCircleIcon className="h-6 w-6 text-green-500" />
                    )}
                    {requirement.status === 'warning' && (
                      <ExclamationTriangleIcon className="h-6 w-6 text-yellow-500" />
                    )}
                    {requirement.status === 'fail' && (
                      <ExclamationTriangleIcon className="h-6 w-6 text-red-500" />
                    )}
                    {requirement.status === 'unknown' && (
                      <InformationCircleIcon className="h-6 w-6 text-gray-500" />
                    )}
                    <div className="flex-1">
                      <div className="font-medium capitalize">{key}</div>
                      <div className="text-sm text-gray-600">{requirement.message}</div>
                    </div>
                  </div>
                ))}
                
                {systemCheck.recommendations && systemCheck.recommendations.length > 0 && (
                  <div className="bg-yellow-50 p-4 rounded-lg">
                    <h3 className="font-semibold text-yellow-900 mb-2">Recommendations:</h3>
                    <ul className="text-sm text-yellow-800 space-y-1">
                      {systemCheck.recommendations.map((rec, index) => (
                        <li key={index}>• {rec}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        );

      case 'preferences':
        return (
          <div className="space-y-6">
            <div className="text-center">
              <h2 className="text-2xl font-bold text-gray-900 mb-2">Customize Your Experience</h2>
              <p className="text-gray-600">
                Set your preferences to personalize AURA for your needs.
              </p>
            </div>
            
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Theme</label>
                <div className="flex space-x-4">
                  {['light', 'dark', 'auto'].map((theme) => (
                    <button
                      key={theme}
                      onClick={() => setUserPreferences({...userPreferences, theme})}
                      className={`px-4 py-2 rounded-lg border ${
                        userPreferences.theme === theme
                          ? 'border-blue-500 bg-blue-50 text-blue-700'
                          : 'border-gray-300 hover:border-gray-400'
                      }`}
                    >
                      {theme.charAt(0).toUpperCase() + theme.slice(1)}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Language</label>
                <select
                  value={userPreferences.language}
                  onChange={(e) => setUserPreferences({...userPreferences, language: e.target.value})}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                >
                  <option value="en">English</option>
                  <option value="es">Español</option>
                  <option value="fr">Français</option>
                  <option value="de">Deutsch</option>
                  <option value="zh">中文</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Voice</label>
                <select
                  value={userPreferences.voice}
                  onChange={(e) => setUserPreferences({...userPreferences, voice: e.target.value})}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                >
                  <option value="default">Default Voice</option>
                  <option value="female">Female Voice</option>
                  <option value="male">Male Voice</option>
                  <option value="custom">Custom Voice</option>
                </select>
              </div>

              <div className="flex items-center">
                <input
                  type="checkbox"
                  id="notifications"
                  checked={userPreferences.notifications}
                  onChange={(e) => setUserPreferences({...userPreferences, notifications: e.target.checked})}
                  className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                />
                <label htmlFor="notifications" className="ml-2 block text-sm text-gray-700">
                  Enable notifications
                </label>
              </div>
            </div>
          </div>
        );

      case 'models':
        return (
          <div className="space-y-6">
            <div className="text-center">
              <h2 className="text-2xl font-bold text-gray-900 mb-2">AI Models</h2>
              <p className="text-gray-600">
                Choose the AI models that best fit your hardware and needs.
              </p>
            </div>
            
            <div className="space-y-4">
              <div className="bg-blue-50 p-4 rounded-lg">
                <h3 className="font-semibold text-blue-900 mb-2">Recommended Configuration</h3>
                <p className="text-sm text-blue-800">
                  Based on your system check, we recommend these models for optimal performance:
                </p>
                <ul className="text-sm text-blue-800 mt-2 space-y-1">
                  <li>• Language Model: Llama 2 7B (Quantized)</li>
                  <li>• Speech Recognition: Whisper Base</li>
                  <li>• Text-to-Speech: Default Voice</li>
                </ul>
              </div>
              
              <div className="bg-yellow-50 p-4 rounded-lg">
                <h3 className="font-semibold text-yellow-900 mb-2">Note</h3>
                <p className="text-sm text-yellow-800">
                  Models will be downloaded automatically when you first use them. 
                  This may take several minutes depending on your internet connection.
                </p>
              </div>
            </div>
          </div>
        );

      case 'complete':
        return (
          <div className="text-center space-y-6">
            <div className="mx-auto w-24 h-24 bg-green-100 rounded-full flex items-center justify-center">
              <CheckCircleIcon className="w-12 h-12 text-green-600" />
            </div>
            <div>
              <h2 className="text-2xl font-bold text-gray-900 mb-2">Setup Complete!</h2>
              <p className="text-gray-600 max-w-md mx-auto">
                AURA is now configured and ready to use. You can start chatting, 
                ask questions, or explore the features.
              </p>
            </div>
            <div className="bg-green-50 p-4 rounded-lg">
              <h3 className="font-semibold text-green-900 mb-2">Quick Tips:</h3>
              <ul className="text-sm text-green-800 space-y-1">
                <li>• Try saying "Hello AURA" to start a conversation</li>
                <li>• Use the microphone button for voice input</li>
                <li>• Check the settings to customize your experience</li>
                <li>• Visit the help section for guides and tutorials</li>
              </ul>
            </div>
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <div className="fixed inset-0 bg-gray-50 z-50 flex items-center justify-center">
      <div className="bg-white rounded-lg shadow-xl max-w-2xl w-full mx-4 max-h-[90vh] overflow-y-auto">
        {/* Progress Bar */}
        <div className="px-6 py-4 border-b">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-gray-700">
              Step {currentStep + 1} of {steps.length}
            </span>
            <button
              onClick={onSkip}
              className="text-sm text-gray-500 hover:text-gray-700"
            >
              Skip Setup
            </button>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-2">
            <div
              className="bg-blue-600 h-2 rounded-full transition-all duration-300"
              style={{ width: `${((currentStep + 1) / steps.length) * 100}%` }}
            ></div>
          </div>
        </div>

        {/* Step Content */}
        <div className="px-6 py-8">
          {renderStepContent()}
        </div>

        {/* Navigation */}
        <div className="px-6 py-4 border-t flex justify-between">
          <button
            onClick={handlePrevious}
            disabled={currentStep === 0}
            className={`px-4 py-2 rounded-lg ${
              currentStep === 0
                ? 'text-gray-400 cursor-not-allowed'
                : 'text-gray-700 hover:bg-gray-100'
            }`}
          >
            Previous
          </button>
          <button
            onClick={handleNext}
            className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
          >
            {currentStep === steps.length - 1 ? 'Get Started' : 'Next'}
          </button>
        </div>
      </div>
    </div>
  );
};

export default WelcomeWizard;