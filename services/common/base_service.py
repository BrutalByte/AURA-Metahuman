#!/usr/bin/env python3
"""
Base service class for AURA microservices.
Provides common functionality for service initialization, health checks, and lifecycle management.
"""

import asyncio
import logging
import os
import signal
import time
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from concurrent import futures

import grpc
from fastapi import FastAPI, Request, Response
from fastapi.middleware.base import BaseHTTPMiddleware

from .proto_utils import setup_proto_path, validate_proto_imports
from .error_handling import ErrorHandler, ServiceError, create_http_error_response
from .health_check import HealthChecker, ComponentHealth


class RequestMetricsMiddleware(BaseHTTPMiddleware):
    """Middleware to track request metrics for health monitoring."""
    
    def __init__(self, app, health_checker: HealthChecker):
        super().__init__(app)
        self.health_checker = health_checker
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        try:
            response = await call_next(request)
            response_time = (time.time() - start_time) * 1000
            
            # Record metrics
            is_error = response.status_code >= 400
            self.health_checker.record_request(response_time, is_error)
            
            return response
            
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            self.health_checker.record_request(response_time, is_error=True)
            raise


class BaseService(ABC):
    """Base class for AURA microservices."""
    
    def __init__(
        self,
        service_name: str,
        version: str = "1.0.0",
        http_port: Optional[int] = None,
        grpc_port: Optional[int] = None,
        required_proto_modules: Optional[List[str]] = None
    ):
        self.service_name = service_name
        self.version = version
        self.http_port = http_port
        self.grpc_port = grpc_port
        self.required_proto_modules = required_proto_modules or []
        
        # Initialize logging
        self.logger = logging.getLogger(service_name)
        
        # Initialize error handling
        self.error_handler = ErrorHandler(service_name, self.logger)
        
        # Initialize health checking
        self.health_checker = HealthChecker(service_name, version)
        
        # FastAPI app
        self.app = FastAPI(
            title=f"AURA {service_name.title()}",
            version=version,
            description=f"AURA {service_name} microservice"
        )
        
        # Add metrics middleware
        self.app.add_middleware(RequestMetricsMiddleware, health_checker=self.health_checker)
        
        # gRPC server
        self.grpc_server: Optional[grpc.aio.Server] = None
        
        # Service state
        self._initialized = False
        self._running = False
        
        # Setup signal handlers for graceful shutdown
        self._setup_signal_handlers()
        
        # Setup proto imports
        self._setup_proto_imports()
        
        # Register standard endpoints
        self._register_standard_endpoints()
    
    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            self.logger.info(f"Received signal {signum}, initiating graceful shutdown...")
            asyncio.create_task(self.stop())
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def _setup_proto_imports(self):
        """Setup proto imports with validation."""
        try:
            proto_path = setup_proto_path()
            self.logger.info(f"Proto path setup successful: {proto_path}")
            
            if self.required_proto_modules:
                validate_proto_imports(self.required_proto_modules)
                self.logger.info(f"Proto modules validated: {self.required_proto_modules}")
                
        except ImportError as e:
            self.logger.error(f"Proto setup failed: {e}")
            raise ServiceError(
                message=f"Failed to setup proto imports: {e}",
                category=ErrorCategory.CONFIGURATION,
                severity=ErrorSeverity.CRITICAL
            )
    
    def _register_standard_endpoints(self):
        """Register standard service endpoints."""
        
        @self.app.get("/health")
        async def health_check():
            """Enhanced health check endpoint."""
            try:
                health_data = await self.health_checker.check_health()
                status_code = 200 if health_data["status"] == "healthy" else 503
                return Response(
                    content=json.dumps(health_data),
                    status_code=status_code,
                    media_type="application/json"
                )
            except Exception as e:
                error = self.error_handler.handle_error(e, "health_check")
                return create_http_error_response(error)
        
        @self.app.get("/metrics")
        async def metrics():
            """Prometheus-compatible metrics endpoint."""
            try:
                health_data = await self.health_checker.check_health()
                metrics_data = health_data.get("metrics", {})
                
                # Convert to Prometheus format
                prometheus_metrics = []
                prometheus_metrics.append(f"# HELP {self.service_name}_uptime_seconds Service uptime in seconds")
                prometheus_metrics.append(f"# TYPE {self.service_name}_uptime_seconds counter")
                prometheus_metrics.append(f"{self.service_name}_uptime_seconds {metrics_data.get('uptime_seconds', 0)}")
                
                prometheus_metrics.append(f"# HELP {self.service_name}_requests_total Total number of requests")
                prometheus_metrics.append(f"# TYPE {self.service_name}_requests_total counter")
                prometheus_metrics.append(f"{self.service_name}_requests_total {metrics_data.get('requests', {}).get('total', 0)}")
                
                prometheus_metrics.append(f"# HELP {self.service_name}_errors_total Total number of errors")
                prometheus_metrics.append(f"# TYPE {self.service_name}_errors_total counter")
                prometheus_metrics.append(f"{self.service_name}_errors_total {metrics_data.get('requests', {}).get('errors', 0)}")
                
                return Response(
                    content="\n".join(prometheus_metrics),
                    media_type="text/plain"
                )
            except Exception as e:
                error = self.error_handler.handle_error(e, "metrics")
                return create_http_error_response(error)
        
        @self.app.get("/info")
        async def service_info():
            """Service information endpoint."""
            return {
                "service": self.service_name,
                "version": self.version,
                "status": "running" if self._running else "stopped",
                "initialized": self._initialized,
                "ports": {
                    "http": self.http_port,
                    "grpc": self.grpc_port
                }
            }
    
    @abstractmethod
    async def initialize_service(self) -> bool:
        """
        Initialize service-specific components.
        
        Returns:
            bool: True if initialization successful
        """
        pass
    
    @abstractmethod
    async def cleanup_service(self):
        """Cleanup service-specific resources."""
        pass
    
    @abstractmethod
    def create_grpc_servicer(self) -> Optional[Any]:
        """
        Create gRPC servicer instance.
        
        Returns:
            gRPC servicer instance or None if no gRPC service
        """
        pass
    
    @abstractmethod
    def add_grpc_servicer_to_server(self, servicer: Any, server: grpc.aio.Server):
        """Add gRPC servicer to server."""
        pass
    
    async def start(self) -> bool:
        """Start the service with proper initialization."""
        if self._running:
            self.logger.warning("Service is already running")
            return True
        
        try:
            self.logger.info(f"Starting {self.service_name} service...")
            
            # Initialize service-specific components
            if not await self.initialize_service():
                raise ServiceError(
                    message="Service initialization failed",
                    category=ErrorCategory.INTERNAL,
                    severity=ErrorSeverity.CRITICAL
                )
            
            self._initialized = True
            
            # Start gRPC server if configured
            if self.grpc_port:
                await self._start_grpc_server()
            
            self._running = True
            self.logger.info(f"{self.service_name} service started successfully")
            return True
            
        except Exception as e:
            error = self.error_handler.handle_error(e, "service_start")
            self.logger.critical(f"Failed to start service: {error.message}")
            return False
    
    async def stop(self):
        """Stop the service gracefully."""
        if not self._running:
            return
        
        self.logger.info(f"Stopping {self.service_name} service...")
        self._running = False
        
        try:
            # Stop gRPC server
            if self.grpc_server:
                await self.grpc_server.stop(grace=5.0)
                self.logger.info("gRPC server stopped")
            
            # Cleanup service-specific resources
            await self.cleanup_service()
            
            self.logger.info(f"{self.service_name} service stopped successfully")
            
        except Exception as e:
            error = self.error_handler.handle_error(e, "service_stop")
            self.logger.error(f"Error during service shutdown: {error.message}")
    
    async def _start_grpc_server(self):
        """Start gRPC server if servicer is available."""
        servicer = self.create_grpc_servicer()
        if not servicer:
            self.logger.info("No gRPC servicer provided, skipping gRPC server")
            return
        
        self.grpc_server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
        self.add_grpc_servicer_to_server(servicer, self.grpc_server)
        
        listen_addr = f'[::]:{self.grpc_port}'
        self.grpc_server.add_insecure_port(listen_addr)
        
        await self.grpc_server.start()
        self.logger.info(f"gRPC server started on port {self.grpc_port}")
    
    def register_health_checker(self, component_name: str, checker):
        """Register a component health checker."""
        self.health_checker.register_component_checker(component_name, checker)
    
    @property
    def is_running(self) -> bool:
        """Check if service is running."""
        return self._running
    
    @property
    def is_initialized(self) -> bool:
        """Check if service is initialized."""
        return self._initialized