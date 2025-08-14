"""Tests for logging and debugging capabilities."""

import asyncio
import json
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch
from pathlib import Path

from core.debug_tools import (
    DebugManager, MCPProtocolDebugger, DockerOperationDebugger, 
    DebugLevel, MCPProtocolTrace, DockerOperationTrace
)
from core.log_aggregator import (
    LogAggregator, LogParser, ContainerLogEntry, ContainerEvent,
    LogLevel, EventType
)
from core.logging_config import (
    configure_logging, log_docker_operation, log_mcp_request, 
    log_mcp_response, log_security_event, log_performance_metric
)


class TestDebugTools:
    """Test debug tools functionality."""
    
    def test_debug_manager_initialization(self):
        """Test debug manager initialization."""
        debug_manager = DebugManager()
        
        assert debug_manager.enabled is True
        assert debug_manager.debug_level == DebugLevel.BASIC
        assert debug_manager.mcp_debugger is not None
        assert debug_manager.docker_debugger is not None
    
    def test_debug_level_setting(self):
        """Test setting debug levels."""
        debug_manager = DebugManager()
        
        # Test setting different debug levels
        debug_manager.set_debug_level(DebugLevel.VERBOSE)
        assert debug_manager.debug_level == DebugLevel.VERBOSE
        assert debug_manager.mcp_debugger.debug_level == DebugLevel.VERBOSE
        assert debug_manager.docker_debugger.debug_level == DebugLevel.VERBOSE
    
    def test_mcp_protocol_tracing(self):
        """Test MCP protocol tracing."""
        debugger = MCPProtocolDebugger()
        
        # Test request tracing
        debugger.trace_request(
            method="list_containers",
            message_id="msg-123",
            payload={"all": True},
            connection_id="conn-1"
        )
        
        assert len(debugger.traces) == 1
        assert len(debugger.active_requests) == 1
        assert debugger.stats["total_requests"] == 1
        
        # Test response tracing
        debugger.trace_response(
            message_id="msg-123",
            payload={"containers": []},
            connection_id="conn-1"
        )
        
        assert len(debugger.traces) == 2
        assert len(debugger.active_requests) == 0
        assert debugger.stats["total_responses"] == 1
    
    def test_docker_operation_tracing(self):
        """Test Docker operation tracing."""
        debugger = DockerOperationDebugger()
        
        # Test operation tracing
        debugger.trace_operation(
            operation="list_containers",
            resource="containers",
            parameters={"all": True},
            result={"containers": []},
            duration_ms=150.5,
            source="mcp"
        )
        
        assert len(debugger.traces) == 1
        assert debugger.stats["total_operations"] == 1
        assert debugger.stats["successful_operations"] == 1
        assert debugger.stats["operations_by_type"]["list_containers"] == 1
        assert debugger.stats["operations_by_source"]["mcp"] == 1
    
    def test_trace_filtering(self):
        """Test trace filtering functionality."""
        debugger = MCPProtocolDebugger()
        
        # Add multiple traces
        debugger.trace_request("method1", "msg-1", {})
        debugger.trace_request("method2", "msg-2", {})
        debugger.trace_response("msg-1", {})
        
        # Test method filtering
        method1_traces = debugger.get_traces(method="method1")
        assert len(method1_traces) == 1
        assert method1_traces[0]["method"] == "method1"
        
        # Test direction filtering
        request_traces = debugger.get_traces(direction="request")
        assert len(request_traces) == 2
        assert all(trace["direction"] == "request" for trace in request_traces)
    
    def test_trace_export(self, tmp_path):
        """Test trace export functionality."""
        debugger = MCPProtocolDebugger()
        
        # Add some traces
        debugger.trace_request("test_method", "msg-1", {"test": "data"})
        debugger.trace_response("msg-1", {"result": "success"})
        
        # Export traces
        export_file = tmp_path / "test_traces.json"
        debugger.export_traces(str(export_file))
        
        # Verify export
        assert export_file.exists()
        with open(export_file) as f:
            exported_data = json.load(f)
        
        assert "traces" in exported_data
        assert "statistics" in exported_data
        assert len(exported_data["traces"]) == 2


