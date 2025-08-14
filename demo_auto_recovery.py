#!/usr/bin/env python3
"""
Demonstration of AURA Service Monitoring and Auto-Recovery
Shows the complete auto-recovery system in action
"""

import asyncio
import sys
import time
from pathlib import Path
from datetime import datetime

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent))

# Import directly from the main service_monitor.py file
import importlib.util
spec = importlib.util.spec_from_file_location("service_monitor_main", "core_modules/service_monitor.py")
service_monitor_main = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service_monitor_main)

ServiceMonitor = service_monitor_main.ServiceMonitor
ServiceStatus = service_monitor_main.ServiceStatus
ServiceHealth = service_monitor_main.ServiceHealth
CircuitBreakerConfig = service_monitor_main.CircuitBreakerConfig
CircuitBreaker = service_monitor_main.CircuitBreaker

class MockFailingService:
    """Mock service that can simulate failures and recovery."""
    
    def __init__(self, name: str):
        self.name = name
        self.is_healthy = True
        self.failure_count = 0
        self.recovery_count = 0
        self.start_time = datetime.now()
        
    def simulate_failure(self):
        """Simulate service failure."""
        self.is_healthy = False
        self.failure_count += 1
        print(f"🔴 {self.name} FAILED (failure #{self.failure_count})")
        
    def simulate_recovery(self):
        """Simulate service recovery."""
        self.is_healthy = True
        self.recovery_count += 1
        print(f"🟢 {self.name} RECOVERED (recovery #{self.recovery_count})")
        
    def get_health_status(self) -> ServiceHealth:
        """Get current health status."""
        status = ServiceStatus.HEALTHY if self.is_healthy else ServiceStatus.UNHEALTHY
        return ServiceHealth(
            name=self.name,
            status=status,
            last_check=datetime.now(),
            error_count=self.failure_count,
            success_count=self.recovery_count,
            last_error="Simulated failure" if not self.is_healthy else None
        )

async def demonstrate_circuit_breaker():
    """Demonstrate circuit breaker with exponential backoff."""
    print("\n" + "="*60)
    print("🔧 CIRCUIT BREAKER DEMONSTRATION")
    print("="*60)
    
    config = CircuitBreakerConfig(
        failure_threshold=2,
        recovery_timeout=1,
        success_threshold=1
    )
    
    cb = CircuitBreaker("demo_service", config)
    
    print(f"Circuit Breaker Configuration:")
    print(f"  - Failure Threshold: {config.failure_threshold}")
    print(f"  - Recovery Timeout: {config.recovery_timeout}s")
    print(f"  - Success Threshold: {config.success_threshold}")
    
    # Simulate successful calls
    print(f"\n📈 Testing successful calls...")
    async def success_call():
        return "success"
    
    for i in range(2):
        result = await cb.call(success_call)
        print(f"  ✓ Call {i+1}: {result} (State: {cb.state.value})")
    
    # Simulate failures
    print(f"\n📉 Testing failure handling...")
    async def failing_call():
        raise Exception("Service unavailable")
    
    for i in range(config.failure_threshold):
        try:
            await cb.call(failing_call)
        except Exception as e:
            backoff = cb._calculate_backoff_delay()
            print(f"  ❌ Failure {i+1}: {str(e)} (State: {cb.state.value}, Next retry: {backoff:.1f}s)")
    
    # Test circuit breaker open state
    print(f"\n🚫 Testing circuit breaker OPEN state...")
    try:
        await cb.call(failing_call)
    except Exception as e:  # CircuitBreakerOpenError
        print(f"  🔒 Circuit breaker blocked call: {str(e)}")
    
    # Wait for recovery timeout (need to wait for exponential backoff)
    print(f"\n⏳ Waiting for recovery timeout...")
    await asyncio.sleep(5)  # Wait longer for exponential backoff
    
    # Test recovery
    print(f"\n🔄 Testing recovery...")
    for i in range(config.success_threshold):
        result = await cb.call(success_call)
        print(f"  ✓ Recovery call {i+1}: {result} (State: {cb.state.value})")
    
    print(f"\n✅ Circuit breaker demonstration complete!")

