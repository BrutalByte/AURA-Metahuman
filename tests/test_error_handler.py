"""
Tests for AURA Error Handler
"""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, patch

from core_modules.error_handler import (
    ErrorHandler, ErrorSeverity, ErrorCategory, ErrorContext, AuraError,
    handle_error, handle_exceptions, get_error_handler
)

class TestErrorHandler:
    """Test ErrorHandler class"""
    
    def test_error_handler_initialization(self, error_handler):
        """Test error handler initialization"""
        assert error_handler.log_file == "test_errors.log"
        assert error_handler.error_history == []
        assert error_handler.recovery_handlers == {}
        assert error_handler.error_callbacks == []
        assert isinstance(error_handler.error_stats, dict)
    
    def test_handle_error_basic(self, error_handler):
        """Test basic error handling"""
        exception = ValueError("Test error")
        context = ErrorContext(
            timestamp=datetime.now().isoformat(),
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.SYSTEM
        )
        
        aura_error = error_handler.handle_error(exception, context)
        
        assert isinstance(aura_error, AuraError)
        assert aura_error.message == "Test error"
        assert aura_error.exception_type == "ValueError"
        assert aura_error.context.severity == ErrorSeverity.MEDIUM
        assert len(error_handler.error_history) == 1
        assert error_handler.error_stats["total_errors"] == 1
    
    def test_error_statistics_update(self, error_handler):
        """Test error statistics are updated correctly"""
        # Add different types of errors
        errors = [
            (ValueError("Error 1"), ErrorSeverity.LOW, ErrorCategory.SYSTEM),
            (RuntimeError("Error 2"), ErrorSeverity.HIGH, ErrorCategory.SERVICE),
            (ConnectionError("Error 3"), ErrorSeverity.CRITICAL, ErrorCategory.NETWORK)
        ]
        
        for exception, severity, category in errors:
            context = ErrorContext(
                timestamp=datetime.now().isoformat(),
                severity=severity,
                category=category
            )
            error_handler.handle_error(exception, context)
        
        stats = error_handler.get_error_stats()
        assert stats["total_errors"] == 3
        assert stats["by_severity"]["low"] == 1
        assert stats["by_severity"]["high"] == 1
        assert stats["by_severity"]["critical"] == 1
        assert stats["by_category"]["system"] == 1
        assert stats["by_category"]["service"] == 1
        assert stats["by_category"]["network"] == 1
    
    def test_recovery_handler_registration(self, error_handler):
        """Test recovery handler registration"""
        async def test_recovery_handler(error):
            return True
        
        error_handler.register_recovery_handler(
            ErrorCategory.SERVICE, 
            "ConnectionError", 
            test_recovery_handler
        )
        
        key = "service_ConnectionError"
        assert key in error_handler.recovery_handlers
        assert error_handler.recovery_handlers[key] == test_recovery_handler
    
    @pytest.mark.asyncio
    async def test_auto_recovery(self, error_handler):
        """Test automatic error recovery"""
        recovery_called = False
        
        async def test_recovery_handler(error):
            nonlocal recovery_called
            recovery_called = True
            return True
        
        error_handler.register_recovery_handler(
            ErrorCategory.SERVICE,
            "ConnectionError",
            test_recovery_handler
        )
        
        exception = ConnectionError("Connection failed")
        context = ErrorContext(
            timestamp=datetime.now().isoformat(),
            severity=ErrorSeverity.HIGH,
            category=ErrorCategory.SERVICE
        )
        
        error_handler.handle_error(exception, context, auto_recover=True)
        
        # Wait for recovery to be attempted
        await asyncio.sleep(0.1)
        
        assert recovery_called
        assert error_handler.error_stats["recovery_attempts"] == 1
        assert error_handler.error_stats["successful_recoveries"] == 1
    
    def test_error_callbacks(self, error_handler):
        """Test error callbacks are called"""
        callback_called = False
        callback_error = None
        
        def test_callback(error):
            nonlocal callback_called, callback_error
            callback_called = True
            callback_error = error
        
        error_handler.add_error_callback(test_callback)
        
        exception = ValueError("Test error")
        context = ErrorContext(
            timestamp=datetime.now().isoformat(),
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.SYSTEM
        )
        
        aura_error = error_handler.handle_error(exception, context)
        
        assert callback_called
        assert callback_error == aura_error
    
    def test_get_recent_errors(self, error_handler):
        """Test getting recent errors"""
        # Add multiple errors
        for i in range(15):
            exception = ValueError(f"Error {i}")
            context = ErrorContext(
                timestamp=datetime.now().isoformat(),
                severity=ErrorSeverity.LOW,
                category=ErrorCategory.SYSTEM
            )
            error_handler.handle_error(exception, context)
        
        recent_errors = error_handler.get_recent_errors(limit=5)
        assert len(recent_errors) == 5
        
        # Should get the most recent errors
        assert "Error 14" in recent_errors[-1].message
        assert "Error 10" in recent_errors[0].message
    
    def test_clear_error_history(self, error_handler):
        """Test clearing error history"""
        # Add some errors
        for i in range(5):
            exception = ValueError(f"Error {i}")
            context = ErrorContext(
                timestamp=datetime.now().isoformat(),
                severity=ErrorSeverity.LOW,
                category=ErrorCategory.SYSTEM
            )
            error_handler.handle_error(exception, context)
        
        assert len(error_handler.error_history) == 5
        
        error_handler.clear_error_history()
        
        assert len(error_handler.error_history) == 0
        # Stats should remain
        assert error_handler.error_stats["total_errors"] == 5
    
    def test_export_errors(self, error_handler, temp_dir):
        """Test exporting errors to file"""
        # Add some errors
        for i in range(3):
            exception = ValueError(f"Error {i}")
            context = ErrorContext(
                timestamp=datetime.now().isoformat(),
                severity=ErrorSeverity.LOW,
                category=ErrorCategory.SYSTEM
            )
            error_handler.handle_error(exception, context)
        
        export_file = temp_dir / "exported_errors.json"
        error_handler.export_errors(str(export_file))
        
        assert export_file.exists()
        
        # Verify content
        import json
        with open(export_file) as f:
            exported_data = json.load(f)
        
        assert len(exported_data) == 3
        assert exported_data[0]["message"] == "Error 0"

