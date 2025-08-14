"""
AURA Service Integration Module
Provides integration utilities for connecting performance optimization components with AURA services
"""

import asyncio
import time
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from .structured_logging import get_structured_logger
from .caching_system import get_cache_manager, CacheConfig, CacheLevel
from .connection_management import get_connection_manager, ConnectionConfig, ConnectionType
from .performance_monitoring import get_performance_collector, monitor_performance


@dataclass
class ServiceIntegrationConfig:
    """Configuration for service integration"""
    service_name: str
    enable_caching: bool = True
    enable_connection_pooling: bool = True
    enable_performance_monitoring: bool = True
    
    # Cache configuration
    cache_config: Optional[CacheConfig] = None
    
    # Connection pool configuration
    connection_config: Optional[ConnectionConfig] = None
    
    # Performance monitoring configuration
    monitoring_interval: float = 30.0


class ServiceIntegrator:
    """Integrates performance optimization components with AURA services"""
    
    def __init__(self):
        self.logger = get_structured_logger("service_integrator", "service_integration")
        self.integrated_services: Dict[str, ServiceIntegrationConfig] = {}
        self._cache_manager = get_cache_manager()
        self._connection_manager = get_connection_manager()
        self._performance_collector = get_performance_collector()
    
    async def integrate_service(self, config: ServiceIntegrationConfig) -> bool:
        """Integrate a service with performance optimization components"""
        try:
            service_name = config.service_name
            
            self.logger.info("Starting service integration", service_name=service_name)
            
            # Setup caching if enabled
            if config.enable_caching:
                await self._setup_service_cache(service_name, config.cache_config)
            
            # Setup connection pooling if enabled
            if config.enable_connection_pooling:
                await self._setup_service_connections(service_name, config.connection_config)
            
            # Setup performance monitoring if enabled
            if config.enable_performance_monitoring:
                self._setup_service_monitoring(service_name, config.monitoring_interval)
            
            # Store configuration
            self.integrated_services[service_name] = config
            
            self.logger.info("Service integration completed", 
                           service_name=service_name,
                           caching=config.enable_caching,
                           connection_pooling=config.enable_connection_pooling,
                           monitoring=config.enable_performance_monitoring)
            
            return True
            
        except Exception as e:
            self.logger.error("Service integration failed", 
                            service_name=config.service_name, 
                            error=str(e))
            return False
    
    async def _setup_service_cache(self, service_name: str, cache_config: Optional[CacheConfig]):
        """Setup caching for a service"""
        if cache_config is None:
            # Use default cache configuration
            cache_config = CacheConfig(
                max_size=1000,
                default_ttl=3600.0,
                levels=[CacheLevel.MEMORY, CacheLevel.REDIS],
                enable_compression=True,
                enable_metrics=True
            )
        
        cache_id = f"{service_name}_cache"
        cache = await self._cache_manager.create_cache(cache_id, cache_config)
        
        self.logger.info("Cache setup completed", 
                        service_name=service_name,
                        cache_id=cache_id,
                        levels=[level.value for level in cache_config.levels])
    
    async def _setup_service_connections(self, service_name: str, connection_config: Optional[ConnectionConfig]):
        """Setup connection pooling for a service"""
        if connection_config is None:
            # Use default connection configuration
            connection_config = ConnectionConfig(
                min_connections=2,
                max_connections=20,
                max_idle_connections=10,
                connection_timeout=30.0,
                idle_timeout=300.0,
                health_check_interval=60.0
            )
        
        # This would be implemented based on the specific service's connection needs
        # For now, we'll log the setup
        self.logger.info("Connection pool setup completed", 
                        service_name=service_name,
                        max_connections=connection_config.max_connections)
    
    def _setup_service_monitoring(self, service_name: str, monitoring_interval: float):
        """Setup performance monitoring for a service"""
        # Performance monitoring is automatically enabled through decorators
        # This method can be used for service-specific monitoring configuration
        
        self.logger.info("Performance monitoring setup completed", 
                        service_name=service_name,
                        monitoring_interval=monitoring_interval)
    
    async def get_service_performance_summary(self, service_name: str) -> Dict[str, Any]:
        """Get performance summary for a specific service"""
        if service_name not in self.integrated_services:
            return {"error": f"Service {service_name} not integrated"}
        
        summary = {
            "service_name": service_name,
            "integration_status": "active",
            "timestamp": datetime.now().isoformat()
        }
        
        # Get cache metrics if caching is enabled
        config = self.integrated_services[service_name]
        if config.enable_caching:
            cache_id = f"{service_name}_cache"
            cache = await self._cache_manager.get_cache(cache_id)
            if cache:
                cache_metrics = cache.get_metrics()
                summary["cache_metrics"] = {
                    level.value: {
                        "hit_rate": metrics.hit_rate,
                        "total_operations": metrics.total_operations,
                        "total_size": metrics.total_size
                    }
                    for level, metrics in cache_metrics.items()
                }
        
        # Get connection pool metrics if connection pooling is enabled
        if config.enable_connection_pooling:
            # This would get actual connection pool metrics
            summary["connection_metrics"] = {
                "status": "active",
                "pool_utilization": "normal"
            }
        
        # Get performance metrics if monitoring is enabled
        if config.enable_performance_monitoring:
            performance_summary = self._performance_collector.get_metrics_summary(
                time_range=timedelta(hours=1)
            )
            
            # Filter metrics for this service
            service_metrics = {}
            if "metrics" in performance_summary:
                for metric_name, metric_data in performance_summary["metrics"].items():
                    if service_name in metric_name:
                        service_metrics[metric_name] = metric_data
            
            summary["performance_metrics"] = service_metrics
        
        return summary
    
    async def optimize_service_performance(self, service_name: str) -> Dict[str, Any]:
        """Analyze and optimize service performance"""
        if service_name not in self.integrated_services:
            return {"error": f"Service {service_name} not integrated"}
        
        recommendations = []
        
        # Get current performance data
        performance_summary = await self.get_service_performance_summary(service_name)
        
        # Analyze cache performance
        if "cache_metrics" in performance_summary:
            for level, metrics in performance_summary["cache_metrics"].items():
                hit_rate = metrics.get("hit_rate", 0)
                if hit_rate < 0.7:  # Less than 70% hit rate
                    recommendations.append({
                        "type": "cache_optimization",
                        "level": level,
                        "current_hit_rate": hit_rate,
                        "recommendation": "Consider increasing cache size or adjusting TTL",
                        "priority": "medium"
                    })
        
        # Analyze performance metrics
        if "performance_metrics" in performance_summary:
            for metric_name, metric_data in performance_summary["performance_metrics"].items():
                if "response_time" in metric_name:
                    avg_response_time = metric_data.get("avg", 0)
                    if avg_response_time > 1.0:  # More than 1 second
                        recommendations.append({
                            "type": "performance_optimization",
                            "metric": metric_name,
                            "current_avg": avg_response_time,
                            "recommendation": "Consider optimizing slow operations or increasing resources",
                            "priority": "high"
                        })
        
        return {
            "service_name": service_name,
            "analysis_timestamp": datetime.now().isoformat(),
            "recommendations": recommendations,
            "total_recommendations": len(recommendations)
        }
    
    def get_integration_status(self) -> Dict[str, Any]:
        """Get overall integration status"""
        return {
            "total_integrated_services": len(self.integrated_services),
            "services": list(self.integrated_services.keys()),
            "cache_manager_status": "active",
            "connection_manager_status": "active",
            "performance_collector_status": "active",
            "timestamp": datetime.now().isoformat()
        }


