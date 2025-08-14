#!/usr/bin/env python3
"""
Advanced API Gateway for AURA System
Provides request routing, load balancing, caching, and service health monitoring
"""

import asyncio
import logging
import time
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import threading
from collections import defaultdict, deque
import hashlib
import json
import aiohttp
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

class LoadBalancerStrategy(ABC):
    """Abstract base class for load balancing strategies."""
    
    @abstractmethod
    def select_endpoint(self, endpoints: List['ServiceEndpoint'], service_name: str, 
                       counters: Dict[str, int]) -> Optional['ServiceEndpoint']:
        """Select an endpoint using the specific strategy."""
        pass

class RoundRobinStrategy(LoadBalancerStrategy):
    """Round-robin load balancing strategy."""
    
    def select_endpoint(self, endpoints: List['ServiceEndpoint'], service_name: str, 
                       counters: Dict[str, int]) -> Optional['ServiceEndpoint']:
        if not endpoints:
            return None
        counter = counters[service_name]
        endpoint = endpoints[counter % len(endpoints)]
        counters[service_name] = (counter + 1) % len(endpoints)
        return endpoint

class WeightedStrategy(LoadBalancerStrategy):
    """Weighted random load balancing strategy."""
    
    def select_endpoint(self, endpoints: List['ServiceEndpoint'], service_name: str, 
                       counters: Dict[str, int]) -> Optional['ServiceEndpoint']:
        if not endpoints:
            return None
        
        import random
        total_weight = sum(ep.weight for ep in endpoints)
        if total_weight == 0:
            return endpoints[0]
        
        r = random.uniform(0, total_weight)
        current_weight = 0
        for endpoint in endpoints:
            current_weight += endpoint.weight
            if r <= current_weight:
                return endpoint
        return endpoints[-1]  # Fallback

class LeastConnectionsStrategy(LoadBalancerStrategy):
    """Least connections (best response time) load balancing strategy."""
    
    def select_endpoint(self, endpoints: List['ServiceEndpoint'], service_name: str, 
                       counters: Dict[str, int]) -> Optional['ServiceEndpoint']:
        if not endpoints:
            return None
        
        return min(endpoints, key=lambda ep: 
                  sum(ep.response_times) / len(ep.response_times) if ep.response_times else 0)

@dataclass
class ServiceEndpoint:
    """Service endpoint configuration."""
    name: str
    url: str
    health_check_path: str = "/health"
    weight: int = 1
    timeout: float = 30.0
    max_retries: int = 3
    is_healthy: bool = True
    last_health_check: Optional[datetime] = None
    response_times: deque = field(default_factory=lambda: deque(maxlen=100))

@dataclass
class RouteConfig:
    """API route configuration."""
    path_pattern: str
    service_name: str
    methods: List[str] = field(default_factory=lambda: ["GET", "POST", "PUT", "DELETE"])
    auth_required: bool = True
    rate_limit: Optional[int] = None
    cache_ttl: Optional[int] = None
    timeout: float = 30.0

@dataclass
class CacheEntry:
    """Cache entry for API responses."""
    key: str
    data: Any
    timestamp: datetime
    ttl: int
    headers: Dict[str, str] = field(default_factory=dict)

