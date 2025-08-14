"""
AURA Goal Management System
Manages self-improvement goals and tracks progress
"""

import asyncio
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from enum import Enum
from dataclasses import dataclass, field, asdict
from pathlib import Path
import logging

class GoalStatus(Enum):
    PENDING = "pending"
    ACTIVE = "active"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    BLOCKED = "blocked"

class GoalPriority(Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4

class GoalCategory(Enum):
    PERFORMANCE = "performance"
    FUNCTIONALITY = "functionality"
    USER_EXPERIENCE = "user_experience"
    RELIABILITY = "reliability"
    SECURITY = "security"
    MAINTENANCE = "maintenance"

@dataclass
class GoalMetrics:
    """Metrics for tracking goal progress"""
    success_rate: float = 0.0
    completion_time: Optional[float] = None
    resource_usage: Dict[str, float] = field(default_factory=dict)
    user_satisfaction: Optional[float] = None
    performance_impact: Dict[str, float] = field(default_factory=dict)

@dataclass
class Goal:
    """Represents a self-improvement goal"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    description: str = ""
    category: GoalCategory = GoalCategory.FUNCTIONALITY
    priority: GoalPriority = GoalPriority.MEDIUM
    status: GoalStatus = GoalStatus.PENDING
    
    # Goal definition
    success_criteria: List[str] = field(default_factory=list)
    acceptance_tests: List[str] = field(default_factory=list)
    constraints: List[str] = field(default_factory=list)
    
    # Relationships
    parent_goal_id: Optional[str] = None
    sub_goal_ids: List[str] = field(default_factory=list)
    dependency_ids: List[str] = field(default_factory=list)
    
    # Tracking
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    deadline: Optional[datetime] = None
    
    # Progress
    progress_percentage: float = 0.0
    current_step: str = ""
    steps_completed: List[str] = field(default_factory=list)
    steps_remaining: List[str] = field(default_factory=list)
    
    # Results
    metrics: GoalMetrics = field(default_factory=GoalMetrics)
    artifacts: List[str] = field(default_factory=list)  # Files, code, etc.
    lessons_learned: List[str] = field(default_factory=list)
    
    # Metadata
    tags: Set[str] = field(default_factory=set)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert goal to dictionary"""
        data = asdict(self)
        # Convert datetime objects to ISO strings
        for field_name in ['created_at', 'started_at', 'completed_at', 'deadline']:
            if data[field_name]:
                data[field_name] = data[field_name].isoformat()
        # Convert enums to values
        data['status'] = self.status.value
        data['priority'] = self.priority.value
        data['category'] = self.category.value
        # Convert set to list
        data['tags'] = list(self.tags)
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Goal':
        """Create goal from dictionary"""
        # Convert ISO strings back to datetime objects
        for field_name in ['created_at', 'started_at', 'completed_at', 'deadline']:
            if data.get(field_name):
                data[field_name] = datetime.fromisoformat(data[field_name])
        
        # Convert enum values back to enums
        if 'status' in data:
            data['status'] = GoalStatus(data['status'])
        if 'priority' in data:
            data['priority'] = GoalPriority(data['priority'])
        if 'category' in data:
            data['category'] = GoalCategory(data['category'])
        
        # Convert list back to set
        if 'tags' in data:
            data['tags'] = set(data['tags'])
        
        # Handle metrics
        if 'metrics' in data and isinstance(data['metrics'], dict):
            data['metrics'] = GoalMetrics(**data['metrics'])
        
        return cls(**data)

class GoalManager:
    """Manages self-improvement goals"""
    
    def __init__(self, data_dir: str = "data/goals"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        self.goals: Dict[str, Goal] = {}
        self.active_goals: Set[str] = set()
        self.goal_callbacks: List[callable] = []
        
        self.logger = logging.getLogger("goal_manager")
        
        # Load existing goals
        asyncio.create_task(self.load_goals())
    
    async def load_goals(self):
        """Load goals from storage"""
        try:
            goals_file = self.data_dir / "goals.json"
            if goals_file.exists():
                with open(goals_file, 'r') as f:
                    goals_data = json.load(f)
                
                for goal_data in goals_data:
                    goal = Goal.from_dict(goal_data)
                    self.goals[goal.id] = goal
                    
                    if goal.status == GoalStatus.ACTIVE:
                        self.active_goals.add(goal.id)
                
                self.logger.info(f"Loaded {len(self.goals)} goals")
        
        except Exception as e:
            self.logger.error(f"Failed to load goals: {e}")
    
    async def save_goals(self):
        """Save goals to storage"""
        try:
            goals_file = self.data_dir / "goals.json"
            goals_data = [goal.to_dict() for goal in self.goals.values()]
            
            with open(goals_file, 'w') as f:
                json.dump(goals_data, f, indent=2)
            
            self.logger.debug(f"Saved {len(self.goals)} goals")
        
        except Exception as e:
            self.logger.error(f"Failed to save goals: {e}")
    
    async def create_goal(
        self,
        title: str,
        description: str,
        category: GoalCategory = GoalCategory.FUNCTIONALITY,
        priority: GoalPriority = GoalPriority.MEDIUM,
        success_criteria: List[str] = None,
        deadline: Optional[datetime] = None,
        parent_goal_id: Optional[str] = None,
        **kwargs
    ) -> Goal:
        """Create a new goal"""
        
        goal = Goal(
            title=title,
            description=description,
            category=category,
            priority=priority,
            success_criteria=success_criteria or [],
            deadline=deadline,
            parent_goal_id=parent_goal_id,
            **kwargs
        )
        
        # Add to parent's sub-goals if specified
        if parent_goal_id and parent_goal_id in self.goals:
            self.goals[parent_goal_id].sub_goal_ids.append(goal.id)
        
        self.goals[goal.id] = goal
        await self.save_goals()
        
        # Notify callbacks
        await self._notify_goal_callbacks("created", goal)
        
        self.logger.info(f"Created goal: {goal.title} ({goal.id})")
        return goal
    
    async def update_goal(self, goal_id: str, **updates) -> Optional[Goal]:
        """Update an existing goal"""
        if goal_id not in self.goals:
            return None
        
        goal = self.goals[goal_id]
        old_status = goal.status
        
        # Apply updates
        for key, value in updates.items():
            if hasattr(goal, key):
                setattr(goal, key, value)
        
        # Handle status changes
        if 'status' in updates and updates['status'] != old_status:
            await self._handle_status_change(goal, old_status)
        
        await self.save_goals()
        await self._notify_goal_callbacks("updated", goal)
        
        self.logger.info(f"Updated goal: {goal.title} ({goal.id})")
        return goal
    
    async def start_goal(self, goal_id: str) -> bool:
        """Start working on a goal"""
        if goal_id not in self.goals:
            return False
        
        goal = self.goals[goal_id]
        
        # Check dependencies
        if not await self._check_dependencies(goal):
            goal.status = GoalStatus.BLOCKED
            await self.save_goals()
            return False
        
        goal.status = GoalStatus.ACTIVE
        goal.started_at = datetime.now()
        self.active_goals.add(goal_id)
        
        await self.save_goals()
        await self._notify_goal_callbacks("started", goal)
        
        self.logger.info(f"Started goal: {goal.title} ({goal.id})")
        return True
    
    async def complete_goal(self, goal_id: str, success: bool = True) -> bool:
        """Complete a goal"""
        if goal_id not in self.goals:
            return False
        
        goal = self.goals[goal_id]
        goal.completed_at = datetime.now()
        goal.progress_percentage = 100.0
        goal.status = GoalStatus.COMPLETED if success else GoalStatus.FAILED
        
        if goal_id in self.active_goals:
            self.active_goals.remove(goal_id)
        
        # Calculate completion time
        if goal.started_at:
            completion_time = (goal.completed_at - goal.started_at).total_seconds()
            goal.metrics.completion_time = completion_time
        
        await self.save_goals()
        await self._notify_goal_callbacks("completed", goal)
        
        self.logger.info(f"Completed goal: {goal.title} ({goal.id}) - {'Success' if success else 'Failed'}")
        return True
    
    async def cancel_goal(self, goal_id: str, reason: str = "") -> bool:
        """Cancel a goal"""
        if goal_id not in self.goals:
            return False
        
        goal = self.goals[goal_id]
        goal.status = GoalStatus.CANCELLED
        
        if reason:
            goal.lessons_learned.append(f"Cancelled: {reason}")
        
        if goal_id in self.active_goals:
            self.active_goals.remove(goal_id)
        
        await self.save_goals()
        await self._notify_goal_callbacks("cancelled", goal)
        
        self.logger.info(f"Cancelled goal: {goal.title} ({goal.id})")
        return True
    
    async def update_progress(self, goal_id: str, percentage: float, current_step: str = "") -> bool:
        """Update goal progress"""
        if goal_id not in self.goals:
            return False
        
        goal = self.goals[goal_id]
        goal.progress_percentage = max(0, min(100, percentage))
        
        if current_step:
            goal.current_step = current_step
        
        # Auto-complete if 100%
        if percentage >= 100:
            await self.complete_goal(goal_id, success=True)
        
        await self.save_goals()
        await self._notify_goal_callbacks("progress", goal)
        
        return True
    
    def get_goal(self, goal_id: str) -> Optional[Goal]:
        """Get a goal by ID"""
        return self.goals.get(goal_id)
    
    def get_goals_by_status(self, status: GoalStatus) -> List[Goal]:
        """Get goals by status"""
        return [goal for goal in self.goals.values() if goal.status == status]
    
    def get_goals_by_category(self, category: GoalCategory) -> List[Goal]:
        """Get goals by category"""
        return [goal for goal in self.goals.values() if goal.category == category]
    
    def get_goals_by_priority(self, priority: GoalPriority) -> List[Goal]:
        """Get goals by priority"""
        return [goal for goal in self.goals.values() if goal.priority == priority]
    
    def get_active_goals(self) -> List[Goal]:
        """Get currently active goals"""
        return [self.goals[goal_id] for goal_id in self.active_goals if goal_id in self.goals]
    
    def get_overdue_goals(self) -> List[Goal]:
        """Get overdue goals"""
        now = datetime.now()
        return [
            goal for goal in self.goals.values()
            if goal.deadline and goal.deadline < now and goal.status not in [GoalStatus.COMPLETED, GoalStatus.CANCELLED]
        ]
    
    def get_goal_hierarchy(self, goal_id: str) -> Dict[str, Any]:
        """Get goal hierarchy (parent and children)"""
        if goal_id not in self.goals:
            return {}
        
        goal = self.goals[goal_id]
        
        hierarchy = {
            "goal": goal,
            "parent": self.goals.get(goal.parent_goal_id) if goal.parent_goal_id else None,
            "children": [self.goals[child_id] for child_id in goal.sub_goal_ids if child_id in self.goals],
            "dependencies": [self.goals[dep_id] for dep_id in goal.dependency_ids if dep_id in self.goals]
        }
        
        return hierarchy
    
    async def suggest_goals(self, context: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Suggest new goals based on system state and history"""
        suggestions = []
        
        # Analyze current system state
        context = context or {}
        
        # Performance improvement suggestions
        if context.get("high_response_times"):
            suggestions.append({
                "title": "Optimize Response Times",
                "description": "Improve system response times by optimizing slow components",
                "category": GoalCategory.PERFORMANCE,
                "priority": GoalPriority.HIGH,
                "success_criteria": ["Average response time < 500ms", "95th percentile < 1s"]
            })
        
        # Reliability suggestions
        if context.get("error_rate", 0) > 0.05:  # 5% error rate
            suggestions.append({
                "title": "Reduce Error Rate",
                "description": "Investigate and fix sources of system errors",
                "category": GoalCategory.RELIABILITY,
                "priority": GoalPriority.HIGH,
                "success_criteria": ["Error rate < 1%", "No critical errors for 24h"]
            })
        
        # Feature suggestions based on user feedback
        if context.get("user_requests"):
            for request in context["user_requests"]:
                suggestions.append({
                    "title": f"Implement {request['feature']}",
                    "description": f"Add requested feature: {request['description']}",
                    "category": GoalCategory.FUNCTIONALITY,
                    "priority": GoalPriority.MEDIUM,
                    "success_criteria": [f"Feature {request['feature']} is functional", "User acceptance test passes"]
                })
        
        return suggestions
    
    async def _check_dependencies(self, goal: Goal) -> bool:
        """Check if goal dependencies are satisfied"""
        for dep_id in goal.dependency_ids:
            if dep_id in self.goals:
                dep_goal = self.goals[dep_id]
                if dep_goal.status != GoalStatus.COMPLETED:
                    return False
        return True
    
    async def _handle_status_change(self, goal: Goal, old_status: GoalStatus):
        """Handle goal status changes"""
        if goal.status == GoalStatus.ACTIVE and old_status != GoalStatus.ACTIVE:
            self.active_goals.add(goal.id)
            goal.started_at = datetime.now()
        
        elif goal.status != GoalStatus.ACTIVE and old_status == GoalStatus.ACTIVE:
            self.active_goals.discard(goal.id)
    
    def add_goal_callback(self, callback: callable):
        """Add callback for goal events"""
        self.goal_callbacks.append(callback)
    
    async def _notify_goal_callbacks(self, event: str, goal: Goal):
        """Notify goal event callbacks"""
        for callback in self.goal_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(event, goal)
                else:
                    callback(event, goal)
            except Exception as e:
                self.logger.error(f"Goal callback error: {e}")
    
    def get_goal_statistics(self) -> Dict[str, Any]:
        """Get goal statistics"""
        total_goals = len(self.goals)
        if total_goals == 0:
            return {"total_goals": 0}
        
        status_counts = {}
        category_counts = {}
        priority_counts = {}
        
        completed_goals = []
        total_completion_time = 0
        
        for goal in self.goals.values():
            # Status counts
            status_counts[goal.status.value] = status_counts.get(goal.status.value, 0) + 1
            
            # Category counts
            category_counts[goal.category.value] = category_counts.get(goal.category.value, 0) + 1
            
            # Priority counts
            priority_counts[goal.priority.value] = priority_counts.get(goal.priority.value, 0) + 1
            
            # Completion metrics
            if goal.status == GoalStatus.COMPLETED and goal.metrics.completion_time:
                completed_goals.append(goal)
                total_completion_time += goal.metrics.completion_time
        
        avg_completion_time = total_completion_time / len(completed_goals) if completed_goals else 0
        
        return {
            "total_goals": total_goals,
            "status_distribution": status_counts,
            "category_distribution": category_counts,
            "priority_distribution": priority_counts,
            "completion_rate": len(completed_goals) / total_goals,
            "average_completion_time": avg_completion_time,
            "active_goals_count": len(self.active_goals),
            "overdue_goals_count": len(self.get_overdue_goals())
        }

# Global goal manager instance
_global_goal_manager: Optional[GoalManager] = None

def get_goal_manager() -> GoalManager:
    """Get global goal manager instance"""
    global _global_goal_manager
    if _global_goal_manager is None:
        _global_goal_manager = GoalManager()
    return _global_goal_manager