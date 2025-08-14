#!/usr/bin/env python3
"""
Input Validation Utilities for Security Components
"""

import re
import logging
from typing import Optional, List, Dict, Any
from email_validator import validate_email, EmailNotValidError

logger = logging.getLogger(__name__)

class InputValidator:
    """Centralized input validation for security components."""
    
    # Password complexity patterns
    PASSWORD_PATTERNS = {
        'uppercase': re.compile(r'[A-Z]'),
        'lowercase': re.compile(r'[a-z]'),
        'digit': re.compile(r'\d'),
        'special': re.compile(r'[!@#$%^&*(),.?":{}|<>]')
    }
    
    # Username pattern (alphanumeric, underscore, hyphen)
    USERNAME_PATTERN = re.compile(r'^[a-zA-Z0-9_-]{3,50}$')
    
    # API key pattern (base64url safe characters)
    API_KEY_PATTERN = re.compile(r'^[A-Za-z0-9_-]{32,}$')
    
    @classmethod
    def validate_username(cls, username: str) -> bool:
        """Validate username format."""
        if not username or not isinstance(username, str):
            return False
        return bool(cls.USERNAME_PATTERN.match(username))
    
    @classmethod
    def validate_email(cls, email: str) -> bool:
        """Validate email format."""
        if not email or not isinstance(email, str):
            return False
        
        try:
            validate_email(email)
            return True
        except EmailNotValidError:
            return False
    
    @classmethod
    def validate_password(cls, password: str, min_length: int = 8, 
                         require_complexity: bool = True) -> Dict[str, Any]:
        """
        Validate password strength.
        
        Returns:
            Dict with 'valid' boolean and 'issues' list
        """
        result = {'valid': True, 'issues': []}
        
        if not password or not isinstance(password, str):
            result['valid'] = False
            result['issues'].append("Password is required")
            return result
        
        # Length check
        if len(password) < min_length:
            result['valid'] = False
            result['issues'].append(f"Password must be at least {min_length} characters long")
        
        if require_complexity:
            # Complexity checks
            if not cls.PASSWORD_PATTERNS['uppercase'].search(password):
                result['valid'] = False
                result['issues'].append("Password must contain at least one uppercase letter")
            
            if not cls.PASSWORD_PATTERNS['lowercase'].search(password):
                result['valid'] = False
                result['issues'].append("Password must contain at least one lowercase letter")
            
            if not cls.PASSWORD_PATTERNS['digit'].search(password):
                result['valid'] = False
                result['issues'].append("Password must contain at least one digit")
            
            if not cls.PASSWORD_PATTERNS['special'].search(password):
                result['valid'] = False
                result['issues'].append("Password must contain at least one special character")
        
        # Common password checks
        common_passwords = [
            'password', '123456', 'password123', 'admin', 'qwerty',
            'letmein', 'welcome', 'monkey', '1234567890'
        ]
        
        if password.lower() in common_passwords:
            result['valid'] = False
            result['issues'].append("Password is too common")
        
        return result
    
    @classmethod
    def validate_api_key_format(cls, api_key: str) -> bool:
        """Validate API key format."""
        if not api_key or not isinstance(api_key, str):
            return False
        return bool(cls.API_KEY_PATTERN.match(api_key))
    
    @classmethod
    def validate_ip_address(cls, ip_address: str) -> bool:
        """Validate IP address format."""
        if not ip_address or not isinstance(ip_address, str):
            return False
        
        import ipaddress
        try:
            ipaddress.ip_address(ip_address)
            return True
        except ValueError:
            return False
    
    @classmethod
    def sanitize_string(cls, value: str, max_length: int = 255) -> str:
        """Sanitize string input."""
        if not isinstance(value, str):
            return ""
        
        # Remove null bytes and control characters
        sanitized = ''.join(char for char in value if ord(char) >= 32 or char in '\t\n\r')
        
        # Truncate to max length
        return sanitized[:max_length]
    
    @classmethod
    def validate_json_structure(cls, data: Any, required_fields: List[str] = None) -> Dict[str, Any]:
        """Validate JSON structure."""
        result = {'valid': True, 'issues': []}
        
        if not isinstance(data, dict):
            result['valid'] = False
            result['issues'].append("Data must be a JSON object")
            return result
        
        if required_fields:
            for field in required_fields:
                if field not in data:
                    result['valid'] = False
                    result['issues'].append(f"Required field missing: {field}")
        
        return result