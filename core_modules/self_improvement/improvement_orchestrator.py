"""
AURA Improvement Orchestrator
Coordinates the entire self-improvement process
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from enum import Enum

from .goal_manager import GoalManager, Goal, GoalStatus, GoalPriority, GoalCategory, get_goal_manager
from .reflection_engine import ReflectionEngine, ReflectionInsight, InsightSeverity, get_reflection_engine
from ..error_handler import get_error_handler, ErrorSeverity, ErrorCategory

class ImprovementPhase(Enum):
    REFLECTION = "reflection"
    GOAL_GENERATION = "goal_generation"
    PLANNING = "planning"
    IMPLEMENTATION = "implementation"
    TESTING = "testing"
    DEPLOYMENT = "deployment"
    EVALUATION = "evaluation"

class ImprovementOrchestrator:
    """Orchestrates the complete self-improvement cycle"""
    
    def __init__(self):
        self.goal_manager = get_goal_manager()
        self.reflection_engine = get_reflection_engine()
        self.error_handler = get_error_handler()
        
        self.logger = logging.getLogger("improvement_orchestrator")
        
        # State tracking
        self.current_phase = ImprovementPhase.REFLECTION
        self.active_improvement_cycle = False
        self.cycle_start_time: Optional[datetime] = None
        self.cycle_metrics: Dict[str, Any] = {}
        
        # Configuration
        self.max_concurrent_goals = 3
        self.reflection_interval = 3600  # 1 hour
        self.improvement_cycle_interval = 86400  # 24 hours
        
        # Setup callbacks
        self.goal_manager.add_goal_callback(self._on_goal_event)
        self.reflection_engine.add_analysis_callback(self._on_reflection_event)
        
        # Start orchestration
        asyncio.create_task(self.start_orchestration())
    
    async def start_orchestration(self):
        """Start the improvement orchestration process"""
        self.logger.info("🚀 Starting AURA Self-Improvement Orchestration")
        
        while True:
            try:
                if not self.active_improvement_cycle:
                    await self.start_improvement_cycle()
                
                await asyncio.sleep(60)  # Check every minute
                
            except Exception as e:
                self.error_handler.handle_error(
                    exception=e,
                    severity=ErrorSeverity.HIGH,
                    category=ErrorCategory.SYSTEM,
                    service="improvement_orchestrator"
                )
                await asyncio.sleep(300)  # Wait 5 minutes on error
    
    async def start_improvement_cycle(self):
        """Start a new improvement cycle"""
        self.logger.info("🔄 Starting new improvement cycle")
        
        self.active_improvement_cycle = True
        self.cycle_start_time = datetime.now()
        self.cycle_metrics = {
            "start_time": self.cycle_start_time.isoformat(),
            "phases_completed": [],
            "goals_created": 0,
            "goals_completed": 0,
            "insights_generated": 0,
            "improvements_deployed": 0
        }
        
        try:
            # Phase 1: Reflection and Analysis
            await self.execute_reflection_phase()
            
            # Phase 2: Goal Generation
            await self.execute_goal_generation_phase()
            
            # Phase 3: Goal Execution (Planning, Implementation, Testing, Deployment)
            await self.execute_goal_execution_phase()
            
            # Phase 4: Evaluation
            await self.execute_evaluation_phase()
            
            self.logger.info("✅ Improvement cycle completed successfully")
            
        except Exception as e:
            self.logger.error(f"❌ Improvement cycle failed: {e}")
            self.error_handler.handle_error(
                exception=e,
                severity=ErrorSeverity.HIGH,
                category=ErrorCategory.SYSTEM,
                service="improvement_orchestrator"
            )
        
        finally:
            self.active_improvement_cycle = False
            await self.save_cycle_metrics()
            
            # Wait before next cycle
            await asyncio.sleep(self.improvement_cycle_interval)
    
    async def execute_reflection_phase(self):
        """Execute reflection and analysis phase"""
        self.logger.info("🔍 Executing reflection phase")
        self.current_phase = ImprovementPhase.REFLECTION
        
        # Trigger reflection analysis
        insights = await self.reflection_engine.analyze_patterns()
        
        self.cycle_metrics["insights_generated"] = len(insights)
        self.cycle_metrics["phases_completed"].append("reflection")
        
        self.logger.info(f"Generated {len(insights)} insights from reflection")
        
        # Log critical insights
        critical_insights = [i for i in insights if i.severity == InsightSeverity.CRITICAL]
        if critical_insights:
            self.logger.warning(f"Found {len(critical_insights)} critical insights requiring immediate attention")
    
    async def execute_goal_generation_phase(self):
        """Execute goal generation phase"""
        self.logger.info("🎯 Executing goal generation phase")
        self.current_phase = ImprovementPhase.GOAL_GENERATION
        
        # Get unaddressed insights
        unaddressed_insights = self.reflection_engine.get_insights(addressed=False)
        
        # Generate goals from insights
        goals_created = 0
        for insight in unaddressed_insights[:5]:  # Limit to top 5 insights
            goal = await self.create_goal_from_insight(insight)
            if goal:
                goals_created += 1
        
        # Generate proactive improvement goals
        proactive_goals = await self.generate_proactive_goals()
        goals_created += len(proactive_goals)
        
        self.cycle_metrics["goals_created"] = goals_created
        self.cycle_metrics["phases_completed"].append("goal_generation")
        
        self.logger.info(f"Created {goals_created} improvement goals")
    
    async def execute_goal_execution_phase(self):
        """Execute goal execution phase"""
        self.logger.info("⚡ Executing goal execution phase")
        
        # Get pending goals sorted by priority
        pending_goals = self.goal_manager.get_goals_by_status(GoalStatus.PENDING)
        pending_goals.sort(key=lambda g: (g.priority.value, g.created_at), reverse=True)
        
        # Start goals up to concurrent limit
        active_goals = self.goal_manager.get_active_goals()
        available_slots = self.max_concurrent_goals - len(active_goals)
        
        for goal in pending_goals[:available_slots]:
            success = await self.goal_manager.start_goal(goal.id)
            if success:
                self.logger.info(f"Started goal: {goal.title}")
                # Execute goal implementation
                await self.execute_goal_implementation(goal)
        
        self.cycle_metrics["phases_completed"].append("goal_execution")
    
    async def execute_goal_implementation(self, goal: Goal):
        """Execute implementation for a specific goal"""
        self.logger.info(f"🔨 Implementing goal: {goal.title}")
        
        try:
            # Update goal status
            await self.goal_manager.update_goal(goal.id, status=GoalStatus.IN_PROGRESS)
            
            # Simulate implementation phases
            implementation_steps = [
                ("Planning", 20),
                ("Implementation", 60),
                ("Testing", 80),
                ("Deployment", 100)
            ]
            
            for step_name, progress in implementation_steps:
                self.logger.info(f"Goal {goal.title}: {step_name}")
                await self.goal_manager.update_progress(goal.id, progress, step_name)
                
                # Simulate work time
                await asyncio.sleep(1)  # In real implementation, this would be actual work
                
                # Check for cancellation or errors
                updated_goal = self.goal_manager.get_goal(goal.id)
                if updated_goal and updated_goal.status == GoalStatus.CANCELLED:
                    self.logger.info(f"Goal cancelled: {goal.title}")
                    return
            
            # Complete goal
            await self.goal_manager.complete_goal(goal.id, success=True)
            self.cycle_metrics["goals_completed"] += 1
            
            self.logger.info(f"✅ Completed goal: {goal.title}")
            
        except Exception as e:
            self.logger.error(f"❌ Failed to implement goal {goal.title}: {e}")
            await self.goal_manager.complete_goal(goal.id, success=False)
            
            # Add lesson learned
            goal.lessons_learned.append(f"Implementation failed: {str(e)}")
            await self.goal_manager.update_goal(goal.id, lessons_learned=goal.lessons_learned)
    
    async def execute_evaluation_phase(self):
        """Execute evaluation phase"""
        self.logger.info("📊 Executing evaluation phase")
        self.current_phase = ImprovementPhase.EVALUATION
        
        # Evaluate completed goals
        completed_goals = [
            goal for goal in self.goal_manager.goals.values()
            if goal.completed_at and goal.completed_at > self.cycle_start_time
        ]
        
        # Calculate success metrics
        total_goals = len(completed_goals)
        successful_goals = len([g for g in completed_goals if g.status == GoalStatus.COMPLETED])
        
        if total_goals > 0:
            success_rate = successful_goals / total_goals
            self.cycle_metrics["success_rate"] = success_rate
            
            avg_completion_time = sum([
                (g.completed_at - g.started_at).total_seconds()
                for g in completed_goals if g.started_at and g.completed_at
            ]) / len([g for g in completed_goals if g.started_at and g.completed_at])
            
            self.cycle_metrics["avg_completion_time"] = avg_completion_time
        
        # Mark insights as addressed if related goals were completed
        for goal in completed_goals:
            if goal.status == GoalStatus.COMPLETED and "insight_id" in goal.metadata:
                insight_id = goal.metadata["insight_id"]
                await self.reflection_engine.mark_insight_addressed(insight_id)
        
        self.cycle_metrics["phases_completed"].append("evaluation")
        
        # Generate cycle summary
        await self.generate_cycle_summary()
    
    async def create_goal_from_insight(self, insight: ReflectionInsight) -> Optional[Goal]:
        """Create a goal from a reflection insight"""
        try:
            # Determine goal priority based on insight severity
            priority_mapping = {
                InsightSeverity.CRITICAL: GoalPriority.CRITICAL,
                InsightSeverity.WARNING: GoalPriority.HIGH,
                InsightSeverity.INFO: GoalPriority.MEDIUM
            }
            
            # Determine goal category based on insight category
            category_mapping = {
                "performance": GoalCategory.PERFORMANCE,
                "error_analysis": GoalCategory.RELIABILITY,
                "system_health": GoalCategory.RELIABILITY,
                "user_feedback": GoalCategory.USER_EXPERIENCE,
                "resource_usage": GoalCategory.PERFORMANCE
            }
            
            goal = await self.goal_manager.create_goal(
                title=f"Address: {insight.title}",
                description=f"{insight.description}\n\nRoot causes: {', '.join(insight.root_causes)}",
                category=category_mapping.get(insight.category.value, GoalCategory.FUNCTIONALITY),
                priority=priority_mapping[insight.severity],
                success_criteria=insight.recommendations[:3],  # Use first 3 recommendations as criteria
                metadata={"insight_id": insight.id, "generated_from": "reflection"}
            )
            
            self.logger.info(f"Created goal from insight: {goal.title}")
            return goal
            
        except Exception as e:
            self.logger.error(f"Failed to create goal from insight {insight.id}: {e}")
            return None
    
    async def generate_proactive_goals(self) -> List[Goal]:
        """Generate proactive improvement goals"""
        goals = []
        
        # Get system statistics for proactive improvements
        goal_stats = self.goal_manager.get_goal_statistics()
        
        # Suggest performance optimization if completion times are high
        if goal_stats.get("average_completion_time", 0) > 3600:  # More than 1 hour
            goal = await self.goal_manager.create_goal(
                title="Optimize Goal Execution Performance",
                description="Improve the efficiency of goal execution to reduce completion times",
                category=GoalCategory.PERFORMANCE,
                priority=GoalPriority.MEDIUM,
                success_criteria=[
                    "Reduce average goal completion time by 25%",
                    "Implement parallel execution for independent goals",
                    "Add performance monitoring for goal execution"
                ],
                metadata={"generated_from": "proactive_analysis"}
            )
            goals.append(goal)
        
        # Suggest reliability improvements if failure rate is high
        completion_rate = goal_stats.get("completion_rate", 1.0)
        if completion_rate < 0.8:  # Less than 80% success rate
            goal = await self.goal_manager.create_goal(
                title="Improve Goal Success Rate",
                description="Analyze and address causes of goal failures to improve overall success rate",
                category=GoalCategory.RELIABILITY,
                priority=GoalPriority.HIGH,
                success_criteria=[
                    "Achieve 90%+ goal completion rate",
                    "Implement better error handling in goal execution",
                    "Add goal failure analysis and recovery"
                ],
                metadata={"generated_from": "proactive_analysis"}
            )
            goals.append(goal)
        
        # Suggest maintenance goals periodically
        if datetime.now().day == 1:  # First day of month
            goal = await self.goal_manager.create_goal(
                title="Monthly System Maintenance",
                description="Perform routine system maintenance and optimization",
                category=GoalCategory.MAINTENANCE,
                priority=GoalPriority.LOW,
                success_criteria=[
                    "Clean up old logs and temporary files",
                    "Update system dependencies",
                    "Optimize database performance",
                    "Review and update documentation"
                ],
                metadata={"generated_from": "scheduled_maintenance"}
            )
            goals.append(goal)
        
        return goals
    
    async def generate_cycle_summary(self):
        """Generate summary of the improvement cycle"""
        cycle_duration = (datetime.now() - self.cycle_start_time).total_seconds()
        self.cycle_metrics["duration_seconds"] = cycle_duration
        self.cycle_metrics["end_time"] = datetime.now().isoformat()
        
        summary = f"""
