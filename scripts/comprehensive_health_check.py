#!/usr/bin/env python3
"""
Comprehensive Health Check System for AURA

This script performs detailed health checks across all AURA services,
providing comprehensive status reporting and early issue detection.
"""

import asyncio
import json
import logging
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
import httpx
import docker
from dataclasses import dataclass, asdict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class ServiceHealthResult:
    """Result of a service health check."""
    service_name: str
    status: str  # healthy, degraded, unhealthy, unknown
    response_time: float
    timestamp: datetime
    details: Dict[str, Any]
    error: Optional[str] = None


@dataclass
class SystemHealthReport:
    """Comprehensive system health report."""
    overall_status: str
    timestamp: datetime
    total_services: int
    healthy_services: int
    degraded_services: int
    unhealthy_services: int
    unknown_services: int
    services: List[ServiceHealthResult]
    system_metrics: Dict[str, Any]


class ComprehensiveHealthChecker:
    """Comprehensive health checker for all AURA services."""
    
    # Service configuration with enhanced health endpoints
    SERVICES = {
        "llm_service": {
            "url": "http://localhost:8080/health",
            "timeout": 30.0,
            "critical": True,
            "container_name": "aura-llm-service-1"
        },
        "memory_service": {
            "url": "http://localhost:8001/health",
            "timeout": 10.0,
            "critical": True,
            "container_name": "aura-memory-service-1"
        },
        "knowledge_service": {
            "url": "http://localhost:8092/health",
            "timeout": 10.0,
            "critical": True,
            "container_name": "aura-knowledge-service-1"
        },
        "search_service": {
            "url": "http://localhost:8091/health",
            "timeout": 10.0,
            "critical": False,
            "container_name": "aura-search-service-1"
        },
        "speech_service": {
            "url": "http://localhost:50052/health",
            "timeout": 15.0,
            "critical": True,
            "container_name": "aura-speech-service-1"
        },
        "avatar_service": {
            "url": "http://localhost:8095/health",
            "timeout": 10.0,
            "critical": False,
            "container_name": "aura-avatar-service-1"
        },
        "aura_web_server": {
            "url": "http://localhost:8090/health",
            "timeout": 10.0,
            "critical": True,
            "container_name": "aura-aura-web-server-1"
        },
        "docker_mcp_integration": {
            "url": "http://localhost:8096/health",
            "timeout": 10.0,
            "critical": False,
            "container_name": "aura-docker-mcp-integration-1"
        },
        "health_monitoring_service": {
            "url": "http://localhost:8097/health",
            "timeout": 10.0,
            "critical": True,
            "container_name": "aura-health-monitoring-service-1"
        },
        "neo4j": {
            "url": "http://localhost:7474",
            "timeout": 10.0,
            "critical": True,
            "container_name": "aura-neo4j-1"
        },
        "milvus": {
            "url": "http://localhost:9091/health",
            "timeout": 10.0,
            "critical": True,
            "container_name": "milvus-standalone"
        }
    }
    
    def __init__(self):
        self.docker_client = None
        try:
            self.docker_client = docker.from_env()
        except Exception as e:
            logger.warning(f"Docker client not available: {e}")
    
    async def check_service_health(self, service_name: str, config: Dict[str, Any]) -> ServiceHealthResult:
        """Check health of a single service with enhanced details."""
        start_time = time.time()
        timestamp = datetime.now()
        
        try:
            async with httpx.AsyncClient(timeout=config["timeout"]) as client:
                response = await client.get(config["url"])
                response_time = time.time() - start_time
                
                if response.status_code == 200:
                    try:
                        details = response.json()
                        status = details.get("status", "unknown")
                        
                        # Validate status values
                        if status not in ["healthy", "degraded", "unhealthy"]:
                            status = "healthy" if response.status_code == 200 else "unknown"
                        
                        return ServiceHealthResult(
                            service_name=service_name,
                            status=status,
                            response_time=response_time,
                            timestamp=timestamp,
                            details=details
                        )
                    except json.JSONDecodeError:
                        # If response is not JSON, assume healthy if 200 OK
                        return ServiceHealthResult(
                            service_name=service_name,
                            status="healthy",
                            response_time=response_time,
                            timestamp=timestamp,
                            details={"raw_response": response.text[:200]}
                        )
                else:
                    return ServiceHealthResult(
                        service_name=service_name,
                        status="unhealthy",
                        response_time=response_time,
                        timestamp=timestamp,
                        details={"status_code": response.status_code},
                        error=f"HTTP {response.status_code}"
                    )
                    
        except httpx.TimeoutException:
            return ServiceHealthResult(
                service_name=service_name,
                status="unhealthy",
                response_time=config["timeout"],
                timestamp=timestamp,
                details={},
                error="Request timeout"
            )
        except httpx.ConnectError as e:
            return ServiceHealthResult(
                service_name=service_name,
                status="unhealthy",
                response_time=time.time() - start_time,
                timestamp=timestamp,
                details={},
                error=f"Connection failed: {str(e)}"
            )
        except Exception as e:
            return ServiceHealthResult(
                service_name=service_name,
                status="unknown",
                response_time=time.time() - start_time,
                timestamp=timestamp,
                details={},
                error=f"Unexpected error: {str(e)}"
            )
    
    def check_container_status(self, container_name: str) -> Dict[str, Any]:
        """Check Docker container status."""
        if not self.docker_client:
            return {"status": "unknown", "error": "Docker client not available"}
        
        try:
            container = self.docker_client.containers.get(container_name)
            return {
                "status": container.status,
                "id": container.id[:12],
                "image": container.image.tags[0] if container.image.tags else container.image.id,
                "created": container.attrs["Created"],
                "started": container.attrs["State"].get("StartedAt"),
                "health": container.attrs["State"].get("Health", {})
            }
        except docker.errors.NotFound:
            return {"status": "not_found", "error": "Container not found"}
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def get_system_metrics(self) -> Dict[str, Any]:
        """Get system-level metrics."""
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "docker_available": self.docker_client is not None
        }
        
        try:
            import psutil
            metrics.update({
                "cpu_percent": psutil.cpu_percent(interval=1),
                "memory_percent": psutil.virtual_memory().percent,
                "disk_percent": psutil.disk_usage('/').percent,
                "load_average": psutil.getloadavg() if hasattr(psutil, 'getloadavg') else None
            })
        except ImportError:
            metrics["psutil_available"] = False
        except Exception as e:
            metrics["system_metrics_error"] = str(e)
        
        return metrics
    
    async def run_comprehensive_check(self) -> SystemHealthReport:
        """Run comprehensive health check across all services."""
        logger.info("Starting comprehensive health check...")
        start_time = time.time()
        
        # Check all services concurrently
        tasks = []
        for service_name, config in self.SERVICES.items():
            task = asyncio.create_task(
                self.check_service_health(service_name, config),
                name=service_name
            )
            tasks.append(task)
        
        # Wait for all health checks to complete
        service_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        services = []
        for i, result in enumerate(service_results):
            if isinstance(result, Exception):
                service_name = list(self.SERVICES.keys())[i]
                services.append(ServiceHealthResult(
                    service_name=service_name,
                    status="unknown",
                    response_time=0,
                    timestamp=datetime.now(),
                    details={},
                    error=str(result)
                ))
            else:
                # Add container status if available
                if self.docker_client:
                    container_name = self.SERVICES[result.service_name].get("container_name")
                    if container_name:
                        result.details["container"] = self.check_container_status(container_name)
                
                services.append(result)
        
        # Calculate statistics
        healthy_count = sum(1 for s in services if s.status == "healthy")
        degraded_count = sum(1 for s in services if s.status == "degraded")
        unhealthy_count = sum(1 for s in services if s.status == "unhealthy")
        unknown_count = sum(1 for s in services if s.status == "unknown")
        
        # Determine overall status
        critical_services = [s for s in services if self.SERVICES[s.service_name]["critical"]]
        critical_unhealthy = sum(1 for s in critical_services if s.status == "unhealthy")
        critical_degraded = sum(1 for s in critical_services if s.status == "degraded")
        
        if critical_unhealthy > 0:
            overall_status = "unhealthy"
        elif unhealthy_count > 0 or critical_degraded > 0:
            overall_status = "degraded"
        elif degraded_count > 0:
            overall_status = "degraded"
        else:
            overall_status = "healthy"
        
        # Get system metrics
        system_metrics = self.get_system_metrics()
        system_metrics["check_duration"] = time.time() - start_time
        
        report = SystemHealthReport(
            overall_status=overall_status,
            timestamp=datetime.now(),
            total_services=len(services),
            healthy_services=healthy_count,
            degraded_services=degraded_count,
            unhealthy_services=unhealthy_count,
            unknown_services=unknown_count,
            services=services,
            system_metrics=system_metrics
        )
        
        logger.info(f"Health check completed in {system_metrics['check_duration']:.2f}s")
        logger.info(f"Overall status: {overall_status}")
        logger.info(f"Services: {healthy_count} healthy, {degraded_count} degraded, "
                   f"{unhealthy_count} unhealthy, {unknown_count} unknown")
        
        return report
    
    def print_detailed_report(self, report: SystemHealthReport):
        """Print a detailed health report to console."""
        print("\n" + "="*80)
        print("AURA COMPREHENSIVE HEALTH CHECK REPORT")
        print("="*80)
        print(f"Timestamp: {report.timestamp}")
        print(f"Overall Status: {report.overall_status.upper()}")
        print(f"Check Duration: {report.system_metrics.get('check_duration', 0):.2f}s")
        print()
        
        print("SERVICE SUMMARY:")
        print(f"  Total Services: {report.total_services}")
        print(f"  Healthy: {report.healthy_services}")
        print(f"  Degraded: {report.degraded_services}")
        print(f"  Unhealthy: {report.unhealthy_services}")
        print(f"  Unknown: {report.unknown_services}")
        print()
        
        print("SYSTEM METRICS:")
        for key, value in report.system_metrics.items():
            if key != "check_duration":
                print(f"  {key}: {value}")
        print()
        
        print("SERVICE DETAILS:")
        print("-" * 80)
        
        for service in sorted(report.services, key=lambda x: (x.status != "healthy", x.service_name)):
            status_symbol = {
                "healthy": "✓",
                "degraded": "⚠",
                "unhealthy": "✗",
                "unknown": "?"
            }.get(service.status, "?")
            
            critical = " [CRITICAL]" if self.SERVICES[service.service_name]["critical"] else ""
            
            print(f"{status_symbol} {service.service_name.upper()}{critical}")
            print(f"  Status: {service.status}")
            print(f"  Response Time: {service.response_time:.3f}s")
            
            if service.error:
                print(f"  Error: {service.error}")
            
            # Print key details
            if service.details:
                if "components" in service.details:
                    print("  Components:")
                    for comp_name, comp_data in service.details["components"].items():
                        comp_status = comp_data.get("status", "unknown")
                        print(f"    {comp_name}: {comp_status}")
                        if comp_data.get("error"):
                            print(f"      Error: {comp_data['error']}")
                
                if "metrics" in service.details:
                    metrics = service.details["metrics"]
                    if "uptime" in metrics:
                        uptime_hours = metrics["uptime"] / 3600
                        print(f"  Uptime: {uptime_hours:.1f}h")
                    if "memory_usage" in metrics and isinstance(metrics["memory_usage"], dict):
                        mem = metrics["memory_usage"]
                        if "percent" in mem:
                            print(f"  Memory: {mem['percent']:.1f}%")
                
                if "container" in service.details:
                    container = service.details["container"]
                    print(f"  Container: {container.get('status', 'unknown')}")
            
            print()
    
    def save_report_json(self, report: SystemHealthReport, filename: str = None):
        """Save health report as JSON file."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"health_report_{timestamp}.json"
        
        # Convert to dict for JSON serialization
        report_dict = asdict(report)
        
        # Convert datetime objects to ISO strings
        def convert_datetime(obj):
            if isinstance(obj, datetime):
                return obj.isoformat()
            elif isinstance(obj, dict):
                return {k: convert_datetime(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_datetime(item) for item in obj]
            return obj
        
        report_dict = convert_datetime(report_dict)
        
        with open(filename, 'w') as f:
            json.dump(report_dict, f, indent=2)
        
        logger.info(f"Health report saved to {filename}")


async def main():
    """Main entry point for comprehensive health check."""
    checker = ComprehensiveHealthChecker()
    
    try:
        # Run comprehensive health check
        report = await checker.run_comprehensive_check()
        
        # Print detailed report
        checker.print_detailed_report(report)
        
        # Save JSON report
        checker.save_report_json(report)
        
        # Exit with appropriate code
        if report.overall_status == "unhealthy":
            exit(2)
        elif report.overall_status == "degraded":
            exit(1)
        else:
            exit(0)
            
    except KeyboardInterrupt:
        logger.info("Health check interrupted by user")
        exit(130)
    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        exit(3)


if __name__ == "__main__":
    asyncio.run(main())