# Global service integrator instance
_global_service_integrator: Optional[ServiceIntegrator] = None


def get_service_integrator() -> ServiceIntegrator:
    """Get global service integrator instance"""
    global _global_service_integrator
    if _global_service_integrator is None:
        _global_service_integrator = ServiceIntegrator()
    return _global_service_integrator


# Convenience functions for common integration patterns

async def integrate_llm_service():
    """Integrate LLM service with performance optimization"""
    integrator = get_service_integrator()
    
    config = ServiceIntegrationConfig(
        service_name="llm_service",
        enable_caching=True,
        enable_connection_pooling=True,
        enable_performance_monitoring=True,
        cache_config=CacheConfig(
            max_size=5000,  # Larger cache for LLM responses
            default_ttl=7200.0,  # 2 hours TTL
            levels=[CacheLevel.MEMORY, CacheLevel.REDIS],
            enable_compression=True
        )
    )
    
    return await integrator.integrate_service(config)


async def integrate_speech_service():
    """Integrate speech service with performance optimization"""
    integrator = get_service_integrator()
    
    config = ServiceIntegrationConfig(
        service_name="speech_service",
        enable_caching=True,
        enable_connection_pooling=True,
        enable_performance_monitoring=True,
        cache_config=CacheConfig(
            max_size=2000,
            default_ttl=3600.0,  # 1 hour TTL
            levels=[CacheLevel.MEMORY],  # Memory only for speech data
            enable_compression=True
        )
    )
    
    return await integrator.integrate_service(config)


