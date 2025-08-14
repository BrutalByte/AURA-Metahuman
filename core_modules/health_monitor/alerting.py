"""Alerting system for health monitoring."""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set
import aiohttp
import structlog

from .models import HealthStatus, ServiceHealth, AlertConfig

logger = structlog.get_logger(__name__)


class AlertManager:
    """Manages alerts for health monitoring."""
    
    def __init__(self, config: AlertConfig):
        self.config = config
        self.sent_alerts: Dict[str, datetime] = {}  # Track sent alerts to avoid spam
        self.alert_history: List[Dict] = []
        self.suppressed_alerts: Set[str] = set()
    
    async def send_status_change_alert(
        self, 
        service_name: str, 
        previous_status: HealthStatus, 
        current_status: HealthStatus,
        service_health: ServiceHealth
    ):
        """Send alert for service status change."""
        if not self.config.enabled:
            return
        
        # Create alert key for deduplication
        alert_key = f"status_change_{service_name}_{current_status}"
        
        # Check if we should suppress this alert
        if self._should_suppress_alert(alert_key):
            logger.debug("Suppressing duplicate alert", alert_key=alert_key)
            return
        
        # Determine alert severity
        severity = self._get_alert_severity(previous_status, current_status)
        
        # Create alert message
        alert_data = {
            "type": "status_change",
            "service": service_name,
            "previous_status": previous_status,
            "current_status": current_status,
            "severity": severity,
            "timestamp": datetime.utcnow().isoformat(),
            "service_url": service_health.url,
            "details": {
                "health_checks": len(service_health.health_checks),
                "unhealthy_checks": len([c for c in service_health.health_checks if c.status == HealthStatus.UNHEALTHY]),
                "last_healthy": service_health.last_healthy.isoformat() if service_health.last_healthy else None
            }
        }
        
        # Send alert
        await self._send_alert(alert_data)
        
        # Record alert
        self._record_alert(alert_key)
    
    async def send_new_service_alert(self, service_name: str, service_health: ServiceHealth):
        """Send alert for new service detection."""
        if not self.config.enabled:
            return
        
        alert_key = f"new_service_{service_name}"
        
        if self._should_suppress_alert(alert_key):
            return
        
        alert_data = {
            "type": "new_service",
            "service": service_name,
            "status": service_health.overall_status,
            "severity": "info",
            "timestamp": datetime.utcnow().isoformat(),
            "service_url": service_health.url,
            "message": f"New service '{service_name}' detected with status {service_health.overall_status}"
        }
        
        await self._send_alert(alert_data)
        self._record_alert(alert_key)
    
    async def send_service_disappeared_alert(self, service_name: str):
        """Send alert for service disappearance."""
        if not self.config.enabled:
            return
        
        alert_key = f"service_disappeared_{service_name}"
        
        if self._should_suppress_alert(alert_key):
            return
        
        alert_data = {
            "type": "service_disappeared",
            "service": service_name,
            "severity": "warning",
            "timestamp": datetime.utcnow().isoformat(),
            "message": f"Service '{service_name}' is no longer responding to health checks"
        }
        
        await self._send_alert(alert_data)
        self._record_alert(alert_key)
    
    async def send_system_health_alert(self, system_health_status: HealthStatus, details: Dict):
        """Send alert for overall system health changes."""
        if not self.config.enabled:
            return
        
        alert_key = f"system_health_{system_health_status}"
        
        if self._should_suppress_alert(alert_key):
            return
        
        severity = "critical" if system_health_status == HealthStatus.UNHEALTHY else "warning"
        
        alert_data = {
            "type": "system_health",
            "overall_status": system_health_status,
            "severity": severity,
            "timestamp": datetime.utcnow().isoformat(),
            "details": details,
            "message": f"AURA system health is {system_health_status}"
        }
        
        await self._send_alert(alert_data)
        self._record_alert(alert_key)
    
    def _get_alert_severity(self, previous_status: HealthStatus, current_status: HealthStatus) -> str:
        """Determine alert severity based on status change."""
        if current_status == HealthStatus.UNHEALTHY:
            return "critical"
        elif current_status == HealthStatus.DEGRADED:
            return "warning"
        elif previous_status in [HealthStatus.UNHEALTHY, HealthStatus.DEGRADED] and current_status == HealthStatus.HEALTHY:
            return "info"  # Recovery
        else:
            return "info"
    
    def _should_suppress_alert(self, alert_key: str) -> bool:
        """Check if alert should be suppressed due to recent duplicate."""
        if alert_key in self.suppressed_alerts:
            return True
        
        if alert_key in self.sent_alerts:
            last_sent = self.sent_alerts[alert_key]
            suppress_until = last_sent + timedelta(minutes=self.config.suppress_duplicate_minutes)
            
            if datetime.utcnow() < suppress_until:
                return True
        
        return False
    
    def _record_alert(self, alert_key: str):
        """Record that an alert was sent."""
        self.sent_alerts[alert_key] = datetime.utcnow()
        
        # Clean up old entries
        cutoff_time = datetime.utcnow() - timedelta(hours=24)
        self.sent_alerts = {
            key: timestamp for key, timestamp in self.sent_alerts.items()
            if timestamp > cutoff_time
        }
    
    async def _send_alert(self, alert_data: Dict):
        """Send alert through configured channels."""
        logger.info("Sending health alert", 
                   type=alert_data["type"],
                   service=alert_data.get("service"),
                   severity=alert_data["severity"])
        
        # Store in history
        self.alert_history.append(alert_data)
        
        # Keep only recent history
        if len(self.alert_history) > 1000:
            self.alert_history = self.alert_history[-500:]
        
        # Send through configured channels
        tasks = []
        
        if self.config.webhook_url:
            tasks.append(self._send_webhook_alert(alert_data))
        
        if self.config.slack_webhook:
            tasks.append(self._send_slack_alert(alert_data))
        
        if self.config.email_recipients:
            tasks.append(self._send_email_alert(alert_data))
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    async def _send_webhook_alert(self, alert_data: Dict):
        """Send alert via webhook."""
        try:
            timeout = aiohttp.ClientTimeout(total=10)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    self.config.webhook_url,
                    json=alert_data,
                    headers={"Content-Type": "application/json"}
                ) as response:
                    if response.status == 200:
                        logger.debug("Webhook alert sent successfully")
                    else:
                        logger.warning("Webhook alert failed", status=response.status)
        
        except Exception as e:
            logger.error("Failed to send webhook alert", error=str(e), exc_info=True)
    
    async def _send_slack_alert(self, alert_data: Dict):
        """Send alert to Slack."""
        try:
            # Format message for Slack
            color = {
                "critical": "danger",
                "warning": "warning",
                "info": "good"
            }.get(alert_data["severity"], "good")
            
            service_name = alert_data.get("service", "System")
            alert_type = alert_data["type"].replace("_", " ").title()
            
            slack_payload = {
                "attachments": [
                    {
                        "color": color,
                        "title": f"AURA Health Alert: {alert_type}",
                        "fields": [
                            {
                                "title": "Service",
                                "value": service_name,
                                "short": True
                            },
                            {
                                "title": "Severity",
                                "value": alert_data["severity"].upper(),
                                "short": True
                            },
                            {
                                "title": "Time",
                                "value": alert_data["timestamp"],
                                "short": True
                            }
                        ],
                        "text": alert_data.get("message", ""),
                        "footer": "AURA Health Monitor",
                        "ts": int(time.time())
                    }
                ]
            }
            
            # Add status change details
            if alert_data["type"] == "status_change":
                slack_payload["attachments"][0]["fields"].extend([
                    {
                        "title": "Previous Status",
                        "value": alert_data["previous_status"],
                        "short": True
                    },
                    {
                        "title": "Current Status",
                        "value": alert_data["current_status"],
                        "short": True
                    }
                ])
            
            timeout = aiohttp.ClientTimeout(total=10)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    self.config.slack_webhook,
                    json=slack_payload,
                    headers={"Content-Type": "application/json"}
                ) as response:
                    if response.status == 200:
                        logger.debug("Slack alert sent successfully")
                    else:
                        logger.warning("Slack alert failed", status=response.status)
        
        except Exception as e:
            logger.error("Failed to send Slack alert", error=str(e), exc_info=True)
    
    async def _send_email_alert(self, alert_data: Dict):
        """Send alert via email."""
        # Email implementation would go here
        # For now, just log that we would send an email
        logger.info("Would send email alert", 
                   recipients=self.config.email_recipients,
                   alert_type=alert_data["type"])
    
    def get_alert_history(self, limit: int = 100) -> List[Dict]:
        """Get recent alert history."""
        return self.alert_history[-limit:]
    
    def suppress_alert(self, alert_pattern: str):
        """Suppress alerts matching pattern."""
        self.suppressed_alerts.add(alert_pattern)
        logger.info("Alert suppressed", pattern=alert_pattern)
    
    def unsuppress_alert(self, alert_pattern: str):
        """Remove alert suppression."""
        self.suppressed_alerts.discard(alert_pattern)
        logger.info("Alert suppression removed", pattern=alert_pattern)
    
    def get_suppressed_alerts(self) -> List[str]:
        """Get list of suppressed alert patterns."""
        return list(self.suppressed_alerts)
    
    async def stop(self):
        """Stop the alert manager."""
        logger.info("Alert manager stopped")