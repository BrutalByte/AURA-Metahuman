#!/usr/bin/env python3
"""
AURA Monitoring Setup Script
Sets up Prometheus, Grafana, and other monitoring components
"""

import os
import sys
import json
import yaml
import subprocess
import argparse
from pathlib import Path
from typing import Dict, Any

def create_prometheus_config():
    """Create Prometheus configuration"""
    config = {
        'global': {
            'scrape_interval': '15s',
            'evaluation_interval': '15s'
        },
        'scrape_configs': [
            {
                'job_name': 'aura-web-server',
                'static_configs': [
                    {'targets': ['localhost:8090']}
                ],
                'metrics_path': '/metrics',
                'scrape_interval': '5s'
            },
            {
                'job_name': 'aura-llm-service',
                'static_configs': [
                    {'targets': ['localhost:8091']}
                ],
                'metrics_path': '/metrics',
                'scrape_interval': '10s'
            },
            {
                'job_name': 'aura-speech-service',
                'static_configs': [
                    {'targets': ['localhost:8092']}
                ],
                'metrics_path': '/metrics',
                'scrape_interval': '10s'
            },
            {
                'job_name': 'aura-memory-service',
                'static_configs': [
                    {'targets': ['localhost:8093']}
                ],
                'metrics_path': '/metrics',
                'scrape_interval': '10s'
            },
            {
                'job_name': 'aura-knowledge-service',
                'static_configs': [
                    {'targets': ['localhost:8094']}
                ],
                'metrics_path': '/metrics',
                'scrape_interval': '10s'
            },
            {
                'job_name': 'aura-search-service',
                'static_configs': [
                    {'targets': ['localhost:8095']}
                ],
                'metrics_path': '/metrics',
                'scrape_interval': '10s'
            },
            {
                'job_name': 'aura-avatar-service',
                'static_configs': [
                    {'targets': ['localhost:8096']}
                ],
                'metrics_path': '/metrics',
                'scrape_interval': '10s'
            },
            {
                'job_name': 'aura-health-monitoring',
                'static_configs': [
                    {'targets': ['localhost:8097']}
                ],
                'metrics_path': '/metrics',
                'scrape_interval': '5s'
            }
        ],
        'rule_files': [
            'alert_rules.yml'
        ],
        'alerting': {
            'alertmanagers': [
                {
                    'static_configs': [
                        {'targets': ['localhost:9093']}
                    ]
                }
            ]
        }
    }
    
    return config

def create_alert_rules():
    """Create Prometheus alert rules"""
    rules = {
        'groups': [
            {
                'name': 'aura_alerts',
                'rules': [
                    {
                        'alert': 'ServiceDown',
                        'expr': 'aura_service_health_status == 0',
                        'for': '1m',
                        'labels': {
                            'severity': 'critical'
                        },
                        'annotations': {
                            'summary': 'AURA service {{ $labels.service }} is down',
                            'description': 'Service {{ $labels.service }} has been down for more than 1 minute.'
                        }
                    },
                    {
                        'alert': 'HighErrorRate',
                        'expr': 'rate(aura_http_requests_total{status_code=~"5.."}[5m]) / rate(aura_http_requests_total[5m]) > 0.1',
                        'for': '2m',
                        'labels': {
                            'severity': 'warning'
                        },
                        'annotations': {
                            'summary': 'High error rate detected',
                            'description': 'Error rate is {{ $value | humanizePercentage }} for service {{ $labels.service }}'
                        }
                    },
                    {
                        'alert': 'HighResponseTime',
                        'expr': 'histogram_quantile(0.95, rate(aura_http_request_duration_seconds_bucket[5m])) > 10',
                        'for': '5m',
                        'labels': {
                            'severity': 'warning'
                        },
                        'annotations': {
                            'summary': 'High response time detected',
                            'description': '95th percentile response time is {{ $value }}s for service {{ $labels.service }}'
                        }
                    },
                    {
                        'alert': 'HighCPUUsage',
                        'expr': 'aura_system_cpu_usage_percent > 90',
                        'for': '5m',
                        'labels': {
                            'severity': 'warning'
                        },
                        'annotations': {
                            'summary': 'High CPU usage detected',
                            'description': 'CPU usage is {{ $value }}%'
                        }
                    },
                    {
                        'alert': 'HighMemoryUsage',
                        'expr': 'aura_system_memory_usage_percent > 95',
                        'for': '2m',
                        'labels': {
                            'severity': 'critical'
                        },
                        'annotations': {
                            'summary': 'High memory usage detected',
                            'description': 'Memory usage is {{ $value }}%'
                        }
                    },
                    {
                        'alert': 'LowCacheHitRate',
                        'expr': 'aura_cache_hit_rate < 0.5',
                        'for': '10m',
                        'labels': {
                            'severity': 'warning'
                        },
                        'annotations': {
                            'summary': 'Low cache hit rate',
                            'description': 'Cache hit rate is {{ $value | humanizePercentage }} for cache {{ $labels.cache_id }}'
                        }
                    }
                ]
            }
        ]
    }
    
    return rules

