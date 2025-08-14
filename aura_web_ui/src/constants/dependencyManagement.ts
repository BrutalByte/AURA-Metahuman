export const DEPENDENCY_TABS = [
  { id: 'visualization' as const, label: 'Dependency Graph', icon: '🔗' },
  { id: 'configuration' as const, label: 'Configuration', icon: '⚙️' },
  { id: 'predictions' as const, label: 'Predictions', icon: '🔮' },
  { id: 'simulations' as const, label: 'Simulations', icon: '🧪' },
  { id: 'suggestions' as const, label: 'Suggestions', icon: '💡' }
] as const;

export type TabId = typeof DEPENDENCY_TABS[number]['id'];

export const DEFAULT_HEALTH_MONITORING_URL = 'http://localhost:8097';

export const API_ENDPOINTS = {
  GRAPH_D3: '/api/v1/dependencies/graph/d3',
  GRAPH_MERMAID: '/api/v1/dependencies/graph/mermaid',
  PREDICTIONS: '/api/v1/dependencies/predictions',
  SIMULATIONS: '/api/v1/dependencies/simulate',
  SUGGESTIONS: '/api/v1/dependencies/suggestions'
} as const;