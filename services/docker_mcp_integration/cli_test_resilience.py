#!/usr/bin/env python3
"""
CLI tool to test connection pooling and resilience functionality.
This can be run to verify connection management and resilience features work correctly.
"""

import asyncio
import json
import sys
import time
from pathlib import Path

# Add the service to the path
sys.path.insert(0, str(Path(__file__).parent))

from core.mcp_session import MCPSessionConfig
from core.connection_pool import MCPConnectionPool
from core.resilience_manager import (
    ResilienceManager, CircuitBreakerConfig, RetryConfig, 
    CircuitState, resilient
)


async def test_connection_pool():
    """Test connection pool functionality."""
    print("🏊 Testing Connection Pool")
    print("-" * 40)
    
    # Test endpoints
    test_endpoints = [
        ("http://localhost:3000", "http"),
        ("http://host.docker.internal:3000", "http"),
    ]
    
    for endpoint, transport_type in test_endpoints:
        print(f"\n🔍 Testing {transport_type.upper()} endpoint: {endpoint}")
        
        try:
            # Create session config
            config = MCPSessionConfig(
                endpoint_url=endpoint,
                transport_type=transport_type,
                connection_timeout=5.0,
                request_timeout=10.0,
                auto_reconnect=True
            )
            
            # Create connection pool
            pool = MCPConnectionPool(
                config=config,
                min_connections=2,
                max_connections=5,
                load_balancing_strategy="round_robin"
            )
            
            print("   Initializing connection pool...")
            if not await pool.initialize():
                print("   ❌ Failed to initialize connection pool")
                continue
            
            print("   ✅ Connection pool initialized successfully")
            
            # Get pool status
            status = await pool.get_pool_status()
            print(f"   Active connections: {status['pool_metrics']['active_connections']}")
            print(f"   Healthy connections: {status['pool_metrics']['healthy_connections']}")
            print(f"   Available connections: {status['pool_metrics']['available_connections']}")
            
            # Test getting connections
            print("\n   Testing connection acquisition...")
            connections = []
            
            for i in range(3):
                conn = await pool.get_connection(timeout=5.0)
                if conn:
                    connections.append(conn)
                    print(f"     ✅ Got connection {i+1}: {conn.id}")
                else:
                    print(f"     ❌ Failed to get connection {i+1}")
            
            # Test connection usage
            if connections:
                print("\n   Testing connection usage...")
                conn = connections[0]
                
                try:
                    # Test health check
                    health = await conn.session.health_check()
                    if health.get("session_active", False):
                        print("     ✅ Connection health check passed")
                        conn.metrics.update_request_success(50.0)
                    else:
                        print("     ❌ Connection health check failed")
                        conn.metrics.update_request_failure("Health check failed")
                    
                    # Show connection metrics
                    print(f"     Total requests: {conn.metrics.total_requests}")
                    print(f"     Success rate: {conn.metrics.get_success_rate():.1f}%")
                    print(f"     Avg response time: {conn.metrics.average_response_time:.1f}ms")
                
                except Exception as e:
                    print(f"     ❌ Connection usage error: {e}")
            
            # Return connections
            print("\n   Returning connections to pool...")
            for conn in connections:
                await pool.return_connection(conn)
                print(f"     ✅ Returned connection: {conn.id}")
            
            # Test pool scaling
            print("\n   Testing pool scaling...")
            current_size = len(pool.connections)
            target_size = min(current_size + 1, pool.max_connections)
            
            if await pool.scale_pool(target_size):
                print(f"     ✅ Scaled pool from {current_size} to {target_size} connections")
            else:
                print(f"     ❌ Failed to scale pool")
            
            # Get final statistics
            stats = pool.get_statistics()
            print(f"\n   📊 Pool Statistics:")
            print(f"     Total connections created: {stats['total_connections_created']}")
            print(f"     Current connections: {stats['current_connections']}")
            print(f"     Healthy connections: {stats['healthy_connections']}")
            print(f"     Success rate: {stats['success_rate']:.1f}%")
            
            # Shutdown pool
            await pool.shutdown()
            print("   🛑 Pool shutdown complete")
            
        except Exception as e:
            print(f"   ❌ Error: {e}")


