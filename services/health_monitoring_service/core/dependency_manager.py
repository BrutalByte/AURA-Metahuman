"""
Service Dependency Manager - Advanced dependency management and impact analysis.

Manages service dependency graphs, provides dependency-aware recovery ordering,
and implements graceful degradation for dependent services.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Set, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum

from .interfaces import ServiceStatusEnum, FailureContext, FailureTypeEnum
from .service_registry import ServiceRegistry

logger = logging.getLogger(__name__)


class DependencyTypeEnum(Enum):
    """Types of service dependencies."""
    HARD = "hard"  # Service cannot function without this dependency
    SOFT = "soft"  # Service can function with reduced capability
    OPTIONAL = "optional"  # Service can function normally without this dependency


class ImpactLevelEnum(Enum):
    """Levels of impact from service failures."""
    CRITICAL = "critical"  # Complete service failure
    DEGRADED = "degraded"  # Reduced functionality
    MINIMAL = "minimal"  # Minor impact
    NONE = "none"  # No impact


@dataclass
class DependencyRelation:
    """Represents a dependency relationship between services."""
    dependent: str  # Service that depends on another
    dependency: str  # Service being depended upon
    dependency_type: DependencyTypeEnum
    criticality: float  # 0.0 to 1.0, how critical this dependency is
    fallback_strategy: Optional[str] = None  # Strategy when dependency fails
    timeout_seconds: Optional[float] = None  # Timeout for dependency calls


@dataclass
class ImpactAnalysis:
    """Analysis of service failure impact."""
    failed_service: str
    directly_affected: List[str]
    indirectly_affected: List[str]
    cascade_risk: float  # 0.0 to 1.0, risk of cascading failure
    recovery_priority: int  # Lower number = higher priority
    estimated_recovery_time: float  # Seconds
    impact_level: ImpactLevelEnum


@dataclass
class RecoveryPlan:
    """Recovery plan with dependency-aware ordering."""
    services: List[str]  # Services to recover in order
    parallel_groups: List[List[str]]  # Services that can be recovered in parallel
    estimated_total_time: float  # Total estimated recovery time
    critical_path: List[str]  # Critical path for recovery
    fallback_options: Dict[str, List[str]]  # Fallback options per service


class DependencyManager:
    """Advanced service dependency management."""
    
    def __init__(self, service_registry: ServiceRegistry):
        self.service_registry = service_registry
        self.logger = logging.getLogger(__name__)
        
        # Enhanced dependency tracking
        self._dependency_relations: Dict[Tuple[str, str], DependencyRelation] = {}
        self._enhanced_dependency_relations: Dict[Tuple[str, str], Any] = {}
        self._service_criticality: Dict[str, float] = {}
        self._cascade_history: Dict[str, List[datetime]] = {}
        
        # Configuration
        self.cascade_threshold = 0.7  # Threshold for cascade failure risk
        self.max_parallel_recoveries = 3  # Max services to recover in parallel
        self.dependency_timeout = 30.0  # Default dependency timeout
    
    async def initialize(self) -> None:
        """Initialize the dependency manager."""
        self.logger.info("Initializing Dependency Manager...")
        
        # Load dependency configurations
        await self._load_dependency_configurations()
        
        # Calculate service criticality scores
        await self._calculate_service_criticality()
        
        self.logger.info("Dependency Manager initialized")
    
    async def _load_dependency_configurations(self) -> None:
        """Load dependency configurations from service registry."""
        services = await self.service_registry.get_all_services()
        
        for service_name, service_info in services.items():
            # Set default criticality
            self._service_criticality[service_name] = service_info.config.metadata.get(
                "criticality", 0.5
            )
            
            # Create dependency relations
            for dep_name in service_info.config.dependencies:
                relation = DependencyRelation(
                    dependent=service_name,
                    dependency=dep_name,
                    dependency_type=DependencyTypeEnum.HARD,  # Default to hard dependency
                    criticality=0.8,  # Default criticality
                    timeout_seconds=self.dependency_timeout
                )
                
                self._dependency_relations[(service_name, dep_name)] = relation
                
                # Also create enhanced relation
                from .enhanced_dependency_models import EnhancedDependencyRelation
                enhanced_relation = EnhancedDependencyRelation.from_dependency_relation(relation)
                self._enhanced_dependency_relations[(service_name, dep_name)] = enhanced_relation
    
    async def _calculate_service_criticality(self) -> None:
        """Calculate criticality scores for all services."""
        services = await self.service_registry.get_all_services()
        
        for service_name in services:
            # Base criticality from configuration
            base_criticality = self._service_criticality.get(service_name, 0.5)
            
            # Increase criticality based on number of dependents
            dependents = await self.service_registry.get_dependents(service_name)
            dependent_factor = min(len(dependents) * 0.1, 0.4)
            
            # Increase criticality if service is marked as critical
            service_info = services[service_name]
            if service_info.config.critical:
                base_criticality += 0.3
            
            # Final criticality score
            final_criticality = min(base_criticality + dependent_factor, 1.0)
            self._service_criticality[service_name] = final_criticality
            
            self.logger.debug(f"Service {service_name} criticality: {final_criticality:.2f}")
    
    async def analyze_failure_impact(self, failed_service: str, 
                                   failure_context: FailureContext) -> ImpactAnalysis:
        """Analyze the impact of a service failure on the system."""
        
        # Get directly affected services
        directly_affected = list(await self.service_registry.get_dependents(failed_service))
        
        # Get indirectly affected services
        indirectly_affected = []
        for dependent in directly_affected:
            indirect = await self.service_registry.get_dependents(dependent)
            for service in indirect:
                if service not in directly_affected and service != failed_service:
                    indirectly_affected.append(service)
        
        indirectly_affected = list(set(indirectly_affected))
        
        # Calculate cascade risk
        cascade_risk = await self._calculate_cascade_risk(
            failed_service, directly_affected, indirectly_affected
        )
        
        # Determine recovery priority
        recovery_priority = await self._calculate_recovery_priority(
            failed_service, len(directly_affected), len(indirectly_affected)
        )
        
        # Estimate recovery time
        estimated_recovery_time = await self._estimate_recovery_time(
            failed_service, failure_context
        )
        
        # Determine impact level
        impact_level = await self._determine_impact_level(
            failed_service, directly_affected, indirectly_affected, cascade_risk
        )
        
        return ImpactAnalysis(
            failed_service=failed_service,
            directly_affected=directly_affected,
            indirectly_affected=indirectly_affected,
            cascade_risk=cascade_risk,
            recovery_priority=recovery_priority,
            estimated_recovery_time=estimated_recovery_time,
            impact_level=impact_level
        )
    
    async def create_recovery_plan(self, failed_services: List[str]) -> RecoveryPlan:
        """Create a dependency-aware recovery plan for multiple failed services."""
        
        # Get recovery order from service registry
        recovery_order = await self.service_registry.get_recovery_order(failed_services)
        
        # Create parallel recovery groups
        parallel_groups = await self._create_parallel_groups(recovery_order)
        
        # Calculate critical path
        critical_path = await self._calculate_critical_path(failed_services)
        
        # Estimate total recovery time
        estimated_total_time = await self._estimate_total_recovery_time(parallel_groups)
        
        # Generate fallback options
        fallback_options = await self._generate_fallback_options(failed_services)
        
        return RecoveryPlan(
            services=recovery_order,
            parallel_groups=parallel_groups,
            estimated_total_time=estimated_total_time,
            critical_path=critical_path,
            fallback_options=fallback_options
        )
    
    async def _create_parallel_groups(self, recovery_order: List[str]) -> List[List[str]]:
        """Create groups of services that can be recovered in parallel."""
        parallel_groups = []
        remaining_services = set(recovery_order)
        
        while remaining_services:
            current_group = []
            services_to_remove = set()
            
            for service in remaining_services:
                # Check if all dependencies of this service are already recovered
                dependencies = await self.service_registry.get_dependencies(service)
                unrecovered_deps = dependencies & remaining_services
                
                if not unrecovered_deps and len(current_group) < self.max_parallel_recoveries:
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
    
    async def _calculate_critical_path(self, failed_services: List[str]) -> List[str]:
        """Calculate the critical path for recovery."""
        # Find the service with the highest impact and longest recovery time
        critical_path = []
        
        for service in failed_services:
            failure_context = FailureContext(
                service_name=service,
                failure_type=FailureTypeEnum.INFRASTRUCTURE,
                failure_count=1,
                last_success=datetime.now() - timedelta(minutes=5),
                error_details="Service failure"
            )
            
            impact = await self.analyze_failure_impact(service, failure_context)
            
            # Services with high impact and many dependents are on critical path
            if (impact.impact_level in [ImpactLevelEnum.CRITICAL, ImpactLevelEnum.DEGRADED] or
                len(impact.directly_affected) > 2):
                critical_path.append(service)
        
        # Sort by recovery priority
        critical_path.sort(key=lambda s: self._service_criticality.get(s, 0.5), reverse=True)
        
        return critical_path
    
    async def _estimate_total_recovery_time(self, parallel_groups: List[List[str]]) -> float:
        """Estimate total recovery time for parallel groups."""
        total_time = 0.0
        
        for group in parallel_groups:
            # For parallel group, time is the maximum time of any service in the group
            group_times = []
            for service in group:
                failure_context = FailureContext(
                    service_name=service,
                    failure_type=FailureTypeEnum.INFRASTRUCTURE,
                    failure_count=1,
                    last_success=datetime.now() - timedelta(minutes=5),
                    error_details="Service failure"
                )
                recovery_time = await self._estimate_recovery_time(service, failure_context)
                group_times.append(recovery_time)
            
            total_time += max(group_times) if group_times else 0.0
        
        return total_time
    
    async def _generate_fallback_options(self, failed_services: List[str]) -> Dict[str, List[str]]:
        """Generate fallback options for each failed service."""
        fallback_options = {}
        
        for service in failed_services:
            options = []
            
            # Check for backup services or alternative implementations
            service_info = (await self.service_registry.get_all_services()).get(service)
            if service_info:
                metadata = service_info.config.metadata
                
                # Look for backup services
                if "backup_services" in metadata:
                    options.extend(metadata["backup_services"])
                
                # Look for alternative implementations
                if "alternatives" in metadata:
                    options.extend(metadata["alternatives"])
                
                # Default fallback strategies
                if not options:
                    if service_info.config.critical:
                        options.append("graceful_degradation")
                    else:
                        options.extend(["graceful_degradation", "service_bypass"])
            
            fallback_options[service] = options
        
        return fallback_options
    
    async def _calculate_cascade_risk(self, failed_service: str, 
                                    directly_affected: List[str], 
                                    indirectly_affected: List[str]) -> float:
        """Calculate the risk of cascading failure."""
        
        # Base risk from service criticality
        base_risk = self._service_criticality.get(failed_service, 0.5)
        
        # Increase risk based on number of affected services
        affected_factor = min((len(directly_affected) + len(indirectly_affected)) * 0.1, 0.4)
        
        # Increase risk based on historical cascade events
        history_factor = 0.0
        if failed_service in self._cascade_history:
            recent_cascades = [
                event for event in self._cascade_history[failed_service]
                if event > datetime.now() - timedelta(hours=24)
            ]
            history_factor = min(len(recent_cascades) * 0.1, 0.3)
        
        # Calculate final cascade risk
        cascade_risk = min(base_risk + affected_factor + history_factor, 1.0)
        
        return cascade_risk
    
    async def _calculate_recovery_priority(self, failed_service: str, 
                                         direct_impact: int, 
                                         indirect_impact: int) -> int:
        """Calculate recovery priority (lower number = higher priority)."""
        
        # Base priority from service criticality (invert so higher criticality = lower priority number)
        base_priority = int((1.0 - self._service_criticality.get(failed_service, 0.5)) * 100)
        
        # Adjust based on impact
        impact_adjustment = -(direct_impact * 10 + indirect_impact * 5)
        
        # Ensure priority is positive
        priority = max(base_priority + impact_adjustment, 1)
        
        return priority
    
    async def _estimate_recovery_time(self, service: str, 
                                    failure_context: FailureContext) -> float:
        """Estimate recovery time for a service."""
        
        # Base recovery time based on service type and failure type
        base_times = {
            FailureTypeEnum.TRANSIENT: 30.0,
            FailureTypeEnum.RESOURCE: 90.0,
            FailureTypeEnum.CONFIGURATION: 120.0,
            FailureTypeEnum.INFRASTRUCTURE: 180.0,
            FailureTypeEnum.DISTRIBUTED: 300.0
        }
        
        base_time = base_times.get(failure_context.failure_type, 60.0)
        
        # Adjust based on service complexity (number of dependencies)
        dependencies = await self.service_registry.get_dependencies(service)
        complexity_factor = 1.0 + (len(dependencies) * 0.2)
        
        # Adjust based on failure history
        history_factor = 1.0 + (failure_context.failure_count * 0.1)
        
        estimated_time = base_time * complexity_factor * history_factor
        
        return estimated_time
    
    async def _determine_impact_level(self, failed_service: str, 
                                    directly_affected: List[str], 
                                    indirectly_affected: List[str], 
                                    cascade_risk: float) -> ImpactLevelEnum:
        """Determine the impact level of a service failure."""
        
        service_criticality = self._service_criticality.get(failed_service, 0.5)
        total_affected = len(directly_affected) + len(indirectly_affected)
        
        # Critical impact
        if (service_criticality > 0.8 or 
            total_affected > 5 or 
            cascade_risk > self.cascade_threshold):
            return ImpactLevelEnum.CRITICAL
        
        # Degraded impact
        if (service_criticality > 0.5 or 
            total_affected > 2 or 
            cascade_risk > 0.4):
            return ImpactLevelEnum.DEGRADED
        
        # Minimal impact
        if total_affected > 0 or service_criticality > 0.2:
            return ImpactLevelEnum.MINIMAL
        
        # No impact
        return ImpactLevelEnum.NONE
    
    async def enable_graceful_degradation(self, service: str, 
                                        dependent_services: List[str]) -> Dict[str, Any]:
        """Enable graceful degradation for dependent services."""
        
        degradation_results = {}
        
        for dependent in dependent_services:
            # Check if there's a specific degradation strategy
            relation_key = (dependent, service)
            if relation_key in self._dependency_relations:
                relation = self._dependency_relations[relation_key]
                
                if relation.dependency_type == DependencyTypeEnum.SOFT:
                    # Soft dependency - can continue with reduced functionality
                    degradation_results[dependent] = {
                        "status": "degraded",
                        "strategy": "reduced_functionality",
                        "fallback": relation.fallback_strategy
                    }
                elif relation.dependency_type == DependencyTypeEnum.OPTIONAL:
                    # Optional dependency - can continue normally
                    degradation_results[dependent] = {
                        "status": "normal",
                        "strategy": "continue_without_dependency",
                        "fallback": None
                    }
                else:
                    # Hard dependency - requires fallback or shutdown
                    degradation_results[dependent] = {
                        "status": "failed",
                        "strategy": "requires_fallback",
                        "fallback": relation.fallback_strategy or "graceful_shutdown"
                    }
            else:
                # Default degradation strategy
                degradation_results[dependent] = {
                    "status": "degraded",
                    "strategy": "default_degradation",
                    "fallback": "reduced_functionality"
                }
        
        self.logger.info(f"Enabled graceful degradation for {len(dependent_services)} services "
                        f"due to {service} failure")
        
        return degradation_results
    
    async def record_cascade_event(self, failed_service: str) -> None:
        """Record a cascade failure event for analysis."""
        if failed_service not in self._cascade_history:
            self._cascade_history[failed_service] = []
        
        self._cascade_history[failed_service].append(datetime.now())
        
        # Keep only recent history (last 7 days)
        cutoff_time = datetime.now() - timedelta(days=7)
        self._cascade_history[failed_service] = [
            event for event in self._cascade_history[failed_service]
            if event > cutoff_time
        ]
    
    async def get_dependency_health_status(self, service: str) -> Dict[str, Any]:
        """Get health status of all dependencies for a service."""
        dependencies = await self.service_registry.get_dependencies(service)
        services = await self.service_registry.get_all_services()
        
        dependency_status = {}
        
        for dep in dependencies:
            if dep in services:
                service_info = services[dep]
                relation_key = (service, dep)
                relation = self._dependency_relations.get(relation_key)
                
                dependency_status[dep] = {
                    "status": service_info.status.value,
                    "last_check": service_info.last_check.isoformat() if service_info.last_check else None,
                    "dependency_type": relation.dependency_type.value if relation else "hard",
                    "criticality": relation.criticality if relation else 0.8,
                    "consecutive_failures": service_info.consecutive_failures,
                    "recovery_in_progress": service_info.recovery_in_progress
                }
        
        return dependency_status
    
    async def validate_dependency_graph(self) -> List[str]:
        """Validate the dependency graph and return any issues."""
        issues = []
        
        # Use service registry validation
        registry_issues = await self.service_registry.validate_configuration()
        issues.extend(registry_issues)
        
        # Additional dependency-specific validations
        for (dependent, dependency), relation in self._dependency_relations.items():
            # Check for invalid criticality values
            if not 0.0 <= relation.criticality <= 1.0:
                issues.append(f"Invalid criticality {relation.criticality} for dependency "
                            f"{dependent} -> {dependency}")
            
            # Check for missing fallback strategies for critical dependencies
            if (relation.dependency_type == DependencyTypeEnum.HARD and 
                relation.criticality > 0.8 and 
                not relation.fallback_strategy):
                issues.append(f"Missing fallback strategy for critical dependency "
                            f"{dependent} -> {dependency}")
        
        return issues
    
    async def get_dependency_statistics(self) -> Dict[str, Any]:
        """Get statistics about the dependency graph."""
        services = await self.service_registry.get_all_services()
        
        total_services = len(services)
        total_dependencies = len(self._dependency_relations)
        
        # Calculate dependency types distribution
        dependency_types = {}
        for relation in self._dependency_relations.values():
            dep_type = relation.dependency_type.value
            dependency_types[dep_type] = dependency_types.get(dep_type, 0) + 1
        
        # Calculate criticality distribution
        criticality_ranges = {"low": 0, "medium": 0, "high": 0}
        for criticality in self._service_criticality.values():
            if criticality < 0.3:
                criticality_ranges["low"] += 1
            elif criticality < 0.7:
                criticality_ranges["medium"] += 1
            else:
                criticality_ranges["high"] += 1
        
        # Calculate cascade risk statistics
        cascade_events = sum(len(events) for events in self._cascade_history.values())
        
        return {
            "total_services": total_services,
            "total_dependencies": total_dependencies,
            "average_dependencies_per_service": total_dependencies / total_services if total_services > 0 else 0,
            "dependency_types": dependency_types,
            "criticality_distribution": criticality_ranges,
            "cascade_events_last_7_days": cascade_events,
            "services_with_cascade_history": len(self._cascade_history)
        }
    
    # Dynamic Configuration Methods
    
    async def get_dependency_relation(self, dependent: str, dependency: str) -> Optional[Any]:
        """
        Get a dependency relation between two services.
        
        Args:
            dependent: The service that depends on another
            dependency: The service being depended upon
            
        Returns:
            EnhancedDependencyRelation if it exists, None otherwise
        """
        # Import locally to avoid circular import
        from .enhanced_dependency_models import EnhancedDependencyRelation
        
        relation_key = (dependent, dependency)
        
        # First check enhanced relations
        if relation_key in self._enhanced_dependency_relations:
            return self._enhanced_dependency_relations[relation_key]
        
        # Check basic relations and convert if found
        if relation_key in self._dependency_relations:
            basic_relation = self._dependency_relations[relation_key]
            enhanced_relation = EnhancedDependencyRelation.from_dependency_relation(basic_relation)
            
            # Store the enhanced relation for future use
            self._enhanced_dependency_relations[relation_key] = enhanced_relation
            
            return enhanced_relation
        
        return None
    
    async def update_dependency_relation(self, dependent: str, dependency: str,
                                       relation_type: DependencyTypeEnum,
                                       criticality: float,
                                       fallback_strategy: Optional[str] = None,
                                       timeout_seconds: Optional[float] = None) -> bool:
        """
        Update an existing dependency relation.
        
        Args:
            dependent: The service that depends on another
            dependency: The service being depended upon
            relation_type: Type of dependency (HARD, SOFT, OPTIONAL)
            criticality: Criticality level (0.0 to 1.0)
            fallback_strategy: Optional fallback strategy
            timeout_seconds: Optional timeout in seconds
            
        Returns:
            True if update was successful, False otherwise
        """
        try:
            # Validate inputs
            validation_errors = await self._validate_dependency_configuration(
                dependent, dependency, relation_type, criticality, fallback_strategy, timeout_seconds
            )
            if validation_errors:
                for error in validation_errors:
                    self.logger.error(error)
                return False
            
            relation_key = (dependent, dependency)
            
            # Check if relation exists
            existing_relation = await self.get_dependency_relation(dependent, dependency)
            if not existing_relation:
                self.logger.warning(f"Cannot update non-existent dependency: {dependent} -> {dependency}")
                return False
            
            # Import locally to avoid circular import
            from .enhanced_dependency_models import EnhancedDependencyRelation
            
            # Create updated relation
            updated_relation = EnhancedDependencyRelation(
                dependent=dependent,
                dependency=dependency,
                dependency_type=relation_type,
                criticality=criticality,
                fallback_strategy=fallback_strategy,
                timeout_seconds=timeout_seconds or self.dependency_timeout,
                observed_frequency=existing_relation.observed_frequency,
                confidence_level=existing_relation.confidence_level,
                last_updated=datetime.now(),
                suggested_changes=existing_relation.suggested_changes,
                interaction_history=existing_relation.interaction_history,
                avg_response_time=existing_relation.avg_response_time,
                failure_count=existing_relation.failure_count
            )
            
            # Update both relation stores
            self._enhanced_dependency_relations[relation_key] = updated_relation
            self._dependency_relations[relation_key] = DependencyRelation(
                dependent=dependent,
                dependency=dependency,
                dependency_type=relation_type,
                criticality=criticality,
                fallback_strategy=fallback_strategy,
                timeout_seconds=timeout_seconds or self.dependency_timeout
            )
            
            # Recalculate cascade risks and recovery priorities
            await self._recalculate_system_metrics()
            
            self.logger.info(f"Updated dependency relation: {dependent} -> {dependency} "
                           f"(type: {relation_type.value}, criticality: {criticality})")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error updating dependency relation {dependent} -> {dependency}: {e}", exc_info=True)
            return False
    
    async def add_dependency_relation(self, dependent: str, dependency: str,
                                    relation_type: DependencyTypeEnum,
                                    criticality: float,
                                    fallback_strategy: Optional[str] = None,
                                    timeout_seconds: Optional[float] = None) -> bool:
        """
        Add a new dependency relation.
        
        Args:
            dependent: The service that depends on another
            dependency: The service being depended upon
            relation_type: Type of dependency (HARD, SOFT, OPTIONAL)
            criticality: Criticality level (0.0 to 1.0)
            fallback_strategy: Optional fallback strategy
            timeout_seconds: Optional timeout in seconds
            
        Returns:
            True if addition was successful, False otherwise
        """
        try:
            # Validate inputs
            if not dependent or not dependency:
                self.logger.error("Dependent and dependency service names cannot be empty")
                return False
            
            if dependent == dependency:
                self.logger.error("Service cannot depend on itself")
                return False
            
            if not 0.0 <= criticality <= 1.0:
                self.logger.error(f"Criticality must be between 0.0 and 1.0, got {criticality}")
                return False
            
            if timeout_seconds is not None and timeout_seconds <= 0:
                self.logger.error(f"Timeout must be positive, got {timeout_seconds}")
                return False
            
            relation_key = (dependent, dependency)
            
            # Check if relation already exists
            if relation_key in self._dependency_relations or relation_key in self._enhanced_dependency_relations:
                self.logger.warning(f"Dependency relation already exists: {dependent} -> {dependency}")
                return False
            
            # Check for circular dependencies
            if await self._would_create_circular_dependency(dependent, dependency):
                self.logger.error(f"Adding dependency {dependent} -> {dependency} would create a circular dependency")
                return False
            
            # Import locally to avoid circular import
            from .enhanced_dependency_models import EnhancedDependencyRelation
            
            # Create new relations
            enhanced_relation = EnhancedDependencyRelation(
                dependent=dependent,
                dependency=dependency,
                dependency_type=relation_type,
                criticality=criticality,
                fallback_strategy=fallback_strategy,
                timeout_seconds=timeout_seconds or self.dependency_timeout,
                last_updated=datetime.now()
            )
            
            basic_relation = DependencyRelation(
                dependent=dependent,
                dependency=dependency,
                dependency_type=relation_type,
                criticality=criticality,
                fallback_strategy=fallback_strategy,
                timeout_seconds=timeout_seconds or self.dependency_timeout
            )
            
            # Add to both relation stores
            self._enhanced_dependency_relations[relation_key] = enhanced_relation
            self._dependency_relations[relation_key] = basic_relation
            
            # Recalculate cascade risks and recovery priorities
            await self._recalculate_system_metrics()
            
            self.logger.info(f"Added dependency relation: {dependent} -> {dependency} "
                           f"(type: {relation_type.value}, criticality: {criticality})")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error adding dependency relation {dependent} -> {dependency}: {e}", exc_info=True)
            return False
    
    async def remove_dependency_relation(self, dependent: str, dependency: str) -> bool:
        """
        Remove a dependency relation.
        
        Args:
            dependent: The service that depends on another
            dependency: The service being depended upon
            
        Returns:
            True if removal was successful, False otherwise
        """
        try:
            relation_key = (dependent, dependency)
            
            # Check if relation exists
            if (relation_key not in self._dependency_relations and 
                relation_key not in self._enhanced_dependency_relations):
                self.logger.warning(f"Cannot remove non-existent dependency: {dependent} -> {dependency}")
                return False
            
            # Remove from both stores
            if relation_key in self._enhanced_dependency_relations:
                del self._enhanced_dependency_relations[relation_key]
            
            if relation_key in self._dependency_relations:
                del self._dependency_relations[relation_key]
            
            # Recalculate cascade risks and recovery priorities
            await self._recalculate_system_metrics()
            
            self.logger.info(f"Removed dependency relation: {dependent} -> {dependency}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error removing dependency relation {dependent} -> {dependency}: {e}", exc_info=True)
            return False
    
    async def _recalculate_system_metrics(self) -> None:
        """
        Recalculate cascade risks and recovery priorities after configuration changes.
        This method ensures that system metrics remain accurate after dependency changes.
        """
        try:
            # Recalculate service criticality scores
            await self._calculate_service_criticality()
            
            # Update cascade risk calculations for all services
            services = await self.service_registry.get_all_services()
            
            for service_name in services:
                # Get dependents for this service
                dependents = list(await self.service_registry.get_dependents(service_name))
                
                if dependents:
                    # Calculate updated cascade risk
                    indirectly_affected = []
                    for dependent in dependents:
                        indirect = await self.service_registry.get_dependents(dependent)
                        for indirect_service in indirect:
                            if (indirect_service not in dependents and 
                                indirect_service != service_name and
                                indirect_service not in indirectly_affected):
                                indirectly_affected.append(indirect_service)
                    
                    # Update cascade risk for this service
                    cascade_risk = await self._calculate_cascade_risk(
                        service_name, dependents, indirectly_affected
                    )
                    
                    # Log significant changes in cascade risk
                    if cascade_risk > self.cascade_threshold:
                        self.logger.info(f"High cascade risk detected for {service_name}: {cascade_risk:.2f}")
            
            self.logger.debug("System metrics recalculated after dependency configuration change")
            
        except Exception as e:
            self.logger.error(f"Error recalculating system metrics: {e}", exc_info=True)
    
    async def _validate_dependency_configuration(self, dependent: str, dependency: str,
                                               relation_type: DependencyTypeEnum,
                                               criticality: float,
                                               fallback_strategy: Optional[str] = None,
                                               timeout_seconds: Optional[float] = None) -> List[str]:
        """
        Validate dependency configuration parameters.
        
        Args:
            dependent: The service that depends on another
            dependency: The service being depended upon
            relation_type: Type of dependency (HARD, SOFT, OPTIONAL)
            criticality: Criticality level (0.0 to 1.0)
            fallback_strategy: Optional fallback strategy
            timeout_seconds: Optional timeout in seconds
            
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        
        # Validate service names
        if not dependent or not dependent.strip():
            errors.append("Dependent service name cannot be empty")
        
        if not dependency or not dependency.strip():
            errors.append("Dependency service name cannot be empty")
        
        if dependent == dependency:
            errors.append("Service cannot depend on itself")
        
        # Validate criticality
        criticality_valid = True
        if not isinstance(criticality, (int, float)):
            errors.append(f"Criticality must be a number, got {type(criticality).__name__}")
            criticality_valid = False
        elif not 0.0 <= criticality <= 1.0:
            errors.append(f"Criticality must be between 0.0 and 1.0, got {criticality}")
        
        # Validate timeout
        if timeout_seconds is not None:
            if not isinstance(timeout_seconds, (int, float)):
                errors.append(f"Timeout must be a number, got {type(timeout_seconds).__name__}")
            elif timeout_seconds <= 0:
                errors.append(f"Timeout must be positive, got {timeout_seconds}")
        
        # Validate relation type
        relation_type_valid = True
        if not isinstance(relation_type, DependencyTypeEnum):
            errors.append(f"Relation type must be a DependencyTypeEnum, got {type(relation_type).__name__}")
            relation_type_valid = False
        
        # Validate fallback strategy for critical dependencies (only if types are valid)
        if (relation_type_valid and criticality_valid and
            relation_type == DependencyTypeEnum.HARD and 
            criticality > 0.8 and 
            not fallback_strategy):
            errors.append("Critical hard dependencies should have a fallback strategy")
        
        # Check if services exist in registry
        try:
            services = await self.service_registry.get_all_services()
            if dependent not in services:
                errors.append(f"Dependent service '{dependent}' not found in service registry")
            if dependency not in services:
                errors.append(f"Dependency service '{dependency}' not found in service registry")
        except Exception as e:
            errors.append(f"Error validating services in registry: {e}")
        
        return errors

    async def _would_create_circular_dependency(self, dependent: str, dependency: str) -> bool:
        """
        Check if adding a dependency would create a circular dependency.
        
        Args:
            dependent: The service that would depend on another
            dependency: The service that would be depended upon
            
        Returns:
            True if adding this dependency would create a cycle, False otherwise
        """
        try:
            # Build a temporary dependency graph including the proposed dependency
            dependency_graph = {}
            
            # Add existing dependencies
            for (dep_service, target_service), _ in self._dependency_relations.items():
                if dep_service not in dependency_graph:
                    dependency_graph[dep_service] = set()
                dependency_graph[dep_service].add(target_service)
            
            # Add the proposed dependency
            if dependent not in dependency_graph:
                dependency_graph[dependent] = set()
            dependency_graph[dependent].add(dependency)
            
            # Check for cycles using DFS
            def has_cycle_from(service: str, visited: Set[str], rec_stack: Set[str]) -> bool:
                visited.add(service)
                rec_stack.add(service)
                
                for neighbor in dependency_graph.get(service, set()):
                    if neighbor not in visited:
                        if has_cycle_from(neighbor, visited, rec_stack):
                            return True
                    elif neighbor in rec_stack:
                        return True
                
                rec_stack.remove(service)
                return False
            
            visited = set()
            for service in dependency_graph:
                if service not in visited:
                    if has_cycle_from(service, visited, set()):
                        return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Error checking for circular dependency: {e}", exc_info=True)
            # In case of error, be conservative and assume it would create a cycle
            return True