class TestConvenienceFunctions:
    """Test convenience functions"""
    
    def test_handle_error_function(self):
        """Test handle_error convenience function"""
        exception = ValueError("Test error")
        
        aura_error = handle_error(
            exception=exception,
            severity=ErrorSeverity.HIGH,
            category=ErrorCategory.SERVICE,
            service="test_service"
        )
        
        assert isinstance(aura_error, AuraError)
        assert aura_error.message == "Test error"
        assert aura_error.context.severity == ErrorSeverity.HIGH
        assert aura_error.context.category == ErrorCategory.SERVICE
        assert aura_error.context.service == "test_service"
    
    def test_handle_exceptions_decorator_sync(self):
        """Test handle_exceptions decorator for sync functions"""
        @handle_exceptions(
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.SYSTEM,
            reraise=False
        )
        def test_function():
            raise ValueError("Test error")
        
        result = test_function()
        assert result is None  # Should return None when reraise=False
        
        # Check that error was handled
        error_handler = get_error_handler()
        assert len(error_handler.error_history) > 0
        assert "Test error" in error_handler.error_history[-1].message
    
    @pytest.mark.asyncio
    async def test_handle_exceptions_decorator_async(self):
        """Test handle_exceptions decorator for async functions"""
        @handle_exceptions(
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.SYSTEM,
            reraise=False
        )
        async def test_async_function():
            raise ValueError("Async test error")
        
        result = await test_async_function()
        assert result is None
        
        # Check that error was handled
        error_handler = get_error_handler()
        assert len(error_handler.error_history) > 0
        assert "Async test error" in error_handler.error_history[-1].message
    
    def test_handle_exceptions_decorator_reraise(self):
        """Test handle_exceptions decorator with reraise=True"""
        @handle_exceptions(
            severity=ErrorSeverity.MEDIUM,
            category=ErrorCategory.SYSTEM,
            reraise=True
        )
        def test_function():
            raise ValueError("Test error")
        
        with pytest.raises(ValueError, match="Test error"):
            test_function()
        
        # Error should still be handled
        error_handler = get_error_handler()
        assert len(error_handler.error_history) > 0

