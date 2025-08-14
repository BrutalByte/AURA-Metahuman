"""
Tests for AURA Self-Improvement System
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from core_modules.self_improvement import (
    GoalManager, Goal, GoalStatus, GoalPriority, GoalCategory,
    ReflectionEngine, ReflectionData, ReflectionInsight, ReflectionType, InsightSeverity,
    ImprovementOrchestrator
)

class TestGoalManager:
    """Test GoalManager functionality"""
    
    @pytest.fixture
    def goal_manager(self, temp_dir):
        """Create a goal manager for testing"""
        return GoalManager(data_dir=str(temp_dir / "goals"))
    
    @pytest.mark.asyncio
    async def test_create_goal(self, goal_manager):
        """Test goal creation"""
        goal = await goal_manager.create_goal(
            title="Test Goal",
            description="A test goal for unit testing",
            category=GoalCategory.FUNCTIONALITY,
            priority=GoalPriority.HIGH,
            success_criteria=["Criterion 1", "Criterion 2"]
        )
        
        assert goal.title == "Test Goal"
        assert goal.description == "A test goal for unit testing"
        assert goal.category == GoalCategory.FUNCTIONALITY
        assert goal.priority == GoalPriority.HIGH
        assert goal.status == GoalStatus.PENDING
        assert len(goal.success_criteria) == 2
        assert goal.id in goal_manager.goals
    
    @pytest.mark.asyncio
    async def test_start_goal(self, goal_manager):
        """Test starting a goal"""
        goal = await goal_manager.create_goal(
            title="Startable Goal",
            description="A goal that can be started"
        )
        
        success = await goal_manager.start_goal(goal.id)
        
        assert success
        assert goal.status == GoalStatus.ACTIVE
        assert goal.started_at is not None
        assert goal.id in goal_manager.active_goals
    
    @pytest.mark.asyncio
    async def test_complete_goal(self, goal_manager):
        """Test completing a goal"""
        goal = await goal_manager.create_goal(
            title="Completable Goal",
            description="A goal that can be completed"
        )
        
        await goal_manager.start_goal(goal.id)
        success = await goal_manager.complete_goal(goal.id, success=True)
        
        assert success
        assert goal.status == GoalStatus.COMPLETED
        assert goal.completed_at is not None
        assert goal.progress_percentage == 100.0
        assert goal.id not in goal_manager.active_goals
    
    @pytest.mark.asyncio
    async def test_update_progress(self, goal_manager):
        """Test updating goal progress"""
        goal = await goal_manager.create_goal(
            title="Progressive Goal",
            description="A goal with progress tracking"
        )
        
        await goal_manager.start_goal(goal.id)
        success = await goal_manager.update_progress(goal.id, 50.0, "Halfway done")
        
        assert success
        assert goal.progress_percentage == 50.0
        assert goal.current_step == "Halfway done"
    
    @pytest.mark.asyncio
    async def test_auto_complete_on_100_percent(self, goal_manager):
        """Test automatic completion when progress reaches 100%"""
        goal = await goal_manager.create_goal(
            title="Auto-complete Goal",
            description="A goal that auto-completes"
        )
        
        await goal_manager.start_goal(goal.id)
        await goal_manager.update_progress(goal.id, 100.0)
        
        assert goal.status == GoalStatus.COMPLETED
        assert goal.completed_at is not None
    
    def test_get_goals_by_status(self, goal_manager):
        """Test filtering goals by status"""
        # Create goals with different statuses
        asyncio.run(goal_manager.create_goal("Pending Goal 1", "Description"))
        asyncio.run(goal_manager.create_goal("Pending Goal 2", "Description"))
        
        pending_goals = goal_manager.get_goals_by_status(GoalStatus.PENDING)
        assert len(pending_goals) == 2
        
        completed_goals = goal_manager.get_goals_by_status(GoalStatus.COMPLETED)
        assert len(completed_goals) == 0
    
    def test_get_goals_by_priority(self, goal_manager):
        """Test filtering goals by priority"""
        asyncio.run(goal_manager.create_goal(
            "High Priority Goal", "Description", priority=GoalPriority.HIGH
        ))
        asyncio.run(goal_manager.create_goal(
            "Low Priority Goal", "Description", priority=GoalPriority.LOW
        ))
        
        high_priority_goals = goal_manager.get_goals_by_priority(GoalPriority.HIGH)
        assert len(high_priority_goals) == 1
        assert high_priority_goals[0].title == "High Priority Goal"
    
    @pytest.mark.asyncio
    async def test_goal_dependencies(self, goal_manager):
        """Test goal dependencies"""
        # Create parent goal
        parent_goal = await goal_manager.create_goal(
            "Parent Goal",
            "A parent goal"
        )
        
        # Create dependent goal
        dependent_goal = await goal_manager.create_goal(
            "Dependent Goal",
            "A goal that depends on parent",
            dependency_ids=[parent_goal.id]
        )
        
        # Should not be able to start dependent goal before parent is completed
        success = await goal_manager.start_goal(dependent_goal.id)
        assert not success
        assert dependent_goal.status == GoalStatus.BLOCKED
        
        # Complete parent goal
        await goal_manager.start_goal(parent_goal.id)
        await goal_manager.complete_goal(parent_goal.id, success=True)
        
        # Now dependent goal should be startable
        success = await goal_manager.start_goal(dependent_goal.id)
        assert success
        assert dependent_goal.status == GoalStatus.ACTIVE
    
    def test_goal_statistics(self, goal_manager):
        """Test goal statistics calculation"""
        # Create goals with different statuses
        asyncio.run(goal_manager.create_goal("Goal 1", "Description"))
        goal2 = asyncio.run(goal_manager.create_goal("Goal 2", "Description"))
        
        # Complete one goal
        asyncio.run(goal_manager.start_goal(goal2.id))
        asyncio.run(goal_manager.complete_goal(goal2.id, success=True))
        
        stats = goal_manager.get_goal_statistics()
        
        assert stats["total_goals"] == 2
        assert stats["completion_rate"] == 0.5  # 1 out of 2 completed
        assert stats["status_distribution"]["pending"] == 1
        assert stats["status_distribution"]["completed"] == 1

class TestReflectionEngine:
    """Test ReflectionEngine functionality"""
    
    @pytest.fixture
    def reflection_engine(self, temp_dir):
        """Create a reflection engine for testing"""
        return ReflectionEngine(data_dir=str(temp_dir / "reflection"))
    
    @pytest.mark.asyncio
    async def test_collect_system_data(self, reflection_engine):
        """Test system data collection"""
        # Mock the dependencies
        with patch.object(reflection_engine, 'error_handler') as mock_error_handler, \
             patch.object(reflection_engine, 'service_monitor') as mock_service_monitor, \
             patch.object(reflection_engine, 'degradation_manager') as mock_degradation_manager:
            
            # Setup mocks
            mock_error_handler.get_error_stats.return_value = {"total_errors": 5}
            mock_error_handler.get_recent_errors.return_value = []
            mock_service_monitor.get_all_status.return_value = {}
            mock_service_monitor.is_system_healthy.return_value = True
            mock_degradation_manager.export_capability_report.return_value = {"system_level": "full"}
            
            initial_count = len(reflection_engine.reflection_data)
            
            await reflection_engine.collect_system_data()
            
            # Should have collected multiple data points
            assert len(reflection_engine.reflection_data) > initial_count
            
            # Check data types collected
            data_types = {data.data_type for data in reflection_engine.reflection_data}
            assert ReflectionType.ERROR_ANALYSIS in data_types
            assert ReflectionType.SYSTEM_HEALTH in data_types
    
    @pytest.mark.asyncio
    async def test_analyze_error_patterns(self, reflection_engine):
        """Test error pattern analysis"""
        # Add mock error data
        for i in range(10):
            error_data = ReflectionData(
                timestamp=datetime.now() - timedelta(hours=i),
                data_type=ReflectionType.ERROR_ANALYSIS,
                source="test",
                data={
                    "stats": {
                        "total_errors": 10 + i * 2,  # Increasing error trend
                        "by_category": {"service": 15, "network": 5}
                    }
                }
            )
            reflection_engine.reflection_data.append(error_data)
        
        insights = await reflection_engine.analyze_error_patterns()
        
        # Should detect increasing error trend
        trend_insights = [i for i in insights if "Increasing Error Rate" in i.title]
        assert len(trend_insights) > 0
        
        # Should detect high error categories
        category_insights = [i for i in insights if "High" in i.title and "Error Count" in i.title]
        assert len(category_insights) > 0
    
    @pytest.mark.asyncio
    async def test_analyze_performance_patterns(self, reflection_engine):
        """Test performance pattern analysis"""
        # Add mock performance data with high CPU usage
        for i in range(5):
            perf_data = ReflectionData(
                timestamp=datetime.now() - timedelta(hours=i),
                data_type=ReflectionType.PERFORMANCE,
                source="test",
                data={
                    "system": {
                        "cpu_percent": 85.0 + i,  # High CPU usage
                        "memory_percent": 70.0
                    }
                }
            )
            reflection_engine.reflection_data.append(perf_data)
        
        insights = await reflection_engine.analyze_performance_patterns()
        
        # Should detect high CPU usage
        cpu_insights = [i for i in insights if "High CPU Usage" in i.title]
        assert len(cpu_insights) > 0
        assert cpu_insights[0].severity in [InsightSeverity.WARNING, InsightSeverity.CRITICAL]
    
    def test_get_insights_filtering(self, reflection_engine):
        """Test insight filtering"""
        # Add test insights
        critical_insight = ReflectionInsight(
            id="critical_1",
            title="Critical Issue",
            description="A critical issue",
            severity=InsightSeverity.CRITICAL,
            category=ReflectionType.ERROR_ANALYSIS
        )
        
        warning_insight = ReflectionInsight(
            id="warning_1", 
            title="Warning Issue",
            description="A warning issue",
            severity=InsightSeverity.WARNING,
            category=ReflectionType.PERFORMANCE
        )
        
        reflection_engine.insights.extend([critical_insight, warning_insight])
        
        # Test severity filtering
        critical_insights = reflection_engine.get_insights(severity=InsightSeverity.CRITICAL)
        assert len(critical_insights) == 1
        assert critical_insights[0].title == "Critical Issue"
        
        # Test category filtering
        error_insights = reflection_engine.get_insights(category=ReflectionType.ERROR_ANALYSIS)
        assert len(error_insights) == 1
        assert error_insights[0].title == "Critical Issue"
    
    @pytest.mark.asyncio
    async def test_mark_insight_addressed(self, reflection_engine):
        """Test marking insights as addressed"""
        insight = ReflectionInsight(
            id="test_insight",
            title="Test Insight",
            description="A test insight",
            severity=InsightSeverity.INFO,
            category=ReflectionType.SYSTEM_HEALTH
        )
        
        reflection_engine.insights.append(insight)
        
        assert not insight.addressed
        assert insight.addressed_at is None
        
        success = await reflection_engine.mark_insight_addressed("test_insight")
        
        assert success
        assert insight.addressed
        assert insight.addressed_at is not None

class TestImprovementOrchestrator:
    """Test ImprovementOrchestrator functionality"""
    
    @pytest.fixture
    def orchestrator(self):
        """Create an orchestrator for testing"""
        # Mock the dependencies to avoid actual system interactions
        with patch('core_modules.self_improvement.improvement_orchestrator.get_goal_manager'), \
             patch('core_modules.self_improvement.improvement_orchestrator.get_reflection_engine'), \
             patch('core_modules.self_improvement.improvement_orchestrator.get_error_handler'):
            
            orchestrator = ImprovementOrchestrator()
            
            # Mock the managers
            orchestrator.goal_manager = MagicMock()
            orchestrator.reflection_engine = MagicMock()
            orchestrator.error_handler = MagicMock()
            
            return orchestrator
    
    @pytest.mark.asyncio
    async def test_create_goal_from_insight(self, orchestrator):
        """Test creating goals from insights"""
        # Mock goal manager
        mock_goal = Goal(
            title="Test Goal",
            description="Test Description"
        )
        orchestrator.goal_manager.create_goal = AsyncMock(return_value=mock_goal)
        
        # Create test insight
        insight = ReflectionInsight(
            id="test_insight",
            title="High CPU Usage",
            description="CPU usage is consistently high",
            severity=InsightSeverity.CRITICAL,
            category=ReflectionType.PERFORMANCE,
            recommendations=["Optimize CPU usage", "Scale resources", "Profile code"]
        )
        
        goal = await orchestrator.create_goal_from_insight(insight)
        
        assert goal is not None
        assert orchestrator.goal_manager.create_goal.called
        
        # Check the call arguments
        call_args = orchestrator.goal_manager.create_goal.call_args
        assert "Address: High CPU Usage" in call_args.kwargs["title"]
        assert call_args.kwargs["priority"] == GoalPriority.CRITICAL
        assert len(call_args.kwargs["success_criteria"]) == 3
    
    @pytest.mark.asyncio
    async def test_generate_proactive_goals(self, orchestrator):
        """Test proactive goal generation"""
        # Mock goal statistics indicating poor performance
        orchestrator.goal_manager.get_goal_statistics.return_value = {
            "average_completion_time": 7200,  # 2 hours (high)
            "completion_rate": 0.7  # 70% (low)
        }
        
        orchestrator.goal_manager.create_goal = AsyncMock(return_value=Goal())
        
        goals = await orchestrator.generate_proactive_goals()
        
        assert len(goals) >= 1  # Should generate at least one proactive goal
        assert orchestrator.goal_manager.create_goal.call_count >= 1
    
    def test_get_orchestration_status(self, orchestrator):
        """Test orchestration status reporting"""
        orchestrator.active_improvement_cycle = True
        orchestrator.current_phase = "reflection"
        orchestrator.cycle_start_time = datetime.now()
        orchestrator.cycle_metrics = {"goals_created": 5}
        
        # Mock manager methods
        orchestrator.goal_manager.get_active_goals.return_value = [Goal(), Goal()]
        orchestrator.goal_manager.get_goals_by_status.return_value = [Goal()]
        orchestrator.reflection_engine.get_insights.return_value = [ReflectionInsight(
            id="1", title="Test", description="Test", 
            severity=InsightSeverity.INFO, category=ReflectionType.SYSTEM_HEALTH
        )]
        
        status = orchestrator.get_orchestration_status()
        
        assert status["active_cycle"] is True
        assert status["current_phase"] == "reflection"
        assert status["cycle_metrics"]["goals_created"] == 5
        assert status["active_goals_count"] == 2
        assert status["pending_goals_count"] == 1
        assert status["unaddressed_insights_count"] == 1
    
    @pytest.mark.asyncio
    async def test_trigger_immediate_improvement(self, orchestrator):
        """Test triggering immediate improvement"""
        orchestrator.active_improvement_cycle = False
        
        # Mock the start_improvement_cycle method
        orchestrator.start_improvement_cycle = AsyncMock()
        
        success = await orchestrator.trigger_immediate_improvement("Test trigger")
        
        assert success is True
        
        # Test when cycle is already active
        orchestrator.active_improvement_cycle = True
        success = await orchestrator.trigger_immediate_improvement("Test trigger")
        
        assert success is False

@pytest.mark.integration
class TestSelfImprovementIntegration:
    """Integration tests for the self-improvement system"""
    
    @pytest.mark.asyncio
    async def test_full_improvement_cycle(self, temp_dir):
        """Test a complete improvement cycle"""
        # Create managers with temporary directories
        goal_manager = GoalManager(data_dir=str(temp_dir / "goals"))
        reflection_engine = ReflectionEngine(data_dir=str(temp_dir / "reflection"))
        
        # Add some reflection data to trigger insights
        error_data = ReflectionData(
            timestamp=datetime.now(),
            data_type=ReflectionType.ERROR_ANALYSIS,
            source="test",
            data={
                "stats": {"total_errors": 50, "by_category": {"service": 30}},
                "recent_errors": []
            }
        )
        reflection_engine.reflection_data.append(error_data)
        
        # Generate insights
        insights = await reflection_engine.analyze_patterns()
        assert len(insights) > 0
        
        # Create goal from insight
        if insights:
            insight = insights[0]
            goal = await goal_manager.create_goal(
                title=f"Address: {insight.title}",
                description=insight.description,
                success_criteria=insight.recommendations[:2]
            )
            
            assert goal is not None
            assert goal.status == GoalStatus.PENDING
            
            # Start and complete goal
            success = await goal_manager.start_goal(goal.id)
            assert success
            assert goal.status == GoalStatus.ACTIVE
            
            await goal_manager.update_progress(goal.id, 100.0)
            assert goal.status == GoalStatus.COMPLETED
            
            # Mark insight as addressed
            await reflection_engine.mark_insight_addressed(insight.id)
            assert insight.addressed
    
    @pytest.mark.asyncio
    async def test_goal_lifecycle_with_callbacks(self, temp_dir):
        """Test goal lifecycle with callbacks"""
        goal_manager = GoalManager(data_dir=str(temp_dir / "goals"))
        
        # Track callback events
        events = []
        
        def goal_callback(event, goal):
            events.append((event, goal.title))
        
        goal_manager.add_goal_callback(goal_callback)
        
        # Create and manage goal
        goal = await goal_manager.create_goal("Test Goal", "Description")
        await goal_manager.start_goal(goal.id)
        await goal_manager.complete_goal(goal.id, success=True)
        
        # Check that callbacks were called
        event_types = [event[0] for event in events]
        assert "created" in event_types
        assert "started" in event_types
        assert "completed" in event_types
    
    @pytest.mark.asyncio
    async def test_reflection_with_real_data(self, temp_dir):
        """Test reflection engine with realistic data"""
        reflection_engine = ReflectionEngine(data_dir=str(temp_dir / "reflection"))
        
        # Add various types of reflection data
        data_points = [
            ReflectionData(
                timestamp=datetime.now() - timedelta(hours=i),
                data_type=ReflectionType.PERFORMANCE,
                source="system",
                data={"system": {"cpu_percent": 80 + i, "memory_percent": 70}}
            )
            for i in range(5)
        ]
        
        reflection_engine.reflection_data.extend(data_points)
        
        # Analyze patterns
        insights = await reflection_engine.analyze_patterns()
        
        # Should generate performance insights
        perf_insights = [i for i in insights if i.category == ReflectionType.PERFORMANCE]
        assert len(perf_insights) > 0
        
        # Check insight quality
        for insight in perf_insights:
            assert insight.title
            assert insight.description
            assert insight.recommendations
            assert 0 <= insight.confidence_score <= 1
            assert 0 <= insight.priority_score <= 1