"""
AURA Service Template
Template showing how to integrate structured logging and error handling into services
"""

import asyncio
import os
from typing import Optional, Dict, Any
from fastapi import FastAPI, HTTPException
from contextlib import asynccontextmanager

from .structured_logging import get_logger, CorrelationContext, with_correlation_context
from .error_handler import handle_error, ErrorSeverity, ErrorCategory, handle_exceptions
from .middleware import setup_middleware

class AuraServiceBase:
    """Base class for AURA services with structured logging and error handling"""
    
    def __init__(
        self, 
        service_name: str,
        port: int,
        grpc_port: Optional[int] = None,
        enable_detailed_logging: bool = False
    ):
        self.service_name = service_name
        self.port = port
        self.grpc_port = grpc_port
        self.enable_detailed_logging = enable_detailed_logging
        
        # Initialize structured logger
        self.logger = get_logger(service_name)
        
        # Service state
        self.is_healthy = False
        self.startup_time = None
        self.shutdown_time = None
        
        # Initialize FastAPI app
        self.app = self._create_app()
        
        # Setup middleware
        setup_middleware(self.app, service_name, enable_detailed_logging)
        
        self.logger.info(f"Service {service_name} initialized")
    
    def _create_app(self) -> FastAPI:
        """Create FastAPI application with lifecycle management"""
        
        @asynccontextmanager
        async def lifespan(app: FastAPI):
            # Startup
            await self.startup()
            yield
            # Shutdown
            await self.shutdown()
        
        app = FastAPI(
            title=f"AURA {self.service_name.title()} Service",
            description=f"AURA {self.service_name} microservice",
            version="1.0.0",
            lifespan=lifespan
        )
        
        # Add health check endpoints
        self._add_health_endpoints(app)
        
        return app
    
    def _add_health_endpoints(self, app: FastAPI):
        """Add standard health check endpoints"""
        
        @app.get("/health")
        async def health_check():
            """Basic health check"""
            return {
                "status": "healthy" if self.is_healthy else "unhealthy",
                "service": self.service_name,
                "timestamp": self.startup_time.isoformat() if self.startup_time else None
            }
        
        @app.get("/health/ready")
        async def readiness_check():
            """Readiness check for Kubernetes"""
            if not self.is_healthy:
                raise HTTPException(status_code=503, detail="Service not ready")
            
            return {
                "ready": True,
                "service": self.service_name
            }
        
        @app.get("/health/live")
        async def liveness_check():
            """Liveness check for Kubernetes"""
            return {
                "alive": True,
                "service": self.service_name
            }
        
        @app.get("/metrics")
        async def get_metrics():
            """Get service metrics"""
            return await self.get_service_metrics()
    
    async def startup(self):
        """Service startup logic"""
        import time
        from datetime import datetime
        
        self.startup_time = datetime.utcnow()
        
        self.logger.info(
            f"Starting {self.service_name} service",
            port=self.port,
            grpc_port=self.grpc_port
        )
        
        try:
            # Initialize service-specific components
            await self.initialize_service()
            
            self.is_healthy = True
            
            self.logger.info(
                f"Service {self.service_name} started successfully",
                startup_time=self.startup_time.isoformat()
            )
            
        except Exception as e:
            error = handle_error(
                exception=e,
                severity=ErrorSeverity.CRITICAL,
                category=ErrorCategory.SERVICE,
                service=self.service_name,
                auto_recover=False
            )
            
            self.logger.critical(
                f"Failed to start service {self.service_name}",
                error_id=error.error_id
            )
            
            raise
    
    async def shutdown(self):
        """Service shutdown logic"""
        from datetime import datetime
        
        self.shutdown_time = datetime.utcnow()
        
        self.logger.info(f"Shutting down {self.service_name} service")
        
        try:
            # Cleanup service-specific components
            await self.cleanup_service()
            
            self.is_healthy = False
            
            self.logger.info(
                f"Service {self.service_name} shut down successfully",
                shutdown_time=self.shutdown_time.isoformat()
            )
            
        except Exception as e:
            error = handle_error(
                exception=e,
                severity=ErrorSeverity.HIGH,
                category=ErrorCategory.SERVICE,
                service=self.service_name
            )
            
            self.logger.error(
                f"Error during service shutdown",
                error_id=error.error_id
            )
    
    async def initialize_service(self):
        """Override this method to implement service-specific initialization"""
        pass
    
    async def cleanup_service(self):
        """Override this method to implement service-specific cleanup"""
        pass
    
    async def get_service_metrics(self) -> Dict[str, Any]:
        """Get service-specific metrics"""
        uptime = None
        if self.startup_time:
            from datetime import datetime
            uptime = (datetime.utcnow() - self.startup_time).total_seconds()
        
        # Get logging statistics
        log_stats = self.logger.get_stats()
        
        return {
            "service": self.service_name,
            "healthy": self.is_healthy,
            "uptime_seconds": uptime,
            "startup_time": self.startup_time.isoformat() if self.startup_time else None,
            "logging_stats": log_stats
        }
    
    @handle_exceptions(
        severity=ErrorSeverity.MEDIUM,
        category=ErrorCategory.SERVICE,
        auto_recover=True
    )
    async def safe_operation(self, operation_name: str, operation_func, *args, **kwargs):
        """Safely execute an operation with error handling and logging"""
        
        self.logger.info(f"Starting operation: {operation_name}")
        
        try:
            result = await operation_func(*args, **kwargs)
            
            self.logger.info(
                f"Operation completed successfully: {operation_name}",
                operation=operation_name
            )
            
            return result
            
        except Exception as e:
            self.logger.error(
                f"Operation failed: {operation_name}",
                operation=operation_name,
                error=str(e)
            )
            raise
    
    def run(self):
        """Run the service"""
        import uvicorn
        
        self.logger.info(
            f"Starting HTTP server for {self.service_name}",
            host="0.0.0.0",
            port=self.port
        )
        
        uvicorn.run(
            self.app,
            host="0.0.0.0",
            port=self.port,
            log_config=None  # Use our structured logging instead
        )

