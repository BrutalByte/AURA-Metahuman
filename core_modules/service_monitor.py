"""
AURA Service Monitor
Health monitoring, circuit breaker, and graceful degradation
"""

import asyncio
import aiohttp
import time
import logging
from typing import Dict, List, Optional, Callable, Any
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import json

class ServiceStatus(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"

class CircuitState(Enum):
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Circuit breaker tripped
    HALF_OPEN = "half_open"  # Testing if service recovered

@dataclass
class ServiceHealth:
    name: str
    status: ServiceStatus
    last_check: datetime
    response_time: Optional[float] = None
    error_count: int = 0
    success_count: int = 0
    last_error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class CircuitBreakerConfig:
    failure_threshold: int = 5
    recovery_timeout: int = 60  # seconds
    success_threshold: int = 3  # for half-open state
    timeout: int = 10  # request timeout

class CircuitBreaker:
    """Circuit breaker implementation for service calls with exponential backoff"""
    
    def __init__(self, name: str, config: CircuitBreakerConfig):
        self.name = name
        self.config = config
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.consecutive_failures = 0
        self.logger = logging.getLogger(f"circuit_breaker.{name}")
    
    async def call(self, func: Callable, *args, **kwargs):
        """Execute function through circuit breaker with exponential backoff"""
        
        if self.state == CircuitState.OPEN:
            if self._should_attempt_reset():
                self.state = CircuitState.HALF_OPEN
                self.logger.info(f"Circuit breaker {self.name} moving to HALF_OPEN")
            else:
                # Calculate exponential backoff delay
                backoff_delay = self._calculate_backoff_delay()
                raise CircuitBreakerOpenError(
                    f"Circuit breaker {self.name} is OPEN. "
                    f"Next retry in {backoff_delay:.1f} seconds"
                )
        
        try:
            # Add timeout to the function call
            result = await asyncio.wait_for(
                func(*args, **kwargs), 
                timeout=self.config.timeout
            )
            self._on_success()
            return result
            
        except asyncio.TimeoutError:
            self.logger.warning(f"Circuit breaker {self.name} call timed out")
            self._on_failure()
            raise
        except Exception as e:
            self.logger.warning(f"Circuit breaker {self.name} call failed: {str(e)}")
            self._on_failure()
            raise
    
    def _calculate_backoff_delay(self) -> float:
        """Calculate exponential backoff delay based on consecutive failures"""
        base_delay = self.config.recovery_timeout
        max_delay = base_delay * 8  # Maximum 8x the base delay
        
        # Exponential backoff: base_delay * (2 ^ consecutive_failures)
        delay = base_delay * (2 ** min(self.consecutive_failures, 3))
        return min(delay, max_delay)
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset with exponential backoff"""
        if self.last_failure_time is None:
            return True
        
        time_since_failure = datetime.now() - self.last_failure_time
        required_delay = self._calculate_backoff_delay()
        
        return time_since_failure.total_seconds() >= required_delay
    
    def _on_success(self):
        """Handle successful call"""
        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.config.success_threshold:
                self.state = CircuitState.CLOSED
                self.failure_count = 0
                self.success_count = 0
                self.consecutive_failures = 0  # Reset consecutive failures
                self.logger.info(f"Circuit breaker {self.name} CLOSED (recovered)")
        else:
            self.failure_count = max(0, self.failure_count - 1)  # Gradually reduce failure count
            self.consecutive_failures = 0  # Reset on success
    
    def _on_failure(self):
        """Handle failed call with exponential backoff tracking"""
        self.failure_count += 1
        self.consecutive_failures += 1
        self.last_failure_time = datetime.now()
        
        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.OPEN
            self.success_count = 0
            self.logger.warning(f"Circuit breaker {self.name} OPEN (half-open failed)")
        elif self.failure_count >= self.config.failure_threshold:
            self.state = CircuitState.OPEN
            backoff_delay = self._calculate_backoff_delay()
            self.logger.warning(
                f"Circuit breaker {self.name} OPEN (threshold reached). "
                f"Next retry in {backoff_delay:.1f} seconds"
            )
    
    def get_status(self) -> Dict[str, Any]:
        """Get circuit breaker status information"""
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "consecutive_failures": self.consecutive_failures,
            "success_count": self.success_count,
            "last_failure_time": self.last_failure_time.isoformat() if self.last_failure_time else None,
            "next_retry_delay": self._calculate_backoff_delay() if self.state == CircuitState.OPEN else 0
        }

class CircuitBreakerOpenError(Exception):
    """Exception raised when circuit breaker is open"""
    pass

class ServiceMonitor:
    """Comprehensive service health monitoring with auto-recovery"""
    
    def __init__(self):
        self.services: Dict[str, Dict[str, Any]] = {}
        self.health_status: Dict[str, ServiceHealth] = {}
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.monitoring_active = False
        self.monitor_task: Optional[asyncio.Task] = None
        self.health_callbacks: List[Callable] = []
        
        # Auto-recovery state
        self.auto_recovery_enabled = True
        self.recovery_attempts: Dict[str, int] = {}
        self.last_recovery_time: Dict[str, datetime] = {}
        self.max_recovery_attempts = 3
        self.recovery_cooldown_minutes = 5
        
        self.logger = logging.getLogger("service_monitor")
        
        # Default service configurations
        self.default_services = {
            "web_server": {
                "url": "http://localhost:8090",
                "health_endpoint": "/health",
                "timeout": 5,
                "critical": True
            },
            "llm_service": {
                "url": "http://localhost:8080",
                "health_endpoint": "/health",
                "timeout": 10,
                "critical": True
            },
            "speech_service": {
                "url": "http://localhost:50052",
                "health_endpoint": "/health",
                "timeout": 5,
                "critical": False
            },
            "memory_service": {
                "url": "http://localhost:8001",
                "health_endpoint": "/health",
                "timeout": 5,
                "critical": False
            },
            "knowledge_service": {
                "url": "http://localhost:8092",
                "health_endpoint": "/health",
                "timeout": 5,
                "critical": False
            },
            "search_service": {
                "url": "http://localhost:8091",
                "health_endpoint": "/health",
                "timeout": 5,
                "critical": False
            },
            "avatar_service": {
                "url": "http://localhost:8095",
                "health_endpoint": "/health",
                "timeout": 5,
                "critical": False
            }
        }
        
        # Initialize with default services
        for name, config in self.default_services.items():
            self.add_service(name, **config)
    
    def add_service(
        self,
        name: str,
        url: str,
        health_endpoint: str = "/health",
        timeout: int = 5,
        critical: bool = False,
        circuit_breaker_config: Optional[CircuitBreakerConfig] = None
    ):
        """Add a service to monitor"""
        
        self.services[name] = {
            "url": url,
            "health_endpoint": health_endpoint,
            "timeout": timeout,
            "critical": critical
        }
        
        # Initialize health status
        self.health_status[name] = ServiceHealth(
            name=name,
            status=ServiceStatus.UNKNOWN,
            last_check=datetime.now()
        )
        
        # Create circuit breaker
        cb_config = circuit_breaker_config or CircuitBreakerConfig()
        self.circuit_breakers[name] = CircuitBreaker(name, cb_config)
        
        self.logger.info(f"Added service {name} for monitoring")
    
    def remove_service(self, name: str):
        """Remove a service from monitoring"""
        self.services.pop(name, None)
        self.health_status.pop(name, None)
        self.circuit_breakers.pop(name, None)
        self.logger.info(f"Removed service {name} from monitoring")
    
    async def check_service_health(self, name: str) -> ServiceHealth:
        """Check health of a specific service"""
        
        if name not in self.services:
            raise ValueError(f"Service {name} not found")
        
        service_config = self.services[name]
        health_url = f"{service_config['url']}{service_config['health_endpoint']}"
        
        start_time = time.time()
        
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=service_config['timeout'])
            ) as session:
                async with session.get(health_url) as response:
                    response_time = time.time() - start_time
                    
                    if response.status == 200:
                        try:
                            health_data = await response.json()
                        except:
                            health_data = {}
                        
                        # Update health status
                        health = ServiceHealth(
                            name=name,
                            status=ServiceStatus.HEALTHY,
                            last_check=datetime.now(),
                            response_time=response_time,
                            success_count=self.health_status[name].success_count + 1,
                            error_count=self.health_status[name].error_count,
                            metadata=health_data
                        )
                    else:
                        health = ServiceHealth(
                            name=name,
                            status=ServiceStatus.UNHEALTHY,
                            last_check=datetime.now(),
                            response_time=response_time,
                            error_count=self.health_status[name].error_count + 1,
                            success_count=self.health_status[name].success_count,
                            last_error=f"HTTP {response.status}"
                        )
        
        except asyncio.TimeoutError:
            health = ServiceHealth(
                name=name,
                status=ServiceStatus.UNHEALTHY,
                last_check=datetime.now(),
                error_count=self.health_status[name].error_count + 1,
                success_count=self.health_status[name].success_count,
                last_error="Timeout"
            )
        
        except Exception as e:
            health = ServiceHealth(
                name=name,
                status=ServiceStatus.UNHEALTHY,
                last_check=datetime.now(),
                error_count=self.health_status[name].error_count + 1,
                success_count=self.health_status[name].success_count,
                last_error=str(e)
            )
        
        # Update stored health status
        self.health_status[name] = health
        
        # Attempt auto-recovery if service is unhealthy
        if health.status == ServiceStatus.UNHEALTHY and self.auto_recovery_enabled:
            asyncio.create_task(self._attempt_service_recovery(name, health))
        
        # Notify callbacks
        self._notify_health_callbacks(name, health)
        
        return health
    
    async def check_all_services(self) -> Dict[str, ServiceHealth]:
        """Check health of all monitored services"""
        
        tasks = []
        for service_name in self.services:
            tasks.append(self.check_service_health(service_name))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        health_results = {}
        for i, result in enumerate(results):
            service_name = list(self.services.keys())[i]
            if isinstance(result, Exception):
                # Handle exception
                health_results[service_name] = ServiceHealth(
                    name=service_name,
                    status=ServiceStatus.UNKNOWN,
                    last_check=datetime.now(),
                    last_error=str(result)
                )
            else:
                health_results[service_name] = result
        
        return health_results
    
    async def start_monitoring(self, interval: int = 30):
        """Start continuous health monitoring"""
        
        if self.monitoring_active:
            self.logger.warning("Monitoring already active")
            return
        
        self.monitoring_active = True
        self.monitor_task = asyncio.create_task(self._monitor_loop(interval))
        self.logger.info(f"Started health monitoring (interval: {interval}s)")
    
    async def stop_monitoring(self):
        """Stop continuous health monitoring"""
        
        self.monitoring_active = False
        
        if self.monitor_task:
            self.monitor_task.cancel()
            try:
                await self.monitor_task
            except asyncio.CancelledError:
                pass
        
        self.logger.info("Stopped health monitoring")
    
    async def _monitor_loop(self, interval: int):
        """Main monitoring loop"""
        
        while self.monitoring_active:
            try:
                await self.check_all_services()
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in monitoring loop: {e}")
                await asyncio.sleep(interval)
    
    def get_service_status(self, name: str) -> Optional[ServiceHealth]:
        """Get current status of a service"""
        return self.health_status.get(name)
    
    def get_all_status(self) -> Dict[str, ServiceHealth]:
        """Get status of all services"""
        return self.health_status.copy()
    
    def get_healthy_services(self) -> List[str]:
        """Get list of healthy services"""
        return [
            name for name, health in self.health_status.items()
            if health.status == ServiceStatus.HEALTHY
        ]
    
    def get_unhealthy_services(self) -> List[str]:
        """Get list of unhealthy services"""
        return [
            name for name, health in self.health_status.items()
            if health.status == ServiceStatus.UNHEALTHY
        ]
    
    def get_critical_services_status(self) -> Dict[str, bool]:
        """Get status of critical services"""
        critical_status = {}
        
        for name, config in self.services.items():
            if config.get('critical', False):
                health = self.health_status.get(name)
                critical_status[name] = (
                    health is not None and 
                    health.status == ServiceStatus.HEALTHY
                )
        
        return critical_status
    
    def is_system_healthy(self) -> bool:
        """Check if system is healthy (all critical services up)"""
        critical_status = self.get_critical_services_status()
        return all(critical_status.values())
    
    def add_health_callback(self, callback: Callable[[str, ServiceHealth], None]):
        """Add callback for health status changes"""
        self.health_callbacks.append(callback)
    
    def _notify_health_callbacks(self, service_name: str, health: ServiceHealth):
        """Notify health callbacks"""
        for callback in self.health_callbacks:
            try:
                callback(service_name, health)
            except Exception as e:
                self.logger.error(f"Health callback error: {e}")
    
    async def call_service_with_circuit_breaker(
        self,
        service_name: str,
        func: Callable,
        *args,
        **kwargs
    ):
        """Call a service function through circuit breaker"""
        
        if service_name not in self.circuit_breakers:
            raise ValueError(f"No circuit breaker for service {service_name}")
        
        circuit_breaker = self.circuit_breakers[service_name]
        return await circuit_breaker.call(func, *args, **kwargs)
    
    def get_circuit_breaker_status(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all circuit breakers"""
        status = {}
        
        for name, cb in self.circuit_breakers.items():
            status[name] = {
                "state": cb.state.value,
                "failure_count": cb.failure_count,
                "success_count": cb.success_count,
                "last_failure_time": cb.last_failure_time.isoformat() if cb.last_failure_time else None
            }
        
        return status
    
    async def _attempt_service_recovery(self, service_name: str, health: ServiceHealth):
        """Attempt automatic service recovery with exponential backoff"""
        if not self.auto_recovery_enabled:
            return
        
        # Check if we should attempt recovery
        if not self._should_attempt_recovery(service_name):
            return
        
        current_attempts = self.recovery_attempts.get(service_name, 0)
        
        self.logger.info(f"Attempting recovery for {service_name} (attempt {current_attempts + 1})")
        
        try:
            # Calculate exponential backoff delay
            backoff_delay = self._calculate_recovery_backoff(current_attempts)
            
            if backoff_delay > 0:
                self.logger.info(f"Waiting {backoff_delay:.1f}s before recovery attempt")
                await asyncio.sleep(backoff_delay)
            
            # Attempt recovery based on service type
            recovery_success = await self._execute_service_recovery(service_name, health)
            
            if recovery_success:
                self.logger.info(f"Recovery successful for {service_name}")
                self.recovery_attempts[service_name] = 0  # Reset on success
                
                # Notify callbacks
                self._notify_health_callbacks(service_name, ServiceHealth(
                    name=service_name,
                    status=ServiceStatus.HEALTHY,
                    last_check=datetime.now(),
                    metadata={"recovery": "successful"}
                ))
            else:
                self.recovery_attempts[service_name] = current_attempts + 1
                self.last_recovery_time[service_name] = datetime.now()
                self.logger.warning(f"Recovery failed for {service_name}")
                
        except Exception as e:
            self.recovery_attempts[service_name] = current_attempts + 1
            self.last_recovery_time[service_name] = datetime.now()
            self.logger.error(f"Recovery attempt failed for {service_name}: {e}")
    
    def _should_attempt_recovery(self, service_name: str) -> bool:
        """Check if recovery should be attempted for a service"""
        current_attempts = self.recovery_attempts.get(service_name, 0)
        
        # Check max attempts
        if current_attempts >= self.max_recovery_attempts:
            return False
        
        # Check cooldown period
        last_recovery = self.last_recovery_time.get(service_name)
        if last_recovery:
            time_since_last = datetime.now() - last_recovery
            cooldown_seconds = self.recovery_cooldown_minutes * 60
            
            if time_since_last.total_seconds() < cooldown_seconds:
                return False
        
        return True
    
    def _calculate_recovery_backoff(self, attempt_number: int) -> float:
        """Calculate exponential backoff delay for recovery attempts"""
        base_delay = 30  # 30 seconds base delay
        max_delay = 300  # 5 minutes maximum delay
        
        # Exponential backoff: base_delay * (2 ^ attempt_number)
        delay = base_delay * (2 ** attempt_number)
        return min(delay, max_delay)
    
    async def _execute_service_recovery(self, service_name: str, health: ServiceHealth) -> bool:
        """Execute service recovery based on service configuration"""
        service_config = self.services.get(service_name)
        if not service_config:
            return False
        
        try:
            # Try different recovery strategies
            recovery_strategies = [
                self._restart_docker_service,
                self._restart_systemd_service,
                self._restart_process_service
            ]
            
            for strategy in recovery_strategies:
                try:
                    if await strategy(service_name, service_config):
                        # Wait a bit for service to start
                        await asyncio.sleep(10)
                        
                        # Verify recovery
                        recovery_health = await self.check_service_health(service_name)
                        if recovery_health.status == ServiceStatus.HEALTHY:
                            return True
                        
                except Exception as e:
                    self.logger.debug(f"Recovery strategy failed for {service_name}: {e}")
                    continue
            
            return False
            
        except Exception as e:
            self.logger.error(f"Service recovery execution failed for {service_name}: {e}")
            return False
    
    async def _restart_docker_service(self, service_name: str, service_config: Dict[str, Any]) -> bool:
        """Attempt to restart service using Docker"""
        try:
            import subprocess
            
            # Try docker-compose restart
            result = subprocess.run([
                "docker-compose", "restart", service_name
            ], capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0:
                self.logger.info(f"Docker service {service_name} restarted successfully")
                return True
            else:
                self.logger.debug(f"Docker restart failed for {service_name}: {result.stderr}")
                return False
                
        except Exception as e:
            self.logger.debug(f"Docker restart failed for {service_name}: {e}")
            return False
    
    async def _restart_systemd_service(self, service_name: str, service_config: Dict[str, Any]) -> bool:
        """Attempt to restart service using systemd"""
        try:
            import subprocess
            
            # Try systemctl restart
            result = subprocess.run([
                "systemctl", "restart", f"aura-{service_name}"
            ], capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0:
                self.logger.info(f"Systemd service {service_name} restarted successfully")
                return True
            else:
                self.logger.debug(f"Systemd restart failed for {service_name}: {result.stderr}")
                return False
                
        except Exception as e:
            self.logger.debug(f"Systemd restart failed for {service_name}: {e}")
            return False
    
    async def _restart_process_service(self, service_name: str, service_config: Dict[str, Any]) -> bool:
        """Attempt to restart service by killing and restarting process"""
        try:
            import subprocess
            import psutil
            
            # Find and kill existing processes
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    if service_name in ' '.join(proc.info['cmdline'] or []):
                        proc.terminate()
                        proc.wait(timeout=10)
                        self.logger.debug(f"Terminated process for {service_name}")
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.TimeoutExpired):
                    continue
            
            # This is a placeholder - in a real implementation, you would
            # need service-specific restart commands
            self.logger.debug(f"Process restart attempted for {service_name}")
            return False
            
        except Exception as e:
            self.logger.debug(f"Process restart failed for {service_name}: {e}")
            return False
    
    def enable_auto_recovery(self):
        """Enable automatic service recovery"""
        self.auto_recovery_enabled = True
        self.logger.info("Auto-recovery enabled")
    
    def disable_auto_recovery(self):
        """Disable automatic service recovery"""
        self.auto_recovery_enabled = False
        self.logger.info("Auto-recovery disabled")
    
    def reset_recovery_attempts(self, service_name: str):
        """Reset recovery attempts for a service"""
        self.recovery_attempts[service_name] = 0
        self.last_recovery_time.pop(service_name, None)
        self.logger.info(f"Recovery attempts reset for {service_name}")
    
    def get_recovery_status(self) -> Dict[str, Any]:
        """Get recovery status for all services"""
        return {
            "auto_recovery_enabled": self.auto_recovery_enabled,
            "max_recovery_attempts": self.max_recovery_attempts,
            "recovery_cooldown_minutes": self.recovery_cooldown_minutes,
            "services": {
                name: {
                    "recovery_attempts": self.recovery_attempts.get(name, 0),
                    "last_recovery_time": self.last_recovery_time.get(name).isoformat() 
                                        if self.last_recovery_time.get(name) else None,
                    "can_attempt_recovery": self._should_attempt_recovery(name)
                }
                for name in self.services.keys()
            }
        }
    
    def export_health_report(self) -> Dict[str, Any]:
        """Export comprehensive health report"""
        
        return {
            "timestamp": datetime.now().isoformat(),
            "system_healthy": self.is_system_healthy(),
            "auto_recovery": self.get_recovery_status(),
            "services": {
                name: {
                    "status": health.status.value,
                    "last_check": health.last_check.isoformat(),
                    "response_time": health.response_time,
                    "error_count": health.error_count,
                    "success_count": health.success_count,
                    "last_error": health.last_error,
                    "metadata": health.metadata,
                    "critical": self.services[name].get('critical', False)
                }
                for name, health in self.health_status.items()
            },
            "circuit_breakers": self.get_circuit_breaker_status()
        }

# Global service monitor instance
_global_service_monitor: Optional[ServiceMonitor] = None

def get_service_monitor() -> ServiceMonitor:
    """Get global service monitor instance"""
    global _global_service_monitor
    if _global_service_monitor is None:
        _global_service_monitor = ServiceMonitor()
    return _global_service_monitor

# Convenience functions
async def check_service_health(service_name: str) -> ServiceHealth:
    """Check health of a specific service"""
    return await get_service_monitor().check_service_health(service_name)

async def check_all_services() -> Dict[str, ServiceHealth]:
    """Check health of all services"""
    return await get_service_monitor().check_all_services()

def is_system_healthy() -> bool:
    """Check if system is healthy"""
    return get_service_monitor().is_system_healthy()

async def call_with_circuit_breaker(service_name: str, func: Callable, *args, **kwargs):
    """Call service function with circuit breaker protection"""
    return await get_service_monitor().call_service_with_circuit_breaker(
        service_name, func, *args, **kwargs
    )