async def test_circuit_breaker():
    """Test circuit breaker functionality."""
    print("\n⚡ Testing Circuit Breaker")
    print("-" * 40)
    
    # Create resilience manager
    resilience = ResilienceManager()
    
    # Create circuit breaker with low thresholds for testing
    config = CircuitBreakerConfig(
        failure_threshold=3,
        recovery_timeout=2.0,
        success_threshold=2,
        timeout=1.0
    )
    
    cb = resilience.create_circuit_breaker("test_circuit", config)
    
    print(f"Created circuit breaker: {cb.name}")
    print(f"Initial state: {cb.state.value}")
    
    # Test successful calls
    print("\n🟢 Testing successful calls...")
    
    async def success_func():
        await asyncio.sleep(0.1)
        return "success"
    
    for i in range(3):
        try:
            result = await cb.call(success_func)
            print(f"  Call {i+1}: ✅ {result}")
        except Exception as e:
            print(f"  Call {i+1}: ❌ {e}")
    
    status = cb.get_status()
    print(f"  Success rate: {status['metrics']['failure_rate']:.1f}% failure rate")
    print(f"  State: {status['state']}")
    
    # Test failing calls to trip circuit breaker
    print("\n🔴 Testing failing calls...")
    
    async def failure_func():
        await asyncio.sleep(0.1)
        raise Exception("Simulated failure")
    
    for i in range(5):  # More than failure threshold
        try:
            result = await cb.call(failure_func)
            print(f"  Call {i+1}: ✅ {result}")
        except Exception as e:
            print(f"  Call {i+1}: ❌ {type(e).__name__}: {e}")
    
    status = cb.get_status()
    print(f"  Failure rate: {status['metrics']['failure_rate']:.1f}%")
    print(f"  State: {status['state']}")
    print(f"  Consecutive failures: {status['metrics']['consecutive_failures']}")
    
    # Test circuit breaker blocking calls
    print("\n🚫 Testing blocked calls (circuit open)...")
    
    for i in range(2):
        try:
            result = await cb.call(success_func)
            print(f"  Call {i+1}: ✅ {result}")
        except Exception as e:
            print(f"  Call {i+1}: ❌ {type(e).__name__}: {e}")
    
    # Wait for recovery timeout
    print(f"\n⏳ Waiting {config.recovery_timeout}s for recovery timeout...")
    await asyncio.sleep(config.recovery_timeout + 0.5)
    
    # Test half-open state
    print("\n🟡 Testing half-open state...")
    
    try:
        result = await cb.call(success_func)
        print(f"  Recovery call: ✅ {result}")
        print(f"  State: {cb.state.value}")
    except Exception as e:
        print(f"  Recovery call: ❌ {e}")
    
    # Test closing circuit with successful calls
    print("\n🟢 Testing circuit closure...")
    
    for i in range(config.success_threshold):
        try:
            result = await cb.call(success_func)
            print(f"  Success call {i+1}: ✅ {result}")
        except Exception as e:
            print(f"  Success call {i+1}: ❌ {e}")
    
    final_status = cb.get_status()
    print(f"  Final state: {final_status['state']}")
    print(f"  Total state changes: {final_status['metrics']['state_changes']}")