class TestAuraError:
    """Test AuraError class"""
    
    def test_aura_error_creation(self):
        """Test AuraError creation"""
        context = ErrorContext(
            timestamp=datetime.now().isoformat(),
            severity=ErrorSeverity.HIGH,
            category=ErrorCategory.SERVICE,
            service="test_service"
        )
        
        error = AuraError(
            error_id="TEST_001",
            message="Test error message",
            context=context,
            exception_type="ValueError",
            recovery_suggestions=["Restart service", "Check configuration"]
        )
        
        assert error.error_id == "TEST_001"
        assert error.message == "Test error message"
        assert error.context.service == "test_service"
        assert len(error.recovery_suggestions) == 2
    
    def test_aura_error_to_dict(self):
        """Test AuraError to_dict method"""
        context = ErrorContext(
            timestamp=datetime.now().isoformat(),
            severity=ErrorSeverity.HIGH,
            category=ErrorCategory.SERVICE
        )
        
        error = AuraError(
            error_id="TEST_001",
            message="Test error",
            context=context,
            exception_type="ValueError"
        )
        
        error_dict = error.to_dict()
        
        assert isinstance(error_dict, dict)
        assert error_dict["error_id"] == "TEST_001"
        assert error_dict["message"] == "Test error"
        assert error_dict["exception_type"] == "ValueError"
    
    def test_aura_error_to_json(self):
        """Test AuraError to_json method"""
        context = ErrorContext(
            timestamp=datetime.now().isoformat(),
            severity=ErrorSeverity.HIGH,
            category=ErrorCategory.SERVICE
        )
        
        error = AuraError(
            error_id="TEST_001",
            message="Test error",
            context=context,
            exception_type="ValueError"
        )
        
        json_str = error.to_json()
        
        import json
        parsed = json.loads(json_str)
        assert parsed["error_id"] == "TEST_001"
        assert parsed["message"] == "Test error"

@pytest.mark.integration
class TestErrorHandlerIntegration:
    """Integration tests for error handler"""
    
    @pytest.mark.asyncio
    async def test_error_handler_with_recovery(self, error_handler):
        """Test error handler with recovery in realistic scenario"""
        recovery_attempts = []
        
        async def service_recovery_handler(error):
            recovery_attempts.append(error.error_id)
            # Simulate successful recovery
            await asyncio.sleep(0.01)
            return True
        
        error_handler.register_recovery_handler(
            ErrorCategory.SERVICE,
            "ConnectionError",
            service_recovery_handler
        )
        
        # Simulate service connection error
        exception = ConnectionError("Service unavailable")
        context = ErrorContext(
            timestamp=datetime.now().isoformat(),
            severity=ErrorSeverity.HIGH,
            category=ErrorCategory.SERVICE,
            service="llm_service"
        )
        
        aura_error = error_handler.handle_error(
            exception, context, auto_recover=True
        )
        
        # Wait for recovery
        await asyncio.sleep(0.1)
        
        assert len(recovery_attempts) == 1
        assert recovery_attempts[0] == aura_error.error_id
        assert error_handler.error_stats["successful_recoveries"] == 1
    
    def test_multiple_error_categories(self, error_handler):
        """Test handling multiple error categories"""
        error_scenarios = [
            (ValueError("Invalid input"), ErrorCategory.USER_INPUT, ErrorSeverity.LOW),
            (ConnectionError("Network error"), ErrorCategory.NETWORK, ErrorSeverity.HIGH),
            (FileNotFoundError("Config missing"), ErrorCategory.CONFIGURATION, ErrorSeverity.MEDIUM),
            (RuntimeError("Model error"), ErrorCategory.MODEL, ErrorSeverity.HIGH),
            (Exception("Plugin error"), ErrorCategory.PLUGIN, ErrorSeverity.MEDIUM)
        ]
        
        for exception, category, severity in error_scenarios:
            context = ErrorContext(
                timestamp=datetime.now().isoformat(),
                severity=severity,
                category=category
            )
            error_handler.handle_error(exception, context)
        
        stats = error_handler.get_error_stats()
        assert stats["total_errors"] == 5
        assert stats["by_category"]["user_input"] == 1
        assert stats["by_category"]["network"] == 1
        assert stats["by_category"]["configuration"] == 1
        assert stats["by_category"]["model"] == 1
        assert stats["by_category"]["plugin"] == 1