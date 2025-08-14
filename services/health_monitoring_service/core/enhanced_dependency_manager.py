"""
Enhanced Dependency Manager - Advanced dependency management with visualization,
prediction, and simulation capabilities.

Extends the base DependencyManager with advanced features for dependency visualization,
dynamic configuration, predictive failure analysis, failure simulation, and adaptive learning.
"""

import asyncio
import logging
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Set, Optional, Tuple, Any, Union
import json
import os

from .dependency_manager import (
    DependencyManager, 
    DependencyRelation, 
    DependencyTypeEnum,
    ImpactLevelEnum,
    ImpactAnalysis,
    RecoveryPlan
)
from .enhanced_dependency_models import (
    EnhancedDependencyRelation,
    GraphNode,
    GraphEdge,
    DependencyGraph,
    FailurePrediction,
    SimulationResult,
    DependencySuggestion
)
from .interfaces import ServiceStatusEnum, FailureContext, FailureTypeEnum
from .service_registry import ServiceRegistry

logger = logging.getLogger(__name__)


class EnhancedDependencyManager(DependencyManager):
    """Enhanced dependency manager with advanced features."""
    
    def __init__(self, service_registry: ServiceRegistry):
        """Initialize the enhanced dependency manager."""
        super().__init__(service_registry)
        self.logger = logging.getLogger(__name__)
        
        # Replace basic dependency relations with enhanced ones
        self._enhanced_dependency_relations: Dict[Tuple[str, str], EnhancedDependencyRelation] = {}
        
        # Additional data structures for enhanced features
        self._dependency_suggestions: Dict[str, DependencySuggestion] = {}
        self._failure_predictions: Dict[str, FailurePrediction] = {}
        self._simulation_results: Dict[str, SimulationResult] = {}
        
        # Configuration
        self.config_path = os.path.join("config", "dependency_manager.json")
        self.prediction_confidence_threshold = 0.7
        self.suggestion_confidence_threshold = 0.8
        self.max_simulation_scenarios = 10
    
    async def initialize(self) -> None:
        """Initialize the enhanced dependency manager."""
        self.logger.info("Initializing Enhanced Dependency Manager...")
        
        # First initialize the base dependency manager
        await super().initialize()
        
        # Convert existing dependency relations to enhanced ones
        await self._convert_to_enhanced_relations()
        
        # Load any saved configurations
        await self._load_saved_configurations()
        
        self.logger.info("Enhanced Dependency Manager initialized")
    
    async def _convert_to_enhanced_relations(self) -> None:
        """Convert existing dependency relations to enhanced ones."""
        for key, relation in self._dependency_relations.items():
            enhanced_relation = EnhancedDependencyRelation.from_dependency_relation(relation)
            self._enhanced_dependency_relations[key] = enhanced_relation
    
    async def _load_saved_configurations(self) -> None:
        """Load saved configurations from storage."""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r') as f:
                    config_data = json.load(f)
                
                # Load dependency relations
                if "dependency_relations" in config_data:
                    for relation_data in config_data["dependency_relations"]:
                        key = (relation_data["dependent"], relation_data["dependency"])
                        if key in self._enhanced_dependency_relations:
                            relation = self._enhanced_dependency_relations[key]
                            
                            # Update fields that can be configured
                            relation.dependency_type = DependencyTypeEnum(relation_data["dependency_type"])
                            relation.criticality = relation_data["criticality"]
                            relation.fallback_strategy = relation_data["fallback_strategy"]
                            relation.timeout_seconds = relation_data["timeout_seconds"]
                
                # Load configuration parameters
                if "config" in config_data:
                    config = config_data["config"]
                    self.prediction_confidence_threshold = config.get(
                        "prediction_confidence_threshold", self.prediction_confidence_threshold
                    )
                    self.suggestion_confidence_threshold = config.get(
                        "suggestion_confidence_threshold", self.suggestion_confidence_threshold
                    )
                    self.max_simulation_scenarios = config.get(
                        "max_simulation_scenarios", self.max_simulation_scenarios
                    )
                
                self.logger.info(f"Loaded dependency configurations from {self.config_path}")
        except Exception as e:
            self.logger.error(f"Error loading dependency configurations: {e}", exc_info=True)
    
    async def _save_configurations(self) -> None:
        """Save configurations to storage."""
        try:
            # Create config directory if it doesn't exist
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            
            config_data = {
                "dependency_relations": [
                    relation.to_dict() for relation in self._enhanced_dependency_relations.values()
                ],
                "config": {
                    "prediction_confidence_threshold": self.prediction_confidence_threshold,
                    "suggestion_confidence_threshold": self.suggestion_confidence_threshold,
                    "max_simulation_scenarios": self.max_simulation_scenarios
                }
            }
            
            with open(self.config_path, 'w') as f:
                json.dump(config_data, f, indent=2)
            
            self.logger.info(f"Saved dependency configurations to {self.config_path}")
        except Exception as e:
            self.logger.error(f"Error saving dependency configurations: {e}", exc_info=True)
    
    async def get_dependency_relation(self, dependent: str, dependency: str) -> Optional[EnhancedDependencyRelation]:
        """Get a specific dependency relation."""
        key = (dependent, dependency)
        return self._enhanced_dependency_relations.get(key)
    
    async def update_dependency_relation(self, dependent: str, dependency: str, 
                                      relation_type: DependencyTypeEnum, 
                                      criticality: float,
                                      fallback_strategy: Optional[str] = None,
                                      timeout_seconds: Optional[float] = None) -> bool:
        """Update a dependency relationship configuration."""
        key = (dependent, dependency)
        
        # Check if the relation exists
        if key not in self._enhanced_dependency_relations:
            self.logger.warning(f"Attempted to update non-existent dependency relation: {dependent} -> {dependency}")
            return False
        
        # Update the relation
        relation = self._enhanced_dependency_relations[key]
        relation.dependency_type = relation_type
        relation.criticality = criticality
        relation.last_updated = datetime.now()
        
        if fallback_strategy is not None:
            relation.fallback_strategy = fallback_strategy
        
        if timeout_seconds is not None:
            relation.timeout_seconds = timeout_seconds
        
        # Also update the base relation for backward compatibility
        self._dependency_relations[key] = DependencyRelation(
            dependent=dependent,
            dependency=dependency,
            dependency_type=relation_type,
            criticality=criticality,
            fallback_strategy=relation.fallback_strategy,
            timeout_seconds=relation.timeout_seconds
        )
        
        # Recalculate service criticality
        await self._calculate_service_criticality()
        
        # Save the updated configuration
        await self._save_configurations()
        
        self.logger.info(f"Updated dependency relation: {dependent} -> {dependency}")
        return True
    
    async def add_dependency_relation(self, dependent: str, dependency: str,
                                   relation_type: DependencyTypeEnum,
                                   criticality: float,
                                   fallback_strategy: Optional[str] = None,
                                   timeout_seconds: Optional[float] = None) -> bool:
        """Add a new dependency relationship."""
        key = (dependent, dependency)
        
        # Check if the relation already exists
        if key in self._enhanced_dependency_relations:
            self.logger.warning(f"Dependency relation already exists: {dependent} -> {dependency}")
            return False
        
        # Check if the services exist
        services = await self.service_registry.get_all_services()
        if dependent not in services or dependency not in services:
            self.logger.warning(f"Cannot add dependency with unknown services: {dependent} -> {dependency}")
            return False
        
        # Create the new relation
        relation = EnhancedDependencyRelation(
            dependent=dependent,
            dependency=dependency,
            dependency_type=relation_type,
            criticality=criticality,
            fallback_strategy=fallback_strategy,
            timeout_seconds=timeout_seconds or self.dependency_timeout
        )
        
        # Add to both dictionaries
        self._enhanced_dependency_relations[key] = relation
        self._dependency_relations[key] = DependencyRelation(
            dependent=dependent,
            dependency=dependency,
            dependency_type=relation_type,
            criticality=criticality,
            fallback_strategy=fallback_strategy,
            timeout_seconds=timeout_seconds or self.dependency_timeout
        )
        
        # Update the service registry's dependency graph
        service_config = services[dependent].config
        if dependency not in service_config.dependencies:
            service_config.dependencies.append(dependency)
        
        # Recalculate service criticality
        await self._calculate_service_criticality()
        
        # Save the updated configuration
        await self._save_configurations()
        
        self.logger.info(f"Added dependency relation: {dependent} -> {dependency}")
        return True
    
    async def remove_dependency_relation(self, dependent: str, dependency: str) -> bool:
        """Remove a dependency relationship."""
        key = (dependent, dependency)
        
        # Check if the relation exists
        if key not in self._enhanced_dependency_relations:
            self.logger.warning(f"Attempted to remove non-existent dependency relation: {dependent} -> {dependency}")
            return False
        
        # Remove from both dictionaries
        del self._enhanced_dependency_relations[key]
        if key in self._dependency_relations:
            del self._dependency_relations[key]
        
        # Update the service registry's dependency graph
        services = await self.service_registry.get_all_services()
        if dependent in services:
            service_config = services[dependent].config
            if dependency in service_config.dependencies:
                service_config.dependencies.remove(dependency)
        
        # Recalculate service criticality
        await self._calculate_service_criticality()
        
        # Save the updated configuration
        await self._save_configurations()
        
        self.logger.info(f"Removed dependency relation: {dependent} -> {dependency}")
        return True
    
    async def get_dependency_graph(self) -> DependencyGraph:
        """Get the complete dependency graph data for visualization."""
        services = await self.service_registry.get_all_services()
        
        # Create nodes
        nodes = []
        for service_name, service_info in services.items():
            node = GraphNode(
                id=service_name,
                label=service_name,
                type=service_info.config.metadata.get("type", "service"),
                criticality=self._service_criticality.get(service_name, 0.5),
                status=service_info.status,
                metadata={
                    "critical": service_info.config.critical,
                    "last_check": service_info.last_check.isoformat() if service_info.last_check else None,
                    "consecutive_failures": service_info.consecutive_failures,
                    "recovery_in_progress": service_info.recovery_in_progress
                }
            )
            nodes.append(node)
        
        # Create edges
        edges = []
        for (dependent, dependency), relation in self._enhanced_dependency_relations.items():
            edge = GraphEdge(
                source=dependent,
                target=dependency,
                dependency_type=relation.dependency_type,
                criticality=relation.criticality,
                metadata={
                    "fallback_strategy": relation.fallback_strategy,
                    "timeout_seconds": relation.timeout_seconds,
                    "observed_frequency": relation.observed_frequency,
                    "confidence_level": relation.confidence_level,
                    "failure_count": relation.failure_count,
                    "avg_response_time": relation.avg_response_time
                }
            )
            edges.append(edge)
        
        # Create the graph
        graph = DependencyGraph(
            nodes=nodes,
            edges=edges,
            metadata={
                "timestamp": datetime.now().isoformat(),
                "total_services": len(nodes),
                "total_dependencies": len(edges),
                "critical_services": sum(1 for node in nodes if node.metadata.get("critical", False))
            }
        )
        
        return graph
    
    async def record_dependency_interaction(self, dependent: str, dependency: str, 
                                         response_time: Optional[float] = None,
                                         failure: bool = False) -> None:
        """Record an interaction between dependent and dependency services."""
        key = (dependent, dependency)
        if key in self._enhanced_dependency_relations:
            relation = self._enhanced_dependency_relations[key]
            relation.update_metrics(response_time, failure)
    
    async def predict_failure_impacts(self, services: List[str]) -> Dict[str, FailurePrediction]:
        """Predict potential failure impacts based on current system state."""
        predictions = {}
        
        for service_name in services:
            # Create a failure context for prediction
            failure_context = FailureContext(
                service_name=service_name,
                failure_type=self._predict_failure_type(service_name),
                failure_count=1,
                last_success=datetime.now() - timedelta(minutes=5),
                error_details="Predicted failure"
            )
            
            # Analyze impact
            impact = await self.analyze_failure_impact(service_name, failure_context)
            
            # Calculate probability based on service metrics
            probability = await self._calculate_failure_probability(service_name)
            
            # Only include predictions with sufficient confidence
            if probability > self.prediction_confidence_threshold:
                prediction = FailurePrediction(
                    service_name=service_name,
                    probability=probability,
                    confidence=0.8,  # Default confidence level
                    time_frame="next_hour",
                    potential_impact=impact.impact_level,
                    affected_services=impact.directly_affected + impact.indirectly_affected,
                    evidence={
                        "cascade_risk": impact.cascade_risk,
                        "recovery_priority": impact.recovery_priority,
                        "estimated_recovery_time": impact.estimated_recovery_time
                    },
                    recommended_actions=[
                        f"Monitor {service_name} closely",
                        "Prepare failover systems",
                        f"Check {service_name} resource usage"
                    ]
                )
                
                predictions[service_name] = prediction
                self._failure_predictions[service_name] = prediction
        
        return predictions
    
    async def _predict_failure_type(self, service_name: str) -> FailureTypeEnum:
        """Predict the most likely failure type for a service."""
        # This is a placeholder implementation
        # In a real system, this would use historical data and service metrics
        return FailureTypeEnum.INFRASTRUCTURE
    
    async def _calculate_failure_probability(self, service_name: str) -> float:
        """Calculate the probability of service failure."""
        # This is a placeholder implementation
        # In a real system, this would use historical data and service metrics
        services = await self.service_registry.get_all_services()
        if service_name not in services:
            return 0.0
        
        service_info = services[service_name]
        
        # Base probability on consecutive failures
        base_probability = min(service_info.consecutive_failures * 0.2, 0.6)
        
        # Adjust based on service criticality
        criticality_factor = self._service_criticality.get(service_name, 0.5) * 0.2
        
        # Combine factors
        probability = base_probability + criticality_factor
        
        return min(probability, 1.0)
    
    async def simulate_failure(self, failed_services: List[str], 
                            scenario_name: Optional[str] = None) -> SimulationResult:
        """Simulate the impact of specified service failures."""
        if not scenario_name:
            scenario_name = f"Simulation_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Create a virtual model of the dependency graph
        services = await self.service_registry.get_all_services()
        
        # Track affected services and their impact levels
        affected_services = {}
        cascade_path = []
        current_level = failed_services.copy()
        
        while current_level:
            cascade_path.append(current_level.copy())
            next_level = []
            
            for service in current_level:
                # Get services that depend on the failed service
                dependents = await self.service_registry.get_dependents(service)
                
                for dependent in dependents:
                    if dependent not in affected_services and dependent not in failed_services:
                        # Determine impact level based on dependency type
                        relation_key = (dependent, service)
                        if relation_key in self._enhanced_dependency_relations:
                            relation = self._enhanced_dependency_relations[relation_key]
                            
                            if relation.dependency_type == DependencyTypeEnum.HARD:
                                affected_services[dependent] = ImpactLevelEnum.CRITICAL
                                next_level.append(dependent)
                            elif relation.dependency_type == DependencyTypeEnum.SOFT:
                                affected_services[dependent] = ImpactLevelEnum.DEGRADED
                            elif relation.dependency_type == DependencyTypeEnum.OPTIONAL:
                                affected_services[dependent] = ImpactLevelEnum.MINIMAL
            
            current_level = next_level
        
        # Create a recovery plan
        recovery_plan = await self.create_recovery_plan(failed_services)
        
        # Calculate metrics
        metrics = {
            "total_affected_services": len(affected_services),
            "critical_impact_count": sum(1 for level in affected_services.values() 
                                      if level == ImpactLevelEnum.CRITICAL),
            "degraded_impact_count": sum(1 for level in affected_services.values() 
                                      if level == ImpactLevelEnum.DEGRADED),
            "minimal_impact_count": sum(1 for level in affected_services.values() 
                                     if level == ImpactLevelEnum.MINIMAL),
            "cascade_depth": len(cascade_path),
            "estimated_recovery_time": recovery_plan.estimated_total_time
        }
        
        # Create the simulation result
        result = SimulationResult(
            scenario_name=scenario_name,
            failed_services=failed_services,
            affected_services=affected_services,
            cascade_path=cascade_path,
            recovery_plan={
                "services": recovery_plan.services,
                "parallel_groups": recovery_plan.parallel_groups,
                "estimated_total_time": recovery_plan.estimated_total_time,
                "critical_path": recovery_plan.critical_path
            },
            metrics=metrics
        )
        
        # Store the result
        self._simulation_results[scenario_name] = result
        
        # Limit the number of stored simulation results
        if len(self._simulation_results) > self.max_simulation_scenarios:
            oldest_key = min(self._simulation_results.keys(), 
                           key=lambda k: self._simulation_results[k].simulation_time)
            del self._simulation_results[oldest_key]
        
        return result
    
    async def get_simulation_results(self) -> Dict[str, SimulationResult]:
        """Get all stored simulation results."""
        return self._simulation_results.copy()
    
    async def get_simulation_result(self, scenario_name: str) -> Optional[SimulationResult]:
        """Get a specific simulation result."""
        return self._simulation_results.get(scenario_name)
    
    async def compare_simulation_scenarios(self, scenario_names: List[str]) -> Dict[str, Any]:
        """Compare multiple simulation scenarios."""
        scenarios = {}
        for name in scenario_names:
            if name in self._simulation_results:
                scenarios[name] = self._simulation_results[name]
        
        if not scenarios:
            return {"error": "No valid scenarios found"}
        
        comparison = {
            "scenarios": [name for name in scenarios],
            "metrics_comparison": {},
            "affected_services_comparison": {},
            "recovery_time_comparison": {}
        }
        
        # Compare metrics
        for metric in ["total_affected_services", "critical_impact_count", 
                      "degraded_impact_count", "minimal_impact_count", 
                      "cascade_depth", "estimated_recovery_time"]:
            comparison["metrics_comparison"][metric] = {
                name: scenario.metrics.get(metric) for name, scenario in scenarios.items()
            }
        
        # Compare affected services
        all_affected = set()
        for scenario in scenarios.values():
            all_affected.update(scenario.affected_services.keys())
        
        for service in all_affected:
            comparison["affected_services_comparison"][service] = {
                name: (scenario.affected_services.get(service).value 
                      if service in scenario.affected_services else "not_affected")
                for name, scenario in scenarios.items()
            }
        
        # Compare recovery times
        comparison["recovery_time_comparison"] = {
            name: scenario.recovery_plan["estimated_total_time"]
            for name, scenario in scenarios.items()
        }
        
        return comparison
    
    async def generate_dependency_suggestions(self) -> List[DependencySuggestion]:
        """Generate suggestions for dependency model improvements."""
        suggestions = []
        
        # Analyze all dependency relations
        for (dependent, dependency), relation in self._enhanced_dependency_relations.items():
            # Check if dependency type should be downgraded
            if relation.dependency_type == DependencyTypeEnum.HARD and relation.observed_frequency < 0.3:
                # Suggest downgrading to SOFT if rarely used but still important
                suggestion = DependencySuggestion(
                    suggestion_id=str(uuid.uuid4()),
                    dependent=dependent,
                    dependency=dependency,
                    current_type=relation.dependency_type,
                    suggested_type=DependencyTypeEnum.SOFT,
                    current_criticality=relation.criticality,
                    suggested_criticality=max(relation.criticality - 0.2, 0.3),
                    confidence=0.7,
                    evidence={
                        "observed_frequency": relation.observed_frequency,
                        "failure_count": relation.failure_count,
                        "avg_response_time": relation.avg_response_time
                    },
                    action="modify"
                )
                suggestions.append(suggestion)
                self._dependency_suggestions[suggestion.suggestion_id] = suggestion
            
            # Check if criticality should be adjusted
            if relation.failure_count > 5 and relation.criticality < 0.7:
                # Suggest increasing criticality if failures are common
                suggestion = DependencySuggestion(
                    suggestion_id=str(uuid.uuid4()),
                    dependent=dependent,
                    dependency=dependency,
                    current_type=relation.dependency_type,
                    suggested_type=relation.dependency_type,
                    current_criticality=relation.criticality,
                    suggested_criticality=min(relation.criticality + 0.2, 0.9),
                    confidence=0.8,
                    evidence={
                        "failure_count": relation.failure_count,
                        "observed_frequency": relation.observed_frequency
                    },
                    action="modify"
                )
                suggestions.append(suggestion)
                self._dependency_suggestions[suggestion.suggestion_id] = suggestion
        
        # Look for potential missing dependencies
        services = await self.service_registry.get_all_services()
        for service_name in services:
            # This is a placeholder for more sophisticated analysis
            # In a real system, this would analyze service interactions and failures
            pass
        
        return suggestions
    
    async def get_dependency_suggestions(self) -> List[DependencySuggestion]:
        """Get all dependency model improvement suggestions."""
        return list(self._dependency_suggestions.values())
    
    async def get_dependency_suggestion(self, suggestion_id: str) -> Optional[DependencySuggestion]:
        """Get a specific dependency suggestion."""
        return self._dependency_suggestions.get(suggestion_id)
    
    async def approve_dependency_suggestion(self, suggestion_id: str) -> bool:
        """Approve and apply a dependency suggestion."""
        if suggestion_id not in self._dependency_suggestions:
            return False
        
        suggestion = self._dependency_suggestions[suggestion_id]
        suggestion.status = "approved"
        
        # Apply the suggestion
        if suggestion.action == "modify":
            # Update existing dependency
            await self.update_dependency_relation(
                dependent=suggestion.dependent,
                dependency=suggestion.dependency,
                relation_type=suggestion.suggested_type or suggestion.current_type,
                criticality=suggestion.suggested_criticality or suggestion.current_criticality
            )
        elif suggestion.action == "add":
            # Add new dependency
            await self.add_dependency_relation(
                dependent=suggestion.dependent,
                dependency=suggestion.dependency,
                relation_type=suggestion.suggested_type or DependencyTypeEnum.SOFT,
                criticality=suggestion.suggested_criticality or 0.5
            )
        elif suggestion.action == "remove":
            # Remove dependency
            await self.remove_dependency_relation(
                dependent=suggestion.dependent,
                dependency=suggestion.dependency
            )
        
        return True
    
    async def reject_dependency_suggestion(self, suggestion_id: str) -> bool:
        """Reject a dependency suggestion."""
        if suggestion_id not in self._dependency_suggestions:
            return False
        
        suggestion = self._dependency_suggestions[suggestion_id]
        suggestion.status = "rejected"
        return True
    
    async def generate_mermaid_diagram(self) -> str:
        """Generate a Mermaid.js compatible diagram of the dependency graph."""
        graph = await self.get_dependency_graph()
        
        # Start the graph definition
        mermaid = "graph TD\n"
        
        # Add nodes with styling
        for node in graph.nodes:
            node_style = ""
            if node.status == ServiceStatusEnum.FAILED:
                node_style = "style {id} fill:#FF6666,stroke:#FF0000,stroke-width:2px".format(id=node.id)
            elif node.status == ServiceStatusEnum.DEGRADED:
                node_style = "style {id} fill:#FFCC66,stroke:#FF9900,stroke-width:2px".format(id=node.id)
            elif node.status == ServiceStatusEnum.HEALTHY:
                node_style = "style {id} fill:#66FF66,stroke:#00CC00,stroke-width:2px".format(id=node.id)
            elif node.status == ServiceStatusEnum.RECOVERING:
                node_style = "style {id} fill:#66CCFF,stroke:#0099FF,stroke-width:2px".format(id=node.id)
            else:
                node_style = "style {id} fill:#CCCCCC,stroke:#999999,stroke-width:2px".format(id=node.id)
            
            # Add criticality indicator to label
            criticality_indicator = ""
            if node.criticality > 0.8:
                criticality_indicator = "🔴 "  # Red circle for high criticality
            elif node.criticality > 0.5:
                criticality_indicator = "🟠 "  # Orange circle for medium criticality
            else:
                criticality_indicator = "🟢 "  # Green circle for low criticality
            
            # Add node with ID and label
            mermaid += f"    {node.id}[\"{criticality_indicator}{node.label}\"]\n"
            
            # Add styling
            if node_style:
                mermaid += f"    {node_style}\n"
        
        # Add edges with styling
        for edge in graph.edges:
            edge_style = ""
            if edge.dependency_type == DependencyTypeEnum.HARD:
                edge_style = "==>"  # Thick arrow for hard dependency
            elif edge.dependency_type == DependencyTypeEnum.SOFT:
                edge_style = "-->"  # Dashed arrow for soft dependency
            else:
                edge_style = "-.->."  # Dotted arrow for optional dependency
            
            # Add edge with styling
            mermaid += f"    {edge.source} {edge_style} {edge.target}\n"
        
        return mermaid