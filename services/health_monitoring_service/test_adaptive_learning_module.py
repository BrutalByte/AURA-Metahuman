"""
Unit tests for AdaptiveLearningModule.

Tests adaptive dependency learning, pattern recognition, and suggestion generation.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
import os
import json
import tempfile
import shutil
from datetime import datetime, timedelta

from core.adaptive_learning_module import AdaptiveLearningModule
from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.enhanced_dependency_models import (
    EnhancedDependencyRelation,
    DependencySuggestion
)
from core.dependency_manager import (
    DependencyTypeEnum,
    ImpactLevelEnum
)
from core.interfaces import (
    ServiceStatusEnum,
    FailureTypeEnum,
    IMetricsCollector
)


class TestAdaptiveLearningModule:
    """Test cases for AdaptiveLearningModule."""
    
    @pytest.fixture
    def mock_dependency_manager(self):
        """Create a mock dependency manager."""
        manager = AsyncMock(spec=EnhancedDependencyManager)
        
        # Mock dependency relations
        relations = {
            ("web_server", "database"): EnhancedDependencyRelation(
                dependent="web_server",
                dependency="database",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.9,
                fallback_strategy="read_only_mode",
                timeout_seconds=30.0
            ),
            ("web_server", "cache"): EnhancedDependencyRelation(
                dependent="web_server",
                dependency="cache",
                dependency_type=DependencyTypeEnum.SOFT,
                criticality=0.4,
                fallback_strategy="local_cache",
                timeout_seconds=5.0
            ),
            ("api_service", "database"): EnhancedDependencyRelation(
                dependent="api_service",
                dependency="database",
                dependency_type=DependencyTypeEnum.HARD,
                criticality=0.8,
                fallback_strategy=None,
                timeout_seconds=20.0
            )
        }
        
        # Mock methods
        manager._enhanced_dependency_relations = relations
        manager.get_dependency_relation = AsyncMock(
            side_effect=lambda dependent, dependency: relations.get((dependent, dependency))
        )
        manager.record_dependency_interaction = AsyncMock()
        manager.add_dependency_relation = AsyncMock(return_value=True)
        manager.update_dependency_relation = AsyncMock(return_value=True)
        manager.remove_dependency_relation = AsyncMock(return_value=True)
        
        # Mock service registry
        manager.service_registry = AsyncMock()
        
        # Mock services
        services = {
            "web_server": Mock(
                config=Mock(dependencies=["database", "cache"]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "api_service": Mock(
                config=Mock(dependencies=["database"]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "database": Mock(
                config=Mock(dependencies=[]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "cache": Mock(
                config=Mock(dependencies=[]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            ),
            "auth_service": Mock(
                config=Mock(dependencies=[]),
                status=ServiceStatusEnum.HEALTHY,
                consecutive_failures=0,
                last_success=datetime.now(),
                recovery_in_progress=False
            )
        }
        
        manager.service_registry.get_all_services.return_value = services
        
        return manager
    
    @pytest.fixture
    def mock_metrics_collector(self):
        """Create a mock metrics collector."""
        return AsyncMock(spec=IMetricsCollector)
    
    @pytest.fixture
    def temp_config_dir(self):
        """Create a temporary config directory."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def learning_module(self, mock_dependency_manager, mock_metrics_collector):
        """Create an AdaptiveLearningModule instance."""
        module = AdaptiveLearningModule(mock_dependency_manager, mock_metrics_collector)
        # Set lower thresholds for testing
        module.observation_period_hours = 24
        module.suggestion_confidence_threshold = 0.6
        module.min_interaction_count = 5
        return module
    
    @pytest.mark.asyncio
    async def test_initialize(self, learning_module):
        """Test initialization of the learning module."""
        await learning_module.initialize()
        
        # Check that service interactions were initialized
        assert isinstance(learning_module.service_interactions, dict)
        assert isinstance(learning_module.observed_patterns, dict)
        assert isinstance(learning_module.failure_correlations, dict)
        assert isinstance(learning_module.dependency_suggestions, dict)
    
    @pytest.mark.asyncio
    async def test_record_service_interaction(self, learning_module):
        """Test recording service interactions."""
        await learning_module.initialize()
        
        # Record some interactions
        await learning_module.record_service_interaction(
            source_service="web_server",
            target_service="database",
            success=True,
            response_time=0.05
        )
        
        await learning_module.record_service_interaction(
            source_service="web_server",
            target_service="database",
            success=True,
            response_time=0.06
        )
        
        await learning_module.record_service_interaction(
            source_service="web_server",
            target_service="auth_service",  # New interaction not in current dependencies
            success=True,
            response_time=0.03
        )
        
        # Check that interactions were recorded
        assert "web_server" in learning_module.service_interactions
        assert "database" in learning_module.service_interactions["web_server"]
        assert "auth_service" in learning_module.service_interactions["web_server"]
        assert len(learning_module.service_interactions["web_server"]["database"]) == 2
        assert len(learning_module.service_interactions["web_server"]["auth_service"]) == 1
        
        # Check that dependency manager was called for existing relation
        learning_module.dependency_manager.record_dependency_interaction.assert_called()
    
    @pytest.mark.asyncio
    async def test_record_service_failure(self, learning_module):
        """Test recording service failures."""
        await learning_module.initialize()
        
        # Record some failures
        await learning_module.record_service_failure("database")
        await learning_module.record_service_failure("database")
        await learning_module.record_service_failure("cache")
        
        # Check that failures were recorded
        assert "database" in learning_module.failure_correlations
        assert "cache" in learning_module.failure_correlations
        assert len(learning_module.failure_correlations["database"]) == 2
        assert len(learning_module.failure_correlations["cache"]) == 1
    
    @pytest.mark.asyncio
    async def test_analyze_interaction_patterns(self, learning_module):
        """Test analyzing interaction patterns."""
        await learning_module.initialize()
        
        # Add some interaction data
        learning_module.service_interactions = {
            "web_server": {
                "database": [
                    {
                        "timestamp": (datetime.now() - timedelta(hours=1)).isoformat(),
                        "success": True,
                        "response_time": 0.05
                    },
                    {
                        "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
                        "success": True,
                        "response_time": 0.06
                    },
                    {
                        "timestamp": (datetime.now() - timedelta(hours=3)).isoformat(),
                        "success": True,
                        "response_time": 0.04
                    },
                    {
                        "timestamp": (datetime.now() - timedelta(hours=4)).isoformat(),
                        "success": True,
                        "response_time": 0.05
                    },
                    {
                        "timestamp": (datetime.now() - timedelta(hours=5)).isoformat(),
                        "success": True,
                        "response_time": 0.06
                    }
                ],
                "auth_service": [
                    {
                        "timestamp": (datetime.now() - timedelta(hours=1)).isoformat(),
                        "success": True,
                        "response_time": 0.03
                    },
                    {
                        "timestamp": (datetime.now() - timedelta(hours=2)).isoformat(),
                        "success": True,
                        "response_time": 0.04
                    },
                    {
                        "timestamp": (datetime.now() - timedelta(hours=3)).isoformat(),
                        "success": True,
                        "response_time": 0.03
                    },
                    {
                        "timestamp": (datetime.now() - timedelta(hours=4)).isoformat(),
                        "success": True,
                        "response_time": 0.04
                    },
                    {
                        "timestamp": (datetime.now() - timedelta(hours=5)).isoformat(),
                        "success": True,
                        "response_time": 0.03
                    }
                ]
            }
        }
        
        # Analyze patterns
        patterns = await learning_module.analyze_interaction_patterns()
        
        # Check patterns
        assert "web_server:database" in patterns
        assert "web_server:auth_service" in patterns
        
        db_pattern = patterns["web_server:database"]
        auth_pattern = patterns["web_server:auth_service"]
        
        assert db_pattern["source"] == "web_server"
        assert db_pattern["target"] == "database"
        assert db_pattern["interaction_count"] == 5
        assert db_pattern["interaction_frequency"] > 0
        assert db_pattern["success_rate"] == 1.0
        assert db_pattern["avg_response_time"] == 0.052
        
        assert auth_pattern["source"] == "web_server"
        assert auth_pattern["target"] == "auth_service"
        assert auth_pattern["interaction_count"] == 5
        assert auth_pattern["interaction_frequency"] > 0
        assert auth_pattern["success_rate"] == 1.0
        assert auth_pattern["avg_response_time"] == 0.034
    
    @pytest.mark.asyncio
    async def test_analyze_failure_patterns(self, learning_module):
        """Test analyzing failure patterns."""
        await learning_module.initialize()
        
        # Add some failure data
        base_time = datetime.now()
        learning_module.failure_correlations = {
            "database": [
                (base_time - timedelta(hours=1)).isoformat(),
                (base_time - timedelta(hours=3)).isoformat(),
                (base_time - timedelta(hours=5)).isoformat()
            ],
            "cache": [
                (base_time - timedelta(hours=1, minutes=2)).isoformat(),  # Close to database failure
                (base_time - timedelta(hours=3, minutes=1)).isoformat(),  # Close to database failure
                (base_time - timedelta(hours=7)).isoformat()
            ],
            "auth_service": [
                (base_time - timedelta(hours=2)).isoformat(),
                (base_time - timedelta(hours=4)).isoformat(),
                (base_time - timedelta(hours=6)).isoformat()
            ]
        }
        
        # Analyze failure patterns
        failure_patterns = await learning_module.analyze_failure_patterns()
        
        # Check patterns
        assert "database" in failure_patterns
        assert "cache" in failure_patterns
        assert "auth_service" in failure_patterns
        
        db_pattern = failure_patterns["database"]
        cache_pattern = failure_patterns["cache"]
        
        assert db_pattern["failure_count"] == 3
        assert db_pattern["failure_frequency"] > 0
        assert "correlated_failures" in db_pattern
        
        # Cache failures should be correlated with database failures
        assert "cache" in db_pattern["correlated_failures"]
        assert db_pattern["correlated_failures"]["cache"] >= 0.5
    
    @pytest.mark.asyncio
    async def test_generate_dependency_suggestions(self, learning_module):
        """Test generating dependency suggestions."""
        await learning_module.initialize()
        
        # Add some interaction data for a new dependency
        learning_module.service_interactions = {
            "web_server": {
                "auth_service": [
                    {
                        "timestamp": (datetime.now() - timedelta(hours=i)).isoformat(),
                        "success": True,
                        "response_time": 0.03
                    }
                    for i in range(1, 11)  # 10 interactions in last 10 hours
                ]
            },
            "api_service": {
                "cache": [
                    {
                        "timestamp": (datetime.now() - timedelta(hours=i*5)).isoformat(),
                        "success": True,
                        "response_time": 0.02
                    }
                    for i in range(1, 6)  # 5 interactions in last 25 hours, less frequent
                ]
            }
        }
        
        # Add some failure data for correlation
        base_time = datetime.now()
        learning_module.failure_correlations = {
            "database": [
                (base_time - timedelta(hours=i*2)).isoformat()
                for i in range(1, 6)  # 5 failures in last 10 hours
            ],
            "api_service": [
                (base_time - timedelta(hours=i*2, minutes=1)).isoformat()  # Close to database failures
                for i in range(1, 4)  # 3 failures correlated with database
            ]
        }
        
        # Generate suggestions
        suggestions = await learning_module.generate_dependency_suggestions()
        
        # Check suggestions
        assert len(suggestions) > 0
        
        # Should suggest adding web_server -> auth_service dependency
        auth_suggestion = next(
            (s for s in suggestions if s.dependent == "web_server" and s.dependency == "auth_service"),
            None
        )
        assert auth_suggestion is not None
        assert auth_suggestion.action == "add"
        assert auth_suggestion.suggested_type in [DependencyTypeEnum.HARD, DependencyTypeEnum.SOFT]
        assert auth_suggestion.confidence >= learning_module.suggestion_confidence_threshold
        
        # Should suggest adding api_service -> cache dependency (but with lower type due to frequency)
        cache_suggestion = next(
            (s for s in suggestions if s.dependent == "api_service" and s.dependency == "cache"),
            None
        )
        assert cache_suggestion is not None
        assert cache_suggestion.action == "add"
        assert cache_suggestion.suggested_type in [DependencyTypeEnum.SOFT, DependencyTypeEnum.OPTIONAL]
        assert cache_suggestion.confidence >= learning_module.suggestion_confidence_threshold
        
        # Should suggest correlation-based dependency
        correlation_suggestion = next(
            (s for s in suggestions if s.dependent == "api_service" and s.dependency == "database" 
             and "correlation_ratio" in s.evidence),
            None
        )
        assert correlation_suggestion is not None
    
    @pytest.mark.asyncio
    async def test_approve_suggestion(self, learning_module):
        """Test approving a dependency suggestion."""
        await learning_module.initialize()
        
        # Create a suggestion
        suggestion = DependencySuggestion(
            suggestion_id="test-suggestion-1",
            dependent="web_server",
            dependency="auth_service",
            current_type=None,
            suggested_type=DependencyTypeEnum.SOFT,
            current_criticality=None,
            suggested_criticality=0.5,
            confidence=0.8,
            evidence={"interaction_count": 10},
            action="add"
        )
        
        learning_module.dependency_suggestions[suggestion.suggestion_id] = suggestion
        
        # Approve the suggestion
        result = await learning_module.approve_suggestion("test-suggestion-1")
        
        # Check result
        assert result is True
        assert suggestion.status == "approved"
        
        # Check that dependency manager was called
        learning_module.dependency_manager.add_dependency_relation.assert_called_once_with(
            dependent="web_server",
            dependency="auth_service",
            relation_type=DependencyTypeEnum.SOFT,
            criticality=0.5
        )
    
    @pytest.mark.asyncio
    async def test_reject_suggestion(self, learning_module):
        """Test rejecting a dependency suggestion."""
        await learning_module.initialize()
        
        # Create a suggestion
        suggestion = DependencySuggestion(
            suggestion_id="test-suggestion-2",
            dependent="api_service",
            dependency="cache",
            current_type=None,
            suggested_type=DependencyTypeEnum.OPTIONAL,
            current_criticality=None,
            suggested_criticality=0.3,
            confidence=0.7,
            evidence={"interaction_count": 5},
            action="add"
        )
        
        learning_module.dependency_suggestions[suggestion.suggestion_id] = suggestion
        
        # Reject the suggestion
        result = await learning_module.reject_suggestion("test-suggestion-2")
        
        # Check result
        assert result is True
        assert suggestion.status == "rejected"
        
        # Check that dependency manager was not called
        learning_module.dependency_manager.add_dependency_relation.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_get_dependency_suggestions(self, learning_module):
        """Test getting dependency suggestions."""
        await learning_module.initialize()
        
        # Create some suggestions
        suggestions = [
            DependencySuggestion(
                suggestion_id=f"test-suggestion-{i}",
                dependent=f"service-{i}",
                dependency=f"dependency-{i}",
                current_type=None,
                suggested_type=DependencyTypeEnum.SOFT,
                current_criticality=None,
                suggested_criticality=0.5,
                confidence=0.8,
                evidence={"interaction_count": 10},
                action="add",
                status="pending" if i % 3 == 0 else ("approved" if i % 3 == 1 else "rejected")
            )
            for i in range(1, 7)
        ]
        
        for suggestion in suggestions:
            learning_module.dependency_suggestions[suggestion.suggestion_id] = suggestion
        
        # Get all suggestions
        all_suggestions = await learning_module.get_dependency_suggestions()
        assert len(all_suggestions) == 6
        
        # Get pending suggestions
        pending_suggestions = await learning_module.get_dependency_suggestions(status="pending")
        assert len(pending_suggestions) == 2
        assert all(s.status == "pending" for s in pending_suggestions)
        
        # Get approved suggestions
        approved_suggestions = await learning_module.get_dependency_suggestions(status="approved")
        assert len(approved_suggestions) == 2
        assert all(s.status == "approved" for s in approved_suggestions)
        
        # Get rejected suggestions
        rejected_suggestions = await learning_module.get_dependency_suggestions(status="rejected")
        assert len(rejected_suggestions) == 2
        assert all(s.status == "rejected" for s in rejected_suggestions)
    
    @pytest.mark.asyncio
    async def test_get_learning_statistics(self, learning_module):
        """Test getting learning statistics."""
        await learning_module.initialize()
        
        # Add some patterns
        learning_module.observed_patterns = {
            "service1:dependency1": {"interaction_frequency": 0.8},
            "service2:dependency2": {"interaction_frequency": 0.3},
            "service3:dependency3": {"interaction_frequency": 0.05}
        }
        
        # Add some suggestions
        learning_module.dependency_suggestions = {
            "suggestion1": DependencySuggestion(
                suggestion_id="suggestion1",
                dependent="service1",
                dependency="dependency1",
                current_type=None,
                suggested_type=DependencyTypeEnum.SOFT,
                current_criticality=None,
                suggested_criticality=0.5,
                confidence=0.8,
                evidence={},
                action="add",
                status="pending"
            ),
            "suggestion2": DependencySuggestion(
                suggestion_id="suggestion2",
                dependent="service2",
                dependency="dependency2",
                current_type=DependencyTypeEnum.SOFT,
                suggested_type=DependencyTypeEnum.HARD,
                current_criticality=0.5,
                suggested_criticality=0.7,
                confidence=0.7,
                evidence={},
                action="modify",
                status="approved"
            ),
            "suggestion3": DependencySuggestion(
                suggestion_id="suggestion3",
                dependent="service3",
                dependency="dependency3",
                current_type=DependencyTypeEnum.OPTIONAL,
                suggested_type=None,
                current_criticality=0.3,
                suggested_criticality=None,
                confidence=0.6,
                evidence={},
                action="remove",
                status="rejected"
            )
        }
        
        # Get statistics
        stats = await learning_module.get_learning_statistics()
        
        # Check statistics
        assert "pattern_counts" in stats
        assert stats["pattern_counts"]["total"] == 3
        assert stats["pattern_counts"]["high_frequency"] == 1
        assert stats["pattern_counts"]["medium_frequency"] == 1
        assert stats["pattern_counts"]["low_frequency"] == 1
        
        assert "suggestion_counts" in stats
        assert stats["suggestion_counts"]["total"] == 3
        assert stats["suggestion_counts"]["by_action"]["add"] == 1
        assert stats["suggestion_counts"]["by_action"]["modify"] == 1
        assert stats["suggestion_counts"]["by_action"]["remove"] == 1
        assert stats["suggestion_counts"]["by_status"]["pending"] == 1
        assert stats["suggestion_counts"]["by_status"]["approved"] == 1
        assert stats["suggestion_counts"]["by_status"]["rejected"] == 1
        
        assert "avg_confidence" in stats
        assert stats["avg_confidence"] == 0.7  # (0.8 + 0.7 + 0.6) / 3


if __name__ == "__main__":
    pytest.main([__file__])