"""
AURA Core Error Handler
Centralized error handling, logging, and recovery mechanisms
"""

import logging
import traceback
import sys
import json
import time
from typing import Dict, Any, Optional, Callable, List
from enum import Enum
from dataclasses import dataclass, asdict
from datetime import datetime
import asyncio
from pathlib import Path

class ErrorSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ErrorCategory(Enum):
    SYSTEM = "system"
    SERVICE = "service"
    USER_INPUT = "user_input"
    NETWORK = "network"
    CONFIGURATION = "configuration"
    PLUGIN = "plugin"
    MODEL = "model"

@dataclass
class ErrorContext:
    """Context information for errors"""
    timestamp: str
    severity: ErrorSeverity
    category: ErrorCategory
    service: Optional[str] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    request_id: Optional[str] = None
    correlation_id: Optional[str] = None
    function: Optional[str] = None
    module: Optional[str] = None
    line_number: Optional[int] = None
    additional_data: Optional[Dict[str, Any]] = None

@dataclass
class AuraError:
    """Structured error representation"""
    error_id: str
    message: str
    context: ErrorContext
    exception_type: str
    stack_trace: Optional[str] = None
    recovery_suggestions: Optional[List[str]] = None
    auto_recoverable: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, default=str)

class ErrorHandler:
    """Centralized error handling system"""
    
    def __init__(self, log_file: Optional[str] = None):
        self.log_file = log_file or "aura_errors.log"
        self.error_history: List[AuraError] = []
        self.recovery_handlers: Dict[str, Callable] = {}
        self.error_callbacks: List[Callable] = []
        
        # Setup logging
        self.setup_logging()
        
        # Error statistics
        self.error_stats = {
            "total_errors": 0,
            "by_severity": {severity.value: 0 for severity in ErrorSeverity},
            "by_category": {category.value: 0 for category in ErrorCategory},
            "recovery_attempts": 0,
            "successful_recoveries": 0
        }
    
    def setup_logging(self):
        """Setup centralized logging with structured logging support"""
        try:
            # Try to use structured logging
            from .structured_logging import get_structured_logger
            self.logger = get_structured_logger("aura_error_handler", "error_handler")
            self.structured_logging = True
        except ImportError:
            # Fallback to standard logging
            log_dir = Path("logs")
            log_dir.mkdir(exist_ok=True)
            
            self.logger = logging.getLogger("aura_error_handler")
            self.logger.setLevel(logging.DEBUG)
            
            # File handler
            file_handler = logging.FileHandler(log_dir / self.log_file)
            file_handler.setLevel(logging.DEBUG)
            
            # Console handler
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.INFO)
            
            # Formatter
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            file_handler.setFormatter(formatter)
            console_handler.setFormatter(formatter)
            
            # Add handlers
            self.logger.addHandler(file_handler)
            self.logger.addHandler(console_handler)
            self.structured_logging = False
    
    def handle_error(
        self,
        exception: Exception,
        context: ErrorContext,
        recovery_suggestions: Optional[List[str]] = None,
        auto_recover: bool = False
    ) -> AuraError:
        """Handle an error with full context"""
        
        # Generate unique error ID
        error_id = f"AURA_{int(time.time())}_{len(self.error_history)}"
        
        # Create structured error
        aura_error = AuraError(
            error_id=error_id,
            message=str(exception),
            context=context,
            exception_type=type(exception).__name__,
            stack_trace=traceback.format_exc(),
            recovery_suggestions=recovery_suggestions or self._get_default_suggestions(context),
            auto_recoverable=auto_recover
        )
        
        # Log the error
        self._log_error(aura_error)
        
        # Update statistics
        self._update_stats(aura_error)
        
        # Store in history
        self.error_history.append(aura_error)
        
        # Mark for auto-recovery if enabled (will be handled by recovery system)
        aura_error.auto_recoverable = auto_recover
        
        # Notify callbacks
        self._notify_callbacks(aura_error)
        
        return aura_error
    
    def _log_error(self, error: AuraError):
        """Log error with appropriate level and structured data"""
        log_message = f"[{error.error_id}] {error.message}"
        
        # Prepare structured data
        log_data = {
            "error_id": error.error_id,
            "exception_type": error.exception_type,
            "category": error.context.category.value,
            "service": error.context.service,
            "auto_recoverable": error.auto_recoverable,
            "recovery_suggestions": error.recovery_suggestions
        }
        
        if hasattr(self, 'structured_logging') and self.structured_logging:
            # Use structured logging
            if error.context.severity == ErrorSeverity.CRITICAL:
                self.logger.critical(log_message, **log_data)
            elif error.context.severity == ErrorSeverity.HIGH:
                self.logger.error(log_message, **log_data)
            elif error.context.severity == ErrorSeverity.MEDIUM:
                self.logger.warning(log_message, **log_data)
            else:
                self.logger.info(log_message, **log_data)
            
            # Log stack trace as debug if available
            if error.stack_trace:
                self.logger.debug("Error stack trace", 
                                error_id=error.error_id,
                                stack_trace=error.stack_trace)
        else:
            # Fallback to standard logging
            if error.context.severity == ErrorSeverity.CRITICAL:
                self.logger.critical(log_message)
            elif error.context.severity == ErrorSeverity.HIGH:
                self.logger.error(log_message)
            elif error.context.severity == ErrorSeverity.MEDIUM:
                self.logger.warning(log_message)
            else:
                self.logger.info(log_message)
            
            # Log additional context
            self.logger.debug(f"Error context: {error.context}")
            if error.stack_trace:
                self.logger.debug(f"Stack trace: {error.stack_trace}")
    
    def _update_stats(self, error: AuraError):
        """Update error statistics"""
        self.error_stats["total_errors"] += 1
        self.error_stats["by_severity"][error.context.severity.value] += 1
        self.error_stats["by_category"][error.context.category.value] += 1
    
    def _get_default_suggestions(self, context: ErrorContext) -> List[str]:
        """Get default recovery suggestions based on context"""
        suggestions = []
        
        if context.category == ErrorCategory.SERVICE:
            suggestions.extend([
                "Check if the service is running",
                "Restart the service",
                "Check service logs for more details"
            ])
        elif context.category == ErrorCategory.NETWORK:
            suggestions.extend([
                "Check internet connection",
                "Verify API keys and endpoints",
                "Check firewall settings"
            ])
        elif context.category == ErrorCategory.CONFIGURATION:
            suggestions.extend([
                "Verify configuration files",
                "Check environment variables",
                "Reset to default configuration"
            ])
        elif context.category == ErrorCategory.MODEL:
            suggestions.extend([
                "Check if model files exist",
                "Verify model compatibility",
                "Try a different model"
            ])
        
        return suggestions
    
    async def _attempt_recovery(self, error: AuraError):
        """Attempt automatic error recovery"""
        self.error_stats["recovery_attempts"] += 1
        
        recovery_key = f"{error.context.category.value}_{error.exception_type}"
        
        if recovery_key in self.recovery_handlers:
            try:
                self.logger.info(f"Attempting recovery for error {error.error_id}")
                success = await self.recovery_handlers[recovery_key](error)
                
                if success:
                    self.error_stats["successful_recoveries"] += 1
                    self.logger.info(f"Successfully recovered from error {error.error_id}")
                else:
                    self.logger.warning(f"Recovery failed for error {error.error_id}")
                    
            except Exception as recovery_exception:
                self.logger.error(f"Recovery handler failed: {recovery_exception}")
    
    def register_recovery_handler(self, category: ErrorCategory, exception_type: str, handler: Callable):
        """Register a recovery handler for specific error types"""
        key = f"{category.value}_{exception_type}"
        self.recovery_handlers[key] = handler
        self.logger.info(f"Registered recovery handler for {key}")
    
    def add_error_callback(self, callback: Callable):
        """Add callback to be notified of errors"""
        self.error_callbacks.append(callback)
    
    def _notify_callbacks(self, error: AuraError):
        """Notify all registered callbacks"""
        for callback in self.error_callbacks:
            try:
                callback(error)
            except Exception as e:
                self.logger.error(f"Error callback failed: {e}")
    
    def get_error_stats(self) -> Dict[str, Any]:
        """Get error statistics"""
        return self.error_stats.copy()
    
    def get_recent_errors(self, limit: int = 10) -> List[AuraError]:
        """Get recent errors"""
        return self.error_history[-limit:]
    
    def clear_error_history(self):
        """Clear error history (keep stats)"""
        self.error_history.clear()
        self.logger.info("Error history cleared")
    
    def export_errors(self, file_path: str, format: str = "json"):
        """Export error history to file"""
        if format.lower() == "json":
            with open(file_path, 'w') as f:
                json.dump([error.to_dict() for error in self.error_history], f, indent=2, default=str)
        else:
            raise ValueError(f"Unsupported format: {format}")
        
        self.logger.info(f"Exported {len(self.error_history)} errors to {file_path}")

