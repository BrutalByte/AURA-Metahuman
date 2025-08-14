#!/usr/bin/env python3
"""
Security Validation Utilities
Common validation patterns extracted for reuse
"""

import re
import ipaddress
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass

@dataclass
class ValidationResult:
    """Result of validation check."""
    valid: bool
    error_message: Optional[str] = None
    details: Dict[str, Any] = None

class SecurityValidationUtils:
    """Common security validation utilities."""
    
    @staticmethod
    def validate_request_size(content_length: Optional[str], max_size: int) -> ValidationResult:
        """Validate request content length."""
        if not content_length:
            return ValidationResult(valid=True)
        
        try:
            size = int(content_length)
            if size > max_size:
                return ValidationResult(
                    valid=False,
                    error_message=f"Request too large. Maximum size: {max_size} bytes",
                    details={"actual_size": size, "max_size": max_size}
                )
            return ValidationResult(valid=True)
        except ValueError:
            return ValidationResult(
                valid=False,
                error_message="Invalid Content-Length header"
            )
    
    @staticmethod
    def validate_header_size(headers: Dict[str, str], max_size: int) -> ValidationResult:
        """Validate total header size."""
        total_size = sum(len(k) + len(v) for k, v in headers.items())
        
        if total_size > max_size:
            return ValidationResult(
                valid=False,
                error_message=f"Headers too large. Maximum size: {max_size} bytes",
                details={"actual_size": total_size, "max_size": max_size}
            )
        
        return ValidationResult(valid=True)
    
    @staticmethod
    def validate_user_agent(user_agent: str, max_length: int = 512) -> ValidationResult:
        """Validate User-Agent header."""
        if len(user_agent) > max_length:
            return ValidationResult(
                valid=False,
                error_message="User-Agent header too long",
                details={"length": len(user_agent), "max_length": max_length}
            )
        
        return ValidationResult(valid=True)
    
    @staticmethod
    def detect_suspicious_patterns(value: str) -> ValidationResult:
        """Detect suspicious patterns in input."""
        suspicious_patterns = [
            (r'<script[^>]*>.*?</script>', "Script injection"),
            (r'javascript:', "JavaScript protocol"),
            (r'on\w+\s*=', "Event handler injection"),
            (r'eval\s*\(', "Code evaluation"),
            (r'union\s+select', "SQL injection"),
            (r'drop\s+table', "SQL injection"),
            (r'\.\./\.\.', "Path traversal"),
            (r'%2e%2e%2f', "Encoded path traversal"),
        ]
        
        for pattern, description in suspicious_patterns:
            if re.search(pattern, value, re.IGNORECASE):
                return ValidationResult(
                    valid=False,
                    error_message="Suspicious request pattern detected",
                    details={"pattern": description, "matched_pattern": pattern}
                )
        
        return ValidationResult(valid=True)
    
    @staticmethod
    def validate_ip_address(ip_str: str) -> ValidationResult:
        """Validate IP address format."""
        try:
            ipaddress.ip_address(ip_str)
            return ValidationResult(valid=True)
        except ValueError:
            return ValidationResult(
                valid=False,
                error_message=f"Invalid IP address: {ip_str}"
            )
    
    @staticmethod
    def check_ip_in_range(ip_str: str, allowed_ranges: List[str]) -> ValidationResult:
        """Check if IP is in allowed ranges."""
        try:
            ip = ipaddress.ip_address(ip_str)
            
            for range_str in allowed_ranges:
                try:
                    network = ipaddress.ip_network(range_str, strict=False)
                    if ip in network:
                        return ValidationResult(valid=True)
                except ValueError:
                    continue
            
            return ValidationResult(
                valid=False,
                error_message=f"IP {ip_str} not in allowed ranges",
                details={"allowed_ranges": allowed_ranges}
            )
            
        except ValueError:
            return ValidationResult(
                valid=False,
                error_message=f"Invalid IP address: {ip_str}"
            )

class RequestValidator:
    """Composite request validator using utilities."""
    
    def __init__(self, max_request_size: int = 10 * 1024 * 1024, 
                 max_header_size: int = 8192):
        self.max_request_size = max_request_size
        self.max_header_size = max_header_size
        self.utils = SecurityValidationUtils()
    
    def validate_request(self, headers: Dict[str, str], 
                        content_length: Optional[str] = None) -> List[ValidationResult]:
        """Validate entire request."""
        results = []
        
        # Validate request size
        if content_length:
            results.append(self.utils.validate_request_size(content_length, self.max_request_size))
        
        # Validate header size
        results.append(self.utils.validate_header_size(headers, self.max_header_size))
        
        # Validate User-Agent
        user_agent = headers.get("user-agent", "")
        if user_agent:
            results.append(self.utils.validate_user_agent(user_agent))
        
        # Check for suspicious patterns in headers
        for header_name, header_value in headers.items():
            result = self.utils.detect_suspicious_patterns(header_value)
            if not result.valid:
                result.details = result.details or {}
                result.details["header"] = header_name
                results.append(result)
        
        return results
    
    def get_validation_summary(self, results: List[ValidationResult]) -> Dict[str, Any]:
        """Get summary of validation results."""
        valid_count = sum(1 for r in results if r.valid)
        invalid_results = [r for r in results if not r.valid]
        
        return {
            "overall_valid": len(invalid_results) == 0,
            "total_checks": len(results),
            "passed_checks": valid_count,
            "failed_checks": len(invalid_results),
            "errors": [r.error_message for r in invalid_results if r.error_message],
            "details": [r.details for r in invalid_results if r.details]
        }

# Usage in SecurityMiddleware would be:
"""
class SecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, config: SecurityConfig):
        super().__init__(app)
        self.config = config
        self.request_validator = RequestValidator(
            max_request_size=config.max_request_size,
            max_header_size=config.max_header_size
        )
    
    async def _validate_request(self, request: Request) -> Dict[str, Any]:
        # Use the validator
        results = self.request_validator.validate_request(
            dict(request.headers),
            request.headers.get("content-length")
        )
        
        return self.request_validator.get_validation_summary(results)
"""