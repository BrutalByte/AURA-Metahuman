"""
AURA Reflection Engine
Analyzes system performance and generates insights for improvement
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
import statistics

from ..error_handler import get_error_handler
from ..service_monitor import get_service_monitor
from ..graceful_degradation import get_degradation_manager

class ReflectionType(Enum):
    PERFORMANCE = "performance"
    ERROR_ANALYSIS = "error_analysis"
    USER_FEEDBACK = "user_feedback"
    SYSTEM_HEALTH = "system_health"
    GOAL_PROGRESS = "goal_progress"
    RESOURCE_USAGE = "resource_usage"

class InsightSeverity(Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"

@dataclass
class ReflectionData:
    """Data collected for reflection analysis"""
    timestamp: datetime
    data_type: ReflectionType
    source: str
    data: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        data['data_type'] = self.data_type.value
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ReflectionData':
        data['timestamp'] = datetime.fromisoformat(data['timestamp'])
        data['data_type'] = ReflectionType(data['data_type'])
        return cls(**data)

@dataclass
class ReflectionInsight:
    """Insight generated from reflection analysis"""
    id: str
    title: str
    description: str
    severity: InsightSeverity
    category: ReflectionType
    
    # Evidence and analysis
    evidence: List[str] = field(default_factory=list)
    root_causes: List[str] = field(default_factory=list)
    impact_assessment: str = ""
    
    # Recommendations
    recommendations: List[str] = field(default_factory=list)
    suggested_goals: List[Dict[str, Any]] = field(default_factory=list)
    
    # Metrics
    confidence_score: float = 0.0
    priority_score: float = 0.0
    
    # Tracking
    created_at: datetime = field(default_factory=datetime.now)
    addressed: bool = False
    addressed_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['severity'] = self.severity.value
        data['category'] = self.category.value
        data['created_at'] = self.created_at.isoformat()
        if self.addressed_at:
            data['addressed_at'] = self.addressed_at.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ReflectionInsight':
        data['severity'] = InsightSeverity(data['severity'])
        data['category'] = ReflectionType(data['category'])
        data['created_at'] = datetime.fromisoformat(data['created_at'])
        if data.get('addressed_at'):
            data['addressed_at'] = datetime.fromisoformat(data['addressed_at'])
        return cls(**data)

class ReflectionEngine:
    """Engine for analyzing system behavior and generating insights"""
    
    def __init__(self, data_dir: str = "data/reflection"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        self.error_handler = get_error_handler()
        self.service_monitor = get_service_monitor()
        self.degradation_manager = get_degradation_manager()
        
        self.reflection_data: List[ReflectionData] = []
        self.insights: List[ReflectionInsight] = []
        self.analysis_callbacks: List[callable] = []
        
        self.logger = logging.getLogger("reflection_engine")
        
        # Configuration
        self.max_data_age_days = 30
        self.min_data_points = 10
        self.analysis_interval = 3600  # 1 hour
        
        # Load existing data
        asyncio.create_task(self.load_reflection_data())
        
        # Start periodic analysis
        asyncio.create_task(self.start_periodic_analysis())
    
    async def load_reflection_data(self):
        """Load reflection data from storage"""
        try:
            # Load reflection data
            data_file = self.data_dir / "reflection_data.json"
            if data_file.exists():
                with open(data_file, 'r') as f:
                    data_list = json.load(f)
                
                self.reflection_data = [ReflectionData.from_dict(item) for item in data_list]
                self.logger.info(f"Loaded {len(self.reflection_data)} reflection data points")
            
            # Load insights
            insights_file = self.data_dir / "insights.json"
            if insights_file.exists():
                with open(insights_file, 'r') as f:
                    insights_list = json.load(f)
                
                self.insights = [ReflectionInsight.from_dict(item) for item in insights_list]
                self.logger.info(f"Loaded {len(self.insights)} insights")
        
        except Exception as e:
            self.logger.error(f"Failed to load reflection data: {e}")
    
    async def save_reflection_data(self):
        """Save reflection data to storage"""
        try:
            # Clean old data
            cutoff_date = datetime.now() - timedelta(days=self.max_data_age_days)
            self.reflection_data = [
                data for data in self.reflection_data 
                if data.timestamp > cutoff_date
            ]
            
            # Save reflection data
            data_file = self.data_dir / "reflection_data.json"
            data_list = [data.to_dict() for data in self.reflection_data]
            with open(data_file, 'w') as f:
                json.dump(data_list, f, indent=2)
            
            # Save insights
            insights_file = self.data_dir / "insights.json"
            insights_list = [insight.to_dict() for insight in self.insights]
            with open(insights_file, 'w') as f:
                json.dump(insights_list, f, indent=2)
            
            self.logger.debug("Saved reflection data and insights")
        
        except Exception as e:
            self.logger.error(f"Failed to save reflection data: {e}")
    
    async def collect_system_data(self):
        """Collect current system data for reflection"""
        timestamp = datetime.now()
        
        # Collect error data
        error_stats = self.error_handler.get_error_stats()
        recent_errors = self.error_handler.get_recent_errors(10)
        
        error_data = ReflectionData(
            timestamp=timestamp,
            data_type=ReflectionType.ERROR_ANALYSIS,
            source="error_handler",
            data={
                "stats": error_stats,
                "recent_errors": [
                    {
                        "id": error.error_id,
                        "message": error.message,
                        "severity": error.context.severity.value,
                        "category": error.context.category.value,
                        "service": error.context.service
                    }
                    for error in recent_errors
                ]
            }
        )
        self.reflection_data.append(error_data)
        
        # Collect service health data
        service_health = self.service_monitor.get_all_status()
        health_data = ReflectionData(
            timestamp=timestamp,
            data_type=ReflectionType.SYSTEM_HEALTH,
            source="service_monitor",
            data={
                "services": {
                    name: {
                        "status": health.status.value,
                        "response_time": health.response_time,
                        "error_count": health.error_count,
                        "success_count": health.success_count
                    }
                    for name, health in service_health.items()
                },
                "system_healthy": self.service_monitor.is_system_healthy()
            }
        )
        self.reflection_data.append(health_data)
        
        # Collect performance data
        performance_data = await self.collect_performance_metrics()
        if performance_data:
            perf_reflection = ReflectionData(
                timestamp=timestamp,
                data_type=ReflectionType.PERFORMANCE,
                source="system_metrics",
                data=performance_data
            )
            self.reflection_data.append(perf_reflection)
        
        # Collect degradation data
        capability_report = self.degradation_manager.export_capability_report()
        degradation_data = ReflectionData(
            timestamp=timestamp,
            data_type=ReflectionType.SYSTEM_HEALTH,
            source="degradation_manager",
            data=capability_report
        )
        self.reflection_data.append(degradation_data)
        
        await self.save_reflection_data()
    
    async def collect_performance_metrics(self) -> Optional[Dict[str, Any]]:
        """Collect performance metrics"""
        try:
            import psutil
            
            # System metrics
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            # Process metrics
            process = psutil.Process()
            process_memory = process.memory_info()
            
            return {
                "system": {
                    "cpu_percent": cpu_percent,
                    "memory_percent": memory.percent,
                    "memory_available": memory.available,
                    "disk_percent": (disk.used / disk.total) * 100,
                    "disk_free": disk.free
                },
                "process": {
                    "memory_rss": process_memory.rss,
                    "memory_vms": process_memory.vms,
                    "cpu_percent": process.cpu_percent(),
                    "num_threads": process.num_threads(),
                    "open_files": len(process.open_files()),
                    "connections": len(process.connections())
                }
            }
        
        except Exception as e:
            self.logger.error(f"Failed to collect performance metrics: {e}")
            return None
    
    async def analyze_patterns(self) -> List[ReflectionInsight]:
        """Analyze collected data for patterns and generate insights"""
        insights = []
        
        if len(self.reflection_data) < self.min_data_points:
            self.logger.debug("Not enough data points for analysis")
            return insights
        
        # Analyze error patterns
        error_insights = await self.analyze_error_patterns()
        insights.extend(error_insights)
        
        # Analyze performance patterns
        performance_insights = await self.analyze_performance_patterns()
        insights.extend(performance_insights)
        
        # Analyze system health patterns
        health_insights = await self.analyze_health_patterns()
        insights.extend(health_insights)
        
        # Analyze degradation patterns
        degradation_insights = await self.analyze_degradation_patterns()
        insights.extend(degradation_insights)
        
        # Store new insights
        for insight in insights:
            self.insights.append(insight)
        
        await self.save_reflection_data()
        
        # Notify callbacks
        for insight in insights:
            await self._notify_analysis_callbacks("insight_generated", insight)
        
        return insights
    
    async def analyze_error_patterns(self) -> List[ReflectionInsight]:
        """Analyze error patterns"""
        insights = []
        
        # Get recent error data
        error_data = [
            data for data in self.reflection_data
            if data.data_type == ReflectionType.ERROR_ANALYSIS
            and data.timestamp > datetime.now() - timedelta(hours=24)
        ]
        
        if not error_data:
            return insights
        
        # Analyze error trends
        error_counts = [data.data["stats"]["total_errors"] for data in error_data]
        if len(error_counts) > 1:
            recent_avg = statistics.mean(error_counts[-5:]) if len(error_counts) >= 5 else statistics.mean(error_counts)
            overall_avg = statistics.mean(error_counts)
            
            if recent_avg > overall_avg * 1.5:  # 50% increase
                insight = ReflectionInsight(
                    id=f"error_trend_{datetime.now().timestamp()}",
                    title="Increasing Error Rate Detected",
                    description=f"Error rate has increased by {((recent_avg - overall_avg) / overall_avg * 100):.1f}% recently",
                    severity=InsightSeverity.WARNING,
                    category=ReflectionType.ERROR_ANALYSIS,
                    evidence=[
                        f"Recent average: {recent_avg:.1f} errors",
                        f"Overall average: {overall_avg:.1f} errors",
                        f"Trend shows {len([c for c in error_counts[-3:] if c > overall_avg])} of last 3 periods above average"
                    ],
                    recommendations=[
                        "Investigate recent system changes",
                        "Review error logs for common patterns",
                        "Consider implementing additional error handling"
                    ],
                    confidence_score=0.8,
                    priority_score=0.7
                )
                insights.append(insight)
        
        # Analyze error categories
        latest_data = error_data[-1]
        error_categories = latest_data.data["stats"]["by_category"]
        
        for category, count in error_categories.items():
            if count > 10:  # Significant number of errors
                insight = ReflectionInsight(
                    id=f"error_category_{category}_{datetime.now().timestamp()}",
                    title=f"High {category.title()} Error Count",
                    description=f"Detected {count} errors in {category} category",
                    severity=InsightSeverity.WARNING if count > 20 else InsightSeverity.INFO,
                    category=ReflectionType.ERROR_ANALYSIS,
                    evidence=[f"{count} errors in {category} category"],
                    recommendations=self._get_category_recommendations(category),
                    confidence_score=0.9,
                    priority_score=min(count / 50, 1.0)  # Scale priority with count
                )
                insights.append(insight)
        
        return insights
    
    async def analyze_performance_patterns(self) -> List[ReflectionInsight]:
        """Analyze performance patterns"""
        insights = []
        
        # Get recent performance data
        perf_data = [
            data for data in self.reflection_data
            if data.data_type == ReflectionType.PERFORMANCE
            and data.timestamp > datetime.now() - timedelta(hours=24)
        ]
        
        if len(perf_data) < 3:
            return insights
        
        # Analyze CPU usage trends
        cpu_values = [data.data["system"]["cpu_percent"] for data in perf_data]
        avg_cpu = statistics.mean(cpu_values)
        
        if avg_cpu > 80:
            insight = ReflectionInsight(
                id=f"high_cpu_{datetime.now().timestamp()}",
                title="High CPU Usage Detected",
                description=f"Average CPU usage is {avg_cpu:.1f}% over the last 24 hours",
                severity=InsightSeverity.CRITICAL if avg_cpu > 90 else InsightSeverity.WARNING,
                category=ReflectionType.PERFORMANCE,
                evidence=[
                    f"Average CPU: {avg_cpu:.1f}%",
                    f"Peak CPU: {max(cpu_values):.1f}%",
                    f"Periods above 80%: {len([c for c in cpu_values if c > 80])}/{len(cpu_values)}"
                ],
                recommendations=[
                    "Identify CPU-intensive processes",
                    "Consider scaling resources",
                    "Optimize performance-critical code paths",
                    "Implement CPU usage monitoring alerts"
                ],
                confidence_score=0.9,
                priority_score=min(avg_cpu / 100, 1.0)
            )
            insights.append(insight)
        
        # Analyze memory usage trends
        memory_values = [data.data["system"]["memory_percent"] for data in perf_data]
        avg_memory = statistics.mean(memory_values)
        
        if avg_memory > 85:
            insight = ReflectionInsight(
                id=f"high_memory_{datetime.now().timestamp()}",
                title="High Memory Usage Detected",
                description=f"Average memory usage is {avg_memory:.1f}% over the last 24 hours",
                severity=InsightSeverity.CRITICAL if avg_memory > 95 else InsightSeverity.WARNING,
                category=ReflectionType.PERFORMANCE,
                evidence=[
                    f"Average Memory: {avg_memory:.1f}%",
                    f"Peak Memory: {max(memory_values):.1f}%"
                ],
                recommendations=[
                    "Investigate memory leaks",
                    "Optimize memory usage in services",
                    "Consider increasing available memory",
                    "Implement memory monitoring"
                ],
                confidence_score=0.9,
                priority_score=min(avg_memory / 100, 1.0)
            )
            insights.append(insight)
        
        return insights
    
    async def analyze_health_patterns(self) -> List[ReflectionInsight]:
        """Analyze system health patterns"""
        insights = []
        
        # Get recent health data
        health_data = [
            data for data in self.reflection_data
            if data.data_type == ReflectionType.SYSTEM_HEALTH
            and data.source == "service_monitor"
            and data.timestamp > datetime.now() - timedelta(hours=24)
        ]
        
        if not health_data:
            return insights
        
        # Analyze service reliability
        service_stats = {}
        for data in health_data:
            for service_name, service_info in data.data["services"].items():
                if service_name not in service_stats:
                    service_stats[service_name] = {"healthy": 0, "total": 0, "avg_response_time": []}
                
                service_stats[service_name]["total"] += 1
                if service_info["status"] == "healthy":
                    service_stats[service_name]["healthy"] += 1
                
                if service_info["response_time"]:
                    service_stats[service_name]["avg_response_time"].append(service_info["response_time"])
        
        # Generate insights for unreliable services
        for service_name, stats in service_stats.items():
            reliability = stats["healthy"] / stats["total"]
            
            if reliability < 0.95:  # Less than 95% uptime
                insight = ReflectionInsight(
                    id=f"service_reliability_{service_name}_{datetime.now().timestamp()}",
                    title=f"Low Reliability for {service_name}",
                    description=f"{service_name} has {reliability*100:.1f}% uptime over the last 24 hours",
                    severity=InsightSeverity.CRITICAL if reliability < 0.9 else InsightSeverity.WARNING,
                    category=ReflectionType.SYSTEM_HEALTH,
                    evidence=[
                        f"Uptime: {reliability*100:.1f}%",
                        f"Healthy periods: {stats['healthy']}/{stats['total']}"
                    ],
                    recommendations=[
                        f"Investigate {service_name} stability issues",
                        "Review service logs for error patterns",
                        "Consider implementing health check improvements",
                        "Add service monitoring alerts"
                    ],
                    confidence_score=0.9,
                    priority_score=1.0 - reliability
                )
                insights.append(insight)
            
            # Check response times
            if stats["avg_response_time"]:
                avg_response_time = statistics.mean(stats["avg_response_time"])
                if avg_response_time > 1.0:  # Slower than 1 second
                    insight = ReflectionInsight(
                        id=f"slow_response_{service_name}_{datetime.now().timestamp()}",
                        title=f"Slow Response Times for {service_name}",
                        description=f"{service_name} has average response time of {avg_response_time:.2f}s",
                        severity=InsightSeverity.WARNING,
                        category=ReflectionType.PERFORMANCE,
                        evidence=[
                            f"Average response time: {avg_response_time:.2f}s",
                            f"Max response time: {max(stats['avg_response_time']):.2f}s"
                        ],
                        recommendations=[
                            f"Optimize {service_name} performance",
                            "Profile slow operations",
                            "Consider caching strategies",
                            "Review database query performance"
                        ],
                        confidence_score=0.8,
                        priority_score=min(avg_response_time / 5.0, 1.0)
                    )
                    insights.append(insight)
        
        return insights
    
    async def analyze_degradation_patterns(self) -> List[ReflectionInsight]:
        """Analyze system degradation patterns"""
        insights = []
        
        # Get recent degradation data
        degradation_data = [
            data for data in self.reflection_data
            if data.data_type == ReflectionType.SYSTEM_HEALTH
            and data.source == "degradation_manager"
            and data.timestamp > datetime.now() - timedelta(hours=24)
        ]
        
        if not degradation_data:
            return insights
        
        # Analyze system capability trends
        latest_data = degradation_data[-1]
        system_level = latest_data.data["system_level"]
        
        if system_level in ["reduced", "minimal"]:
            degraded_features = latest_data.data["degraded_features"]
            
            insight = ReflectionInsight(
                id=f"system_degradation_{datetime.now().timestamp()}",
                title=f"System Operating at {system_level.title()} Capacity",
                description=f"System capability is degraded with {len(degraded_features)} features affected",
                severity=InsightSeverity.CRITICAL if system_level == "minimal" else InsightSeverity.WARNING,
                category=ReflectionType.SYSTEM_HEALTH,
                evidence=[
                    f"System level: {system_level}",
                    f"Degraded features: {', '.join(degraded_features)}"
                ],
                recommendations=[
                    "Investigate service failures causing degradation",
                    "Prioritize restoration of critical services",
                    "Review system dependencies",
                    "Consider implementing additional fallback mechanisms"
                ],
                confidence_score=1.0,
                priority_score=1.0 if system_level == "minimal" else 0.7
            )
            insights.append(insight)
        
        return insights
    
    def _get_category_recommendations(self, category: str) -> List[str]:
        """Get recommendations based on error category"""
        recommendations = {
            "system": [
                "Review system configuration",
                "Check for resource constraints",
                "Investigate system-level issues"
            ],
            "service": [
                "Check service health and connectivity",
                "Review service configuration",
                "Implement service retry logic"
            ],
            "network": [
                "Check network connectivity",
                "Review API endpoints and timeouts",
                "Implement network error handling"
            ],
            "configuration": [
                "Validate configuration files",
                "Check environment variables",
                "Review service settings"
            ],
            "model": [
                "Check model availability and loading",
                "Verify model compatibility",
                "Consider model fallback options"
            ],
            "plugin": [
                "Review plugin compatibility",
                "Check plugin dependencies",
                "Validate plugin configuration"
            ]
        }
        
        return recommendations.get(category, ["Investigate and resolve issues in this category"])
    
    async def start_periodic_analysis(self):
        """Start periodic analysis of collected data"""
        while True:
            try:
                await asyncio.sleep(self.analysis_interval)
                
                # Collect current data
                await self.collect_system_data()
                
                # Analyze patterns
                new_insights = await self.analyze_patterns()
                
                if new_insights:
                    self.logger.info(f"Generated {len(new_insights)} new insights")
                
            except Exception as e:
                self.logger.error(f"Error in periodic analysis: {e}")
    
    def add_analysis_callback(self, callback: callable):
        """Add callback for analysis events"""
        self.analysis_callbacks.append(callback)
    
    async def _notify_analysis_callbacks(self, event: str, data: Any):
        """Notify analysis callbacks"""
        for callback in self.analysis_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(event, data)
                else:
                    callback(event, data)
            except Exception as e:
                self.logger.error(f"Analysis callback error: {e}")
    
    def get_insights(self, 
                    category: Optional[ReflectionType] = None,
                    severity: Optional[InsightSeverity] = None,
                    addressed: Optional[bool] = None) -> List[ReflectionInsight]:
        """Get insights with optional filtering"""
        insights = self.insights
        
        if category:
            insights = [i for i in insights if i.category == category]
        
        if severity:
            insights = [i for i in insights if i.severity == severity]
        
        if addressed is not None:
            insights = [i for i in insights if i.addressed == addressed]
        
        return sorted(insights, key=lambda x: x.created_at, reverse=True)
    
    async def mark_insight_addressed(self, insight_id: str) -> bool:
        """Mark an insight as addressed"""
        for insight in self.insights:
            if insight.id == insight_id:
                insight.addressed = True
                insight.addressed_at = datetime.now()
                await self.save_reflection_data()
                return True
        return False
    
    def get_reflection_summary(self) -> Dict[str, Any]:
        """Get summary of reflection data and insights"""
        total_insights = len(self.insights)
        unaddressed_insights = len([i for i in self.insights if not i.addressed])
        
        severity_counts = {}
        category_counts = {}
        
        for insight in self.insights:
            severity_counts[insight.severity.value] = severity_counts.get(insight.severity.value, 0) + 1
            category_counts[insight.category.value] = category_counts.get(insight.category.value, 0) + 1
        
        return {
            "total_insights": total_insights,
            "unaddressed_insights": unaddressed_insights,
            "severity_distribution": severity_counts,
            "category_distribution": category_counts,
            "data_points_collected": len(self.reflection_data),
            "analysis_period_hours": self.analysis_interval / 3600,
            "last_analysis": max([i.created_at for i in self.insights]).isoformat() if self.insights else None
        }

# Global reflection engine instance
_global_reflection_engine: Optional[ReflectionEngine] = None

def get_reflection_engine() -> ReflectionEngine:
    """Get global reflection engine instance"""
    global _global_reflection_engine
    if _global_reflection_engine is None:
        _global_reflection_engine = ReflectionEngine()
    return _global_reflection_engine