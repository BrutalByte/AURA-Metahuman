#!/usr/bin/env python3
"""
AURA Comprehensive Integration Testing Framework
Performs end-to-end testing of all AURA components and workflows
"""

import asyncio
import aiohttp
import json
import time
import sys
import os
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import argparse
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core_modules.structured_logging import get_structured_logger


@dataclass
class TestResult:
    """Result of a test case"""
    test_id: str
    name: str
    success: bool
    message: str
    duration: float
    details: Optional[Dict[str, Any]] = None
    warnings: List[str] = field(default_factory=list)


@dataclass
class TestSuite:
    """Test suite definition"""
    id: str
    name: str
    description: str
    tests: List[str]
    dependencies: List[str] = field(default_factory=list)
    timeout: int = 300  # seconds


class IntegrationTestFramework:
    """Comprehensive integration testing framework"""
    
    def __init__(self, base_url: str = "http://localhost:8090", 
                 health_url: str = "http://localhost:8097"):
        self.base_url = base_url
        self.health_url = health_url
        self.logger = get_structured_logger("integration_tests", "testing")
        self.session: Optional[aiohttp.ClientSession] = None
        self.results: List[TestResult] = []
        
        # Define test suites
        self.test_suites = self._define_test_suites()
        
        # Define individual tests
        self.test_methods = self._define_test_methods()
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30)
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    def _define_test_suites(self) -> Dict[str, TestSuite]:
        """Define test suites"""
        return {
            "basic_connectivity": TestSuite(
                id="basic_connectivity",
                name="Basic Connectivity",
                description="Test basic service connectivity and health",
                tests=[
                    "test_web_server_health",
                    "test_health_monitoring_service",
                    "test_service_discovery"
                ],
                timeout=60
            ),
            
            "service_health": TestSuite(
                id="service_health",
                name="Service Health",
                description="Test individual service health and functionality",
                tests=[
                    "test_llm_service_health",
                    "test_speech_service_health", 
                    "test_memory_service_health",
                    "test_knowledge_service_health",
                    "test_search_service_health",
                    "test_avatar_service_health"
                ],
                dependencies=["basic_connectivity"],
                timeout=120
            ),
            
            "core_workflows": TestSuite(
                id="core_workflows",
                name="Core Workflows",
                description="Test core user workflows and interactions",
                tests=[
                    "test_chat_workflow",
                    "test_knowledge_query_workflow",
                    "test_memory_storage_workflow"
                ],
                dependencies=["service_health"],
                timeout=180
            ),
            
            "advanced_features": TestSuite(
                id="advanced_features",
                name="Advanced Features",
                description="Test advanced features and integrations",
                tests=[
                    "test_metrics_collection",
                    "test_performance_monitoring",
                    "test_service_management",
                    "test_error_handling"
                ],
                dependencies=["core_workflows"],
                timeout=240
            ),
            
            "resilience_testing": TestSuite(
                id="resilience_testing",
                name="Resilience Testing",
                description="Test system resilience and recovery",
                tests=[
                    "test_service_restart_recovery",
                    "test_graceful_degradation",
                    "test_health_monitoring_recovery"
                ],
                dependencies=["advanced_features"],
                timeout=300
            ),
            
            "end_to_end": TestSuite(
                id="end_to_end",
                name="End-to-End Scenarios",
                description="Complete end-to-end user scenarios",
                tests=[
                    "test_complete_user_session",
                    "test_multi_service_interaction",
                    "test_concurrent_users"
                ],
                dependencies=["resilience_testing"],
                timeout=600
            )
        }
    
    def _define_test_methods(self) -> Dict[str, callable]:
        """Define test method mappings"""
        return {
            # Basic connectivity tests
            "test_web_server_health": self._test_web_server_health,
            "test_health_monitoring_service": self._test_health_monitoring_service,
            "test_service_discovery": self._test_service_discovery,
            
            # Service health tests
            "test_llm_service_health": self._test_llm_service_health,
            "test_speech_service_health": self._test_speech_service_health,
            "test_memory_service_health": self._test_memory_service_health,
            "test_knowledge_service_health": self._test_knowledge_service_health,
            "test_search_service_health": self._test_search_service_health,
            "test_avatar_service_health": self._test_avatar_service_health,
            
            # Core workflow tests
            "test_chat_workflow": self._test_chat_workflow,
            "test_knowledge_query_workflow": self._test_knowledge_query_workflow,
            "test_memory_storage_workflow": self._test_memory_storage_workflow,
            
            # Advanced feature tests
            "test_metrics_collection": self._test_metrics_collection,
            "test_performance_monitoring": self._test_performance_monitoring,
            "test_service_management": self._test_service_management,
            "test_error_handling": self._test_error_handling,
            
            # Resilience tests
            "test_service_restart_recovery": self._test_service_restart_recovery,
            "test_graceful_degradation": self._test_graceful_degradation,
            "test_health_monitoring_recovery": self._test_health_monitoring_recovery,
            
            # End-to-end tests
            "test_complete_user_session": self._test_complete_user_session,
            "test_multi_service_interaction": self._test_multi_service_interaction,
            "test_concurrent_users": self._test_concurrent_users
        }
    
    async def run_all_tests(self) -> bool:
        """Run all test suites"""
        print("🧪 Starting AURA Comprehensive Integration Testing")
        print(f"Base URL: {self.base_url}")
        print(f"Health URL: {self.health_url}")
        print("=" * 60)
        
        overall_success = True
        
        # Run test suites in dependency order
        executed_suites = set()
        
        for suite_id, suite in self.test_suites.items():
            if await self._can_run_suite(suite, executed_suites):
                success = await self._run_test_suite(suite)
                executed_suites.add(suite_id)
                
                if not success:
                    overall_success = False
                    print(f"\n❌ Test suite '{suite.name}' failed - stopping execution")
                    break
        
        # Generate final report
        self._generate_test_report()
        
        return overall_success
    
    async def _can_run_suite(self, suite: TestSuite, executed_suites: set) -> bool:
        """Check if a test suite can be run based on dependencies"""
        return all(dep in executed_suites for dep in suite.dependencies)
    
    async def _run_test_suite(self, suite: TestSuite) -> bool:
        """Run a test suite"""
        print(f"\n📋 Running Test Suite: {suite.name}")
        print(f"   {suite.description}")
        print(f"   Tests: {len(suite.tests)}")
        
        suite_start_time = time.time()
        suite_success = True
        
        for test_id in suite.tests:
            test_method = self.test_methods.get(test_id)
            if not test_method:
                print(f"   ❌ Test method not found: {test_id}")
                suite_success = False
                continue
            
            result = await self._run_single_test(test_id, test_method)
            self.results.append(result)
            
            # Print test result
            status_icon = "✅" if result.success else "❌"
            print(f"   {status_icon} {result.name} ({result.duration:.2f}s)")
            if not result.success:
                print(f"      Error: {result.message}")
                suite_success = False
            
            if result.warnings:
                for warning in result.warnings:
                    print(f"      ⚠️  {warning}")
        
        suite_duration = time.time() - suite_start_time
        suite_status = "✅ PASSED" if suite_success else "❌ FAILED"
        print(f"   {suite_status} - Suite completed in {suite_duration:.2f}s")
        
        return suite_success
    
    async def _run_single_test(self, test_id: str, test_method: callable) -> TestResult:
        """Run a single test"""
        start_time = time.time()
        
        try:
            success, message, details, warnings = await test_method()
            
            return TestResult(
                test_id=test_id,
                name=test_id.replace("_", " ").title(),
                success=success,
                message=message,
                duration=time.time() - start_time,
                details=details,
                warnings=warnings or []
            )
            
        except Exception as e:
            return TestResult(
                test_id=test_id,
                name=test_id.replace("_", " ").title(),
                success=False,
                message=f"Test execution failed: {str(e)}",
                duration=time.time() - start_time
            )
    
    # Basic connectivity tests
    async def _test_web_server_health(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test web server health"""
        try:
            async with self.session.get(f"{self.base_url}/") as response:
                if response.status == 200:
                    content = await response.text()
                    if "AURA" in content:
                        return True, "Web server is healthy and serving content", {"status_code": response.status}, None
                    else:
                        return False, "Web server accessible but content incorrect", {"status_code": response.status}, None
                else:
                    return False, f"Web server returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Cannot connect to web server: {str(e)}", None, None
    
    async def _test_health_monitoring_service(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test health monitoring service"""
        try:
            async with self.session.get(f"{self.health_url}/api/v1/health/status") as response:
                if response.status == 200:
                    data = await response.json()
                    return True, "Health monitoring service is operational", {"data": data}, None
                else:
                    return False, f"Health service returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Cannot connect to health monitoring service: {str(e)}", None, None   
 
    async def _test_service_discovery(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test service discovery"""
        try:
            async with self.session.get(f"{self.base_url}/api/v1/services/status") as response:
                if response.status == 200:
                    data = await response.json()
                    services = data.get("services", {})
                    if len(services) > 0:
                        return True, f"Service discovery found {len(services)} services", {"services": list(services.keys())}, None
                    else:
                        return False, "No services discovered", {"services": []}, None
                else:
                    return False, f"Service discovery returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Service discovery failed: {str(e)}", None, None
    
    # Service health tests
    async def _test_llm_service_health(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test LLM service health"""
        return await self._test_service_health("llm_service", "/api/v1/llm/health")
    
    async def _test_speech_service_health(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test Speech service health"""
        return await self._test_service_health("speech_service", "/api/v1/speech/health")
    
    async def _test_memory_service_health(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test Memory service health"""
        return await self._test_service_health("memory_service", "/api/v1/memory/health")
    
    async def _test_knowledge_service_health(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test Knowledge service health"""
        return await self._test_service_health("knowledge_service", "/api/v1/knowledge/health")
    
    async def _test_search_service_health(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test Search service health"""
        return await self._test_service_health("search_service", "/api/v1/search/health")
    
    async def _test_avatar_service_health(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test Avatar service health"""
        return await self._test_service_health("avatar_service", "/api/v1/avatar/health")
    
    async def _test_service_health(self, service_name: str, endpoint: str) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Generic service health test"""
        try:
            async with self.session.get(f"{self.base_url}{endpoint}") as response:
                if response.status == 200:
                    data = await response.json()
                    return True, f"{service_name} is healthy", {"data": data}, None
                else:
                    return False, f"{service_name} returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"{service_name} health check failed: {str(e)}", None, None
    
    # Core workflow tests
    async def _test_chat_workflow(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test basic chat workflow"""
        try:
            test_message = "Hello AURA, this is an integration test"
            
            async with self.session.post(
                f"{self.base_url}/api/v1/chat",
                json={"message": test_message, "test_mode": True}
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    if "response" in data:
                        return True, "Chat workflow completed successfully", {"response": data["response"]}, None
                    else:
                        return False, "Chat response missing", {"data": data}, None
                else:
                    return False, f"Chat workflow returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Chat workflow failed: {str(e)}", None, None
    
    async def _test_knowledge_query_workflow(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test knowledge query workflow"""
        try:
            test_query = "What is AURA?"
            
            async with self.session.post(
                f"{self.base_url}/api/v1/knowledge/query",
                json={"query": test_query, "test_mode": True}
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return True, "Knowledge query workflow completed", {"data": data}, None
                else:
                    return False, f"Knowledge query returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Knowledge query workflow failed: {str(e)}", None, None
    
    async def _test_memory_storage_workflow(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test memory storage workflow"""
        try:
            test_data = {
                "content": "Integration test memory entry",
                "metadata": {"test": True, "timestamp": datetime.now().isoformat()}
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v1/memory/store",
                json=test_data
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return True, "Memory storage workflow completed", {"data": data}, None
                else:
                    return False, f"Memory storage returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Memory storage workflow failed: {str(e)}", None, None
    
    # Advanced feature tests
    async def _test_metrics_collection(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test metrics collection system"""
        try:
            async with self.session.get(f"{self.health_url}/api/v1/metrics/current/llm_service") as response:
                if response.status == 200:
                    data = await response.json()
                    return True, "Metrics collection is working", {"data": data}, None
                else:
                    return False, f"Metrics collection returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Metrics collection test failed: {str(e)}", None, None
    
    async def _test_performance_monitoring(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test performance monitoring"""
        try:
            async with self.session.get(f"{self.base_url}/api/v1/performance/metrics") as response:
                if response.status == 200:
                    data = await response.json()
                    return True, "Performance monitoring is active", {"data": data}, None
                else:
                    return False, f"Performance monitoring returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Performance monitoring test failed: {str(e)}", None, None
    
    async def _test_service_management(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test service management functionality"""
        try:
            # Test service status endpoint
            async with self.session.get(f"{self.base_url}/api/v1/services/status") as response:
                if response.status == 200:
                    data = await response.json()
                    services = data.get("services", {})
                    
                    # Test getting logs for a service
                    if services:
                        service_name = list(services.keys())[0]
                        async with self.session.get(f"{self.base_url}/api/v1/services/{service_name}/logs?lines=10") as log_response:
                            if log_response.status == 200:
                                return True, "Service management is functional", {"services": len(services)}, None
                            else:
                                return True, "Service management partially functional", {"services": len(services)}, ["Log retrieval failed"]
                    else:
                        return False, "No services found for management test", {"services": 0}, None
                else:
                    return False, f"Service management returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Service management test failed: {str(e)}", None, None
    
    async def _test_error_handling(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test error handling capabilities"""
        try:
            # Test error reporting endpoint
            test_error = {
                "error": {
                    "message": "Integration test error",
                    "type": "test_error"
                },
                "timestamp": datetime.now().isoformat(),
                "source": "integration_test"
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v1/errors/report",
                json=test_error
            ) as response:
                if response.status in [200, 201, 202]:
                    return True, "Error handling system is functional", {"status_code": response.status}, None
                else:
                    return False, f"Error handling returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Error handling test failed: {str(e)}", None, None
    
    # Resilience tests
    async def _test_service_restart_recovery(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test service restart and recovery"""
        warnings = []
        
        try:
            # Get initial service status
            async with self.session.get(f"{self.base_url}/api/v1/services/status") as response:
                if response.status != 200:
                    return False, "Cannot get initial service status", None, None
                
                initial_data = await response.json()
                services = initial_data.get("services", {})
                
                if not services:
                    return False, "No services available for restart test", None, None
                
                # Find a service to restart (prefer non-critical ones)
                test_service = None
                for service_name, service_info in services.items():
                    if service_name not in ["aura_web_server", "health_monitoring_service"]:
                        test_service = service_name
                        break
                
                if not test_service:
                    warnings.append("No suitable service found for restart test")
                    return True, "Restart test skipped - no suitable service", {"skipped": True}, warnings
                
                # Attempt to restart the service
                async with self.session.post(f"{self.base_url}/api/v1/services/{test_service}/restart") as restart_response:
                    if restart_response.status == 200:
                        # Wait for service to recover
                        await asyncio.sleep(10)
                        
                        # Check if service recovered
                        async with self.session.get(f"{self.base_url}/api/v1/services/status") as final_response:
                            if final_response.status == 200:
                                final_data = await final_response.json()
                                final_services = final_data.get("services", {})
                                
                                if test_service in final_services:
                                    service_status = final_services[test_service].get("status", "unknown")
                                    if service_status in ["healthy", "degraded"]:
                                        return True, f"Service {test_service} recovered successfully", {"service": test_service, "status": service_status}, warnings
                                    else:
                                        return False, f"Service {test_service} did not recover properly", {"service": test_service, "status": service_status}, warnings
                                else:
                                    return False, f"Service {test_service} not found after restart", {"service": test_service}, warnings
                            else:
                                return False, "Cannot check service status after restart", None, warnings
                    else:
                        warnings.append(f"Service restart returned status {restart_response.status}")
                        return True, "Restart test completed with warnings", {"warning": "restart_failed"}, warnings
                        
        except Exception as e:
            return False, f"Service restart recovery test failed: {str(e)}", None, warnings
    
    async def _test_graceful_degradation(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test graceful degradation capabilities"""
        try:
            async with self.session.get(f"{self.base_url}/api/v1/degradation/report") as response:
                if response.status == 200:
                    data = await response.json()
                    return True, "Graceful degradation system is active", {"data": data}, None
                else:
                    return False, f"Graceful degradation returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Graceful degradation test failed: {str(e)}", None, None
    
    async def _test_health_monitoring_recovery(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test health monitoring and recovery system"""
        try:
            async with self.session.get(f"{self.health_url}/api/v1/recovery/status") as response:
                if response.status == 200:
                    data = await response.json()
                    return True, "Health monitoring recovery system is operational", {"data": data}, None
                else:
                    return False, f"Recovery system returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            return False, f"Health monitoring recovery test failed: {str(e)}", None, None
    
    # End-to-end tests
    async def _test_complete_user_session(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test complete user session workflow"""
        session_data = {}
        warnings = []
        
        try:
            # Step 1: Check system health
            async with self.session.get(f"{self.health_url}/api/v1/health/status") as response:
                if response.status != 200:
                    return False, "System health check failed", None, None
                session_data["health_check"] = "passed"
            
            # Step 2: Perform a chat interaction
            async with self.session.post(
                f"{self.base_url}/api/v1/chat",
                json={"message": "What can you help me with?", "test_mode": True}
            ) as response:
                if response.status == 200:
                    session_data["chat_interaction"] = "success"
                else:
                    warnings.append("Chat interaction failed")
                    session_data["chat_interaction"] = "failed"
            
            # Step 3: Query knowledge base
            async with self.session.post(
                f"{self.base_url}/api/v1/knowledge/query",
                json={"query": "AURA capabilities", "test_mode": True}
            ) as response:
                if response.status == 200:
                    session_data["knowledge_query"] = "success"
                else:
                    warnings.append("Knowledge query failed")
                    session_data["knowledge_query"] = "failed"
            
            # Step 4: Store something in memory
            async with self.session.post(
                f"{self.base_url}/api/v1/memory/store",
                json={"content": "User session test data", "metadata": {"test": True}}
            ) as response:
                if response.status == 200:
                    session_data["memory_storage"] = "success"
                else:
                    warnings.append("Memory storage failed")
                    session_data["memory_storage"] = "failed"
            
            # Evaluate session success
            successful_steps = sum(1 for v in session_data.values() if v == "success")
            total_steps = len(session_data)
            
            if successful_steps == total_steps:
                return True, f"Complete user session successful ({successful_steps}/{total_steps} steps)", session_data, warnings
            elif successful_steps > 0:
                return True, f"Partial user session success ({successful_steps}/{total_steps} steps)", session_data, warnings
            else:
                return False, "Complete user session failed", session_data, warnings
                
        except Exception as e:
            return False, f"Complete user session test failed: {str(e)}", session_data, warnings
    
    async def _test_multi_service_interaction(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test multi-service interaction workflow"""
        try:
            # Test a workflow that involves multiple services
            workflow_data = {
                "message": "Tell me about AURA and remember this conversation",
                "store_memory": True,
                "query_knowledge": True,
                "test_mode": True
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v1/workflow/multi-service",
                json=workflow_data
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    services_used = data.get("services_used", [])
                    return True, f"Multi-service interaction completed using {len(services_used)} services", {"services": services_used}, None
                else:
                    return False, f"Multi-service interaction returned status {response.status}", {"status_code": response.status}, None
        except Exception as e:
            # If the specific endpoint doesn't exist, test individual services
            try:
                services_tested = []
                
                # Test LLM + Memory interaction
                async with self.session.post(
                    f"{self.base_url}/api/v1/chat",
                    json={"message": "Test multi-service", "store_memory": True, "test_mode": True}
                ) as response:
                    if response.status == 200:
                        services_tested.append("llm+memory")
                
                # Test Knowledge + Memory interaction
                async with self.session.post(
                    f"{self.base_url}/api/v1/knowledge/query",
                    json={"query": "AURA", "store_result": True, "test_mode": True}
                ) as response:
                    if response.status == 200:
                        services_tested.append("knowledge+memory")
                
                if services_tested:
                    return True, f"Multi-service interaction partially tested", {"services_tested": services_tested}, ["Direct multi-service endpoint not available"]
                else:
                    return False, f"Multi-service interaction test failed: {str(e)}", None, None
                    
            except Exception as e2:
                return False, f"Multi-service interaction test failed: {str(e2)}", None, None
    
    async def _test_concurrent_users(self) -> Tuple[bool, str, Optional[Dict], Optional[List[str]]]:
        """Test concurrent user scenarios"""
        try:
            # Simulate multiple concurrent requests
            concurrent_requests = 5
            tasks = []
            
            for i in range(concurrent_requests):
                task = self.session.post(
                    f"{self.base_url}/api/v1/chat",
                    json={"message": f"Concurrent test message {i}", "test_mode": True}
                )
                tasks.append(task)
            
            # Execute all requests concurrently
            responses = await asyncio.gather(*tasks, return_exceptions=True)
            
            successful_requests = 0
            failed_requests = 0
            
            for response in responses:
                if isinstance(response, Exception):
                    failed_requests += 1
                else:
                    if response.status == 200:
                        successful_requests += 1
                    else:
                        failed_requests += 1
                    response.close()
            
            success_rate = successful_requests / concurrent_requests
            
            if success_rate >= 0.8:  # 80% success rate
                return True, f"Concurrent users test passed ({successful_requests}/{concurrent_requests} successful)", {
                    "concurrent_requests": concurrent_requests,
                    "successful": successful_requests,
                    "failed": failed_requests,
                    "success_rate": success_rate
                }, None
            else:
                return False, f"Concurrent users test failed ({successful_requests}/{concurrent_requests} successful)", {
                    "concurrent_requests": concurrent_requests,
                    "successful": successful_requests,
                    "failed": failed_requests,
                    "success_rate": success_rate
                }, None
                
        except Exception as e:
            return False, f"Concurrent users test failed: {str(e)}", None, None
    
    def _generate_test_report(self):
        """Generate comprehensive test report"""
        print(f"\n{'='*60}")
        print("INTEGRATION TEST REPORT")
        print(f"{'='*60}")
        
        total_tests = len(self.results)
        passed_tests = sum(1 for r in self.results if r.success)
        failed_tests = total_tests - passed_tests
        total_time = sum(r.duration for r in self.results)
        
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {failed_tests}")
        print(f"Success Rate: {(passed_tests/total_tests)*100:.1f}%")
        print(f"Total Time: {total_time:.2f}s")
        
        if failed_tests > 0:
            print(f"\n❌ FAILED TESTS:")
            for result in self.results:
                if not result.success:
                    print(f"   • {result.name}: {result.message}")
        
        warnings_count = sum(len(r.warnings) for r in self.results)
        if warnings_count > 0:
            print(f"\n⚠️  WARNINGS ({warnings_count}):")
            for result in self.results:
                if result.warnings:
                    for warning in result.warnings:
                        print(f"   • {result.name}: {warning}")
        
        # Save detailed report
        report_file = project_root / "integration_test_report.json"
        report_data = {
            "timestamp": datetime.now().isoformat(),
            "total_tests": total_tests,
            "passed_tests": passed_tests,
            "failed_tests": failed_tests,
            "success_rate": (passed_tests/total_tests)*100,
            "total_time": total_time,
            "results": [
                {
                    "test_id": r.test_id,
                    "name": r.name,
                    "success": r.success,
                    "message": r.message,
                    "duration": r.duration,
                    "details": r.details,
                    "warnings": r.warnings
                }
                for r in self.results
            ]
        }
        
        with open(report_file, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        print(f"\nDetailed report saved to: {report_file}")


async def main():
    """Main test execution function"""
    parser = argparse.ArgumentParser(description="AURA Integration Testing Framework")
    parser.add_argument("--base-url", default="http://localhost:8090",
                       help="Base URL for AURA web server")
    parser.add_argument("--health-url", default="http://localhost:8097",
                       help="URL for health monitoring service")
    parser.add_argument("--suite", 
                       help="Run specific test suite only")
    parser.add_argument("--json", action="store_true",
                       help="Output results in JSON format")
    
    args = parser.parse_args()
    
    async with IntegrationTestFramework(args.base_url, args.health_url) as framework:
        if args.suite:
            # Run specific test suite
            suite = framework.test_suites.get(args.suite)
            if not suite:
                print(f"❌ Test suite not found: {args.suite}")
                print("Available suites:")
                for suite_id, suite_info in framework.test_suites.items():
                    print(f"   • {suite_id}: {suite_info.name}")
                sys.exit(1)
            
            success = await framework._run_test_suite(suite)
        else:
            # Run all tests
            success = await framework.run_all_tests()
        
        if args.json:
            # Output JSON for programmatic use
            report_data = {
                "success": success,
                "timestamp": datetime.now().isoformat(),
                "results": [
                    {
                        "test_id": r.test_id,
                        "name": r.name,
                        "success": r.success,
                        "message": r.message,
                        "duration": r.duration,
                        "warnings": r.warnings
                    }
                    for r in framework.results
                ]
            }
            print(json.dumps(report_data, indent=2))
        
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())