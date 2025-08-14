"""Core health checking functionality."""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import aiohttp
import structlog

from .models import (
    HealthStatus, 
    HealthCheckResult, 
    ServiceHealth, 
    SystemHealth,
    HealthCheckConfig,
    ServiceType,
    DependencyType
)

logger = structlog.get_logger(__name__)


class CircuitBreaker:
    """Circuit breaker for health checks."""
    
    def __init__(self, failure_threshold: int = 5, timeout_seconds: float = 60):
        self.failure_threshold = failure_threshold
        self.timeout_seconds = timeout_seconds
        self.failure_count = 0
        self.last_failure_time: Optional[float] = None
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
    
    def can_execute(self) -> bool:
        """Check if operation can be executed."""
        if self.state == "CLOSED":
            return True
        
        if self.state == "OPEN":
            if self.last_failure_time and (time.time() - self.last_failure_time) > self.timeout_seconds:
                self.state = "HALF_OPEN"
                return True
            return False
        
        # HALF_OPEN state
        return True
    
    def record_success(self):
        """Record successful operation."""
        if self.state == "HALF_OPEN":
            self.state = "CLOSED"
        self.failure_count = 0
    
    def record_failure(self):
        """Record failed operation."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"


class HealthChecker:
    """Core health checking functionality."""
    
    def __init__(self):
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.last_check_times: Dict[str, datetime] = {}
        self.check_history: Dict[str, List[HealthCheckResult]] = {}
    
    def get_circuit_breaker(self, service_name: str) -> CircuitBreaker:
        """Get or create circuit breaker for service."""
        if service_name not in self.circuit_breakers:
            self.circuit_breakers[service_name] = CircuitBreaker()
        return self.circuit_breakers[service_name]
    
    async def check_service_health(self, config: HealthCheckConfig) -> ServiceHealth:
        """Check health of a single service."""
        start_time = time.time()
        service_name = config.service_name
        
        logger.debug("Checking service health", service=service_name)
        
        # Initialize service health
        service_health = ServiceHealth(
            service_name=service_name,
            service_type=config.service_type,
            overall_status=HealthStatus.UNKNOWN,
            url=config.url
        )
        
        # Check if circuit breaker allows execution
        circuit_breaker = self.get_circuit_breaker(service_name)
        if not circuit_breaker.can_execute():
            logger.warning("Circuit breaker open, skipping health check", service=service_name)
            service_health.overall_status = HealthStatus.UNHEALTHY
            service_health.health_checks.append(HealthCheckResult(
                name="circuit_breaker",
                status=HealthStatus.UNHEALTHY,
                message="Circuit breaker is open",
                error="Service has exceeded failure threshold"
            ))
            return service_health
        
        try:
            # Perform basic connectivity check
            connectivity_result = await self._check_connectivity(config)
            service_health.health_checks.append(connectivity_result)
            
            if connectivity_result.status == HealthStatus.HEALTHY:
                # Get detailed health information
                detailed_health = await self._get_detailed_health(config)
                if detailed_health:
                    service_health.health_checks.extend(detailed_health.get("checks", []))
                    service_health.metrics = detailed_health.get("metrics", {})
                    service_health.version = detailed_health.get("version")
                    service_health.uptime_seconds = detailed_health.get("uptime")
                
                # Check dependencies
                if config.dependencies:
                    dependency_results = await self._check_dependencies(config)
                    service_health.dependencies = dependency_results
                
                # Perform custom checks
                if config.custom_checks:
                    custom_results = await self._perform_custom_checks(config)
                    service_health.health_checks.extend(custom_results)
            
            # Determine overall status
            service_health.overall_status = self._determine_overall_status(service_health)
            
            # Record success/failure for circuit breaker
            if service_health.overall_status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED]:
                circuit_breaker.record_success()
            else:
                circuit_breaker.record_failure()
            
            # Update timestamps
            service_health.last_check = datetime.utcnow()
            if service_health.overall_status == HealthStatus.HEALTHY:
                service_health.last_healthy = datetime.utcnow()
            
            # Store in history
            self._store_check_history(service_name, service_health)
            
            logger.info("Service health check completed",
                       service=service_name,
                       status=service_health.overall_status,
                       duration_ms=(time.time() - start_time) * 1000)
            
            return service_health
            
        except Exception as e:
            logger.error("Health check failed", service=service_name, error=str(e), exc_info=True)
            
            circuit_breaker.record_failure()
            
            service_health.overall_status = HealthStatus.UNHEALTHY
            service_health.health_checks.append(HealthCheckResult(
                name="health_check_error",
                status=HealthStatus.UNHEALTHY,
                message="Health check failed",
                error=str(e),
                response_time_ms=(time.time() - start_time) * 1000
            ))
            
            return service_health
    
    async def _check_connectivity(self, config: HealthCheckConfig) -> HealthCheckResult:
        """Check basic connectivity to service."""
        start_time = time.time()
        
        try:
            timeout = aiohttp.ClientTimeout(total=config.timeout_seconds)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                health_url = f"{config.url.rstrip('/')}{config.health_endpoint}"
                
                async with session.get(health_url) as response:
                    response_time = (time.time() - start_time) * 1000
                    
                    if response.status == 200:
                        return HealthCheckResult(
                            name="connectivity",
                            status=HealthStatus.HEALTHY,
                            message="Service is reachable",
                            response_time_ms=response_time,
                            details={"status_code": response.status}
                        )
                    else:
                        return HealthCheckResult(
                            name="connectivity",
                            status=HealthStatus.DEGRADED,
                            message=f"Service returned status {response.status}",
                            response_time_ms=response_time,
                            details={"status_code": response.status}
                        )
        
        except asyncio.TimeoutError:
            return HealthCheckResult(
                name="connectivity",
                status=HealthStatus.UNHEALTHY,
                message="Connection timeout",
                response_time_ms=(time.time() - start_time) * 1000,
                error="Request timed out"
            )
        
        except aiohttp.ClientConnectorError as e:
            return HealthCheckResult(
                name="connectivity",
                status=HealthStatus.UNHEALTHY,
                message="Connection failed",
                response_time_ms=(time.time() - start_time) * 1000,
                error=str(e)
            )
        
        except Exception as e:
            return HealthCheckResult(
                name="connectivity",
                status=HealthStatus.UNHEALTHY,
                message="Unexpected error",
                response_time_ms=(time.time() - start_time) * 1000,
                error=str(e)
            )
    
    async def _get_detailed_health(self, config: HealthCheckConfig) -> Optional[Dict[str, Any]]:
        """Get detailed health information from service."""
        try:
            timeout = aiohttp.ClientTimeout(total=config.timeout_seconds)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                health_url = f"{config.url.rstrip('/')}{config.health_endpoint}"
                
                async with session.get(health_url) as response:
                    if response.status == 200:
                        try:
                            data = await response.json()
                            return self._parse_health_response(data)
                        except Exception as e:
                            logger.warning("Failed to parse health response", 
                                         service=config.service_name, error=str(e))
                            return None
            
            return None
            
        except Exception as e:
            logger.debug("Failed to get detailed health", 
                        service=config.service_name, error=str(e))
            return None
    
    def _parse_health_response(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Parse health response from service."""
        parsed = {
            "checks": [],
            "metrics": {},
            "version": None,
            "uptime": None
        }
        
        # Extract version
        parsed["version"] = data.get("version")
        
        # Extract uptime
        if "uptime" in data:
            parsed["uptime"] = data["uptime"]
        elif "uptime_seconds" in data:
            parsed["uptime"] = data["uptime_seconds"]
        
        # Extract metrics
        if "metrics" in data:
            parsed["metrics"] = data["metrics"]
        
        # Extract individual checks
        if "checks" in data:
            for check_name, check_data in data["checks"].items():
                if isinstance(check_data, dict):
                    status = HealthStatus.HEALTHY if check_data.get("healthy", True) else HealthStatus.UNHEALTHY
                    parsed["checks"].append(HealthCheckResult(
                        name=check_name,
                        status=status,
                        message=check_data.get("message", ""),
                        details=check_data.get("details", {}),
                        error=check_data.get("error")
                    ))
        
        # Extract dependencies
        if "dependencies" in data:
            for dep_name, dep_data in data["dependencies"].items():
                if isinstance(dep_data, dict):
                    status = HealthStatus.HEALTHY if dep_data.get("healthy", True) else HealthStatus.UNHEALTHY
                    parsed["checks"].append(HealthCheckResult(
                        name=f"dependency_{dep_name}",
                        status=status,
                        message=dep_data.get("message", ""),
                        details=dep_data.get("details", {}),
                        error=dep_data.get("error")
                    ))
        
        return parsed
    
    async def _check_dependencies(self, config: HealthCheckConfig) -> Dict[str, HealthCheckResult]:
        """Check service dependencies."""
        dependency_results = {}
        
        for dependency in config.dependencies:
            # This would be expanded to check specific dependency types
            # For now, just create a placeholder
            dependency_results[dependency] = HealthCheckResult(
                name=dependency,
                status=HealthStatus.UNKNOWN,
                message="Dependency check not implemented",
                details={"dependency_type": "unknown"}
            )
        
        return dependency_results
    
    async def _perform_custom_checks(self, config: HealthCheckConfig) -> List[HealthCheckResult]:
        """Perform custom health checks."""
        custom_results = []
        
        for check_name, check_config in config.custom_checks.items():
            # This would be expanded to perform actual custom checks
            # For now, just create a placeholder
            custom_results.append(HealthCheckResult(
                name=f"custom_{check_name}",
                status=HealthStatus.UNKNOWN,
                message="Custom check not implemented",
                details=check_config
            ))
        
        return custom_results
    
    def _determine_overall_status(self, service_health: ServiceHealth) -> HealthStatus:
        """Determine overall service status from individual checks."""
        if not service_health.health_checks:
            return HealthStatus.UNKNOWN
        
        # Count status types
        healthy_count = sum(1 for check in service_health.health_checks 
                          if check.status == HealthStatus.HEALTHY)
        degraded_count = sum(1 for check in service_health.health_checks 
                           if check.status == HealthStatus.DEGRADED)
        unhealthy_count = sum(1 for check in service_health.health_checks 
                            if check.status == HealthStatus.UNHEALTHY)
        
        # Determine overall status
        if unhealthy_count > 0:
            return HealthStatus.UNHEALTHY
        elif degraded_count > 0:
            return HealthStatus.DEGRADED
        elif healthy_count > 0:
            return HealthStatus.HEALTHY
        else:
            return HealthStatus.UNKNOWN
    
    def _store_check_history(self, service_name: str, service_health: ServiceHealth):
        """Store health check in history."""
        if service_name not in self.check_history:
            self.check_history[service_name] = []
        
        # Store summary result
        summary_result = HealthCheckResult(
            name="overall",
            status=service_health.overall_status,
            message=f"Overall status: {service_health.overall_status}",
            details={
                "total_checks": len(service_health.health_checks),
                "healthy_checks": len([c for c in service_health.health_checks if c.status == HealthStatus.HEALTHY]),
                "degraded_checks": len([c for c in service_health.health_checks if c.status == HealthStatus.DEGRADED]),
                "unhealthy_checks": len([c for c in service_health.health_checks if c.status == HealthStatus.UNHEALTHY])
            }
        )
        
        self.check_history[service_name].append(summary_result)
        
        # Keep only recent history (last 100 checks)
        if len(self.check_history[service_name]) > 100:
            self.check_history[service_name] = self.check_history[service_name][-100:]
    
    def get_check_history(self, service_name: str, limit: int = 50) -> List[HealthCheckResult]:
        """Get health check history for a service."""
        if service_name not in self.check_history:
            return []
        
        return self.check_history[service_name][-limit:]
    
    async def check_system_health(self, configs: List[HealthCheckConfig]) -> SystemHealth:
        """Check health of all services and return system health."""
        logger.info("Starting system health check", service_count=len(configs))
        
        # Check all services concurrently
        tasks = [self.check_service_health(config) for config in configs]
        service_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        services = {}
        healthy_count = 0
        degraded_count = 0
        unhealthy_count = 0
        
        for i, result in enumerate(service_results):
            if isinstance(result, Exception):
                logger.error("Service health check failed", 
                           service=configs[i].service_name, 
                           error=str(result))
                
                # Create unhealthy service health
                service_health = ServiceHealth(
                    service_name=configs[i].service_name,
                    service_type=configs[i].service_type,
                    overall_status=HealthStatus.UNHEALTHY,
                    url=configs[i].url
                )
                service_health.health_checks.append(HealthCheckResult(
                    name="system_error",
                    status=HealthStatus.UNHEALTHY,
                    message="System error during health check",
                    error=str(result)
                ))
                services[configs[i].service_name] = service_health
                unhealthy_count += 1
            else:
                services[result.service_name] = result
                
                if result.overall_status == HealthStatus.HEALTHY:
                    healthy_count += 1
                elif result.overall_status == HealthStatus.DEGRADED:
                    degraded_count += 1
                else:
                    unhealthy_count += 1
        
        # Determine overall system status
        total_services = len(configs)
        if unhealthy_count == 0 and degraded_count == 0:
            overall_status = HealthStatus.HEALTHY
        elif unhealthy_count == 0:
            overall_status = HealthStatus.DEGRADED
        elif unhealthy_count < total_services // 2:  # Less than half unhealthy
            overall_status = HealthStatus.DEGRADED
        else:
            overall_status = HealthStatus.UNHEALTHY
        
        # Create system health
        system_health = SystemHealth(
            overall_status=overall_status,
            services=services,
            total_services=total_services,
            healthy_services=healthy_count,
            degraded_services=degraded_count,
            unhealthy_services=unhealthy_count,
            system_metrics={
                "check_duration_seconds": time.time(),  # Will be updated by caller
                "services_checked": total_services,
                "concurrent_checks": len(tasks)
            }
        )
        
        logger.info("System health check completed",
                   overall_status=overall_status,
                   healthy=healthy_count,
                   degraded=degraded_count,
                   unhealthy=unhealthy_count)
        
        return system_health