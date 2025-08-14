#!/usr/bin/env python3
"""
Service Integration Manager for AURA System
Manages service discovery, health monitoring, and inter-service communication
"""

import asyncio
import logging
import time
from typing import Dict, List, Any, Optional, Callable, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import threading
import aiohttp
import json
from urllib.parse import urljoin

logger = logging.getLogger(__name__)

class ServiceStatus(Enum):
    """Service health status."""
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"
    STARTING = "starting"
    STOPPING = "stopping"
    STOPPED = "stopped"

@dataclass
class ServiceInfo:
    """Service registration information."""
    name: str
    host: str
    port: int
    protocol: str = "http"
    health_check_path: str = "/health"
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: Set[str] = field(default_factory=set)
    version: str = "1.0.0"
    
    @property
    def base_url(self) -> str:
        return f"{self.protocol}://{self.host}:{self.port}"
    
    @property
    def health_url(self) -> str:
        return urljoin(self.base_url, self.health_check_path)

@dataclass
class ServiceHealth:
    """Service health status information."""
    service_name: str
    status: ServiceStatus
    last_check: datetime
    response_time: Optional[float] = None
    error_message: Optional[str] = None
    consecutive_failures: int = 0
    uptime_percentage: float = 100.0
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ServiceDependency:
    """Service dependency definition."""
    service_name: str
    dependent_service: str
    dependency_type: str = "required"  # required, optional, circular
    timeout: float = 30.0
    retry_count: int = 3

