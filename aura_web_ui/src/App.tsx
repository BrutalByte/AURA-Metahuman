import React, { useState, useEffect } from 'react';
import ErrorBoundary from './components/ErrorBoundary';
import ServiceStatus from './components/ServiceStatus';
import ServiceManager from './components/ServiceManager';
import ContainerManager from './components/ContainerManager';
import DockerDashboard from './components/docker/DockerDashboard';
import DockerStatusIntegration from './components/docker/DockerStatusIntegration';
import { useErrorHandler } from './hooks/useErrorHandler';
import { useServiceHealth } from './hooks/useServiceHealth';
import ErrorMessage from './components/ErrorMessage';
import LoadingIndicator from './components/LoadingIndicator';
import './styles/design-system.css';
import './styles/components.css';
import './styles/ServiceManager.css';

const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'overview' | 'management' | 'docker' | 'containers'>('overview');
  const [theme, setTheme] = useState<'light' | 'dark'>('dark');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const { errors, removeError, clearErrors } = useErrorHandler();
  const { health, loading: healthLoading, error: healthError } = useServiceHealth();

  // Initialize theme
  useEffect(() => {
    const savedTheme = localStorage.getItem('aura-theme') as 'light' | 'dark' || 'dark';
    setTheme(savedTheme);
    document.documentElement.setAttribute('data-theme', savedTheme);
  }, []);

  const toggleTheme = () => {
    const newTheme = theme === 'dark' ? 'light' : 'dark';
    setTheme(newTheme);
    localStorage.setItem('aura-theme', newTheme);
    document.documentElement.setAttribute('data-theme', newTheme);
  };

  return (
    <ErrorBoundary>
      <div className="app min-h-screen bg-primary transition">
        {/* Modern Header */}
        <header className="app-header bg-elevated border-b border-primary px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <button
                onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
                className="btn btn-ghost btn-sm lg:hidden"
                aria-label="Toggle sidebar"
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
                </svg>
              </button>
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 bg-primary-600 rounded-lg flex items-center justify-center">
                  <span className="text-white font-bold text-sm">A</span>
                </div>
                <div>
                  <h1 className="text-xl font-bold text-primary">AURA</h1>
                  <p className="text-xs text-secondary">Advanced Unified Responsive Assistant</p>
                </div>
              </div>
            </div>
            
            <div className="flex items-center gap-4">
              {/* System Status */}
              {health && (
                <div className="flex items-center gap-2">
                  <div className={`w-2 h-2 rounded-full ${
                    health.status === 'healthy' ? 'bg-success-500' : 
                    health.status === 'degraded' ? 'bg-warning-500' : 'bg-error-500'
                  }`}></div>
                  <span className="text-sm text-secondary">
                    {health.status.charAt(0).toUpperCase() + health.status.slice(1)}
                  </span>
                </div>
              )}
              
              {/* Theme Toggle */}
              <button
                onClick={toggleTheme}
                className="btn btn-ghost btn-sm"
                aria-label="Toggle theme"
              >
                {theme === 'dark' ? (
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z" />
                  </svg>
                ) : (
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z" />
                  </svg>
                )}
              </button>
            </div>
          </div>
        </header>

        <div className="flex flex-1 overflow-hidden">
          {/* Modern Sidebar */}
          <aside className={`bg-elevated border-r border-primary transition-all duration-300 ${
            sidebarCollapsed ? 'w-16' : 'w-64'
          } lg:w-64 flex flex-col`}>
            <nav className="flex-1 p-4">
              <div className="space-y-2">
                {[
                  { id: 'overview', label: 'Overview', icon: '📊' },
                  { id: 'management', label: 'Services', icon: '⚙️' },
                  { id: 'docker', label: 'Docker', icon: '🐳' },
                  { id: 'containers', label: 'Containers', icon: '📦' }
                ].map((tab) => (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id as any)}
                    className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-left transition ${
                      activeTab === tab.id
                        ? 'bg-primary-600 text-white'
                        : 'text-secondary hover:bg-secondary hover:text-primary'
                    }`}
                  >
                    <span className="text-lg">{tab.icon}</span>
                    {!sidebarCollapsed && <span className="font-medium">{tab.label}</span>}
                  </button>
                ))}
              </div>
            </nav>
            
            {/* Sidebar Footer */}
            <div className="p-4 border-t border-primary">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 bg-primary-600 rounded-full flex items-center justify-center">
                  <span className="text-white text-xs font-bold">AI</span>
                </div>
                {!sidebarCollapsed && (
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-primary truncate">AURA System</p>
                    <p className="text-xs text-secondary truncate">v1.0.0</p>
                  </div>
                )}
              </div>
            </div>
          </aside>

          <main className="flex-1 flex flex-col overflow-hidden">
            {/* Error Messages */}
            {errors.length > 0 && (
              <div className="p-4 space-y-3">
                {errors.map((error, index) => (
                  <ErrorMessage
                    key={index}
                    title={`${error.severity.charAt(0).toUpperCase() + error.severity.slice(1)}`}
                    message={error.message}
                    details={error.details}
                    severity={error.severity}
                    actionable={error.actionable}
                    onDismiss={() => removeError(index)}
                  />
                ))}
                {errors.length > 1 && (
                  <div className="flex justify-end">
                    <button className="btn btn-secondary btn-sm" onClick={clearErrors}>
                      Clear All Errors
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* Main Content Area */}
            <div className="flex-1 overflow-auto p-6">
              {activeTab === 'overview' && (
                <div className="space-y-6">
                  <div className="flex items-center justify-between">
                    <h2 className="text-2xl font-bold text-primary">System Overview</h2>
                    <div className="flex items-center gap-2 text-sm text-secondary">
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                      </svg>
                      Last updated: {new Date().toLocaleTimeString()}
                    </div>
                  </div>
                  <ServiceStatus refreshInterval={30000} showDetails={true} />
                </div>
              )}
              
              {activeTab === 'management' && (
                <div className="space-y-6">
                  <div className="flex items-center justify-between">
                    <h2 className="text-2xl font-bold text-primary">Service Management</h2>
                    <button className="btn btn-primary btn-sm">
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                      </svg>
                      Refresh All
                    </button>
                  </div>
                  <ServiceManager refreshInterval={10000} />
                </div>
              )}
              
              {activeTab === 'docker' && (
                <div className="space-y-6">
                  <div className="flex items-center justify-between">
                    <h2 className="text-2xl font-bold text-primary">Docker Dashboard</h2>
                    <div className="flex items-center gap-2">
                      <span className="badge badge-primary">Docker Integration</span>
                    </div>
                  </div>
                  <DockerDashboard refreshInterval={10000} />
                </div>
              )}
              
              {activeTab === 'containers' && (
                <div className="space-y-6">
                  <div className="flex items-center justify-between">
                    <h2 className="text-2xl font-bold text-primary">Container Management</h2>
                    <div className="flex items-center gap-2">
                      <span className="badge badge-success">Live Monitoring</span>
                    </div>
                  </div>
                  <ContainerManager />
                </div>
              )}
            </div>
          </main>
        </div>

        
        {/* Floating Docker Status (when not on docker tabs) */}
        {!['docker', 'containers'].includes(activeTab) && (
          <div className="fixed bottom-4 right-4 z-50">
            <DockerStatusIntegration 
              refreshInterval={30000} 
              showAlerts={false} 
              compact={true} 
            />
          </div>
        )}

        {/* Modern Footer */}
        <footer className="bg-elevated border-t border-primary px-6 py-4">
          <div className="flex items-center justify-between text-sm">
            <div className="flex items-center gap-4">
              <span className="text-secondary">&copy; 2025 AURA Project</span>
              <div className="flex items-center gap-2">
                <div className="w-2 h-2 bg-success-500 rounded-full animate-pulse"></div>
                <span className="text-tertiary">System Online</span>
              </div>
            </div>
            <div className="flex items-center gap-4">
              <a href="/docs" className="text-secondary hover:text-primary transition" target="_blank" rel="noopener noreferrer">
                Documentation
              </a>
              <a href="/api" className="text-secondary hover:text-primary transition" target="_blank" rel="noopener noreferrer">
                API
              </a>
              <a href="https://github.com/aura-project" className="text-secondary hover:text-primary transition" target="_blank" rel="noopener noreferrer">
                GitHub
              </a>
            </div>
          </div>
        </footer>
      </div>
    </ErrorBoundary>
  );
};

export default App;