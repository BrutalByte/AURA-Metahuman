#!/usr/bin/env python3
"""
Test script for connection management system
"""

import asyncio
import sys
import os
import tempfile
import json
import time
from pathlib import Path

# Add core modules to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../'))

from core_modules.connection_manager import (
    get_connection_manager,
    ConnectionConfig,
    ConnectionType,
    create_http_pool,
    create_grpc_pool,
    get_http_connection,
    get_grpc_connection,
    with_connection_pool
)

class ConnectionManagementTester:
    """Test the connection management system"""
    
    def __init__(self):
        self.test_results = []
        self.connection_manager = get_connection_manager()
    
    def log_test_result(self, test_name: str, success: bool, details: str = ""):
        """Log test result"""
        result = {
            "test": test_name,
            "success": success,
            "details": details
        }
        self.test_results.append(result)
        status = "✓" if success else "✗"
        print(f"{status} {test_name}: {details}")
    
    async def test_connection_pool_creation(self):
        """Test connection pool creation and management"""
        print("\n=== Testing Connection Pool Creation ===")
        
        try:
            # Test HTTP pool creation
            config = ConnectionConfig(
                min_connections=1,
                max_connections=5,
                connection_timeout=10.0
            )
            
            pool = await create_http_pool("test_http_pool", "http://httpbin.org", config)
            
            if pool:
                self.log_test_result("HTTP pool creation", True, f"Pool created with ID: {pool.pool_id}")
                
                # Test pool statistics
                stats = pool.get_statistics()
                if "pool_id" in stats and stats["pool_id"] == "test_http_pool":
                    self.log_test_result("Pool statistics", True, f"Statistics retrieved successfully")
                else:
                    self.log_test_result("Pool statistics", False, "Invalid statistics format")
            else:
                self.log_test_result("HTTP pool creation", False, "Pool creation returned None")
                
        except Exception as e:
            self.log_test_result("Connection pool creation", False, f"Exception: {e}")
    
    async def test_connection_acquisition(self):
        """Test connection acquisition and release"""
        print("\n=== Testing Connection Acquisition ===")
        
        try:
            # Create a test pool
            config = ConnectionConfig(max_connections=2)
            pool = await create_http_pool("test_acquisition_pool", "http://httpbin.org", config)
            
            # Test connection acquisition
            async with pool.get_connection() as connection:
                if connection:
                    self.log_test_result("Connection acquisition", True, 
                                       f"Connection acquired: {connection.connection_id}")
                    
                    # Test connection state
                    if connection.state.value == "active":
                        self.log_test_result("Connection state", True, "Connection is active")
                    else:
                        self.log_test_result("Connection state", False, f"Unexpected state: {connection.state.value}")
                else:
                    self.log_test_result("Connection acquisition", False, "No connection returned")
            
            # Test multiple connections
            connections = []
            try:
                async with pool.get_connection() as conn1:
                    async with pool.get_connection() as conn2:
                        connections = [conn1, conn2]
                        if len(connections) == 2:
                            self.log_test_result("Multiple connections", True, "Two connections acquired simultaneously")
                        else:
                            self.log_test_result("Multiple connections", False, f"Expected 2 connections, got {len(connections)}")
            except Exception as e:
                self.log_test_result("Multiple connections", False, f"Exception: {e}")
                
        except Exception as e:
            self.log_test_result("Connection acquisition", False, f"Exception: {e}")
    
    async def test_connection_health_monitoring(self):
        """Test connection health monitoring"""
        print("\n=== Testing Connection Health Monitoring ===")
        
        try:
            # Create pool with health checking
            config = ConnectionConfig(
                max_connections=2,
                health_check_interval=1.0,  # Fast for testing
                health_check_timeout=2.0
            )
            
            pool = await create_http_pool("test_health_pool", "http://httpbin.org", config)
            
            # Get a connection and check its health
            async with pool.get_connection() as connection:
                is_healthy = connection.is_healthy()
                
                if is_healthy:
                    self.log_test_result("Connection health check", True, "Connection is healthy")
                else:
                    self.log_test_result("Connection health check", False, "Connection reported as unhealthy")
                
                # Test metrics update
                connection.metrics.update_usage(response_time=0.5, bytes_sent=100, bytes_received=200)
                
                if connection.metrics.total_uses > 0:
                    self.log_test_result("Connection metrics", True, 
                                       f"Metrics updated: {connection.metrics.total_uses} uses")
                else:
                    self.log_test_result("Connection metrics", False, "Metrics not updated")
            
            # Wait a bit for health check to run
            await asyncio.sleep(1.5)
            
            stats = pool.get_statistics()
            if stats["total_connections"] >= 0:
                self.log_test_result("Health monitoring integration", True, 
                                   f"Pool has {stats['total_connections']} connections")
            else:
                self.log_test_result("Health monitoring integration", False, "Invalid connection count")
                
        except Exception as e:
            self.log_test_result("Connection health monitoring", False, f"Exception: {e}")
    
    async def test_connection_manager_integration(self):
        """Test connection manager integration"""
        print("\n=== Testing Connection Manager Integration ===")
        
        try:
            manager = get_connection_manager()
            
            # Test pool creation through manager
            config = ConnectionConfig(max_connections=3)
            pool = await manager.create_pool("manager_test_pool", "http://httpbin.org", ConnectionType.HTTP, config)
            
            if pool:
                self.log_test_result("Manager pool creation", True, f"Pool created through manager")
                
                # Test getting pool back
                retrieved_pool = await manager.get_pool("manager_test_pool")
                if retrieved_pool and retrieved_pool.pool_id == pool.pool_id:
                    self.log_test_result("Pool retrieval", True, "Pool retrieved successfully")
                else:
                    self.log_test_result("Pool retrieval", False, "Failed to retrieve pool")
                
                # Test connection through manager
                async with manager.get_connection("manager_test_pool") as connection:
                    if connection:
                        self.log_test_result("Manager connection", True, 
                                           f"Connection acquired through manager")
                    else:
                        self.log_test_result("Manager connection", False, "No connection from manager")
                
                # Test statistics
                all_stats = manager.get_all_statistics()
                if "total_pools" in all_stats and all_stats["total_pools"] > 0:
                    self.log_test_result("Manager statistics", True, 
                                       f"Manager has {all_stats['total_pools']} pools")
                else:
                    self.log_test_result("Manager statistics", False, "Invalid manager statistics")
            else:
                self.log_test_result("Manager pool creation", False, "Manager failed to create pool")
                
        except Exception as e:
            self.log_test_result("Connection manager integration", False, f"Exception: {e}")
    
    async def test_convenience_functions(self):
        """Test convenience functions"""
        print("\n=== Testing Convenience Functions ===")
        
        try:
            # Test HTTP convenience function
            await create_http_pool("convenience_http", "http://httpbin.org")
            
            async with get_http_connection("convenience_http") as http_client:
                if http_client:
                    self.log_test_result("HTTP convenience function", True, "HTTP client acquired")
                    
                    # Test if it's actually an HTTP client
                    if hasattr(http_client, 'get') or hasattr(http_client, 'request'):
                        self.log_test_result("HTTP client validation", True, "Client has HTTP methods")
                    else:
                        self.log_test_result("HTTP client validation", False, "Client missing HTTP methods")
                else:
                    self.log_test_result("HTTP convenience function", False, "No HTTP client returned")
            
            # Test decorator pattern (simulated)
            @with_connection_pool("decorator_test", "http://httpbin.org", ConnectionType.HTTP)
            async def test_decorated_function(connection):
                return connection is not None
            
            result = await test_decorated_function()
            if result:
                self.log_test_result("Connection decorator", True, "Decorator provided connection")
            else:
                self.log_test_result("Connection decorator", False, "Decorator failed to provide connection")
                
        except Exception as e:
            self.log_test_result("Convenience functions", False, f"Exception: {e}")
    
    async def test_connection_lifecycle(self):
        """Test complete connection lifecycle"""
        print("\n=== Testing Connection Lifecycle ===")
        
        try:
            # Create pool
            config = ConnectionConfig(
                min_connections=1,
                max_connections=3,
                idle_timeout=2.0,  # Short for testing
                max_lifetime=10.0
            )
            
            pool = await create_http_pool("lifecycle_test", "http://httpbin.org", config)
            
            # Test connection creation and usage
            connection_ids = []
            
            # Use multiple connections
            for i in range(3):
                async with pool.get_connection() as connection:
                    connection_ids.append(connection.connection_id)
                    connection.metrics.update_usage(response_time=0.1 * (i + 1))
            
            if len(set(connection_ids)) > 0:
                self.log_test_result("Connection lifecycle", True, 
                                   f"Used {len(set(connection_ids))} unique connections")
            else:
                self.log_test_result("Connection lifecycle", False, "No connections used")
            
            # Test pool cleanup
            initial_stats = pool.get_statistics()
            await asyncio.sleep(0.5)  # Let some cleanup happen
            
            # Close pool
            await pool.close()
            
            # Verify pool is closed
            try:
                async with pool.get_connection() as connection:
                    self.log_test_result("Pool closure", False, "Pool still accepting connections after close")
            except Exception:
                self.log_test_result("Pool closure", True, "Pool properly closed")
                
        except Exception as e:
            self.log_test_result("Connection lifecycle", False, f"Exception: {e}")
    
    async def test_error_handling(self):
        """Test error handling in connection management"""
        print("\n=== Testing Error Handling ===")
        
        try:
            # Test invalid pool creation
            try:
                await create_http_pool("error_test", "invalid://url")
                self.log_test_result("Invalid URL handling", False, "Should have failed with invalid URL")
            except Exception:
                self.log_test_result("Invalid URL handling", True, "Properly rejected invalid URL")
            
            # Test duplicate pool creation
            await create_http_pool("duplicate_test", "http://httpbin.org")
            try:
                await create_http_pool("duplicate_test", "http://httpbin.org")
                self.log_test_result("Duplicate pool handling", False, "Should have failed with duplicate ID")
            except Exception:
                self.log_test_result("Duplicate pool handling", True, "Properly rejected duplicate pool ID")
            
            # Test connection from non-existent pool
            try:
                async with get_http_connection("non_existent_pool") as connection:
                    self.log_test_result("Non-existent pool handling", False, "Should have failed with non-existent pool")
            except Exception:
                self.log_test_result("Non-existent pool handling", True, "Properly handled non-existent pool")
                
        except Exception as e:
            self.log_test_result("Error handling", False, f"Unexpected exception: {e}")
    
    async def cleanup_test_pools(self):
        """Clean up test pools"""
        try:
            manager = get_connection_manager()
            await manager.close_all_pools()
            self.log_test_result("Cleanup", True, "All test pools cleaned up")
        except Exception as e:
            self.log_test_result("Cleanup", False, f"Cleanup failed: {e}")
    
    async def run_all_tests(self):
        """Run all connection management tests"""
        print("=" * 60)
        print("AURA Connection Management System Test Suite")
        print("=" * 60)
        
        # Run tests
        await self.test_connection_pool_creation()
        await self.test_connection_acquisition()
        await self.test_connection_health_monitoring()
        await self.test_connection_manager_integration()
        await self.test_convenience_functions()
        await self.test_connection_lifecycle()
        await self.test_error_handling()
        
        # Cleanup
        await self.cleanup_test_pools()
        
        # Print summary
        print("\n" + "=" * 60)
        print("Test Summary")
        print("=" * 60)
        
        total_tests = len(self.test_results)
        passed_tests = sum(1 for result in self.test_results if result['success'])
        failed_tests = total_tests - passed_tests
        
        print(f"Total tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {failed_tests}")
        print(f"Success rate: {(passed_tests/total_tests)*100:.1f}%")
        
        if failed_tests > 0:
            print("\nFailed tests:")
            for result in self.test_results:
                if not result['success']:
                    print(f"  - {result['test']}: {result['details']}")
        
        print("\nConnection management system test completed!")
        
        return failed_tests == 0

async def main():
    """Main test function"""
    tester = ConnectionManagementTester()
    success = await tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)