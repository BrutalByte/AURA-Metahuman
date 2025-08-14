"""Main entry point for Docker MCP Integration Service."""

import asyncio
import logging
import signal
import sys
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional

import structlog
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import get_settings
from api.routes import router as api_router
from core.service_manager import ServiceManager
from grpc_server import serve as grpc_serve # Import gRPC server function


# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


class DockerMCPIntegrationService:
    """Main service class for Docker MCP Integration."""
    
    def __init__(self):
        self.settings = get_settings()
        self.service_manager: Optional[ServiceManager] = None
        self.app: Optional[FastAPI] = None
        self._shutdown_event = asyncio.Event()
        self._grpc_server_task: Optional[asyncio.Task] = None # To hold the gRPC server task
    
    async def initialize(self) -> None:
        """Initialize the service."""
        logger.info("Initializing Docker MCP Integration Service", 
                   service_name=self.settings.service_name,
                   port=self.settings.service_port)
        
        # Initialize service manager
        self.service_manager = ServiceManager(self.settings)
        await self.service_manager.initialize()
        
        # Create FastAPI app
        self.app = self.create_app()
        
        logger.info("Service initialization completed")
    
    def create_app(self) -> FastAPI:
        """Create FastAPI application."""
        
        @asynccontextmanager
        async def lifespan(app: FastAPI):
            """Application lifespan manager."""
            # Startup
            logger.info("Starting Docker MCP Integration Service")
            if self.service_manager:
                await self.service_manager.start()
            
            # Start gRPC server as a background task
            self._grpc_server_task = asyncio.create_task(
                grpc_serve(self.service_manager, self.settings.grpc_port) # Assuming grpc_port in settings
            )
            logger.info("gRPC server background task started")

            yield
            # Shutdown
            logger.info("Shutting down Docker MCP Integration Service")
            if self._grpc_server_task:
                self._grpc_server_task.cancel()
                try:
                    await self._grpc_server_task
                except asyncio.CancelledError:
                    logger.info("gRPC server task cancelled")
            if self.service_manager:
                await self.service_manager.stop()
        
        app = FastAPI(
            title="Docker MCP Integration Service",
            description="Integration service for Docker Desktop's MCP Server",
            version="1.0.0",
            lifespan=lifespan
        )
        
        # Add CORS middleware
        allowed_origins = ["*"] if self.settings.debug else [
            self.settings.aura_web_server_url,
            "http://localhost:3000",
            "http://localhost:8090"
        ]
        
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["*"],
        )
        
        # Set service manager in app state for dependency injection
        app.state.service_manager = self.service_manager
        
        # Add routes
        app.include_router(api_router, prefix="/v1")
        
        # Health check endpoint
        @app.get("/health")
        async def health_check():
            """Health check endpoint."""
            if not self.service_manager:
                raise HTTPException(status_code=503, detail="Service not initialized")
            
            health_status = await self.service_manager.health_check()
            
            if not health_status.get("overall", False):
                raise HTTPException(status_code=503, detail="Service unhealthy")
            
            return {
                "status": "healthy",
                "service": self.settings.service_name,
                "version": "1.0.0",
                "components": health_status
            }
        
        # Metrics endpoint
        @app.get("/metrics")
        async def metrics():
            """Metrics endpoint for monitoring."""
            if not self.service_manager:
                return {"error": "Service not initialized"}
            
            return await self.service_manager.get_metrics()
        
        # Status endpoint
        @app.get("/status")
        async def status():
            """Detailed status endpoint."""
            if not self.service_manager:
                return {"error": "Service not initialized"}
            
            return await self.service_manager.get_status()
        
        # Error handlers
        @app.exception_handler(Exception)
        async def global_exception_handler(request, exc):
            logger.error("Unhandled exception", 
                        path=request.url.path,
                        method=request.method,
                        error=str(exc),
                        exc_info=True)
            return JSONResponse(
                status_code=500,
                content={"error": "Internal server error", "detail": str(exc)}
            )
        
        return app
    
    async def run(self) -> None:
        """Run the service."""
        await self.initialize()
        
        # Set up signal handlers
        def signal_handler(signum, frame):
            logger.info("Received shutdown signal", signal=signum)
            self._shutdown_event.set()
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Configure uvicorn
        config = uvicorn.Config(
            app=self.app,
            host=self.settings.host,
            port=self.settings.service_port,
            log_level=self.settings.monitoring.log_level.lower(),
            access_log=True,
            loop="asyncio"
        )
        
        server = uvicorn.Server(config)
        
        # Run server with graceful shutdown
        try:
            await server.serve()
        except Exception as e:
            logger.error("Server error", error=str(e), exc_info=True)
            raise
        finally:
            logger.info("Service stopped")


async def main():
    """Main entry point."""
    service = DockerMCPIntegrationService()
    try:
        await service.run()
    except KeyboardInterrupt:
        logger.info("Service interrupted by user")
    except Exception as e:
        logger.error("Service failed", error=str(e), exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())