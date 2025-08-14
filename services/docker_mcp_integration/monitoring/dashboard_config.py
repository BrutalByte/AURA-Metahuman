"""Dashboard configuration for Docker MCP Integration monitoring."""

from typing import Dict, List, Any

# Grafana dashboard configuration for Docker MCP Integration
GRAFANA_DASHBOARD_CONFIG = {
    "dashboard": {
        "id": None,
        "title": "Docker MCP Integration - Health & Performance",
        "tags": ["docker", "mcp", "aura", "integration"],
        "timezone": "browser",
        "refresh": "30s",
        "time": {
            "from": "now-1h",
            "to": "now"
        },
        "panels": [
            {
                "id": 1,
                "title": "Overall Health Status",
                "type": "stat",
                "targets": [
                    {
                        "expr": "docker_mcp_health_status",
                        "legendFormat": "Health Status"
                    }
                ],
                "fieldConfig": {
                    "defaults": {
                        "mappings": [
                            {"options": {"0": {"text": "Unhealthy", "color": "red"}}},
                            {"options": {"1": {"text": "Degraded", "color": "yellow"}}},
                            {"options": {"2": {"text": "Healthy", "color": "green"}}}
                        ]
                    }
                },
                "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0}
            },
            {
                "id": 2,
                "title": "Active Alerts",
                "type": "stat",
                "targets": [
                    {
                        "expr": "docker_mcp_active_alerts_total",
                        "legendFormat": "Active Alerts"
                    }
                ],
                "fieldConfig": {
                    "defaults": {
                        "color": {"mode": "thresholds"},
                        "thresholds": {
                            "steps": [
                                {"color": "green", "value": 0},
                                {"color": "yellow", "value": 1},
                                {"color": "red", "value": 5}
                            ]
                        }
                    }
                },
                "gridPos": {"h": 8, "w": 12, "x": 12, "y": 0}
            },
            {
                "id": 3,
                "title": "Component Health Status",
                "type": "table",
                "targets": [
                    {
                        "expr": "docker_mcp_component_health_status",
                        "legendFormat": "{{component}}"
                    }
                ],
                "transformations": [
                    {
                        "id": "organize",
                        "options": {
                            "excludeByName": {},
                            "indexByName": {},
                            "renameByName": {
                                "component": "Component",
                                "Value": "Status"
                            }
                        }
                    }
                ],
                "gridPos": {"h": 8, "w": 24, "x": 0, "y": 8}
            },
            {
                "id": 4,
                "title": "Request Success Rate",
                "type": "timeseries",
                "targets": [
                    {
                        "expr": "rate(docker_mcp_requests_total[5m])",
                        "legendFormat": "Total Requests/sec"
                    },
                    {
                        "expr": "rate(docker_mcp_requests_successful_total[5m])",
                        "legendFormat": "Successful Requests/sec"
                    },
                    {
                        "expr": "rate(docker_mcp_requests_failed_total[5m])",
                        "legendFormat": "Failed Requests/sec"
                    }
                ],
                "fieldConfig": {
                    "defaults": {
                        "unit": "reqps",
                        "custom": {"drawStyle": "line", "lineInterpolation": "linear"}
                    }
                },
                "gridPos": {"h": 8, "w": 12, "x": 0, "y": 16}
            },
            {
                "id": 5,
                "title": "MCP Server Response Time",
                "type": "timeseries",
                "targets": [
                    {
                        "expr": "docker_mcp_request_latency_seconds",
                        "legendFormat": "{{server}} Response Time"
                    }
                ],
                "fieldConfig": {
                    "defaults": {
                        "unit": "s",
                        "custom": {"drawStyle": "line", "lineInterpolation": "linear"}
                    }
                },
                "gridPos": {"h": 8, "w": 12, "x": 12, "y": 16}
            },
            {
                "id": 6,
                "title": "Docker Operations",
                "type": "timeseries",
                "targets": [
                    {
                        "expr": "rate(docker_mcp_docker_operations_total[5m])",
                        "legendFormat": "{{operation}} Operations/sec"
                    }
                ],
                "fieldConfig": {
                    "defaults": {
                        "unit": "ops",
                        "custom": {"drawStyle": "line", "lineInterpolation": "linear"}
                    }
                },
                "gridPos": {"h": 8, "w": 12, "x": 0, "y": 24}
            },
            {
                "id": 7,
                "title": "Cache Performance",
                "type": "timeseries",
                "targets": [
                    {
                        "expr": "docker_mcp_cache_hit_rate",
                        "legendFormat": "Cache Hit Rate %"
                    }
                ],
                "fieldConfig": {
                    "defaults": {
                        "unit": "percent",
                        "min": 0,
                        "max": 100,
                        "custom": {"drawStyle": "line", "lineInterpolation": "linear"}
                    }
                },
                "gridPos": {"h": 8, "w": 12, "x": 12, "y": 24}
            },
            {
                "id": 8,
                "title": "System Resources",
                "type": "timeseries",
                "targets": [
                    {
                        "expr": "docker_mcp_cpu_usage_percent",
                        "legendFormat": "CPU Usage %"
                    },
                    {
                        "expr": "docker_mcp_memory_usage_percent",
                        "legendFormat": "Memory Usage %"
                    }
                ],
                "fieldConfig": {
                    "defaults": {
                        "unit": "percent",
                        "min": 0,
                        "max": 100,
                        "custom": {"drawStyle": "line", "lineInterpolation": "linear"}
                    }
                },
                "gridPos": {"h": 8, "w": 24, "x": 0, "y": 32}
            },
            {
                "id": 9,
                "title": "Recent Alerts",
                "type": "logs",
                "targets": [
                    {
                        "expr": "{job=\"docker-mcp-integration\"} |= \"alert\"",
                        "legendFormat": ""
                    }
                ],
                "gridPos": {"h": 8, "w": 24, "x": 0, "y": 40}
            }
        ]
    }
}

