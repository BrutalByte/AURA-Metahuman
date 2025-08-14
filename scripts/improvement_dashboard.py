#!/usr/bin/env python3
"""
AURA Self-Improvement Dashboard
Interactive dashboard for monitoring and managing self-improvement
"""

import asyncio
import sys
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional
import logging

# Add core modules to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core_modules.self_improvement import (
    get_goal_manager, get_reflection_engine, get_improvement_orchestrator,
    GoalStatus, GoalPriority, GoalCategory, InsightSeverity
)

class ImprovementDashboard:
    """Interactive dashboard for AURA self-improvement system"""
    
    def __init__(self):
        self.goal_manager = get_goal_manager()
        self.reflection_engine = get_reflection_engine()
        self.orchestrator = get_improvement_orchestrator()
        
        self.running = False
        self.refresh_interval = 5  # seconds
    
    def clear_screen(self):
        """Clear terminal screen"""
        import os
        os.system('cls' if os.name == 'nt' else 'clear')
    
    def print_header(self):
        """Print dashboard header"""
        print("=" * 80)
        print("                    AURA Self-Improvement Dashboard")
        print("=" * 80)
        print(f"Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print()
    
    def print_orchestration_status(self):
        """Print orchestration status"""
        status = self.orchestrator.get_orchestration_status()
        
        print("🤖 ORCHESTRATION STATUS")
        print("-" * 40)
        
        # Active cycle indicator
        if status["active_cycle"]:
            print("✅ Active Cycle: Running")
            print(f"   Current Phase: {status['current_phase'].title()}")
            if status["cycle_start_time"]:
                start_time = datetime.fromisoformat(status["cycle_start_time"])
                duration = datetime.now() - start_time
                print(f"   Duration: {duration.total_seconds()/3600:.1f} hours")
        else:
            print("⏸️  Active Cycle: Paused")
        
        # Cycle metrics
        if status["cycle_metrics"]:
            metrics = status["cycle_metrics"]
            print(f"   Insights Generated: {metrics.get('insights_generated', 0)}")
            print(f"   Goals Created: {metrics.get('goals_created', 0)}")
            print(f"   Goals Completed: {metrics.get('goals_completed', 0)}")
            if "success_rate" in metrics:
                print(f"   Success Rate: {metrics['success_rate']*100:.1f}%")
        
        print()
    
    def print_goals_overview(self):
        """Print goals overview"""
        print("🎯 GOALS OVERVIEW")
        print("-" * 40)
        
        # Get goal statistics
        stats = self.goal_manager.get_goal_statistics()
        
        print(f"Total Goals: {stats['total_goals']}")
        print(f"Active Goals: {stats['active_goals_count']}")
        print(f"Completion Rate: {stats['completion_rate']*100:.1f}%")
        
        if stats['average_completion_time'] > 0:
            print(f"Avg Completion Time: {stats['average_completion_time']/3600:.1f} hours")
        
        # Status distribution
        if stats['status_distribution']:
            print("\nStatus Distribution:")
            for status, count in stats['status_distribution'].items():
                print(f"  {status.title()}: {count}")
        
        # Priority distribution
        if stats['priority_distribution']:
            print("\nPriority Distribution:")
            for priority, count in stats['priority_distribution'].items():
                print(f"  Priority {priority}: {count}")
        
        print()
    
    def print_active_goals(self):
        """Print active goals"""
        active_goals = self.goal_manager.get_active_goals()
        
        print("⚡ ACTIVE GOALS")
        print("-" * 40)
        
        if not active_goals:
            print("No active goals")
        else:
            for goal in active_goals[:5]:  # Show top 5
                priority_icon = {
                    GoalPriority.CRITICAL: "🔴",
                    GoalPriority.HIGH: "🟠", 
                    GoalPriority.MEDIUM: "🟡",
                    GoalPriority.LOW: "🟢"
                }.get(goal.priority, "⚪")
                
                print(f"{priority_icon} {goal.title}")
                print(f"   Progress: {goal.progress_percentage:.1f}%")
                print(f"   Current Step: {goal.current_step}")
                if goal.started_at:
                    duration = datetime.now() - goal.started_at
                    print(f"   Running: {duration.total_seconds()/3600:.1f} hours")
                print()
        
        print()
    
    def print_recent_insights(self):
        """Print recent insights"""
        insights = self.reflection_engine.get_insights()[:5]  # Last 5 insights
        
        print("💡 RECENT INSIGHTS")
        print("-" * 40)
        
        if not insights:
            print("No insights generated yet")
        else:
            for insight in insights:
                severity_icon = {
                    InsightSeverity.CRITICAL: "🔴",
                    InsightSeverity.WARNING: "🟠",
                    InsightSeverity.INFO: "🔵"
                }.get(insight.severity, "⚪")
                
                status_icon = "✅" if insight.addressed else "❌"
                
                print(f"{severity_icon} {status_icon} {insight.title}")
                print(f"   {insight.description[:60]}...")
                print(f"   Category: {insight.category.value.title()}")
                print(f"   Created: {insight.created_at.strftime('%Y-%m-%d %H:%M')}")
                print()
        
        print()
    
    def print_system_health(self):
        """Print system health summary"""
        print("🏥 SYSTEM HEALTH")
        print("-" * 40)
        
        # Get reflection summary
        reflection_summary = self.reflection_engine.get_reflection_summary()
        
        print(f"Unaddressed Insights: {reflection_summary['unaddressed_insights']}")
        print(f"Data Points Collected: {reflection_summary['data_points_collected']}")
        
        if reflection_summary['last_analysis']:
            last_analysis = datetime.fromisoformat(reflection_summary['last_analysis'])
            time_since = datetime.now() - last_analysis
            print(f"Last Analysis: {time_since.total_seconds()/3600:.1f} hours ago")
        
        # Critical insights
        critical_insights = self.reflection_engine.get_insights(
            severity=InsightSeverity.CRITICAL, 
            addressed=False
        )
        
        if critical_insights:
            print(f"🚨 {len(critical_insights)} Critical Issues Need Attention!")
        else:
            print("✅ No critical issues detected")
        
        print()
    
    def print_quick_actions(self):
        """Print available quick actions"""
        print("🚀 QUICK ACTIONS")
        print("-" * 40)
        print("  r - Refresh dashboard")
        print("  g - Show all goals")
        print("  i - Show all insights")
        print("  t - Trigger immediate improvement")
        print("  p - Pause/Resume orchestration")
        print("  s - Show detailed statistics")
        print("  c - Create manual goal")
        print("  q - Quit dashboard")
        print()
    
    async def display_dashboard(self):
        """Display the complete dashboard"""
        self.clear_screen()
        self.print_header()
        self.print_orchestration_status()
        self.print_goals_overview()
        self.print_active_goals()
        self.print_recent_insights()
        self.print_system_health()
        self.print_quick_actions()
    
    async def show_all_goals(self):
        """Show detailed goals view"""
        self.clear_screen()
        print("🎯 ALL GOALS")
        print("=" * 60)
        
        # Group goals by status
        for status in GoalStatus:
            goals = self.goal_manager.get_goals_by_status(status)
            if goals:
                print(f"\n{status.value.upper()} ({len(goals)} goals):")
                print("-" * 30)
                
                for goal in goals:
                    priority_icon = {
                        GoalPriority.CRITICAL: "🔴",
                        GoalPriority.HIGH: "🟠",
                        GoalPriority.MEDIUM: "🟡", 
                        GoalPriority.LOW: "🟢"
                    }.get(goal.priority, "⚪")
                    
                    print(f"{priority_icon} {goal.title}")
                    print(f"   Category: {goal.category.value.title()}")
                    print(f"   Progress: {goal.progress_percentage:.1f}%")
                    print(f"   Created: {goal.created_at.strftime('%Y-%m-%d %H:%M')}")
                    
                    if goal.description:
                        print(f"   Description: {goal.description[:80]}...")
                    
                    if goal.success_criteria:
                        print(f"   Success Criteria: {len(goal.success_criteria)} defined")
                    
                    print()
        
        input("\nPress Enter to return to dashboard...")
    
    async def show_all_insights(self):
        """Show detailed insights view"""
        self.clear_screen()
        print("💡 ALL INSIGHTS")
        print("=" * 60)
        
        insights = self.reflection_engine.get_insights()
        
        if not insights:
            print("No insights generated yet")
        else:
            # Group by severity
            for severity in InsightSeverity:
                severity_insights = [i for i in insights if i.severity == severity]
                if severity_insights:
                    severity_icon = {
                        InsightSeverity.CRITICAL: "🔴",
                        InsightSeverity.WARNING: "🟠",
                        InsightSeverity.INFO: "🔵"
                    }.get(severity, "⚪")
                    
                    print(f"\n{severity_icon} {severity.value.upper()} ({len(severity_insights)} insights):")
                    print("-" * 40)
                    
                    for insight in severity_insights[:10]:  # Show top 10 per severity
                        status_icon = "✅" if insight.addressed else "❌"
                        
                        print(f"{status_icon} {insight.title}")
                        print(f"   {insight.description}")
                        print(f"   Category: {insight.category.value.title()}")
                        print(f"   Confidence: {insight.confidence_score:.1f}")
                        print(f"   Created: {insight.created_at.strftime('%Y-%m-%d %H:%M')}")
                        
                        if insight.recommendations:
                            print(f"   Recommendations: {len(insight.recommendations)} provided")
                        
                        print()
        
        input("\nPress Enter to return to dashboard...")
    
    async def trigger_improvement(self):
        """Trigger immediate improvement cycle"""
        print("🚨 Triggering immediate improvement cycle...")
        
        success = await self.orchestrator.trigger_immediate_improvement("Manual dashboard trigger")
        
        if success:
            print("✅ Improvement cycle triggered successfully!")
        else:
            print("⚠️  Improvement cycle already active or failed to trigger")
        
        input("\nPress Enter to continue...")
    
    async def toggle_orchestration(self):
        """Toggle orchestration pause/resume"""
        status = self.orchestrator.get_orchestration_status()
        
        if status["active_cycle"]:
            print("⏸️  Pausing orchestration...")
            await self.orchestrator.pause_orchestration()
            print("✅ Orchestration paused")
        else:
            print("▶️  Resuming orchestration...")
            await self.orchestrator.resume_orchestration()
            print("✅ Orchestration resumed")
        
        input("\nPress Enter to continue...")
    
    async def show_statistics(self):
        """Show detailed statistics"""
        self.clear_screen()
        print("📊 DETAILED STATISTICS")
        print("=" * 60)
        
        # Goal statistics
        goal_stats = self.goal_manager.get_goal_statistics()
        print("🎯 Goal Statistics:")
        print(f"   Total Goals: {goal_stats['total_goals']}")
        print(f"   Completion Rate: {goal_stats['completion_rate']*100:.1f}%")
        print(f"   Active Goals: {goal_stats['active_goals_count']}")
        print(f"   Overdue Goals: {goal_stats['overdue_goals_count']}")
        
        if goal_stats['average_completion_time'] > 0:
            print(f"   Average Completion Time: {goal_stats['average_completion_time']/3600:.1f} hours")
        
        # Reflection statistics
        reflection_stats = self.reflection_engine.get_reflection_summary()
        print(f"\n💡 Reflection Statistics:")
        print(f"   Total Insights: {reflection_stats['total_insights']}")
        print(f"   Unaddressed Insights: {reflection_stats['unaddressed_insights']}")
        print(f"   Data Points: {reflection_stats['data_points_collected']}")
        
        # Orchestration statistics
        orchestration_status = self.orchestrator.get_orchestration_status()
        print(f"\n🤖 Orchestration Statistics:")
        print(f"   Active Cycle: {orchestration_status['active_cycle']}")
        print(f"   Current Phase: {orchestration_status.get('current_phase', 'None')}")
        
        if orchestration_status['cycle_metrics']:
            metrics = orchestration_status['cycle_metrics']
            print(f"   Cycle Insights: {metrics.get('insights_generated', 0)}")
            print(f"   Cycle Goals Created: {metrics.get('goals_created', 0)}")
            print(f"   Cycle Goals Completed: {metrics.get('goals_completed', 0)}")
        
        input("\nPress Enter to return to dashboard...")
    
    async def create_manual_goal(self):
        """Create a manual goal"""
        print("📝 CREATE MANUAL GOAL")
        print("=" * 40)
        
        try:
            title = input("Goal Title: ").strip()
            if not title:
                print("❌ Title is required")
                return
            
            description = input("Description: ").strip()
            
            # Category selection
            print("\nCategories:")
            categories = list(GoalCategory)
            for i, cat in enumerate(categories):
                print(f"  {i+1}. {cat.value.title()}")
            
            cat_choice = input("Select category (1-{}): ".format(len(categories))).strip()
            try:
                category = categories[int(cat_choice) - 1]
            except (ValueError, IndexError):
                category = GoalCategory.FUNCTIONALITY
            
            # Priority selection
            print("\nPriorities:")
            priorities = list(GoalPriority)
            for i, pri in enumerate(priorities):
                print(f"  {i+1}. {pri.name.title()}")
            
            pri_choice = input("Select priority (1-{}): ".format(len(priorities))).strip()
            try:
                priority = priorities[int(pri_choice) - 1]
            except (ValueError, IndexError):
                priority = GoalPriority.MEDIUM
            
            # Success criteria
            print("\nSuccess Criteria (one per line, empty line to finish):")
            success_criteria = []
            while True:
                criterion = input("  - ").strip()
                if not criterion:
                    break
                success_criteria.append(criterion)
            
            # Create goal
            goal = await self.goal_manager.create_goal(
                title=title,
                description=description,
                category=category,
                priority=priority,
                success_criteria=success_criteria,
                metadata={"created_via": "dashboard"}
            )
            
            print(f"\n✅ Goal created successfully!")
            print(f"   ID: {goal.id}")
            print(f"   Title: {goal.title}")
            
            # Ask if should start immediately
            start_now = input("\nStart this goal immediately? (y/N): ").strip().lower()
            if start_now == 'y':
                success = await self.goal_manager.start_goal(goal.id)
                if success:
                    print("✅ Goal started!")
                else:
                    print("⚠️  Failed to start goal (check dependencies)")
        
        except KeyboardInterrupt:
            print("\n❌ Goal creation cancelled")
        except Exception as e:
            print(f"\n❌ Error creating goal: {e}")
        
        input("\nPress Enter to continue...")
    
    async def interactive_mode(self):
        """Run interactive dashboard"""
        self.running = True
        
        print("🚀 Starting AURA Self-Improvement Dashboard...")
        print("Press Ctrl+C to exit")
        
        try:
            while self.running:
                await self.display_dashboard()
                
                # Get user input with timeout
                try:
                    print("Enter command (or wait 30s for auto-refresh): ", end='', flush=True)
                    
                    # Simple input handling
                    import select
                    import sys
                    
                    if sys.platform != 'win32':
                        # Unix-like systems
                        ready, _, _ = select.select([sys.stdin], [], [], 30)
                        if ready:
                            command = sys.stdin.readline().strip().lower()
                        else:
                            command = 'r'  # Auto-refresh
                    else:
                        # Windows - just use regular input for now
                        command = input().strip().lower()
                    
                    # Handle commands
                    if command == 'q':
                        break
                    elif command == 'r' or command == '':
                        continue  # Refresh
                    elif command == 'g':
                        await self.show_all_goals()
                    elif command == 'i':
                        await self.show_all_insights()
                    elif command == 't':
                        await self.trigger_improvement()
                    elif command == 'p':
                        await self.toggle_orchestration()
                    elif command == 's':
                        await self.show_statistics()
                    elif command == 'c':
                        await self.create_manual_goal()
                    else:
                        print(f"Unknown command: {command}")
                        input("Press Enter to continue...")
                
                except KeyboardInterrupt:
                    break
                except Exception as e:
                    print(f"Error: {e}")
                    await asyncio.sleep(1)
        
        except KeyboardInterrupt:
            pass
        
        print("\n👋 Exiting dashboard...")
        self.running = False
    
    async def single_view(self):
        """Single dashboard view (non-interactive)"""
        await self.display_dashboard()

async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="AURA Self-Improvement Dashboard")
    parser.add_argument('--interactive', '-i', action='store_true',
                       help='Run in interactive mode')
    parser.add_argument('--json', '-j', action='store_true',
                       help='Output status as JSON')
    
    args = parser.parse_args()
    
    dashboard = ImprovementDashboard()
    
    try:
        if args.json:
            # JSON output mode
            goal_manager = get_goal_manager()
            reflection_engine = get_reflection_engine()
            orchestrator = get_improvement_orchestrator()
            
            status = {
                "timestamp": datetime.now().isoformat(),
                "orchestration": orchestrator.get_orchestration_status(),
                "goals": goal_manager.get_goal_statistics(),
                "reflection": reflection_engine.get_reflection_summary()
            }
            
            print(json.dumps(status, indent=2))
        
        elif args.interactive:
            # Interactive mode
            await dashboard.interactive_mode()
        
        else:
            # Single view
            await dashboard.single_view()
    
    except Exception as e:
        print(f"❌ Dashboard error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())