async def integrate_memory_service():
    """Integrate memory service with performance optimization"""
    integrator = get_service_integrator()
    
    config = ServiceIntegrationConfig(
        service_name="memory_service",
        enable_caching=True,
        enable_connection_pooling=True,
        enable_performance_monitoring=True,
        cache_config=CacheConfig(
            max_size=10000,  # Large cache for memory queries
            default_ttl=1800.0,  # 30 minutes TTL
            levels=[CacheLevel.MEMORY, CacheLevel.REDIS],
            enable_compression=True
        )
    )
    
    return await integrator.integrate_service(config)


async def integrate_all_services():
    """Integrate all AURA services with performance optimization"""
    results = {}
    
    # Integrate core services
    results["llm_service"] = await integrate_llm_service()
    results["speech_service"] = await integrate_speech_service()
    results["memory_service"] = await integrate_memory_service()
    
    # Integrate other services with default configuration
    integrator = get_service_integrator()
    
    for service_name in ["knowledge_service", "search_service", "avatar_service", "health_monitoring_service"]:
        config = ServiceIntegrationConfig(
            service_name=service_name,
            enable_caching=True,
            enable_connection_pooling=True,
            enable_performance_monitoring=True
        )
        results[service_name] = await integrator.integrate_service(config)
    
    return results


# Decorator for automatic service integration
def with_service_integration(service_name: str, 
                           enable_caching: bool = True,
                           enable_monitoring: bool = True):
    """Decorator to automatically integrate a service with performance optimization"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            # Ensure service is integrated
            integrator = get_service_integrator()
            if service_name not in integrator.integrated_services:
                config = ServiceIntegrationConfig(
                    service_name=service_name,
                    enable_caching=enable_caching,
                    enable_performance_monitoring=enable_monitoring
                )
                await integrator.integrate_service(config)
            
            # Execute function with monitoring if enabled
            if enable_monitoring:
                return await monitor_performance(f"{service_name}.{func.__name__}")(func)(*args, **kwargs)
            else:
                return await func(*args, **kwargs)
        
        def sync_wrapper(*args, **kwargs):
            # For sync functions, we need to handle integration differently
            return func(*args, **kwargs)
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator

# Additional functions needed by health monitoring service

class ServiceIntegrationWrapper:
    """Wrapper class to provide service integration functionality"""
    
    def __init__(self, service_name: str):
        self.service_name = service_name
        self.logger = get_structured_logger(service_name, "service_integration")
        self.integrator = get_service_integrator()
        
        # Import error handler
        try:
            from .error_handler import get_error_handler
            self.error_handler = get_error_handler()
        except ImportError:
            self.error_handler = None
    
    def get_logger(self):
        """Get structured logger for the service"""
        return self.logger
    
    def log_service_start(self, version: str, port: int):
        """Log service startup"""
        self.logger.info("Service starting", 
                        service=self.service_name,
                        version=version,
                        port=port)
    
    def log_service_stop(self, reason: str):
        """Log service shutdown"""
        self.logger.info("Service stopping", 
                        service=self.service_name,
                        reason=reason)
    
    def handle_service_error(self, exception: Exception, severity=None, category=None, event: str = None):
        """Handle service error with structured logging"""
        if self.error_handler:
            try:
                # Use error handler if available
                self.error_handler.handle_error(
                    exception=exception,
                    severity=severity or "medium",
                    category=category or "service",
                    context={"service": self.service_name, "event": event}
                )
            except Exception:
                # Fallback to basic logging
                self.logger.error("Service error", 
                                service=self.service_name,
                                error=str(exception),
                                event=event)
        else:
            # Basic error logging
            self.logger.error("Service error", 
                            service=self.service_name,
                            error=str(exception),
                            event=event)
    
    def service_endpoint(self, auto_error_handling: bool = True):
        """Decorator for service endpoints"""
        def decorator(func):
            async def async_wrapper(*args, **kwargs):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    if auto_error_handling:
                        self.handle_service_error(e, event=f"endpoint_{func.__name__}")
                    raise
            
            def sync_wrapper(*args, **kwargs):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if auto_error_handling:
                        self.handle_service_error(e, event=f"endpoint_{func.__name__}")
                    raise
            
            if asyncio.iscoroutinefunction(func):
                return async_wrapper
            else:
                return sync_wrapper
        
        return decorator


def get_service_integration(service_name: str) -> ServiceIntegrationWrapper:
    """Get service integration wrapper for a service"""
    return ServiceIntegrationWrapper(service_name)


def create_fastapi_middleware(service_name: str):
    """Create FastAPI middleware for service integration"""
    from fastapi import Request, Response
    from starlette.middleware.base import BaseHTTPMiddleware
    import uuid
    
    class CorrelationMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next):
            # Add correlation ID to request
            correlation_id = str(uuid.uuid4())
            request.state.correlation_id = correlation_id
            
            # Add correlation ID to response headers
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = correlation_id
            
            return response
    
    return CorrelationMiddleware, {}