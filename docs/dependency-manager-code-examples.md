# Dependency Manager Enhancements - Code Examples

## Table of Contents

1. [Backend Implementation Examples](#backend-implementation-examples)
2. [Frontend Component Examples](#frontend-component-examples)
3. [API Integration Examples](#api-integration-examples)
4. [Testing Examples](#testing-examples)
5. [Configuration Examples](#configuration-examples)

## Backend Implementation Examples

### 1. Creating a Custom Dependency Visualizer

```python
from typing import Dict, Any, List
from dataclasses import dataclass
import json

@dataclass
class CustomGraphNode:
    id: str
    label: str
    type: str
    criticality: float
    status: str
    position: Dict[str, float] = None
    metadata: Dict[str, Any] = None

class CustomDependencyVisualizer:
    def __init__(self, dependency_manager):
        self.dependency_manager = dependency_manager
        self.layout_algorithms = {
            'force': self._force_directed_layout,
            'hierarchical': self._hierarchical_layout,
            'circular': self._circular_layout
        }
    
    async def generate_custom_visualization(self, 
                                          layout: str = 'force',
                                          filter_criteria: Dict[str, Any] = None) -> Dict[str, Any]:
        """Generate custom visualization with specific layout and filters."""
        
        # Get base dependency data
        dependencies = await self.dependency_manager.get_all_dependencies()
        
        # Apply filters
        if filter_criteria:
            dependencies = self._apply_filters(dependencies, filter_criteria)
        
        # Create nodes and edges
        nodes = []
        edges = []
        
        for dep in dependencies:
            # Create source node if not exists
            source_node = self._create_node(dep.dependent, dependencies)
            if source_node not in nodes:
                nodes.append(source_node)
            
            # Create target node if not exists
            target_node = self._create_node(dep.dependency, dependencies)
            if target_node not in nodes:
                nodes.append(target_node)
            
            # Create edge
            edge = {
                'source': dep.dependent,
                'target': dep.dependency,
                'type': dep.dependency_type.value,
                'criticality': dep.criticality,
                'strength': self._calculate_edge_strength(dep),
                'color': self._get_edge_color(dep)
            }
            edges.append(edge)
        
        # Apply layout algorithm
        if layout in self.layout_algorithms:
            nodes = await self.layout_algorithms[layout](nodes, edges)
        
        return {
            'nodes': nodes,
            'edges': edges,
            'metadata': {
                'layout': layout,
                'total_nodes': len(nodes),
                'total_edges': len(edges),
                'critical_paths': self._identify_critical_paths(nodes, edges)
            }
        }
    
    def _create_node(self, service_name: str, dependencies: List) -> CustomGraphNode:
        """Create a graph node for a service."""
        # Calculate criticality based on dependencies
        criticality = self._calculate_node_criticality(service_name, dependencies)
        
        # Get service status
        status = self.dependency_manager.get_service_status(service_name)
        
        return CustomGraphNode(
            id=service_name,
            label=service_name.replace('_', ' ').title(),
            type=self._get_service_type(service_name),
            criticality=criticality,
            status=status,
            metadata={
                'dependency_count': len([d for d in dependencies if d.dependent == service_name]),
                'dependent_count': len([d for d in dependencies if d.dependency == service_name])
            }
        )
    
    async def _force_directed_layout(self, nodes: List[CustomGraphNode], 
                                   edges: List[Dict]) -> List[CustomGraphNode]:
        """Apply force-directed layout algorithm."""
        import math
        import random
        
        # Initialize random positions
        for node in nodes:
            node.position = {
                'x': random.uniform(0, 800),
                'y': random.uniform(0, 600)
            }
        
        # Simulate force-directed layout
        for iteration in range(100):
            # Calculate repulsive forces between nodes
            for i, node1 in enumerate(nodes):
                fx, fy = 0, 0
                
                for j, node2 in enumerate(nodes):
                    if i != j:
                        dx = node1.position['x'] - node2.position['x']
                        dy = node1.position['y'] - node2.position['y']
                        distance = math.sqrt(dx*dx + dy*dy) or 1
                        
                        # Repulsive force
                        force = 1000 / (distance * distance)
                        fx += (dx / distance) * force
                        fy += (dy / distance) * force
                
                # Calculate attractive forces from edges
                for edge in edges:
                    if edge['source'] == node1.id:
                        target_node = next(n for n in nodes if n.id == edge['target'])
                        dx = target_node.position['x'] - node1.position['x']
                        dy = target_node.position['y'] - node1.position['y']
                        distance = math.sqrt(dx*dx + dy*dy) or 1
                        
                        # Attractive force
                        force = distance * 0.01 * edge['criticality']
                        fx += (dx / distance) * force
                        fy += (dy / distance) * force
                
                # Apply forces with damping
                damping = 0.9
                node1.position['x'] += fx * damping * 0.1
                node1.position['y'] += fy * damping * 0.1
                
                # Keep nodes within bounds
                node1.position['x'] = max(50, min(750, node1.position['x']))
                node1.position['y'] = max(50, min(550, node1.position['y']))
        
        return nodes

# Usage example
async def create_custom_visualization():
    dependency_manager = DependencyManager(service_registry, metrics_collector)
    visualizer = CustomDependencyVisualizer(dependency_manager)
    
    # Generate visualization with filters
    viz_data = await visualizer.generate_custom_visualization(
        layout='force',
        filter_criteria={
            'min_criticality': 0.5,
            'service_types': ['core', 'api'],
            'exclude_services': ['test_service']
        }
    )
    
    return viz_data
```

### 2. Advanced Prediction Engine

```python
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from typing import Dict, List, Tuple
import asyncio
from datetime import datetime, timedelta

class AdvancedPredictionEngine:
    def __init__(self, dependency_manager, metrics_collector):
        self.dependency_manager = dependency_manager
        self.metrics_collector = metrics_collector
        self.models = {}
        self.scalers = {}
        self.feature_extractors = {
            'cpu_usage': self._extract_cpu_features,
            'memory_usage': self._extract_memory_features,
            'error_rate': self._extract_error_features,
            'response_time': self._extract_response_time_features,
            'dependency_health': self._extract_dependency_features
        }
    
    async def train_prediction_models(self, historical_days: int = 30):
        """Train prediction models using historical data."""
        services = await self.dependency_manager.get_all_services()
        
        for service in services:
            print(f"Training model for {service}")
            
            # Collect historical data
            end_time = datetime.now()
            start_time = end_time - timedelta(days=historical_days)
            
            historical_data = await self.metrics_collector.get_historical_metrics(
                service, start_time, end_time
            )
            
            if len(historical_data) < 100:  # Minimum data requirement
                print(f"Insufficient data for {service}, skipping...")
                continue
            
            # Extract features
            features = await self._extract_features(service, historical_data)
            
            # Train anomaly detection model
            model = IsolationForest(
                contamination=0.1,  # Expect 10% anomalies
                random_state=42,
                n_estimators=100
            )
            
            # Scale features
            scaler = StandardScaler()
            scaled_features = scaler.fit_transform(features)
            
            # Train model
            model.fit(scaled_features)
            
            # Store model and scaler
            self.models[service] = model
            self.scalers[service] = scaler
            
            print(f"Model trained for {service}")
    
    async def predict_service_failure(self, service: str, 
                                    prediction_window: int = 30) -> Dict[str, Any]:
        """Predict potential failure for a specific service."""
        if service not in self.models:
            return {
                'error': f'No trained model available for {service}',
                'probability': 0.0,
                'confidence': 0.0
            }
        
        # Get recent metrics
        end_time = datetime.now()
        start_time = end_time - timedelta(minutes=prediction_window)
        
        recent_data = await self.metrics_collector.get_historical_metrics(
            service, start_time, end_time
        )
        
        if not recent_data:
            return {
                'error': f'No recent data available for {service}',
                'probability': 0.0,
                'confidence': 0.0
            }
        
        # Extract features from recent data
        features = await self._extract_features(service, recent_data)
        
        if len(features) == 0:
            return {
                'error': f'Could not extract features for {service}',
                'probability': 0.0,
                'confidence': 0.0
            }
        
        # Scale features
        scaled_features = self.scalers[service].transform(features)
        
        # Get anomaly scores
        anomaly_scores = self.models[service].decision_function(scaled_features)
        anomaly_predictions = self.models[service].predict(scaled_features)
        
        # Calculate failure probability
        # Anomaly scores are negative for anomalies, positive for normal
        normalized_scores = (anomaly_scores - anomaly_scores.min()) / (anomaly_scores.max() - anomaly_scores.min())
        failure_probability = 1.0 - np.mean(normalized_scores)
        
        # Calculate confidence based on consistency of predictions
        anomaly_ratio = np.sum(anomaly_predictions == -1) / len(anomaly_predictions)
        confidence = min(1.0, anomaly_ratio * 2)  # Higher anomaly ratio = higher confidence
        
        # Analyze trends
        trend_analysis = self._analyze_trends(features)
        
        # Get dependency impact
        dependency_impact = await self._analyze_dependency_impact(service)
        
        return {
            'service': service,
            'probability': float(failure_probability),
            'confidence': float(confidence),
            'trend_analysis': trend_analysis,
            'dependency_impact': dependency_impact,
            'evidence': {
                'anomaly_ratio': float(anomaly_ratio),
                'avg_anomaly_score': float(np.mean(anomaly_scores)),
                'feature_importance': self._get_feature_importance(features)
            },
            'recommended_actions': self._generate_recommendations(
                service, failure_probability, trend_analysis
            )
        }
    
    async def _extract_features(self, service: str, metrics_data: List[Dict]) -> np.ndarray:
        """Extract features from metrics data."""
        features = []
        
        for extractor_name, extractor_func in self.feature_extractors.items():
            try:
                feature_values = await extractor_func(service, metrics_data)
                features.extend(feature_values)
            except Exception as e:
                print(f"Error extracting {extractor_name} features for {service}: {e}")
        
        return np.array(features).reshape(-1, len(self.feature_extractors))
    
    async def _extract_cpu_features(self, service: str, metrics_data: List[Dict]) -> List[float]:
        """Extract CPU-related features."""
        cpu_values = [m.get('cpu_usage', 0) for m in metrics_data]
        
        if not cpu_values:
            return [0.0, 0.0, 0.0, 0.0]
        
        return [
            np.mean(cpu_values),
            np.std(cpu_values),
            np.max(cpu_values),
            np.percentile(cpu_values, 95)
        ]
    
    async def _extract_memory_features(self, service: str, metrics_data: List[Dict]) -> List[float]:
        """Extract memory-related features."""
        memory_values = [m.get('memory_usage', 0) for m in metrics_data]
        
        if not memory_values:
            return [0.0, 0.0, 0.0, 0.0]
        
        return [
            np.mean(memory_values),
            np.std(memory_values),
            np.max(memory_values),
            len([v for v in memory_values if v > 0.8])  # High memory usage count
        ]
    
    async def _extract_error_features(self, service: str, metrics_data: List[Dict]) -> List[float]:
        """Extract error-related features."""
        error_rates = [m.get('error_rate', 0) for m in metrics_data]
        
        if not error_rates:
            return [0.0, 0.0, 0.0, 0.0]
        
        return [
            np.mean(error_rates),
            np.std(error_rates),
            np.max(error_rates),
            np.sum(np.diff(error_rates) > 0)  # Increasing error rate trend
        ]
    
    def _analyze_trends(self, features: np.ndarray) -> Dict[str, Any]:
        """Analyze trends in feature data."""
        if len(features) < 2:
            return {'trend': 'insufficient_data'}
        
        # Calculate trend for each feature
        trends = {}
        feature_names = ['cpu', 'memory', 'error_rate', 'response_time', 'dependency_health']
        
        for i, name in enumerate(feature_names):
            if i < features.shape[1]:
                feature_values = features[:, i]
                if len(feature_values) > 1:
                    # Simple linear trend
                    x = np.arange(len(feature_values))
                    slope = np.polyfit(x, feature_values, 1)[0]
                    trends[name] = {
                        'slope': float(slope),
                        'direction': 'increasing' if slope > 0.01 else 'decreasing' if slope < -0.01 else 'stable'
                    }
        
        return trends
    
    def _generate_recommendations(self, service: str, probability: float, 
                                trends: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on prediction results."""
        recommendations = []
        
        if probability > 0.8:
            recommendations.append(f"URGENT: Scale up {service} immediately")
            recommendations.append(f"Enable circuit breaker for {service}")
            recommendations.append(f"Prepare rollback plan for {service}")
        elif probability > 0.6:
            recommendations.append(f"Monitor {service} closely")
            recommendations.append(f"Consider scaling {service}")
            recommendations.append(f"Check {service} dependencies")
        elif probability > 0.4:
            recommendations.append(f"Review {service} metrics")
            recommendations.append(f"Verify {service} configuration")
        
        # Add trend-specific recommendations
        for feature, trend_info in trends.items():
            if trend_info.get('direction') == 'increasing':
                if feature == 'cpu':
                    recommendations.append(f"CPU usage trending up for {service} - consider resource optimization")
                elif feature == 'memory':
                    recommendations.append(f"Memory usage increasing for {service} - check for memory leaks")
                elif feature == 'error_rate':
                    recommendations.append(f"Error rate rising for {service} - investigate error causes")
        
        return recommendations

# Usage example
async def run_advanced_predictions():
    prediction_engine = AdvancedPredictionEngine(dependency_manager, metrics_collector)
    
    # Train models
    await prediction_engine.train_prediction_models(historical_days=30)
    
    # Make predictions for all services
    services = await dependency_manager.get_all_services()
    predictions = {}
    
    for service in services:
        prediction = await prediction_engine.predict_service_failure(service)
        predictions[service] = prediction
        
        if prediction['probability'] > 0.6:
            print(f"HIGH RISK: {service} - {prediction['probability']:.2f} probability")
            for action in prediction['recommended_actions']:
                print(f"  - {action}")
    
    return predictions
```

### 3. Simulation Engine with Advanced Scenarios

```python
import asyncio
import random
from typing import Dict, List, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
import json

class FailureType(Enum):
    COMPLETE_FAILURE = "complete_failure"
    PERFORMANCE_DEGRADATION = "performance_degradation"
    INTERMITTENT_FAILURE = "intermittent_failure"
    RESOURCE_EXHAUSTION = "resource_exhaustion"
    NETWORK_PARTITION = "network_partition"

@dataclass
class SimulationScenario:
    name: str
    description: str
    initial_failures: Dict[str, FailureType]
    duration_minutes: int = 60
    recovery_strategies: Dict[str, str] = field(default_factory=dict)
    external_factors: Dict[str, Any] = field(default_factory=dict)

class AdvancedSimulationEngine:
    def __init__(self, dependency_manager):
        self.dependency_manager = dependency_manager
        self.failure_propagation_rules = {
            FailureType.COMPLETE_FAILURE: self._propagate_complete_failure,
            FailureType.PERFORMANCE_DEGRADATION: self._propagate_performance_degradation,
            FailureType.INTERMITTENT_FAILURE: self._propagate_intermittent_failure,
            FailureType.RESOURCE_EXHAUSTION: self._propagate_resource_exhaustion,
            FailureType.NETWORK_PARTITION: self._propagate_network_partition
        }
    
    async def run_advanced_simulation(self, scenario: SimulationScenario) -> Dict[str, Any]:
        """Run an advanced simulation scenario."""
        print(f"Starting simulation: {scenario.name}")
        
        # Initialize simulation state
        simulation_state = {
            'time': 0,
            'failed_services': set(),
            'degraded_services': set(),
            'healthy_services': set(),
            'service_states': {},
            'events': [],
            'metrics': {
                'total_downtime': 0,
                'cascade_events': 0,
                'recovery_attempts': 0,
                'user_impact_score': 0.0
            }
        }
        
        # Get all services
        all_services = await self.dependency_manager.get_all_services()
        simulation_state['healthy_services'] = set(all_services)
        
        # Initialize service states
        for service in all_services:
            simulation_state['service_states'][service] = {
                'status': 'healthy',
                'failure_type': None,
                'downtime': 0,
                'recovery_time': 0,
                'impact_level': 0.0
            }
        
        # Apply initial failures
        for service, failure_type in scenario.initial_failures.items():
            await self._apply_failure(simulation_state, service, failure_type, 0)
        
        # Run simulation time steps
        time_step = 1  # 1 minute steps
        for current_time in range(0, scenario.duration_minutes, time_step):
            simulation_state['time'] = current_time
            
            # Process failure propagation
            await self._process_failure_propagation(simulation_state)
            
            # Apply recovery strategies
            await self._apply_recovery_strategies(simulation_state, scenario.recovery_strategies)
            
            # Apply external factors
            await self._apply_external_factors(simulation_state, scenario.external_factors, current_time)
            
            # Update metrics
            self._update_simulation_metrics(simulation_state)
            
            # Log significant events
            if current_time % 10 == 0:  # Log every 10 minutes
                self._log_simulation_state(simulation_state, current_time)
        
        # Generate final report
        return await self._generate_simulation_report(scenario, simulation_state)
    
    async def _apply_failure(self, simulation_state: Dict, service: str, 
                           failure_type: FailureType, time: int):
        """Apply a failure to a service."""
        if service not in simulation_state['service_states']:
            return
        
        # Update service state
        simulation_state['service_states'][service].update({
            'status': 'failed' if failure_type == FailureType.COMPLETE_FAILURE else 'degraded',
            'failure_type': failure_type,
            'downtime': 0
        })
        
        # Update service sets
        simulation_state['healthy_services'].discard(service)
        if failure_type == FailureType.COMPLETE_FAILURE:
            simulation_state['failed_services'].add(service)
        else:
            simulation_state['degraded_services'].add(service)
        
        # Log event
        simulation_state['events'].append({
            'time': time,
            'type': 'failure_applied',
            'service': service,
            'failure_type': failure_type.value,
            'description': f"{service} failed with {failure_type.value}"
        })
        
        print(f"T+{time}: {service} failed ({failure_type.value})")
    
    async def _process_failure_propagation(self, simulation_state: Dict):
        """Process failure propagation to dependent services."""
        newly_affected = set()
        
        # Get current failed/degraded services
        affected_services = simulation_state['failed_services'] | simulation_state['degraded_services']
        
        for failed_service in affected_services:
            # Get services that depend on this failed service
            dependents = await self.dependency_manager.get_dependents(failed_service)
            
            for dependent in dependents:
                if dependent.dependent in simulation_state['healthy_services']:
                    # Calculate propagation probability
                    propagation_prob = self._calculate_propagation_probability(
                        dependent, simulation_state['service_states'][failed_service]['failure_type']
                    )
                    
                    if random.random() < propagation_prob:
                        # Determine failure type for dependent service
                        propagated_failure_type = self._determine_propagated_failure_type(
                            dependent, simulation_state['service_states'][failed_service]['failure_type']
                        )
                        
                        await self._apply_failure(
                            simulation_state, dependent.dependent, 
                            propagated_failure_type, simulation_state['time']
                        )
                        newly_affected.add(dependent.dependent)
                        simulation_state['metrics']['cascade_events'] += 1
        
        return newly_affected
    
    def _calculate_propagation_probability(self, dependency_relation, failure_type: FailureType) -> float:
        """Calculate the probability of failure propagation."""
        base_probability = {
            FailureType.COMPLETE_FAILURE: 0.8,
            FailureType.PERFORMANCE_DEGRADATION: 0.3,
            FailureType.INTERMITTENT_FAILURE: 0.2,
            FailureType.RESOURCE_EXHAUSTION: 0.5,
            FailureType.NETWORK_PARTITION: 0.6
        }.get(failure_type, 0.1)
        
        # Adjust based on dependency type
        type_multiplier = {
            'HARD': 1.0,
            'SOFT': 0.5,
            'OPTIONAL': 0.1
        }.get(dependency_relation.dependency_type.value, 0.5)
        
        # Adjust based on criticality
        criticality_multiplier = dependency_relation.criticality
        
        return min(1.0, base_probability * type_multiplier * criticality_multiplier)
    
    def _determine_propagated_failure_type(self, dependency_relation, 
                                         source_failure_type: FailureType) -> FailureType:
        """Determine the type of failure that propagates to dependent service."""
        if dependency_relation.dependency_type.value == 'HARD':
            # Hard dependencies usually propagate the same failure type
            return source_failure_type
        elif dependency_relation.dependency_type.value == 'SOFT':
            # Soft dependencies usually cause performance degradation
            return FailureType.PERFORMANCE_DEGRADATION
        else:  # OPTIONAL
            # Optional dependencies cause minimal impact
            return FailureType.INTERMITTENT_FAILURE
    
    async def _apply_recovery_strategies(self, simulation_state: Dict, 
                                       recovery_strategies: Dict[str, str]):
        """Apply recovery strategies to failed services."""
        for service, strategy in recovery_strategies.items():
            if service in simulation_state['failed_services'] or service in simulation_state['degraded_services']:
                recovery_success = await self._attempt_recovery(simulation_state, service, strategy)
                if recovery_success:
                    simulation_state['metrics']['recovery_attempts'] += 1
    
    async def _attempt_recovery(self, simulation_state: Dict, service: str, strategy: str) -> bool:
        """Attempt to recover a failed service."""
        service_state = simulation_state['service_states'][service]
        
        # Calculate recovery probability based on strategy and downtime
        recovery_probabilities = {
            'restart': 0.7,
            'scale_up': 0.8,
            'failover': 0.9,
            'circuit_breaker': 0.6,
            'manual_intervention': 0.95
        }
        
        base_prob = recovery_probabilities.get(strategy, 0.5)
        
        # Reduce probability based on downtime (longer downtime = harder to recover)
        downtime_penalty = min(0.5, service_state['downtime'] / 60)  # Max 50% penalty after 1 hour
        recovery_prob = base_prob * (1 - downtime_penalty)
        
        if random.random() < recovery_prob:
            # Recovery successful
            simulation_state['failed_services'].discard(service)
            simulation_state['degraded_services'].discard(service)
            simulation_state['healthy_services'].add(service)
            
            service_state.update({
                'status': 'healthy',
                'failure_type': None,
                'recovery_time': simulation_state['time']
            })
            
            simulation_state['events'].append({
                'time': simulation_state['time'],
                'type': 'recovery_successful',
                'service': service,
                'strategy': strategy,
                'description': f"{service} recovered using {strategy}"
            })
            
            print(f"T+{simulation_state['time']}: {service} recovered ({strategy})")
            return True
        
        return False
    
    async def _generate_simulation_report(self, scenario: SimulationScenario, 
                                        simulation_state: Dict) -> Dict[str, Any]:
        """Generate comprehensive simulation report."""
        
        # Calculate final metrics
        total_services = len(simulation_state['service_states'])
        failed_services = len(simulation_state['failed_services'])
        degraded_services = len(simulation_state['degraded_services'])
        healthy_services = len(simulation_state['healthy_services'])
        
        # Calculate impact scores
        user_impact_score = self._calculate_user_impact_score(simulation_state)
        business_impact_score = self._calculate_business_impact_score(simulation_state)
        
        # Generate recovery timeline
        recovery_timeline = self._generate_recovery_timeline(simulation_state['events'])
        
        # Identify critical paths
        critical_paths = await self._identify_critical_failure_paths(simulation_state)
        
        return {
            'scenario': {
                'name': scenario.name,
                'description': scenario.description,
                'duration_minutes': scenario.duration_minutes
            },
            'summary': {
                'total_services': total_services,
                'failed_services': failed_services,
                'degraded_services': degraded_services,
                'healthy_services': healthy_services,
                'cascade_events': simulation_state['metrics']['cascade_events'],
                'recovery_attempts': simulation_state['metrics']['recovery_attempts']
            },
            'impact_analysis': {
                'user_impact_score': user_impact_score,
                'business_impact_score': business_impact_score,
                'total_downtime_minutes': simulation_state['metrics']['total_downtime'],
                'average_recovery_time': self._calculate_average_recovery_time(simulation_state)
            },
            'failure_analysis': {
                'initial_failures': list(scenario.initial_failures.keys()),
                'cascade_path': self._build_cascade_path(simulation_state['events']),
                'critical_paths': critical_paths,
                'failure_types_distribution': self._analyze_failure_types(simulation_state)
            },
            'recovery_analysis': {
                'timeline': recovery_timeline,
                'successful_strategies': self._analyze_successful_strategies(simulation_state['events']),
                'failed_strategies': self._analyze_failed_strategies(simulation_state['events'])
            },
            'recommendations': self._generate_recommendations(simulation_state, scenario),
            'detailed_events': simulation_state['events'][-50:],  # Last 50 events
            'service_states': simulation_state['service_states']
        }

# Usage example
async def run_chaos_engineering_simulation():
    simulation_engine = AdvancedSimulationEngine(dependency_manager)
    
    # Define a complex scenario
    chaos_scenario = SimulationScenario(
        name="Database Cluster Failure",
        description="Simulate complete failure of primary database with cascading effects",
        initial_failures={
            'primary_database': FailureType.COMPLETE_FAILURE,
            'cache_service': FailureType.PERFORMANCE_DEGRADATION
        },
        duration_minutes=120,
        recovery_strategies={
            'primary_database': 'failover',
            'cache_service': 'restart',
            'api_gateway': 'circuit_breaker'
        },
        external_factors={
            'high_traffic': {'start_time': 30, 'duration': 60, 'multiplier': 2.0},
            'network_latency': {'start_time': 45, 'duration': 30, 'increase_ms': 500}
        }
    )
    
    # Run simulation
    result = await simulation_engine.run_advanced_simulation(chaos_scenario)
    
    # Print summary
    print(f"\nSimulation Complete: {result['scenario']['name']}")
    print(f"Total Services Affected: {result['summary']['failed_services'] + result['summary']['degraded_services']}")
    print(f"Cascade Events: {result['summary']['cascade_events']}")
    print(f"User Impact Score: {result['impact_analysis']['user_impact_score']:.2f}")
    
    # Print recommendations
    print("\nRecommendations:")
    for rec in result['recommendations']:
        print(f"- {rec}")
    
    return result
```

## Frontend Component Examples

### 1. Advanced Dependency Graph with Custom Interactions

```typescript
import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as d3 from 'd3';

interface AdvancedGraphNode extends d3.SimulationNodeDatum {
  id: string;
  label: string;
  type: string;
  criticality: number;
  status: 'healthy' | 'degraded' | 'failed';
  metrics?: {
    cpu: number;
    memory: number;
    errorRate: number;
  };
}

interface AdvancedGraphLink extends d3.SimulationLinkDatum<AdvancedGraphNode> {
  source: string | AdvancedGraphNode;
  target: string | AdvancedGraphNode;
  type: 'HARD' | 'SOFT' | 'OPTIONAL';
  criticality: number;
  traffic?: number;
}

interface AdvancedDependencyGraphProps {
  data: {
    nodes: AdvancedGraphNode[];
    links: AdvancedGraphLink[];
  };
  width: number;
  height: number;
  onNodeClick?: (node: AdvancedGraphNode) => void;
  onLinkClick?: (link: AdvancedGraphLink) => void;
  showMetrics?: boolean;
  enableClustering?: boolean;
  highlightPath?: string[];
}

const AdvancedDependencyGraph: React.FC<AdvancedDependencyGraphProps> = ({
  data,
  width,
  height,
  onNodeClick,
  onLinkClick,
  showMetrics = false,
  enableClustering = false,
  highlightPath = []
}) => {
  const svgRef = useRef<SVGSVGElement>(null);
  const [selectedNode, setSelectedNode] = useState<AdvancedGraphNode | null>(null);
  const [hoveredNode, setHoveredNode] = useState<AdvancedGraphNode | null>(null);
  const [zoomTransform, setZoomTransform] = useState<d3.ZoomTransform | null>(null);

  const createVisualization = useCallback(() => {
    if (!svgRef.current || !data.nodes.length) return;

    const svg = d3.select(svgRef.current);
    svg.selectAll('*').remove();

    // Create main group for zoom/pan
    const g = svg.append('g').attr('class', 'main-group');

    // Set up zoom behavior
    const zoom = d3.zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.1, 4])
      .on('zoom', (event) => {
        g.attr('transform', event.transform);
        setZoomTransform(event.transform);
      });

    svg.call(zoom);

    // Create simulation
    const simulation = d3.forceSimulation<AdvancedGraphNode>(data.nodes)
      .force('link', d3.forceLink<AdvancedGraphNode, AdvancedGraphLink>(data.links)
        .id(d => d.id)
        .distance(d => {
          // Adjust distance based on criticality and type
          const baseDistance = 100;
          const criticalityFactor = 1 - d.criticality;
          const typeFactor = d.type === 'HARD' ? 0.8 : d.type === 'SOFT' ? 1.0 : 1.2;
          return baseDistance * criticalityFactor * typeFactor;
        })
        .strength(d => d.criticality))
      .force('charge', d3.forceManyBody()
        .strength(d => {
          // More critical nodes repel more strongly
          return -300 * (1 + d.criticality);
        }))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collision', d3.forceCollide()
        .radius(d => 20 + d.criticality * 10));

    // Add clustering force if enabled
    if (enableClustering) {
      const clusters = d3.group(data.nodes, d => d.type);
      const clusterCenters = new Map();
      
      clusters.forEach((nodes, type) => {
        clusterCenters.set(type, {
          x: width / 2 + (Math.random() - 0.5) * 200,
          y: height / 2 + (Math.random() - 0.5) * 200
        });
      });

      simulation.force('cluster', () => {
        data.nodes.forEach(node => {
          const center = clusterCenters.get(node.type);
          if (center && node.x !== undefined && node.y !== undefined) {
            const dx = center.x - node.x;
            const dy = center.y - node.y;
            const distance = Math.sqrt(dx * dx + dy * dy);
            const strength = 0.1;
            
            node.vx = (node.vx || 0) + dx * strength;
            node.vy = (node.vy || 0) + dy * strength;
          }
        });
      });
    }

    // Create arrow markers for directed edges
    const defs = svg.append('defs');
    
    ['HARD', 'SOFT', 'OPTIONAL'].forEach(type => {
      defs.append('marker')
        .attr('id', `arrow-${type}`)
        .attr('viewBox', '0 -5 10 10')
        .attr('refX', 25)
        .attr('refY', 0)
        .attr('markerWidth', 6)
        .attr('markerHeight', 6)
        .attr('orient', 'auto')
        .append('path')
        .attr('d', 'M0,-5L10,0L0,5')
        .attr('fill', type === 'HARD' ? '#dc3545' : type === 'SOFT' ? '#ffc107' : '#28a745');
    });

    // Create links
    const link = g.append('g')
      .attr('class', 'links')
      .selectAll('line')
      .data(data.links)
      .enter().append('line')
      .attr('class', 'link')
      .attr('stroke', d => {
        if (highlightPath.length > 0) {
          const sourceId = typeof d.source === 'string' ? d.source : d.source.id;
          const targetId = typeof d.target === 'string' ? d.target : d.target.id;
          const isInPath = highlightPath.includes(sourceId) && highlightPath.includes(targetId);
          return isInPath ? '#ff6b6b' : '#999';
        }
        return d.type === 'HARD' ? '#dc3545' : d.type === 'SOFT' ? '#ffc107' : '#28a745';
      })
      .attr('stroke-width', d => {
        const baseWidth = 2;
        const criticalityWidth = d.criticality * 3;
        const trafficWidth = d.traffic ? Math.log(d.traffic + 1) : 0;
        return baseWidth + criticalityWidth + trafficWidth;
      })
      .attr('stroke-opacity', d => {
        if (highlightPath.length > 0) {
          const sourceId = typeof d.source === 'string' ? d.source : d.source.id;
          const targetId = typeof d.target === 'string' ? d.target : d.target.id;
          const isInPath = highlightPath.includes(sourceId) && highlightPath.includes(targetId);
          return isInPath ? 1.0 : 0.3;
        }
        return 0.8;
      })
      .attr('marker-end', d => `url(#arrow-${d.type})`)
      .on('click', (event, d) => {
        event.stopPropagation();
        onLinkClick?.(d);
      })
      .on('mouseover', function(event, d) {
        d3.select(this).attr('stroke-width', '4');
        
        // Show link tooltip
        const tooltip = d3.select('body').append('div')
          .attr('class', 'link-tooltip')
          .style('position', 'absolute')
          .style('background', 'rgba(0,0,0,0.8)')
          .style('color', 'white')
          .style('padding', '8px')
          .style('border-radius', '4px')
          .style('font-size', '12px')
          .style('pointer-events', 'none')
          .style('z-index', '1000');

        const sourceId = typeof d.source === 'string' ? d.source : d.source.id;
        const targetId = typeof d.target === 'string' ? d.target : d.target.id;
        
        tooltip.html(`
          <strong>${sourceId} → ${targetId}</strong><br/>
          Type: ${d.type}<br/>
          Criticality: ${(d.criticality * 100).toFixed(0)}%
          ${d.traffic ? `<br/>Traffic: ${d.traffic} req/s` : ''}
        `);

        tooltip.style('left', (event.pageX + 10) + 'px')
          .style('top', (event.pageY - 10) + 'px');
      })
      .on('mouseout', function(event, d) {
        d3.select(this).attr('stroke-width', d => {
          const baseWidth = 2;
          const criticalityWidth = d.criticality * 3;
          const trafficWidth = d.traffic ? Math.log(d.traffic + 1) : 0;
          return baseWidth + criticalityWidth + trafficWidth;
        });
        
        d3.selectAll('.link-tooltip').remove();
      });

    // Create node groups
    const node = g.append('g')
      .attr('class', 'nodes')
      .selectAll('g')
      .data(data.nodes)
      .enter().append('g')
      .attr('class', 'node')
      .call(d3.drag<SVGGElement, AdvancedGraphNode>()
        .on('start', (event, d) => {
          if (!event.active) simulation.alphaTarget(0.3).restart();
          d.fx = d.x;
          d.fy = d.y;
        })
        .on('drag', (event, d) => {
          d.fx = event.x;
          d.fy = event.y;
        })
        .on('end', (event, d) => {
          if (!event.active) simulation.alphaTarget(0);
          d.fx = null;
          d.fy = null;
        }));

    // Add circles for nodes
    node.append('circle')
      .attr('r', d => {
        const baseRadius = 15;
        const criticalityRadius = d.criticality * 10;
        return baseRadius + criticalityRadius;
      })
      .attr('fill', d => {
        if (highlightPath.includes(d.id)) return '#ff6b6b';
        
        switch (d.status) {
          case 'healthy': return '#28a745';
          case 'degraded': return '#ffc107';
          case 'failed': return '#dc3545';
          default: return '#6c757d';
        }
      })
      .attr('stroke', d => selectedNode?.id === d.id ? '#007bff' : '#fff')
      .attr('stroke-width', d => selectedNode?.id === d.id ? 3 : 2)
      .on('click', (event, d) => {
        event.stopPropagation();
        setSelectedNode(d);
        onNodeClick?.(d);
      })
      .on('mouseover', (event, d) => {
        setHoveredNode(d);
      })
      .on('mouseout', () => {
        setHoveredNode(null);
      });

    // Add labels
    node.append('text')
      .text(d => d.label)
      .attr('text-anchor', 'middle')
      .attr('dy', '.35em')
      .attr('font-size', '10px')
      .attr('font-weight', 'bold')
      .attr('fill', 'white')
      .attr('pointer-events', 'none');

    // Add metrics display if enabled
    if (showMetrics) {
      node.append('text')
        .text(d => {
          if (!d.metrics) return '';
          return `CPU: ${d.metrics.cpu}% | MEM: ${d.metrics.memory}%`;
        })
        .attr('text-anchor', 'middle')
        .attr('dy', '25px')
        .attr('font-size', '8px')
        .attr('fill', '#666')
        .attr('pointer-events', 'none');
    }

    // Update positions on simulation tick
    simulation.on('tick', () => {
      link
        .attr('x1', d => (d.source as AdvancedGraphNode).x!)
        .attr('y1', d => (d.source as AdvancedGraphNode).y!)
        .attr('x2', d => (d.target as AdvancedGraphNode).x!)
        .attr('y2', d => (d.target as AdvancedGraphNode).y!);

      node.attr('transform', d => `translate(${d.x},${d.y})`);
    });

    // Add zoom controls
    const zoomControls = svg.append('g')
      .attr('class', 'zoom-controls')
      .attr('transform', 'translate(20, 20)');

    const zoomInButton = zoomControls.append('g')
      .attr('class', 'zoom-button')
      .style('cursor', 'pointer')
      .on('click', () => {
        svg.transition().call(zoom.scaleBy, 1.5);
      });

    zoomInButton.append('rect')
      .attr('width', 30)
      .attr('height', 30)
      .attr('fill', 'white')
      .attr('stroke', '#ccc')
      .attr('rx', 4);

    zoomInButton.append('text')
      .attr('x', 15)
      .attr('y', 20)
      .attr('text-anchor', 'middle')
      .attr('font-size', '16px')
      .attr('font-weight', 'bold')
      .text('+');

    const zoomOutButton = zoomControls.append('g')
      .attr('class', 'zoom-button')
      .attr('transform', 'translate(0, 35)')
      .style('cursor', 'pointer')
      .on('click', () => {
        svg.transition().call(zoom.scaleBy, 0.67);
      });

    zoomOutButton.append('rect')
      .attr('width', 30)
      .attr('height', 30)
      .attr('fill', 'white')
      .attr('stroke', '#ccc')
      .attr('rx', 4);

    zoomOutButton.append('text')
      .attr('x', 15)
      .attr('y', 20)
      .attr('text-anchor', 'middle')
      .attr('font-size', '16px')
      .attr('font-weight', 'bold')
      .text('−');

  }, [data, width, height, selectedNode, highlightPath, showMetrics, enableClustering]);

  useEffect(() => {
    createVisualization();
  }, [createVisualization]);

  return (
    <div style={{ position: 'relative' }}>
      <svg
        ref={svgRef}
        width={width}
        height={height}
        style={{ border: '1px solid #ddd', borderRadius: '4px' }}
      />
      
      {/* Node details panel */}
      {hoveredNode && (
        <div
          style={{
            position: 'absolute',
            top: '10px',
            right: '10px',
            background: 'white',
            border: '1px solid #ddd',
            borderRadius: '4px',
            padding: '12px',
            boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
            minWidth: '200px',
            zIndex: 1000
          }}
        >
          <h4 style={{ margin: '0 0 8px 0' }}>{hoveredNode.label}</h4>
          <div style={{ fontSize: '12px', color: '#666' }}>
            <div>Type: {hoveredNode.type}</div>
            <div>Status: {hoveredNode.status}</div>
            <div>Criticality: {(hoveredNode.criticality * 100).toFixed(0)}%</div>
            {hoveredNode.metrics && (
              <>
                <div>CPU: {hoveredNode.metrics.cpu}%</div>
                <div>Memory: {hoveredNode.metrics.memory}%</div>
                <div>Error Rate: {hoveredNode.metrics.errorRate}%</div>
              </>
            )}
          </div>
        </div>
      )}

      {/* Legend */}
      <div
        style={{
          position: 'absolute',
          bottom: '10px',
          left: '10px',
          background: 'white',
          border: '1px solid #ddd',
          borderRadius: '4px',
          padding: '8px',
          fontSize: '12px'
        }}
      >
        <div style={{ fontWeight: 'bold', marginBottom: '4px' }}>Legend</div>
        <div style={{ display: 'flex', alignItems: 'center', marginBottom: '2px' }}>
          <div style={{ width: '12px', height: '12px', backgroundColor: '#28a745', borderRadius: '50%', marginRight: '6px' }}></div>
          Healthy
        </div>
        <div style={{ display: 'flex', alignItems: 'center', marginBottom: '2px' }}>
          <div style={{ width: '12px', height: '12px', backgroundColor: '#ffc107', borderRadius: '50%', marginRight: '6px' }}></div>
          Degraded
        </div>
        <div style={{ display: 'flex', alignItems: 'center', marginBottom: '2px' }}>
          <div style={{ width: '12px', height: '12px', backgroundColor: '#dc3545', borderRadius: '50%', marginRight: '6px' }}></div>
          Failed
        </div>
      </div>
    </div>
  );
};

export default AdvancedDependencyGraph;
```

This comprehensive developer guide provides detailed documentation, code examples, and practical guidance for working with the enhanced Dependency Manager system. The examples show advanced implementations that go beyond the basic functionality to demonstrate the full capabilities of the system.