# Prometheus metrics configuration
PROMETHEUS_METRICS_CONFIG = {
    "metrics": [
        {
            "name": "docker_mcp_health_status",
            "type": "gauge",
            "description": "Overall health status (0=unhealthy, 1=degraded, 2=healthy)",
            "labels": ["service"]
        },
        {
            "name": "docker_mcp_component_health_status",
            "type": "gauge", 
            "description": "Component health status (0=unhealthy, 1=degraded, 2=healthy)",
            "labels": ["component", "service"]
        },
        {
            "name": "docker_mcp_active_alerts_total",
            "type": "gauge",
            "description": "Number of active health alerts",
            "labels": ["service"]
        },
        {
            "name": "docker_mcp_requests_total",
            "type": "counter",
            "description": "Total number of requests processed",
            "labels": ["service", "endpoint"]
        },
        {
            "name": "docker_mcp_requests_successful_total",
            "type": "counter",
            "description": "Total number of successful requests",
            "labels": ["service", "endpoint"]
        },
        {
            "name": "docker_mcp_requests_failed_total",
            "type": "counter",
            "description": "Total number of failed requests",
            "labels": ["service", "endpoint"]
        },
        {
            "name": "docker_mcp_request_latency_seconds",
            "type": "histogram",
            "description": "Request latency in seconds",
            "labels": ["service", "endpoint"],
            "buckets": [0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0]
        },
        {
            "name": "docker_mcp_docker_operations_total",
            "type": "counter",
            "description": "Total number of Docker operations",
            "labels": ["service", "operation"]
        },
        {
            "name": "docker_mcp_mcp_requests_total",
            "type": "counter",
            "description": "Total number of MCP requests",
            "labels": ["service", "server", "method"]
        },
        {
            "name": "docker_mcp_cache_hit_rate",
            "type": "gauge",
            "description": "Cache hit rate percentage",
            "labels": ["service"]
        },
        {
            "name": "docker_mcp_cpu_usage_percent",
            "type": "gauge",
            "description": "CPU usage percentage",
            "labels": ["service"]
        },
        {
            "name": "docker_mcp_memory_usage_percent",
            "type": "gauge",
            "description": "Memory usage percentage",
            "labels": ["service"]
        },
        {
            "name": "docker_mcp_memory_usage_bytes",
            "type": "gauge",
            "description": "Memory usage in bytes",
            "labels": ["service"]
        },
        {
            "name": "docker_mcp_uptime_seconds",
            "type": "gauge",
            "description": "Service uptime in seconds",
            "labels": ["service"]
        }
    ]
}