class ServiceIntegrationManager:
    """Manages service integration, discovery, and health monitoring."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.services: Dict[str, ServiceInfo] = {}
        self.service_health: Dict[str, ServiceHealth] = {}
        self.dependencies: List[ServiceDependency] = []
        self.running = False
        
        # Configuration
        self.health_check_interval = config.get('health_check_interval', 30)  # seconds
        self.health_check_timeout = config.get('health_check_timeout', 5.0)
        self.failure_threshold = config.get('failure_threshold', 3)
        self.recovery_threshold = config.get('recovery_threshold', 2)
        
        # Service discovery
        self.discovery_enabled = config.get('discovery_enabled', True)
        self.discovery_backends: List[str] = config.get('discovery_backends', ['static'])
        
        # Threading and HTTP
        self.lock = threading.RLock()
        self.http_session: Optional[aiohttp.ClientSession] = None
        
        # Background tasks
        self.health_check_task = None
        self.discovery_task = None
        
        # Event handlers
        self.event_handlers: Dict[str, List[Callable]] = {
            'service_registered': [],
            'service_deregistered': [],
            'service_healthy': [],
            'service_unhealthy': [],
            'service_recovered': []
        }
        
        # Statistics
        self.stats = {
            'total_health_checks': 0,
            'failed_health_checks': 0,
            'service_registrations': 0,
            'service_deregistrations': 0
        }
        
        logger.info("Service integration manager initialized")
    
    async def start(self):
        """Start the service integration manager."""
        if self.running:
            logger.warning("Service integration manager is already running")
            return
        
        self.running = True
        logger.info("Starting service integration manager")
        
        # Initialize HTTP session
        self.http_session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=self.health_check_timeout)
        )
        
        # Start background tasks
        self.health_check_task = asyncio.create_task(self._health_check_loop())
        
        if self.discovery_enabled:
            self.discovery_task = asyncio.create_task(self._discovery_loop())
        
        logger.info("Service integration manager started")
    
    async def stop(self):
        """Stop the service integration manager."""
        if not self.running:
            return
        
        self.running = False
        logger.info("Stopping service integration manager")
        
        # Cancel background tasks
        if self.health_check_task:
            self.health_check_task.cancel()
        if self.discovery_task:
            self.discovery_task.cancel()
        
        # Wait for tasks to complete
        tasks = [t for t in [self.health_check_task, self.discovery_task] if t]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        
        # Close HTTP session
        if self.http_session:
            await self.http_session.close()
        
        logger.info("Service integration manager stopped")
    
    async def register_service(self, service_info: ServiceInfo) -> bool:
        """Register a service."""
        try:
            with self.lock:
                self.services[service_info.name] = service_info
                
                # Initialize health status
                self.service_health[service_info.name] = ServiceHealth(
                    service_name=service_info.name,
                    status=ServiceStatus.UNKNOWN,
                    last_check=datetime.now()
                )
            
            # Perform initial health check
            await self._check_service_health(service_info.name)
            
            # Update statistics
            self.stats['service_registrations'] += 1
            
            # Trigger event
            await self._trigger_event('service_registered', {
                'service_name': service_info.name,
                'service_info': service_info
            })
            
            logger.info(f"Registered service: {service_info.name} at {service_info.base_url}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to register service {service_info.name}: {e}")
            return False
    
    async def deregister_service(self, service_name: str) -> bool:
        """Deregister a service."""
        try:
            with self.lock:
                if service_name not in self.services:
                    return False
                
                service_info = self.services[service_name]
                del self.services[service_name]
                
                if service_name in self.service_health:
                    del self.service_health[service_name]
            
            # Update statistics
            self.stats['service_deregistrations'] += 1
            
            # Trigger event
            await self._trigger_event('service_deregistered', {
                'service_name': service_name,
                'service_info': service_info
            })
            
            logger.info(f"Deregistered service: {service_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to deregister service {service_name}: {e}")
            return False
    
    async def get_service(self, service_name: str) -> Optional[ServiceInfo]:
        """Get service information."""
        with self.lock:
            return self.services.get(service_name)
    
    async def get_healthy_services(self) -> List[ServiceInfo]:
        """Get list of healthy services."""
        healthy_services = []
        
        with self.lock:
            for service_name, service_info in self.services.items():
                health = self.service_health.get(service_name)
                if health and health.status == ServiceStatus.HEALTHY:
                    healthy_services.append(service_info)
        
        return healthy_services
    
    async def get_service_health(self, service_name: str) -> Optional[ServiceHealth]:
        """Get service health status."""
        with self.lock:
            return self.service_health.get(service_name)
    
    async def add_dependency(self, service_name: str, dependent_service: str,
                           dependency_type: str = "required", timeout: float = 30.0,
                           retry_count: int = 3):
        """Add service dependency."""
        dependency = ServiceDependency(
            service_name=service_name,
            dependent_service=dependent_service,
            dependency_type=dependency_type,
            timeout=timeout,
            retry_count=retry_count
        )
        
        self.dependencies.append(dependency)
        logger.info(f"Added dependency: {dependent_service} -> {service_name} ({dependency_type})")
    
    async def check_dependencies(self, service_name: str) -> Dict[str, bool]:
        """Check if all dependencies for a service are healthy."""
        dependency_status = {}
        
        for dependency in self.dependencies:
            if dependency.dependent_service == service_name:
                health = await self.get_service_health(dependency.service_name)
                is_healthy = health and health.status == ServiceStatus.HEALTHY
                dependency_status[dependency.service_name] = is_healthy
        
        return dependency_status
    
    async def wait_for_dependencies(self, service_name: str, timeout: float = 300.0) -> bool:
        """Wait for all required dependencies to become healthy."""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            dependency_status = await self.check_dependencies(service_name)
            
            # Check required dependencies
            required_deps = [
                dep for dep in self.dependencies
                if dep.dependent_service == service_name and dep.dependency_type == "required"
            ]
            
            if not required_deps:
                return True  # No required dependencies
            
            all_healthy = all(
                dependency_status.get(dep.service_name, False)
                for dep in required_deps
            )
            
            if all_healthy:
                logger.info(f"All dependencies ready for service: {service_name}")
                return True
            
            # Wait before checking again
            await asyncio.sleep(5)
        
        logger.warning(f"Timeout waiting for dependencies of service: {service_name}")
        return False
    
    async def _health_check_loop(self):
        """Background health check loop."""
        while self.running:
            try:
                await self._perform_health_checks()
                await asyncio.sleep(self.health_check_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in health check loop: {e}")
                await asyncio.sleep(5)
    
    async def _perform_health_checks(self):
        """Perform health checks on all registered services."""
        service_names = list(self.services.keys())
        
        # Perform health checks concurrently
        health_check_tasks = [
            self._check_service_health(service_name)
            for service_name in service_names
        ]
        
        if health_check_tasks:
            await asyncio.gather(*health_check_tasks, return_exceptions=True)
    
    async def _check_service_health(self, service_name: str):
        """Check health of a specific service."""
        service_info = self.services.get(service_name)
        if not service_info:
            return
        
        health = self.service_health.get(service_name)
        if not health:
            return
        
        start_time = time.time()
        
        try:
            # Make health check request
            async with self.http_session.get(service_info.health_url) as response:
                response_time = time.time() - start_time
                
                if response.status == 200:
                    # Service is healthy
                    previous_status = health.status
                    
                    health.status = ServiceStatus.HEALTHY
                    health.last_check = datetime.now()
                    health.response_time = response_time
                    health.error_message = None
                    health.consecutive_failures = 0
                    
                    # Update uptime percentage
                    self._update_uptime_percentage(health, True)
                    
                    # Trigger recovery event if service was previously unhealthy
                    if previous_status == ServiceStatus.UNHEALTHY:
                        await self._trigger_event('service_recovered', {
                            'service_name': service_name,
                            'health': health
                        })
                        logger.info(f"Service recovered: {service_name}")
                    
                    # Trigger healthy event
                    await self._trigger_event('service_healthy', {
                        'service_name': service_name,
                        'health': health
                    })
                    
                else:
                    # Service returned non-200 status
                    await self._handle_health_check_failure(
                        service_name, health, f"HTTP {response.status}", response_time
                    )
                
        except asyncio.TimeoutError:
            await self._handle_health_check_failure(
                service_name, health, "Health check timeout", time.time() - start_time
            )
            
        except Exception as e:
            await self._handle_health_check_failure(
                service_name, health, str(e), time.time() - start_time
            )
        
        # Update statistics
        self.stats['total_health_checks'] += 1
        if health.status != ServiceStatus.HEALTHY:
            self.stats['failed_health_checks'] += 1
    
    async def _handle_health_check_failure(self, service_name: str, health: ServiceHealth,
                                         error_message: str, response_time: float):
        """Handle health check failure."""
        previous_status = health.status
        
        health.last_check = datetime.now()
        health.response_time = response_time
        health.error_message = error_message
        health.consecutive_failures += 1
        
        # Update uptime percentage
        self._update_uptime_percentage(health, False)
        
        # Mark as unhealthy if failure threshold is reached
        if health.consecutive_failures >= self.failure_threshold:
            health.status = ServiceStatus.UNHEALTHY
            
            # Trigger unhealthy event if status changed
            if previous_status != ServiceStatus.UNHEALTHY:
                await self._trigger_event('service_unhealthy', {
                    'service_name': service_name,
                    'health': health
                })
                logger.warning(f"Service marked unhealthy: {service_name} - {error_message}")
    
    def _update_uptime_percentage(self, health: ServiceHealth, is_healthy: bool):
        """Update service uptime percentage using exponential moving average."""
        # Simple exponential moving average with alpha = 0.1
        alpha = 0.1
        current_uptime = 100.0 if is_healthy else 0.0
        health.uptime_percentage = (1 - alpha) * health.uptime_percentage + alpha * current_uptime
    
    async def _discovery_loop(self):
        """Background service discovery loop."""
        while self.running:
            try:
                await self._perform_service_discovery()
                await asyncio.sleep(60)  # Discovery every minute
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in discovery loop: {e}")
                await asyncio.sleep(30)
    
    async def _perform_service_discovery(self):
        """Perform service discovery from configured backends."""
        # This is a placeholder for service discovery implementation
        # In a real implementation, this would integrate with service discovery
        # systems like Consul, etcd, Kubernetes, etc.
        logger.debug("Performing service discovery (placeholder)")
    
    async def get_service_statistics(self) -> Dict[str, Any]:
        """Get service integration statistics."""
        with self.lock:
            healthy_count = sum(
                1 for health in self.service_health.values()
                if health.status == ServiceStatus.HEALTHY
            )
            
            unhealthy_count = sum(
                1 for health in self.service_health.values()
                if health.status == ServiceStatus.UNHEALTHY
            )
            
            avg_uptime = (
                sum(health.uptime_percentage for health in self.service_health.values()) /
                len(self.service_health) if self.service_health else 0
            )
            
            return {
                'total_services': len(self.services),
                'healthy_services': healthy_count,
                'unhealthy_services': unhealthy_count,
                'unknown_services': len(self.services) - healthy_count - unhealthy_count,
                'average_uptime_percentage': avg_uptime,
                'total_dependencies': len(self.dependencies),
                'health_check_interval': self.health_check_interval,
                'statistics': self.stats.copy()
            }
    
    async def get_service_topology(self) -> Dict[str, Any]:
        """Get service dependency topology."""
        nodes = []
        edges = []
        
        # Add service nodes
        with self.lock:
            for service_name, service_info in self.services.items():
                health = self.service_health.get(service_name)
                nodes.append({
                    'id': service_name,
                    'name': service_name,
                    'status': health.status.value if health else 'unknown',
                    'host': service_info.host,
                    'port': service_info.port,
                    'version': service_info.version,
                    'tags': list(service_info.tags),
                    'uptime_percentage': health.uptime_percentage if health else 0
                })
        
        # Add dependency edges
        for dependency in self.dependencies:
            edges.append({
                'source': dependency.dependent_service,
                'target': dependency.service_name,
                'type': dependency.dependency_type,
                'timeout': dependency.timeout
            })
        
        return {
            'nodes': nodes,
            'edges': edges,
            'timestamp': datetime.now().isoformat()
        }
    
    def add_event_handler(self, event_type: str, handler: Callable):
        """Add event handler for service events."""
        if event_type in self.event_handlers:
            self.event_handlers[event_type].append(handler)
            logger.info(f"Added event handler for {event_type}")
    
    def remove_event_handler(self, event_type: str, handler: Callable):
        """Remove event handler."""
        if event_type in self.event_handlers and handler in self.event_handlers[event_type]:
            self.event_handlers[event_type].remove(handler)
            logger.info(f"Removed event handler for {event_type}")
    
    async def _trigger_event(self, event_type: str, event_data: Dict[str, Any]):
        """Trigger event handlers."""
        if event_type in self.event_handlers:
            for handler in self.event_handlers[event_type]:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(event_data)
                    else:
                        handler(event_data)
                except Exception as e:
                    logger.error(f"Error in event handler for {event_type}: {e}")
    
    async def stop_all_services(self):
        """Stop all registered services (for testing/shutdown)."""
        logger.info("Stopping all registered services")
        
        # Mark all services as stopping
        with self.lock:
            for service_name in self.services:
                if service_name in self.service_health:
                    self.service_health[service_name].status = ServiceStatus.STOPPING
        
        # In a real implementation, this would send shutdown signals to services
        # For now, just mark them as stopped
        await asyncio.sleep(1)
        
        with self.lock:
            for service_name in self.services:
                if service_name in self.service_health:
                    self.service_health[service_name].status = ServiceStatus.STOPPED
        
        logger.info("All services marked as stopped")
    
    async def list_services(self) -> List[Dict[str, Any]]:
        """List all registered services with their health status."""
        services = []
        
        with self.lock:
            for service_name, service_info in self.services.items():
                health = self.service_health.get(service_name)
                
                services.append({
                    'name': service_name,
                    'host': service_info.host,
                    'port': service_info.port,
                    'protocol': service_info.protocol,
                    'version': service_info.version,
                    'status': health.status.value if health else 'unknown',
                    'uptime_percentage': health.uptime_percentage if health else 0,
                    'last_check': health.last_check.isoformat() if health else None,
                    'consecutive_failures': health.consecutive_failures if health else 0,
                    'tags': list(service_info.tags),
                    'metadata': service_info.metadata
                })
        
        return services
    
    async def force_health_check(self, service_name: str) -> bool:
        """Force immediate health check for a specific service."""
        if service_name not in self.services:
            return False
        
        await self._check_service_health(service_name)
        return True