class TestLogAggregator:
    """Test log aggregation functionality."""
    
    def test_log_parser_initialization(self):
        """Test log parser initialization."""
        parser = LogParser()
        
        assert parser.patterns is not None
        assert "timestamp_iso" in parser.patterns
        assert "log_level" in parser.patterns
    
    def test_log_entry_parsing(self):
        """Test parsing of log entries."""
        parser = LogParser()
        container_info = {
            "id": "container123",
            "name": "test_container",
            "labels": {"com.docker.compose.service": "test_service"}
        }
        
        raw_log = "2024-01-15T10:30:00.123Z INFO Starting application"
        log_entry = parser.parse_log_entry(raw_log, container_info)
        
        assert log_entry.container_id == "container123"
        assert log_entry.container_name == "test_container"
        assert log_entry.service_name == "test_service"
        assert log_entry.log_level == LogLevel.INFO
        assert "Starting application" in log_entry.message
    
    def test_log_level_extraction(self):
        """Test log level extraction from different formats."""
        parser = LogParser()
        
        test_cases = [
            ("ERROR: Something went wrong", LogLevel.ERROR),
            ("WARN: Deprecated feature", LogLevel.WARNING),
            ("INFO: Application started", LogLevel.INFO),
            ("DEBUG: Detailed information", LogLevel.DEBUG),
            ("No level specified", LogLevel.INFO),  # Default
        ]
        
        for raw_log, expected_level in test_cases:
            level = parser._extract_log_level(raw_log)
            assert level == expected_level
    
    def test_timestamp_extraction(self):
        """Test timestamp extraction from log entries."""
        parser = LogParser()
        
        test_cases = [
            "2024-01-15T10:30:00.123Z INFO Test message",
            "2024-01-15T10:30:00Z INFO Test message",
            "2024-01-15 10:30:00.123 INFO Test message",
            "2024-01-15 10:30:00 INFO Test message",
        ]
        
        for raw_log in test_cases:
            timestamp = parser._extract_timestamp(raw_log)
            assert isinstance(timestamp, datetime)
            assert timestamp.year == 2024
            assert timestamp.month == 1
            assert timestamp.day == 15
    
    @pytest.mark.asyncio
    async def test_log_aggregator_initialization(self):
        """Test log aggregator initialization."""
        mock_docker_client = Mock()
        mock_mcp_client = Mock()
        
        aggregator = LogAggregator(
            docker_client=mock_docker_client,
            mcp_client=mock_mcp_client,
            max_entries=1000
        )
        
        assert aggregator.docker_client == mock_docker_client
        assert aggregator.mcp_client == mock_mcp_client
        assert aggregator.max_entries == 1000
        assert not aggregator.is_monitoring
    
    @pytest.mark.asyncio
    async def test_log_entry_addition(self):
        """Test adding log entries to aggregator."""
        aggregator = LogAggregator()
        
        log_entry = ContainerLogEntry(
            timestamp=datetime.utcnow(),
            container_id="test123",
            container_name="test_container",
            service_name="test_service",
            log_level=LogLevel.INFO,
            message="Test message",
            source="stdout"
        )
        
        await aggregator._add_log_entry(log_entry)
        
        assert len(aggregator.log_entries) == 1
        assert aggregator.stats["total_log_entries"] == 1
        assert aggregator.stats["entries_by_level"]["info"] == 1
        assert aggregator.stats["entries_by_service"]["test_service"] == 1
    
    @pytest.mark.asyncio
    async def test_container_event_addition(self):
        """Test adding container events to aggregator."""
        aggregator = LogAggregator()
        
        event = ContainerEvent(
            timestamp=datetime.utcnow(),
            event_type=EventType.CONTAINER_START,
            container_id="test123",
            container_name="test_container",
            service_name="test_service"
        )
        
        await aggregator._add_event(event)
        
        assert len(aggregator.events) == 1
        assert aggregator.stats["total_events"] == 1
        assert aggregator.stats["events_by_type"]["container_start"] == 1
    
    def test_log_filtering(self):
        """Test log filtering functionality."""
        aggregator = LogAggregator()
        
        # Add test logs
        log1 = ContainerLogEntry(
            timestamp=datetime.utcnow(),
            container_id="test1",
            container_name="container1",
            service_name="service1",
            log_level=LogLevel.INFO,
            message="Info message",
            source="stdout"
        )
        
        log2 = ContainerLogEntry(
            timestamp=datetime.utcnow(),
            container_id="test2",
            container_name="container2",
            service_name="service2",
            log_level=LogLevel.ERROR,
            message="Error message",
            source="stderr"
        )
        
        aggregator.log_entries.extend([log1, log2])
        
        # Test level filtering
        error_logs = aggregator.get_logs(level=LogLevel.ERROR)
        assert len(error_logs) == 1
        assert error_logs[0]["log_level"] == "error"
        
        # Test service filtering
        service1_logs = aggregator.get_logs(service="service1")
        assert len(service1_logs) == 1
        assert service1_logs[0]["service_name"] == "service1"
    
    def test_custom_filters(self):
        """Test custom filter functionality."""
        aggregator = LogAggregator()
        
        # Add custom filter for error logs only
        def error_only_filter(log_entry):
            return log_entry.log_level == LogLevel.ERROR
        
        aggregator.add_log_filter(error_only_filter)
        
        # Test that filter was added
        assert len(aggregator.filters) == 1
        
        # Test filter application
        info_log = ContainerLogEntry(
            timestamp=datetime.utcnow(),
            container_id="test1",
            container_name="container1",
            service_name="service1",
            log_level=LogLevel.INFO,
            message="Info message",
            source="stdout"
        )
        
        error_log = ContainerLogEntry(
            timestamp=datetime.utcnow(),
            container_id="test2",
            container_name="container2",
            service_name="service2",
            log_level=LogLevel.ERROR,
            message="Error message",
            source="stderr"
        )
        
        assert not aggregator._should_include_log_entry(info_log)
        assert aggregator._should_include_log_entry(error_log)