# Alert rules configuration
ALERT_RULES_CONFIG = {
    "groups": [
        {
            "name": "docker_mcp_integration_alerts",
            "rules": [
                {
                    "alert": "DockerMCPServiceDown",
                    "expr": "docker_mcp_health_status == 0",
                    "for": "1m",
                    "labels": {
                        "severity": "critical",
                        "service": "docker-mcp-integration"
                    },
                    "annotations": {
                        "summary": "Docker MCP Integration service is unhealthy",
                        "description": "The Docker MCP Integration service has been unhealthy for more than 1 minute."
                    }
                },
                {
                    "alert": "DockerMCPServiceDegraded",
                    "expr": "docker_mcp_health_status == 1",
                    "for": "5m",
                    "labels": {
                        "severity": "warning",
                        "service": "docker-mcp-integration"
                    },
                    "annotations": {
                        "summary": "Docker MCP Integration service is degraded",
                        "description": "The Docker MCP Integration service has been degraded for more than 5 minutes."
                    }
                },
                {
                    "alert": "DockerMCPHighErrorRate",
                    "expr": "rate(docker_mcp_requests_failed_total[5m]) / rate(docker_mcp_requests_total[5m]) > 0.1",
                    "for": "2m",
                    "labels": {
                        "severity": "warning",
                        "service": "docker-mcp-integration"
                    },
                    "annotations": {
                        "summary": "High error rate in Docker MCP Integration",
                        "description": "Error rate is above 10% for more than 2 minutes."
                    }
                },
                {
                    "alert": "DockerMCPHighLatency",
                    "expr": "histogram_quantile(0.95, rate(docker_mcp_request_latency_seconds_bucket[5m])) > 5",
                    "for": "3m",
                    "labels": {
                        "severity": "warning",
                        "service": "docker-mcp-integration"
                    },
                    "annotations": {
                        "summary": "High latency in Docker MCP Integration",
                        "description": "95th percentile latency is above 5 seconds for more than 3 minutes."
                    }
                },
                {
                    "alert": "DockerMCPHighCPUUsage",
                    "expr": "docker_mcp_cpu_usage_percent > 80",
                    "for": "5m",
                    "labels": {
                        "severity": "warning",
                        "service": "docker-mcp-integration"
                    },
                    "annotations": {
                        "summary": "High CPU usage in Docker MCP Integration",
                        "description": "CPU usage is above 80% for more than 5 minutes."
                    }
                },
                {
                    "alert": "DockerMCPHighMemoryUsage",
                    "expr": "docker_mcp_memory_usage_percent > 85",
                    "for": "5m",
                    "labels": {
                        "severity": "warning",
                        "service": "docker-mcp-integration"
                    },
                    "annotations": {
                        "summary": "High memory usage in Docker MCP Integration",
                        "description": "Memory usage is above 85% for more than 5 minutes."
                    }
                },
                {
                    "alert": "DockerMCPLowCacheHitRate",
                    "expr": "docker_mcp_cache_hit_rate < 50",
                    "for": "10m",
                    "labels": {
                        "severity": "info",
                        "service": "docker-mcp-integration"
                    },
                    "annotations": {
                        "summary": "Low cache hit rate in Docker MCP Integration",
                        "description": "Cache hit rate is below 50% for more than 10 minutes."
                    }
                }
            ]
        }
    ]
}

def get_dashboard_config() -> Dict[str, Any]:
    """Get Grafana dashboard configuration."""
    return GRAFANA_DASHBOARD_CONFIG

def get_metrics_config() -> Dict[str, Any]:
    """Get Prometheus metrics configuration."""
    return PROMETHEUS_METRICS_CONFIG

def get_alert_rules_config() -> Dict[str, Any]:
    """Get Prometheus alert rules configuration."""
    return ALERT_RULES_CONFIG