def create_grafana_datasource():
    """Create Grafana datasource configuration"""
    datasource = {
        'apiVersion': 1,
        'datasources': [
            {
                'name': 'Prometheus',
                'type': 'prometheus',
                'access': 'proxy',
                'url': 'http://localhost:9090',
                'isDefault': True,
                'editable': True
            }
        ]
    }
    
    return datasource

def create_docker_compose_monitoring():
    """Create Docker Compose file for monitoring stack"""
    compose = {
        'version': '3.8',
        'services': {
            'prometheus': {
                'image': 'prom/prometheus:latest',
                'container_name': 'aura-prometheus',
                'ports': ['9090:9090'],
                'volumes': [
                    './monitoring/prometheus.yml:/etc/prometheus/prometheus.yml',
                    './monitoring/alert_rules.yml:/etc/prometheus/alert_rules.yml',
                    'prometheus_data:/prometheus'
                ],
                'command': [
                    '--config.file=/etc/prometheus/prometheus.yml',
                    '--storage.tsdb.path=/prometheus',
                    '--web.console.libraries=/etc/prometheus/console_libraries',
                    '--web.console.templates=/etc/prometheus/consoles',
                    '--storage.tsdb.retention.time=200h',
                    '--web.enable-lifecycle'
                ],
                'networks': ['aura_monitoring']
            },
            'grafana': {
                'image': 'grafana/grafana:latest',
                'container_name': 'aura-grafana',
                'ports': ['3000:3000'],
                'volumes': [
                    'grafana_data:/var/lib/grafana',
                    './monitoring/grafana/provisioning:/etc/grafana/provisioning',
                    './monitoring/grafana/dashboards:/var/lib/grafana/dashboards'
                ],
                'environment': {
                    'GF_SECURITY_ADMIN_PASSWORD': 'aura_admin',
                    'GF_USERS_ALLOW_SIGN_UP': 'false'
                },
                'networks': ['aura_monitoring']
            },
            'alertmanager': {
                'image': 'prom/alertmanager:latest',
                'container_name': 'aura-alertmanager',
                'ports': ['9093:9093'],
                'volumes': [
                    './monitoring/alertmanager.yml:/etc/alertmanager/alertmanager.yml'
                ],
                'networks': ['aura_monitoring']
            },
            'jaeger': {
                'image': 'jaegertracing/all-in-one:latest',
                'container_name': 'aura-jaeger',
                'ports': [
                    '16686:16686',
                    '14268:14268'
                ],
                'environment': {
                    'COLLECTOR_ZIPKIN_HTTP_PORT': '9411'
                },
                'networks': ['aura_monitoring']
            }
        },
        'volumes': {
            'prometheus_data': {},
            'grafana_data': {}
        },
        'networks': {
            'aura_monitoring': {
                'driver': 'bridge'
            }
        }
    }
    
    return compose

def create_alertmanager_config():
    """Create Alertmanager configuration"""
    config = {
        'global': {
            'smtp_smarthost': 'localhost:587',
            'smtp_from': 'aura-alerts@localhost'
        },
        'route': {
            'group_by': ['alertname'],
            'group_wait': '10s',
            'group_interval': '10s',
            'repeat_interval': '1h',
            'receiver': 'web.hook'
        },
        'receivers': [
            {
                'name': 'web.hook',
                'webhook_configs': [
                    {
                        'url': 'http://localhost:5001/webhook',
                        'send_resolved': True
                    }
                ]
            }
        ],
        'inhibit_rules': [
            {
                'source_match': {
                    'severity': 'critical'
                },
                'target_match': {
                    'severity': 'warning'
                },
                'equal': ['alertname', 'dev', 'instance']
            }
        ]
    }
    
    return config