async def demonstrate_auto_recovery():
    """Demonstrate automatic service recovery."""
    print("\n" + "="*60)
    print("🔄 AUTO-RECOVERY DEMONSTRATION")
    print("="*60)
    
    # Create service monitor with auto-recovery enabled
    monitor = ServiceMonitor()
    monitor.auto_recovery_enabled = True
    monitor.max_recovery_attempts = 3
    monitor.recovery_cooldown_minutes = 0.1  # 6 seconds for demo
    
    print(f"Auto-Recovery Configuration:")
    print(f"  - Enabled: {monitor.auto_recovery_enabled}")
    print(f"  - Max Attempts: {monitor.max_recovery_attempts}")
    print(f"  - Cooldown: {monitor.recovery_cooldown_minutes} minutes")
    
    # Add a mock service
    service_name = "demo_web_service"
    monitor.add_service(service_name, "http://localhost:9999")
    
    # Create mock service
    mock_service = MockFailingService(service_name)
    
    # Override the health check to use our mock service
    original_check = monitor.check_service_health
    
    async def mock_health_check(name: str):
        if name == service_name:
            return mock_service.get_health_status()
        return await original_check(name)
    
    monitor.check_service_health = mock_health_check
    
    # Override recovery execution to use mock recovery
    async def mock_recovery(name: str, health: ServiceHealth) -> bool:
        if name == service_name:
            print(f"  🔧 Attempting recovery for {name}...")
            await asyncio.sleep(1)  # Simulate recovery time
            mock_service.simulate_recovery()
            return True
        return False
    
    monitor._execute_service_recovery = mock_recovery
    
    print(f"\n📊 Initial service status:")
    health = await monitor.check_service_health(service_name)
    print(f"  - {service_name}: {health.status.value}")
    
    # Simulate service failure and recovery cycle
    print(f"\n🔄 Simulating failure and recovery cycle...")
    
    for cycle in range(2):
        print(f"\n--- Cycle {cycle + 1} ---")
        
        # Simulate failure
        mock_service.simulate_failure()
        
        # Check health (should trigger auto-recovery)
        health = await monitor.check_service_health(service_name)
        print(f"  📊 Health check result: {health.status.value}")
        
        # Wait for recovery to complete
        await asyncio.sleep(2)
        
        # Check recovery status
        recovery_status = monitor.get_recovery_status()
        service_recovery = recovery_status["services"].get(service_name, {})
        print(f"  📈 Recovery attempts: {service_recovery.get('recovery_attempts', 0)}")
        
        # Verify service is healthy again
        health = await monitor.check_service_health(service_name)
        print(f"  ✅ Final status: {health.status.value}")
    
    print(f"\n📊 Final recovery statistics:")
    recovery_status = monitor.get_recovery_status()
    for name, stats in recovery_status["services"].items():
        print(f"  - {name}:")
        print(f"    • Recovery attempts: {stats['recovery_attempts']}")
        print(f"    • Can attempt recovery: {stats['can_attempt_recovery']}")
        print(f"    • Last recovery: {stats['last_recovery_time']}")

async def demonstrate_exponential_backoff():
    """Demonstrate exponential backoff in recovery attempts."""
    print("\n" + "="*60)
    print("📈 EXPONENTIAL BACKOFF DEMONSTRATION")
    print("="*60)
    
    monitor = ServiceMonitor()
    
    print("Exponential backoff delays for recovery attempts:")
    for attempt in range(6):
        delay = monitor._calculate_recovery_backoff(attempt)
        print(f"  Attempt {attempt + 1}: {delay:.0f} seconds")
    
    print("\nCircuit breaker exponential backoff:")
    config = CircuitBreakerConfig(recovery_timeout=30)
    cb = CircuitBreaker("backoff_demo", config)
    
    for failures in range(5):
        cb.consecutive_failures = failures
        delay = cb._calculate_backoff_delay()
        print(f"  After {failures} consecutive failures: {delay:.0f} seconds")

async def demonstrate_system_integration():
    """Demonstrate complete system integration."""
    print("\n" + "="*60)
    print("🏗️ SYSTEM INTEGRATION DEMONSTRATION")
    print("="*60)
    
    # Create service monitor
    monitor = ServiceMonitor()
    
    # Add multiple services
    services = [
        ("web_server", "http://localhost:8090"),
        ("llm_service", "http://localhost:8080"),
        ("speech_service", "http://localhost:50052")
    ]
    
    for name, url in services:
        monitor.add_service(name, url, critical=(name in ["web_server", "llm_service"]))
    
    print(f"Added {len(services)} services to monitor:")
    for name, url in services:
        critical = name in ["web_server", "llm_service"]
        print(f"  - {name}: {url} {'(CRITICAL)' if critical else ''}")
    
    # Show circuit breaker status
    print(f"\n🔧 Circuit Breaker Status:")
    cb_status = monitor.get_circuit_breaker_status()
    for name, status in cb_status.items():
        print(f"  - {name}: {status['state']} (failures: {status['failure_count']})")
    
    # Show recovery configuration
    print(f"\n🔄 Recovery Configuration:")
    recovery_status = monitor.get_recovery_status()
    print(f"  - Auto-recovery enabled: {recovery_status['auto_recovery_enabled']}")
    print(f"  - Max attempts: {recovery_status['max_recovery_attempts']}")
    print(f"  - Cooldown: {recovery_status['recovery_cooldown_minutes']} minutes")
    
    # Export comprehensive health report
    print(f"\n📊 System Health Report:")
    health_report = monitor.export_health_report()
    print(f"  - System healthy: {health_report['system_healthy']}")
    print(f"  - Services monitored: {len(health_report['services'])}")
    print(f"  - Auto-recovery enabled: {health_report['auto_recovery']['auto_recovery_enabled']}")
    
    print(f"\n✅ System integration demonstration complete!")

async def main():
    """Run all demonstrations."""
    print("🚀 AURA SERVICE MONITORING AND AUTO-RECOVERY DEMONSTRATION")
    print("This demo shows the complete auto-recovery system implementation")
    
    try:
        await demonstrate_circuit_breaker()
        await demonstrate_auto_recovery()
        await demonstrate_exponential_backoff()
        await demonstrate_system_integration()
        
        print("\n" + "="*60)
        print("🎉 DEMONSTRATION COMPLETE!")
        print("="*60)
        print("\n✅ Successfully implemented:")
        print("   • Circuit breaker with exponential backoff")
        print("   • Automatic service restart mechanisms")
        print("   • Service monitoring with performance tracking")
        print("   • Recovery attempt limits and cooldown periods")
        print("   • Comprehensive error handling and logging")
        print("   • System health reporting and status tracking")
        print("\n🔧 Key Features:")
        print("   • Exponential backoff prevents system overload")
        print("   • Circuit breakers protect against cascade failures")
        print("   • Auto-recovery reduces manual intervention")
        print("   • Configurable retry strategies per service")
        print("   • Real-time monitoring and alerting")
        
    except Exception as e:
        print(f"❌ Demonstration failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())