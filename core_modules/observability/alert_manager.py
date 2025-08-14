"""
Alert Manager Implementation
Manages alert rules, notifications, and alert lifecycle
"""

import asyncio
import logging
import time
import json
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
import uuid

from .alerting import Alert, AlertRule, AlertSeverity, AlertStatus, NotificationChannel
from .alerting import EmailNotificationChannel, SlackNotificationChannel, WebhookNotificationChannel
from .alerting import AnomalyDetector
from .metrics import get_metrics_manager
from .correlation import get_correlation_id

logger = logging.getLogger(__name__)

class AlertManager:
    """Manages alerts and notifications"""
    
    def __init__(self):
        self.metrics_manager = get_metrics_manager()
        self.anomaly_detector = AnomalyDetector()
        self.alert_rules: Dict[str, AlertRule] = {}
        self.active_alerts: Dict[str, Alert] = {}
        self.notification_channels: Dict[str, NotificationChannel] = {}
        self.alert_history: List[Alert] = []
        self.last_evaluation: Dict[str, datetime] = {}
        self.cooldown_tracker: Dict[str, datetime] = {}
        
        # Background task management
        self._running = False
        self._evaluation_task: Optional[asyncio.Task] = None
    
    def add_alert_rule(self, rule: AlertRule) -> None:
        """Add an alert rule"""
        self.alert_rules[rule.id] = rule
        logger.info(f"Added alert rule: {rule.name}")
    
    def remove_alert_rule(self, rule_id: str) -> None:
        """Remove an alert rule"""
        if rule_id in self.alert_rules:
            del self.alert_rules[rule_id]
            logger.info(f"Removed alert rule: {rule_id}")
    
    def add_notification_channel(self, channel: NotificationChannel) -> None:
        """Add a notification channel"""
        self.notification_channels[channel.name] = channel
        logger.info(f"Added notification channel: {channel.name}")
    
    async def evaluate_rules(self) -> None:
        """Evaluate all alert rules"""
        current_time = datetime.now()
        
        for rule in self.alert_rules.values():
            if not rule.enabled:
                continue
            
            # Check if enough time has passed since last evaluation
            last_eval = self.last_evaluation.get(rule.id)
            if last_eval and (current_time - last_eval).total_seconds() < 60:
                continue
            
            try:
                await self._evaluate_rule(rule, current_time)
                self.last_evaluation[rule.id] = current_time
            except Exception as e:
                logger.error(f"Error evaluating rule {rule.id}: {e}")
    
    async def _evaluate_rule(self, rule: AlertRule, current_time: datetime) -> None:
        """Evaluate a single alert rule"""
        # Get recent metric data
        metric_data = await self._get_metric_data(rule.metric_name, rule.evaluation_window_minutes)
        
        if len(metric_data) < rule.min_data_points:
            return
        
        # Check condition
        should_alert = False
        current_value = metric_data[-1] if metric_data else 0.0
        
        if rule.condition == "greater_than" and rule.threshold is not None:
            should_alert = current_value > rule.threshold
        elif rule.condition == "less_than" and rule.threshold is not None:
            should_alert = current_value < rule.threshold
        elif rule.condition == "equals" and rule.threshold is not None:
            should_alert = abs(current_value - rule.threshold) < 0.001
        elif rule.condition == "anomaly":
            # Train model if needed
            for value in metric_data:
                self.anomaly_detector.add_data_point(rule.metric_name, value)
            
            if not self.anomaly_detector.models.get(rule.metric_name):
                self.anomaly_detector.train_model(rule.metric_name)
            
            is_anomaly, confidence = self.anomaly_detector.is_anomaly(rule.metric_name, current_value)
            should_alert = is_anomaly and confidence > 0.7
        
        # Check cooldown
        if should_alert:
            last_alert = self.cooldown_tracker.get(rule.id)
            if last_alert and (current_time - last_alert).total_seconds() < rule.cooldown_minutes * 60:
                return
        
        # Create or resolve alert
        alert_id = f"{rule.id}_{rule.metric_name}"
        
        if should_alert and alert_id not in self.active_alerts:
            # Create new alert
            alert = Alert(
                id=alert_id,
                title=rule.name,
                description=rule.description,
                severity=rule.severity,
                status=AlertStatus.ACTIVE,
                source="alert_manager",
                metric_name=rule.metric_name,
                current_value=current_value,
                threshold_value=rule.threshold or 0.0,
                timestamp=current_time,
                correlation_id=get_correlation_id(),
                labels=rule.labels.copy()
            )
            
            self.active_alerts[alert_id] = alert
            self.alert_history.append(alert)
            self.cooldown_tracker[rule.id] = current_time
            
            # Send notifications
            await self._send_notifications(alert, rule.notification_channels)
            
            logger.warning(f"Alert triggered: {alert.title}")
            
        elif not should_alert and alert_id in self.active_alerts:
            # Resolve alert
            alert = self.active_alerts[alert_id]
            alert.status = AlertStatus.RESOLVED
            alert.resolved_at = current_time
            
            del self.active_alerts[alert_id]
            
            logger.info(f"Alert resolved: {alert.title}")
    
    async def _get_metric_data(self, metric_name: str, window_minutes: int) -> List[float]:
        """Get recent metric data"""
        # This would integrate with actual metrics storage
        # For now, return simulated data based on metric name
        import random
        
        if "error" in metric_name.lower():
            # Simulate error rate data
            return [random.uniform(0, 0.1) for _ in range(10)]
        elif "response_time" in metric_name.lower() or "duration" in metric_name.lower():
            # Simulate response time data
            return [random.uniform(0.1, 3.0) for _ in range(10)]
        elif "health" in metric_name.lower():
            # Simulate health score data
            return [random.uniform(0.7, 1.0) for _ in range(10)]
        else:
            # Generic metric data
            return [random.uniform(0, 100) for _ in range(10)]
    
    async def _send_notifications(self, alert: Alert, channels: List[str]) -> None:
        """Send notifications to specified channels"""
        for channel_name in channels:
            if channel_name in self.notification_channels:
                try:
                    channel = self.notification_channels[channel_name]
                    success = await channel.send_notification(alert)
                    if success:
                        logger.info(f"Notification sent via {channel_name} for alert {alert.id}")
                    else:
                        logger.error(f"Failed to send notification via {channel_name} for alert {alert.id}")
                except Exception as e:
                    logger.error(f"Error sending notification via {channel_name}: {e}")
    
    def acknowledge_alert(self, alert_id: str, user_id: str) -> bool:
        """Acknowledge an alert"""
        if alert_id in self.active_alerts:
            alert = self.active_alerts[alert_id]
            alert.status = AlertStatus.ACKNOWLEDGED
            alert.acknowledged_by = user_id
            alert.acknowledged_at = datetime.now()
            
            logger.info(f"Alert {alert_id} acknowledged by {user_id}")
            return True
        
        return False
    
    def suppress_alert(self, alert_id: str, duration_minutes: int = 60) -> bool:
        """Suppress an alert for a specified duration"""
        if alert_id in self.active_alerts:
            alert = self.active_alerts[alert_id]
            alert.status = AlertStatus.SUPPRESSED
            
            # Set cooldown
            rule_id = alert_id.split('_')[0]
            self.cooldown_tracker[rule_id] = datetime.now() + timedelta(minutes=duration_minutes)
            
            logger.info(f"Alert {alert_id} suppressed for {duration_minutes} minutes")
            return True
        
        return False
    
    def get_active_alerts(self) -> List[Alert]:
        """Get all active alerts"""
        return list(self.active_alerts.values())
    
    def get_alert_history(self, limit: int = 100) -> List[Alert]:
        """Get alert history"""
        return self.alert_history[-limit:]
    
    async def start(self) -> None:
        """Start the alert manager"""
        if self._running:
            return
        
        self._running = True
        self._evaluation_task = asyncio.create_task(self._evaluation_loop())
        logger.info("Alert manager started")
    
    async def stop(self) -> None:
        """Stop the alert manager"""
        self._running = False
        
        if self._evaluation_task:
            self._evaluation_task.cancel()
            try:
                await self._evaluation_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Alert manager stopped")
    
    async def _evaluation_loop(self) -> None:
        """Background loop for evaluating alert rules"""
        while self._running:
            try:
                await self.evaluate_rules()
                await asyncio.sleep(60)  # Evaluate every minute
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in alert evaluation loop: {e}")
                await asyncio.sleep(60)