async def test_retry_manager():
    """Test retry manager functionality."""
    print("\n🔄 Testing Retry Manager")
    print("-" * 40)
    
    # Create resilience manager
    resilience = ResilienceManager()
    
    # Create retry manager
    config = RetryConfig(
        max_attempts=3,
        base_delay=0.2,
        max_delay=2.0,
        backoff_factor=2.0,
        jitter=False
    )
    
    rm = resilience.create_retry_manager("test_retry", config)
    
    print(f"Created retry manager with {config.max_attempts} max attempts")
    
    # Test successful retry after failures
    print("\n🔄 Testing retry with eventual success...")
    
    call_count = 0
    
    async def flaky_func():
        nonlocal call_count
        call_count += 1
        print(f"    Attempt {call_count}")
        
        if call_count < 3:
            raise ConnectionError(f"Temporary failure {call_count}")
        
        return f"Success on attempt {call_count}"
    
    try:
        start_time = time.time()
        result = await rm.execute_with_retry(
            flaky_func,
            retryable_exceptions=(ConnectionError,)
        )
        elapsed = time.time() - start_time
        
        print(f"  ✅ Result: {result}")
        print(f"  Total attempts: {call_count}")
        print(f"  Total time: {elapsed:.2f}s")
    
    except Exception as e:
        print(f"  ❌ Failed: {e}")
    
    # Test retry exhaustion
    print("\n❌ Testing retry exhaustion...")
    
    call_count = 0
    
    async def persistent_failure_func():
        nonlocal call_count
        call_count += 1
        print(f"    Attempt {call_count}")
        raise ConnectionError(f"Persistent failure {call_count}")
    
    try:
        start_time = time.time()
        result = await rm.execute_with_retry(
            persistent_failure_func,
            retryable_exceptions=(ConnectionError,)
        )
        elapsed = time.time() - start_time
        
        print(f"  ✅ Result: {result}")
    
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"  ❌ Failed after {call_count} attempts: {e}")
        print(f"  Total time: {elapsed:.2f}s")
    
    # Test non-retryable exception
    print("\n🚫 Testing non-retryable exception...")
    
    call_count = 0
    
    async def non_retryable_func():
        nonlocal call_count
        call_count += 1
        print(f"    Attempt {call_count}")
        raise ValueError("Non-retryable error")
    
    try:
        result = await rm.execute_with_retry(
            non_retryable_func,
            retryable_exceptions=(ConnectionError,)
        )
        print(f"  ✅ Result: {result}")
    
    except Exception as e:
        print(f"  ❌ Failed immediately: {type(e).__name__}: {e}")
        print(f"  Attempts made: {call_count}")


async def test_combined_resilience():
    """Test combined resilience features."""
    print("\n🛡️  Testing Combined Resilience")
    print("-" * 40)
    
    # Create resilience manager
    resilience = ResilienceManager()
    
    # Test with decorator
    print("🎭 Testing resilient decorator...")
    
    call_count = 0
    
    @resilient(
        circuit_breaker_name="combined_cb",
        retry_manager_name="combined_retry",
        circuit_config=CircuitBreakerConfig(failure_threshold=2, recovery_timeout=1.0),
        retry_config=RetryConfig(max_attempts=2, base_delay=0.1)
    )
    async def decorated_func():
        nonlocal call_count
        call_count += 1
        print(f"    Decorated function call {call_count}")
        
        if call_count == 1:
            raise ConnectionError("First call fails")
        
        return f"Success on call {call_count}"
    
    try:
        result = await decorated_func()
        print(f"  ✅ Decorator result: {result}")
    except Exception as e:
        print(f"  ❌ Decorator failed: {e}")
    
    # Test manual resilience execution
    print("\n🔧 Testing manual resilience execution...")
    
    call_count = 0
    
    async def manual_func():
        nonlocal call_count
        call_count += 1
        print(f"    Manual function call {call_count}")
        
        if call_count < 2:
            raise ConnectionError(f"Call {call_count} fails")
        
        return f"Success on call {call_count}"
    
    try:
        result = await resilience.execute_with_resilience(
            manual_func,
            circuit_breaker_name="manual_cb",
            retry_manager_name="manual_retry"
        )
        print(f"  ✅ Manual result: {result}")
    except Exception as e:
        print(f"  ❌ Manual failed: {e}")
    
    # Show resilience status
    print("\n📊 Resilience Status:")
    status = resilience.get_resilience_status()
    
    print(f"  Total executions: {status['metrics']['total_executions']}")
    print(f"  Success rate: {status['metrics']['success_rate']:.1f}%")
    print(f"  Circuit breakers: {len(status['circuit_breakers'])}")
    print(f"  Retry managers: {len(status['retry_managers'])}")
    
    for cb_name, cb_status in status['circuit_breakers'].items():
        print(f"    {cb_name}: {cb_status['state']} ({cb_status['metrics']['total_requests']} requests)")


