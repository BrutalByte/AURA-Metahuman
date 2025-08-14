"""Monitoring and observability components for Docker MCP Integration Service."""

from .dashboard_config import (
    get_dashboard_config,
    get_metrics_config,
    get_alert_rules_config
)

try:
    from .prometheus_exporter import PrometheusExporter
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PrometheusExporter = None
    PROMETHEUS_AVAILABLE = False

__all__ = [
    'get_dashboard_config',
    'get_metrics_config', 
    'get_alert_rules_config',
    'PrometheusExporter',
    'PROMETHEUS_AVAILABLE'
]