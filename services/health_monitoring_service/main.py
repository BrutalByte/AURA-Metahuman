#!/usr/bin/env python3
"""
AURA Health Monitoring Service

Main entry point for the health monitoring and auto-recovery system.
Provides continuous monitoring of all AURA services with intelligent recovery.
"""

import asyncio
import logging
import os
import signal
import sys
from contextlib import asynccontextmanager
from typing import Dict, Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# Import structured logging and error handling
sys.path.append(os.path.join(os.path.dirname(__file__), '../../'))
from core_modules.service_integration import get_service_integration, create_fastapi_middleware

from core.health_monitor import HealthMonitorService
from core.recovery_engine import RecoveryEngine
from core.distributed_coordinator import DistributedCoordinator
from core.metrics_collector import MetricsCollector
from core.config_manager import ConfigurationManager
from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.dependency_visualizer import DependencyVisualizer
from core.dependency_config_manager import DependencyConfigManager
from core.predictive_analysis_engine import PredictiveAnalysisEngine
from core.simulation_engine import SimulationEngine
from core.adaptive_learning_module import AdaptiveLearningModule
from api.routes import router as api_router, set_service_references
from api.dependency_routes import router as dependency_router, set_dependency_service_references
from api.websocket_manager import WebSocketManager

# Initialize service integration with structured logging and error handling
service_integration = get_service_integration("health_monitoring_service")
logger = service_integration.get_logger()

# Global service instances
health_monitor: HealthMonitorService = None
recovery_engine: RecoveryEngine = None
distributed_coordinator: DistributedCoordinator = None
metrics_collector: MetricsCollector = None
config_manager: ConfigurationManager = None
websocket_manager: WebSocketManager = None