class AdvancedAPIGateway:
    """Advanced API Gateway with routing, load balancing, and caching."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.services: Dict[str, List[ServiceEndpoint]] = defaultdict(list)
        self.routes: List[RouteConfig] = []
        self.cache: Dict[str, CacheEntry] = {}
        self.running = False
        
        # Configuration with validation
        self.health_check_interval = max(5, config.get('health_check_interval', 30))  # Min 5 seconds
        self.cache_max_size = max(100, config.get('cache_max_size', 1000))  # Min 100 entries
        self.default_timeout = max(1.0, min(300.0, config.get('default_timeout', 30.0)))  # 1-300 seconds
        self.cors_enabled = config.get('cors_enabled', True)
        
        # Load balancing with strategy pattern
        self.service_counters: Dict[str, int] = defaultdict(int)
        self.load_balancer_strategies = {
            'round_robin': RoundRobinStrategy(),
            'weighted': WeightedStrategy(),
            'least_connections': LeastConnectionsStrategy()
        }
        load_balancer_type = config.get('load_balancer', 'round_robin')
        self.load_balancer = self.load_balancer_strategies.get(
            load_balancer_type, self.load_balancer_strategies['round_robin']
        )
        
        # Circuit breaker
        self.circuit_breaker_enabled = config.get('circuit_breaker_enabled', True)
        self.failure_threshold = config.get('failure_threshold', 5)
        self.recovery_timeout = config.get('recovery_timeout', 60)
        self.circuit_states: Dict[str, Dict[str, Any]] = defaultdict(dict)
        self.max_circuit_states = config.get('max_circuit_states', 1000)  # Prevent unbounded growth
        
        # Threading
        self.lock = threading.RLock()
        self.health_check_task = None
        self.cache_cleanup_task = None
        
        # HTTP session with connection pooling
        self.http_session: Optional[aiohttp.ClientSession] = None
        self.connector_limit = config.get('connector_limit', 100)
        self.connector_limit_per_host = config.get('connector_limit_per_host', 30)
        
        logger.info("Advanced API Gateway initialized")
    
    async def start(self):
        """Start the API gateway."""
        if self.running:
            logger.warning("API Gateway is already running")
            return
        
        try:
            self.running = True
            logger.info("Starting Advanced API Gateway")
            
            # Initialize HTTP session with connection pooling
            connector = aiohttp.TCPConnector(
                limit=self.connector_limit,
                limit_per_host=self.connector_limit_per_host,
                ttl_dns_cache=300,  # DNS cache TTL
                use_dns_cache=True,
            )
            
            self.http_session = aiohttp.ClientSession(
                connector=connector,
                timeout=aiohttp.ClientTimeout(total=self.default_timeout)
            )
            
            # Start background tasks
            self.health_check_task = asyncio.create_task(self._health_check_loop())
            self.cache_cleanup_task = asyncio.create_task(self._cache_cleanup_loop())
            
            logger.info("Advanced API Gateway started")
            
        except Exception as e:
            logger.error(f"Failed to start API Gateway: {e}")
            self.running = False
            if self.http_session:
                await self.http_session.close()
            raise
    
    async def stop(self):
        """Stop the API gateway."""
        if not self.running:
            return
        
        self.running = False
        logger.info("Stopping Advanced API Gateway")
        
        # Cancel background tasks
        if self.health_check_task:
            self.health_check_task.cancel()
        if self.cache_cleanup_task:
            self.cache_cleanup_task.cancel()
        
        # Close HTTP session
        if self.http_session:
            await self.http_session.close()
        
        logger.info("Advanced API Gateway stopped")
    
    def register_service(self, service_name: str, endpoints: List[ServiceEndpoint]):
        """Register service endpoints."""
        with self.lock:
            self.services[service_name] = endpoints
            # Initialize circuit breaker state
            for endpoint in endpoints:
                endpoint_key = f"{service_name}:{endpoint.url}"
                self.circuit_states[endpoint_key] = {
                    'state': 'closed',  # closed, open, half_open
                    'failure_count': 0,
                    'last_failure_time': None,
                    'success_count': 0
                }
        
        logger.info(f"Registered service '{service_name}' with {len(endpoints)} endpoints")
    
    def add_route(self, route: RouteConfig):
        """Add API route configuration."""
        self.routes.append(route)
        logger.info(f"Added route: {route.path_pattern} -> {route.service_name}")
    
    async def route_request(self, path: str, method: str, headers: Dict[str, str] = None,
                          body: Any = None, query_params: Dict[str, str] = None) -> Dict[str, Any]:
        """Route an incoming request to appropriate service."""
        start_time = time.time()
        
        # Input validation
        if not path or not isinstance(path, str):
            return {'status': 400, 'error': 'Invalid path parameter'}
        
        if not method or method not in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS']:
            return {'status': 400, 'error': 'Invalid HTTP method'}
        
        # Sanitize path to prevent path traversal
        if '..' in path or path.startswith('//'):
            return {'status': 400, 'error': 'Invalid path format'}
        
        # Basic request size validation
        if body and isinstance(body, (str, bytes)) and len(str(body)) > 10 * 1024 * 1024:  # 10MB limit
            return {'status': 413, 'error': 'Request entity too large'}
        
        try:
            # Find matching route
            route = self._find_matching_route(path, method)
            if not route:
                return {
                    'status': 404,
                    'error': 'Route not found',
                    'path': path,
                    'method': method
                }
            
            # Check cache if enabled for this route
            if route.cache_ttl and method == 'GET':
                cached_response = await self._get_cached_response(path, query_params)
                if cached_response:
                    return cached_response
            
            # Get healthy endpoint for the service
            endpoint = await self._get_healthy_endpoint(route.service_name)
            if not endpoint:
                return {
                    'status': 503,
                    'error': 'Service unavailable',
                    'service': route.service_name
                }
            
            # Check circuit breaker
            if self.circuit_breaker_enabled:
                if not await self._check_circuit_breaker(route.service_name, endpoint):
                    return {
                        'status': 503,
                        'error': 'Circuit breaker open',
                        'service': route.service_name
                    }
            
            # Make request to service
            response = await self._make_service_request(
                endpoint, path, method, headers, body, query_params, route.timeout
            )
            
            # Update circuit breaker on success
            if self.circuit_breaker_enabled:
                await self._record_success(route.service_name, endpoint)
            
            # Cache response if enabled
            if route.cache_ttl and method == 'GET' and response.get('status', 500) < 400:
                await self._cache_response(path, query_params, response, route.cache_ttl)
            
            # Record response time and metrics
            response_time = time.time() - start_time
            endpoint.response_times.append(response_time)
            
            # Enhanced logging for monitoring
            logger.info(f"Request completed: {method} {path} -> {route.service_name} "
                       f"[{response.get('status', 'unknown')}] in {response_time:.3f}s")
            
            return response
            
        except Exception as e:
            logger.error(f"Error routing request {method} {path}: {e}")
            
            # Update circuit breaker on failure
            if self.circuit_breaker_enabled and 'route' in locals():
                await self._record_failure(route.service_name, endpoint)
            
            return {
                'status': 500,
                'error': 'Internal gateway error',
                'message': str(e)
            }
    
    def _find_matching_route(self, path: str, method: str) -> Optional[RouteConfig]:
        """Find route configuration matching the request."""
        for route in self.routes:
            if method in route.methods:
                # Simple pattern matching (could be enhanced with regex)
                if path.startswith(route.path_pattern.rstrip('*')):
                    return route
        return None
    
    async def _get_healthy_endpoint(self, service_name: str) -> Optional[ServiceEndpoint]:
        """Get a healthy endpoint using load balancing strategy."""
        with self.lock:
            if service_name not in self.services:
                return None
            
            endpoints = [ep for ep in self.services[service_name] if ep.is_healthy]
            if not endpoints:
                return None
            
            return self.load_balancer.select_endpoint(endpoints, service_name, self.service_counters)
    
    async def _make_service_request(self, endpoint: ServiceEndpoint, path: str, method: str,
                                  headers: Dict[str, str], body: Any, 
                                  query_params: Dict[str, str], timeout: float) -> Dict[str, Any]:
        """Make HTTP request to service endpoint."""
        url = urljoin(endpoint.url, path)
        
        request_headers = headers or {}
        if self.cors_enabled:
            request_headers.update({
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
                'Access-Control-Allow-Headers': 'Content-Type, Authorization'
            })
        
        try:
            async with self.http_session.request(
                method=method,
                url=url,
                headers=request_headers,
                json=body if isinstance(body, (dict, list)) else None,
                data=body if isinstance(body, (str, bytes)) else None,
                params=query_params,
                timeout=aiohttp.ClientTimeout(total=timeout)
            ) as response:
                
                response_data = {
                    'status': response.status,
                    'headers': dict(response.headers),
                }
                
                # Try to parse JSON response
                try:
                    response_data['data'] = await response.json()
                except:
                    response_data['data'] = await response.text()
                
                return response_data
                
        except asyncio.TimeoutError:
            raise Exception(f"Request timeout to {url}")
        except Exception as e:
            raise Exception(f"Request failed to {url}: {str(e)}")
    
    async def _check_circuit_breaker(self, service_name: str, endpoint: ServiceEndpoint) -> bool:
        """Check if circuit breaker allows the request."""
        endpoint_key = f"{service_name}:{endpoint.url}"
        circuit_state = self.circuit_states[endpoint_key]
        
        if circuit_state['state'] == 'closed':
            return True
        elif circuit_state['state'] == 'open':
            # Check if recovery timeout has passed
            if circuit_state['last_failure_time']:
                time_since_failure = datetime.now() - circuit_state['last_failure_time']
                if time_since_failure.total_seconds() > self.recovery_timeout:
                    circuit_state['state'] = 'half_open'
                    circuit_state['success_count'] = 0
                    return True
            return False
        elif circuit_state['state'] == 'half_open':
            return True
        
        return False
    
    async def _record_success(self, service_name: str, endpoint: ServiceEndpoint):
        """Record successful request for circuit breaker."""
        endpoint_key = f"{service_name}:{endpoint.url}"
        circuit_state = self.circuit_states[endpoint_key]
        
        if circuit_state['state'] == 'half_open':
            circuit_state['success_count'] += 1
            if circuit_state['success_count'] >= 3:  # Require 3 successes to close
                circuit_state['state'] = 'closed'
                circuit_state['failure_count'] = 0
        elif circuit_state['state'] == 'closed':
            circuit_state['failure_count'] = 0  # Reset failure count on success
    
    async def _record_failure(self, service_name: str, endpoint: ServiceEndpoint):
        """Record failed request for circuit breaker."""
        endpoint_key = f"{service_name}:{endpoint.url}"
        circuit_state = self.circuit_states[endpoint_key]
        
        circuit_state['failure_count'] += 1
        circuit_state['last_failure_time'] = datetime.now()
        
        if circuit_state['failure_count'] >= self.failure_threshold:
            circuit_state['state'] = 'open'
            logger.warning(f"Circuit breaker opened for {endpoint_key}")
    
    async def _get_cached_response(self, path: str, query_params: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """Get cached response if available and not expired."""
        cache_key = self._generate_cache_key(path, query_params)
        
        if cache_key in self.cache:
            entry = self.cache[cache_key]
            if datetime.now() - entry.timestamp < timedelta(seconds=entry.ttl):
                logger.debug(f"Cache hit for {cache_key}")
                return entry.data
            else:
                # Remove expired entry
                del self.cache[cache_key]
        
        return None
    
    async def _cache_response(self, path: str, query_params: Dict[str, str], 
                            response: Dict[str, Any], ttl: int):
        """Cache response data."""
        if len(self.cache) >= self.cache_max_size:
            # Remove oldest entries
            oldest_keys = sorted(self.cache.keys(), 
                               key=lambda k: self.cache[k].timestamp)[:10]
            for key in oldest_keys:
                del self.cache[key]
        
        cache_key = self._generate_cache_key(path, query_params)
        self.cache[cache_key] = CacheEntry(
            key=cache_key,
            data=response,
            timestamp=datetime.now(),
            ttl=ttl,
            headers=response.get('headers', {})
        )
        
        logger.debug(f"Cached response for {cache_key}")
    
    def _generate_cache_key(self, path: str, query_params: Dict[str, str]) -> str:
        """Generate cache key from path and query parameters."""
        # Normalize path and sort query parameters for consistent caching
        normalized_path = path.rstrip('/').lower()
        sorted_params = json.dumps(query_params or {}, sort_keys=True, separators=(',', ':'))
        key_data = f"{normalized_path}:{sorted_params}"
        return hashlib.sha256(key_data.encode()).hexdigest()[:32]  # Use SHA256 and truncate
    
    async def _health_check_loop(self):
        """Background task for health checking services."""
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
        for service_name, endpoints in self.services.items():
            for endpoint in endpoints:
                try:
                    health_url = urljoin(endpoint.url, endpoint.health_check_path)
                    
                    async with self.http_session.get(
                        health_url,
                        timeout=aiohttp.ClientTimeout(total=5.0)
                    ) as response:
                        endpoint.is_healthy = response.status == 200
                        endpoint.last_health_check = datetime.now()
                        
                        if not endpoint.is_healthy:
                            logger.warning(f"Health check failed for {endpoint.url}: {response.status}")
                        
                except Exception as e:
                    endpoint.is_healthy = False
                    endpoint.last_health_check = datetime.now()
                    logger.warning(f"Health check error for {endpoint.url}: {e}")
    
    async def _cache_cleanup_loop(self):
        """Background task for cleaning up expired cache entries."""
        while self.running:
            try:
                current_time = datetime.now()
                expired_keys = []
                
                for key, entry in self.cache.items():
                    if current_time - entry.timestamp > timedelta(seconds=entry.ttl):
                        expired_keys.append(key)
                
                for key in expired_keys:
                    del self.cache[key]
                
                if expired_keys:
                    logger.debug(f"Cleaned up {len(expired_keys)} expired cache entries")
                
                await asyncio.sleep(300)  # Clean up every 5 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cache cleanup loop: {e}")
                await asyncio.sleep(60)
    
    async def get_service_status(self) -> Dict[str, Any]:
        """Get status of all registered services."""
        status = {}
        
        for service_name, endpoints in self.services.items():
            healthy_count = sum(1 for ep in endpoints if ep.is_healthy)
            total_count = len(endpoints)
            
            avg_response_times = {}
            for ep in endpoints:
                if ep.response_times:
                    avg_response_times[ep.url] = sum(ep.response_times) / len(ep.response_times)
            
            status[service_name] = {
                'healthy_endpoints': healthy_count,
                'total_endpoints': total_count,
                'health_ratio': healthy_count / total_count if total_count > 0 else 0,
                'average_response_times': avg_response_times,
                'circuit_breaker_states': {
                    f"{service_name}:{ep.url}": self.circuit_states.get(f"{service_name}:{ep.url}", {})
                    for ep in endpoints
                }
            }
        
        return status
    
    async def clear_cache(self, pattern: Optional[str] = None):
        """Clear cache entries, optionally matching a pattern."""
        if pattern is None:
            self.cache.clear()
            logger.info("Cleared all cache entries")
        else:
            cleared_keys = []
            for key in list(self.cache.keys()):
                if pattern in key:
                    del self.cache[key]
                    cleared_keys.append(key)
            logger.info(f"Cleared {len(cleared_keys)} cache entries matching pattern: {pattern}")
    
    async def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            'total_entries': len(self.cache),
            'max_size': self.cache_max_size,
            'utilization': len(self.cache) / self.cache_max_size if self.cache_max_size > 0 else 0,
            'entries_by_age': {
                'under_1min': len([e for e in self.cache.values() 
                                 if (datetime.now() - e.timestamp).total_seconds() < 60]),
                'under_5min': len([e for e in self.cache.values() 
                                 if (datetime.now() - e.timestamp).total_seconds() < 300]),
                'under_1hour': len([e for e in self.cache.values() 
                                  if (datetime.now() - e.timestamp).total_seconds() < 3600])
            }
        }