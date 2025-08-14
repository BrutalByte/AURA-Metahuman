"""
AURA Service Integration Optimizer
Provides advanced service integration optimizations including request batching,
intelligent routing, load balancing, and adaptive service management
"""

import asyncio
import time
import json
import hashlib
from typing import Dict, Any, Optional, List, Callable, Union, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from collections import defaultdict, deque
import statistics
import weakref

from .structured_logging import get_structured_logger, CorrelationManager
from .error_handler import handle_error, ErrorSeverity, ErrorCategory
from .caching_system import get_cache_manager
from .performance_monitoring import get_performance_collector, MetricType

class RoutingStrategy(Enum):
    ROUND_ROBIN = "round_robin"
    LEAST_CONNECTIONS = "least_connections"
    RESPONSE_TIME = "response_time"
    HEALTH_BASED = "health_based"
    ADAPTIVE = "adaptive"

class ServicePriority(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"

@dataclass
class ServiceEndpoint:
    """Service endpoint configuration"""
    address: str
    port: int
    health_endpoint: str = "/health"
    weight: float = 1.0
    max_connections: int = 100
    timeout: float = 30.0
    priority: ServicePriority = ServicePriority.NORMAL
    
    # Runtime metrics
    active_connections: int = 0
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    average_response_time: float = 0.0
    last_health_check: Optional[datetime] = None
    is_healthy: bool = True
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate"""
        if self.total_requests == 0:
            return 1.0
        return self.successful_requests / self.total_requests
    
    @property
    def error_rate(self) -> float:
        """Calculate error rate"""
        return 1.0 - self.success_rate
    
    @property
    def utilization(self) -> float:
        """Calculate connection utilization"""
        return self.active_connections / max(self.max_connections, 1)

@dataclass
class BatchRequest:
    """Batched request for optimization"""
    request_id: str
    service_name: str
    endpoint: str
    method: str
    data: Any
    headers: Dict[str, str]
    timeout: float
    created_at: datetime
    callback: Optional[Callable] = None

@dataclass
class ServiceMetrics:
    """Service performance metrics"""
    service_name: str
    endpoint_metrics: Dict[str, ServiceEndpoint]
    request_queue_size: int = 0
    batch_queue_size: int = 0
    cache_hit_rate: float = 0.0
    average_latency: float = 0.0
    throughput: float = 0.0  # requests per second
    last_updated: datetime = field(default_factory=datetime.now)

class RequestBatcher:
    """Batches requests for efficient processing"""
    
    def __init__(self, service_name: str, batch_size: int = 10, batch_timeout: float = 0.1):
        self.service_name = service_name
        self.batch_size = batch_size
        self.batch_timeout = batch_timeout
        self.pending_requests: List[BatchRequest] = []
        self.batch_timer: Optional[asyncio.Task] = None
        self.logger = get_structured_logger(f"request_batcher_{service_name}", "service_integration")
        
    async def add_request(self, request: BatchRequest) -> Any:
        """Add request to batch"""
        self.pending_requests.append(request)
        
        # Start batch timer if not already running
        if self.batch_timer is None or self.batch_timer.done():
            self.batch_timer = asyncio.create_task(self._batch_timer())
        
        # Process batch if size limit reached
        if len(self.pending_requests) >= self.batch_size:
            await self._process_batch()
        
        # For now, return immediately (in real implementation, would wait for batch result)
        return {"status": "batched", "request_id": request.request_id}
    
    async def _batch_timer(self):
        """Timer to process batch after timeout"""
        await asyncio.sleep(self.batch_timeout)
        if self.pending_requests:
            await self._process_batch()
    
    async def _process_batch(self):
        """Process current batch of requests"""
        if not self.pending_requests:
            return
        
        batch = self.pending_requests.copy()
        self.pending_requests.clear()
        
        self.logger.info(f"Processing batch of {len(batch)} requests for {self.service_name}")
        
        # Group requests by endpoint
        endpoint_groups = defaultdict(list)
        for request in batch:
            endpoint_groups[request.endpoint].append(request)
        
        # Process each endpoint group
        for endpoint, requests in endpoint_groups.items():
            await self._process_endpoint_batch(endpoint, requests)
    
    async def _process_endpoint_batch(self, endpoint: str, requests: List[BatchRequest]):
        """Process batch of requests for specific endpoint"""
        try:
            # In a real implementation, this would make optimized batch calls
            # For now, we'll simulate batch processing
            
            for request in requests:
                if request.callback:
                    # Simulate successful batch processing
                    result = {"status": "success", "data": f"Batch processed for {request.request_id}"}
                    await request.callback(result)
            
            self.logger.debug(f"Processed {len(requests)} requests for {endpoint}")
            
        except Exception as e:
            self.logger.error(f"Batch processing error for {endpoint}", error=str(e))
            
            # Call error callbacks
            for request in requests:
                if request.callback:
                    await request.callback({"status": "error", "error": str(e)})

class LoadBalancer:
    """Intelligent load balancer for service endpoints"""
    
    def __init__(self, service_name: str, strategy: RoutingStrategy = RoutingStrategy.ADAPTIVE):
        self.service_name = service_name
        self.strategy = strategy
        self.endpoints: List[ServiceEndpoint] = []
        self.current_index = 0
        self.response_times: Dict[str, deque] = defaultdict(lambda: deque(maxlen=100))
        self.logger = get_structured_logger(f"load_balancer_{service_name}", "service_integration")
        
    def add_endpoint(self, endpoint: ServiceEndpoint):
        """Add endpoint to load balancer"""
        self.endpoints.append(endpoint)
        self.logger.info(f"Added endpoint {endpoint.address}:{endpoint.port}")
    
    def remove_endpoint(self, address: str, port: int):
        """Remove endpoint from load balancer"""
        self.endpoints = [ep for ep in self.endpoints if not (ep.address == address and ep.port == port)]
        self.logger.info(f"Removed endpoint {address}:{port}")
    
    async def select_endpoint(self) -> Optional[ServiceEndpoint]:
        """Select best endpoint based on strategy"""
        healthy_endpoints = [ep for ep in self.endpoints if ep.is_healthy]
        
        if not healthy_endpoints:
            self.logger.warning("No healthy endpoints available")
            return None
        
        if self.strategy == RoutingStrategy.ROUND_ROBIN:
            return self._round_robin_selection(healthy_endpoints)
        elif self.strategy == RoutingStrategy.LEAST_CONNECTIONS:
            return self._least_connections_selection(healthy_endpoints)
        elif self.strategy == RoutingStrategy.RESPONSE_TIME:
            return self._response_time_selection(healthy_endpoints)
        elif self.strategy == RoutingStrategy.HEALTH_BASED:
            return self._health_based_selection(healthy_endpoints)
        elif self.strategy == RoutingStrategy.ADAPTIVE:
            return self._adaptive_selection(healthy_endpoints)
        else:
            return healthy_endpoints[0]  # Default to first healthy endpoint
    
    def _round_robin_selection(self, endpoints: List[ServiceEndpoint]) -> ServiceEndpoint:
        """Round-robin endpoint selection"""
        endpoint = endpoints[self.current_index % len(endpoints)]
        self.current_index += 1
        return endpoint
    
    def _least_connections_selection(self, endpoints: List[ServiceEndpoint]) -> ServiceEndpoint:
        """Select endpoint with least active connections"""
        return min(endpoints, key=lambda ep: ep.active_connections)
    
    def _response_time_selection(self, endpoints: List[ServiceEndpoint]) -> ServiceEndpoint:
        """Select endpoint with best response time"""
        return min(endpoints, key=lambda ep: ep.average_response_time)
    
    def _health_based_selection(self, endpoints: List[ServiceEndpoint]) -> ServiceEndpoint:
        """Select endpoint based on health score"""
        def health_score(ep: ServiceEndpoint) -> float:
            # Combine success rate, response time, and utilization
            success_weight = ep.success_rate * 0.4
            response_weight = (1.0 / max(ep.average_response_time, 0.001)) * 0.3
            utilization_weight = (1.0 - ep.utilization) * 0.3
            return success_weight + response_weight + utilization_weight
        
        return max(endpoints, key=health_score)
    
    def _adaptive_selection(self, endpoints: List[ServiceEndpoint]) -> ServiceEndpoint:
        """Adaptive selection based on current conditions"""
        # Use different strategies based on system load
        total_utilization = sum(ep.utilization for ep in endpoints) / len(endpoints)
        
        if total_utilization > 0.8:
            # High load - prioritize least connections
            return self._least_connections_selection(endpoints)
        elif total_utilization > 0.5:
            # Medium load - prioritize response time
            return self._response_time_selection(endpoints)
        else:
            # Low load - use health-based selection
            return self._health_based_selection(endpoints)
    
    def record_response_time(self, endpoint: ServiceEndpoint, response_time: float):
        """Record response time for endpoint"""
        endpoint_key = f"{endpoint.address}:{endpoint.port}"
        self.response_times[endpoint_key].append(response_time)
        
        # Update average response time
        if self.response_times[endpoint_key]:
            endpoint.average_response_time = statistics.mean(self.response_times[endpoint_key])

class ServiceIntegrationOptimizer:
    """Main service integration optimizer"""
    
    def __init__(self, start_background_tasks: bool = True):
        self.logger = get_structured_logger("service_integration_optimizer", "service_integration")
        self.load_balancers: Dict[str, LoadBalancer] = {}
        self.request_batchers: Dict[str, RequestBatcher] = {}
        self.service_metrics: Dict[str, ServiceMetrics] = {}
        self.health_check_interval = 30.0
        self.metrics_update_interval = 10.0
        
        # Background tasks
        self._health_check_task: Optional[asyncio.Task] = None
        self._metrics_task: Optional[asyncio.Task] = None
        self._background_tasks_started = False
        
        # Start background tasks if requested and event loop is available
        if start_background_tasks:
            try:
                self._start_background_tasks()
            except RuntimeError:
                # No event loop running, tasks will be started later
                self.logger.debug("No event loop available, background tasks will be started later")
    
    def _start_background_tasks(self):
        """Start background monitoring tasks"""
        if not self._background_tasks_started:
            self._health_check_task = asyncio.create_task(self._health_check_loop())
            self._metrics_task = asyncio.create_task(self._metrics_update_loop())
            self._background_tasks_started = True
    
    async def register_service(self, 
                             service_name: str, 
                             endpoints: List[ServiceEndpoint],
                             routing_strategy: RoutingStrategy = RoutingStrategy.ADAPTIVE,
                             enable_batching: bool = False,
                             batch_size: int = 10,
                             batch_timeout: float = 0.1):
        """Register service with optimizer"""
        
        # Start background tasks if not already started
        if not self._background_tasks_started:
            try:
                self._start_background_tasks()
            except RuntimeError:
                self.logger.warning("Cannot start background tasks: no event loop running")
        
        # Create load balancer
        load_balancer = LoadBalancer(service_name, routing_strategy)
        for endpoint in endpoints:
            load_balancer.add_endpoint(endpoint)
        self.load_balancers[service_name] = load_balancer
        
        # Create request batcher if enabled
        if enable_batching:
            self.request_batchers[service_name] = RequestBatcher(
                service_name, batch_size, batch_timeout
            )
        
        # Initialize metrics
        self.service_metrics[service_name] = ServiceMetrics(
            service_name=service_name,
            endpoint_metrics={f"{ep.address}:{ep.port}": ep for ep in endpoints}
        )
        
        self.logger.info(f"Registered service {service_name} with {len(endpoints)} endpoints")
    
    async def make_optimized_request(self,
                                   service_name: str,
                                   endpoint: str,
                                   method: str = "GET",
                                   data: Any = None,
                                   headers: Optional[Dict[str, str]] = None,
                                   timeout: float = 30.0,
                                   use_batching: bool = False) -> Any:
        """Make optimized request to service"""
        
        if service_name not in self.load_balancers:
            raise ValueError(f"Service {service_name} not registered")
        
        # Select best endpoint
        load_balancer = self.load_balancers[service_name]
        selected_endpoint = await load_balancer.select_endpoint()
        
        if not selected_endpoint:
            raise RuntimeError(f"No healthy endpoints available for {service_name}")
        
        # Record performance metrics
        performance_collector = get_performance_collector()
        
        # Use batching if enabled and requested
        if use_batching and service_name in self.request_batchers:
            request = BatchRequest(
                request_id=self._generate_request_id(),
                service_name=service_name,
                endpoint=endpoint,
                method=method,
                data=data,
                headers=headers or {},
                timeout=timeout,
                created_at=datetime.now()
            )
            
            batcher = self.request_batchers[service_name]
            return await batcher.add_request(request)
        
        # Make direct request
        start_time = time.time()
        selected_endpoint.active_connections += 1
        selected_endpoint.total_requests += 1
        
        try:
            # Simulate request (in real implementation, would use HTTP client)
            await asyncio.sleep(0.01)  # Simulate network delay
            
            response_time = time.time() - start_time
            
            # Record success
            selected_endpoint.successful_requests += 1
            load_balancer.record_response_time(selected_endpoint, response_time)
            
            # Record metrics
            performance_collector.record_metric(
                f"service_request_duration",
                response_time,
                MetricType.TIMER,
                tags={"service": service_name, "endpoint": f"{selected_endpoint.address}:{selected_endpoint.port}"}
            )
            
            performance_collector.record_metric(
                f"service_request_success",
                1,
                MetricType.COUNTER,
                tags={"service": service_name}
            )
            
            return {
                "status": "success",
                "data": f"Response from {selected_endpoint.address}:{selected_endpoint.port}",
                "response_time": response_time,
                "endpoint": f"{selected_endpoint.address}:{selected_endpoint.port}"
            }
            
        except Exception as e:
            # Record failure
            selected_endpoint.failed_requests += 1
            response_time = time.time() - start_time
            
            performance_collector.record_metric(
                f"service_request_duration",
                response_time,
                MetricType.TIMER,
                tags={"service": service_name, "endpoint": f"{selected_endpoint.address}:{selected_endpoint.port}"}
            )
            
            performance_collector.record_metric(
                f"service_request_error",
                1,
                MetricType.COUNTER,
                tags={"service": service_name}
            )
            
            raise
        
        finally:
            selected_endpoint.active_connections -= 1
    
    async def _health_check_loop(self):
        """Background health check loop"""
        while True:
            try:
                await asyncio.sleep(self.health_check_interval)
                await self._perform_health_checks()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Health check loop error", error=str(e))
    
    async def _perform_health_checks(self):
        """Perform health checks on all endpoints"""
        for service_name, load_balancer in self.load_balancers.items():
            for endpoint in load_balancer.endpoints:
                try:
                    # Simulate health check (in real implementation, would make HTTP request)
                    await asyncio.sleep(0.001)
                    
                    # Update health status based on recent performance
                    if endpoint.error_rate > 0.5:  # More than 50% error rate
                        endpoint.is_healthy = False
                        self.logger.warning(f"Endpoint {endpoint.address}:{endpoint.port} marked unhealthy")
                    else:
                        endpoint.is_healthy = True
                    
                    endpoint.last_health_check = datetime.now()
                    
                except Exception as e:
                    endpoint.is_healthy = False
                    self.logger.error(f"Health check failed for {endpoint.address}:{endpoint.port}", error=str(e))
    
    async def _metrics_update_loop(self):
        """Background metrics update loop"""
        while True:
            try:
                await asyncio.sleep(self.metrics_update_interval)
                await self._update_metrics()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Metrics update loop error", error=str(e))
    
    async def _update_metrics(self):
        """Update service metrics"""
        for service_name, metrics in self.service_metrics.items():
            if service_name in self.load_balancers:
                load_balancer = self.load_balancers[service_name]
                
                # Update endpoint metrics
                for endpoint in load_balancer.endpoints:
                    endpoint_key = f"{endpoint.address}:{endpoint.port}"
                    metrics.endpoint_metrics[endpoint_key] = endpoint
                
                # Calculate aggregate metrics
                total_requests = sum(ep.total_requests for ep in load_balancer.endpoints)
                if total_requests > 0:
                    avg_response_time = sum(ep.average_response_time * ep.total_requests 
                                          for ep in load_balancer.endpoints) / total_requests
                    metrics.average_latency = avg_response_time
                
                # Update queue sizes
                if service_name in self.request_batchers:
                    batcher = self.request_batchers[service_name]
                    metrics.batch_queue_size = len(batcher.pending_requests)
                
                metrics.last_updated = datetime.now()
    
    def _generate_request_id(self) -> str:
        """Generate unique request ID"""
        import uuid
        return str(uuid.uuid4())
    
    def get_service_metrics(self, service_name: str) -> Optional[ServiceMetrics]:
        """Get metrics for specific service"""
        return self.service_metrics.get(service_name)
    
    def get_all_metrics(self) -> Dict[str, ServiceMetrics]:
        """Get metrics for all services"""
        return self.service_metrics.copy()
    
    def get_service_health(self, service_name: str) -> Dict[str, Any]:
        """Get health status for service"""
        if service_name not in self.load_balancers:
            return {"error": f"Service {service_name} not found"}
        
        load_balancer = self.load_balancers[service_name]
        endpoints_health = []
        
        for endpoint in load_balancer.endpoints:
            endpoints_health.append({
                "address": endpoint.address,
                "port": endpoint.port,
                "is_healthy": endpoint.is_healthy,
                "success_rate": endpoint.success_rate,
                "average_response_time": endpoint.average_response_time,
                "active_connections": endpoint.active_connections,
                "utilization": endpoint.utilization,
                "last_health_check": endpoint.last_health_check.isoformat() if endpoint.last_health_check else None
            })
        
        healthy_count = sum(1 for ep in load_balancer.endpoints if ep.is_healthy)
        
        return {
            "service_name": service_name,
            "total_endpoints": len(load_balancer.endpoints),
            "healthy_endpoints": healthy_count,
            "routing_strategy": load_balancer.strategy.value,
            "endpoints": endpoints_health
        }
    
    async def stop(self):
        """Stop optimizer and cleanup"""
        if self._health_check_task and not self._health_check_task.done():
            self._health_check_task.cancel()
        
        if self._metrics_task and not self._metrics_task.done():
            self._metrics_task.cancel()
        
        self.logger.info("Service integration optimizer stopped")

# Global optimizer instance
_global_optimizer: Optional[ServiceIntegrationOptimizer] = None

def get_service_integration_optimizer() -> ServiceIntegrationOptimizer:
    """Get global service integration optimizer instance"""
    global _global_optimizer
    if _global_optimizer is None:
        _global_optimizer = ServiceIntegrationOptimizer()
    return _global_optimizer

# Convenience functions
async def register_aura_services():
    """Register all AURA services with optimizer"""
    optimizer = get_service_integration_optimizer()
    
    # Example service registrations (would be configured from environment)
    services_config = {
        "llm_service": {
            "endpoints": [ServiceEndpoint("llm_service", 8080, priority=ServicePriority.CRITICAL)],
            "routing_strategy": RoutingStrategy.RESPONSE_TIME,
            "enable_batching": True
        },
        "speech_service": {
            "endpoints": [ServiceEndpoint("speech_service", 8081)],
            "routing_strategy": RoutingStrategy.ADAPTIVE,
            "enable_batching": False
        },
        "memory_service": {
            "endpoints": [ServiceEndpoint("memory_service", 8082)],
            "routing_strategy": RoutingStrategy.LEAST_CONNECTIONS,
            "enable_batching": True
        }
    }
    
    for service_name, config in services_config.items():
        await optimizer.register_service(
            service_name=service_name,
            endpoints=config["endpoints"],
            routing_strategy=config["routing_strategy"],
            enable_batching=config["enable_batching"]
        )

# Decorator for optimized service calls
def optimized_service_call(service_name: str, use_batching: bool = False):
    """Decorator for optimized service calls"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            optimizer = get_service_integration_optimizer()
            
            # Extract endpoint from function or kwargs
            endpoint = kwargs.pop('endpoint', '/')
            method = kwargs.pop('method', 'GET')
            timeout = kwargs.pop('timeout', 30.0)
            
            try:
                return await optimizer.make_optimized_request(
                    service_name=service_name,
                    endpoint=endpoint,
                    method=method,
                    data=kwargs,
                    timeout=timeout,
                    use_batching=use_batching
                )
            except Exception as e:
                # Fallback to original function
                return await func(*args, **kwargs)
        
        def sync_wrapper(*args, **kwargs):
            # For sync functions, run in event loop
            import asyncio
            
            async def async_exec():
                return await async_wrapper(*args, **kwargs)
            
            try:
                loop = asyncio.get_event_loop()
                return loop.run_until_complete(async_exec())
            except RuntimeError:
                return asyncio.run(async_exec())
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator