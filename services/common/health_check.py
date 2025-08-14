#!/usr/bin/env python3
"""
Standardized health check framework for AURA services.
Provides consistent health monitoring, dependency checking, and metrics collection.
"""

import asyncio
import time
import logging
from typing import Dict, List, Any, Optional, Callable, Awaitable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import psutil
import json


class HealthStatus(Enum):
    """Health status levels."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


@dataclass
class ComponentHealth:
    """Health status of a service component."""
    name: str
    status: HealthStatus
    message: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    last_checked: datetime = field(default_factory=datetime.utcnow)
    response_time_ms: Optional[float] = None


@dataclass
class ServiceMetrics:
    """Service performance metrics."""
    uptime_seconds: float
    memory_usage_mb: float
    memory_percent: float
    cpu_percent: float
    thread_count: int
    request_count: int = 0
    error_count: int = 0
    avg_response_time_ms: float = 0.0


class HealthChecker:
    """Centralized health checking for services."""
    
    def __init__(self, service_name: str, version: str = "1.0.0"):
        self.service_name = service_name
        self.version = version
        self.start_time = time.time()
        self.logger = logging.getLogger(f"{service_name}.health")
        
        # Component health checkers
        self.component_checkers: Dict[str, Callable[[], Awaitable[ComponentHealth]]] = {}
        
        # Metrics tracking
        self.request_count = 0
        self.error_count = 0
        self.response_times: List[float] = []
        self.max_response_times = 1000  # Keep last 1000 response times
        
        # Health check cache
        self.cache_ttl_seconds = 30
        self.cached_health: Optional[Dict[str, Any]] = None
        self.cache_timestamp: Optional[datetime] = None
    
    def register_component_checker(
        self, 
        component_name: str, 
        checker: Callable[[], Awaitable[ComponentHealth]]
    ):
        """Register a health checker for a service component."""
        self.component_checkers[component_name] = checker
        self.logger.info(f"Registered health checker for component: {component_name}")
    
    def record_request(self, response_time_ms: float, is_error: bool = False):
        """Record request metrics."""
        self.request_count += 1
        if is_error:
            self.error_count += 1
        
        self.response_times.append(response_time_ms)
        if len(self.response_times) > self.max_response_times:
            self.response_times.pop(0)
    
    async def check_health(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Perform comprehensive health check.
        
        Args:
            force_refresh: Skip cache and force fresh health check
        
        Returns:
            Dict containing health status and metrics
        """
        # Check cache first
        if not force_refresh and self._is_cache_valid():
            return self.cached_health
        
        start_time = time.time()
        
        # Check all components
        component_results = {}
        overall_status = HealthStatus.HEALTHY
        
        for component_name, checker in self.component_checkers.items():
            try:
                component_health = await asyncio.wait_for(checker(), timeout=10.0)
                component_results[component_name] = {
                    "status": component_health.status.value,
                    "message": component_health.message,
                    "details": component_health.details,
                    "last_checked": component_health.last_checked.isoformat(),
                    "response_time_ms": component_health.response_time_ms
                }
                
                # Update overall status based on component status
                if component_health.status == HealthStatus.UNHEALTHY:
                    overall_status = HealthStatus.UNHEALTHY
                elif component_health.status == HealthStatus.DEGRADED and overall_status == HealthStatus.HEALTHY:
                    overall_status = HealthStatus.DEGRADED
                    
            except asyncio.TimeoutError:
                component_results[component_name] = {
                    "status": HealthStatus.UNHEALTHY.value,
                    "message": "Health check timeout",
                    "last_checked": datetime.utcnow().isoformat(),
                    "response_time_ms": 10000  # Timeout duration
                }
                overall_status = HealthStatus.UNHEALTHY
                
            except Exception as e:
                self.logger.error(f"Health check failed for {component_name}: {e}")
                component_results[component_name] = {
                    "status": HealthStatus.UNHEALTHY.value,
                    "message": f"Health check error: {str(e)}",
                    "last_checked": datetime.utcnow().isoformat()
                }
                overall_status = HealthStatus.UNHEALTHY
        
        # Collect service metrics
        metrics = self._collect_metrics()
        
        # Build health response
        health_response = {
            "status": overall_status.value,
            "service": self.service_name,
            "version": self.version,
            "timestamp": datetime.utcnow().isoformat(),
            "response_time_ms": (time.time() - start_time) * 1000,
            "components": component_results,
            "metrics": {
                "uptime_seconds": metrics.uptime_seconds,
                "memory": {
                    "usage_mb": metrics.memory_usage_mb,
                    "percent": metrics.memory_percent
                },
                "cpu": {
                    "percent": metrics.cpu_percent,
                    "thread_count": metrics.thread_count
                },
                "requests": {
                    "total": metrics.request_count,
                    "errors": metrics.error_count,
                    "error_rate": metrics.error_count / max(metrics.request_count, 1),
                    "avg_response_time_ms": metrics.avg_response_time_ms
                }
            }
        }
        
        # Cache the result
        self.cached_health = health_response
        self.cache_timestamp = datetime.utcnow()
        
        return health_response
    
    def _is_cache_valid(self) -> bool:
        """Check if cached health data is still valid."""
        if not self.cached_health or not self.cache_timestamp:
            return False
        
        cache_age = datetime.utcnow() - self.cache_timestamp
        return cache_age.total_seconds() < self.cache_ttl_seconds
    
    def _collect_metrics(self) -> ServiceMetrics:
        """Collect current service metrics."""
        try:
            process = psutil.Process()
            memory_info = process.memory_info()
            
            avg_response_time = 0.0
            if self.response_times:
                avg_response_time = sum(self.response_times) / len(self.response_times)
            
            return ServiceMetrics(
                uptime_seconds=time.time() - self.start_time,
                memory_usage_mb=memory_info.rss / 1024 / 1024,
                memory_percent=process.memory_percent(),
                cpu_percent=process.cpu_percent(),
                thread_count=process.num_threads(),
                request_count=self.request_count,
                error_count=self.error_count,
                avg_response_time_ms=avg_response_time
            )
        except Exception as e:
            self.logger.error(f"Failed to collect metrics: {e}")
            return ServiceMetrics(
                uptime_seconds=time.time() - self.start_time,
                memory_usage_mb=0.0,
                memory_percent=0.0,
                cpu_percent=0.0,
                thread_count=0
            )


