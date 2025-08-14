#!/usr/bin/env python3
"""
AURA Deployment Validation Script
Validates that all AURA components are properly deployed and functioning
"""

import asyncio
import aiohttp
import json
import time
import sys
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import subprocess
import os


@dataclass
class ValidationResult:
    """Result of a validation check"""
    name: str
    status: str  # 'pass', 'fail', 'warning'
    message: str
    details: Optional[Dict[str, Any]] = None
    duration: float = 0.0


class DeploymentValidator:
    """Validates AURA deployment"""
    
    def __init__(self, base_url: str = "http://localhost:8090"):
        self.base_url = base_url
        self.results: List[ValidationResult] = []
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30)
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def validate_all(self) -> List[ValidationResult]:
        """Run all validation checks"""
        print("🚀 Starting AURA deployment validation...")
        print(f"Base URL: {self.base_url}")
        print("=" * 60)
        
        # Core infrastructure checks
        await self.check_docker_services()
        await self.check_web_server()
        await self.check_health_endpoints()
        
        # Service-specific checks
        await self.check_llm_service()
        await self.check_speech_service()
        await self.check_memory_service()
        await self.check_knowledge_service()
        await self.check_search_service()
        await self.check_avatar_service()
        await self.check_docker_mcp_integration()
        
        # Advanced feature checks
        await self.check_health_monitoring()
        await self.check_performance_optimization()
        await self.check_metrics_collection()
        
        # Integration checks
        await self.check_service_communication()
        await self.check_web_ui()
        await self.check_error_handling()
        
        return self.results
    
    async def check_docker_services(self):
        """Check Docker services are running"""
        start_time = time.time()
        
        try:
            result = subprocess.run(
                ["docker-compose", "ps", "--services", "--filter", "status=running"],
                capture_output=True,
                text=True,
                cwd=os.path.dirname(os.path.dirname(__file__))
            )
            
            if result.returncode == 0:
                running_services = result.stdout.strip().split('\n')
                running_services = [s for s in running_services if s]
                
                expected_services = [
                    "aura_web_server", "llm_service", "speech_service",
                    "memory_service", "knowledge_service", "search_service",
                    "avatar_service", "health_monitoring_service", "docker_mcp_integration", "neo4j"
                ]
                
                missing_services = [s for s in expected_services if s not in running_services]
                
                if not missing_services:
                    self.results.append(ValidationResult(
                        "Docker Services",
                        "pass",
                        f"All {len(running_services)} services are running",
                        {"running_services": running_services},
                        time.time() - start_time
                    ))
                else:
                    self.results.append(ValidationResult(
                        "Docker Services",
                        "fail",
                        f"Missing services: {', '.join(missing_services)}",
                        {"running_services": running_services, "missing_services": missing_services},
                        time.time() - start_time
                    ))
            else:
                self.results.append(ValidationResult(
                    "Docker Services",
                    "fail",
                    "Failed to check Docker services",
                    {"error": result.stderr},
                    time.time() - start_time
                ))
                
        except Exception as e:
            self.results.append(ValidationResult(
                "Docker Services",
                "fail",
                f"Error checking Docker services: {str(e)}",
                duration=time.time() - start_time
            ))
    
    async def check_web_server(self):
        """Check web server is accessible"""
        start_time = time.time()
        
        try:
            async with self.session.get(f"{self.base_url}/") as response:
                if response.status == 200:
                    content = await response.text()
                    if "AURA" in content:
                        self.results.append(ValidationResult(
                            "Web Server",
                            "pass",
                            "Web server is accessible and serving content",
                            {"status_code": response.status},
                            time.time() - start_time
                        ))
                    else:
                        self.results.append(ValidationResult(
                            "Web Server",
                            "warning",
                            "Web server accessible but content may be incorrect",
                            {"status_code": response.status},
                            time.time() - start_time
                        ))
                else:
                    self.results.append(ValidationResult(
                        "Web Server",
                        "fail",
                        f"Web server returned status {response.status}",
                        {"status_code": response.status},
                        time.time() - start_time
                    ))
        except Exception as e:
            self.results.append(ValidationResult(
                "Web Server",
                "fail",
                f"Cannot connect to web server: {str(e)}",
                duration=time.time() - start_time
            ))
    
    async def check_health_endpoints(self):
        """Check health monitoring endpoints"""
        start_time = time.time()
        
        endpoints = [
            "/api/v1/health/status",
            "/api/v1/health/services",
            "/api/v1/recovery/status"
        ]
        
        results = {}
        
        for endpoint in endpoints:
            try:
                async with self.session.get(f"{self.base_url}{endpoint}") as response:
                    if response.status == 200:
                        data = await response.json()
                        results[endpoint] = {"status": "pass", "data": data}
                    else:
                        results[endpoint] = {"status": "fail", "status_code": response.status}
            except Exception as e:
                results[endpoint] = {"status": "fail", "error": str(e)}
        
        passed = sum(1 for r in results.values() if r["status"] == "pass")
        
        if passed == len(endpoints):
            self.results.append(ValidationResult(
                "Health Endpoints",
                "pass",
                f"All {len(endpoints)} health endpoints are working",
                results,
                time.time() - start_time
            ))
        else:
            self.results.append(ValidationResult(
                "Health Endpoints",
                "fail" if passed == 0 else "warning",
                f"{passed}/{len(endpoints)} health endpoints are working",
                results,
                time.time() - start_time
            ))
    
    async def check_service(self, service_name: str, endpoint: str):
        """Generic service check"""
        start_time = time.time()
        
        try:
            async with self.session.get(f"{self.base_url}{endpoint}") as response:
                if response.status == 200:
                    data = await response.json()
                    self.results.append(ValidationResult(
                        f"{service_name} Service",
                        "pass",
                        f"{service_name} service is responding",
                        {"status_code": response.status, "response": data},
                        time.time() - start_time
                    ))
                else:
                    self.results.append(ValidationResult(
                        f"{service_name} Service",
                        "fail",
                        f"{service_name} service returned status {response.status}",
                        {"status_code": response.status},
                        time.time() - start_time
                    ))
        except Exception as e:
            self.results.append(ValidationResult(
                f"{service_name} Service",
                "fail",
                f"{service_name} service error: {str(e)}",
                duration=time.time() - start_time
            ))
    
    async def check_llm_service(self):
        """Check LLM service"""
        await self.check_service("LLM", "/api/v1/llm/health")
    
    async def check_speech_service(self):
        """Check Speech service"""
        await self.check_service("Speech", "/api/v1/speech/health")
    
    async def check_memory_service(self):
        """Check Memory service"""
        await self.check_service("Memory", "/api/v1/memory/health")
    
    async def check_knowledge_service(self):
        """Check Knowledge service"""
        await self.check_service("Knowledge", "/api/v1/knowledge/health")
    
    async def check_search_service(self):
        """Check Search service"""
        await self.check_service("Search", "/api/v1/search/health")
    
    async def check_avatar_service(self):
        """Check Avatar service"""
        await self.check_service("Avatar", "/api/v1/avatar/health")
    
    async def check_docker_mcp_integration(self):
        """Check Docker MCP Integration service"""
        start_time = time.time()
        
        try:
            # Check service health
            async with self.session.get(f"http://localhost:8096/health") as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Check for key features
                    features = []
                    if "docker_socket" in data:
                        features.append("Docker socket access")
                    if "mcp_server" in data:
                        features.append("MCP Server integration")
                    if "cache" in data:
                        features.append("Intelligent caching")
                    
                    self.results.append(ValidationResult(
                        "Docker MCP Integration",
                        "pass",
                        f"Docker MCP Integration active with {len(features)} features",
                        {"features": features, "data": data},
                        time.time() - start_time
                    ))
                else:
                    self.results.append(ValidationResult(
                        "Docker MCP Integration",
                        "warning",
                        f"Docker MCP Integration returned status {response.status}",
                        {"status_code": response.status},
                        time.time() - start_time
                    ))
        except Exception as e:
            self.results.append(ValidationResult(
                "Docker MCP Integration",
                "warning",
                f"Docker MCP Integration check failed: {str(e)} (service may be optional)",
                duration=time.time() - start_time
            ))
    
    async def check_health_monitoring(self):
        """Check health monitoring system"""
        start_time = time.time()
        
        try:
            # Check health monitoring service
            async with self.session.get(f"http://localhost:8097/api/v1/health/status") as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Check for key features
                    features = []
                    if "services" in data:
                        features.append("Service monitoring")
                    if "recovery" in data:
                        features.append("Auto-recovery")
                    if "metrics" in data:
                        features.append("Metrics collection")
                    
                    self.results.append(ValidationResult(
                        "Health Monitoring",
                        "pass",
                        f"Health monitoring active with {len(features)} features",
                        {"features": features, "data": data},
                        time.time() - start_time
                    ))
                else:
                    self.results.append(ValidationResult(
                        "Health Monitoring",
                        "fail",
                        f"Health monitoring service returned status {response.status}",
                        {"status_code": response.status},
                        time.time() - start_time
                    ))
        except Exception as e:
            self.results.append(ValidationResult(
                "Health Monitoring",
                "fail",
                f"Health monitoring service error: {str(e)}",
                duration=time.time() - start_time
            ))
    
    async def check_performance_optimization(self):
        """Check performance optimization features"""
        start_time = time.time()
        
        try:
            # Check for performance metrics endpoint
            async with self.session.get(f"{self.base_url}/api/v1/performance/metrics") as response:
                if response.status == 200:
                    data = await response.json()
                    
                    features = []
                    if "cache_metrics" in data:
                        features.append("Caching system")
                    if "connection_metrics" in data:
                        features.append("Connection pooling")
                    if "performance_metrics" in data:
                        features.append("Performance monitoring")
                    
                    self.results.append(ValidationResult(
                        "Performance Optimization",
                        "pass",
                        f"Performance optimization active with {len(features)} features",
                        {"features": features},
                        time.time() - start_time
                    ))
                else:
                    self.results.append(ValidationResult(
                        "Performance Optimization",
                        "warning",
                        "Performance optimization endpoints not fully accessible",
                        {"status_code": response.status},
                        time.time() - start_time
                    ))
        except Exception as e:
            self.results.append(ValidationResult(
                "Performance Optimization",
                "warning",
                f"Performance optimization check failed: {str(e)}",
                duration=time.time() - start_time
            ))
    
    async def check_metrics_collection(self):
        """Check metrics collection system"""
        start_time = time.time()
        
        try:
            # Check metrics collection endpoint
            async with self.session.get(f"http://localhost:8097/api/v1/metrics/current/llm_service") as response:
                if response.status == 200:
                    data = await response.json()
                    
                    self.results.append(ValidationResult(
                        "Metrics Collection",
                        "pass",
                        "Metrics collection system is operational",
                        {"sample_data": data},
                        time.time() - start_time
                    ))
                else:
                    self.results.append(ValidationResult(
                        "Metrics Collection",
                        "warning",
                        f"Metrics collection returned status {response.status}",
                        {"status_code": response.status},
                        time.time() - start_time
                    ))
        except Exception as e:
            self.results.append(ValidationResult(
                "Metrics Collection",
                "warning",
                f"Metrics collection check failed: {str(e)}",
                duration=time.time() - start_time
            ))
    
    async def check_service_communication(self):
        """Check inter-service communication"""
        start_time = time.time()
        
        try:
            # Test a simple workflow that involves multiple services
            test_payload = {
                "message": "Hello AURA, this is a deployment test",
                "test_mode": True
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v1/chat/test",
                json=test_payload
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    self.results.append(ValidationResult(
                        "Service Communication",
                        "pass",
                        "Inter-service communication is working",
                        {"test_response": data},
                        time.time() - start_time
                    ))
                else:
                    self.results.append(ValidationResult(
                        "Service Communication",
                        "warning",
                        f"Service communication test returned status {response.status}",
                        {"status_code": response.status},
                        time.time() - start_time
                    ))
        except Exception as e:
            self.results.append(ValidationResult(
                "Service Communication",
                "warning",
                f"Service communication test failed: {str(e)}",
                duration=time.time() - start_time
            ))
    
    async def check_web_ui(self):
        """Check web UI functionality"""
        start_time = time.time()
        
        try:
            # Check if web UI assets are accessible
            ui_endpoints = [
                "/static/js/main.js",
                "/static/css/main.css",
                "/manifest.json"
            ]
            
            accessible_endpoints = 0
            
            for endpoint in ui_endpoints:
                try:
                    async with self.session.get(f"{self.base_url}{endpoint}") as response:
                        if response.status == 200:
                            accessible_endpoints += 1
                except:
                    pass
            
            if accessible_endpoints >= len(ui_endpoints) // 2:
                self.results.append(ValidationResult(
                    "Web UI",
                    "pass",
                    f"Web UI assets are accessible ({accessible_endpoints}/{len(ui_endpoints)})",
                    {"accessible_endpoints": accessible_endpoints, "total_endpoints": len(ui_endpoints)},
                    time.time() - start_time
                ))
            else:
                self.results.append(ValidationResult(
                    "Web UI",
                    "warning",
                    f"Some Web UI assets may be missing ({accessible_endpoints}/{len(ui_endpoints)})",
                    {"accessible_endpoints": accessible_endpoints, "total_endpoints": len(ui_endpoints)},
                    time.time() - start_time
                ))
                
        except Exception as e:
            self.results.append(ValidationResult(
                "Web UI",
                "warning",
                f"Web UI check failed: {str(e)}",
                duration=time.time() - start_time
            ))
    
    async def check_error_handling(self):
        """Check error handling capabilities"""
        start_time = time.time()
        
        try:
            # Test error reporting endpoint
            test_error = {
                "error": {
                    "message": "Test error for deployment validation",
                    "type": "deployment_test"
                },
                "timestamp": datetime.now().isoformat(),
                "source": "deployment_validator"
            }
            
            async with self.session.post(
                f"{self.base_url}/api/v1/errors/report",
                json=test_error
            ) as response:
                if response.status in [200, 201, 202]:
                    self.results.append(ValidationResult(
                        "Error Handling",
                        "pass",
                        "Error reporting system is functional",
                        {"status_code": response.status},
                        time.time() - start_time
                    ))
                else:
                    self.results.append(ValidationResult(
                        "Error Handling",
                        "warning",
                        f"Error reporting returned status {response.status}",
                        {"status_code": response.status},
                        time.time() - start_time
                    ))
        except Exception as e:
            self.results.append(ValidationResult(
                "Error Handling",
                "warning",
                f"Error handling check failed: {str(e)}",
                duration=time.time() - start_time
            ))
    
    def print_results(self):
        """Print validation results"""
        print("\n" + "=" * 60)
        print("🔍 VALIDATION RESULTS")
        print("=" * 60)
        
        passed = sum(1 for r in self.results if r.status == "pass")
        failed = sum(1 for r in self.results if r.status == "fail")
        warnings = sum(1 for r in self.results if r.status == "warning")
        
        for result in self.results:
            status_icon = {
                "pass": "✅",
                "fail": "❌",
                "warning": "⚠️"
            }.get(result.status, "❓")
            
            print(f"{status_icon} {result.name}: {result.message}")
            if result.duration > 0:
                print(f"   Duration: {result.duration:.2f}s")
            
            if result.details and result.status == "fail":
                print(f"   Details: {json.dumps(result.details, indent=2)}")
            print()
        
        print("=" * 60)
        print(f"📊 SUMMARY: {passed} passed, {warnings} warnings, {failed} failed")
        print(f"⏱️  Total validation time: {sum(r.duration for r in self.results):.2f}s")
        
        if failed > 0:
            print("❌ DEPLOYMENT VALIDATION FAILED")
            print("Please fix the failed checks before proceeding.")
            return False
        elif warnings > 0:
            print("⚠️  DEPLOYMENT VALIDATION PASSED WITH WARNINGS")
            print("Consider addressing the warnings for optimal performance.")
            return True
        else:
            print("✅ DEPLOYMENT VALIDATION PASSED")
            print("All systems are operational!")
            return True


async def main():
    """Main validation function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Validate AURA deployment")
    parser.add_argument("--base-url", default="http://localhost:8090",
                       help="Base URL for AURA web server")
    parser.add_argument("--json", action="store_true",
                       help="Output results in JSON format")
    
    args = parser.parse_args()
    
    async with DeploymentValidator(args.base_url) as validator:
        results = await validator.validate_all()
        
        if args.json:
            # Output JSON for programmatic use
            json_results = {
                "timestamp": datetime.now().isoformat(),
                "base_url": args.base_url,
                "results": [
                    {
                        "name": r.name,
                        "status": r.status,
                        "message": r.message,
                        "details": r.details,
                        "duration": r.duration
                    }
                    for r in results
                ],
                "summary": {
                    "total": len(results),
                    "passed": sum(1 for r in results if r.status == "pass"),
                    "failed": sum(1 for r in results if r.status == "fail"),
                    "warnings": sum(1 for r in results if r.status == "warning")
                }
            }
            print(json.dumps(json_results, indent=2))
        else:
            # Human-readable output
            success = validator.print_results()
            sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())