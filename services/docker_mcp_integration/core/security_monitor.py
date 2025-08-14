"""Security monitoring and alerting system."""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field
from enum import Enum
import structlog

from .audit_logger import AuditLogger, AuditEventType, AuditSeverity
from .security_manager import SecurityContext, SecurityEvent

logger = structlog.get_logger(__name__)


class AlertSeverity(Enum):
    """Alert severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ThreatLevel(Enum):
    """Threat level indicators."""
    GREEN = "green"      # Normal operation
    YELLOW = "yellow"    # Elevated monitoring
    ORANGE = "orange"    # High alert
    RED = "red"         # Critical threat


@dataclass
class SecurityAlert:
    """Security alert information."""
    alert_id: str
    alert_type: str
    severity: AlertSeverity
    threat_level: ThreatLevel
    timestamp: datetime
    title: str
    description: str
    
    # Context information
    user_id: Optional[str] = None
    client_ip: Optional[str] = None
    resource: Optional[str] = None
    
    # Alert metadata
    indicators: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Alert lifecycle
    acknowledged: bool = False
    resolved: bool = False
    acknowledged_by: Optional[str] = None
    resolved_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None


@dataclass
class SecurityMetric:
    """Security metric for monitoring."""
    name: str
    value: float
    threshold: float
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


class SecurityRule:
    """Base class for security monitoring rules."""
    
    def __init__(self, rule_id: str, name: str, description: str):
        self.rule_id = rule_id
        self.name = name
        self.description = description
        self.enabled = True
        self.last_triggered = None
        self.trigger_count = 0

    async def evaluate(self, events: List[Dict[str, Any]], metrics: Dict[str, float]) -> Optional[SecurityAlert]:
        """Evaluate rule against events and metrics."""
        raise NotImplementedError

    def reset(self):
        """Reset rule state."""
        self.last_triggered = None
        self.trigger_count = 0


class FailedAuthenticationRule(SecurityRule):
    """Rule for detecting failed authentication attempts."""
    
    def __init__(self, max_attempts: int = 5, time_window_minutes: int = 15):
        super().__init__(
            "failed_auth",
            "Failed Authentication Attempts",
            f"Detects {max_attempts} failed authentication attempts within {time_window_minutes} minutes"
        )
        self.max_attempts = max_attempts
        self.time_window = timedelta(minutes=time_window_minutes)

    async def evaluate(self, events: List[Dict[str, Any]], metrics: Dict[str, float]) -> Optional[SecurityAlert]:
        
        # Filter authentication failure events
        cutoff_time = datetime.utcnow() - self.time_window
        
        failed_attempts = {}
        for event in events:
            if (event.get("event_type") == "authentication" and 
                event.get("success") is False and
                datetime.fromisoformat(event.get("timestamp", "")) > cutoff_time):
                
                client_ip = event.get("client_ip", "unknown")
                if client_ip not in failed_attempts:
                    failed_attempts[client_ip] = []
                failed_attempts[client_ip].append(event)
        
        # Check for threshold violations
        for client_ip, attempts in failed_attempts.items():
            if len(attempts) >= self.max_attempts:
                self.trigger_count += 1
                self.last_triggered = datetime.utcnow()
                
                return SecurityAlert(
                    alert_id=f"failed_auth_{int(time.time())}_{client_ip.replace('.', '_')}",
                    alert_type="failed_authentication",
                    severity=AlertSeverity.HIGH,
                    threat_level=ThreatLevel.ORANGE,
                    timestamp=datetime.utcnow(),
                    title="Multiple Failed Authentication Attempts",
                    description=f"Detected {len(attempts)} failed authentication attempts from {client_ip} within {self.time_window.total_seconds()/60:.0f} minutes",
                    client_ip=client_ip,
                    indicators=[
                        f"{len(attempts)} failed attempts",
                        f"Time window: {self.time_window.total_seconds()/60:.0f} minutes",
                        f"Client IP: {client_ip}"
                    ],
                    recommendations=[
                        "Consider blocking the client IP temporarily",
                        "Review authentication logs for patterns",
                        "Check for credential stuffing attacks",
                        "Implement additional rate limiting"
                    ],
                    metadata={
                        "client_ip": client_ip,
                        "attempt_count": len(attempts),
                        "time_window_minutes": self.time_window.total_seconds() / 60,
                        "first_attempt": attempts[0].get("timestamp"),
                        "last_attempt": attempts[-1].get("timestamp")
                    }
                )
        
        return None


class SuspiciousDockerOperationRule(SecurityRule):
    """Rule for detecting suspicious Docker operations."""
    
    def __init__(self):
        super().__init__(
            "suspicious_docker",
            "Suspicious Docker Operations",
            "Detects potentially dangerous Docker operations"
        )
        
        self.dangerous_operations = {
            "exec_container": "Container execution",
            "create_container": "Container creation",
            "remove_container": "Container removal",
            "pull_image": "Image pulling",
            "create_volume": "Volume creation"
        }

    async def evaluate(self, events: List[Dict[str, Any]], metrics: Dict[str, float]) -> Optional[SecurityAlert]:
        
        # Look for recent dangerous operations
        recent_time = datetime.utcnow() - timedelta(minutes=5)
        
        suspicious_events = []
        for event in events:
            if (event.get("event_type") == "docker_operation" and
                event.get("operation") in self.dangerous_operations and
                datetime.fromisoformat(event.get("timestamp", "")) > recent_time):
                
                # Check for suspicious patterns
                parameters = event.get("parameters", {})
                
                # Suspicious image names
                image = parameters.get("image", "")
                if any(pattern in image.lower() for pattern in ["latest", "malware", "crypto", "mining"]):
                    suspicious_events.append(event)
                    continue
                
                # Suspicious volume mounts
                volumes = parameters.get("volumes", [])
                for volume in volumes:
                    host_path = volume.get("host_path", "")
                    if any(path in host_path for path in ["/etc", "/var", "/root", "/usr"]):
                        suspicious_events.append(event)
                        break
                
                # Privileged containers
                if parameters.get("privileged", False):
                    suspicious_events.append(event)
        
        if suspicious_events:
            self.trigger_count += 1
            self.last_triggered = datetime.utcnow()
            
            event = suspicious_events[0]  # Use first event for context
            
            return SecurityAlert(
                alert_id=f"suspicious_docker_{int(time.time())}",
                alert_type="suspicious_docker_operation",
                severity=AlertSeverity.MEDIUM,
                threat_level=ThreatLevel.YELLOW,
                timestamp=datetime.utcnow(),
                title="Suspicious Docker Operation Detected",
                description=f"Detected {len(suspicious_events)} suspicious Docker operations",
                user_id=event.get("user_id"),
                client_ip=event.get("client_ip"),
                resource=event.get("resource"),
                indicators=[
                    f"{len(suspicious_events)} suspicious operations",
                    f"Operation type: {event.get('operation')}",
                    f"User: {event.get('user_id', 'unknown')}"
                ],
                recommendations=[
                    "Review Docker operation parameters",
                    "Verify user authorization for operations",
                    "Check for container escape attempts",
                    "Monitor for privilege escalation"
                ],
                metadata={
                    "operation_count": len(suspicious_events),
                    "operations": [e.get("operation") for e in suspicious_events],
                    "time_window": "5 minutes"
                }
            )
        
        return None


class RateLimitViolationRule(SecurityRule):
    """Rule for detecting rate limit violations."""
    
    def __init__(self, threshold_multiplier: float = 0.8):
        super().__init__(
            "rate_limit_violation",
            "Rate Limit Violations",
            "Detects clients approaching or exceeding rate limits"
        )
        self.threshold_multiplier = threshold_multiplier

    async def evaluate(self, events: List[Dict[str, Any]], metrics: Dict[str, float]) -> Optional[SecurityAlert]:
        
        # Check rate limit metrics
        rate_limit_violations = metrics.get("rate_limit_violations", 0)
        
        if rate_limit_violations > 0:
            self.trigger_count += 1
            self.last_triggered = datetime.utcnow()
            
            return SecurityAlert(
                alert_id=f"rate_limit_{int(time.time())}",
                alert_type="rate_limit_violation",
                severity=AlertSeverity.MEDIUM,
                threat_level=ThreatLevel.YELLOW,
                timestamp=datetime.utcnow(),
                title="Rate Limit Violations Detected",
                description=f"Detected {rate_limit_violations} rate limit violations",
                indicators=[
                    f"{rate_limit_violations} violations",
                    "Potential DoS attempt",
                    "Client exceeding allowed request rate"
                ],
                recommendations=[
                    "Review client request patterns",
                    "Consider implementing stricter rate limits",
                    "Monitor for distributed attacks",
                    "Check for automated tools or bots"
                ],
                metadata={
                    "violation_count": rate_limit_violations,
                    "threshold_multiplier": self.threshold_multiplier
                }
            )
        
        return None


class SecurityViolationRule(SecurityRule):
    """Rule for detecting security violations."""
    
    def __init__(self):
        super().__init__(
            "security_violation",
            "Security Violations",
            "Detects various security violations and policy breaches"
        )

    async def evaluate(self, events: List[Dict[str, Any]], metrics: Dict[str, float]) -> Optional[SecurityAlert]:
        
        # Look for security violation events
        recent_time = datetime.utcnow() - timedelta(minutes=10)
        
        violations = []
        for event in events:
            if (event.get("event_type") == "security_violation" and
                datetime.fromisoformat(event.get("timestamp", "")) > recent_time):
                violations.append(event)
        
        if violations:
            self.trigger_count += 1
            self.last_triggered = datetime.utcnow()
            
            violation = violations[0]  # Use first violation for context
            
            severity = AlertSeverity.HIGH
            threat_level = ThreatLevel.ORANGE
            
            # Escalate for critical violations
            if violation.get("severity") == "critical":
                severity = AlertSeverity.CRITICAL
                threat_level = ThreatLevel.RED
            
            return SecurityAlert(
                alert_id=f"security_violation_{int(time.time())}",
                alert_type="security_violation",
                severity=severity,
                threat_level=threat_level,
                timestamp=datetime.utcnow(),
                title="Security Violation Detected",
                description=f"Detected {len(violations)} security violations",
                user_id=violation.get("user_id"),
                client_ip=violation.get("client_ip"),
                indicators=[
                    f"{len(violations)} violations",
                    f"Violation type: {violation.get('operation')}",
                    f"Severity: {violation.get('severity')}"
                ],
                recommendations=[
                    "Investigate security violation immediately",
                    "Review user permissions and access",
                    "Check for malicious activity",
                    "Consider temporary access restrictions"
                ],
                metadata={
                    "violation_count": len(violations),
                    "violation_types": list(set(v.get("operation") for v in violations)),
                    "time_window": "10 minutes"
                }
            )
        
        return None


class SecurityMonitor:
    """Main security monitoring system."""
    
    def __init__(self, audit_logger: AuditLogger):
        self.audit_logger = audit_logger
        self.rules: List[SecurityRule] = []
        self.alerts: List[SecurityAlert] = []
        self.metrics: Dict[str, SecurityMetric] = {}
        
        # Alert handlers
        self.alert_handlers: List[Callable[[SecurityAlert], None]] = []
        
        # Monitoring state
        self.monitoring_active = False
        self.monitor_task = None
        self.monitor_interval = 60  # seconds
        
        # Threat level
        self.current_threat_level = ThreatLevel.GREEN
        
        # Initialize default rules
        self._initialize_default_rules()

    def _initialize_default_rules(self):
        """Initialize default security monitoring rules."""
        
        self.rules = [
            FailedAuthenticationRule(),
            SuspiciousDockerOperationRule(),
            RateLimitViolationRule(),
            SecurityViolationRule()
        ]

    async def start(self):
        """Start security monitoring."""
        
        if self.monitoring_active:
            return
        
        self.monitoring_active = True
        self.monitor_task = asyncio.create_task(self._monitoring_loop())
        
        logger.info("Security monitoring started", 
                   rules=len(self.rules), interval=self.monitor_interval)

    async def stop(self):
        """Stop security monitoring."""
        
        self.monitoring_active = False
        
        if self.monitor_task:
            self.monitor_task.cancel()
            try:
                await self.monitor_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Security monitoring stopped")

    async def _monitoring_loop(self):
        """Main monitoring loop."""
        
        while self.monitoring_active:
            try:
                await self._evaluate_security_rules()
                await asyncio.sleep(self.monitor_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Security monitoring error", error=str(e))
                await asyncio.sleep(self.monitor_interval)

    async def _evaluate_security_rules(self):
        """Evaluate all security rules."""
        
        # Get recent audit events
        events = await self.audit_logger.get_events(
            start_date=datetime.utcnow() - timedelta(hours=1),
            limit=1000
        )
        
        # Get current metrics
        current_metrics = self._get_current_metrics()
        
        # Evaluate each rule
        for rule in self.rules:
            if not rule.enabled:
                continue
            
            try:
                alert = await rule.evaluate(events, current_metrics)
                if alert:
                    await self._handle_alert(alert)
                    
            except Exception as e:
                logger.error("Rule evaluation error", 
                           rule=rule.rule_id, error=str(e))

    def _get_current_metrics(self) -> Dict[str, float]:
        """Get current security metrics."""
        
        metrics = {}
        
        # Add metric values
        for name, metric in self.metrics.items():
            metrics[name] = metric.value
        
        # Add computed metrics
        recent_alerts = [
            alert for alert in self.alerts
            if alert.timestamp > datetime.utcnow() - timedelta(hours=1)
        ]
        
        metrics.update({
            "recent_alerts": len(recent_alerts),
            "critical_alerts": len([a for a in recent_alerts if a.severity == AlertSeverity.CRITICAL]),
            "high_alerts": len([a for a in recent_alerts if a.severity == AlertSeverity.HIGH]),
            "unresolved_alerts": len([a for a in self.alerts if not a.resolved]),
            "rate_limit_violations": 0  # This would be populated by the security manager
        })
        
        return metrics

    async def _handle_alert(self, alert: SecurityAlert):
        """Handle a new security alert."""
        
        # Add to alerts list
        self.alerts.append(alert)
        
        # Update threat level
        self._update_threat_level(alert)
        
        # Log alert
        await self.audit_logger.log_system_event(
            "security_alert",
            AuditSeverity.WARNING if alert.severity in [AlertSeverity.LOW, AlertSeverity.MEDIUM] else AuditSeverity.ERROR,
            f"Security alert: {alert.title}",
            metadata={
                "alert_id": alert.alert_id,
                "alert_type": alert.alert_type,
                "severity": alert.severity.value,
                "threat_level": alert.threat_level.value
            }
        )
        
        # Notify alert handlers
        for handler in self.alert_handlers:
            try:
                await handler(alert) if asyncio.iscoroutinefunction(handler) else handler(alert)
            except Exception as e:
                logger.error("Alert handler error", error=str(e))
        
        logger.warning("Security alert generated",
                      alert_id=alert.alert_id,
                      alert_type=alert.alert_type,
                      severity=alert.severity.value,
                      threat_level=alert.threat_level.value)

    def _update_threat_level(self, alert: SecurityAlert):
        """Update overall threat level based on alert."""
        
        # Escalate threat level based on alert
        if alert.threat_level == ThreatLevel.RED:
            self.current_threat_level = ThreatLevel.RED
        elif alert.threat_level == ThreatLevel.ORANGE and self.current_threat_level != ThreatLevel.RED:
            self.current_threat_level = ThreatLevel.ORANGE
        elif alert.threat_level == ThreatLevel.YELLOW and self.current_threat_level == ThreatLevel.GREEN:
            self.current_threat_level = ThreatLevel.YELLOW

    def add_rule(self, rule: SecurityRule):
        """Add a custom security rule."""
        self.rules.append(rule)
        logger.info("Security rule added", rule_id=rule.rule_id, name=rule.name)

    def remove_rule(self, rule_id: str):
        """Remove a security rule."""
        self.rules = [rule for rule in self.rules if rule.rule_id != rule_id]
        logger.info("Security rule removed", rule_id=rule_id)

    def enable_rule(self, rule_id: str):
        """Enable a security rule."""
        for rule in self.rules:
            if rule.rule_id == rule_id:
                rule.enabled = True
                logger.info("Security rule enabled", rule_id=rule_id)
                break

    def disable_rule(self, rule_id: str):
        """Disable a security rule."""
        for rule in self.rules:
            if rule.rule_id == rule_id:
                rule.enabled = False
                logger.info("Security rule disabled", rule_id=rule_id)
                break

    def add_alert_handler(self, handler: Callable[[SecurityAlert], None]):
        """Add an alert handler."""
        self.alert_handlers.append(handler)

    def update_metric(self, name: str, value: float, threshold: float = 0.0, metadata: Optional[Dict[str, Any]] = None):
        """Update a security metric."""
        
        self.metrics[name] = SecurityMetric(
            name=name,
            value=value,
            threshold=threshold,
            timestamp=datetime.utcnow(),
            metadata=metadata or {}
        )

    async def acknowledge_alert(self, alert_id: str, acknowledged_by: str):
        """Acknowledge a security alert."""
        
        for alert in self.alerts:
            if alert.alert_id == alert_id:
                alert.acknowledged = True
                alert.acknowledged_by = acknowledged_by
                alert.acknowledged_at = datetime.utcnow()
                
                logger.info("Security alert acknowledged", 
                           alert_id=alert_id, acknowledged_by=acknowledged_by)
                break

    async def resolve_alert(self, alert_id: str, resolved_by: str):
        """Resolve a security alert."""
        
        for alert in self.alerts:
            if alert.alert_id == alert_id:
                alert.resolved = True
                alert.resolved_by = resolved_by
                alert.resolved_at = datetime.utcnow()
                
                logger.info("Security alert resolved", 
                           alert_id=alert_id, resolved_by=resolved_by)
                break

    def get_alerts(
        self, 
        severity: Optional[AlertSeverity] = None,
        resolved: Optional[bool] = None,
        limit: int = 100
    ) -> List[SecurityAlert]:
        """Get security alerts with filtering."""
        
        alerts = self.alerts
        
        # Filter by severity
        if severity:
            alerts = [alert for alert in alerts if alert.severity == severity]
        
        # Filter by resolution status
        if resolved is not None:
            alerts = [alert for alert in alerts if alert.resolved == resolved]
        
        # Sort by timestamp (most recent first)
        alerts.sort(key=lambda x: x.timestamp, reverse=True)
        
        return alerts[:limit]

    def get_threat_level(self) -> ThreatLevel:
        """Get current threat level."""
        return self.current_threat_level

    def get_monitoring_status(self) -> Dict[str, Any]:
        """Get monitoring system status."""
        
        return {
            "monitoring_active": self.monitoring_active,
            "monitor_interval": self.monitor_interval,
            "threat_level": self.current_threat_level.value,
            "rules": [
                {
                    "rule_id": rule.rule_id,
                    "name": rule.name,
                    "enabled": rule.enabled,
                    "trigger_count": rule.trigger_count,
                    "last_triggered": rule.last_triggered.isoformat() if rule.last_triggered else None
                }
                for rule in self.rules
            ],
            "alerts": {
                "total": len(self.alerts),
                "unresolved": len([a for a in self.alerts if not a.resolved]),
                "critical": len([a for a in self.alerts if a.severity == AlertSeverity.CRITICAL]),
                "high": len([a for a in self.alerts if a.severity == AlertSeverity.HIGH]),
                "recent": len([
                    a for a in self.alerts 
                    if a.timestamp > datetime.utcnow() - timedelta(hours=24)
                ])
            },
            "metrics": {
                name: {
                    "value": metric.value,
                    "threshold": metric.threshold,
                    "timestamp": metric.timestamp.isoformat()
                }
                for name, metric in self.metrics.items()
            }
        }

    async def cleanup_old_alerts(self, retention_days: int = 30):
        """Clean up old resolved alerts."""
        
        cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
        
        old_alerts = [
            alert for alert in self.alerts
            if alert.resolved and alert.resolved_at and alert.resolved_at < cutoff_date
        ]
        
        for alert in old_alerts:
            self.alerts.remove(alert)
        
        logger.info("Cleaned up old alerts", count=len(old_alerts))