#!/usr/bin/env python3
"""
Production Health Check Script for AURA Dependency Manager Enhanced
Comprehensive health monitoring and system validation
"""

import asyncio
import aiohttp
import psutil
import json
import time
import logging
import argparse
import sys
import os
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from pathlib import Path
import subprocess
import socket
import redis
import psycopg2
from urllib.parse import urlparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@dataclass
class HealthCheckResult:
    """Represents the result of a health check."""
    name: str
    status: str  # healthy, degraded, unhealthy
    message: str
    details: Dict[str, Any]
    timestamp: datetime
    duration_ms: float
    critical: bool = False

@dataclass
class SystemMetrics:
    """System performance metrics."""
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    load_average: Tuple[float, float, float]
    network_connections: int
    process_count: int
    uptime_seconds: float

class ProductionHealthChecker:
    """Comprehensive production health checker."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.results: List[HealthCheckResult] = []
        self.start_time = time.time()
        
        # Configuration
        self.timeout = config.get('timeout', 30)
        self.critical_thresholds = config.get('critical_thresholds', {})
        self.warning_thresholds = config.get('warning_thresholds', {})
        self.endpoints = config.get('endpoints', {})
        self.database_config = config.get('database', {})
        self.redis_config = config.get('redis', {})
        
    async def run_all_checks(self) -> Dict[str, Any]:
        """Run all health checks and return comprehensive results."""
        logger.info("Starting comprehensive health check...")
        
        # System checks
        await self._check_system_resources()
        await self._check_disk_space()
        await self._check_network_connectivity()
        await self._check_system_services()
        
        # Application checks
        await self._check_application_endpoints()
        await self._check_database_connectivity()
        await self._check_redis_connectivity()
        await self._check_log_files()
        
        # Performance checks
        await self._check_response_times()
        await self._check_error_rates()
        await self._check_resource_usage()
        
        # Security checks
        await self._check_ssl_certificates()
        await self._check_file_permissions()
        
        # Generate summary
        return self._generate_health_summary()
    
    async def _check_system_resources(self):
        """Check system resource usage."""
        start_time = time.time()
        
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            
            # Load average
            load_avg = psutil.getloadavg() if hasattr(psutil, 'getloadavg') else (0, 0, 0)
            
            # Determine status
            status = "healthy"
            messages = []
            
            if cpu_percent > self.critical_thresholds.get('cpu_percent', 90):
                status = "unhealthy"
                messages.append(f"Critical CPU usage: {cpu_percent:.1f}%")
            elif cpu_percent > self.warning_thresholds.get('cpu_percent', 80):
                status = "degraded"
                messages.append(f"High CPU usage: {cpu_percent:.1f}%")
            
            if memory_percent > self.critical_thresholds.get('memory_percent', 95):
                status = "unhealthy"
                messages.append(f"Critical memory usage: {memory_percent:.1f}%")
            elif memory_percent > self.warning_thresholds.get('memory_percent', 85):
                status = "degraded" if status == "healthy" else status
                messages.append(f"High memory usage: {memory_percent:.1f}%")
            
            message = "; ".join(messages) if messages else "System resources are within normal limits"
            
            self.results.append(HealthCheckResult(
                name="system_resources",
                status=status,
                message=message,
                details={
                    "cpu_percent": cpu_percent,
                    "memory_percent": memory_percent,
                    "memory_available_gb": memory.available / (1024**3),
                    "load_average_1m": load_avg[0],
                    "load_average_5m": load_avg[1],
                    "load_average_15m": load_avg[2]
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000,
                critical=True
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="system_resources",
                status="unhealthy",
                message=f"Failed to check system resources: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000,
                critical=True
            ))
    
    async def _check_disk_space(self):
        """Check disk space usage."""
        start_time = time.time()
        
        try:
            disk_usage = psutil.disk_usage('/')
            disk_percent = (disk_usage.used / disk_usage.total) * 100
            free_gb = disk_usage.free / (1024**3)
            
            status = "healthy"
            if disk_percent > self.critical_thresholds.get('disk_percent', 95):
                status = "unhealthy"
                message = f"Critical disk usage: {disk_percent:.1f}% ({free_gb:.1f}GB free)"
            elif disk_percent > self.warning_thresholds.get('disk_percent', 85):
                status = "degraded"
                message = f"High disk usage: {disk_percent:.1f}% ({free_gb:.1f}GB free)"
            else:
                message = f"Disk usage is normal: {disk_percent:.1f}% ({free_gb:.1f}GB free)"
            
            self.results.append(HealthCheckResult(
                name="disk_space",
                status=status,
                message=message,
                details={
                    "disk_percent": disk_percent,
                    "free_gb": free_gb,
                    "total_gb": disk_usage.total / (1024**3),
                    "used_gb": disk_usage.used / (1024**3)
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000,
                critical=True
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="disk_space",
                status="unhealthy",
                message=f"Failed to check disk space: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000,
                critical=True
            ))
    
    async def _check_network_connectivity(self):
        """Check network connectivity."""
        start_time = time.time()
        
        try:
            # Check internet connectivity
            test_hosts = ["8.8.8.8", "1.1.1.1", "google.com"]
            connectivity_results = []
            
            for host in test_hosts:
                try:
                    if host.replace('.', '').isdigit():  # IP address
                        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        sock.settimeout(5)
                        result = sock.connect_ex((host, 53))  # DNS port
                        sock.close()
                        connectivity_results.append(result == 0)
                    else:  # Hostname
                        socket.gethostbyname(host)
                        connectivity_results.append(True)
                except:
                    connectivity_results.append(False)
            
            # Check local network interfaces
            network_interfaces = psutil.net_if_stats()
            active_interfaces = [name for name, stats in network_interfaces.items() if stats.isup]
            
            # Network I/O statistics
            net_io = psutil.net_io_counters()
            
            connectivity_score = sum(connectivity_results) / len(connectivity_results)
            
            if connectivity_score >= 0.7:
                status = "healthy"
                message = f"Network connectivity is good ({connectivity_score:.0%} success rate)"
            elif connectivity_score >= 0.3:
                status = "degraded"
                message = f"Network connectivity is degraded ({connectivity_score:.0%} success rate)"
            else:
                status = "unhealthy"
                message = f"Network connectivity is poor ({connectivity_score:.0%} success rate)"
            
            self.results.append(HealthCheckResult(
                name="network_connectivity",
                status=status,
                message=message,
                details={
                    "connectivity_score": connectivity_score,
                    "test_results": dict(zip(test_hosts, connectivity_results)),
                    "active_interfaces": active_interfaces,
                    "bytes_sent": net_io.bytes_sent,
                    "bytes_recv": net_io.bytes_recv,
                    "packets_sent": net_io.packets_sent,
                    "packets_recv": net_io.packets_recv
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="network_connectivity",
                status="unhealthy",
                message=f"Failed to check network connectivity: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
    
    async def _check_system_services(self):
        """Check system services status."""
        start_time = time.time()
        
        try:
            required_services = [
                "aura-dependency-manager",
                "aura-monitoring", 
                "aura-health-monitor",
                "nginx",
                "postgresql",
                "redis"
            ]
            
            service_statuses = {}
            failed_services = []
            
            for service in required_services:
                try:
                    result = subprocess.run(
                        ["systemctl", "is-active", service],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    is_active = result.returncode == 0
                    service_statuses[service] = "active" if is_active else "inactive"
                    
                    if not is_active:
                        failed_services.append(service)
                        
                except subprocess.TimeoutExpired:
                    service_statuses[service] = "timeout"
                    failed_services.append(service)
                except Exception as e:
                    service_statuses[service] = f"error: {str(e)}"
                    failed_services.append(service)
            
            if not failed_services:
                status = "healthy"
                message = "All required services are running"
            elif len(failed_services) <= 2:
                status = "degraded"
                message = f"Some services are not running: {', '.join(failed_services)}"
            else:
                status = "unhealthy"
                message = f"Multiple services are not running: {', '.join(failed_services)}"
            
            self.results.append(HealthCheckResult(
                name="system_services",
                status=status,
                message=message,
                details={
                    "service_statuses": service_statuses,
                    "failed_services": failed_services,
                    "total_services": len(required_services),
                    "active_services": len(required_services) - len(failed_services)
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000,
                critical=True
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="system_services",
                status="unhealthy",
                message=f"Failed to check system services: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000,
                critical=True
            ))
    
    async def _check_application_endpoints(self):
        """Check application HTTP endpoints."""
        start_time = time.time()
        
        endpoints_to_check = {
            "main_app": self.endpoints.get("main_app", "http://localhost:8080/health"),
            "monitoring": self.endpoints.get("monitoring", "http://localhost:8099/api/health"),
            "health_monitor": self.endpoints.get("health_monitor", "http://localhost:8098/health"),
            "metrics": self.endpoints.get("metrics", "http://localhost:9090/metrics")
        }
        
        endpoint_results = {}
        failed_endpoints = []
        
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
            for name, url in endpoints_to_check.items():
                endpoint_start = time.time()
                try:
                    async with session.get(url) as response:
                        response_time = (time.time() - endpoint_start) * 1000
                        
                        endpoint_results[name] = {
                            "url": url,
                            "status_code": response.status,
                            "response_time_ms": response_time,
                            "content_length": len(await response.text()) if response.status == 200 else 0
                        }
                        
                        if response.status != 200:
                            failed_endpoints.append(f"{name} ({response.status})")
                            
                except asyncio.TimeoutError:
                    endpoint_results[name] = {
                        "url": url,
                        "status_code": 0,
                        "response_time_ms": self.timeout * 1000,
                        "error": "timeout"
                    }
                    failed_endpoints.append(f"{name} (timeout)")
                    
                except Exception as e:
                    endpoint_results[name] = {
                        "url": url,
                        "status_code": 0,
                        "response_time_ms": 0,
                        "error": str(e)
                    }
                    failed_endpoints.append(f"{name} (error)")
        
        if not failed_endpoints:
            status = "healthy"
            message = "All application endpoints are responding"
        elif len(failed_endpoints) == 1:
            status = "degraded"
            message = f"One endpoint is not responding: {failed_endpoints[0]}"
        else:
            status = "unhealthy"
            message = f"Multiple endpoints are not responding: {', '.join(failed_endpoints)}"
        
        self.results.append(HealthCheckResult(
            name="application_endpoints",
            status=status,
            message=message,
            details={
                "endpoint_results": endpoint_results,
                "failed_endpoints": failed_endpoints,
                "total_endpoints": len(endpoints_to_check),
                "healthy_endpoints": len(endpoints_to_check) - len(failed_endpoints)
            },
            timestamp=datetime.now(),
            duration_ms=(time.time() - start_time) * 1000,
            critical=True
        ))
    
    async def _check_database_connectivity(self):
        """Check database connectivity and performance."""
        start_time = time.time()
        
        try:
            db_config = self.database_config
            if not db_config:
                self.results.append(HealthCheckResult(
                    name="database_connectivity",
                    status="unhealthy",
                    message="Database configuration not provided",
                    details={"error": "No database configuration"},
                    timestamp=datetime.now(),
                    duration_ms=(time.time() - start_time) * 1000,
                    critical=True
                ))
                return
            
            # Test connection
            conn = psycopg2.connect(
                host=db_config.get('host', 'localhost'),
                port=db_config.get('port', 5432),
                database=db_config.get('database', 'aura_dependency_manager'),
                user=db_config.get('username', 'aura'),
                password=db_config.get('password', ''),
                connect_timeout=10
            )
            
            cursor = conn.cursor()
            
            # Test query performance
            query_start = time.time()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            query_time = (time.time() - query_start) * 1000
            
            # Get database stats
            cursor.execute("""
                SELECT 
                    pg_database_size(current_database()) as db_size,
                    (SELECT count(*) FROM pg_stat_activity WHERE state = 'active') as active_connections,
                    (SELECT setting FROM pg_settings WHERE name = 'max_connections') as max_connections
            """)
            db_size, active_connections, max_connections = cursor.fetchone()
            
            cursor.close()
            conn.close()
            
            # Evaluate performance
            if query_time > 1000:  # 1 second
                status = "degraded"
                message = f"Database is slow (query time: {query_time:.1f}ms)"
            elif active_connections / int(max_connections) > 0.8:
                status = "degraded"
                message = f"High connection usage ({active_connections}/{max_connections})"
            else:
                status = "healthy"
                message = f"Database is healthy (query time: {query_time:.1f}ms)"
            
            self.results.append(HealthCheckResult(
                name="database_connectivity",
                status=status,
                message=message,
                details={
                    "query_time_ms": query_time,
                    "database_size_mb": db_size / (1024 * 1024),
                    "active_connections": active_connections,
                    "max_connections": int(max_connections),
                    "connection_usage_percent": (active_connections / int(max_connections)) * 100
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000,
                critical=True
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="database_connectivity",
                status="unhealthy",
                message=f"Database connection failed: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000,
                critical=True
            ))
    
    async def _check_redis_connectivity(self):
        """Check Redis connectivity and performance."""
        start_time = time.time()
        
        try:
            redis_config = self.redis_config
            if not redis_config:
                # Try default connection
                redis_config = {"host": "localhost", "port": 6379, "db": 0}
            
            # Test connection
            r = redis.Redis(
                host=redis_config.get('host', 'localhost'),
                port=redis_config.get('port', 6379),
                db=redis_config.get('db', 0),
                password=redis_config.get('password'),
                socket_timeout=10,
                socket_connect_timeout=10
            )
            
            # Test ping
            ping_start = time.time()
            r.ping()
            ping_time = (time.time() - ping_start) * 1000
            
            # Get Redis info
            info = r.info()
            
            # Test set/get performance
            test_start = time.time()
            r.set("health_check_test", "test_value", ex=60)
            r.get("health_check_test")
            r.delete("health_check_test")
            operation_time = (time.time() - test_start) * 1000
            
            # Evaluate performance
            if ping_time > 100:  # 100ms
                status = "degraded"
                message = f"Redis is slow (ping time: {ping_time:.1f}ms)"
            elif info.get('used_memory', 0) / info.get('maxmemory', 1) > 0.9:
                status = "degraded"
                message = f"High memory usage ({info.get('used_memory_human', 'unknown')})"
            else:
                status = "healthy"
                message = f"Redis is healthy (ping time: {ping_time:.1f}ms)"
            
            self.results.append(HealthCheckResult(
                name="redis_connectivity",
                status=status,
                message=message,
                details={
                    "ping_time_ms": ping_time,
                    "operation_time_ms": operation_time,
                    "used_memory_mb": info.get('used_memory', 0) / (1024 * 1024),
                    "connected_clients": info.get('connected_clients', 0),
                    "total_commands_processed": info.get('total_commands_processed', 0),
                    "keyspace_hits": info.get('keyspace_hits', 0),
                    "keyspace_misses": info.get('keyspace_misses', 0)
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000,
                critical=True
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="redis_connectivity",
                status="unhealthy",
                message=f"Redis connection failed: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000,
                critical=True
            ))
    
    async def _check_log_files(self):
        """Check log files and recent errors."""
        start_time = time.time()
        
        try:
            log_directories = [
                "/var/log/aura",
                "/var/log/nginx"
            ]
            
            log_status = {}
            error_count = 0
            warning_count = 0
            recent_errors = []
            
            for log_dir in log_directories:
                if not os.path.exists(log_dir):
                    continue
                    
                for log_file in Path(log_dir).glob("*.log"):
                    try:
                        stat = log_file.stat()
                        
                        # Check if log file is being written to (modified in last 5 minutes)
                        last_modified = datetime.fromtimestamp(stat.st_mtime)
                        is_active = (datetime.now() - last_modified) < timedelta(minutes=5)
                        
                        log_status[str(log_file)] = {
                            "size_mb": stat.st_size / (1024 * 1024),
                            "last_modified": last_modified.isoformat(),
                            "is_active": is_active
                        }
                        
                        # Check for recent errors (last 100 lines)
                        if log_file.name.endswith('.log'):
                            try:
                                with open(log_file, 'r') as f:
                                    lines = f.readlines()[-100:]  # Last 100 lines
                                    
                                for line in lines:
                                    line_lower = line.lower()
                                    if 'error' in line_lower or 'exception' in line_lower:
                                        error_count += 1
                                        if len(recent_errors) < 5:  # Keep only 5 recent errors
                                            recent_errors.append({
                                                "file": str(log_file),
                                                "line": line.strip()[:200]  # Truncate long lines
                                            })
                                    elif 'warning' in line_lower or 'warn' in line_lower:
                                        warning_count += 1
                            except Exception:
                                pass  # Skip files that can't be read
                                
                    except Exception as e:
                        log_status[str(log_file)] = {"error": str(e)}
            
            # Determine status
            if error_count > 50:
                status = "unhealthy"
                message = f"High error count in logs: {error_count} errors, {warning_count} warnings"
            elif error_count > 10 or warning_count > 50:
                status = "degraded"
                message = f"Moderate issues in logs: {error_count} errors, {warning_count} warnings"
            else:
                status = "healthy"
                message = f"Log files are healthy: {error_count} errors, {warning_count} warnings"
            
            self.results.append(HealthCheckResult(
                name="log_files",
                status=status,
                message=message,
                details={
                    "log_files": log_status,
                    "error_count": error_count,
                    "warning_count": warning_count,
                    "recent_errors": recent_errors
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="log_files",
                status="unhealthy",
                message=f"Failed to check log files: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
    
    async def _check_response_times(self):
        """Check application response times."""
        start_time = time.time()
        
        try:
            test_endpoints = [
                ("main_health", "http://localhost:8080/health"),
                ("api_dependencies", "http://localhost:8080/api/v1/dependencies/graph"),
                ("monitoring_health", "http://localhost:8099/api/health")
            ]
            
            response_times = {}
            slow_endpoints = []
            
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                for name, url in test_endpoints:
                    try:
                        endpoint_start = time.time()
                        async with session.get(url) as response:
                            response_time = (time.time() - endpoint_start) * 1000
                            
                            response_times[name] = {
                                "url": url,
                                "response_time_ms": response_time,
                                "status_code": response.status
                            }
                            
                            if response_time > 2000:  # 2 seconds
                                slow_endpoints.append(f"{name} ({response_time:.0f}ms)")
                                
                    except Exception as e:
                        response_times[name] = {
                            "url": url,
                            "error": str(e)
                        }
            
            avg_response_time = sum(
                rt["response_time_ms"] for rt in response_times.values() 
                if "response_time_ms" in rt
            ) / len([rt for rt in response_times.values() if "response_time_ms" in rt])
            
            if slow_endpoints:
                status = "degraded"
                message = f"Slow response times detected: {', '.join(slow_endpoints)}"
            elif avg_response_time > 1000:
                status = "degraded"
                message = f"Average response time is high: {avg_response_time:.0f}ms"
            else:
                status = "healthy"
                message = f"Response times are good (avg: {avg_response_time:.0f}ms)"
            
            self.results.append(HealthCheckResult(
                name="response_times",
                status=status,
                message=message,
                details={
                    "response_times": response_times,
                    "average_response_time_ms": avg_response_time,
                    "slow_endpoints": slow_endpoints
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="response_times",
                status="unhealthy",
                message=f"Failed to check response times: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
    
    async def _check_error_rates(self):
        """Check application error rates from logs."""
        start_time = time.time()
        
        try:
            # Check nginx access logs for error rates
            nginx_log_path = "/var/log/nginx/aura-access.log"
            error_log_path = "/var/log/nginx/aura-error.log"
            
            total_requests = 0
            error_requests = 0
            recent_errors = []
            
            # Check access log for HTTP error codes
            if os.path.exists(nginx_log_path):
                try:
                    with open(nginx_log_path, 'r') as f:
                        lines = f.readlines()[-1000:]  # Last 1000 requests
                        
                    for line in lines:
                        total_requests += 1
                        # Look for HTTP error codes (4xx, 5xx)
                        if ' 4' in line or ' 5' in line:
                            parts = line.split()
                            if len(parts) > 8:
                                status_code = parts[8]
                                if status_code.startswith('4') or status_code.startswith('5'):
                                    error_requests += 1
                except Exception:
                    pass
            
            # Check error log
            if os.path.exists(error_log_path):
                try:
                    with open(error_log_path, 'r') as f:
                        error_lines = f.readlines()[-50:]  # Last 50 errors
                        
                    for line in error_lines:
                        if len(recent_errors) < 5:
                            recent_errors.append(line.strip()[:200])
                except Exception:
                    pass
            
            error_rate = (error_requests / total_requests * 100) if total_requests > 0 else 0
            
            if error_rate > 10:  # 10%
                status = "unhealthy"
                message = f"High error rate: {error_rate:.1f}% ({error_requests}/{total_requests})"
            elif error_rate > 5:  # 5%
                status = "degraded"
                message = f"Elevated error rate: {error_rate:.1f}% ({error_requests}/{total_requests})"
            else:
                status = "healthy"
                message = f"Error rate is normal: {error_rate:.1f}% ({error_requests}/{total_requests})"
            
            self.results.append(HealthCheckResult(
                name="error_rates",
                status=status,
                message=message,
                details={
                    "error_rate_percent": error_rate,
                    "total_requests": total_requests,
                    "error_requests": error_requests,
                    "recent_errors": recent_errors
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="error_rates",
                status="unhealthy",
                message=f"Failed to check error rates: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
    
    async def _check_resource_usage(self):
        """Check detailed resource usage patterns."""
        start_time = time.time()
        
        try:
            # Process information
            aura_processes = []
            total_cpu = 0
            total_memory = 0
            
            for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent', 'cmdline']):
                try:
                    if any('aura' in str(cmd).lower() for cmd in proc.info['cmdline'] or []):
                        aura_processes.append({
                            'pid': proc.info['pid'],
                            'name': proc.info['name'],
                            'cpu_percent': proc.info['cpu_percent'],
                            'memory_percent': proc.info['memory_percent']
                        })
                        total_cpu += proc.info['cpu_percent'] or 0
                        total_memory += proc.info['memory_percent'] or 0
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            # File descriptor usage
            try:
                fd_count = len(os.listdir('/proc/self/fd'))
            except:
                fd_count = 0
            
            # Thread count
            thread_count = threading.active_count() if 'threading' in sys.modules else 0
            
            status = "healthy"
            issues = []
            
            if total_cpu > 200:  # 200% CPU (2 cores)
                status = "degraded"
                issues.append(f"High CPU usage by AURA processes: {total_cpu:.1f}%")
            
            if total_memory > 50:  # 50% memory
                status = "degraded"
                issues.append(f"High memory usage by AURA processes: {total_memory:.1f}%")
            
            if fd_count > 1000:
                status = "degraded"
                issues.append(f"High file descriptor usage: {fd_count}")
            
            message = "; ".join(issues) if issues else f"Resource usage is normal (CPU: {total_cpu:.1f}%, Memory: {total_memory:.1f}%)"
            
            self.results.append(HealthCheckResult(
                name="resource_usage",
                status=status,
                message=message,
                details={
                    "aura_processes": aura_processes,
                    "total_cpu_percent": total_cpu,
                    "total_memory_percent": total_memory,
                    "file_descriptors": fd_count,
                    "thread_count": thread_count,
                    "process_count": len(aura_processes)
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="resource_usage",
                status="unhealthy",
                message=f"Failed to check resource usage: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
    
    async def _check_ssl_certificates(self):
        """Check SSL certificate validity."""
        start_time = time.time()
        
        try:
            # This is a placeholder for SSL certificate checking
            # In a real implementation, you would check certificate expiration dates
            
            self.results.append(HealthCheckResult(
                name="ssl_certificates",
                status="healthy",
                message="SSL certificate check not implemented",
                details={"note": "SSL certificate validation should be implemented based on your setup"},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="ssl_certificates",
                status="unhealthy",
                message=f"Failed to check SSL certificates: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
    
    async def _check_file_permissions(self):
        """Check critical file permissions."""
        start_time = time.time()
        
        try:
            critical_paths = [
                "/opt/aura",
                "/var/log/aura",
                "/etc/aura",
                "/var/lib/aura"
            ]
            
            permission_issues = []
            
            for path in critical_paths:
                if os.path.exists(path):
                    stat_info = os.stat(path)
                    
                    # Check if aura user owns the directory
                    try:
                        import pwd
                        owner = pwd.getpwuid(stat_info.st_uid).pw_name
                        if owner != 'aura' and owner != 'root':
                            permission_issues.append(f"{path} owned by {owner} (should be aura or root)")
                    except:
                        pass
                    
                    # Check permissions
                    mode = oct(stat_info.st_mode)[-3:]
                    if path in ["/opt/aura", "/var/lib/aura"] and not mode.startswith('7'):
                        permission_issues.append(f"{path} has restrictive permissions: {mode}")
            
            if permission_issues:
                status = "degraded"
                message = f"Permission issues found: {'; '.join(permission_issues)}"
            else:
                status = "healthy"
                message = "File permissions are correct"
            
            self.results.append(HealthCheckResult(
                name="file_permissions",
                status=status,
                message=message,
                details={
                    "checked_paths": critical_paths,
                    "permission_issues": permission_issues
                },
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
            
        except Exception as e:
            self.results.append(HealthCheckResult(
                name="file_permissions",
                status="unhealthy",
                message=f"Failed to check file permissions: {str(e)}",
                details={"error": str(e)},
                timestamp=datetime.now(),
                duration_ms=(time.time() - start_time) * 1000
            ))
    
    def _generate_health_summary(self) -> Dict[str, Any]:
        """Generate comprehensive health summary."""
        total_checks = len(self.results)
        healthy_checks = len([r for r in self.results if r.status == "healthy"])
        degraded_checks = len([r for r in self.results if r.status == "degraded"])
        unhealthy_checks = len([r for r in self.results if r.status == "unhealthy"])
        
        critical_failures = [r for r in self.results if r.status == "unhealthy" and r.critical]
        
        # Overall status
        if critical_failures:
            overall_status = "unhealthy"
        elif unhealthy_checks > 0 or degraded_checks > total_checks * 0.3:
            overall_status = "degraded"
        else:
            overall_status = "healthy"
        
        # Performance metrics
        avg_response_time = sum(r.duration_ms for r in self.results) / len(self.results)
        
        return {
            "timestamp": datetime.now().isoformat(),
            "overall_status": overall_status,
            "summary": {
                "total_checks": total_checks,
                "healthy": healthy_checks,
                "degraded": degraded_checks,
                "unhealthy": unhealthy_checks,
                "critical_failures": len(critical_failures)
            },
            "performance": {
                "total_check_time_ms": (time.time() - self.start_time) * 1000,
                "average_check_time_ms": avg_response_time
            },
            "critical_issues": [
                {
                    "name": r.name,
                    "message": r.message,
                    "details": r.details
                }
                for r in critical_failures
            ],
            "detailed_results": [asdict(r) for r in self.results]
        }

def load_config(config_file: str) -> Dict[str, Any]:
    """Load configuration from file."""
    if os.path.exists(config_file):
        with open(config_file, 'r') as f:
            if config_file.endswith('.json'):
                return json.load(f)
            elif config_file.endswith('.yaml') or config_file.endswith('.yml'):
                import yaml
                return yaml.safe_load(f)
    
    # Default configuration
    return {
        "timeout": 30,
        "critical_thresholds": {
            "cpu_percent": 90,
            "memory_percent": 95,
            "disk_percent": 95
        },
        "warning_thresholds": {
            "cpu_percent": 80,
            "memory_percent": 85,
            "disk_percent": 85
        },
        "endpoints": {
            "main_app": "http://localhost:8080/health",
            "monitoring": "http://localhost:8099/api/health",
            "health_monitor": "http://localhost:8098/health",
            "metrics": "http://localhost:9090/metrics"
        },
        "database": {
            "host": "localhost",
            "port": 5432,
            "database": "aura_dependency_manager",
            "username": "aura",
            "password": os.getenv("DB_PASSWORD", "")
        },
        "redis": {
            "host": "localhost",
            "port": 6379,
            "db": 0,
            "password": os.getenv("REDIS_PASSWORD", "")
        }
    }

async def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="AURA Production Health Check")
    parser.add_argument("--config", "-c", default="/etc/aura/health_check_config.json",
                       help="Configuration file path")
    parser.add_argument("--output", "-o", choices=["json", "text", "both"], default="both",
                       help="Output format")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Verbose output")
    parser.add_argument("--critical-only", action="store_true",
                       help="Only show critical issues")
    
    args = parser.parse_args()
    
    # Load configuration
    config = load_config(args.config)
    
    # Set logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Run health checks
    checker = ProductionHealthChecker(config)
    results = await checker.run_all_checks()
    
    # Output results
    if args.output in ["json", "both"]:
        print(json.dumps(results, indent=2, default=str))
    
    if args.output in ["text", "both"]:
        print("\n" + "="*80)
        print("AURA DEPENDENCY MANAGER - PRODUCTION HEALTH CHECK")
        print("="*80)
        print(f"Overall Status: {results['overall_status'].upper()}")
        print(f"Timestamp: {results['timestamp']}")
        print(f"Total Checks: {results['summary']['total_checks']}")
        print(f"Healthy: {results['summary']['healthy']}")
        print(f"Degraded: {results['summary']['degraded']}")
        print(f"Unhealthy: {results['summary']['unhealthy']}")
        print(f"Check Duration: {results['performance']['total_check_time_ms']:.0f}ms")
        
        if results['critical_issues']:
            print("\nCRITICAL ISSUES:")
            for issue in results['critical_issues']:
                print(f"  ❌ {issue['name']}: {issue['message']}")
        
        if not args.critical_only:
            print("\nDETAILED RESULTS:")
            for result in results['detailed_results']:
                status_icon = "✅" if result['status'] == "healthy" else "⚠️" if result['status'] == "degraded" else "❌"
                print(f"  {status_icon} {result['name']}: {result['message']} ({result['duration_ms']:.0f}ms)")
    
    # Exit with appropriate code
    if results['overall_status'] == "unhealthy":
        sys.exit(2)
    elif results['overall_status'] == "degraded":
        sys.exit(1)
    else:
        sys.exit(0)

if __name__ == "__main__":
    asyncio.run(main())