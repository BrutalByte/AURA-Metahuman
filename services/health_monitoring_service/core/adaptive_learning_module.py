"""
Adaptive Learning Module - Automatic dependency relationship learning.

Provides tools for monitoring actual service interactions, analyzing dependency patterns,
and suggesting improvements to the dependency model based on observed behavior.
"""

import logging
import json
import os
import uuid
from typing import Dict, List, Any, Optional, Tuple, Set
from datetime import datetime, timedelta
import math
import statistics

from .enhanced_dependency_models import (
    EnhancedDependencyRelation,
    DependencySuggestion
)
from .dependency_manager import (
    DependencyTypeEnum,
    ImpactLevelEnum
)
from .interfaces import (
    ServiceStatusEnum,
    FailureTypeEnum,
    IMetricsCollector
)


logger = logging.getLogger(__name__)


class AdaptiveLearningModule:
    """Module for learning and adapting dependency relationships."""
    
    def __init__(self, dependency_manager, metrics_collector: Optional[IMetricsCollector] = None):
        """Initialize the adaptive learning module."""
        self.dependency_manager = dependency_manager
        self.metrics_collector = metrics_collector
        self.logger = logging.getLogger(__name__)
        
        # Learning data
        self.observed_patterns = {}
        self.service_interactions = {}
        self.failure_correlations = {}
        self.dependency_suggestions = {}
        
        # Configuration
        self.observation_period_hours = 72
        self.suggestion_confidence_threshold = 0.7
        self.min_interaction_count = 10
        self.max_history_size = 1000
        self.learning_interval_minutes = 60
        self.last_learning_time = None
    
    async def initialize(self) -> None:
        """Initialize the adaptive learning module."""
        self.logger.info("Initializing Adaptive Learning Module...")
        
        # Load any saved learning data
        await self._load_learning_data()
        
        # Initialize service interaction tracking
        services = await self.dependency_manager.service_registry.get_all_services()
        for service_name in services:
            if service_name not in self.service_interactions:
                self.service_interactions[service_name] = {}
        
        self.logger.info("Adaptive Learning Module initialized")
    
    async def _load_learning_data(self) -> None:
        """Load saved learning data."""
        data_file = os.path.join("config", "adaptive_learning_data.json")
        
        try:
            if os.path.exists(data_file):
                with open(data_file, 'r') as f:
                    data = json.load(f)
                
                # Load observed patterns
                self.observed_patterns = data.get("observed_patterns", {})
                
                # Load service interactions
                self.service_interactions = data.get("service_interactions", {})
                
                # Load failure correlations
                self.failure_correlations = data.get("failure_correlations", {})
                
                # Load dependency suggestions
                suggestions_data = data.get("dependency_suggestions", {})
                for suggestion_id, suggestion_data in suggestions_data.items():
                    self.dependency_suggestions[suggestion_id] = DependencySuggestion(
                        suggestion_id=suggestion_id,
                        dependent=suggestion_data["dependent"],
                        dependency=suggestion_data["dependency"],
                        current_type=DependencyTypeEnum(suggestion_data["current_type"]) if suggestion_data["current_type"] else None,
                        suggested_type=DependencyTypeEnum(suggestion_data["suggested_type"]) if suggestion_data["suggested_type"] else None,
                        current_criticality=suggestion_data["current_criticality"],
                        suggested_criticality=suggestion_data["suggested_criticality"],
                        confidence=suggestion_data["confidence"],
                        evidence=suggestion_data["evidence"],
                        action=suggestion_data["action"],
                        status=suggestion_data["status"],
                        created_at=datetime.fromisoformat(suggestion_data["created_at"])
                    )
                
                self.logger.info(f"Loaded adaptive learning data with {len(self.observed_patterns)} patterns")
        except Exception as e:
            self.logger.error(f"Error loading adaptive learning data: {e}", exc_info=True)
    
    async def _save_learning_data(self) -> None:
        """Save learning data."""
        data_file = os.path.join("config", "adaptive_learning_data.json")
        
        try:
            os.makedirs(os.path.dirname(data_file), exist_ok=True)
            
            # Convert dependency suggestions to dictionaries
            suggestions_dict = {}
            for suggestion_id, suggestion in self.dependency_suggestions.items():
                suggestions_dict[suggestion_id] = {
                    "dependent": suggestion.dependent,
                    "dependency": suggestion.dependency,
                    "current_type": suggestion.current_type.value if suggestion.current_type else None,
                    "suggested_type": suggestion.suggested_type.value if suggestion.suggested_type else None,
                    "current_criticality": suggestion.current_criticality,
                    "suggested_criticality": suggestion.suggested_criticality,
                    "confidence": suggestion.confidence,
                    "evidence": suggestion.evidence,
                    "action": suggestion.action,
                    "status": suggestion.status,
                    "created_at": suggestion.created_at.isoformat()
                }
            
            data = {
                "observed_patterns": self.observed_patterns,
                "service_interactions": self.service_interactions,
                "failure_correlations": self.failure_correlations,
                "dependency_suggestions": suggestions_dict,
                "timestamp": datetime.now().isoformat()
            }
            
            with open(data_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            self.logger.info(f"Saved adaptive learning data with {len(self.observed_patterns)} patterns")
        except Exception as e:
            self.logger.error(f"Error saving adaptive learning data: {e}", exc_info=True)
    
    async def observe_service_interactions(self) -> None:
        """Observe and record service interaction patterns."""
        # Check if it's time to run learning
        if self.last_learning_time is None or (
            datetime.now() - self.last_learning_time > timedelta(minutes=self.learning_interval_minutes)
        ):
            await self.analyze_interaction_patterns()
            self.last_learning_time = datetime.now()
    
    async def record_service_interaction(self, source_service: str, target_service: str, 
                                      success: bool, response_time: Optional[float] = None) -> None:
        """Record an interaction between services."""
        # Initialize if needed
        if source_service not in self.service_interactions:
            self.service_interactions[source_service] = {}
        
        if target_service not in self.service_interactions[source_service]:
            self.service_interactions[source_service][target_service] = []
        
        # Record the interaction
        interaction = {
            "timestamp": datetime.now().isoformat(),
            "success": success,
            "response_time": response_time
        }
        
        self.service_interactions[source_service][target_service].append(interaction)
        
        # Limit history size
        if len(self.service_interactions[source_service][target_service]) > self.max_history_size:
            self.service_interactions[source_service][target_service] = (
                self.service_interactions[source_service][target_service][-self.max_history_size:]
            )
        
        # Update dependency relation metrics if it exists
        relation = await self.dependency_manager.get_dependency_relation(source_service, target_service)
        if relation:
            await self.dependency_manager.record_dependency_interaction(
                dependent=source_service,
                dependency=target_service,
                response_time=response_time,
                failure=not success
            )
    
    async def record_service_failure(self, service_name: str, failure_time: Optional[datetime] = None) -> None:
        """Record a service failure for correlation analysis."""
        if failure_time is None:
            failure_time = datetime.now()
        
        if service_name not in self.failure_correlations:
            self.failure_correlations[service_name] = []
        
        self.failure_correlations[service_name].append(failure_time.isoformat())
        
        # Limit history size
        if len(self.failure_correlations[service_name]) > self.max_history_size:
            self.failure_correlations[service_name] = (
                self.failure_correlations[service_name][-self.max_history_size:]
            )
    
    async def analyze_interaction_patterns(self) -> Dict[str, Any]:
        """Analyze service interaction patterns."""
        self.logger.info("Analyzing service interaction patterns...")
        
        # Get all services
        services = await self.dependency_manager.service_registry.get_all_services()
        service_names = list(services.keys())
        
        # Initialize pattern data
        patterns = {}
        
        # Analyze interactions for each service pair
        for source in service_names:
            if source not in self.service_interactions:
                continue
                
            for target in service_names:
                if target == source:
                    continue
                    
                if target not in self.service_interactions[source]:
                    continue
                
                # Get interactions
                interactions = self.service_interactions[source][target]
                
                # Skip if not enough data
                if len(interactions) < self.min_interaction_count:
                    continue
                
                # Calculate interaction frequency
                recent_interactions = [
                    interaction for interaction in interactions
                    if datetime.fromisoformat(interaction["timestamp"]) > 
                    datetime.now() - timedelta(hours=self.observation_period_hours)
                ]
                
                interaction_frequency = len(recent_interactions) / self.observation_period_hours
                
                # Calculate success rate
                success_count = sum(1 for interaction in recent_interactions if interaction["success"])
                success_rate = success_count / len(recent_interactions) if recent_interactions else 0
                
                # Calculate average response time
                response_times = [
                    interaction["response_time"] for interaction in recent_interactions
                    if interaction["response_time"] is not None
                ]
                
                avg_response_time = (
                    sum(response_times) / len(response_times) if response_times else None
                )
                
                # Store pattern data
                pattern_key = f"{source}:{target}"
                patterns[pattern_key] = {
                    "source": source,
                    "target": target,
                    "interaction_count": len(recent_interactions),
                    "interaction_frequency": interaction_frequency,
                    "success_rate": success_rate,
                    "avg_response_time": avg_response_time,
                    "last_interaction": interactions[-1]["timestamp"] if interactions else None
                }
        
        # Update observed patterns
        self.observed_patterns = patterns
        
        # Save learning data
        await self._save_learning_data()
        
        return patterns
    
    async def analyze_failure_patterns(self) -> Dict[str, Any]:
        """Analyze patterns in service failures."""
        self.logger.info("Analyzing service failure patterns...")
        
        # Get all services
        services = await self.dependency_manager.service_registry.get_all_services()
        service_names = list(services.keys())
        
        # Initialize failure pattern data
        failure_patterns = {}
        
        # Analyze failures for each service
        for service in service_names:
            if service not in self.failure_correlations:
                continue
                
            # Get failure timestamps
            failure_times = [
                datetime.fromisoformat(timestamp)
                for timestamp in self.failure_correlations[service]
                if datetime.fromisoformat(timestamp) > 
                datetime.now() - timedelta(hours=self.observation_period_hours)
            ]
            
            # Skip if not enough data
            if len(failure_times) < 3:
                continue
            
            # Calculate failure frequency
            failure_frequency = len(failure_times) / self.observation_period_hours
            
            # Calculate average time between failures
            time_between_failures = []
            for i in range(1, len(failure_times)):
                delta = (failure_times[i] - failure_times[i-1]).total_seconds()
                time_between_failures.append(delta)
            
            avg_time_between_failures = (
                sum(time_between_failures) / len(time_between_failures)
                if time_between_failures else None
            )
            
            # Look for correlated failures
            correlated_failures = {}
            for other_service in service_names:
                if other_service == service or other_service not in self.failure_correlations:
                    continue
                
                other_failure_times = [
                    datetime.fromisoformat(timestamp)
                    for timestamp in self.failure_correlations[other_service]
                    if datetime.fromisoformat(timestamp) > 
                    datetime.now() - timedelta(hours=self.observation_period_hours)
                ]
                
                # Skip if not enough data
                if len(other_failure_times) < 3:
                    continue
                
                # Check for failures that happen close together
                correlation_count = 0
                for failure_time in failure_times:
                    for other_time in other_failure_times:
                        # Check if failures happened within 5 minutes of each other
                        if abs((failure_time - other_time).total_seconds()) < 300:
                            correlation_count += 1
                            break
                
                correlation_ratio = correlation_count / len(failure_times)
                
                if correlation_ratio > 0.5:
                    correlated_failures[other_service] = correlation_ratio
            
            # Store failure pattern data
            failure_patterns[service] = {
                "failure_count": len(failure_times),
                "failure_frequency": failure_frequency,
                "avg_time_between_failures": avg_time_between_failures,
                "last_failure": failure_times[-1].isoformat() if failure_times else None,
                "correlated_failures": correlated_failures
            }
        
        return failure_patterns
    
    async def generate_dependency_suggestions(self) -> List[DependencySuggestion]:
        """Generate suggestions for dependency model improvements."""
        self.logger.info("Generating dependency suggestions...")
        
        # Analyze interaction patterns
        patterns = await self.analyze_interaction_patterns()
        
        # Analyze failure patterns
        failure_patterns = await self.analyze_failure_patterns()
        
        # Get current dependency relations
        current_relations = {}
        for (dependent, dependency), relation in self.dependency_manager._enhanced_dependency_relations.items():
            current_relations[f"{dependent}:{dependency}"] = relation
        
        # Generate suggestions
        suggestions = []
        
        # Check for missing dependencies
        for pattern_key, pattern in patterns.items():
            source = pattern["source"]
            target = pattern["target"]
            
            # Skip if dependency already exists
            if f"{source}:{target}" in current_relations:
                continue
            
            # Check if interaction frequency and success rate suggest a dependency
            if (pattern["interaction_frequency"] > 0.1 and  # More than once every 10 hours
                pattern["success_rate"] > 0.9 and  # High success rate
                pattern["interaction_count"] > self.min_interaction_count):  # Enough data
                
                # Calculate confidence based on interaction frequency and count
                confidence = min(
                    0.5 + (pattern["interaction_frequency"] * 2) + (pattern["interaction_count"] / 100),
                    0.95
                )
                
                # Only suggest if confidence exceeds threshold
                if confidence >= self.suggestion_confidence_threshold:
                    # Determine suggested dependency type based on interaction frequency
                    if pattern["interaction_frequency"] > 1.0:  # More than once per hour
                        suggested_type = DependencyTypeEnum.HARD
                        suggested_criticality = 0.7
                    elif pattern["interaction_frequency"] > 0.2:  # More than once every 5 hours
                        suggested_type = DependencyTypeEnum.SOFT
                        suggested_criticality = 0.5
                    else:
                        suggested_type = DependencyTypeEnum.OPTIONAL
                        suggested_criticality = 0.3
                    
                    # Create suggestion
                    suggestion = DependencySuggestion(
                        suggestion_id=str(uuid.uuid4()),
                        dependent=source,
                        dependency=target,
                        current_type=None,  # No current dependency
                        suggested_type=suggested_type,
                        current_criticality=None,  # No current dependency
                        suggested_criticality=suggested_criticality,
                        confidence=confidence,
                        evidence={
                            "interaction_count": pattern["interaction_count"],
                            "interaction_frequency": pattern["interaction_frequency"],
                            "success_rate": pattern["success_rate"],
                            "avg_response_time": pattern["avg_response_time"]
                        },
                        action="add"
                    )
                    
                    suggestions.append(suggestion)
                    self.dependency_suggestions[suggestion.suggestion_id] = suggestion
        
        # Check for dependencies that should be modified
        for pattern_key, pattern in patterns.items():
            source = pattern["source"]
            target = pattern["target"]
            relation_key = f"{source}:{target}"
            
            # Skip if dependency doesn't exist
            if relation_key not in current_relations:
                continue
            
            relation = current_relations[relation_key]
            
            # Check if dependency type should be upgraded
            if (relation.dependency_type == DependencyTypeEnum.OPTIONAL and
                pattern["interaction_frequency"] > 0.5 and  # More than once every 2 hours
                pattern["success_rate"] > 0.9):  # High success rate
                
                # Calculate confidence
                confidence = min(
                    0.6 + (pattern["interaction_frequency"] * 1.5) + (pattern["interaction_count"] / 200),
                    0.95
                )
                
                # Only suggest if confidence exceeds threshold
                if confidence >= self.suggestion_confidence_threshold:
                    # Create suggestion to upgrade to SOFT
                    suggestion = DependencySuggestion(
                        suggestion_id=str(uuid.uuid4()),
                        dependent=source,
                        dependency=target,
                        current_type=relation.dependency_type,
                        suggested_type=DependencyTypeEnum.SOFT,
                        current_criticality=relation.criticality,
                        suggested_criticality=min(relation.criticality + 0.2, 0.7),
                        confidence=confidence,
                        evidence={
                            "interaction_count": pattern["interaction_count"],
                            "interaction_frequency": pattern["interaction_frequency"],
                            "success_rate": pattern["success_rate"],
                            "current_type": relation.dependency_type.value
                        },
                        action="modify"
                    )
                    
                    suggestions.append(suggestion)
                    self.dependency_suggestions[suggestion.suggestion_id] = suggestion
            
            # Check if dependency type should be upgraded from SOFT to HARD
            elif (relation.dependency_type == DependencyTypeEnum.SOFT and
                  pattern["interaction_frequency"] > 1.0 and  # More than once per hour
                  pattern["success_rate"] > 0.95):  # Very high success rate
                
                # Calculate confidence
                confidence = min(
                    0.7 + (pattern["interaction_frequency"] * 1.0) + (pattern["interaction_count"] / 300),
                    0.95
                )
                
                # Only suggest if confidence exceeds threshold
                if confidence >= self.suggestion_confidence_threshold:
                    # Create suggestion to upgrade to HARD
                    suggestion = DependencySuggestion(
                        suggestion_id=str(uuid.uuid4()),
                        dependent=source,
                        dependency=target,
                        current_type=relation.dependency_type,
                        suggested_type=DependencyTypeEnum.HARD,
                        current_criticality=relation.criticality,
                        suggested_criticality=min(relation.criticality + 0.2, 0.9),
                        confidence=confidence,
                        evidence={
                            "interaction_count": pattern["interaction_count"],
                            "interaction_frequency": pattern["interaction_frequency"],
                            "success_rate": pattern["success_rate"],
                            "current_type": relation.dependency_type.value
                        },
                        action="modify"
                    )
                    
                    suggestions.append(suggestion)
                    self.dependency_suggestions[suggestion.suggestion_id] = suggestion
            
            # Check if dependency type should be downgraded
            elif (relation.dependency_type == DependencyTypeEnum.HARD and
                  pattern["interaction_frequency"] < 0.1):  # Less than once every 10 hours
                
                # Calculate confidence
                confidence = min(
                    0.6 + ((1.0 - pattern["interaction_frequency"]) * 0.5),
                    0.9
                )
                
                # Only suggest if confidence exceeds threshold
                if confidence >= self.suggestion_confidence_threshold:
                    # Create suggestion to downgrade to SOFT
                    suggestion = DependencySuggestion(
                        suggestion_id=str(uuid.uuid4()),
                        dependent=source,
                        dependency=target,
                        current_type=relation.dependency_type,
                        suggested_type=DependencyTypeEnum.SOFT,
                        current_criticality=relation.criticality,
                        suggested_criticality=max(relation.criticality - 0.2, 0.3),
                        confidence=confidence,
                        evidence={
                            "interaction_count": pattern["interaction_count"],
                            "interaction_frequency": pattern["interaction_frequency"],
                            "current_type": relation.dependency_type.value
                        },
                        action="modify"
                    )
                    
                    suggestions.append(suggestion)
                    self.dependency_suggestions[suggestion.suggestion_id] = suggestion
            
            # Check if dependency should be removed
            elif pattern["interaction_frequency"] < 0.01:  # Less than once every 100 hours
                
                # Calculate confidence
                confidence = min(
                    0.5 + ((1.0 - pattern["interaction_frequency"]) * 0.5),
                    0.85
                )
                
                # Only suggest if confidence exceeds threshold
                if confidence >= self.suggestion_confidence_threshold:
                    # Create suggestion to remove dependency
                    suggestion = DependencySuggestion(
                        suggestion_id=str(uuid.uuid4()),
                        dependent=source,
                        dependency=target,
                        current_type=relation.dependency_type,
                        suggested_type=None,  # Remove dependency
                        current_criticality=relation.criticality,
                        suggested_criticality=None,  # Remove dependency
                        confidence=confidence,
                        evidence={
                            "interaction_count": pattern["interaction_count"],
                            "interaction_frequency": pattern["interaction_frequency"],
                            "current_type": relation.dependency_type.value
                        },
                        action="remove"
                    )
                    
                    suggestions.append(suggestion)
                    self.dependency_suggestions[suggestion.suggestion_id] = suggestion
        
        # Check for correlated failures that suggest dependencies
        for service, failure_data in failure_patterns.items():
            for correlated_service, correlation_ratio in failure_data.get("correlated_failures", {}).items():
                # Check if there's already a dependency
                if f"{service}:{correlated_service}" in current_relations:
                    continue
                
                # Check if correlation is strong enough
                if correlation_ratio > 0.7:
                    # Calculate confidence
                    confidence = min(
                        0.5 + (correlation_ratio * 0.4),
                        0.85
                    )
                    
                    # Only suggest if confidence exceeds threshold
                    if confidence >= self.suggestion_confidence_threshold:
                        # Create suggestion to add dependency
                        suggestion = DependencySuggestion(
                            suggestion_id=str(uuid.uuid4()),
                            dependent=service,
                            dependency=correlated_service,
                            current_type=None,  # No current dependency
                            suggested_type=DependencyTypeEnum.SOFT,
                            current_criticality=None,  # No current dependency
                            suggested_criticality=0.5,
                            confidence=confidence,
                            evidence={
                                "correlation_ratio": correlation_ratio,
                                "failure_count": failure_data["failure_count"],
                                "failure_frequency": failure_data["failure_frequency"]
                            },
                            action="add"
                        )
                        
                        suggestions.append(suggestion)
                        self.dependency_suggestions[suggestion.suggestion_id] = suggestion
        
        # Save learning data
        await self._save_learning_data()
        
        return suggestions
    
    async def get_dependency_suggestions(self, status: Optional[str] = None) -> List[DependencySuggestion]:
        """Get dependency model improvement suggestions."""
        if status:
            return [
                suggestion for suggestion in self.dependency_suggestions.values()
                if suggestion.status == status
            ]
        else:
            return list(self.dependency_suggestions.values())
    
    async def get_dependency_suggestion(self, suggestion_id: str) -> Optional[DependencySuggestion]:
        """Get a specific dependency suggestion."""
        return self.dependency_suggestions.get(suggestion_id)
    
    async def approve_suggestion(self, suggestion_id: str) -> bool:
        """Approve and apply a dependency suggestion."""
        if suggestion_id not in self.dependency_suggestions:
            return False
        
        suggestion = self.dependency_suggestions[suggestion_id]
        
        # Skip if already approved or rejected
        if suggestion.status != "pending":
            return False
        
        # Apply the suggestion
        if suggestion.action == "add":
            # Add new dependency
            result = await self.dependency_manager.add_dependency_relation(
                dependent=suggestion.dependent,
                dependency=suggestion.dependency,
                relation_type=suggestion.suggested_type,
                criticality=suggestion.suggested_criticality
            )
        elif suggestion.action == "modify":
            # Update existing dependency
            result = await self.dependency_manager.update_dependency_relation(
                dependent=suggestion.dependent,
                dependency=suggestion.dependency,
                relation_type=suggestion.suggested_type,
                criticality=suggestion.suggested_criticality
            )
        elif suggestion.action == "remove":
            # Remove dependency
            result = await self.dependency_manager.remove_dependency_relation(
                dependent=suggestion.dependent,
                dependency=suggestion.dependency
            )
        else:
            result = False
        
        if result:
            # Update suggestion status
            suggestion.status = "approved"
            await self._save_learning_data()
        
        return result
    
    async def reject_suggestion(self, suggestion_id: str) -> bool:
        """Reject a dependency suggestion."""
        if suggestion_id not in self.dependency_suggestions:
            return False
        
        suggestion = self.dependency_suggestions[suggestion_id]
        
        # Skip if already approved or rejected
        if suggestion.status != "pending":
            return False
        
        # Update suggestion status
        suggestion.status = "rejected"
        await self._save_learning_data()
        
        return True
    
    async def get_learning_statistics(self) -> Dict[str, Any]:
        """Get statistics about the learning process."""
        # Count patterns by type
        pattern_counts = {
            "total": len(self.observed_patterns),
            "high_frequency": sum(
                1 for pattern in self.observed_patterns.values()
                if pattern["interaction_frequency"] > 0.5
            ),
            "medium_frequency": sum(
                1 for pattern in self.observed_patterns.values()
                if 0.1 < pattern["interaction_frequency"] <= 0.5
            ),
            "low_frequency": sum(
                1 for pattern in self.observed_patterns.values()
                if pattern["interaction_frequency"] <= 0.1
            )
        }
        
        # Count suggestions by type and status
        suggestion_counts = {
            "total": len(self.dependency_suggestions),
            "by_action": {
                "add": sum(
                    1 for suggestion in self.dependency_suggestions.values()
                    if suggestion.action == "add"
                ),
                "modify": sum(
                    1 for suggestion in self.dependency_suggestions.values()
                    if suggestion.action == "modify"
                ),
                "remove": sum(
                    1 for suggestion in self.dependency_suggestions.values()
                    if suggestion.action == "remove"
                )
            },
            "by_status": {
                "pending": sum(
                    1 for suggestion in self.dependency_suggestions.values()
                    if suggestion.status == "pending"
                ),
                "approved": sum(
                    1 for suggestion in self.dependency_suggestions.values()
                    if suggestion.status == "approved"
                ),
                "rejected": sum(
                    1 for suggestion in self.dependency_suggestions.values()
                    if suggestion.status == "rejected"
                )
            }
        }
        
        # Calculate average confidence
        if self.dependency_suggestions:
            avg_confidence = sum(
                suggestion.confidence for suggestion in self.dependency_suggestions.values()
            ) / len(self.dependency_suggestions)
        else:
            avg_confidence = 0.0
        
        return {
            "pattern_counts": pattern_counts,
            "suggestion_counts": suggestion_counts,
            "avg_confidence": avg_confidence,
            "observation_period_hours": self.observation_period_hours,
            "suggestion_confidence_threshold": self.suggestion_confidence_threshold,
            "last_learning_time": self.last_learning_time.isoformat() if self.last_learning_time else None
        }