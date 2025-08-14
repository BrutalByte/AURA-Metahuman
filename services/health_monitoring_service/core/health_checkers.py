"""
Health checker implementations for different types of services.

Provides concrete implementations of health checkers for HTTP services,
Docker containers, and custom AURA service checks.
"""

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Any, Optional, Set
import httpx
import docker
from docker.errors import DockerException

from .interfaces import IHealthChecker, HealthStatus, ServiceStatusEnum

logger = logging.getLogger(__name__)


@dataclass
class HealthCheckerConfig:
    """Configuration for health checkers."""
    http_timeout: float = 10.0
    http_connect_timeout: float = 5.0
    max_connections: int = 10
    verify_ssl: bool = False
    follow_redirects: bool = True
    retry_attempts: int = 1
    retry_delay: float = 1.0


class HTTPHealthChecker(IHealthChecker):
    """Health checker for HTTP-based services."""
    
    # Status mapping for consistent interpretation
    STATUS_MAPPINGS = {
        ServiceStatusEnum.HEALTHY: {"healthy", "ok", "up", "running", "active"},
        ServiceStatusEnum.FAILED: {"unhealthy", "down", "failed", "error", "critical"},
        ServiceStatusEnum.DEGRADED: {"degraded", "warning", "partial", "limited"},
        ServiceStatusEnum.RECOVERING: {"recovering", "starting", "initializing"}
    }
    
    def __init__(self, config: Optional[HealthCheckerConfig] = None):
        self.config = config or HealthCheckerConfig()
        
        # Configure HTTP client with connection limits and timeouts
        limits = httpx.Limits(
            max_keepalive_connections=self.config.max_connections, 
            max_connections=self.config.max_connections * 2
        )
        timeout_config = httpx.Timeout(
            self.config.http_timeout, 
            connect=self.config.http_connect_timeout
        )
        self.client = httpx.AsyncClient(
            timeout=timeout_config,
            limits=limits,
            follow_redirects=self.config.follow_redirects,
            verify=self.config.verify_ssl
        )
    
    async def check_health(self, service_name: str, config: Dict[str, Any]) -> HealthStatus:
        """Check health of an HTTP service."""
        start_time = time.time()
        
        try:
            # Build health check URL
            address = config.get("address", "localhost")
            port = config.get("port", 80)
            health_endpoint = config.get("health_endpoint", "/health")
            
            url = f"http://{address}:{port}{health_endpoint}"
            
            # Perform health check
            response = await self.client.get(url)
            response_time = time.time() - start_time
            
            # Determine status based on response
            status, error_details = self._determine_status_from_http_code(response.status_code)
            
            # Extract metrics from response if available
            metrics = {"response_time": response_time, "status_code": response.status_code}
            
            # Parse response data and update status if needed
            parsed_status = self._parse_response_status(response, service_name)
            if parsed_status is not None:
                status = parsed_status
            
            # Extract additional metrics from response
            additional_metrics = self._extract_response_metrics(response, service_name)
            metrics.update(additional_metrics)
            
            return HealthStatus(
                service_name=service_name,
                status=status,
                last_check=datetime.now(),
                response_time=response_time,
                error_details=error_details,
                metrics=metrics
            )
            
        except httpx.TimeoutException:
            return HealthStatus(
                service_name=service_name,
                status=ServiceStatusEnum.FAILED,
                last_check=datetime.now(),
                response_time=self.config.http_timeout,
                error_details="Health check timeout",
                metrics={"timeout": True}
            )
            
        except httpx.ConnectError as e:
            return HealthStatus(
                service_name=service_name,
                status=ServiceStatusEnum.FAILED,
                last_check=datetime.now(),
                response_time=time.time() - start_time,
                error_details=f"Connection failed: {str(e)}",
                metrics={"connection_error": True}
            )
            
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            return HealthStatus(
                service_name=service_name,
                status=ServiceStatusEnum.FAILED,
                last_check=datetime.now(),
                response_time=time.time() - start_time,
                error_details=f"HTTP error: {str(e)}",
                metrics={"http_error": str(e)}
            )
        except Exception as e:
            logger.error(f"Unexpected error during health check for {service_name}: {e}", exc_info=True)
            return HealthStatus(
                service_name=service_name,
                status=ServiceStatusEnum.FAILED,
                last_check=datetime.now(),
                response_time=time.time() - start_time,
                error_details=f"Unexpected health check error: {str(e)}",
                metrics={"unexpected_error": str(e)}
            )
    
    def _parse_response_status(self, response: httpx.Response, service_name: str) -> Optional[ServiceStatusEnum]:
        """Parse health status from response data."""
        try:
            response_data = response.json()
            if not isinstance(response_data, dict) or "status" not in response_data:
                return None
                
            response_status = response_data["status"]
            if not isinstance(response_status, str):
                return None
                
            status_lower = response_status.lower()
            logger.debug(f"Service {service_name} returned status: {response_status}")
            
            # Use status mappings for consistent interpretation
            for status_enum, status_strings in self.STATUS_MAPPINGS.items():
                if status_lower in status_strings:
                    if status_enum == ServiceStatusEnum.HEALTHY:
                        logger.debug(f"Service {service_name} marked as {status_enum.value.upper()} based on response status")
                    return status_enum
                
        except Exception as e:
            logger.debug(f"Could not parse JSON response for {service_name}: {e}")
            
        return None
    
    def _determine_status_from_http_code(self, status_code: int) -> tuple[ServiceStatusEnum, Optional[str]]:
        """Determine service status from HTTP status code."""
        if 200 <= status_code < 300:
            return ServiceStatusEnum.HEALTHY, None
        elif 500 <= status_code < 600:
            return ServiceStatusEnum.FAILED, f"Server error: HTTP {status_code}"
        elif status_code == 429:
            return ServiceStatusEnum.DEGRADED, f"Rate limited: HTTP {status_code}"
        elif 400 <= status_code < 500:
            return ServiceStatusEnum.DEGRADED, f"Client error: HTTP {status_code}"
        else:
            return ServiceStatusEnum.DEGRADED, f"Unexpected status: HTTP {status_code}"

    def _extract_response_metrics(self, response: httpx.Response, service_name: str) -> Dict[str, Any]:
        """Extract additional metrics from response data."""
        metrics = {}
        try:
            response_data = response.json()
            if isinstance(response_data, dict):
                metrics.update(response_data.get("metrics", {}))
                
                # Extract specific fields that provide useful metrics
                for field in ["components", "details", "version", "uptime"]:
                    if field in response_data:
                        metrics[field] = response_data[field]
                        
        except Exception as e:
            logger.debug(f"Could not extract metrics from response for {service_name}: {e}")
            
        return metrics

    async def get_metrics(self, service_name: str) -> Dict[str, Any]:
        """Get detailed metrics for an HTTP service."""
        # This would typically query a metrics endpoint
        # For now, return basic metrics
        return {
            "checker_type": "http",
            "last_check": datetime.now().isoformat(),
            "timeout": self.config.http_timeout,
            "max_connections": self.config.max_connections
        }
    
    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()


