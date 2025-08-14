/**
 * Dependency Management Dashboard
 * 
 * Main dashboard for dependency management features including visualization,
 * configuration, predictions, simulations, and adaptive learning.
 */

import React, { useState, useEffect, useCallback } from 'react';
import styles from './DependencyManagementDashboard.module.css';
import DependencyGraphVisualization from './DependencyGraphVisualization';
import DependencyConfigurationPanel from './DependencyConfigurationPanel';
import PredictionPanel from './PredictionPanel';
import SimulationPanel from './SimulationPanel';
import SuggestionPanel from './SuggestionPanel';
import LoadingSpinner from '../common/LoadingSpinner';
import ErrorMessage from '../common/ErrorMessage';
import { useDependencyData } from '../../hooks/useDependencyData';
import { DEPENDENCY_TABS, TabId, DEFAULT_HEALTH_MONITORING_URL } from '../../constants/dependencyManagement';

// Import existing types from the visualization component
interface GraphNode {
  id: string;
  label: string;
  type: string;
  status: string;
  criticality: number;
  color: string;
  isCritical: boolean;
  x?: number;
  y?: number;
}

interface GraphLink {
  source: string;
  target: string;
  type: string;
  strength: number;
  isCritical: boolean;
  color: string;
}

interface DependencyManagementDashboardProps {
  healthMonitoringServiceUrl?: string;
}

const DependencyManagementDashboard: React.FC<DependencyManagementDashboardProps> = ({
  healthMonitoringServiceUrl = DEFAULT_HEALTH_MONITORING_URL
}) => {
  const [activeTab, setActiveTab] = useState<TabId>('visualization');
  
  // Use custom hook for data management
  const { graphData, loading, error, refetch } = useDependencyData(healthMonitoringServiceUrl);

  // Fetch data on component mount
  useEffect(() => {
    refetch();
  }, [refetch]);

  // Memoized event handlers
  const handleNodeClick = useCallback((node: GraphNode) => {
    console.log('Node clicked:', node);
    // TODO: Implement detailed view or switch to configuration tab
    // Could dispatch an action or call a callback prop
  }, []);

  const handleLinkClick = useCallback((link: GraphLink) => {
    console.log('Link clicked:', link);
    // TODO: Implement dependency configuration
    // Could open a modal or navigate to configuration
  }, []);

  return (
    <div className={styles.dashboard}>
      <div className={styles.header}>
        <h2 className={styles.title}>
          Dependency Management
        </h2>
        <p className={styles.subtitle}>
          Visualize, configure, and analyze service dependencies
        </p>
      </div>

      {/* Tab Navigation */}
      <div className={styles.tabNavigation} role="tablist" aria-label="Dependency management sections">
        {DEPENDENCY_TABS.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`${styles.tabButton} ${activeTab === tab.id ? styles.active : ''}`}
            role="tab"
            aria-selected={activeTab === tab.id}
            aria-controls={`tabpanel-${tab.id}`}
            id={`tab-${tab.id}`}
          >
            <span className={styles.tabIcon} aria-hidden="true">{tab.icon}</span>
            {tab.label}
          </button>
        ))}
      </div>

      {/* Refresh Button */}
      <div className={styles.refreshContainer}>
        <button
          onClick={refetch}
          disabled={loading}
          className={styles.refreshButton}
        >
          {loading ? '🔄 Loading...' : '🔄 Refresh'}
        </button>
      </div>

      {/* Error Display */}
      {error && (
        <ErrorMessage error={error} onRetry={refetch} />
      )}

      {/* Tab Content */}
      <div className={styles.tabContent}>
        {activeTab === 'visualization' && (
          <div 
            className={styles.visualizationTab}
            role="tabpanel"
            id="tabpanel-visualization"
            aria-labelledby="tab-visualization"
          >
            <div className={styles.sectionHeader}>
              <h3 className={styles.sectionTitle}>Service Dependency Graph</h3>
              <p className={styles.sectionDescription}>
                Interactive visualization of service dependencies. Click and drag nodes to rearrange, 
                hover for details, and click for more information.
              </p>
            </div>
            
            {loading ? (
              <LoadingSpinner message="Loading dependency graph..." />
            ) : graphData ? (
              <DependencyGraphVisualization
                data={graphData}
                width={1000}
                height={600}
                onNodeClick={handleNodeClick}
                onLinkClick={handleLinkClick}
                highlightCriticalPaths={true}
              />
            ) : (
              <div className={styles.emptyContainer}>
                <div className={styles.emptyContent}>
                  <div className={styles.emptyIcon}>📊</div>
                  <div>No dependency data available</div>
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'configuration' && (
          <DependencyConfigurationPanel 
            healthMonitoringServiceUrl={healthMonitoringServiceUrl}
            onConfigurationChange={refetch}
          />
        )}

        {activeTab === 'predictions' && (
          <PredictionPanel 
            healthMonitoringServiceUrl={healthMonitoringServiceUrl}
          />
        )}

        {activeTab === 'simulations' && (
          <SimulationPanel 
            healthMonitoringServiceUrl={healthMonitoringServiceUrl}
          />
        )}

        {activeTab === 'suggestions' && (
          <SuggestionPanel 
            healthMonitoringServiceUrl={healthMonitoringServiceUrl}
            onSuggestionApplied={refetch}
          />
        )}
      </div>
    </div>
  );
};

export default DependencyManagementDashboard;