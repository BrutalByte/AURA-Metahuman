#!/usr/bin/env python3
"""Simple integration test for logging and debugging capabilities."""

import asyncio
import json
from datetime import datetime
from pathlib import Path

from core.debug_tools import get_debug_manager, DebugLevel, trace_mcp_request, trace_mcp_response, trace_docker_operation
from core.log_aggregator import LogAggregator, LogParser, ContainerLogEntry, LogLevel
from core.logging_config import configure_logging, log_docker_operation, log_mcp_request, log_mcp_response
from config import get_settings


async def test_debug_tools():
    """Test debug tools functionality."""
    print("Testing Debug Tools...")
    
    # Get debug manager
    debug_manager = get_debug_manager()
    print(f"Debug manager enabled: {debug_manager.enabled}")
    print(f"Debug level: {debug_manager.debug_level.value}")
    
    # Set debug level to verbose
    debug_manager.set_debug_level(DebugLevel.VERBOSE)
    print(f"Debug level changed to: {debug_manager.debug_level.value}")
    
    # Test MCP tracing
    trace_mcp_request("list_containers", "msg-123", {"all": True}, "conn-1")
    trace_mcp_response("msg-123", {"containers": []}, None, "conn-1")
    
    # Test Docker operation tracing
    trace_docker_operation(
        operation="list_containers",
        resource="containers",
        parameters={"all": True},
        result={"containers": []},
        duration_ms=150.5,
        source="mcp"
    )
    
    # Get statistics
    stats = debug_manager.get_status()
    print(f"MCP traces: {stats['mcp_debugger']['total_traces']}")
    print(f"Docker traces: {stats['docker_debugger']['total_traces']}")
    
    # Export traces
    export_dir = "logs/debug_test_export"
    Path(export_dir).mkdir(parents=True, exist_ok=True)
    debug_manager.export_all_traces(export_dir)
    print(f"Debug traces exported to: {export_dir}")
    
    print("✓ Debug tools test completed\n")


async def test_log_aggregator():
    """Test log aggregator functionality."""
    print("Testing Log Aggregator...")
    
    # Create log aggregator
    aggregator = LogAggregator(max_entries=1000)
    
    # Test log parser
    parser = LogParser()
    container_info = {
        "id": "test123",
        "name": "test_container",
        "labels": {"com.docker.compose.service": "test_service"}
    }
    
    # Parse different log formats
    test_logs = [
        "2024-01-15T10:30:00.123Z INFO Application started successfully",
        "2024-01-15T10:30:01.456Z ERROR Database connection failed",
        "2024-01-15T10:30:02.789Z WARN Deprecated API endpoint used",
        "2024-01-15T10:30:03.012Z DEBUG Processing request ID: 12345"
    ]
    
    for raw_log in test_logs:
        log_entry = parser.parse_log_entry(raw_log, container_info)
        await aggregator._add_log_entry(log_entry)
    
    # Get statistics
    stats = aggregator.get_statistics()
    print(f"Total log entries: {stats['total_log_entries']}")
    print(f"Entries by level: {dict(stats['statistics']['entries_by_level'])}")
    print(f"Entries by service: {dict(stats['statistics']['entries_by_service'])}")
    
    # Test filtering
    error_logs = aggregator.get_logs(level=LogLevel.ERROR)
    print(f"Error logs found: {len(error_logs)}")
    
    service_logs = aggregator.get_logs(service="test_service")
    print(f"Service logs found: {len(service_logs)}")
    
    print("✓ Log aggregator test completed\n")


def test_enhanced_logging():
    """Test enhanced logging configuration."""
    print("Testing Enhanced Logging...")
    
    # Configure logging
    settings = get_settings()
    logger = configure_logging(settings)
    
    # Test structured logging functions
    log_docker_operation(
        logger,
        operation="list_containers",
        resource="containers",
        parameters={"all": True},
        duration_ms=150.5,
        source="mcp"
    )
    
    log_mcp_request(
        logger,
        method="list_containers",
        message_id="msg-123",
        parameters={"all": True}
    )
    
    log_mcp_response(
        logger,
        method="list_containers",
        message_id="msg-123",
        success=True,
        result={"containers": []},
        duration_ms=150.5
    )
    
    print("✓ Enhanced logging test completed\n")


def test_api_integration():
    """Test API integration."""
    print("Testing API Integration...")
    
    # Test that debug routes can be imported
    try:
        from api.debug_routes import router
        print(f"Debug router loaded with {len(router.routes)} routes")
        
        # List available endpoints
        endpoints = []
        for route in router.routes:
            if hasattr(route, 'path') and hasattr(route, 'methods'):
                for method in route.methods:
                    if method != 'HEAD':  # Skip HEAD methods
                        endpoints.append(f"{method} {route.path}")
        
        print("Available debug endpoints:")
        for endpoint in sorted(endpoints):
            print(f"  - {endpoint}")
        
    except ImportError as e:
        print(f"Failed to import debug routes: {e}")
    
    print("✓ API integration test completed\n")


async def main():
    """Run all tests."""
    print("=== Docker MCP Integration - Logging & Debugging Test ===\n")
    
    try:
        await test_debug_tools()
        await test_log_aggregator()
        test_enhanced_logging()
        test_api_integration()
        
        print("=== All tests completed successfully! ===")
        
    except Exception as e:
        print(f"Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())