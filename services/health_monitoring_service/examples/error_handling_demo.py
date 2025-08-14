"""
Demonstration of enhanced error handling and logging in the metrics collection system.

This script shows how the comprehensive error handling, retry logic, circuit breaker
patterns, and structured logging work together to provide resilient metrics collection.
"""

import asyncio
import logging
import time
from datetime import datetime
from typing import Dict, Any

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.metrics_error_handler import (
    MetricsErrorHandler,
    MetricsErrorType,
    RetryConfig,
    CircuitBreakerConfig,
    with_error_handling
)
from core.metrics_collector import MetricsCollector, CollectorConfig
from core.metrics_buffer import BufferConfig
from core.metrics_storage import StorageConfig


# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ErrorHandlingDemo:
    """Demonstration of error handling features."""
    
    def __init__(self):
        self.error_handler = MetricsErrorHandler("demo_service")
        self.demo_results = []
    
    async def demo_basic_error_handling(self):
        """Demonstrate basic error handling functionality."""
        logger.info("=== Demo 1: Basic Error Handling ===")
        
        try:
            raise ValueError("This is a test error")
        except Exception as e:
            error_info = await self.error_handler.handle_error(
                error=e,
                error_type=MetricsErrorType.COLLECTION_ERROR,
                component="demo",
                operation="basic_test",
                context={"demo": "basic_error_handling"},
                severity="medium"
            )
            
            logger.info(f"Error handled with ID: {error_info.get('timestamp')}")
            self.demo_results.append("Basic error handling: SUCCESS")
    
    async def demo_retry_logic(self):
        """Demonstrate retry logic with exponential backoff."""
        logger.info("=== Demo 2: Retry Logic with Exponential Backoff ===")
        
        attempt_count = 0
        
        async def flaky_operation():
            nonlocal attempt_count
            attempt_count += 1
            logger.info(f"Attempt {attempt_count}")
            
            if attempt_count < 3:
                raise ConnectionError(f"Temporary failure on attempt {attempt_count}")
            return f"Success on attempt {attempt_count}"
        
        try:
            config = RetryConfig(
                max_attempts=5,
                base_delay=0.1,  # Short delay for demo
                max_delay=2.0,
                exponential_base=2.0,
                jitter=True
            )
            
            result = await self.error_handler.retry_with_backoff(
                flaky_operation,
                config,
                MetricsErrorType.NETWORK_ERROR,
                "network",
                "connect"
            )
            
            logger.info(f"Retry result: {result}")
            self.demo_results.append("Retry logic: SUCCESS")
            
        except Exception as e:
            logger.error(f"Retry failed: {e}")
            self.demo_results.append("Retry logic: FAILED")
    
    async def demo_circuit_breaker(self):
        """Demonstrate circuit breaker pattern."""
        logger.info("=== Demo 3: Circuit Breaker Pattern ===")
        
        # Create circuit breaker with low thresholds for demo
        config = CircuitBreakerConfig(
            failure_threshold=2,
            recovery_timeout=1.0,
            success_threshold=1,
            timeout=0.5
        )
        
        cb = self.error_handler.create_circuit_breaker("demo_service", config)
        
        async def failing_service():
            raise Exception("Service is down")
        
        async def working_service():
            return "Service is working"
        
        # Trip the circuit breaker
        logger.info("Tripping circuit breaker...")
        for i in range(3):
            try:
                await cb.call(failing_service)
            except Exception as e:
                logger.info(f"Call {i+1} failed: {e}")
        
        logger.info(f"Circuit breaker state: {cb.state.value}")
        
        # Try to call through open circuit
        try:
            await cb.call(working_service)
        except Exception as e:
            logger.info(f"Circuit breaker rejected call: {e}")
        
        # Wait for recovery timeout
        logger.info("Waiting for recovery timeout...")
        await asyncio.sleep(1.1)
        
        # Try again - should transition to half-open and then closed
        try:
            result = await cb.call(working_service)
            logger.info(f"Circuit breaker recovered: {result}")
            logger.info(f"Final circuit breaker state: {cb.state.value}")
            self.demo_results.append("Circuit breaker: SUCCESS")
        except Exception as e:
            logger.error(f"Circuit breaker recovery failed: {e}")
            self.demo_results.append("Circuit breaker: FAILED")
    
    async def demo_error_context_manager(self):
        """Demonstrate error context manager."""
        logger.info("=== Demo 4: Error Context Manager ===")
        
        try:
            async with self.error_handler.error_context(
                "demo_component", 
                "context_test", 
                MetricsErrorType.VALIDATION_ERROR
            ):
                # Simulate some work
                await asyncio.sleep(0.1)
                raise ValueError("Error within context")
                
        except ValueError:
            logger.info("Error was handled by context manager")
            self.demo_results.append("Error context manager: SUCCESS")
    
    @with_error_handling(
        MetricsErrorType.AGGREGATION_ERROR,
        "demo_component",
        "decorated_operation",
        severity="low",
        retry_config=RetryConfig(max_attempts=2, base_delay=0.05)
    )
    async def demo_error_decorator(self):
        """Demonstrate error handling decorator."""
        logger.info("=== Demo 5: Error Handling Decorator ===")
        
        # This will be retried automatically
        if not hasattr(self, '_decorator_attempt'):
            self._decorator_attempt = 0
        
        self._decorator_attempt += 1
        
        if self._decorator_attempt < 2:
            raise RuntimeError(f"Decorator test failure {self._decorator_attempt}")
        
        logger.info("Decorator test succeeded after retry")
        self.demo_results.append("Error decorator: SUCCESS")
        return "Decorator success"
    
    async def demo_metrics_collector_integration(self):
        """Demonstrate error handling integration with MetricsCollector."""
        logger.info("=== Demo 6: MetricsCollector Integration ===")
        
        try:
            # Create collector with error handling
            config = CollectorConfig(
                buffer_config=BufferConfig(max_size=100),
                storage_config=StorageConfig(max_retries=2),
                enable_real_time_processing=False  # Disable for demo
            )
            
            collector = MetricsCollector(config)
            
            # Mock the storage to simulate failures
            original_storage = collector.storage
            
            class MockStorage:
                def __init__(self):
                    self.call_count = 0
                
                async def start(self):
                    self.call_count += 1
                    if self.call_count < 2:
                        raise ConnectionError("Storage not ready")
                    logger.info("Storage started successfully after retry")
                
                async def stop(self):
                    pass
            
            collector.storage = MockStorage()
            collector.aggregator = None  # Disable for demo
            
            # Initialize with retry logic
            await collector.initialize()
            
            # Collect some metrics
            metrics = {
                "cpu_usage": {"value": 75.5, "type": "gauge"},
                "memory_usage": {"value": 1024, "type": "gauge"},
                "disk_io": {"value": 150, "type": "counter"}
            }
            
            # This would normally work with real storage
            logger.info("MetricsCollector initialized with error handling")
            
            # Get error statistics
            stats = collector.get_collector_stats()
            logger.info(f"Error stats: {stats.get('error_stats', {})}")
            
            self.demo_results.append("MetricsCollector integration: SUCCESS")
            
        except Exception as e:
            logger.error(f"MetricsCollector demo failed: {e}")
            self.demo_results.append("MetricsCollector integration: FAILED")
    
    def print_error_statistics(self):
        """Print comprehensive error statistics."""
        logger.info("=== Error Statistics ===")
        
        stats = self.error_handler.get_error_stats()
        logger.info(f"Total errors: {stats['total_errors']}")
        logger.info(f"Errors by type: {stats['errors_by_type']}")
        logger.info(f"Errors by component: {stats['errors_by_component']}")
        logger.info(f"Retry attempts: {stats['retry_attempts']}")
        logger.info(f"Successful retries: {stats['successful_retries']}")
        logger.info(f"Error rate per minute: {stats['error_rate_per_minute']:.2f}")
        
        # Show recent errors
        recent_errors = self.error_handler.get_recent_errors(limit=3)
        logger.info(f"Recent errors ({len(recent_errors)}):")
        for error in recent_errors:
            logger.info(f"  - {error['component']}.{error['operation']}: {error['message']}")
    
    def print_demo_results(self):
        """Print demo results summary."""
        logger.info("=== Demo Results Summary ===")
        for result in self.demo_results:
            logger.info(f"  ✓ {result}")


async def main():
    """Run the error handling demonstration."""
    logger.info("Starting Enhanced Error Handling and Logging Demo")
    logger.info("=" * 60)
    
    demo = ErrorHandlingDemo()
    
    try:
        # Run all demonstrations
        await demo.demo_basic_error_handling()
        await demo.demo_retry_logic()
        await demo.demo_circuit_breaker()
        await demo.demo_error_context_manager()
        await demo.demo_error_decorator()
        await demo.demo_metrics_collector_integration()
        
        # Print statistics and results
        demo.print_error_statistics()
        demo.print_demo_results()
        
        logger.info("=" * 60)
        logger.info("Demo completed successfully!")
        
    except Exception as e:
        logger.error(f"Demo failed with error: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())