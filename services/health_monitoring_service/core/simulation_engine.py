"""
Simulation Engine - Failure scenario simulation and impact analysis.

Provides tools for simulating service failures, analyzing their impact,
and generating detailed reports on recovery strategies.
"""

import logging
import json
import os
import copy
from typing import Dict, List, Any, Optional, Tuple, Set
from datetime import datetime, timedelta
import uuid

from .enhanced_dependency_models import (
    SimulationResult,
    EnhancedDependencyRelation
)
from .dependency_manager import (
    DependencyTypeEnum,
    ImpactLevelEnum,
    RecoveryPlan
)
from .interfaces import (
    ServiceStatusEnum,
    FailureTypeEnum,
    FailureContext
)


logger = logging.getLogger(__name__)


class SimulationEngine:
    """Engine for simulating failure scenarios."""
    
    def __init__(self, dependency_manager):
        """Initialize the simulation engine."""
        self.dependency_manager = dependency_manager
        self.logger = logging.getLogger(__name__)
        
        # Simulation data
        self.simulation_results = {}
        self.simulation_models = {}
        
        # Configuration
        self.max_simulation_scenarios = 20
        self.max_cascade_depth = 10
        self.simulation_timeout_seconds = 30
    
    async def initialize(self) -> None:
        """Initialize the simulation engine."""
        self.logger.info("Initializing Simulation Engine...")
        
        # Load any saved simulation results
        await self._load_simulation_results()
        
        self.logger.info("Simulation Engine initialized")
    
    async def _load_simulation_results(self) -> None:
        """Load saved simulation results."""
        results_file = os.path.join("config", "simulation_results.json")
        
        try:
            if os.path.exists(results_file):
                with open(results_file, 'r') as f:
                    data = json.load(f)
                
                # Convert to SimulationResult objects
                for scenario_name, result_data in data.get("results", {}).items():
                    self.simulation_results[scenario_name] = SimulationResult(
                        scenario_name=scenario_name,
                        failed_services=result_data["failed_services"],
                        affected_services={
                            service: ImpactLevelEnum(impact) 
                            for service, impact in result_data["affected_services"].items()
                        },
                        cascade_path=result_data["cascade_path"],
                        recovery_plan=result_data["recovery_plan"],
                        metrics=result_data["metrics"],
                        simulation_time=datetime.fromisoformat(result_data["simulation_time"])
                    )
                
                self.logger.info(f"Loaded {len(self.simulation_results)} simulation results")
        except Exception as e:
            self.logger.error(f"Error loading simulation results: {e}", exc_info=True)
    
    async def _save_simulation_results(self) -> None:
        """Save simulation results."""
        results_file = os.path.join("config", "simulation_results.json")
        
        try:
            os.makedirs(os.path.dirname(results_file), exist_ok=True)
            
            # Convert SimulationResult objects to dictionaries
            results_dict = {}
            for scenario_name, result in self.simulation_results.items():
                results_dict[scenario_name] = {
                    "failed_services": result.failed_services,
                    "affected_services": {
                        service: impact.value 
                        for service, impact in result.affected_services.items()
                    },
                    "cascade_path": result.cascade_path,
                    "recovery_plan": result.recovery_plan,
                    "metrics": result.metrics,
                    "simulation_time": result.simulation_time.isoformat()
                }
            
            data = {
                "results": results_dict,
                "timestamp": datetime.now().isoformat()
            }
            
            with open(results_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            self.logger.info(f"Saved {len(self.simulation_results)} simulation results")
        except Exception as e:
            self.logger.error(f"Error saving simulation results: {e}", exc_info=True)
    
    async def create_simulation_model(self) -> Dict[str, Any]:
        """Create a virtual model of the dependency graph for simulation."""
        # Get all services and their dependencies
        services = await self.dependency_manager.service_registry.get_all_services()
        
        # Create a copy of the service data
        model = {
            "services": {},
            "dependencies": {},
            "status": {},
            "criticality": {}
        }
        
        # Add services to the model
        for service_name, service_info in services.items():
            model["services"][service_name] = {
                "name": service_name,
                "critical": service_info.config.critical,
                "metadata": service_info.config.metadata.copy() if hasattr(service_info.config, "metadata") else {},
                "dependencies": list(await self.dependency_manager.service_registry.get_dependencies(service_name)),
                "dependents": list(await self.dependency_manager.service_registry.get_dependents(service_name))
            }
            
            model["status"][service_name] = service_info.status.value
            model["criticality"][service_name] = self.dependency_manager._service_criticality.get(service_name, 0.5)
        
        # Add dependency relations to the model
        for (dependent, dependency), relation in self.dependency_manager._enhanced_dependency_relations.items():
            key = f"{dependent}:{dependency}"
            model["dependencies"][key] = {
                "dependent": dependent,
                "dependency": dependency,
                "type": relation.dependency_type.value,
                "criticality": relation.criticality,
                "fallback_strategy": relation.fallback_strategy
            }
        
        # Generate a unique ID for this model
        model_id = str(uuid.uuid4())
        model["id"] = model_id
        model["timestamp"] = datetime.now().isoformat()
        
        # Store the model
        self.simulation_models[model_id] = model
        
        return model
    
    async def simulate_service_failure(self, simulation_model: Dict[str, Any], 
                                    failed_services: List[str],
                                    scenario_name: Optional[str] = None) -> SimulationResult:
        """Simulate the impact of specified service failures."""
        if not scenario_name:
            scenario_name = f"Simulation_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Create a working copy of the model
        model = copy.deepcopy(simulation_model)
        
        # Track affected services and their impact levels
        affected_services = {}
        cascade_path = []
        current_level = failed_services.copy()
        
        # Mark initial services as failed
        for service in failed_services:
            if service in model["status"]:
                model["status"][service] = ServiceStatusEnum.FAILED.value
        
        # Simulate cascade failures
        depth = 0
        while current_level and depth < self.max_cascade_depth:
            cascade_path.append(current_level.copy())
            next_level = []
            depth += 1
            
            for service in current_level:
                # Get services that depend on the failed service
                dependents = model["services"].get(service, {}).get("dependents", [])
                
                for dependent in dependents:
                    if dependent not in affected_services and dependent not in failed_services:
                        # Determine impact level based on dependency type
                        dep_key = f"{dependent}:{service}"
                        dep_info = model["dependencies"].get(dep_key, {})
                        dep_type = dep_info.get("type", "hard")
                        
                        if dep_type == "hard":
                            affected_services[dependent] = ImpactLevelEnum.CRITICAL
                            model["status"][dependent] = ServiceStatusEnum.FAILED.value
                            next_level.append(dependent)
                        elif dep_type == "soft":
                            affected_services[dependent] = ImpactLevelEnum.DEGRADED
                            model["status"][dependent] = ServiceStatusEnum.DEGRADED.value
                        elif dep_type == "optional":
                            affected_services[dependent] = ImpactLevelEnum.MINIMAL
                            # Status remains unchanged for optional dependencies
            
            current_level = next_level
        
        # Create a recovery plan
        recovery_plan = await self._create_recovery_plan(model, failed_services, affected_services)
        
        # Calculate metrics
        metrics = await self._calculate_simulation_metrics(
            model, failed_services, affected_services, cascade_path, recovery_plan
        )
        
        # Create the simulation result
        result = SimulationResult(
            scenario_name=scenario_name,
            failed_services=failed_services,
            affected_services=affected_services,
            cascade_path=cascade_path,
            recovery_plan=recovery_plan,
            metrics=metrics
        )
        
        # Store the result
        self.simulation_results[scenario_name] = result
        
        # Limit the number of stored results
        if len(self.simulation_results) > self.max_simulation_scenarios:
            oldest_key = min(self.simulation_results.keys(), 
                           key=lambda k: self.simulation_results[k].simulation_time)
            del self.simulation_results[oldest_key]
        
        # Save results
        await self._save_simulation_results()
        
        return result
    
    async def _create_recovery_plan(self, model: Dict[str, Any], 
                                  failed_services: List[str],
                                  affected_services: Dict[str, ImpactLevelEnum]) -> Dict[str, Any]:
        """Create a recovery plan for the simulation."""
        # Combine failed and critically affected services
        services_to_recover = failed_services.copy()
        for service, impact in affected_services.items():
            if impact == ImpactLevelEnum.CRITICAL:
                services_to_recover.append(service)
        
        # Remove duplicates
        services_to_recover = list(set(services_to_recover))
        
        # Determine recovery order based on dependencies
        recovery_order = await self._determine_recovery_order(model, services_to_recover)
        
        # Create parallel recovery groups
        parallel_groups = await self._create_parallel_groups(model, recovery_order)
        
        # Estimate recovery times
        service_recovery_times = {}
        for service in services_to_recover:
            # Base recovery time based on service type
            if service in failed_services:
                base_time = 180.0  # 3 minutes for failed services
            else:
                base_time = 120.0  # 2 minutes for affected services
            
            # Adjust based on service complexity (number of dependencies)
            dependencies = model["services"].get(service, {}).get("dependencies", [])
            complexity_factor = 1.0 + (len(dependencies) * 0.1)
            
            # Adjust based on criticality
            criticality = model["criticality"].get(service, 0.5)
            criticality_factor = 1.0 + (criticality * 0.2)
            
            # Calculate final recovery time
            recovery_time = base_time * complexity_factor * criticality_factor
            service_recovery_times[service] = recovery_time
        
        # Calculate total recovery time
        total_time = 0.0
        for group in parallel_groups:
            # For parallel group, time is the maximum time of any service in the group
            group_time = max(service_recovery_times.get(service, 0.0) for service in group)
            total_time += group_time
        
        # Determine critical path
        critical_path = await self._determine_critical_path(model, services_to_recover)
        
        return {
            "services": recovery_order,
            "parallel_groups": parallel_groups,
            "estimated_total_time": total_time,
            "critical_path": critical_path,
            "service_recovery_times": service_recovery_times
        }
    
    async def _determine_recovery_order(self, model: Dict[str, Any], 
                                      services_to_recover: List[str]) -> List[str]:
        """Determine the optimal order for recovering services."""
        # Build a dependency graph for the services to recover
        dependency_graph = {}
        for service in services_to_recover:
            dependencies = set()
            for dep in model["services"].get(service, {}).get("dependencies", []):
                if dep in services_to_recover:
                    dependencies.add(dep)
            dependency_graph[service] = dependencies
        
        # Topological sort for recovery order
        visited = set()
        recovery_order = []
        
        def visit(service: str):
            if service in visited:
                return
            visited.add(service)
            
            for dep in dependency_graph.get(service, set()):
                visit(dep)
            
            recovery_order.append(service)
        
        for service in services_to_recover:
            visit(service)
        
        return recovery_order
    
    async def _create_parallel_groups(self, model: Dict[str, Any], 
                                    recovery_order: List[str]) -> List[List[str]]:
        """Create groups of services that can be recovered in parallel."""
        parallel_groups = []
        remaining_services = set(recovery_order)
        
        while remaining_services:
            current_group = []
            services_to_remove = set()
            
            for service in remaining_services:
                # Check if all dependencies of this service are already recovered
                dependencies = set()
                for dep in model["services"].get(service, {}).get("dependencies", []):
                    if dep in recovery_order:
                        dependencies.add(dep)
                
                unrecovered_deps = dependencies & remaining_services
                
                if not unrecovered_deps and len(current_group) < 3:  # Limit to 3 services per group
                    current_group.append(service)
                    services_to_remove.add(service)
            
            if current_group:
                parallel_groups.append(current_group)
                remaining_services -= services_to_remove
            else:
                # If no services can be added, add the first one to break deadlock
                if remaining_services:
                    service = next(iter(remaining_services))
                    parallel_groups.append([service])
                    remaining_services.remove(service)
        
        return parallel_groups
    
    async def _determine_critical_path(self, model: Dict[str, Any], 
                                     services_to_recover: List[str]) -> List[str]:
        """Determine the critical path for recovery."""
        # Start with services that have no dependents within the recovery set
        leaf_services = []
        for service in services_to_recover:
            has_dependent_in_set = False
            for dependent in model["services"].get(service, {}).get("dependents", []):
                if dependent in services_to_recover:
                    has_dependent_in_set = True
                    break
            
            if not has_dependent_in_set:
                leaf_services.append(service)
        
        # For each leaf service, find the longest path to a root service
        longest_path = []
        
        for leaf in leaf_services:
            path = await self._find_longest_path(model, leaf, services_to_recover)
            if len(path) > len(longest_path):
                longest_path = path
        
        return longest_path
    
    async def _find_longest_path(self, model: Dict[str, Any], 
                               service: str, 
                               services_to_recover: List[str]) -> List[str]:
        """Find the longest path from a service to a root service."""
        # Dynamic programming approach
        paths = {service: [service]}
        queue = [service]
        
        while queue:
            current = queue.pop(0)
            current_path = paths[current]
            
            for dep in model["services"].get(current, {}).get("dependencies", []):
                if dep in services_to_recover:
                    if dep not in paths or len(current_path) + 1 > len(paths[dep]):
                        new_path = current_path + [dep]
                        paths[dep] = new_path
                        queue.append(dep)
        
        # Find the longest path
        longest_path = []
        for path in paths.values():
            if len(path) > len(longest_path):
                longest_path = path
        
        return longest_path
    
    async def _calculate_simulation_metrics(self, model: Dict[str, Any],
                                         failed_services: List[str],
                                         affected_services: Dict[str, ImpactLevelEnum],
                                         cascade_path: List[List[str]],
                                         recovery_plan: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate metrics for the simulation."""
        # Count services by impact level
        impact_counts = {
            "critical": 0,
            "degraded": 0,
            "minimal": 0
        }
        
        for service, impact in affected_services.items():
            if impact == ImpactLevelEnum.CRITICAL:
                impact_counts["critical"] += 1
            elif impact == ImpactLevelEnum.DEGRADED:
                impact_counts["degraded"] += 1
            elif impact == ImpactLevelEnum.MINIMAL:
                impact_counts["minimal"] += 1
        
        # Calculate cascade metrics
        cascade_metrics = {
            "depth": len(cascade_path),
            "width": max(len(level) for level in cascade_path) if cascade_path else 0,
            "total_affected": len(affected_services)
        }
        
        # Calculate recovery metrics
        recovery_metrics = {
            "total_services_to_recover": len(recovery_plan["services"]),
            "parallel_groups": len(recovery_plan["parallel_groups"]),
            "critical_path_length": len(recovery_plan["critical_path"]),
            "estimated_total_time": recovery_plan["estimated_total_time"]
        }
        
        # Calculate criticality metrics
        criticality_metrics = {
            "avg_criticality_failed": sum(model["criticality"].get(service, 0.5) for service in failed_services) / len(failed_services) if failed_services else 0,
            "avg_criticality_affected": sum(model["criticality"].get(service, 0.5) for service in affected_services) / len(affected_services) if affected_services else 0,
            "max_criticality_failed": max(model["criticality"].get(service, 0.5) for service in failed_services) if failed_services else 0,
            "max_criticality_affected": max(model["criticality"].get(service, 0.5) for service in affected_services) if affected_services else 0
        }
        
        # Calculate overall impact score
        impact_score = (
            len(failed_services) * 1.0 +
            impact_counts["critical"] * 0.8 +
            impact_counts["degraded"] * 0.4 +
            impact_counts["minimal"] * 0.1
        ) * (criticality_metrics["avg_criticality_failed"] + 0.5)
        
        return {
            "impact_counts": impact_counts,
            "cascade_metrics": cascade_metrics,
            "recovery_metrics": recovery_metrics,
            "criticality_metrics": criticality_metrics,
            "impact_score": impact_score,
            "total_affected_services": len(affected_services),
            "total_failed_services": len(failed_services)
        }
    
    async def simulate_cascade_failure(self, simulation_model: Dict[str, Any],
                                    initial_failure: str) -> SimulationResult:
        """Simulate cascading failures starting from an initial service."""
        return await self.simulate_service_failure(
            simulation_model=simulation_model,
            failed_services=[initial_failure],
            scenario_name=f"Cascade_{initial_failure}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
    
    async def generate_simulation_report(self, simulation_result: SimulationResult) -> Dict[str, Any]:
        """Generate a detailed report from simulation results."""
        # Basic information
        report = {
            "scenario_name": simulation_result.scenario_name,
            "simulation_time": simulation_result.simulation_time.isoformat(),
            "failed_services": simulation_result.failed_services,
            "summary": {
                "total_failed": len(simulation_result.failed_services),
                "total_affected": len(simulation_result.affected_services),
                "cascade_depth": len(simulation_result.cascade_path),
                "estimated_recovery_time": simulation_result.recovery_plan["estimated_total_time"],
                "impact_score": simulation_result.metrics.get("impact_score", 0)
            }
        }
        
        # Impact analysis
        impact_analysis = {
            "critical_impact": [],
            "degraded_impact": [],
            "minimal_impact": []
        }
        
        for service, impact in simulation_result.affected_services.items():
            if impact == ImpactLevelEnum.CRITICAL:
                impact_analysis["critical_impact"].append(service)
            elif impact == ImpactLevelEnum.DEGRADED:
                impact_analysis["degraded_impact"].append(service)
            elif impact == ImpactLevelEnum.MINIMAL:
                impact_analysis["minimal_impact"].append(service)
        
        report["impact_analysis"] = impact_analysis
        
        # Cascade path analysis
        cascade_analysis = []
        for i, level in enumerate(simulation_result.cascade_path):
            cascade_analysis.append({
                "level": i,
                "services": level,
                "count": len(level)
            })
        
        report["cascade_analysis"] = cascade_analysis
        
        # Recovery plan analysis
        recovery_analysis = {
            "recovery_order": simulation_result.recovery_plan["services"],
            "parallel_groups": [
                {
                    "group": i + 1,
                    "services": group,
                    "count": len(group)
                }
                for i, group in enumerate(simulation_result.recovery_plan["parallel_groups"])
            ],
            "critical_path": simulation_result.recovery_plan["critical_path"],
            "service_recovery_times": simulation_result.recovery_plan.get("service_recovery_times", {})
        }
        
        report["recovery_analysis"] = recovery_analysis
        
        # Metrics analysis
        report["metrics"] = simulation_result.metrics
        
        # Recommendations
        recommendations = await self._generate_recommendations(simulation_result)
        report["recommendations"] = recommendations
        
        return report
    
    async def _generate_recommendations(self, simulation_result: SimulationResult) -> List[Dict[str, Any]]:
        """Generate recommendations based on simulation results."""
        recommendations = []
        
        # Check for critical services with high impact
        critical_services = []
        for service in simulation_result.failed_services:
            # Get service criticality
            criticality = self.dependency_manager._service_criticality.get(service, 0.5)
            if criticality > 0.7:
                critical_services.append(service)
        
        if critical_services:
            recommendations.append({
                "type": "critical_service_protection",
                "priority": "high",
                "description": f"Implement additional protection for critical services: {', '.join(critical_services)}",
                "services": critical_services
            })
        
        # Check for services with many dependents (potential bottlenecks)
        bottlenecks = []
        for service in simulation_result.failed_services:
            affected_count = 0
            for level in simulation_result.cascade_path[1:]:  # Skip the first level (initial failures)
                affected_count += len(level)
            
            if affected_count > 2:
                bottlenecks.append(service)
        
        if bottlenecks:
            recommendations.append({
                "type": "bottleneck_mitigation",
                "priority": "high",
                "description": f"Mitigate bottlenecks by reducing dependencies on: {', '.join(bottlenecks)}",
                "services": bottlenecks
            })
        
        # Check for deep cascade paths
        if len(simulation_result.cascade_path) > 3:
            recommendations.append({
                "type": "cascade_prevention",
                "priority": "medium",
                "description": "Implement cascade prevention by breaking dependency chains",
                "details": f"Cascade depth of {len(simulation_result.cascade_path)} levels detected"
            })
        
        # Check for long recovery times
        if simulation_result.recovery_plan["estimated_total_time"] > 300:  # More than 5 minutes
            recommendations.append({
                "type": "recovery_optimization",
                "priority": "medium",
                "description": "Optimize recovery process to reduce downtime",
                "details": f"Estimated recovery time: {simulation_result.recovery_plan['estimated_total_time']:.1f} seconds"
            })
        
        # Check for hard dependencies that could be downgraded
        hard_dependencies = []
        for service, impact in simulation_result.affected_services.items():
            if impact == ImpactLevelEnum.CRITICAL:
                # This service was critically affected, check its dependencies
                for failed in simulation_result.failed_services:
                    relation = await self.dependency_manager.get_dependency_relation(service, failed)
                    if relation and relation.dependency_type == DependencyTypeEnum.HARD:
                        hard_dependencies.append({
                            "dependent": service,
                            "dependency": failed
                        })
        
        if hard_dependencies:
            recommendations.append({
                "type": "dependency_downgrade",
                "priority": "medium",
                "description": "Consider downgrading hard dependencies to soft dependencies",
                "dependencies": hard_dependencies[:3]  # Limit to top 3
            })
        
        return recommendations
    
    async def compare_scenarios(self, scenario_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Compare multiple simulation scenarios."""
        if not scenario_results:
            return {"error": "No scenarios provided"}
        
        # Basic comparison information
        comparison = {
            "scenarios": [result["scenario_name"] for result in scenario_results],
            "timestamp": datetime.now().isoformat(),
            "metrics_comparison": {},
            "impact_comparison": {},
            "recovery_comparison": {}
        }
        
        # Compare metrics
        metrics_to_compare = [
            "total_affected_services",
            "total_failed_services",
            "impact_score"
        ]
        
        for metric in metrics_to_compare:
            comparison["metrics_comparison"][metric] = {
                result["scenario_name"]: result["metrics"].get(metric, 0)
                for result in scenario_results
            }
        
        # Compare impact levels
        for result in scenario_results:
            scenario_name = result["scenario_name"]
            comparison["impact_comparison"][scenario_name] = {
                "critical": len(result.get("impact_analysis", {}).get("critical_impact", [])),
                "degraded": len(result.get("impact_analysis", {}).get("degraded_impact", [])),
                "minimal": len(result.get("impact_analysis", {}).get("minimal_impact", []))
            }
        
        # Compare recovery plans
        for result in scenario_results:
            scenario_name = result["scenario_name"]
            recovery_plan = result.get("recovery_analysis", {})
            comparison["recovery_comparison"][scenario_name] = {
                "recovery_time": result.get("summary", {}).get("estimated_recovery_time", 0),
                "services_to_recover": len(recovery_plan.get("recovery_order", [])),
                "parallel_groups": len(recovery_plan.get("parallel_groups", [])),
                "critical_path_length": len(recovery_plan.get("critical_path", []))
            }
        
        # Find the best and worst scenarios
        if metrics_to_compare:
            # Best scenario has lowest impact score
            impact_scores = {
                result["scenario_name"]: result["metrics"].get("impact_score", float('inf'))
                for result in scenario_results
            }
            
            best_scenario = min(impact_scores.items(), key=lambda x: x[1])[0]
            worst_scenario = max(impact_scores.items(), key=lambda x: x[1])[0]
            
            comparison["analysis"] = {
                "best_scenario": best_scenario,
                "worst_scenario": worst_scenario,
                "impact_difference_percent": (
                    (impact_scores[worst_scenario] - impact_scores[best_scenario]) / 
                    impact_scores[best_scenario] * 100
                ) if impact_scores[best_scenario] > 0 else 0
            }
        
        return comparison
    
    async def get_all_simulation_results(self) -> Dict[str, SimulationResult]:
        """Get all stored simulation results."""
        return self.simulation_results.copy()
    
    async def get_simulation_result(self, scenario_name: str) -> Optional[SimulationResult]:
        """Get a specific simulation result."""
        return self.simulation_results.get(scenario_name)
    
    async def delete_simulation_result(self, scenario_name: str) -> bool:
        """Delete a simulation result."""
        if scenario_name in self.simulation_results:
            del self.simulation_results[scenario_name]
            await self._save_simulation_results()
            return True
        return False