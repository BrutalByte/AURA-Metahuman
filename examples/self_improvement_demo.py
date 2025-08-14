#!/usr/bin/env python3
"""
AURA Self-Improvement System Demo
Demonstrates the autonomous self-improvement capabilities
"""

import asyncio
import sys
import logging
from datetime import datetime, timedelta
from pathlib import Path

# Add core modules to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core_modules.self_improvement import (
    get_goal_manager, get_reflection_engine, get_improvement_orchestrator,
    GoalCategory, GoalPriority, ReflectionType, InsightSeverity
)

class SelfImprovementDemo:
    """Demonstration of AURA's self-improvement capabilities"""
    
    def __init__(self):
        self.goal_manager = get_goal_manager()
        self.reflection_engine = get_reflection_engine()
        self.orchestrator = get_improvement_orchestrator()
        
        # Setup logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger("demo")
    
    async def run_demo(self):
        """Run the complete self-improvement demo"""
        print("🚀 AURA Self-Improvement System Demo")
        print("=" * 50)
        print()
        
        # Step 1: Simulate system issues
        await self.simulate_system_issues()
        
        # Step 2: Trigger reflection and analysis
        await self.demonstrate_reflection()
        
        # Step 3: Show goal generation from insights
        await self.demonstrate_goal_generation()
        
        # Step 4: Execute goals
        await self.demonstrate_goal_execution()
        
        # Step 5: Show system improvement
        await self.demonstrate_improvement_results()
        
        print("✅ Demo completed! AURA has successfully demonstrated autonomous self-improvement.")
    
    async def simulate_system_issues(self):
        """Simulate various system issues for demonstration"""
        print("🔧 Step 1: Simulating System Issues")
        print("-" * 30)
        
        # Simulate high error rates
        print("📊 Simulating high error rates...")
        await self.reflection_engine.collect_system_data()
        
        # Add mock error data
        from core_modules.self_improvement.reflection_engine import ReflectionData
        
        error_data = ReflectionData(
            timestamp=datetime.now(),
            data_type=ReflectionType.ERROR_ANALYSIS,
            source="demo_simulation",
            data={
                "stats": {
                    "total_errors": 45,
                    "by_severity": {"critical": 5, "high": 15, "medium": 25},
                    "by_category": {"service": 20, "network": 15, "configuration": 10}
                },
                "recent_errors": [
                    {"message": "Service connection timeout", "category": "service"},
                    {"message": "Network unreachable", "category": "network"},
                    {"message": "Invalid configuration", "category": "configuration"}
                ]
            }
        )
        self.reflection_engine.reflection_data.append(error_data)
        
        # Simulate performance issues
        print("⚡ Simulating performance degradation...")
        
        perf_data = ReflectionData(
            timestamp=datetime.now(),
            data_type=ReflectionType.PERFORMANCE,
            source="demo_simulation",
            data={
                "system": {
                    "cpu_percent": 87.5,
                    "memory_percent": 92.3,
                    "disk_percent": 78.1
                },
                "process": {
                    "memory_rss": 2147483648,  # 2GB
                    "cpu_percent": 45.2,
                    "num_threads": 25
                }
            }
        )
        self.reflection_engine.reflection_data.append(perf_data)
        
        # Simulate service health issues
        print("🏥 Simulating service health problems...")
        
        health_data = ReflectionData(
            timestamp=datetime.now(),
            data_type=ReflectionType.SYSTEM_HEALTH,
            source="demo_simulation",
            data={
                "services": {
                    "llm_service": {"status": "healthy", "response_time": 0.8, "error_count": 2},
                    "speech_service": {"status": "unhealthy", "response_time": 2.5, "error_count": 8},
                    "memory_service": {"status": "healthy", "response_time": 0.3, "error_count": 0},
                    "search_service": {"status": "degraded", "response_time": 1.8, "error_count": 5}
                },
                "system_healthy": False
            }
        )
        self.reflection_engine.reflection_data.append(health_data)
        
        print("✅ System issues simulated successfully")
        print(f"   - {len(self.reflection_engine.reflection_data)} data points collected")
        print()
    
    async def demonstrate_reflection(self):
        """Demonstrate the reflection and analysis process"""
        print("🔍 Step 2: Reflection and Analysis")
        print("-" * 30)
        
        print("🧠 Analyzing system patterns...")
        
        # Trigger pattern analysis
        insights = await self.reflection_engine.analyze_patterns()
        
        print(f"✅ Generated {len(insights)} insights from analysis")
        
        # Display insights
        for i, insight in enumerate(insights[:3], 1):  # Show top 3
            severity_icon = {
                InsightSeverity.CRITICAL: "🔴",
                InsightSeverity.WARNING: "🟠",
                InsightSeverity.INFO: "🔵"
            }.get(insight.severity, "⚪")
            
            print(f"\n{severity_icon} Insight {i}: {insight.title}")
            print(f"   Severity: {insight.severity.value.upper()}")
            print(f"   Category: {insight.category.value.title()}")
            print(f"   Description: {insight.description}")
            print(f"   Confidence: {insight.confidence_score:.1f}")
            
            if insight.recommendations:
                print(f"   Recommendations:")
                for rec in insight.recommendations[:2]:  # Show first 2
                    print(f"     • {rec}")
        
        print()
    
    async def demonstrate_goal_generation(self):
        """Demonstrate automatic goal generation from insights"""
        print("🎯 Step 3: Automatic Goal Generation")
        print("-" * 30)
        
        print("🤖 Converting insights into actionable goals...")
        
        # Get unaddressed insights
        insights = self.reflection_engine.get_insights(addressed=False)
        
        goals_created = 0
        for insight in insights[:3]:  # Create goals for top 3 insights
            # Determine goal priority based on insight severity
            priority_mapping = {
                InsightSeverity.CRITICAL: GoalPriority.CRITICAL,
                InsightSeverity.WARNING: GoalPriority.HIGH,
                InsightSeverity.INFO: GoalPriority.MEDIUM
            }
            
            # Create goal
            goal = await self.goal_manager.create_goal(
                title=f"Resolve: {insight.title}",
                description=f"Address the issue: {insight.description}",
                category=GoalCategory.RELIABILITY,
                priority=priority_mapping[insight.severity],
                success_criteria=insight.recommendations[:3],
                metadata={"insight_id": insight.id, "demo_generated": True}
            )
            
            goals_created += 1
            
            priority_icon = {
                GoalPriority.CRITICAL: "🔴",
                GoalPriority.HIGH: "🟠",
                GoalPriority.MEDIUM: "🟡",
                GoalPriority.LOW: "🟢"
            }.get(goal.priority, "⚪")
            
            print(f"\n{priority_icon} Goal Created: {goal.title}")
            print(f"   Priority: {goal.priority.name}")
            print(f"   Category: {goal.category.value.title()}")
            print(f"   Success Criteria: {len(goal.success_criteria)} defined")
        
        # Create a proactive improvement goal
        proactive_goal = await self.goal_manager.create_goal(
            title="Implement Proactive Monitoring",
            description="Add advanced monitoring to prevent future issues",
            category=GoalCategory.PERFORMANCE,
            priority=GoalPriority.MEDIUM,
            success_criteria=[
                "Deploy comprehensive monitoring dashboard",
                "Set up automated alerts for key metrics",
                "Implement predictive failure detection"
            ],
            metadata={"proactive": True, "demo_generated": True}
        )
        
        goals_created += 1
        
        print(f"\n🟡 Proactive Goal Created: {proactive_goal.title}")
        print(f"   This goal aims to prevent future issues")
        
        print(f"\n✅ Generated {goals_created} improvement goals")
        print()
    
    async def demonstrate_goal_execution(self):
        """Demonstrate goal execution and progress tracking"""
        print("⚡ Step 4: Goal Execution")
        print("-" * 30)
        
        # Get pending goals
        pending_goals = self.goal_manager.get_goals_by_status(
            from core_modules.self_improvement.goal_manager import GoalStatus
            GoalStatus.PENDING
        )
        
        demo_goals = [g for g in pending_goals if g.metadata.get("demo_generated")]
        
        print(f"🚀 Executing {len(demo_goals)} goals...")
        
        for i, goal in enumerate(demo_goals[:2], 1):  # Execute first 2 goals
            print(f"\n📋 Executing Goal {i}: {goal.title}")
            
            # Start goal
            success = await self.goal_manager.start_goal(goal.id)
            if success:
                print("   ✅ Goal started successfully")
                
                # Simulate execution phases
                phases = [
                    ("Planning", 25),
                    ("Implementation", 60),
                    ("Testing", 85),
                    ("Deployment", 100)
                ]
                
                for phase_name, progress in phases:
                    print(f"   🔄 {phase_name}... ({progress}%)")
                    await self.goal_manager.update_progress(goal.id, progress, phase_name)
                    await asyncio.sleep(0.5)  # Simulate work time
                
                print("   ✅ Goal completed successfully!")
                
                # Add some lessons learned
                goal.lessons_learned.append(f"Successfully resolved {goal.title.lower()}")
                goal.lessons_learned.append("Automated monitoring helped identify the issue quickly")
                
            else:
                print("   ❌ Failed to start goal (dependencies not met)")
        
        print()
    
    async def demonstrate_improvement_results(self):
        """Demonstrate the results of the improvement process"""
        print("📊 Step 5: Improvement Results")
        print("-" * 30)
        
        # Get statistics
        goal_stats = self.goal_manager.get_goal_statistics()
        reflection_stats = self.reflection_engine.get_reflection_summary()
        
        print("🎯 Goal Execution Results:")
        print(f"   Total Goals: {goal_stats['total_goals']}")
        print(f"   Completed Goals: {goal_stats['status_distribution'].get('completed', 0)}")
        print(f"   Success Rate: {goal_stats['completion_rate']*100:.1f}%")
        print(f"   Active Goals: {goal_stats['active_goals_count']}")
        
        print(f"\n💡 Reflection Analysis Results:")
        print(f"   Total Insights: {reflection_stats['total_insights']}")
        print(f"   Critical Issues Identified: {reflection_stats['severity_distribution'].get('critical', 0)}")
        print(f"   Data Points Analyzed: {reflection_stats['data_points_collected']}")
        
        # Show completed goals and their impact
        completed_goals = self.goal_manager.get_goals_by_status(GoalStatus.COMPLETED)
        demo_completed = [g for g in completed_goals if g.metadata.get("demo_generated")]
        
        if demo_completed:
            print(f"\n🎉 Successfully Completed Goals:")
            for goal in demo_completed:
                print(f"   ✅ {goal.title}")
                if goal.lessons_learned:
                    print(f"      Lessons: {goal.lessons_learned[0]}")
        
        # Mark insights as addressed
        insights = self.reflection_engine.get_insights(addressed=False)
        for insight in insights:
            if any(g.metadata.get("insight_id") == insight.id for g in demo_completed):
                await self.reflection_engine.mark_insight_addressed(insight.id)
                print(f"   📝 Marked insight '{insight.title}' as addressed")
        
        print(f"\n🔄 System Improvement Cycle:")
        print("   1. ✅ Issues detected through monitoring")
        print("   2. ✅ Patterns analyzed and insights generated")
        print("   3. ✅ Goals automatically created from insights")
        print("   4. ✅ Goals executed with progress tracking")
        print("   5. ✅ Results evaluated and lessons learned")
        print("   6. 🔄 Cycle repeats for continuous improvement")
        
        print()
    
    async def show_orchestration_status(self):
        """Show the current orchestration status"""
        print("🤖 Orchestration Status")
        print("-" * 30)
        
        status = self.orchestrator.get_orchestration_status()
        
        print(f"Active Cycle: {'✅ Yes' if status['active_cycle'] else '❌ No'}")
        if status['current_phase']:
            print(f"Current Phase: {status['current_phase'].title()}")
        
        if status['cycle_metrics']:
            metrics = status['cycle_metrics']
            print(f"Cycle Metrics:")
            print(f"   Insights Generated: {metrics.get('insights_generated', 0)}")
            print(f"   Goals Created: {metrics.get('goals_created', 0)}")
            print(f"   Goals Completed: {metrics.get('goals_completed', 0)}")
        
        print()
    
    async def interactive_demo(self):
        """Run an interactive version of the demo"""
        print("🎮 Interactive Self-Improvement Demo")
        print("=" * 40)
        
        while True:
            print("\nChoose a demo step:")
            print("1. Simulate system issues")
            print("2. Run reflection analysis")
            print("3. Generate goals from insights")
            print("4. Execute goals")
            print("5. Show improvement results")
            print("6. Show orchestration status")
            print("7. Run full demo")
            print("0. Exit")
            
            try:
                choice = input("\nEnter your choice (0-7): ").strip()
                
                if choice == '0':
                    break
                elif choice == '1':
                    await self.simulate_system_issues()
                elif choice == '2':
                    await self.demonstrate_reflection()
                elif choice == '3':
                    await self.demonstrate_goal_generation()
                elif choice == '4':
                    await self.demonstrate_goal_execution()
                elif choice == '5':
                    await self.demonstrate_improvement_results()
                elif choice == '6':
                    await self.show_orchestration_status()
                elif choice == '7':
                    await self.run_demo()
                else:
                    print("Invalid choice. Please try again.")
                
                input("\nPress Enter to continue...")
                
            except KeyboardInterrupt:
                print("\n👋 Demo interrupted")
                break
            except Exception as e:
                print(f"❌ Error: {e}")
                input("Press Enter to continue...")

async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="AURA Self-Improvement Demo")
    parser.add_argument('--interactive', '-i', action='store_true',
                       help='Run interactive demo')
    parser.add_argument('--step', type=int, choices=range(1, 6),
                       help='Run specific demo step (1-5)')
    
    args = parser.parse_args()
    
    demo = SelfImprovementDemo()
    
    try:
        if args.interactive:
            await demo.interactive_demo()
        elif args.step:
            step_methods = {
                1: demo.simulate_system_issues,
                2: demo.demonstrate_reflection,
                3: demo.demonstrate_goal_generation,
                4: demo.demonstrate_goal_execution,
                5: demo.demonstrate_improvement_results
            }
            await step_methods[args.step]()
        else:
            await demo.run_demo()
    
    except KeyboardInterrupt:
        print("\n👋 Demo interrupted")
    except Exception as e:
        print(f"❌ Demo error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())