# Enhanced dependency management services
enhanced_dependency_manager: EnhancedDependencyManager = None
dependency_visualizer: DependencyVisualizer = None
dependency_config_manager: DependencyConfigManager = None
predictive_analysis_engine: PredictiveAnalysisEngine = None
simulation_engine: SimulationEngine = None
adaptive_learning_module: AdaptiveLearningModule = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown."""
    global health_monitor, recovery_engine, distributed_coordinator
    global metrics_collector, config_manager, websocket_manager
    global enhanced_dependency_manager, dependency_visualizer, dependency_config_manager
    global predictive_analysis_engine, simulation_engine, adaptive_learning_module
    
    # Log service startup with structured logging
    service_integration.log_service_start(
        version="1.0.0",
        port=int(os.getenv("HEALTH_MONITORING_SERVICE_PORT", "8097"))
    )
    
    try:
        # Initialize configuration manager
        config_manager = ConfigurationManager()
        await config_manager.initialize()
        
        # Initialize metrics collector
        metrics_collector = MetricsCollector(config_manager)
        await metrics_collector.initialize()
        
        # Initialize WebSocket manager
        websocket_manager = WebSocketManager()
        
        # Initialize distributed coordinator
        distributed_coordinator = DistributedCoordinator(config_manager)
        await distributed_coordinator.initialize()
        
        # Initialize recovery engine
        recovery_engine = RecoveryEngine(config_manager, distributed_coordinator)
        await recovery_engine.initialize()
        
        # Initialize health monitor
        health_monitor = HealthMonitorService(
            config_manager, 
            recovery_engine, 
            metrics_collector,
            websocket_manager
        )
        await health_monitor.initialize()
        
        # Initialize enhanced dependency management services
        enhanced_dependency_manager = EnhancedDependencyManager(health_monitor.service_registry)
        await enhanced_dependency_manager.initialize()
        
        dependency_visualizer = DependencyVisualizer(enhanced_dependency_manager)
        
        dependency_config_manager = DependencyConfigManager(enhanced_dependency_manager, config_manager)
        await dependency_config_manager.initialize()
        
        predictive_analysis_engine = PredictiveAnalysisEngine(enhanced_dependency_manager, metrics_collector)
        await predictive_analysis_engine.initialize()
        
        simulation_engine = SimulationEngine(enhanced_dependency_manager)
        await simulation_engine.initialize()
        
        adaptive_learning_module = AdaptiveLearningModule(enhanced_dependency_manager, metrics_collector)
        await adaptive_learning_module.initialize()
        
        # Set service references for API routes
        set_service_references(
            health_monitor, 
            recovery_engine, 
            distributed_coordinator, 
            metrics_collector, 
            config_manager
        )
        
        # Set dependency service references for dependency API routes
        set_dependency_service_references(
            enhanced_dependency_manager,
            dependency_visualizer,
            dependency_config_manager,
            predictive_analysis_engine,
            simulation_engine,
            adaptive_learning_module
        )
        
        # Start monitoring
        await health_monitor.start_monitoring()
        
        logger.info("Health Monitoring Service started successfully")
        
        yield
        
    except Exception as e:
        # Use structured error handling
        service_integration.handle_service_error(
            exception=e,
            severity="critical",
            category="service",
            event="service_startup_failed"
        )
        raise
    finally:
        # Log service shutdown with structured logging
        service_integration.log_service_stop(reason="normal_shutdown")
        
        # Shutdown services in reverse order
        if health_monitor:
            await health_monitor.shutdown()
        if recovery_engine:
            await recovery_engine.shutdown()
        if distributed_coordinator:
            await distributed_coordinator.shutdown()
        if metrics_collector:
            await metrics_collector.shutdown()
        if config_manager:
            await config_manager.shutdown()
        
        # Note: Enhanced dependency services don't have explicit shutdown methods
        # as they are stateless or manage their own cleanup
            
        logger.info("Health Monitoring Service shutdown complete")


# Create FastAPI application
app = FastAPI(
    title="AURA Health Monitoring Service",
    description="Comprehensive health monitoring and auto-recovery for AURA microservices",
    version="1.0.0",
    lifespan=lifespan
)

# Add correlation middleware for request tracking
CorrelationMiddleware, _ = create_fastapi_middleware("health_monitoring_service")
app.add_middleware(CorrelationMiddleware)

# Add CORS middleware
allowed_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:8090").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(api_router, prefix="/api/v1")
app.include_router(dependency_router, prefix="/api/v1")


@app.get("/health")
@service_integration.service_endpoint(auto_error_handling=True)
async def health_check():
    """Health check endpoint for the monitoring service itself."""
    logger.info("Health check requested")
    
    return {
        "status": "healthy",
        "service": "health_monitoring_service",
        "timestamp": asyncio.get_event_loop().time(),
        "details": "Health monitoring service is operational"
    }


@app.websocket("/ws/health")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time health status updates."""
    if not websocket_manager:
        await websocket.close(code=1011, reason="Service not ready")
        return
        
    client_id = None
    try:
        client_id = await websocket_manager.connect(websocket)
        
        while True:
            # Keep connection alive and handle client messages
            data = await websocket.receive_text()
            logger.debug(f"Received WebSocket message from {client_id}: {data}")
            
    except WebSocketDisconnect:
        if client_id:
            websocket_manager.disconnect(client_id)
    except Exception as e:
        logger.error(f"WebSocket error for client {client_id}: {e}")
        if client_id:
            websocket_manager.disconnect(client_id)


def signal_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    logger.info(f"Received signal {signum}, initiating graceful shutdown...")
    sys.exit(0)


def main():
    """Main entry point."""
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Get configuration from environment
    host = os.getenv("HEALTH_MONITOR_HOST", "0.0.0.0")
    port = int(os.getenv("HEALTH_MONITOR_PORT", "8097"))
    log_level = os.getenv("LOG_LEVEL", "info").lower()
    
    logger.info(f"Starting Health Monitoring Service on {host}:{port}")
    
    # Start the server
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        log_level=log_level,
        reload=False,  # Disable reload in production
        access_log=True
    )


if __name__ == "__main__":
    main()