🔄 AURA Self-Improvement Cycle Summary
=====================================

Duration: {cycle_duration/3600:.1f} hours
Phases Completed: {', '.join(self.cycle_metrics['phases_completed'])}

📊 Metrics:
- Insights Generated: {self.cycle_metrics.get('insights_generated', 0)}
- Goals Created: {self.cycle_metrics.get('goals_created', 0)}
- Goals Completed: {self.cycle_metrics.get('goals_completed', 0)}
- Success Rate: {self.cycle_metrics.get('success_rate', 0)*100:.1f}%

⏱️  Performance:
- Avg Completion Time: {self.cycle_metrics.get('avg_completion_time', 0)/60:.1f} minutes

🎯 Next Cycle: {(datetime.now() + timedelta(seconds=self.improvement_cycle_interval)).strftime('%Y-%m-%d %H:%M')}
        """
        
        self.logger.info(summary)
    
    async def save_cycle_metrics(self):
        """Save cycle metrics for analysis"""
        try:
            from pathlib import Path
            import json
            
            metrics_dir = Path("data/improvement_cycles")
            metrics_dir.mkdir(parents=True, exist_ok=True)
            
            cycle_id = self.cycle_start_time.strftime("%Y%m%d_%H%M%S")
            metrics_file = metrics_dir / f"cycle_{cycle_id}.json"
            
            with open(metrics_file, 'w') as f:
                json.dump(self.cycle_metrics, f, indent=2)
            
            self.logger.debug(f"Saved cycle metrics to {metrics_file}")
            
        except Exception as e:
            self.logger.error(f"Failed to save cycle metrics: {e}")
    
    async def _on_goal_event(self, event: str, goal: Goal):
        """Handle goal events"""
        if event == "completed":
            self.logger.info(f"🎉 Goal completed: {goal.title}")
            
            # Trigger evaluation if this was part of current cycle
            if goal.created_at and goal.created_at > self.cycle_start_time:
                # Update cycle metrics
                if goal.status == GoalStatus.COMPLETED:
                    self.cycle_metrics["improvements_deployed"] += 1
    
    async def _on_reflection_event(self, event: str, data: Any):
        """Handle reflection events"""
        if event == "insight_generated":
            insight = data
            self.logger.info(f"💡 New insight: {insight.title} ({insight.severity.value})")
            
            # Create urgent goal for critical insights
            if insight.severity == InsightSeverity.CRITICAL:
                goal = await self.create_goal_from_insight(insight)
                if goal:
                    # Start immediately for critical issues
                    await self.goal_manager.start_goal(goal.id)
                    asyncio.create_task(self.execute_goal_implementation(goal))
    
    def get_orchestration_status(self) -> Dict[str, Any]:
        """Get current orchestration status"""
        return {
            "active_cycle": self.active_improvement_cycle,
            "current_phase": self.current_phase.value if self.current_phase else None,
            "cycle_start_time": self.cycle_start_time.isoformat() if self.cycle_start_time else None,
            "cycle_metrics": self.cycle_metrics,
            "active_goals_count": len(self.goal_manager.get_active_goals()),
            "pending_goals_count": len(self.goal_manager.get_goals_by_status(GoalStatus.PENDING)),
            "unaddressed_insights_count": len(self.reflection_engine.get_insights(addressed=False))
        }
    
    async def trigger_immediate_improvement(self, reason: str = "Manual trigger"):
        """Trigger an immediate improvement cycle"""
        self.logger.info(f"🚨 Triggering immediate improvement cycle: {reason}")
        
        if self.active_improvement_cycle:
            self.logger.warning("Improvement cycle already active, skipping immediate trigger")
            return False
        
        # Start immediate cycle
        asyncio.create_task(self.start_improvement_cycle())
        return True
    
    async def pause_orchestration(self):
        """Pause the orchestration process"""
        self.logger.info("⏸️  Pausing improvement orchestration")
        self.active_improvement_cycle = False
    
    async def resume_orchestration(self):
        """Resume the orchestration process"""
        self.logger.info("▶️  Resuming improvement orchestration")
        if not self.active_improvement_cycle:
            asyncio.create_task(self.start_improvement_cycle())

# Global improvement orchestrator instance
_global_improvement_orchestrator: Optional[ImprovementOrchestrator] = None

def get_improvement_orchestrator() -> ImprovementOrchestrator:
    """Get global improvement orchestrator instance"""
    global _global_improvement_orchestrator
    if _global_improvement_orchestrator is None:
        _global_improvement_orchestrator = ImprovementOrchestrator()
    return _global_improvement_orchestrator