async def interactive_resilience_test():
    """Interactive resilience testing."""
    print("\n🎮 Interactive Resilience Test")
    print("-" * 40)
    
    resilience = ResilienceManager()
    
    print("Available commands:")
    print("  cb <name> - Create/test circuit breaker")
    print("  retry <name> - Create/test retry manager")
    print("  pool <endpoint> - Test connection pool")
    print("  status - Show resilience status")
    print("  quit - Exit")
    
    while True:
        try:
            command = input("\n> ").strip().lower()
            
            if command == "quit":
                break
            
            elif command.startswith("cb "):
                cb_name = command[3:].strip()
                if cb_name:
                    print(f"Testing circuit breaker: {cb_name}")
                    
                    cb = resilience.create_circuit_breaker(cb_name)
                    
                    # Test with some calls
                    async def test_func():
                        import random
                        if random.random() < 0.3:  # 30% failure rate
                            raise Exception("Random failure")
                        return "success"
                    
                    for i in range(10):
                        try:
                            result = await cb.call(test_func)
                            print(f"  Call {i+1}: ✅ {result}")
                        except Exception as e:
                            print(f"  Call {i+1}: ❌ {type(e).__name__}")
                    
                    status = cb.get_status()
                    print(f"  Final state: {status['state']}")
                    print(f"  Success rate: {100 - status['metrics']['failure_rate']:.1f}%")
                else:
                    print("Please specify a circuit breaker name")
            
            elif command.startswith("retry "):
                retry_name = command[6:].strip()
                if retry_name:
                    print(f"Testing retry manager: {retry_name}")
                    
                    rm = resilience.create_retry_manager(retry_name)
                    
                    call_count = 0
                    
                    async def flaky_test():
                        nonlocal call_count
                        call_count += 1
                        if call_count < 3:
                            raise ConnectionError(f"Failure {call_count}")
                        return f"Success after {call_count} attempts"
                    
                    try:
                        result = await rm.execute_with_retry(flaky_test)
                        print(f"  ✅ Result: {result}")
                    except Exception as e:
                        print(f"  ❌ Failed: {e}")
                else:
                    print("Please specify a retry manager name")
            
            elif command.startswith("pool "):
                endpoint = command[5:].strip()
                if endpoint:
                    print(f"Testing connection pool with: {endpoint}")
                    
                    config = MCPSessionConfig(
                        endpoint_url=endpoint,
                        transport_type="websocket" if endpoint.startswith("ws") else "http"
                    )
                    
                    pool = MCPConnectionPool(config, min_connections=1, max_connections=3)
                    
                    if await pool.initialize():
                        print("  ✅ Pool initialized")
                        
                        # Test getting connections
                        conn = await pool.get_connection()
                        if conn:
                            print(f"  ✅ Got connection: {conn.id}")
                            await pool.return_connection(conn)
                            print("  ✅ Returned connection")
                        
                        stats = pool.get_statistics()
                        print(f"  Connections: {stats['current_connections']}")
                        
                        await pool.shutdown()
                        print("  🛑 Pool shutdown")
                    else:
                        print("  ❌ Pool initialization failed")
                else:
                    print("Please specify an endpoint URL")
            
            elif command == "status":
                status = resilience.get_resilience_status()
                print("📊 Resilience Status:")
                print(f"  Total executions: {status['metrics']['total_executions']}")
                print(f"  Success rate: {status['metrics']['success_rate']:.1f}%")
                print(f"  Circuit breakers: {list(status['circuit_breakers'].keys())}")
                print(f"  Retry managers: {status['retry_managers']}")
            
            else:
                print("❓ Unknown command")
        
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"❌ Error: {e}")
    
    print("👋 Goodbye!")


async def main():
    """Main function."""
    print("🛡️  Connection Pooling and Resilience Test")
    print("=" * 50)
    
    try:
        # Test connection pool
        await test_connection_pool()
        
        # Test circuit breaker
        await test_circuit_breaker()
        
        # Test retry manager
        await test_retry_manager()
        
        # Test combined resilience
        await test_combined_resilience()
        
        # Interactive mode
        print("\n" + "=" * 50)
        choice = input("Enter interactive mode? (y/N): ").strip().lower()
        if choice in ['y', 'yes']:
            await interactive_resilience_test()
    
    except KeyboardInterrupt:
        print("\n👋 Interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())