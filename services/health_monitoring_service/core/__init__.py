"""
Core health monitoring components.

This package contains the core components for AURA's health monitoring system:
- HealthMonitorService: Central health monitoring coordinator
- RecoveryEngine: Intelligent service recovery and failover
- DistributedCoordinator: Multi-instance collaboration
- MetricsCollector: Health data aggregation and analysis
- ConfigurationManager: Dynamic configuration management
- DependencyManager: Service dependency tracking and analysis
- EnhancedDependencyManager: Advanced dependency visualization and prediction
- DependencyVisualizer: Visualization tools for dependency relationships
- DependencyConfigManager: Dynamic configuration for dependency relationships
- PredictiveAnalysisEngine: Predictive failure analysis and early warning detection
- SimulationEngine: Failure scenario simulation and impact analysis
- AdaptiveLearningModule: Automatic dependency relationship learning
"""

__version__ = "1.1.0"
__author__ = "AURA Development Team"

# Import enhanced dependency models for easier access
from .enhanced_dependency_models import (
    EnhancedDependencyRelation,
    GraphNode,
    GraphEdge,
    DependencyGraph,
    FailurePrediction,
    SimulationResult,
    DependencySuggestion
)

# Import metrics collection models
from .metrics_models import (
    MetricEntry,
    MetricSummary,
    TrendAnalysis,
    MetricType,
    TrendDirection,
    validate_metric_entry,
    validate_metric_summary,
    validate_trend_analysis,
    sanitize_metric_value,
    sanitize_tags
)

# Import enhanced dependency manager and related components
from .enhanced_dependency_manager import EnhancedDependencyManager
from .dependency_visualizer import DependencyVisualizer
from .dependency_config_manager import DependencyConfigManager, ConfigValidationError
from .predictive_analysis_engine import PredictiveAnalysisEngine
from .simulation_engine import SimulationEngine
from .adaptive_learning_module import AdaptiveLearningModule