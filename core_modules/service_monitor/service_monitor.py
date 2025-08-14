"""Core service monitoring functionality."""

import asyncio
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
import docker
import psutil
import structlog

from .models import (
    ServiceState,
    ServiceStatus,
    ServiceMetrics,
    ServiceFailure,
    FailureType,
    RecoveryAction,
    ServiceMonitorConfig,
    MonitoringEvent
)

logger = structlog.get_logger(__name__)


class ServiceMonitor:
    """Monitors individual service health and performance."""
    
    def __init__(self, config: ServiceMonitorConfig):
        self.config = config
        self.service_name = config.service_name
        
        # Current status
        self.status = ServiceStatus(
            service_name=self.service_name,
            state=ServiceState.UNKNOWN
        )
        
        # Docker client for container monitoring
        self.docker_client: Optional[docker.DockerClient] = None
        self.container: Optional[docker.models.containers.Container] = None
        
        # Monitoring state
        self.is_monitoring = False
        self.monitoring_task: Optional[asyncio.Task] = None
        
        # Event callbacks
        self.event_callbacks: List[Callable[[MonitoringEvent], None]] = []
        
        # Performance tracking
        self.last_metrics_time = time.time()
        self.metrics_collection_errors = 0
    
    async def start_monitoring(self):
        """Start monitoring the service."""
        if self.is_monitoring:
            logger.warning("Service monitoring already started", service=self.service_name)
            return
        
        logger.info("Starting service monitoring", service=self.service_name)
        
        try:
            # Initialize Docker client if needed
            if self.config.container_name:
                await self._initialize_docker_client()
            
            # Start monitoring loop
            self.is_monitoring = True
            self.monitoring_task = asyncio.create_task(self._monitoring_loop())
            
            # Emit start event
            await self._emit_event("monitoring_started", "Service monitoring started")
            
            logger.info("Service monitoring started", service=self.service_name)
            
        except Exception as e:
            logger.error("Failed to start service monitoring", 
                        service=self.service_name, error=str(e), exc_info=True)
            self.is_monitoring = False
            raise
    
    async def stop_monitoring(self):
        """Stop monitoring the service."""
        if not self.is_monitoring:
            return
        
        logger.info("Stopping service monitoring", service=self.service_name)
        
        self.is_monitoring = False
        
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        
        # Close Docker client
        if self.docker_client:
            self.docker_client.close()
        
        # Emit stop event
        await self._emit_event("monitoring_stopped", "Service monitoring stopped")
        
        logger.info("Service monitoring stopped", service=self.service_name)
    
    async def _initialize_docker_client(self):
        """Initialize Docker client for container monitoring."""
        try:
            self.docker_client = docker.from_env()
            
            # Find the container
            if self.config.container_name:
                try:
                    self.container = self.docker_client.containers.get(self.config.container_name)
                    logger.debug("Found Docker container", 
                               service=self.service_name, 
                               container=self.config.container_name)
                except docker.errors.NotFound:
                    logger.warning("Docker container not found", 
                                 service=self.service_name, 
                                 container=self.config.container_name)
                    self.container = None
        
        except Exception as e:
            logger.error("Failed to initialize Docker client", 
                        service=self.service_name, error=str(e))
            self.docker_client = None
            self.container = None
    
    async def _monitoring_loop(self):
        """Main monitoring loop."""
        try:
            while self.is_monitoring:
                try:
                    # Collect current metrics
                    metrics = await self._collect_metrics()
                    
                    # Update service status
                    await self._update_service_status(metrics)
                    
                    # Check for failures
                    await self._check_for_failures()
                    
                    # Store metrics in history
                    self._store_metrics(metrics)
                    
                    # Sleep until next monitoring cycle
                    await asyncio.sleep(self.config.monitoring_interval_seconds)
                    
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error("Error in monitoring loop", 
                               service=self.service_name, error=str(e), exc_info=True)
                    await asyncio.sleep(min(self.config.monitoring_interval_seconds, 30))
                    
        except asyncio.CancelledError:
            logger.info("Monitoring loop cancelled", service=self.service_name)
        except Exception as e:
            logger.error("Monitoring loop failed", 
                        service=self.service_name, error=str(e), exc_info=True)
    
    async def _collect_metrics(self) -> ServiceMetrics:
        """Collect current service metrics."""
        metrics = ServiceMetrics()
        
        try:
            # Collect container metrics if available
            if self.container:
                await self._collect_container_metrics(metrics)
            
            # Collect process metrics if available
            elif self.config.process_name:
                await self._collect_process_metrics(metrics)
            
            # Collect service-specific metrics via HTTP
            if self.config.service_url:
                await self._collect_http_metrics(metrics)
            
            self.metrics_collection_errors = 0
            
        except Exception as e:
            self.metrics_collection_errors += 1
            logger.error("Failed to collect metrics", 
                        service=self.service_name, 
                        error=str(e),
                        consecutive_errors=self.metrics_collection_errors)
            
            # If we have too many consecutive errors, consider it a failure
            if self.metrics_collection_errors >= 3:
                await self._record_failure(
                    FailureType.UNKNOWN,
                    f"Failed to collect metrics: {str(e)}"
                )
        
        return metrics
    
    async def _collect_container_metrics(self, metrics: ServiceMetrics):
        """Collect metrics from Docker container."""
        if not self.container:
            return
        
        try:
            # Refresh container info
            self.container.reload()
            
            # Get container stats
            stats = self.container.stats(stream=False)
            
            # CPU usage
            cpu_delta = stats['cpu_stats']['cpu_usage']['total_usage'] - \
                       stats['precpu_stats']['cpu_usage']['total_usage']
            system_delta = stats['cpu_stats']['system_cpu_usage'] - \
                          stats['precpu_stats']['system_cpu_usage']
            
            if system_delta > 0:
                cpu_count = len(stats['cpu_stats']['cpu_usage']['percpu_usage'])
                metrics.cpu_usage_percent = (cpu_delta / system_delta) * cpu_count * 100.0
            
            # Memory usage
            memory_usage = stats['memory_stats']['usage']
            memory_limit = stats['memory_stats']['limit']
            
            metrics.memory_usage_mb = memory_usage / (1024 * 1024)
            metrics.memory_limit_mb = memory_limit / (1024 * 1024)
            
            # Network I/O
            if 'networks' in stats:
                rx_bytes = sum(net['rx_bytes'] for net in stats['networks'].values())
                tx_bytes = sum(net['tx_bytes'] for net in stats['networks'].values())
                
                metrics.network_rx_mb = rx_bytes / (1024 * 1024)
                metrics.network_tx_mb = tx_bytes / (1024 * 1024)
            
            logger.debug("Collected container metrics", 
                        service=self.service_name,
                        cpu=metrics.cpu_usage_percent,
                        memory_mb=metrics.memory_usage_mb)
            
        except Exception as e:
            logger.error("Failed to collect container metrics", 
                        service=self.service_name, error=str(e))
            raise
    
    async def _collect_process_metrics(self, metrics: ServiceMetrics):
        """Collect metrics from system process."""
        try:
            # Find process by name
            processes = []
            for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_info']):
                if self.config.process_name in proc.info['name']:
                    processes.append(proc)
            
            if not processes:
                raise Exception(f"Process '{self.config.process_name}' not found")
            
            # Aggregate metrics from all matching processes
            total_cpu = 0.0
            total_memory = 0
            
            for proc in processes:
                total_cpu += proc.cpu_percent()
                total_memory += proc.memory_info().rss
            
            metrics.cpu_usage_percent = total_cpu
            metrics.memory_usage_mb = total_memory / (1024 * 1024)
            
            logger.debug("Collected process metrics", 
                        service=self.service_name,
                        processes=len(processes),
                        cpu=metrics.cpu_usage_percent,
                        memory_mb=metrics.memory_usage_mb)
            
        except Exception as e:
            logger.error("Failed to collect process metrics", 
                        service=self.service_name, error=str(e))
            raise
    
    async def _collect_http_metrics(self, metrics: ServiceMetrics):
        """Collect metrics via HTTP endpoint."""
        try:
            import aiohttp
            
            timeout = aiohttp.ClientTimeout(total=5)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                # Try to get metrics from service
                metrics_url = f"{self.config.service_url.rstrip('/')}/metrics"
                
                start_time = time.time()
                async with session.get(metrics_url) as response:
                    response_time = (time.time() - start_time) * 1000
                    
                    if response.status == 200:
                        try:
                            data = await response.json()
                            
                            # Extract metrics from response
                            metrics.request_count = data.get('requests_total', 0)
                            metrics.error_count = data.get('requests_failed', 0)
                            metrics.response_time_avg_ms = data.get('avg_response_time', response_time)
                            metrics.active_connections = data.get('active_connections', 0)
                            
                        except Exception:
                            # If JSON parsing fails, just use response time
                            metrics.response_time_avg_ms = response_time
                    
                    else:
                        # Service returned error, record it
                        metrics.error_count += 1
            
            logger.debug("Collected HTTP metrics", 
                        service=self.service_name,
                        response_time=metrics.response_time_avg_ms,
                        requests=metrics.request_count)
            
        except Exception as e:
            logger.debug("Failed to collect HTTP metrics", 
                        service=self.service_name, error=str(e))
            # Don't raise here, HTTP metrics are optional
    
    async def _update_service_status(self, metrics: ServiceMetrics):
        """Update service status based on current metrics."""
        previous_state = self.status.state
        
        # Update metrics
        self.status.current_metrics = metrics
        self.status.last_updated = datetime.utcnow()
        
        # Determine current state
        if self.container:
            # For containerized services, check container status
            try:
                self.container.reload()
                container_status = self.container.status
                
                if container_status == 'running':
                    self.status.state = ServiceState.RUNNING
                elif container_status in ['created', 'restarting']:
                    self.status.state = ServiceState.STARTING
                elif container_status in ['paused', 'exited']:
                    self.status.state = ServiceState.STOPPED
                else:
                    self.status.state = ServiceState.UNKNOWN
                    
            except Exception:
                self.status.state = ServiceState.UNKNOWN
        
        else:
            # For non-containerized services, use heuristics
            if metrics.response_time_avg_ms > 0 or metrics.request_count > 0:
                self.status.state = ServiceState.RUNNING
            else:
                self.status.state = ServiceState.UNKNOWN
        
        # Check health based on thresholds
        self.status.is_healthy = self._evaluate_health(metrics)
        
        if self.status.is_healthy:
            self.status.last_seen_healthy = datetime.utcnow()
            self.status.health_check_failures = 0
        else:
            self.status.health_check_failures += 1
        
        # Emit state change event if needed
        if previous_state != self.status.state:
            await self._emit_event(
                "state_changed",
                f"Service state changed from {previous_state} to {self.status.state}",
                details={
                    "previous_state": previous_state,
                    "new_state": self.status.state
                }
            )
    
    def _evaluate_health(self, metrics: ServiceMetrics) -> bool:
        """Evaluate if service is healthy based on metrics."""
        # Check CPU threshold
        if metrics.cpu_usage_percent > self.config.cpu_threshold_percent:
            logger.warning("CPU usage above threshold", 
                          service=self.service_name,
                          usage=metrics.cpu_usage_percent,
                          threshold=self.config.cpu_threshold_percent)
            return False
        
        # Check memory threshold
        if (metrics.memory_limit_mb and 
            metrics.memory_usage_mb > 0 and
            (metrics.memory_usage_mb / metrics.memory_limit_mb) * 100 > self.config.memory_threshold_percent):
            logger.warning("Memory usage above threshold", 
                          service=self.service_name,
                          usage_mb=metrics.memory_usage_mb,
                          limit_mb=metrics.memory_limit_mb)
            return False
        
        # Check response time threshold
        if (metrics.response_time_avg_ms > 0 and 
            metrics.response_time_avg_ms > self.config.response_time_threshold_ms):
            logger.warning("Response time above threshold", 
                          service=self.service_name,
                          response_time=metrics.response_time_avg_ms,
                          threshold=self.config.response_time_threshold_ms)
            return False
        
        # Check error rate threshold
        if metrics.request_count > 0:
            error_rate = (metrics.error_count / metrics.request_count) * 100
            if error_rate > self.config.error_rate_threshold_percent:
                logger.warning("Error rate above threshold", 
                              service=self.service_name,
                              error_rate=error_rate,
                              threshold=self.config.error_rate_threshold_percent)
                return False
        
        return True
    
    async def _check_for_failures(self):
        """Check for service failures and trigger recovery if needed."""
        # Check for consecutive health check failures
        if self.status.health_check_failures >= self.config.recovery_strategy.failure_threshold:
            await self._record_failure(
                FailureType.HEALTH_CHECK_FAILED,
                f"Health check failed {self.status.health_check_failures} consecutive times"
            )
        
        # Check if container has stopped unexpectedly
        if self.container and self.status.state == ServiceState.STOPPED:
            try:
                self.container.reload()
                if self.container.status == 'exited':
                    exit_code = self.container.attrs['State']['ExitCode']
                    if exit_code != 0:
                        await self._record_failure(
                            FailureType.CRASH,
                            f"Container exited with code {exit_code}",
                            exit_code=exit_code
                        )
            except Exception as e:
                logger.error("Failed to check container status", 
                           service=self.service_name, error=str(e))
    
    async def _record_failure(self, failure_type: FailureType, error_message: str, 
                            exit_code: Optional[int] = None):
        """Record a service failure."""
        failure = ServiceFailure(
            failure_id=str(uuid.uuid4()),
            service_name=self.service_name,
            failure_type=failure_type,
            error_message=error_message,
            exit_code=exit_code,
            metrics_before_failure=self.status.current_metrics
        )
        
        # Add to failure history
        self.status.failure_count += 1
        self.status.last_failure = failure
        self.status.failure_history.append(failure)
        
        # Keep only recent failures
        if len(self.status.failure_history) > 10:
            self.status.failure_history = self.status.failure_history[-10:]
        
        logger.error("Service failure recorded", 
                    service=self.service_name,
                    failure_type=failure_type,
                    error=error_message,
                    failure_count=self.status.failure_count)
        
        # Emit failure event
        await self._emit_event(
            "service_failure",
            f"Service failure: {error_message}",
            severity="error",
            details={
                "failure_type": failure_type,
                "failure_id": failure.failure_id,
                "exit_code": exit_code
            }
        )
    
    def _store_metrics(self, metrics: ServiceMetrics):
        """Store metrics in history."""
        self.status.metrics_history.append(metrics)
        
        # Keep only recent metrics (last 100 entries)
        if len(self.status.metrics_history) > 100:
            self.status.metrics_history = self.status.metrics_history[-100:]
    
    async def _emit_event(self, event_type: str, message: str, 
                         severity: str = "info", details: Optional[Dict[str, Any]] = None):
        """Emit a monitoring event."""
        event = MonitoringEvent(
            event_id=str(uuid.uuid4()),
            service_name=self.service_name,
            event_type=event_type,
            message=message,
            severity=severity,
            details=details or {},
            metrics=self.status.current_metrics
        )
        
        # Call event callbacks
        for callback in self.event_callbacks:
            try:
                await callback(event)
            except Exception as e:
                logger.error("Error in event callback", 
                           service=self.service_name, error=str(e), exc_info=True)
    
    def add_event_callback(self, callback: Callable[[MonitoringEvent], None]):
        """Add event callback."""
        self.event_callbacks.append(callback)
    
    def remove_event_callback(self, callback: Callable[[MonitoringEvent], None]):
        """Remove event callback."""
        if callback in self.event_callbacks:
            self.event_callbacks.remove(callback)
    
    def get_status(self) -> ServiceStatus:
        """Get current service status."""
        return self.status
    
    def get_recent_metrics(self, count: int = 10) -> List[ServiceMetrics]:
        """Get recent metrics."""
        return self.status.metrics_history[-count:]
    
    def get_failure_history(self, count: int = 10) -> List[ServiceFailure]:
        """Get recent failure history."""
        return self.status.failure_history[-count:]