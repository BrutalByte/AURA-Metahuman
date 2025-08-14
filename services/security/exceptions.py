#!/usr/bin/env python3
"""
Custom Exceptions for Security Module
Provides consistent error handling across security components
"""

class SecurityException(Exception):
    """Base exception for security-related errors."""
    
    def __init__(self, message: str, error_code: str = None, details: dict = None):
        super().__init__(message)
        self.error_code = error_code
        self.details = details or {}

class AuthenticationException(SecurityException):
    """Authentication-related errors."""
    pass

class AuthorizationException(SecurityException):
    """Authorization-related errors."""
    pass

class RateLimitException(SecurityException):
    """Rate limiting errors."""
    
    def __init__(self, message: str, retry_after: int = None, **kwargs):
        super().__init__(message, **kwargs)
        self.retry_after = retry_after

class ValidationException(SecurityException):
    """Input validation errors."""
    
    def __init__(self, message: str, field: str = None, **kwargs):
        super().__init__(message, **kwargs)
        self.field = field

class ConfigurationException(SecurityException):
    """Configuration-related errors."""
    pass

class DatabaseException(SecurityException):
    """Database operation errors."""
    pass

# Specific authentication errors
class InvalidCredentialsException(AuthenticationException):
    """Invalid username/password."""
    pass

class AccountLockedException(AuthenticationException):
    """Account is locked due to failed attempts."""
    pass

class AccountDisabledException(AuthenticationException):
    """Account is disabled."""
    pass

class TokenExpiredException(AuthenticationException):
    """JWT or session token expired."""
    pass

class InvalidTokenException(AuthenticationException):
    """Invalid JWT or session token."""
    pass

# Specific authorization errors
class InsufficientPermissionsException(AuthorizationException):
    """User lacks required permissions."""
    pass

class InvalidScopeException(AuthorizationException):
    """Invalid permission scope."""
    pass