# Example service implementation
class ExampleService(AuraServiceBase):
    """Example service showing how to use the base class"""
    
    def __init__(self):
        super().__init__(
            service_name="example_service",
            port=8080,
            grpc_port=50051,
            enable_detailed_logging=True
        )
        
        # Add service-specific endpoints
        self._add_service_endpoints()
    
    def _add_service_endpoints(self):
        """Add service-specific endpoints"""
        
        @self.app.post("/process")
        @with_correlation_context()
        async def process_request(data: Dict[str, Any]):
            """Example endpoint with correlation context"""
            
            self.logger.info(
                "Processing request",
                data_keys=list(data.keys()),
                data_size=len(str(data))
            )
            
            # Simulate processing
            await asyncio.sleep(0.1)
            
            result = {"processed": True, "input_keys": list(data.keys())}
            
            self.logger.info(
                "Request processed successfully",
                result_keys=list(result.keys())
            )
            
            return result
        
        @self.app.get("/error-example")
        async def error_example():
            """Example endpoint that demonstrates error handling"""
            
            # This will be caught by the error handling system
            raise ValueError("This is an example error")
    
    async def initialize_service(self):
        """Initialize example service components"""
        self.logger.info("Initializing example service components")
        
        # Simulate initialization
        await asyncio.sleep(0.5)
        
        self.logger.info("Example service components initialized")
    
    async def cleanup_service(self):
        """Cleanup example service components"""
        self.logger.info("Cleaning up example service components")
        
        # Simulate cleanup
        await asyncio.sleep(0.1)
        
        self.logger.info("Example service components cleaned up")

# Usage example
if __name__ == "__main__":
    service = ExampleService()
    service.run()