class DockerHealthChecker(IHealthChecker):
    """Health checker for Docker containers."""
    
    def __init__(self):
        try:
            self.docker_client = docker.from_env()
        except DockerException as e:
            logger.error(f"Failed to initialize Docker client: {e}")
            self.docker_client = None
    
    async def check_health(self, service_name: str, config: Dict[str, Any]) -> HealthStatus:
        """Check health of a Docker container."""
        start_time = time.time()
        
        if not self.docker_client:
            return HealthStatus(
                service_name=service_name,
                status=ServiceStatusEnum.FAILED,
                last_check=datetime.now(),
                response_time=0,
                error_details="Docker client not available",
                metrics={"docker_unavailable": True}
            )
        
        try:
            # Get container by name or ID
            container_name = config.get("container_name", service_name)
            
            # Run in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            container = await loop.run_in_executor(
                None, 
                self.docker_client.containers.get, 
                container_name
            )
            
            response_time = time.time() - start_time
            
            # Check container status
            container_status = container.status.lower()
            
            if container_status == "running":
                # Check if container has health check
                health_status = container.attrs.get("State", {}).get("Health", {})
                if health_status:
                    health_check_status = health_status.get("Status", "").lower()
                    if health_check_status == "healthy":
                        status = ServiceStatusEnum.HEALTHY
                        error_details = None
                    elif health_check_status == "unhealthy":
                        status = ServiceStatusEnum.FAILED
                        error_details = "Container health check failed"
                    else:
                        status = ServiceStatusEnum.DEGRADED
                        error_details = f"Container health status: {health_check_status}"
                else:
                    # No health check defined, assume healthy if running
                    status = ServiceStatusEnum.HEALTHY
                    error_details = None
            elif container_status in ["exited", "dead"]:
                status = ServiceStatusEnum.FAILED
                error_details = f"Container status: {container_status}"
            else:
                status = ServiceStatusEnum.DEGRADED
                error_details = f"Container status: {container_status}"
            
            # Extract container metrics
            metrics = {
                "container_status": container_status,
                "container_id": container.id[:12],
                "image": container.image.tags[0] if container.image.tags else container.image.id,
                "response_time": response_time
            }
            
            # Add resource usage if available
            try:
                stats = container.stats(stream=False)
                if stats:
                    resource_metrics = self._calculate_container_metrics(stats)
                    metrics.update(resource_metrics)
            except Exception as e:
                logger.debug(f"Could not get container stats for {service_name}: {e}")
            
            return HealthStatus(
                service_name=service_name,
                status=status,
                last_check=datetime.now(),
                response_time=response_time,
                error_details=error_details,
                metrics=metrics
            )
            
        except docker.errors.NotFound:
            return HealthStatus(
                service_name=service_name,
                status=ServiceStatusEnum.FAILED,
                last_check=datetime.now(),
                response_time=time.time() - start_time,
                error_details="Container not found",
                metrics={"container_not_found": True}
            )
            
        except Exception as e:
            return HealthStatus(
                service_name=service_name,
                status=ServiceStatusEnum.FAILED,
                last_check=datetime.now(),
                response_time=time.time() - start_time,
                error_details=f"Docker check error: {str(e)}",
                metrics={"error": str(e)}
            )
    
    def _calculate_container_metrics(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate container resource metrics from Docker stats."""
        metrics = {}
        
        # Calculate CPU percentage
        cpu_stats = stats.get("cpu_stats", {})
        precpu_stats = stats.get("precpu_stats", {})
        
        if cpu_stats and precpu_stats:
            cpu_delta = cpu_stats.get("cpu_usage", {}).get("total_usage", 0) - \
                       precpu_stats.get("cpu_usage", {}).get("total_usage", 0)
            system_delta = cpu_stats.get("system_cpu_usage", 0) - \
                          precpu_stats.get("system_cpu_usage", 0)
            
            if system_delta > 0:
                cpu_percent = (cpu_delta / system_delta) * 100.0
                metrics["cpu_percent"] = round(cpu_percent, 2)
        
        # Memory usage
        memory_stats = stats.get("memory_stats", {})
        if memory_stats:
            memory_usage = memory_stats.get("usage", 0)
            memory_limit = memory_stats.get("limit", 0)
            metrics["memory_usage"] = memory_usage
            metrics["memory_limit"] = memory_limit
            if memory_limit > 0:
                metrics["memory_percent"] = round((memory_usage / memory_limit) * 100, 2)
        
        # Network I/O
        networks = stats.get("networks", {})
        if networks:
            total_rx = sum(net.get("rx_bytes", 0) for net in networks.values())
            total_tx = sum(net.get("tx_bytes", 0) for net in networks.values())
            metrics["network_rx_bytes"] = total_rx
            metrics["network_tx_bytes"] = total_tx
        
        return metrics

    async def get_metrics(self, service_name: str) -> Dict[str, Any]:
        """Get detailed metrics for a Docker container."""
        return {
            "checker_type": "docker",
            "docker_available": self.docker_client is not None,
            "last_check": datetime.now().isoformat()
        }


class CompositeHealthChecker(IHealthChecker):
    """Health checker that combines multiple checking strategies."""
    
    def __init__(self, config: Optional[HealthCheckerConfig] = None):
        self.config = config or HealthCheckerConfig()
        self.http_checker = HTTPHealthChecker(self.config)
        self.docker_checker = DockerHealthChecker()
    
    async def check_health(self, service_name: str, config: Dict[str, Any]) -> HealthStatus:
        """Check health using multiple strategies and combine results."""
        
        # Determine which checkers to use based on config
        use_http = config.get("health_endpoint") is not None
        use_docker = config.get("check_container", True)  # Default to checking containers
        
        # For services with proper health endpoints, prefer HTTP over Docker
        if use_http and (config.get("health_endpoint") != "/health" or config.get("http_only")):
            use_docker = False  # Don't use Docker check if we have a specific health endpoint or http_only flag
        
        results = []
        
        # Perform HTTP health check if configured
        if use_http:
            try:
                http_result = await self.http_checker.check_health(service_name, config)
                results.append(("http", http_result))
            except Exception as e:
                logger.error(f"HTTP health check failed for {service_name}: {e}")
        
        # Perform Docker health check if configured
        if use_docker:
            try:
                docker_config = config.copy()
                if "container_name" not in docker_config:
                    docker_config["container_name"] = service_name
                
                docker_result = await self.docker_checker.check_health(service_name, docker_config)
                results.append(("docker", docker_result))
            except Exception as e:
                logger.error(f"Docker health check failed for {service_name}: {e}")
        
        # If no checks were performed, try a basic HTTP check as fallback
        if not results:
            try:
                basic_result = await self.http_checker.check_health(service_name, config)
                results.append(("basic_http", basic_result))
            except Exception as e:
                logger.debug(f"Basic HTTP check failed for {service_name}: {e}")
                return HealthStatus(
                    service_name=service_name,
                    status=ServiceStatusEnum.UNKNOWN,
                    last_check=datetime.now(),
                    response_time=0,
                    error_details="No health checks configured and basic check failed",
                    metrics={"no_checks": True, "basic_check_error": str(e)}
                )
        
        # Combine results - use the most pessimistic status
        combined_status = ServiceStatusEnum.HEALTHY
        combined_errors = []
        combined_metrics = {}
        max_response_time = 0
        
        for check_type, result in results:
            # Update status to most pessimistic
            if result.status == ServiceStatusEnum.FAILED:
                combined_status = ServiceStatusEnum.FAILED
            elif result.status == ServiceStatusEnum.DEGRADED and combined_status == ServiceStatusEnum.HEALTHY:
                combined_status = ServiceStatusEnum.DEGRADED
            elif result.status == ServiceStatusEnum.RECOVERING and combined_status in [ServiceStatusEnum.HEALTHY, ServiceStatusEnum.DEGRADED]:
                combined_status = ServiceStatusEnum.RECOVERING
            
            # Collect errors
            if result.error_details:
                combined_errors.append(f"{check_type}: {result.error_details}")
            
            # Combine metrics
            if result.metrics:
                for key, value in result.metrics.items():
                    combined_metrics[f"{check_type}_{key}"] = value
            
            # Track max response time
            max_response_time = max(max_response_time, result.response_time)
        
        return HealthStatus(
            service_name=service_name,
            status=combined_status,
            last_check=datetime.now(),
            response_time=max_response_time,
            error_details="; ".join(combined_errors) if combined_errors else None,
            metrics=combined_metrics
        )
    
    async def get_metrics(self, service_name: str) -> Dict[str, Any]:
        """Get combined metrics from all checkers."""
        http_metrics = await self.http_checker.get_metrics(service_name)
        docker_metrics = await self.docker_checker.get_metrics(service_name)
        
        return {
            "checker_type": "composite",
            "http": http_metrics,
            "docker": docker_metrics,
            "last_check": datetime.now().isoformat()
        }
    
    async def close(self):
        """Close all underlying checkers."""
        await self.http_checker.close()
        # Docker checker doesn't need explicit closing