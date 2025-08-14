#!/usr/bin/env python3
"""
Example service demonstrating comprehensive error recovery integration
"""

import asyncio
import sys
import os
from typing import Dict, Any
from fastapi import FastAPI, HTTPException

# Add core modules to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../'))

from core_modules.service_integration import get_service_integration
from core_modules.recovery_system import (
    get_recovery_system,
    RetryConfig,
    RetryStrategy,
    RecoveryWorkflow,
    register_recovery_workflow,
    add_alert_handler
)
from core_modules.error_handler import ErrorSeverity, ErrorCategory

class ExampleService:
    """Example service with comprehensive error recovery"""
    
    def __init__(self, service_name: str = "example_service"):
        self.service_name = service_name
        self.integration = get_service_integration(service_name)
        self.logger = self.integration.get_logger()
        self.recovery_system = get_recovery_system()
        
        # Setup custom recovery workflows
        self._setup_custom_recovery_workflows()
        
        # Setup custom alert handlers
        self._setup_custom_alert_handlers()
        
        # Service state
        self.database_connected = True
        self.external_api_available = True
        self.cache_healthy = True
    
    def _setup_custom_recovery_workflows(self):
        """Setup service-specific recovery workflows"""
        
        # Database connection recovery workflow
        async def reconnect_database(error, recovery_data):
            """Attempt to reconnect to database"""
            self.logger.info("Attempting database reconnection")
            
            # Simulate database reconnection
            await asyncio.sleep(1.0)
            
            # Simulate success/failure
            import random
            success = random.choice([True, False])
            
            if success:
                self.database_connected = True
                recovery_data["database_reconnected"] = True
                self.logger.info("Database reconnection successful")
            else:
                recovery_data["database_reconnection_failed"] = True
                self.logger.warning("Database reconnection failed")
            
            return success
        
        async def switch_to_read_replica(error, recovery_data):
            """Switch to read-only database replica"""
            self.logger.info("Switching to read replica")
            recovery_data["using_read_replica"] = True
            return True  # This usually succeeds
        
        database_recovery_workflow = RecoveryWorkflow(
            workflow_id="example_service_database_recovery",
            name="Example Service Database Recovery",
            description="Recover from database connection failures in example service",
            error_patterns=[
                {"service_patterns": ["example_service"], "exception_types": ["DatabaseError", "ConnectionError"]},
                {"category": ErrorCategory.SERVICE, "message_patterns": ["database", "connection"]}
            ],
            recovery_steps=[reconnect_database, switch_to_read_replica],
            retry_config=RetryConfig(
                max_attempts=3,
                strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
                base_delay=2.0,
                max_delay=30.0
            ),
            priority=3
        )
        
        register_recovery_workflow(database_recovery_workflow)
        
        # External API recovery workflow
        async def retry_external_api(error, recovery_data):
            """Retry external API call with different endpoint"""
            self.logger.info("Retrying external API call")
            
            # Simulate API retry
            await asyncio.sleep(0.5)
            
            import random
            success = random.choice([True, False])
            
            if success:
                self.external_api_available = True
                recovery_data["external_api_recovered"] = True
                self.logger.info("External API call successful")
            else:
                recovery_data["external_api_retry_failed"] = True
                self.logger.warning("External API retry failed")
            
            return success
        
        async def use_cached_data(error, recovery_data):
            """Use cached data when external API is unavailable"""
            self.logger.info("Using cached data as fallback")
            recovery_data["using_cached_data"] = True
            return True
        
        api_recovery_workflow = RecoveryWorkflow(
            workflow_id="example_service_api_recovery",
            name="Example Service API Recovery",
            description="Recover from external API failures",
            error_patterns=[
                {"service_patterns": ["example_service"], "exception_types": ["HTTPError", "TimeoutError"]},
                {"category": ErrorCategory.NETWORK}
            ],
            recovery_steps=[retry_external_api, use_cached_data],
            retry_config=RetryConfig(
                max_attempts=2,
                strategy=RetryStrategy.FIXED_DELAY,
                base_delay=1.0
            ),
            priority=2
        )
        
        register_recovery_workflow(api_recovery_workflow)
    
    def _setup_custom_alert_handlers(self):
        """Setup custom alert handlers"""
        
        async def slack_alert_handler(alert_data: Dict[str, Any]):
            """Send alert to Slack (simulated)"""
            self.logger.critical("SLACK ALERT", 
                               alert_type=alert_data["alert_type"],
                               severity=alert_data["severity"],
                               error_count=alert_data["error_count"])
            
            # In a real implementation, this would send to Slack
            print(f"🚨 SLACK ALERT: {alert_data['alert_type']} - {alert_data['error_count']} {alert_data['severity']} errors")
        
        def email_alert_handler(alert_data: Dict[str, Any]):
            """Send alert via email (simulated)"""
            # In a real implementation, this would send an email
            print(f"📧 EMAIL ALERT: {alert_data['alert_type']} - {alert_data['error_count']} {alert_data['severity']} errors")
        
        add_alert_handler(slack_alert_handler)
        add_alert_handler(email_alert_handler)
    
    async def start(self):
        """Start the service"""
        self.integration.log_service_start(version="1.0.0", port=8080)
        self.logger.info("Example service started with comprehensive error recovery")
    
    async def stop(self):
        """Stop the service"""
        self.integration.log_service_stop(reason="normal_shutdown")
    
    # Service endpoints with different retry configurations
    
    @get_service_integration("example_service").service_endpoint(
        retry_config=RetryConfig(
            max_attempts=3,
            strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
            base_delay=1.0
        )
    )
    async def get_user_data(self, user_id: str) -> Dict[str, Any]:
        """Get user data with database retry"""
        self.logger.info("Fetching user data", user_id=user_id)
        
        if not self.database_connected:
            raise ConnectionError("Database connection lost")
        
        # Simulate occasional database failures
        import random
        if random.random() < 0.3:  # 30% chance of failure
            self.database_connected = False
            raise ConnectionError("Database connection failed")
        
        return {
            "user_id": user_id,
            "name": f"User {user_id}",
            "email": f"user{user_id}@example.com"
        }
    
    @get_service_integration("example_service").service_endpoint(
        retry_config=RetryConfig(
            max_attempts=2,
            strategy=RetryStrategy.FIXED_DELAY,
            base_delay=0.5
        )
    )
    async def get_external_data(self, data_type: str) -> Dict[str, Any]:
        """Get data from external API with retry"""
        self.logger.info("Fetching external data", data_type=data_type)
        
        if not self.external_api_available:
            raise TimeoutError("External API unavailable")
        
        # Simulate occasional API failures
        import random
        if random.random() < 0.4:  # 40% chance of failure
            self.external_api_available = False
            raise TimeoutError("External API timeout")
        
        return {
            "data_type": data_type,
            "data": f"External data for {data_type}",
            "source": "external_api"
        }
    
    @get_service_integration("example_service").service_endpoint()
    async def process_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Process data with automatic error handling"""
        self.logger.info("Processing data", data_size=len(str(data)))
        
        # Simulate processing errors
        import random
        if random.random() < 0.2:  # 20% chance of failure
            raise ValueError("Data processing failed")
        
        return {
            "processed": True,
            "result": f"Processed {len(str(data))} bytes of data",
            "timestamp": asyncio.get_event_loop().time()
        }
    
    async def simulate_error_scenarios(self):
        """Simulate various error scenarios for testing"""
        self.logger.info("Starting error scenario simulation")
        
        scenarios = [
            ("Database connection failure", self._simulate_database_error),
            ("External API failure", self._simulate_api_error),
            ("Processing error", self._simulate_processing_error),
            ("High error rate scenario", self._simulate_high_error_rate)
        ]
        
        for scenario_name, scenario_func in scenarios:
            self.logger.info(f"Simulating: {scenario_name}")
            try:
                await scenario_func()
                await asyncio.sleep(2)  # Wait between scenarios
            except Exception as e:
                self.logger.error(f"Scenario {scenario_name} failed", exception=str(e))
    
    async def _simulate_database_error(self):
        """Simulate database connection errors"""
        for i in range(3):
            try:
                result = await self.get_user_data(f"user_{i}")
                self.logger.info("Database operation succeeded", result=result)
            except Exception as e:
                self.logger.error("Database operation failed", exception=str(e))
    
    async def _simulate_api_error(self):
        """Simulate external API errors"""
        for i in range(3):
            try:
                result = await self.get_external_data(f"data_type_{i}")
                self.logger.info("API operation succeeded", result=result)
            except Exception as e:
                self.logger.error("API operation failed", exception=str(e))
    
    async def _simulate_processing_error(self):
        """Simulate data processing errors"""
        for i in range(3):
            try:
                result = await self.process_data({"test": f"data_{i}"})
                self.logger.info("Processing succeeded", result=result)
            except Exception as e:
                self.logger.error("Processing failed", exception=str(e))
    
    async def _simulate_high_error_rate(self):
        """Simulate high error rate to trigger alerts"""
        self.logger.info("Simulating high error rate to trigger alerts")
        
        # Generate multiple high-severity errors quickly
        for i in range(6):
            try:
                raise RuntimeError(f"High severity error {i} for alert testing")
            except Exception as e:
                self.integration.handle_service_error(
                    exception=e,
                    severity=ErrorSeverity.HIGH,
                    category=ErrorCategory.SYSTEM
                )
            
            await asyncio.sleep(0.1)  # Small delay between errors
    
    def get_service_status(self) -> Dict[str, Any]:
        """Get current service status"""
        return {
            "service_name": self.service_name,
            "database_connected": self.database_connected,
            "external_api_available": self.external_api_available,
            "cache_healthy": self.cache_healthy,
            "recovery_statistics": self.recovery_system.get_system_statistics()
        }

# FastAPI application
def create_app() -> FastAPI:
    """Create FastAPI application with recovery integration"""
    
    app = FastAPI(
        title="Example Service with Error Recovery",
        description="Demonstrates comprehensive error recovery integration",
        version="1.0.0"
    )
    
    # Add correlation middleware
    from core_modules.service_integration import create_fastapi_middleware
    CorrelationMiddleware, _ = create_fastapi_middleware("example_service")
    app.add_middleware(CorrelationMiddleware)
    
    # Create service instance
    service = ExampleService()
    
    @app.on_event("startup")
    async def startup():
        await service.start()
    
    @app.on_event("shutdown")
    async def shutdown():
        await service.stop()
    
    @app.get("/health")
    async def health_check():
        return {"status": "healthy", "service": "example_service"}
    
    @app.get("/status")
    async def get_status():
        return service.get_service_status()
    
    @app.get("/user/{user_id}")
    async def get_user(user_id: str):
        return await service.get_user_data(user_id)
    
    @app.get("/external/{data_type}")
    async def get_external(data_type: str):
        return await service.get_external_data(data_type)
    
    @app.post("/process")
    async def process(data: Dict[str, Any]):
        return await service.process_data(data)
    
    @app.post("/simulate-errors")
    async def simulate_errors():
        """Trigger error scenario simulation"""
        asyncio.create_task(service.simulate_error_scenarios())
        return {"message": "Error simulation started"}
    
    return app

async def main():
    """Main function for standalone testing"""
    print("=" * 60)
    print("Example Service with Comprehensive Error Recovery")
    print("=" * 60)
    
    service = ExampleService()
    await service.start()
    
    try:
        # Run error simulations
        await service.simulate_error_scenarios()
        
        # Show final status
        status = service.get_service_status()
        print("\nFinal Service Status:")
        print(f"Database Connected: {status['database_connected']}")
        print(f"External API Available: {status['external_api_available']}")
        print(f"Cache Healthy: {status['cache_healthy']}")
        
        recovery_stats = status['recovery_statistics']
        print(f"\nRecovery Statistics:")
        print(f"Total Workflows: {recovery_stats['workflow_statistics']['total_workflows']}")
        print(f"Completed Sessions: {recovery_stats['workflow_statistics']['completed_sessions']}")
        print(f"Error History Count: {recovery_stats['error_history_count']}")
        
    finally:
        await service.stop()
    
    print("\nExample service demonstration completed!")

if __name__ == "__main__":
    # Can be run standalone or as FastAPI app
    if len(sys.argv) > 1 and sys.argv[1] == "fastapi":
        import uvicorn
        app = create_app()
        uvicorn.run(app, host="0.0.0.0", port=8080)
    else:
        asyncio.run(main())