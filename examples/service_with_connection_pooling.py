#!/usr/bin/env python3
"""
Example service demonstrating connection pooling and management integration
"""

import asyncio
import sys
import os
from typing import Dict, Any, Optional
from fastapi import FastAPI, HTTPException
import json

# Add core modules to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../'))

from core_modules.service_integration import get_service_integration
from core_modules.connection_management import (
    get_connection_manager,
    ConnectionConfig,
    ConnectionType,
    create_http_pool,
    get_http_connection,
    with_connection_pool
)
from core_modules.recovery_system import RetryConfig, RetryStrategy

class ServiceWithConnectionPooling:
    """Example service demonstrating connection pooling"""
    
    def __init__(self, service_name: str = "pooled_service"):
        self.service_name = service_name
        self.integration = get_service_integration(service_name)
        self.logger = self.integration.get_logger()
        self.connection_manager = get_connection_manager()
        
        # Connection pool configurations
        self.pool_configs = {
            "external_api": ConnectionConfig(
                min_connections=2,
                max_connections=10,
                max_idle_connections=5,
                connection_timeout=30.0,
                idle_timeout=300.0,
                health_check_interval=60.0,
                connection_params={
                    "headers": {"User-Agent": "AURA-Service/1.0"},
                    "timeout": 30.0
                }
            ),
            "internal_service": ConnectionConfig(
                min_connections=1,
                max_connections=5,
                connection_timeout=10.0,
                idle_timeout=120.0,
                health_check_interval=30.0
            ),
            "database": ConnectionConfig(
                min_connections=3,
                max_connections=15,
                max_idle_connections=8,
                connection_timeout=20.0,
                idle_timeout=600.0,
                max_lifetime=3600.0,
                health_check_interval=45.0
            )
        }
    
    async def initialize(self):
        """Initialize connection pools"""
        self.logger.info("Initializing connection pools")
        
        try:
            # Create HTTP pool for external API
            await self.connection_manager.create_pool(
                pool_id="external_api_pool",
                target="https://jsonplaceholder.typicode.com",
                connection_type=ConnectionType.HTTP,
                config=self.pool_configs["external_api"]
            )
            
            # Create HTTP pool for internal service
            await self.connection_manager.create_pool(
                pool_id="internal_service_pool", 
                target="http://localhost:8080",
                connection_type=ConnectionType.HTTP,
                config=self.pool_configs["internal_service"]
            )
            
            # Create HTTP pool for database API
            await self.connection_manager.create_pool(
                pool_id="database_pool",
                target="http://localhost:5432",
                connection_type=ConnectionType.HTTP,
                config=self.pool_configs["database"]
            )
            
            self.logger.info("Connection pools initialized successfully")
            
        except Exception as e:
            self.logger.error("Failed to initialize connection pools", error=str(e))
            raise
    
    async def shutdown(self):
        """Shutdown connection pools"""
        self.logger.info("Shutting down connection pools")
        
        try:
            await self.connection_manager.close_all_pools()
            self.logger.info("All connection pools closed")
        except Exception as e:
            self.logger.error("Error closing connection pools", error=str(e))
    
    # Service methods using connection pooling
    
    @get_service_integration("pooled_service").service_endpoint(
        retry_config=RetryConfig(
            max_attempts=3,
            strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
            base_delay=1.0
        )
    )
    async def fetch_external_data(self, resource_id: int) -> Dict[str, Any]:
        """Fetch data from external API using connection pool"""
        
        async with self.connection_manager.get_connection("external_api_pool") as connection:
            http_client = connection.connection
            
            self.logger.info("Fetching external data", 
                           resource_id=resource_id,
                           connection_id=connection.connection_id)
            
            try:
                response = await http_client.get(f"/posts/{resource_id}")
                response.raise_for_status()
                
                data = response.json()
                
                # Update connection metrics
                connection.metrics.update_usage(
                    response_time=response.elapsed.total_seconds() if hasattr(response, 'elapsed') else 0.0,
                    bytes_sent=len(str(resource_id)),
                    bytes_received=len(response.content) if hasattr(response, 'content') else 0
                )
                
                self.logger.info("External data fetched successfully", 
                               resource_id=resource_id,
                               data_size=len(str(data)))
                
                return data
                
            except Exception as e:
                connection.metrics.record_error()
                self.logger.error("Failed to fetch external data", 
                                resource_id=resource_id,
                                error=str(e))
                raise
    
    @get_service_integration("pooled_service").service_endpoint()
    async def process_with_internal_service(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Process data using internal service connection"""
        
        async with self.connection_manager.get_connection("internal_service_pool") as connection:
            http_client = connection.connection
            
            self.logger.info("Processing with internal service", 
                           connection_id=connection.connection_id,
                           data_keys=list(data.keys()))
            
            try:
                # Simulate internal service call
                response_data = {
                    "processed": True,
                    "original_data": data,
                    "processed_at": asyncio.get_event_loop().time(),
                    "connection_id": connection.connection_id
                }
                
                # Update metrics
                connection.metrics.update_usage(
                    response_time=0.1,  # Simulated
                    bytes_sent=len(json.dumps(data)),
                    bytes_received=len(json.dumps(response_data))
                )
                
                self.logger.info("Internal processing completed", 
                               processed_keys=len(response_data))
                
                return response_data
                
            except Exception as e:
                connection.metrics.record_error()
                self.logger.error("Internal processing failed", error=str(e))
                raise
    
    # Using decorator pattern for connection management
    @with_connection_pool("database_pool", "http://localhost:5432", ConnectionType.HTTP)
    async def save_to_database(self, connection, data: Dict[str, Any]) -> bool:
        """Save data to database using decorator pattern"""
        
        self.logger.info("Saving to database", 
                        data_size=len(str(data)))
        
        try:
            # Simulate database save
            await asyncio.sleep(0.05)  # Simulate DB operation
            
            self.logger.info("Data saved to database successfully")
            return True
            
        except Exception as e:
            self.logger.error("Failed to save to database", error=str(e))
            raise
    
    async def get_connection_statistics(self) -> Dict[str, Any]:
        """Get connection pool statistics"""
        
        try:
            stats = self.connection_manager.get_all_statistics()
            
            self.logger.info("Retrieved connection statistics", 
                           total_pools=stats["total_pools"])
            
            return stats
            
        except Exception as e:
            self.logger.error("Failed to get connection statistics", error=str(e))
            raise
    
    async def health_check_connections(self) -> Dict[str, Any]:
        """Perform health check on all connection pools"""
        
        health_status = {
            "overall_healthy": True,
            "pools": {}
        }
        
        try:
            stats = self.connection_manager.get_all_statistics()
            
            for pool_id, pool_stats in stats["pools"].items():
                pool_healthy = (
                    pool_stats["total_connections"] > 0 and
                    pool_stats["total_errors"] < pool_stats["total_uses"] * 0.1  # Less than 10% error rate
                )
                
                health_status["pools"][pool_id] = {
                    "healthy": pool_healthy,
                    "total_connections": pool_stats["total_connections"],
                    "active_connections": pool_stats["active_connections"],
                    "idle_connections": pool_stats["idle_connections"],
                    "error_rate": pool_stats["total_errors"] / max(pool_stats["total_uses"], 1),
                    "average_response_time": pool_stats["average_response_time"]
                }
                
                if not pool_healthy:
                    health_status["overall_healthy"] = False
            
            self.logger.info("Connection health check completed", 
                           overall_healthy=health_status["overall_healthy"],
                           pools_checked=len(health_status["pools"]))
            
            return health_status
            
        except Exception as e:
            self.logger.error("Connection health check failed", error=str(e))
            health_status["overall_healthy"] = False
            health_status["error"] = str(e)
            return health_status
    
    async def demonstrate_connection_patterns(self):
        """Demonstrate various connection usage patterns"""
        
        self.logger.info("Starting connection pattern demonstration")
        
        try:
            # Pattern 1: Direct connection manager usage
            self.logger.info("Pattern 1: Direct connection manager usage")
            data1 = await self.fetch_external_data(1)
            
            # Pattern 2: Service integration with retry
            self.logger.info("Pattern 2: Service integration with retry")
            processed_data = await self.process_with_internal_service(data1)
            
            # Pattern 3: Decorator pattern
            self.logger.info("Pattern 3: Decorator pattern")
            saved = await self.save_to_database(processed_data)
            
            # Pattern 4: Multiple concurrent connections
            self.logger.info("Pattern 4: Multiple concurrent connections")
            tasks = [
                self.fetch_external_data(i) 
                for i in range(2, 6)
            ]
            concurrent_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            successful_results = [
                result for result in concurrent_results 
                if not isinstance(result, Exception)
            ]
            
            self.logger.info("Connection patterns demonstration completed", 
                           concurrent_requests=len(tasks),
                           successful_requests=len(successful_results))
            
            return {
                "single_request": data1,
                "processed_data": processed_data,
                "saved_to_db": saved,
                "concurrent_results": len(successful_results),
                "total_requests": len(tasks)
            }
            
        except Exception as e:
            self.logger.error("Connection pattern demonstration failed", error=str(e))
            raise

# FastAPI application
def create_app() -> FastAPI:
    """Create FastAPI application with connection pooling"""
    
    app = FastAPI(
        title="Service with Connection Pooling",
        description="Demonstrates connection pooling and management",
        version="1.0.0"
    )
    
    # Add correlation middleware
    from core_modules.service_integration import create_fastapi_middleware
    CorrelationMiddleware, _ = create_fastapi_middleware("pooled_service")
    app.add_middleware(CorrelationMiddleware)
    
    # Create service instance
    service = ServiceWithConnectionPooling()
    
    @app.on_event("startup")
    async def startup():
        await service.initialize()
    
    @app.on_event("shutdown")
    async def shutdown():
        await service.shutdown()
    
    @app.get("/health")
    async def health_check():
        health_status = await service.health_check_connections()
        status_code = 200 if health_status["overall_healthy"] else 503
        return health_status
    
    @app.get("/stats")
    async def get_connection_stats():
        return await service.get_connection_statistics()
    
    @app.get("/external/{resource_id}")
    async def get_external_data(resource_id: int):
        return await service.fetch_external_data(resource_id)
    
    @app.post("/process")
    async def process_data(data: Dict[str, Any]):
        return await service.process_with_internal_service(data)
    
    @app.post("/save")
    async def save_data(data: Dict[str, Any]):
        success = await service.save_to_database(data)
        return {"saved": success}
    
    @app.post("/demo")
    async def run_demonstration():
        """Run connection pattern demonstration"""
        return await service.demonstrate_connection_patterns()
    
    return app

async def main():
    """Main function for standalone testing"""
    print("=" * 60)
    print("Service with Connection Pooling Demonstration")
    print("=" * 60)
    
    service = ServiceWithConnectionPooling()
    
    try:
        # Initialize service
        await service.initialize()
        
        # Run demonstration
        results = await service.demonstrate_connection_patterns()
        
        print("\nDemonstration Results:")
        print(f"Single request successful: {results['single_request'] is not None}")
        print(f"Data processing successful: {results['processed_data'] is not None}")
        print(f"Database save successful: {results['saved_to_db']}")
        print(f"Concurrent requests: {results['concurrent_results']}/{results['total_requests']} successful")
        
        # Show connection statistics
        stats = await service.get_connection_statistics()
        print(f"\nConnection Statistics:")
        print(f"Total pools: {stats['total_pools']}")
        
        for pool_id, pool_stats in stats['pools'].items():
            print(f"\nPool: {pool_id}")
            print(f"  Total connections: {pool_stats['total_connections']}")
            print(f"  Active connections: {pool_stats['active_connections']}")
            print(f"  Idle connections: {pool_stats['idle_connections']}")
            print(f"  Total uses: {pool_stats['total_uses']}")
            print(f"  Total errors: {pool_stats['total_errors']}")
            print(f"  Average response time: {pool_stats['average_response_time']:.3f}s")
        
        # Health check
        health = await service.health_check_connections()
        print(f"\nOverall Health: {'✓ Healthy' if health['overall_healthy'] else '✗ Unhealthy'}")
        
    except Exception as e:
        print(f"Demonstration failed: {e}")
    finally:
        await service.shutdown()
    
    print("\nConnection pooling demonstration completed!")

if __name__ == "__main__":
    # Can be run standalone or as FastAPI app
    if len(sys.argv) > 1 and sys.argv[1] == "fastapi":
        import uvicorn
        app = create_app()
        uvicorn.run(app, host="0.0.0.0", port=8080)
    else:
        asyncio.run(main())