# Global error handler instance
_global_error_handler: Optional[ErrorHandler] = None

def get_error_handler() -> ErrorHandler:
    """Get global error handler instance"""
    global _global_error_handler
    if _global_error_handler is None:
        _global_error_handler = ErrorHandler()
    return _global_error_handler

def handle_error(
    exception: Exception,
    severity: ErrorSeverity = ErrorSeverity.MEDIUM,
    category: ErrorCategory = ErrorCategory.SYSTEM,
    service: Optional[str] = None,
    recovery_suggestions: Optional[List[str]] = None,
    auto_recover: bool = False,
    **kwargs
) -> AuraError:
    """Convenience function to handle errors"""
    import inspect
    
    # Get caller information
    frame = inspect.currentframe()
    caller_frame = frame.f_back if frame else None
    
    function_name = None
    module_name = None
    line_number = None
    
    if caller_frame:
        function_name = caller_frame.f_code.co_name
        module_name = caller_frame.f_globals.get('__name__')
        line_number = caller_frame.f_lineno
    
    # Get correlation context from structured logging
    correlation_id = None
    request_id = None
    user_id = None
    session_id = None
    
    try:
        from .structured_logging import get_correlation_context
        context_data = get_correlation_context()
        correlation_id = context_data.get('correlation_id')
        request_id = context_data.get('request_id')
        user_id = context_data.get('user_id')
        session_id = context_data.get('session_id')
    except ImportError:
        # Fallback: generate correlation ID if structured logging not available
        import uuid
        correlation_id = str(uuid.uuid4())
    
    context = ErrorContext(
        timestamp=datetime.now().isoformat(),
        severity=severity,
        category=category,
        service=service,
        correlation_id=correlation_id,
        request_id=request_id,
        user_id=user_id,
        session_id=session_id,
        function=function_name,
        module=module_name,
        line_number=line_number,
        additional_data=kwargs
    )
    
    return get_error_handler().handle_error(
        exception=exception,
        context=context,
        recovery_suggestions=recovery_suggestions,
        auto_recover=auto_recover
    )