class TestLoggingConfiguration:
    """Test enhanced logging configuration."""
    
    def test_logging_configuration(self):
        """Test logging configuration setup."""
        from config import get_settings
        settings = get_settings()
        
        logger = configure_logging(settings)
        assert logger is not None
    
    def test_structured_logging_functions(self):
        """Test structured logging helper functions."""
        import structlog
        logger = structlog.get_logger("test")
        
        # Test Docker operation logging
        log_docker_operation(
            logger,
            operation="list_containers",
            resource="containers",
            parameters={"all": True},
            duration_ms=150.5,
            source="mcp"
        )
        
        # Test MCP request logging
        log_mcp_request(
            logger,
            method="list_containers",
            message_id="msg-123",
            parameters={"all": True}
        )
        
        # Test MCP response logging
        log_mcp_response(
            logger,
            method="list_containers",
            message_id="msg-123",
            success=True,
            result={"containers": []},
            duration_ms=150.5
        )
        
        # Test security event logging
        log_security_event(
            logger,
            event_type="authentication_failure",
            details="Invalid credentials",
            user_id="user123",
            client_ip="192.168.1.100"
        )
        
        # Test performance metric logging
        log_performance_metric(
            logger,
            metric_name="response_time",
            value=150.5,
            unit="ms",
            context={"endpoint": "/containers"}
        )


class TestIntegration:
    """Test integration of logging and debugging with service manager."""
    
    @pytest.mark.asyncio
    async def test_service_manager_integration(self):
        """Test that service manager properly integrates logging and debugging."""
        from config import get_settings
        from core.service_manager import ServiceManager
        
        settings = get_settings()
        service_manager = ServiceManager(settings)
        
        # Mock the initialization to avoid actual Docker/MCP connections
        with patch.object(service_manager, '_validate_configuration'):
            with patch('core.service_manager.DockerSocketDetector') as mock_detector:
                with patch('core.service_manager.MCPServerDiscovery') as mock_discovery:
                    mock_detector.return_value.detect_docker_environment = AsyncMock()
                    mock_discovery.return_value.discover_mcp_servers = AsyncMock(return_value=[])
                    
                    await service_manager.initialize()
        
        # Verify that logging and debugging components are initialized
        assert service_manager.log_aggregator is not None
        assert service_manager.debug_manager is not None
    
    @pytest.mark.asyncio
    async def test_debug_api_endpoints(self):
        """Test debug API endpoints."""
        from fastapi.testclient import TestClient
        from fastapi import FastAPI
        from api.debug_routes import router
        
        app = FastAPI()
        app.include_router(router)
        
        client = TestClient(app)
        
        # Test debug status endpoint
        response = client.get("/debug/status")
        assert response.status_code == 200
        
        data = response.json()
        assert "enabled" in data
        assert "debug_level" in data
        assert "mcp_debugger" in data
        assert "docker_debugger" in data


if __name__ == "__main__":
    pytest.main([__file__])