def setup_monitoring_directories():
    """Create monitoring directory structure"""
    directories = [
        'monitoring',
        'monitoring/grafana',
        'monitoring/grafana/provisioning',
        'monitoring/grafana/provisioning/datasources',
        'monitoring/grafana/provisioning/dashboards',
        'monitoring/grafana/dashboards'
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
        print(f"Created directory: {directory}")

def write_config_file(filename: str, data: Dict[str, Any], format_type: str = 'yaml'):
    """Write configuration file"""
    filepath = Path(filename)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    with open(filepath, 'w') as f:
        if format_type == 'yaml':
            yaml.dump(data, f, default_flow_style=False)
        elif format_type == 'json':
            json.dump(data, f, indent=2)
    
    print(f"Created {filename}")

def setup_grafana_provisioning():
    """Setup Grafana provisioning"""
    # Datasource provisioning
    datasource_config = {
        'apiVersion': 1,
        'datasources': [
            {
                'name': 'Prometheus',
                'type': 'prometheus',
                'access': 'proxy',
                'url': 'http://prometheus:9090',
                'isDefault': True
            }
        ]
    }
    
    write_config_file(
        'monitoring/grafana/provisioning/datasources/prometheus.yml',
        datasource_config,
        'yaml'
    )
    
    # Dashboard provisioning
    dashboard_config = {
        'apiVersion': 1,
        'providers': [
            {
                'name': 'AURA Dashboards',
                'orgId': 1,
                'folder': '',
                'type': 'file',
                'disableDeletion': False,
                'updateIntervalSeconds': 10,
                'allowUiUpdates': True,
                'options': {
                    'path': '/var/lib/grafana/dashboards'
                }
            }
        ]
    }
    
    write_config_file(
        'monitoring/grafana/provisioning/dashboards/dashboards.yml',
        dashboard_config,
        'yaml'
    )

def main():
    """Main setup function"""
    parser = argparse.ArgumentParser(description='Setup AURA monitoring stack')
    parser.add_argument('--start', action='store_true', help='Start monitoring services')
    parser.add_argument('--stop', action='store_true', help='Stop monitoring services')
    parser.add_argument('--restart', action='store_true', help='Restart monitoring services')
    args = parser.parse_args()
    
    print("Setting up AURA monitoring stack...")
    
    # Create directory structure
    setup_monitoring_directories()
    
    # Create configuration files
    write_config_file('monitoring/prometheus.yml', create_prometheus_config())
    write_config_file('monitoring/alert_rules.yml', create_alert_rules())
    write_config_file('monitoring/alertmanager.yml', create_alertmanager_config())
    write_config_file('monitoring/docker-compose.yml', create_docker_compose_monitoring(), 'yaml')
    
    # Setup Grafana provisioning
    setup_grafana_provisioning()
    
    # Copy dashboard if it exists
    dashboard_source = Path('config/grafana_dashboards.json')
    if dashboard_source.exists():
        dashboard_dest = Path('monitoring/grafana/dashboards/aura-overview.json')
        dashboard_dest.write_text(dashboard_source.read_text())
        print(f"Copied dashboard to {dashboard_dest}")
    
    print("\nMonitoring setup complete!")
    print("\nTo start the monitoring stack:")
    print("  cd monitoring && docker-compose up -d")
    print("\nAccess points:")
    print("  - Prometheus: http://localhost:9090")
    print("  - Grafana: http://localhost:3000 (admin/aura_admin)")
    print("  - Alertmanager: http://localhost:9093")
    print("  - Jaeger: http://localhost:16686")
    
    # Handle service management
    if args.start:
        print("\nStarting monitoring services...")
        subprocess.run(['docker-compose', '-f', 'monitoring/docker-compose.yml', 'up', '-d'])
    elif args.stop:
        print("\nStopping monitoring services...")
        subprocess.run(['docker-compose', '-f', 'monitoring/docker-compose.yml', 'down'])
    elif args.restart:
        print("\nRestarting monitoring services...")
        subprocess.run(['docker-compose', '-f', 'monitoring/docker-compose.yml', 'restart'])

if __name__ == '__main__':
    main()