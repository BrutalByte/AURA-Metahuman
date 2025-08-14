import React, { useState, useEffect } from 'react';
import LoadingIndicator from './LoadingIndicator';
import ErrorMessage from './ErrorMessage';

interface SetupStep {
  id: string;
  title: string;
  description: string;
  component: React.ComponentType<StepProps>;
  validation?: () => Promise<boolean>;
  required: boolean;
}

interface StepProps {
  onNext: () => void;
  onPrevious: () => void;
  onComplete: (data: any) => void;
  stepData: any;
  setStepData: (data: any) => void;
}

interface SetupWizardProps {
  onComplete: (setupData: any) => void;
  onCancel?: () => void;
}

const SetupWizard: React.FC<SetupWizardProps> = ({ onComplete, onCancel }) => {
  const [currentStep, setCurrentStep] = useState(0);
  const [setupData, setSetupData] = useState<Record<string, any>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [validationResults, setValidationResults] = useState<Record<string, boolean>>({});

  const steps: SetupStep[] = [
    {
      id: 'welcome',
      title: 'Welcome to AURA',
      description: 'Let\'s get your AI assistant set up and running',
      component: WelcomeStep,
      required: true,
    },
    {
      id: 'environment',
      title: 'Environment Detection',
      description: 'Checking your system requirements and environment',
      component: EnvironmentStep,
      validation: validateEnvironment,
      required: true,
    },
    {
      id: 'configuration',
      title: 'Configuration',
      description: 'Configure your AURA settings and API keys',
      component: ConfigurationStep,
      validation: validateConfiguration,
      required: true,
    },
    {
      id: 'services',
      title: 'Service Setup',
      description: 'Initialize and start AURA services',
      component: ServicesStep,
      validation: validateServices,
      required: true,
    },
    {
      id: 'testing',
      title: 'System Testing',
      description: 'Verify that everything is working correctly',
      component: TestingStep,
      validation: validateSystemHealth,
      required: false,
    },
    {
      id: 'completion',
      title: 'Setup Complete',
      description: 'Your AURA assistant is ready to use!',
      component: CompletionStep,
      required: true,
    },
  ];

  const currentStepData = steps[currentStep];
  const StepComponent = currentStepData.component;

  const handleNext = async () => {
    setError(null);
    setLoading(true);

    try {
      // Run validation if available
      if (currentStepData.validation) {
        const isValid = await currentStepData.validation();
        setValidationResults(prev => ({
          ...prev,
          [currentStepData.id]: isValid
        }));

        if (!isValid && currentStepData.required) {
          setError('Please complete all required fields before continuing.');
          setLoading(false);
          return;
        }
      }

      if (currentStep < steps.length - 1) {
        setCurrentStep(currentStep + 1);
      } else {
        onComplete(setupData);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  const handlePrevious = () => {
    if (currentStep > 0) {
      setCurrentStep(currentStep - 1);
    }
  };

  const handleStepData = (stepId: string, data: any) => {
    setSetupData(prev => ({
      ...prev,
      [stepId]: data
    }));
  };

  const getStepStatus = (stepIndex: number) => {
    if (stepIndex < currentStep) return 'completed';
    if (stepIndex === currentStep) return 'current';
    return 'pending';
  };

  return (
    <div className="setup-wizard">
      <div className="setup-header">
        <h1>AURA Setup Wizard</h1>
        <div className="setup-progress">
          <div className="progress-bar">
            <div 
              className="progress-fill" 
              style={{ width: `${((currentStep + 1) / steps.length) * 100}%` }}
            />
          </div>
          <span className="progress-text">
            Step {currentStep + 1} of {steps.length}
          </span>
        </div>
      </div>

      <div className="setup-content">
        <div className="setup-sidebar">
          <div className="step-list">
            {steps.map((step, index) => (
              <div 
                key={step.id}
                className={`step-item ${getStepStatus(index)}`}
              >
                <div className="step-number">
                  {getStepStatus(index) === 'completed' ? '✓' : index + 1}
                </div>
                <div className="step-info">
                  <div className="step-title">{step.title}</div>
                  <div className="step-description">{step.description}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="setup-main">
          <div className="step-content">
            <h2>{currentStepData.title}</h2>
            <p className="step-description">{currentStepData.description}</p>

            {error && (
              <ErrorMessage
                message={error}
                severity="error"
                onDismiss={() => setError(null)}
              />
            )}

            {loading ? (
              <LoadingIndicator message="Processing..." />
            ) : (
              <StepComponent
                onNext={handleNext}
                onPrevious={handlePrevious}
                onComplete={(data) => handleStepData(currentStepData.id, data)}
                stepData={setupData[currentStepData.id] || {}}
                setStepData={(data) => handleStepData(currentStepData.id, data)}
              />
            )}
          </div>

          <div className="step-actions">
            <button
              className="btn btn-secondary"
              onClick={currentStep === 0 ? onCancel : handlePrevious}
              disabled={loading}
            >
              {currentStep === 0 ? 'Cancel' : 'Previous'}
            </button>

            <button
              className="btn btn-primary"
              onClick={handleNext}
              disabled={loading}
            >
              {currentStep === steps.length - 1 ? 'Complete Setup' : 'Next'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

// Step Components

const WelcomeStep: React.FC<StepProps> = ({ onComplete }) => {
  useEffect(() => {
    onComplete({
      timestamp: new Date().toISOString(),
      userAgent: navigator.userAgent,
    });
  }, [onComplete]);

  return (
    <div className="welcome-step">
      <div className="welcome-content">
        <h3>Welcome to AURA Setup</h3>
        <p>
          AURA (Advanced Unified Responsive Assistant) is a comprehensive, 
          privacy-first AI assistant that runs entirely on your local machine.
        </p>
        
        <div className="feature-highlights">
          <div className="feature">
            <span className="feature-icon">🔒</span>
            <div>
              <h4>Privacy First</h4>
              <p>All processing happens locally - your data never leaves your machine</p>
            </div>
          </div>
          
          <div className="feature">
            <span className="feature-icon">🧠</span>
            <div>
              <h4>AI Intelligence</h4>
              <p>Local LLM inference with function calling and tool use</p>
            </div>
          </div>
          
          <div className="feature">
            <span className="feature-icon">🗣️</span>
            <div>
              <h4>Voice Features</h4>
              <p>Real-time speech recognition, TTS, and voice cloning</p>
            </div>
          </div>
          
          <div className="feature">
            <span className="feature-icon">🔧</span>
            <div>
              <h4>Extensible</h4>
              <p>Plugin system and autonomous self-improvement</p>
            </div>
          </div>
        </div>

        <div className="setup-time">
          <p><strong>Estimated setup time:</strong> 10-15 minutes</p>
          <p><strong>What you'll need:</strong> API keys (optional), system admin access</p>
        </div>
      </div>
    </div>
  );
};

const EnvironmentStep: React.FC<StepProps> = ({ onComplete, stepData, setStepData }) => {
  const [checks, setChecks] = useState<Record<string, any>>({});
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    performEnvironmentChecks();
  }, []);

  const performEnvironmentChecks = async () => {
    setChecking(true);
    const results: Record<string, any> = {};

    // Check system requirements
    results.memory = {
      available: navigator.deviceMemory ? `${navigator.deviceMemory}GB` : 'Unknown',
      status: navigator.deviceMemory >= 8 ? 'pass' : 'warning',
      message: navigator.deviceMemory >= 8 ? 'Sufficient memory' : 'Low memory detected'
    };

    // Check browser capabilities
    results.webgl = {
      status: checkWebGLSupport() ? 'pass' : 'fail',
      message: checkWebGLSupport() ? 'WebGL supported' : 'WebGL not supported'
    };

    results.localStorage = {
      status: checkLocalStorageSupport() ? 'pass' : 'fail',
      message: checkLocalStorageSupport() ? 'Local storage available' : 'Local storage not available'
    };

    // Check network connectivity
    try {
      const response = await fetch('/api/v1/health/status', { method: 'HEAD' });
      results.connectivity = {
        status: response.ok ? 'pass' : 'warning',
        message: response.ok ? 'AURA services accessible' : 'AURA services not responding'
      };
    } catch {
      results.connectivity = {
        status: 'fail',
        message: 'Cannot connect to AURA services'
      };
    }

    // Check Docker
    try {
      const response = await fetch('/api/v1/system/docker-status');
      const data = await response.json();
      results.docker = {
        status: data.running ? 'pass' : 'fail',
        message: data.running ? 'Docker services running' : 'Docker services not running',
        details: data
      };
    } catch {
      results.docker = {
        status: 'warning',
        message: 'Docker status unknown'
      };
    }

    setChecks(results);
    setStepData({ ...stepData, environmentChecks: results });
    onComplete({ environmentChecks: results });
    setChecking(false);
  };

  const checkWebGLSupport = () => {
    try {
      const canvas = document.createElement('canvas');
      return !!(canvas.getContext('webgl') || canvas.getContext('experimental-webgl'));
    } catch {
      return false;
    }
  };

  const checkLocalStorageSupport = () => {
    try {
      const test = 'test';
      localStorage.setItem(test, test);
      localStorage.removeItem(test);
      return true;
    } catch {
      return false;
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'pass': return '✅';
      case 'warning': return '⚠️';
      case 'fail': return '❌';
      default: return '❓';
    }
  };

  if (checking) {
    return <LoadingIndicator message="Checking your system environment..." />;
  }

  const hasFailures = Object.values(checks).some((check: any) => check.status === 'fail');

  return (
    <div className="environment-step">
      <div className="environment-checks">
        {Object.entries(checks).map(([key, check]: [string, any]) => (
          <div key={key} className={`check-item ${check.status}`}>
            <span className="check-icon">{getStatusIcon(check.status)}</span>
            <div className="check-content">
              <h4>{key.charAt(0).toUpperCase() + key.slice(1)}</h4>
              <p>{check.message}</p>
              {check.details && (
                <details>
                  <summary>Details</summary>
                  <pre>{JSON.stringify(check.details, null, 2)}</pre>
                </details>
              )}
            </div>
          </div>
        ))}
      </div>

      {hasFailures && (
        <div className="environment-warnings">
          <h4>⚠️ Issues Detected</h4>
          <p>Some issues were detected with your environment. You can continue, but AURA may not function optimally.</p>
          <button className="btn btn-secondary" onClick={performEnvironmentChecks}>
            Recheck Environment
          </button>
        </div>
      )}
    </div>
  );
};

const ConfigurationStep: React.FC<StepProps> = ({ onComplete, stepData, setStepData }) => {
  const [config, setConfig] = useState({
    braveApiKey: stepData.braveApiKey || '',
    hfToken: stepData.hfToken || '',
    neo4jPassword: stepData.neo4jPassword || '',
    enableGpu: stepData.enableGpu !== false,
    enableVoice: stepData.enableVoice !== false,
    enableSearch: stepData.enableSearch !== false,
    ...stepData
  });

  const [validating, setValidating] = useState(false);
  const [validationResults, setValidationResults] = useState<Record<string, any>>({});

  const handleConfigChange = (key: string, value: any) => {
    const newConfig = { ...config, [key]: value };
    setConfig(newConfig);
    setStepData(newConfig);
    onComplete(newConfig);
  };

  const validateApiKey = async (service: string, key: string) => {
    if (!key) return { status: 'warning', message: 'Optional - some features may be limited' };

    try {
      const response = await fetch('/api/v1/config/validate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ service, key })
      });

      const result = await response.json();
      return result.valid 
        ? { status: 'pass', message: 'API key is valid' }
        : { status: 'fail', message: result.error || 'Invalid API key' };
    } catch {
      return { status: 'warning', message: 'Could not validate API key' };
    }
  };

  const validateAllKeys = async () => {
    setValidating(true);
    const results: Record<string, any> = {};

    if (config.braveApiKey) {
      results.braveApiKey = await validateApiKey('brave', config.braveApiKey);
    }

    if (config.hfToken) {
      results.hfToken = await validateApiKey('huggingface', config.hfToken);
    }

    setValidationResults(results);
    setValidating(false);
  };

  return (
    <div className="configuration-step">
      <div className="config-section">
        <h4>API Keys (Optional)</h4>
        <p>These API keys enable additional features but are not required for basic functionality.</p>

        <div className="config-field">
          <label htmlFor="braveApiKey">Brave Search API Key</label>
          <input
            id="braveApiKey"
            type="password"
            value={config.braveApiKey}
            onChange={(e) => handleConfigChange('braveApiKey', e.target.value)}
            placeholder="Enter your Brave Search API key"
          />
          <small>Enables web search functionality. Get your key at <a href="https://api.search.brave.com/" target="_blank" rel="noopener noreferrer">api.search.brave.com</a></small>
          {validationResults.braveApiKey && (
            <div className={`validation-result ${validationResults.braveApiKey.status}`}>
              {validationResults.braveApiKey.message}
            </div>
          )}
        </div>

        <div className="config-field">
          <label htmlFor="hfToken">Hugging Face Token</label>
          <input
            id="hfToken"
            type="password"
            value={config.hfToken}
            onChange={(e) => handleConfigChange('hfToken', e.target.value)}
            placeholder="Enter your Hugging Face token"
          />
          <small>Enables access to additional AI models. Get your token at <a href="https://huggingface.co/settings/tokens" target="_blank" rel="noopener noreferrer">huggingface.co</a></small>
          {validationResults.hfToken && (
            <div className={`validation-result ${validationResults.hfToken.status}`}>
              {validationResults.hfToken.message}
            </div>
          )}
        </div>

        <div className="config-field">
          <label htmlFor="neo4jPassword">Neo4j Database Password</label>
          <input
            id="neo4jPassword"
            type="password"
            value={config.neo4jPassword}
            onChange={(e) => handleConfigChange('neo4jPassword', e.target.value)}
            placeholder="Enter a secure password for Neo4j"
          />
          <small>Password for the knowledge graph database. Use a strong password.</small>
        </div>

        <button 
          className="btn btn-secondary"
          onClick={validateAllKeys}
          disabled={validating}
        >
          {validating ? 'Validating...' : 'Validate API Keys'}
        </button>
      </div>

      <div className="config-section">
        <h4>Feature Configuration</h4>
        
        <div className="config-checkbox">
          <input
            id="enableGpu"
            type="checkbox"
            checked={config.enableGpu}
            onChange={(e) => handleConfigChange('enableGpu', e.target.checked)}
          />
          <label htmlFor="enableGpu">Enable GPU Acceleration</label>
          <small>Use GPU for faster AI processing (requires NVIDIA GPU with CUDA)</small>
        </div>

        <div className="config-checkbox">
          <input
            id="enableVoice"
            type="checkbox"
            checked={config.enableVoice}
            onChange={(e) => handleConfigChange('enableVoice', e.target.checked)}
          />
          <label htmlFor="enableVoice">Enable Voice Features</label>
          <small>Speech recognition, text-to-speech, and voice cloning</small>
        </div>

        <div className="config-checkbox">
          <input
            id="enableSearch"
            type="checkbox"
            checked={config.enableSearch}
            onChange={(e) => handleConfigChange('enableSearch', e.target.checked)}
          />
          <label htmlFor="enableSearch">Enable Web Search</label>
          <small>Real-time web search integration (requires Brave API key)</small>
        </div>
      </div>
    </div>
  );
};

const ServicesStep: React.FC<StepProps> = ({ onComplete, stepData, setStepData }) => {
  const [services, setServices] = useState<Record<string, any>>({});
  const [initializing, setInitializing] = useState(false);
  const [logs, setLogs] = useState<string[]>([]);

  const addLog = (message: string) => {
    setLogs(prev => [...prev, `${new Date().toLocaleTimeString()}: ${message}`]);
  };

  const initializeServices = async () => {
    setInitializing(true);
    addLog('Starting AURA services initialization...');

    try {
      // Start Docker services
      addLog('Starting Docker containers...');
      const startResponse = await fetch('/api/v1/system/start-services', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(stepData)
      });

      if (!startResponse.ok) {
        throw new Error('Failed to start services');
      }

      addLog('Docker containers started successfully');

      // Wait for services to be ready
      addLog('Waiting for services to initialize...');
      await new Promise(resolve => setTimeout(resolve, 10000)); // Wait 10 seconds

      // Check service status
      const statusResponse = await fetch('/api/v1/health/status');
      const statusData = await statusResponse.json();

      setServices(statusData.services || {});
      addLog('Service initialization complete');

      onComplete({ services: statusData.services, logs });
    } catch (error) {
      addLog(`Error: ${error instanceof Error ? error.message : 'Unknown error'}`);
    } finally {
      setInitializing(false);
    }
  };

  const getServiceStatus = (service: any) => {
    if (!service) return 'unknown';
    return service.status || 'unknown';
  };

  const getServiceIcon = (status: string) => {
    switch (status) {
      case 'healthy': return '✅';
      case 'degraded': return '⚠️';
      case 'unhealthy': return '❌';
      default: return '⏳';
    }
  };

  return (
    <div className="services-step">
      <div className="services-status">
        <h4>Service Status</h4>
        {Object.keys(services).length === 0 ? (
          <p>Services not yet initialized</p>
        ) : (
          <div className="service-list">
            {Object.entries(services).map(([name, service]: [string, any]) => (
              <div key={name} className="service-item">
                <span className="service-icon">{getServiceIcon(getServiceStatus(service))}</span>
                <span className="service-name">{name}</span>
                <span className="service-status">{getServiceStatus(service)}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="services-actions">
        <button
          className="btn btn-primary"
          onClick={initializeServices}
          disabled={initializing}
        >
          {initializing ? 'Initializing Services...' : 'Initialize Services'}
        </button>
      </div>

      {logs.length > 0 && (
        <div className="services-logs">
          <h4>Initialization Log</h4>
          <div className="log-container">
            {logs.map((log, index) => (
              <div key={index} className="log-entry">{log}</div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

const TestingStep: React.FC<StepProps> = ({ onComplete }) => {
  const [testResults, setTestResults] = useState<Record<string, any>>({});
  const [testing, setTesting] = useState(false);

  const runSystemTests = async () => {
    setTesting(true);
    const results: Record<string, any> = {};

    try {
      // Run deployment validation
      const response = await fetch('/api/v1/system/validate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ comprehensive: true })
      });

      const data = await response.json();
      results.validation = data;

      // Test basic functionality
      const chatResponse = await fetch('/api/v1/chat/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: 'Hello AURA, this is a setup test' })
      });

      results.chat = {
        status: chatResponse.ok ? 'pass' : 'fail',
        message: chatResponse.ok ? 'Chat functionality working' : 'Chat test failed'
      };

      setTestResults(results);
      onComplete({ testResults: results });
    } catch (error) {
      results.error = error instanceof Error ? error.message : 'Unknown error';
      setTestResults(results);
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="testing-step">
      <div className="testing-content">
        <p>Run comprehensive system tests to verify everything is working correctly.</p>
        
        <button
          className="btn btn-primary"
          onClick={runSystemTests}
          disabled={testing}
        >
          {testing ? 'Running Tests...' : 'Run System Tests'}
        </button>

        {Object.keys(testResults).length > 0 && (
          <div className="test-results">
            <h4>Test Results</h4>
            <pre>{JSON.stringify(testResults, null, 2)}</pre>
          </div>
        )}
      </div>
    </div>
  );
};

const CompletionStep: React.FC<StepProps> = ({ stepData }) => {
  return (
    <div className="completion-step">
      <div className="completion-content">
        <div className="success-icon">🎉</div>
        <h3>Setup Complete!</h3>
        <p>Your AURA assistant is now ready to use.</p>

        <div className="next-steps">
          <h4>What's Next?</h4>
          <ul>
            <li>Try asking AURA a question in the chat interface</li>
            <li>Explore the knowledge graph visualization</li>
            <li>Check out the service status dashboard</li>
            <li>Review the documentation for advanced features</li>
          </ul>
        </div>

        <div className="quick-links">
          <a href="/docs" className="btn btn-secondary" target="_blank" rel="noopener noreferrer">
            View Documentation
          </a>
          <a href="/api" className="btn btn-secondary" target="_blank" rel="noopener noreferrer">
            API Reference
          </a>
        </div>
      </div>
    </div>
  );
};

// Validation functions
async function validateEnvironment(): Promise<boolean> {
  // Basic environment validation
  return true; // Environment checks are informational
}

async function validateConfiguration(): Promise<boolean> {
  // Configuration validation
  return true; // Configuration is optional
}

async function validateServices(): Promise<boolean> {
  try {
    const response = await fetch('/api/v1/health/status');
    const data = await response.json();
    
    // Check if at least core services are running
    const coreServices = ['llm_service', 'memory_service', 'knowledge_service'];
    const runningServices = Object.keys(data.services || {});
    
    return coreServices.some(service => runningServices.includes(service));
  } catch {
    return false;
  }
}

async function validateSystemHealth(): Promise<boolean> {
  try {
    const response = await fetch('/api/v1/system/validate');
    const data = await response.json();
    
    return data.summary?.failed === 0;
  } catch {
    return false;
  }
}

export default SetupWizard;