# Common health checkers for typical service dependencies

async def check_database_health(
    connection_test: Callable[[], Awaitable[bool]], 
    db_name: str = "database"
) -> ComponentHealth:
    """Generic database health checker."""
    start_time = time.time()
    
    try:
        is_connected = await asyncio.wait_for(connection_test(), timeout=5.0)
        response_time = (time.time() - start_time) * 1000
        
        if is_connected:
            return ComponentHealth(
                name=db_name,
                status=HealthStatus.HEALTHY,
                message="Database connection successful",
                response_time_ms=response_time
            )
        else:
            return ComponentHealth(
                name=db_name,
                status=HealthStatus.UNHEALTHY,
                message="Database connection failed",
                response_time_ms=response_time
            )
    except asyncio.TimeoutError:
        return ComponentHealth(
            name=db_name,
            status=HealthStatus.UNHEALTHY,
            message="Database connection timeout",
            response_time_ms=5000
        )
    except Exception as e:
        return ComponentHealth(
            name=db_name,
            status=HealthStatus.UNHEALTHY,
            message=f"Database health check error: {str(e)}",
            response_time_ms=(time.time() - start_time) * 1000
        )


async def check_external_service_health(
    service_url: str, 
    service_name: str,
    timeout: float = 5.0
) -> ComponentHealth:
    """Generic external service health checker."""
    import httpx
    
    start_time = time.time()
    
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(f"{service_url}/health")
            response_time = (time.time() - start_time) * 1000
            
            if response.status_code == 200:
                return ComponentHealth(
                    name=service_name,
                    status=HealthStatus.HEALTHY,
                    message="External service responding",
                    details={"status_code": response.status_code},
                    response_time_ms=response_time
                )
            else:
                return ComponentHealth(
                    name=service_name,
                    status=HealthStatus.DEGRADED,
                    message=f"External service returned {response.status_code}",
                    details={"status_code": response.status_code},
                    response_time_ms=response_time
                )
    except Exception as e:
        return ComponentHealth(
            name=service_name,
            status=HealthStatus.UNHEALTHY,
            message=f"External service unreachable: {str(e)}",
            response_time_ms=(time.time() - start_time) * 1000
        )