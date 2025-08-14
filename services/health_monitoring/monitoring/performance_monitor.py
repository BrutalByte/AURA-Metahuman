#!/usr/bin/env python3
"""
Performance Monitor for AURA System
Monitors system performance and provides alerts for performance issues
"""

import asyncio
import logging
import time
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import threading
from collections import deque
import statistics

logger = logging.getLogger(__name__)

@dataclass
class PerformanceAlert:
    """Performance alert information."""
    metric_name: str
    threshold_type: str  # 'above', 'below', 'change'
    threshold_value: float
    current_value: float
    severity: str  # 'low', 'medium', 'high', 'critical'
    timestamp: datetime
    message: str
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class PerformanceThreshold:
    """Performance threshold configuration."""
    metric_name: str
    threshold_type: str
    value: float
    severity: str
    enabled: bool = True
    consecutive_violations: int = 1  # Number of consecutive violations before alert

class PerformanceMonitor:
    """System performance monitoring and alerting."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.thresholds: Dict[str, PerformanceThreshold] = {}
        self.alerts: deque = deque(maxlen=1000)
        self.alert_callbacks: List[Callable] = []
        self.running = False
        self.monitor_task = None
        
        # Configuration
        self.monitoring_interval = config.get('monitoring_interval', 30)  # seconds
        self.enable_profiling = config.get('enable_profiling', False)
        self.alert_cooldown = config.get('alert_cooldown', 300)  # 5 minutes
        
        # Performance tracking
        self.performance_history: Dict[str, deque] = {}
        self.violation_counts: Dict[str, int] = {}
        self.last_alert_times: Dict[str, datetime] = {}
        
        # Threading
        self.lock = threading.RLock()
        
        # Initialize default thresholds
        self._initialize_default_thresholds()
        
        logger.info("Performance monitor initialized")
    
    def _initialize_default_thresholds(self):
        """Initialize default performance thresholds."""
        default_thresholds = [
            PerformanceThreshold("system.cpu.percent", "above", 80.0, "medium"),
            PerformanceThreshold("system.cpu.percent", "above", 95.0, "critical"),
            PerformanceThreshold("system.memory.percent", "above", 85.0, "medium"),
            PerformanceThreshold("system.memory.percent", "above", 95.0, "critical"),
            PerformanceThreshold("system.disk.percent", "above", 90.0, "medium"),
            PerformanceThreshold("system.disk.percent", "above", 98.0, "critical"),
            PerformanceThreshold("process.cpu.percent", "above", 50.0, "medium"),
            PerformanceThreshold("process.memory.rss", "above", 1024*1024*1024, "medium"),  # 1GB
        ]
        
        for threshold in default_thresholds:
            self.thresholds[f"{threshold.metric_name}_{threshold.threshold_type}_{threshold.value}"] = threshold
    
    async def start(self):
        """Start performance monitoring."""
        if self.running:
            logger.warning("Performance monitor is already running")
            return
        
        self.running = True
        logger.info("Starting performance monitor")
        
        # Start monitoring loop
        self.monitor_task = asyncio.create_task(self._monitoring_loop())
        
        logger.info("Performance monitor started")
    
    async def stop(self):
        """Stop performance monitoring."""
        if not self.running:
            return
        
        self.running = False
        logger.info("Stopping performance monitor")
        
        # Cancel monitoring task
        if self.monitor_task:
            self.monitor_task.cancel()
            try:
                await self.monitor_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Performance monitor stopped")
    
    async def _monitoring_loop(self):
        """Main performance monitoring loop."""
        while self.running:
            try:
                await self._check_performance_thresholds()
                await asyncio.sleep(self.monitoring_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in performance monitoring loop: {e}")
                await asyncio.sleep(5)  # Brief pause before retry
    
    async def _check_performance_thresholds(self):
        """Check all performance thresholds and generate alerts."""
        # This would typically get metrics from the metrics collector
        # For now, we'll simulate with basic system metrics
        
        try:
            import psutil
            
            # Get current system metrics
            current_metrics = {
                "system.cpu.percent": psutil.cpu_percent(interval=1),
                "system.memory.percent": psutil.virtual_memory().percent,
                "system.disk.percent": psutil.disk_usage('/').percent,
                "process.cpu.percent": psutil.Process().cpu_percent(),
                "process.memory.rss": psutil.Process().memory_info().rss,
            }
            
            # Check each threshold
            for threshold_key, threshold in self.thresholds.items():
                if not threshold.enabled:
                    continue
                
                metric_name = threshold.metric_name
                if metric_name not in current_metrics:
                    continue
                
                current_value = current_metrics[metric_name]
                
                # Store performance history
                if metric_name not in self.performance_history:
                    self.performance_history[metric_name] = deque(maxlen=100)
                self.performance_history[metric_name].append({
                    'timestamp': datetime.now(),
                    'value': current_value
                })
                
                # Check threshold violation
                violation = self._check_threshold_violation(threshold, current_value)
                
                if violation:
                    # Track consecutive violations
                    self.violation_counts[threshold_key] = self.violation_counts.get(threshold_key, 0) + 1
                    
                    # Generate alert if consecutive violations threshold is met
                    if self.violation_counts[threshold_key] >= threshold.consecutive_violations:
                        await self._generate_alert(threshold, current_value)
                        self.violation_counts[threshold_key] = 0  # Reset counter after alert
                else:
                    # Reset violation count if threshold is not violated
                    self.violation_counts[threshold_key] = 0
                    
        except Exception as e:
            logger.error(f"Error checking performance thresholds: {e}")
    
    def _check_threshold_violation(self, threshold: PerformanceThreshold, current_value: float) -> bool:
        """Check if a threshold is violated."""
        if threshold.threshold_type == "above":
            return current_value > threshold.value
        elif threshold.threshold_type == "below":
            return current_value < threshold.value
        elif threshold.threshold_type == "change":
            # Check for significant change from recent average
            metric_name = threshold.metric_name
            if metric_name in self.performance_history and len(self.performance_history[metric_name]) > 5:
                recent_values = [entry['value'] for entry in list(self.performance_history[metric_name])[-5:]]
                avg_value = statistics.mean(recent_values)
                change_percent = abs((current_value - avg_value) / avg_value) * 100
                return change_percent > threshold.value
        
        return False
    
    async def _generate_alert(self, threshold: PerformanceThreshold, current_value: float):
        """Generate a performance alert."""
        threshold_key = f"{threshold.metric_name}_{threshold.threshold_type}_{threshold.value}"
        current_time = datetime.now()
        
        # Check alert cooldown
        if threshold_key in self.last_alert_times:
            time_since_last = current_time - self.last_alert_times[threshold_key]
            if time_since_last.total_seconds() < self.alert_cooldown:
                return  # Skip alert due to cooldown
        
        # Create alert
        alert = PerformanceAlert(
            metric_name=threshold.metric_name,
            threshold_type=threshold.threshold_type,
            threshold_value=threshold.value,
            current_value=current_value,
            severity=threshold.severity,
            timestamp=current_time,
            message=self._generate_alert_message(threshold, current_value),
            metadata={
                'consecutive_violations': self.violation_counts.get(threshold_key, 0),
                'threshold_key': threshold_key
            }
        )
        
        # Store alert
        with self.lock:
            self.alerts.append(alert)
        
        # Update last alert time
        self.last_alert_times[threshold_key] = current_time
        
        # Notify callbacks
        await self._notify_alert_callbacks(alert)
        
        logger.warning(f"Performance alert: {alert.message}")
    
    def _generate_alert_message(self, threshold: PerformanceThreshold, current_value: float) -> str:
        """Generate human-readable alert message."""
        if threshold.threshold_type == "above":
            return f"{threshold.metric_name} is {current_value:.2f}, above threshold of {threshold.value:.2f}"
        elif threshold.threshold_type == "below":
            return f"{threshold.metric_name} is {current_value:.2f}, below threshold of {threshold.value:.2f}"
        elif threshold.threshold_type == "change":
            return f"{threshold.metric_name} changed significantly: {current_value:.2f} (threshold: {threshold.value:.2f}%)"
        else:
            return f"{threshold.metric_name} threshold violation: {current_value:.2f}"
    
    async def _notify_alert_callbacks(self, alert: PerformanceAlert):
        """Notify all registered alert callbacks."""
        for callback in self.alert_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(alert)
                else:
                    callback(alert)
            except Exception as e:
                logger.error(f"Error in alert callback: {e}")
    
    def add_threshold(self, threshold: PerformanceThreshold):
        """Add a performance threshold."""
        threshold_key = f"{threshold.metric_name}_{threshold.threshold_type}_{threshold.value}"
        self.thresholds[threshold_key] = threshold
        logger.info(f"Added performance threshold: {threshold_key}")
    
    def remove_threshold(self, metric_name: str, threshold_type: str, value: float):
        """Remove a performance threshold."""
        threshold_key = f"{metric_name}_{threshold_type}_{value}"
        if threshold_key in self.thresholds:
            del self.thresholds[threshold_key]
            logger.info(f"Removed performance threshold: {threshold_key}")
    
    def add_alert_callback(self, callback: Callable):
        """Add an alert callback function."""
        self.alert_callbacks.append(callback)
        logger.info(f"Added alert callback: {callback.__name__}")
    
    def remove_alert_callback(self, callback: Callable):
        """Remove an alert callback function."""
        if callback in self.alert_callbacks:
            self.alert_callbacks.remove(callback)
            logger.info(f"Removed alert callback: {callback.__name__}")
    
    async def get_recent_alerts(self, hours: int = 24) -> List[PerformanceAlert]:
        """Get recent alerts within specified time window."""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        with self.lock:
            return [alert for alert in self.alerts if alert.timestamp > cutoff_time]
    
    async def get_performance_summary(self) -> Dict[str, Any]:
        """Get performance monitoring summary."""
        with self.lock:
            recent_alerts = await self.get_recent_alerts(24)
            
            alert_counts = {}
            for alert in recent_alerts:
                severity = alert.severity
                alert_counts[severity] = alert_counts.get(severity, 0) + 1
            
            return {
                'total_thresholds': len(self.thresholds),
                'enabled_thresholds': len([t for t in self.thresholds.values() if t.enabled]),
                'recent_alerts_24h': len(recent_alerts),
                'alert_counts_by_severity': alert_counts,
                'monitoring_interval': self.monitoring_interval,
                'running': self.running
            }
    
    async def get_metric_performance_history(self, metric_name: str, 
                                           hours: int = 1) -> List[Dict[str, Any]]:
        """Get performance history for a specific metric."""
        if metric_name not in self.performance_history:
            return []
        
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        with self.lock:
            return [
                entry for entry in self.performance_history[metric_name]
                if entry['timestamp'] > cutoff_time
            ]
    
    def enable_threshold(self, metric_name: str, threshold_type: str, value: float):
        """Enable a specific threshold."""
        threshold_key = f"{metric_name}_{threshold_type}_{value}"
        if threshold_key in self.thresholds:
            self.thresholds[threshold_key].enabled = True
            logger.info(f"Enabled threshold: {threshold_key}")
    
    def disable_threshold(self, metric_name: str, threshold_type: str, value: float):
        """Disable a specific threshold."""
        threshold_key = f"{metric_name}_{threshold_type}_{value}"
        if threshold_key in self.thresholds:
            self.thresholds[threshold_key].enabled = False
            logger.info(f"Disabled threshold: {threshold_key}")
    
    async def clear_alerts(self, older_than_hours: Optional[int] = None):
        """Clear alerts, optionally only those older than specified hours."""
        with self.lock:
            if older_than_hours is None:
                self.alerts.clear()
                logger.info("Cleared all performance alerts")
            else:
                cutoff_time = datetime.now() - timedelta(hours=older_than_hours)
                original_count = len(self.alerts)
                self.alerts = deque(
                    [alert for alert in self.alerts if alert.timestamp > cutoff_time],
                    maxlen=1000
                )
                cleared_count = original_count - len(self.alerts)
                logger.info(f"Cleared {cleared_count} performance alerts older than {older_than_hours} hours")