# Global alert manager instance
_alert_manager: Optional[AlertManager] = None

def get_alert_manager() -> AlertManager:
    """Get the global alert manager instance"""
    global _alert_manager
    if _alert_manager is None:
        _alert_manager = AlertManager()
    return _alert_manager

# Setup functions

def setup_notification_channels(alert_manager: AlertManager, config: Dict[str, Any]) -> None:
    """Set up notification channels from configuration"""
    
    # Email channel
    if 'email' in config:
        email_config = config['email']
        email_channel = EmailNotificationChannel('email', email_config)
        alert_manager.add_notification_channel(email_channel)
    
    # Slack channel
    if 'slack' in config:
        slack_config = config['slack']
        slack_channel = SlackNotificationChannel('slack', slack_config)
        alert_manager.add_notification_channel(slack_channel)
    
    # Webhook channel
    if 'webhook' in config:
        webhook_config = config['webhook']
        webhook_channel = WebhookNotificationChannel('webhook', webhook_config)
        alert_manager.add_notification_channel(webhook_channel)

def setup_standard_alert_rules(alert_manager: AlertManager) -> None:
    """Set up standard alert rules for dependency management"""
    
    # High error rate alert
    alert_manager.add_alert_rule(AlertRule(
        id="high_error_rate",
        name="High Error Rate",
        description="Alert when API error rate exceeds 5%",
        metric_name="api_error_rate",
        condition="greater_than",
        threshold=0.05,
        severity=AlertSeverity.HIGH,
        notification_channels=["email", "slack"]
    ))
    
    # High response time alert
    alert_manager.add_alert_rule(AlertRule(
        id="high_response_time",
        name="High Response Time",
        description="Alert when API response time exceeds 2 seconds",
        metric_name="api_response_time_p95",
        condition="greater_than",
        threshold=2.0,
        severity=AlertSeverity.MEDIUM,
        notification_channels=["slack"]
    ))
    
    # System health degradation
    alert_manager.add_alert_rule(AlertRule(
        id="system_health_degraded",
        name="System Health Degraded",
        description="Alert when system health score drops below 80%",
        metric_name="system_health_score",
        condition="less_than",
        threshold=0.8,
        severity=AlertSeverity.HIGH,
        notification_channels=["email", "slack"]
    ))
    
    # Prediction accuracy drop
    alert_manager.add_alert_rule(AlertRule(
        id="prediction_accuracy_low",
        name="Prediction Accuracy Low",
        description="Alert when prediction accuracy drops below 70%",
        metric_name="prediction_accuracy",
        condition="less_than",
        threshold=0.7,
        severity=AlertSeverity.MEDIUM,
        notification_channels=["email"]
    ))
    
    # Dependency operations anomaly
    alert_manager.add_alert_rule(AlertRule(
        id="dependency_operations_anomaly",
        name="Dependency Operations Anomaly",
        description="Alert when dependency operations show anomalous patterns",
        metric_name="dependency_operations_total",
        condition="anomaly",
        severity=AlertSeverity.MEDIUM,
        notification_channels=["slack"]
    ))
    
    logger.info("Standard alert rules configured")