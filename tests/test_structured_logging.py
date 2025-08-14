"""
Tests for AURA Structured Logging System
"""

import pytest
import json
import asyncio
import tempfile
import os
from pathlib import Path
from unittest.mock import patch, MagicMock

from core_modules.structured_logging import (
    StructuredLogger,
    CorrelationContext,
    get_logger,
    set_correlation_context,
    get_correlation_context,
    with_correlation_context,
    LogLevel,
    LogContext,
    StructuredLogEntry
)

class TestStructuredLogger:
    """Test structured logger functionality"""
    
    def test_logger_initialization(self):
        """Test logger initialization"""
        logger = StructuredLogger(
            service_name="test_service",
            log_level="INFO",
            log_format="json"
        )
        
        assert logger.service_name == "test_service"
        assert logger.log_level == "INFO"
        assert logger.log_format == "json"
        assert logger.log_stats["total_logs"] == 0
    
    def test_basic_logging(self):
        """Test basic logging functionality"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "test.log"
            
            logger = StructuredLogger(
                service_name="test_service",
                log_file=str(log_file),
                enable_console=False
            )
            
            logger.info("Test message", extra_field="test_value")
            
            assert logger.log_stats["total_logs"] == 1
            assert logger.log_stats["by_level"]["INFO"] == 1
    
    def test_log_levels(self):
        """Test different log levels"""
        logger = StructuredLogger(
            service_name="test_service",
            enable_console=False
        )
        
        logger.debug("Debug message")
        logger.info("Info message")
        logger.warning("Warning message")
        logger.error("Error message")
        logger.critical("Critical message")
        
        assert logger.log_stats["total_logs"] == 5
        assert logger.log_stats["by_level"]["DEBUG"] == 1
        assert logger.log_stats["by_level"]["INFO"] == 1
        assert logger.log_stats["by_level"]["WARNING"] == 1
        assert logger.log_stats["by_level"]["ERROR"] == 1
        assert logger.log_stats["by_level"]["CRITICAL"] == 1
        assert logger.log_stats["errors_logged"] == 2  # ERROR + CRITICAL
    
    def test_get_stats(self):
        """Test statistics collection"""
        logger = StructuredLogger(
            service_name="test_service",
            enable_console=False
        )
        
        logger.info("Test message 1")
        logger.error("Test error")
        
        stats = logger.get_stats()
        
        assert stats["total_logs"] == 2
        assert stats["errors_logged"] == 1
        assert "uptime_seconds" in stats
        assert "logs_per_second" in stats

class TestCorrelationContext:
    """Test correlation context functionality"""
    
    def test_context_manager(self):
        """Test correlation context manager"""
        with CorrelationContext(
            correlation_id="test_corr_123",
            request_id="test_req_456",
            user_id="user_789"
        ) as ctx:
            assert ctx.correlation_id == "test_corr_123"
            assert ctx.request_id == "test_req_456"
            assert ctx.user_id == "user_789"
            
            # Check context variables are set
            context = get_correlation_context()
            assert context["correlation_id"] == "test_corr_123"
            assert context["request_id"] == "test_req_456"
            assert context["user_id"] == "user_789"
        
        # Check context is cleared after exit
        context = get_correlation_context()
        assert context["correlation_id"] is None
        assert context["request_id"] is None
        assert context["user_id"] is None
    
    def test_auto_generation(self):
        """Test automatic ID generation"""
        with CorrelationContext() as ctx:
            assert ctx.correlation_id.startswith("corr_")
            assert ctx.request_id.startswith("req_")
            assert len(ctx.correlation_id) == 17  # "corr_" + 12 chars
            assert len(ctx.request_id) == 12     # "req_" + 8 chars
    
    def test_nested_contexts(self):
        """Test nested correlation contexts"""
        with CorrelationContext(correlation_id="outer") as outer_ctx:
            assert get_correlation_context()["correlation_id"] == "outer"
            
            with CorrelationContext(correlation_id="inner") as inner_ctx:
                assert get_correlation_context()["correlation_id"] == "inner"
            
            # Should restore outer context
            assert get_correlation_context()["correlation_id"] == "outer"
    
    def test_set_correlation_context(self):
        """Test setting correlation context directly"""
        set_correlation_context(
            correlation_id="direct_corr",
            request_id="direct_req",
            user_id="direct_user"
        )
        
        context = get_correlation_context()
        assert context["correlation_id"] == "direct_corr"
        assert context["request_id"] == "direct_req"
        assert context["user_id"] == "direct_user"

class TestCorrelationDecorator:
    """Test correlation context decorator"""
    
    @pytest.mark.asyncio
    async def test_async_decorator(self):
        """Test decorator with async functions"""
        
        @with_correlation_context(correlation_id="decorator_test")
        async def async_function():
            context = get_correlation_context()
            return context["correlation_id"]
        
        result = await async_function()
        assert result == "decorator_test"
    
    def test_sync_decorator(self):
        """Test decorator with sync functions"""
        
        @with_correlation_context(correlation_id="sync_decorator_test")
        def sync_function():
            context = get_correlation_context()
            return context["correlation_id"]
        
        result = sync_function()
        assert result == "sync_decorator_test"
    
    @pytest.mark.asyncio
    async def test_decorator_with_context(self):
        """Test decorator preserves existing context"""
        
        @with_correlation_context(user_id="decorator_user")
        async def decorated_function():
            return get_correlation_context()
        
        with CorrelationContext(correlation_id="existing_corr"):
            result = await decorated_function()
            
            # Should have both existing and decorator context
            assert result["user_id"] == "decorator_user"
            # Correlation ID should be from decorator (new context)
            assert result["correlation_id"] != "existing_corr"

class TestLogContext:
    """Test log context functionality"""
    
    def test_log_context_creation(self):
        """Test log context creation"""
        context = LogContext(
            timestamp="2024-01-01T00:00:00Z",
            level="INFO",
            service="test_service",
            correlation_id="test_corr",
            function="test_function"
        )
        
        assert context.timestamp == "2024-01-01T00:00:00Z"
        assert context.level == "INFO"
        assert context.service == "test_service"
        assert context.correlation_id == "test_corr"
        assert context.function == "test_function"
    
    def test_structured_log_entry(self):
        """Test structured log entry"""
        context = LogContext(
            timestamp="2024-01-01T00:00:00Z",
            level="INFO",
            service="test_service"
        )
        
        entry = StructuredLogEntry(
            message="Test message",
            context=context,
            extra_data={"key": "value"}
        )
        
        entry_dict = entry.to_dict()
        assert entry_dict["message"] == "Test message"
        assert entry_dict["level"] == "INFO"
        assert entry_dict["service"] == "test_service"
        assert entry_dict["key"] == "value"
        
        # Test JSON serialization
        json_str = entry.to_json()
        parsed = json.loads(json_str)
        assert parsed["message"] == "Test message"

class TestLoggerRegistry:
    """Test logger registry functionality"""
    
    def test_get_logger_singleton(self):
        """Test logger singleton behavior"""
        logger1 = get_logger("test_service")
        logger2 = get_logger("test_service")
        
        assert logger1 is logger2
        assert logger1.service_name == "test_service"
    
    def test_different_services(self):
        """Test different services get different loggers"""
        logger1 = get_logger("service1")
        logger2 = get_logger("service2")
        
        assert logger1 is not logger2
        assert logger1.service_name == "service1"
        assert logger2.service_name == "service2"
    
    def test_logger_configuration(self):
        """Test logger configuration from parameters"""
        logger = get_logger(
            "configured_service",
            log_level="DEBUG",
            log_format="text"
        )
        
        assert logger.service_name == "configured_service"
        assert logger.log_level == "DEBUG"
        assert logger.log_format == "text"

class TestIntegration:
    """Test integration scenarios"""
    
    @pytest.mark.asyncio
    async def test_logging_with_correlation(self):
        """Test logging with correlation context"""
        logger = StructuredLogger(
            service_name="integration_test",
            enable_console=False
        )
        
        with CorrelationContext(
            correlation_id="integration_corr",
            user_id="integration_user"
        ):
            logger.info("Integration test message", test_data="value")
        
        assert logger.log_stats["total_logs"] == 1
    
    def test_error_handling_integration(self):
        """Test integration with error handling"""
        # This would test the integration with error_handler.py
        # when both modules are available
        pass
    
    @pytest.mark.asyncio
    async def test_concurrent_contexts(self):
        """Test concurrent correlation contexts"""
        results = []
        
        async def worker(worker_id):
            with CorrelationContext(correlation_id=f"worker_{worker_id}"):
                await asyncio.sleep(0.01)  # Simulate work
                context = get_correlation_context()
                results.append(context["correlation_id"])
        
        # Run multiple workers concurrently
        tasks = [worker(i) for i in range(5)]
        await asyncio.gather(*tasks)
        
        # Each worker should have its own correlation ID
        assert len(set(results)) == 5
        for i, result in enumerate(results):
            assert result == f"worker_{i}"

class TestEnvironmentConfiguration:
    """Test environment-based configuration"""
    
    def test_log_level_from_env(self):
        """Test log level configuration from environment"""
        with patch.dict(os.environ, {"LOG_LEVEL": "DEBUG"}):
            logger = get_logger("env_test")
            assert logger.log_level == "DEBUG"
    
    def test_log_format_from_env(self):
        """Test log format configuration from environment"""
        with patch.dict(os.environ, {"LOG_FORMAT": "text"}):
            logger = get_logger("env_test_format")
            assert logger.log_format == "text"

if __name__ == "__main__":
    pytest.main([__file__])