# Decorator for automatic error handling
def handle_exceptions(
    severity: ErrorSeverity = ErrorSeverity.MEDIUM,
    category: ErrorCategory = ErrorCategory.SYSTEM,
    service: Optional[str] = None,
    auto_recover: bool = False,
    reraise: bool = True
):
    """Decorator to automatically handle exceptions"""
    def decorator(func):
        if asyncio.iscoroutinefunction(func):
            async def async_wrapper(*args, **kwargs):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    handle_error(
                        exception=e,
                        severity=severity,
                        category=category,
                        service=service,
                        auto_recover=auto_recover,
                        function=func.__name__
                    )
                    if reraise:
                        raise
                    return None
            return async_wrapper
        else:
            def sync_wrapper(*args, **kwargs):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    handle_error(
                        exception=e,
                        severity=severity,
                        category=category,
                        service=service,
                        auto_recover=auto_recover,
                        function=func.__name__
                    )
                    if reraise:
                        raise
                    return None
            return sync_wrapper
    return decorator

# Example recovery handlers
async def service_connection_recovery(error: AuraError) -> bool:
    """Example recovery handler for service connection errors"""
    if error.context.service:
        # Attempt to restart service connection
        # This would be implemented based on specific service architecture
        await asyncio.sleep(1)  # Simulate recovery attempt
        return True
    return False

async def model_loading_recovery(error: AuraError) -> bool:
    """Example recovery handler for model loading errors"""
    # Attempt to reload model or switch to fallback
    await asyncio.sleep(2)  # Simulate recovery attempt
    return True

# Register default recovery handlers
def setup_default_recovery_handlers():
    """Setup default recovery handlers"""
    handler = get_error_handler()
    
    handler.register_recovery_handler(
        ErrorCategory.SERVICE, 
        "ConnectionError", 
        service_connection_recovery
    )
    
    handler.register_recovery_handler(
        ErrorCategory.MODEL,
        "ModelLoadError",
        model_loading_recovery
    )

# Initialize default handlers
setup_default_recovery_handlers()