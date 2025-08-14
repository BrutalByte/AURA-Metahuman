#!/usr/bin/env python3
"""
Test script for structured error handling and logging system
"""

import asyncio
import sys
import os
import tempfile
import json
from pathlib import Path

# Add core modules to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../'))

from core_modules.structured_logging import (
    get_structured_logger, 
    CorrelationContext, 
    CorrelationManager,
    with_correlation
)
from core_modules.error_handler import (
    get_error_handler, 
    handle_error, 
    handle_exceptions,
    ErrorSeverity, 
    ErrorCategory
)
from core_modules.service_integration import get_service_integration

class StructuredErrorHandlingTester:
    """Test the structured error handling and logging system"""
    
    def __init__(self):
        self.test_results = []
        self.temp_dir = tempfile.mkdtemp()
        print(f"Test logs will be written to: {self.temp_dir}")
    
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
    
    def test_structured_logging(self):
        """Test structured logging functionality"""
        print("\n=== Testing Structured Logging ===")
        
        try:
            # Create a structured logger
            logger = get_structured_logger("test_logger", "test_service")
            
            # Test basic logging
            logger.info("Test message", test_data="value", number=42)
            self.log_test_result("Basic structured logging", True, "Logger created and message logged")
            
            # Test correlation context
            with CorrelationContext(user_id="user123", session_id="session456"):
                logger.info("Message with correlation", action="test_action")
                
                context = CorrelationManager.get_correlation_context()
                if 'user_id' in context and context['user_id'] == 'user123':
                    self.log_test_result("Correlation context", True, "Context properly set and retrieved")
                else:
                    self.log_test_result("Correlation context", False, "Context not properly set")
            
            # Test correlation decorator
            @with_correlation(user_id="user789")
            def test_decorated_function():
                logger.info("Inside decorated function")
                context = CorrelationManager.get_correlation_context()
                return context.get('user_id') == 'user789'
            
            if test_decorated_function():
                self.log_test_result("Correlation decorator", True, "Decorator properly sets context")
            else:
                self.log_test_result("Correlation decorator", False, "Decorator failed to set context")
                
        except Exception as e:
            self.log_test_result("Structured logging", False, f"Exception: {e}")
    
    def test_error_handling(self):
        """Test error handling functionality"""
        print("\n=== Testing Error Handling ===")
        
        try:
            error_handler = get_error_handler()
            
            # Test basic error handling
            try:
                raise ValueError("Test error message")
            except Exception as e:
                aura_error = handle_error(
                    exception=e,
                    severity=ErrorSeverity.MEDIUM,
                    category=ErrorCategory.SYSTEM,
                    service="test_service"
                )
                
                if aura_error.error_id and aura_error.message == "Test error message":
                    self.log_test_result("Basic error handling", True, f"Error ID: {aura_error.error_id}")
                else:
                    self.log_test_result("Basic error handling", False, "Error not properly structured")
            
            # Test error with correlation context
            with CorrelationContext(user_id="user123", request_id="req123"):
                try:
                    raise ConnectionError("Service connection failed")
                except Exception as e:
                    aura_error = handle_error(
                        exception=e,
                        severity=ErrorSeverity.HIGH,
                        category=ErrorCategory.SERVICE,
                        service="test_service"
                    )
                    
                    if (aura_error.context.correlation_id and 
                        aura_error.context.request_id == "req123"):
                        self.log_test_result("Error with correlation", True, "Correlation context captured")
                    else:
                        self.log_test_result("Error with correlation", False, "Correlation context not captured")
            
            # Test error decorator
            @handle_exceptions(
                severity=ErrorSeverity.MEDIUM,
                category=ErrorCategory.SYSTEM,
                service="test_service",
                reraise=False
            )
            def test_error_decorator():
                raise RuntimeError("Decorator test error")
            
            result = test_error_decorator()
            if result is None:  # Should return None when error is handled and not reraised
                self.log_test_result("Error decorator", True, "Decorator properly handled error")
            else:
                self.log_test_result("Error decorator", False, "Decorator did not handle error properly")
            
            # Test error statistics
            stats = error_handler.get_error_stats()
            if stats['total_errors'] >= 3:  # We've generated at least 3 errors
                self.log_test_result("Error statistics", True, f"Total errors: {stats['total_errors']}")
            else:
                self.log_test_result("Error statistics", False, f"Expected >= 3 errors, got {stats['total_errors']}")
                
        except Exception as e:
            self.log_test_result("Error handling", False, f"Exception: {e}")
    
    def test_service_integration(self):
        """Test service integration functionality"""
        print("\n=== Testing Service Integration ===")
        
        try:
            # Create service integration
            integration = get_service_integration("test_service")
            
            # Test service startup logging
            integration.log_service_start(version="1.0.0", port=8080)
            self.log_test_result("Service startup logging", True, "Service startup logged")
            
            # Test endpoint decorator
            @integration.service_endpoint()
            async def test_endpoint(data: str):
                integration.logger.info("Processing data", data_length=len(data))
                
                if data == "error":
                    raise ValueError("Test endpoint error")
                
                return {"result": f"processed_{data}"}
            
            # Test successful endpoint call
            async def test_endpoint_success():
                with integration.with_request_context(user_id="user123"):
                    result = await test_endpoint("hello")
                    return result == {"result": "processed_hello"}
            
            if asyncio.run(test_endpoint_success()):
                self.log_test_result("Service endpoint success", True, "Endpoint executed successfully")
            else:
                self.log_test_result("Service endpoint success", False, "Endpoint returned unexpected result")
            
            # Test endpoint error handling
            async def test_endpoint_error():
                with integration.with_request_context(user_id="user123"):
                    try:
                        await test_endpoint("error")
                        return False  # Should have raised an exception
                    except ValueError:
                        return True  # Exception was properly raised
                    except Exception:
                        return False  # Wrong exception type
            
            if asyncio.run(test_endpoint_error()):
                self.log_test_result("Service endpoint error handling", True, "Error properly handled and reraised")
            else:
                self.log_test_result("Service endpoint error handling", False, "Error not properly handled")
            
            # Test service shutdown logging
            integration.log_service_stop(reason="test_complete")
            self.log_test_result("Service shutdown logging", True, "Service shutdown logged")
            
        except Exception as e:
            self.log_test_result("Service integration", False, f"Exception: {e}")
    
    def test_correlation_propagation(self):
        """Test correlation ID propagation across function calls"""
        print("\n=== Testing Correlation Propagation ===")
        
        try:
            logger = get_structured_logger("correlation_test", "test_service")
            
            async def level_1_function():
                logger.info("Level 1 function")
                context_1 = CorrelationManager.get_correlation_context()
                
                result_2 = await level_2_function()
                
                context_1_after = CorrelationManager.get_correlation_context()
                
                # Context should be the same before and after
                return (context_1 == context_1_after and 
                       result_2 and 
                       context_1.get('correlation_id') is not None)
            
            async def level_2_function():
                logger.info("Level 2 function")
                context_2 = CorrelationManager.get_correlation_context()
                
                result_3 = await level_3_function()
                
                return result_3 and context_2.get('correlation_id') is not None
            
            async def level_3_function():
                logger.info("Level 3 function")
                context_3 = CorrelationManager.get_correlation_context()
                return context_3.get('correlation_id') is not None
            
            # Test correlation propagation
            async def test_propagation():
                with CorrelationContext(user_id="user123", session_id="session456"):
                    return await level_1_function()
            
            if asyncio.run(test_propagation()):
                self.log_test_result("Correlation propagation", True, "Correlation ID propagated through all levels")
            else:
                self.log_test_result("Correlation propagation", False, "Correlation ID not properly propagated")
                
        except Exception as e:
            self.log_test_result("Correlation propagation", False, f"Exception: {e}")
    
    async def test_error_recovery(self):
        """Test error recovery mechanisms"""
        print("\n=== Testing Error Recovery ===")
        
        try:
            error_handler = get_error_handler()
            
            # Register a test recovery handler
            recovery_called = False
            
            async def test_recovery_handler(error):
                nonlocal recovery_called
                recovery_called = True
                return True  # Indicate successful recovery
            
            error_handler.register_recovery_handler(
                ErrorCategory.SYSTEM,
                "TestError",
                test_recovery_handler
            )
            
            # Create a custom exception type for testing
            class TestError(Exception):
                pass
            
            # Test auto-recovery
            try:
                raise TestError("Test recovery error")
            except Exception as e:
                handle_error(
                    exception=e,
                    severity=ErrorSeverity.MEDIUM,
                    category=ErrorCategory.SYSTEM,
                    auto_recover=True
                )
            
            # Give recovery handler time to execute
            await asyncio.sleep(0.1)
            
            if recovery_called:
                self.log_test_result("Error recovery", True, "Recovery handler was called")
            else:
                self.log_test_result("Error recovery", False, "Recovery handler was not called")
                
        except Exception as e:
            self.log_test_result("Error recovery", False, f"Exception: {e}")
    
    async def run_all_tests(self):
        """Run all tests"""
        print("=" * 60)
        print("AURA Structured Error Handling and Logging Test Suite")
        print("=" * 60)
        
        # Run tests
        self.test_structured_logging()
        self.test_error_handling()
        self.test_service_integration()
        self.test_correlation_propagation()
        await self.test_error_recovery()
        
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
        
        print(f"\nTest logs written to: {self.temp_dir}")
        print("Structured error handling and logging test completed!")
        
        return failed_tests == 0

async def main():
    """Main test function"""
    tester = StructuredErrorHandlingTester()
    success = await tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)