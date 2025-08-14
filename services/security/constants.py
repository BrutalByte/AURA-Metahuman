#!/usr/bin/env python3
"""
Security Constants and Configuration Values
"""

from enum import Enum

# Authentication Constants
DEFAULT_JWT_EXPIRY = 3600  # 1 hour
DEFAULT_SESSION_TIMEOUT = 86400  # 24 hours
DEFAULT_MAX_FAILED_ATTEMPTS = 5
DEFAULT_LOCKOUT_DURATION = 900  # 15 minutes
DEFAULT_PASSWORD_MIN_LENGTH = 8
DEFAULT_RATE_LIMIT = 1000  # requests per hour

# Database Constants
DEFAULT_MAX_DB_CONNECTIONS = 10
AUTH_ATTEMPT_RETENTION_DAYS = 30
SESSION_CLEANUP_INTERVAL = 3600  # 1 hour

# Encryption Constants
FERNET_KEY_LENGTH = 44  # Base64 encoded Fernet key length
ENCRYPTION_KEY_PERMISSIONS = 0o600

# API Key Constants
API_KEY_MIN_LENGTH = 32
API_KEY_DEFAULT_RATE_LIMIT = 1000

# Security Headers
SECURITY_HEADERS = {
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'X-XSS-Protection': '1; mode=block',
    'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
    'Content-Security-Policy': "default-src 'self'",
    'Referrer-Policy': 'strict-origin-when-cross-origin'
}

# Rate Limiting
class RateLimitWindow(Enum):
    """Rate limiting time windows."""
    MINUTE = 60
    HOUR = 3600
    DAY = 86400

# Password Complexity Requirements
PASSWORD_COMPLEXITY = {
    'min_length': 8,
    'require_uppercase': True,
    'require_lowercase': True,
    'require_digit': True,
    'require_special': True,
    'max_length': 128
}

# Common weak passwords to reject
COMMON_PASSWORDS = [
    'password', '123456', 'password123', 'admin', 'qwerty',
    'letmein', 'welcome', 'monkey', '1234567890', 'abc123',
    'password1', '12345678', 'sunshine', 'iloveyou', 'princess'
]

# File paths
DEFAULT_CONFIG_DIRECTORIES = [
    '/etc/aura',
    '/opt/aura/config',
    './config'
]

DEFAULT_ENCRYPTION_KEY_PATH = '/etc/aura/config_key'
DEFAULT_AUTH_DB_PATH = '/var/lib/aura/auth.db'

# Validation patterns
VALIDATION_PATTERNS = {
    'username': r'^[a-zA-Z0-9_-]{3,50}$',
    'api_key': r'^[A-Za-z0-9_-]{32,}$',
    'email': r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
}

# Error messages
ERROR_MESSAGES = {
    'invalid_username': 'Username must be 3-50 characters, alphanumeric with underscore/hyphen only',
    'invalid_email': 'Please provide a valid email address',
    'weak_password': 'Password does not meet complexity requirements',
    'user_not_found': 'User not found',
    'invalid_credentials': 'Invalid username or password',
    'account_locked': 'Account is locked due to too many failed attempts',
    'account_disabled': 'Account is disabled',
    'session_expired': 'Session has expired',
    'insufficient_permissions': 'Insufficient permissions for this operation',
    'rate_limit_exceeded': 'Rate limit exceeded, please try again later'
}