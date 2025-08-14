#!/usr/bin/env python3
"""
Test script for comprehensive error recovery system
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

from core_modules.recovery_system import (
    get_recovery_system,
    RetryConfig,
    RetryStrategy,
    RecoveryWorkflow,
    with_retry,
    RetryMechanism
)
from core_modules.error_handler import (
    handle_error,
    ErrorSeverity,
    ErrorCategory
)
# from core_modules.service_integration import get_service_integration

class ComprehensiveRecoveryTester:
    """Test the comprehensive recovery system"""
    
    def __init__(self):
        self.test_results = []
        self.recovery_system = get_recovery_system()
    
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
    
    async def test_retry_mechanisms(self):
        """Test retry mechanisms with different strategies"""
        print("\n=== Testing Retry Mechanisms ===")
        
        # Test exponential backoff
        try:
            attempt_count = 0
            
            async def failing_operation():
                nonlocal attempt_count
                attempt_count += 1
                if attempt_count < 3:
                    raise ConnectionError(f"Attempt {attempt_count} failed")
                return f"Success on attempt {attempt_count}"
            
            retry_config = RetryConfig(
                max_attempts=5,
                strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
                base_delay=0.1,  # Fast for testing
                max_delay=1.0
            )
            
            retry_mechanism = RetryMechanism(retry_config)
            result = await retry_mechanism.execute_with_retry(
                failing_operation,
                operation_name="test_operation"
            )
            
            if result == "Success on attempt 3" and attempt_count == 3:
                self.log_test_result("Exponential backoff retry", True, f"Succeeded after {attempt_count} attempts")
            else:
                self.log_test_result("Exponential backoff retry", False, f"Unexpected result: {result}")
                
        except Exception as e:
            self.log_test_result("Exponential backoff retry", False, f"Exception: {e}")
        
        # Test retry decorator
        try:
            decorator_attempt_count = 0
            
            @with_retry(RetryConfig(max_attempts=3, base_delay=0.1))
            async def decorated_failing_operation():
                nonlocal decorator_attempt_count
                decorator_attempt_count += 1
                if decorator_attempt_count < 2:
                    raise ValueError(f"Decorator attempt {decorator_attempt_count} failed")
                return f"Decorator success on attempt {decorator_attempt_count}"
            
            result = await decorated_failing_operation()
            
            if "success" in result and decorator_attempt_count == 2:
                self.log_test_result("Retry decorator", True, f"Decorator succeeded after {decorator_attempt_count} attempts")
            else:
                self.log_test_result("Retry decorator", False, f"Unexpected decorator result: {result}")
                
        except Exception as e:
            self.log_test_result("Retry decorator", False, f"Decorator exception: {e}")
    
    async def test_recovery_workflows(self):
        """Test recovery workflow execution"""
        print("\n=== Testing Recovery Workflows ===")
        
        try:
            # Create a test error
            test_error = None
            try:
                raise ConnectionError("Test service connection failed")
            except Exception as e:
                test_error = handle_error(
                    exception=e,
                    severity=ErrorSeverity.HIGH,
                    category=ErrorCategory.SERVICE,
                    service="test_service",
                    auto_recover=True
                )
            
            # Find matching workflows
            workflows = self.recovery_system.workflow_manager.find_matching_workflows(test_error)
            
            if workflows:
                self.log_test_result("Workflow matching", True, f"Found {len(workflows)} matching workflows")
                
                # Execute recovery
                recovery_session = await self.recovery_system.workflow_manager.execute_recovery(test_error)
                
                if recovery_session:
                    self.log_test_result("Recovery execution", True, 
                                       f"Session {recovery_session.session_id} completed with status {recovery_session.status.value}")
                    
                    if recovery_session.attempts:
                        self.log_test_result("Recovery attempts", True, 
                                           f"Made {len(recovery_session.attempts)} recovery attempts")
                    else:
                        self.log_test_result("Recovery attempts", False, "No recovery attempts recorded")
                else:
                    self.log_test_result("Recovery execution", False, "No recovery session created")
            else:
                self.log_test_result("Workflow matching", False, "No matching workflows found")
                
        except Exception as e:
            self.log_test_result("Recovery workflows", False, f"Exception: {e}")
    
    async def test_custom_recovery_workflow(self):
        """Test custom recovery workflow registration and execution"""
        print("\n=== Testing Custom Recovery Workflow ===")
        
        try:
            # Create a custom recovery workflow
            custom_success = False
            
            async def custom_recovery_step(error, recovery_data):
                nonlocal custom_success
                recovery_data["custom_step_executed"] = True
                custom_success = True
                return True  # Indicate success
            
            custom_workflow = RecoveryWorkflow(
                workflow_id="test_custom_workflow",
                name="Test Custom Workflow",
                description="Test workflow for custom recovery",
                error_patterns=[
                    {"category": ErrorCategory.SYSTEM, "exception_types": ["TestCustomError"]}
                ],
                recovery_steps=[custom_recovery_step],
                retry_config=RetryConfig(max_attempts=1),
                priority=10  # High priority
            )
            
            # Register the workflow
            self.recovery_system.register_recovery_workflow(custom_workflow)
            self.log_test_result("Custom workflow registration", True, "Workflow registered successfully")
            
            # Create a matching error
            class TestCustomError(Exception):
                pass
            
            try:
                raise TestCustomError("Custom test error")
            except Exception as e:
                test_error = handle_error(
                    exception=e,
                    severity=ErrorSeverity.MEDIUM,
                    category=ErrorCategory.SYSTEM,
                    auto_recover=True
                )
            
            # Execute recovery
            recovery_session = await self.recovery_system.workflow_manager.execute_recovery(test_error)
            
            if recovery_session and custom_success:
                self.log_test_result("Custom workflow execution", True, 
                                   f"Custom workflow executed successfully")
            else:
                self.log_test_result("Custom workflow execution", False, 
                                   f"Custom workflow failed to execute properly")
                
        except Exception as e:
            self.log_test_result("Custom recovery workflow", False, f"Exception: {e}")
    
    async def test_error_reporting_and_alerting(self):
        """Test automatic error reporting and alerting"""
        print("\n=== Testing Error Reporting and Alerting ===")
        
        try:
            # Setup a test alert handler
            alert_received = False
            alert_data = None
            
            async def test_alert_handler(data):
                nonlocal alert_received, alert_data
                alert_received = True
                alert_data = data
            
            self.recovery_system.add_alert_handler(test_alert_handler)
            self.log_test_result("Alert handler registration", True, "Test alert handler registered")
            
            # Generate multiple high-severity errors to trigger alert
            for i in range(6):  # Threshold is 5 high errors in 5 minutes
                try:
                    raise RuntimeError(f"Test high severity error {i}")
                except Exception as e:
                    error = handle_error(
                        exception=e,
                        severity=ErrorSeverity.HIGH,
                        category=ErrorCategory.SYSTEM,
                        service="test_service"
                    )
                    
                    # Report error manually to test reporting
                    await self.recovery_system.error_reporter.report_error(error)
            
            # Give some time for alert processing
            await asyncio.sleep(0.1)
            
            if alert_received and alert_data:
                self.log_test_result("Error alerting", True, 
                                   f"Alert triggered with {alert_data.get('error_count', 0)} errors")
            else:
                self.log_test_result("Error alerting", False, "No alert was triggered")
                
        except Exception as e:
            self.log_test_result("Error reporting and alerting", False, f"Exception: {e}")
    
    async def test_service_integration_with_retry(self):
        """Test service integration with retry capabilities"""
        print("\n=== Testing Service Integration with Retry ===")
        
        try:
            # Test retry mechanism directly
            attempt_count = 0
            
            async def test_endpoint_with_retry():
                nonlocal attempt_count
                attempt_count += 1
                if attempt_count < 3:
                    raise ConnectionError(f"Endpoint attempt {attempt_count} failed")
                return {"success": True, "attempts": attempt_count}
            
            retry_config = RetryConfig(
                max_attempts=3,
                strategy=RetryStrategy.FIXED_DELAY,
                base_delay=0.1
            )
            
            retry_mechanism = RetryMechanism(retry_config)
            result = await retry_mechanism.execute_with_retry(
                test_endpoint_with_retry,
                operation_name="test_endpoint"
            )
            
            if result.get("success") and result.get("attempts") == 3:
                self.log_test_result("Service integration retry", True, 
                                   f"Endpoint succeeded after {attempt_count} attempts")
            else:
                self.log_test_result("Service integration retry", False, 
                                   f"Unexpected result: {result}")
                
        except Exception as e:
            self.log_test_result("Service integration with retry", False, f"Exception: {e}")
    
    async def test_system_statistics(self):
        """Test system statistics collection"""
        print("\n=== Testing System Statistics ===")
        
        try:
            stats = self.recovery_system.get_system_statistics()
            
            required_keys = ["workflow_statistics", "error_history_count", "active_recovery_sessions"]
            
            if all(key in stats for key in required_keys):
                self.log_test_result("System statistics", True, 
                                   f"Statistics collected with {len(stats)} top-level keys")
                
                # Check workflow statistics
                workflow_stats = stats["workflow_statistics"]
                if "total_workflows" in workflow_stats and workflow_stats["total_workflows"] > 0:
                    self.log_test_result("Workflow statistics", True, 
                                       f"Found {workflow_stats['total_workflows']} workflows")
                else:
                    self.log_test_result("Workflow statistics", False, "No workflows found in statistics")
            else:
                missing_keys = [key for key in required_keys if key not in stats]
                self.log_test_result("System statistics", False, f"Missing keys: {missing_keys}")
                
        except Exception as e:
            self.log_test_result("System statistics", False, f"Exception: {e}")
    
    async def run_all_tests(self):
        """Run all recovery system tests"""
        print("=" * 60)
        print("AURA Comprehensive Error Recovery System Test Suite")
        print("=" * 60)
        
        # Run tests
        await self.test_retry_mechanisms()
        await self.test_recovery_workflows()
        await self.test_custom_recovery_workflow()
        await self.test_error_reporting_and_alerting()
        await self.test_service_integration_with_retry()
        await self.test_system_statistics()
        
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
        
        print("\nComprehensive error recovery system test completed!")
        
        return failed_tests == 0

async def main():
    """Main test function"""
    tester = ComprehensiveRecoveryTester()
    success = await tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)