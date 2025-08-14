#!/usr/bin/env python3
"""
Security Middleware for AURA System
Provides request validation, rate limiting, CORS, and security headers
"""

import asyncio
import logging
import time
import json
from typing import Dict, List, Any, Optional, Callable, Set
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict
import ipaddress
from fastapi import Request, Response, HTTPException
from fastapi.middleware.base import BaseHTTPMiddleware
from fastapi.responses import JSONResponse
import re

from .constants import (
    SECURITY_HEADERS, RateLimitWindow, DEFAULT_RATE_LIMIT,
    ERROR_MESSAGES
)
from .input_validator import InputValidator

logger = logging.getLogger(__name__)

@dataclass
class RateLimitRule:
    """Rate limiting rule configuration."""
    requests_per_window: int
    window_seconds: int
    identifier_type: str  # 'ip', 'user', 'api_key'
    paths: Optional[List[str]] = None  # Specific paths, None for all
    methods: Optional[List[str]] = None  # Specific methods, None for all

@dataclass
class SecurityConfig:
    """Security middleware configuration."""
    enable_rate_limiting: bool = True
    enable_request_validation: bool = True
    enable_security_headers: bool = True
    enable_cors: bool = True
    enable_csrf_protection: bool = True
    enable_ip_filtering: bool = False
    
    # Rate limiting configuration
    default_rate_limit: int = DEFAULT_RATE_LIMIT
    rate_limit_rules: List[RateLimitRule] = field(default_factory=list)
    
    # CORS configuration
    allowed_origins: List[str] = field(default_factory=lambda: ["http://localhost:3000"])
    allowed_methods: List[str] = field(default_factory=lambda: ["GET", "POST", "PUT", "DELETE", "OPTIONS"])
    allowed_headers: List[str] = field(default_factory=lambda: ["*"])
    
    # IP filtering
    blocked_ips: Set[str] = field(default_factory=set)
    allowed_ips: Optional[Set[str]] = None  # None means all IPs allowed
    
    # Request validation
    max_request_size: int = 10 * 1024 * 1024  # 10MB
    max_header_size: int = 8192  # 8KB
    
    # CSRF protection
    csrf_token_header: str = "X-CSRF-Token"
    csrf_cookie_name: str = "csrf_token"

class SecurityMiddleware(BaseHTTPMiddleware):
    """Security middleware for request processing."""
    
    def __init__(self, app, config: SecurityConfig):
        super().__init__(app)
        self.config = config
        self.rate_limit_storage: Dict[str, Dict[str, Any]] = defaultdict(dict)
        self.cleanup_interval = 300  # 5 minutes
        self.last_cleanup = time.time()
        
        # Initialize rate limiting rules
        if not self.config.rate_limit_rules:
            self._initialize_default_rate_limits()
        
        logger.info("Security middleware initialized")
    
    def _initialize_default_rate_limits(self):
        """Initialize default rate limiting rules."""
        self.config.rate_limit_rules = [
            # General API rate limit
            RateLimitRule(
                requests_per_window=1000,
                window_seconds=3600,  # 1 hour
                identifier_type='ip'
            ),
            # Stricter limits for authentication endpoints
            RateLimitRule(
                requests_per_window=10,
                window_seconds=300,  # 5 minutes
                identifier_type='ip',
                paths=['/api/v1/auth/login', '/api/v1/auth/register']
            ),
            # API key based limits
            RateLimitRule(
                requests_per_window=5000,
                window_seconds=3600,  # 1 hour
                identifier_type='api_key'
            )
        ]
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request through security middleware."""
        start_time = time.time()
        
        try:
            # Cleanup old rate limit entries periodically
            await self._cleanup_rate_limits()
            
            # IP filtering
            if self.config.enable_ip_filtering:
                if not await self._check_ip_allowed(request):
                    return JSONResponse(
                        status_code=403,
                        content={"error": "IP address not allowed"}
                    )
            
            # Request validation
            if self.config.enable_request_validation:
                validation_result = await self._validate_request(request)
                if not validation_result["valid"]:
                    return JSONResponse(
                        status_code=400,
                        content={"error": validation_result["error"]}
                    )
            
            # Rate limiting
            if self.config.enable_rate_limiting:
                rate_limit_result = await self._check_rate_limits(request)
                if not rate_limit_result["allowed"]:
                    return JSONResponse(
                        status_code=429,
                        content={
                            "error": ERROR_MESSAGES["rate_limit_exceeded"],
                            "retry_after": rate_limit_result.get("retry_after", 60)
                        },
                        headers={"Retry-After": str(rate_limit_result.get("retry_after", 60))}
                    )
            
            # CSRF protection for state-changing requests
            if self.config.enable_csrf_protection:
                if request.method in ["POST", "PUT", "DELETE", "PATCH"]:
                    if not await self._validate_csrf_token(request):
                        return JSONResponse(
                            status_code=403,
                            content={"error": "CSRF token validation failed"}
                        )
            
            # Process request
            response = await call_next(request)
            
            # Add security headers
            if self.config.enable_security_headers:
                self._add_security_headers(response)
            
            # Add CORS headers
            if self.config.enable_cors:
                self._add_cors_headers(request, response)
            
            # Log security metrics
            processing_time = time.time() - start_time
            logger.debug(f"Security middleware processed request in {processing_time:.3f}s")
            
            return response
            
        except Exception as e:
            logger.error(f"Security middleware error: {e}")
            return JSONResponse(
                status_code=500,
                content={"error": "Internal security error"}
            )
    
    async def _check_ip_allowed(self, request: Request) -> bool:
        """Check if client IP is allowed."""
        client_ip = self._get_client_ip(request)
        
        # Check blocked IPs
        if client_ip in self.config.blocked_ips:
            logger.warning(f"Blocked IP attempted access: {client_ip}")
            return False
        
        # Check allowed IPs (if whitelist is configured)
        if self.config.allowed_ips is not None:
            if client_ip not in self.config.allowed_ips:
                logger.warning(f"Non-whitelisted IP attempted access: {client_ip}")
                return False
        
        return True
    
    async def _validate_request(self, request: Request) -> Dict[str, Any]:
        """Validate request structure and content."""
        try:
            # Check request size
            content_length = request.headers.get("content-length")
            if content_length and int(content_length) > self.config.max_request_size:
                return {
                    "valid": False,
                    "error": f"Request too large. Maximum size: {self.config.max_request_size} bytes"
                }
            
            # Check header size
            total_header_size = sum(len(k) + len(v) for k, v in request.headers.items())
            if total_header_size > self.config.max_header_size:
                return {
                    "valid": False,
                    "error": f"Headers too large. Maximum size: {self.config.max_header_size} bytes"
                }
            
            # Validate common headers
            user_agent = request.headers.get("user-agent", "")
            if len(user_agent) > 512:  # Reasonable user agent length
                return {
                    "valid": False,
                    "error": "User-Agent header too long"
                }
            
            # Check for suspicious patterns in headers
            for header_name, header_value in request.headers.items():
                if self._contains_suspicious_patterns(header_value):
                    logger.warning(f"Suspicious pattern detected in header {header_name}: {header_value}")
                    return {
                        "valid": False,
                        "error": "Suspicious request pattern detected"
                    }
            
            return {"valid": True}
            
        except Exception as e:
            logger.error(f"Request validation error: {e}")
            return {
                "valid": False,
                "error": "Request validation failed"
            }
    
    def _contains_suspicious_patterns(self, value: str) -> bool:
        """Check for suspicious patterns in request data."""
        suspicious_patterns = [
            r'<script[^>]*>.*?</script>',  # Script tags
            r'javascript:',  # JavaScript protocol
            r'on\w+\s*=',  # Event handlers
            r'eval\s*\(',  # eval() calls
            r'union\s+select',  # SQL injection
            r'drop\s+table',  # SQL injection
            r'\.\./\.\.',  # Path traversal
            r'%2e%2e%2f',  # Encoded path traversal
        ]
        
        for pattern in suspicious_patterns:
            if re.search(pattern, value, re.IGNORECASE):
                return True
        
        return False
    
    async def _check_rate_limits(self, request: Request) -> Dict[str, Any]:
        """Check if request is within rate limits."""
        current_time = time.time()
        client_ip = self._get_client_ip(request)
        
        for rule in self.config.rate_limit_rules:
            # Check if rule applies to this request
            if not self._rule_applies(rule, request):
                continue
            
            # Get identifier for rate limiting
            identifier = self._get_rate_limit_identifier(request, rule.identifier_type)
            if not identifier:
                continue
            
            # Create storage key
            storage_key = f"{rule.identifier_type}:{identifier}:{rule.window_seconds}"
            
            # Get or create rate limit data
            if storage_key not in self.rate_limit_storage:
                self.rate_limit_storage[storage_key] = {
                    "requests": [],
                    "window_start": current_time
                }
            
            rate_data = self.rate_limit_storage[storage_key]
            
            # Clean old requests outside the window
            window_start = current_time - rule.window_seconds
            rate_data["requests"] = [
                req_time for req_time in rate_data["requests"] 
                if req_time > window_start
            ]
            
            # Check if limit exceeded
            if len(rate_data["requests"]) >= rule.requests_per_window:
                oldest_request = min(rate_data["requests"])
                retry_after = int(oldest_request + rule.window_seconds - current_time)
                
                logger.warning(f"Rate limit exceeded for {identifier} on rule {rule.identifier_type}")
                return {
                    "allowed": False,
                    "retry_after": max(retry_after, 1)
                }
            
            # Add current request
            rate_data["requests"].append(current_time)
        
        return {"allowed": True}
    
    def _rule_applies(self, rule: RateLimitRule, request: Request) -> bool:
        """Check if a rate limit rule applies to the request."""
        # Check paths
        if rule.paths:
            if not any(request.url.path.startswith(path) for path in rule.paths):
                return False
        
        # Check methods
        if rule.methods:
            if request.method not in rule.methods:
                return False
        
        return True
    
    def _get_rate_limit_identifier(self, request: Request, identifier_type: str) -> Optional[str]:
        """Get identifier for rate limiting."""
        if identifier_type == "ip":
            return self._get_client_ip(request)
        elif identifier_type == "user":
            # Extract user ID from request (would need authentication context)
            return request.headers.get("x-user-id")
        elif identifier_type == "api_key":
            return request.headers.get("x-api-key")
        
        return None
    
    def _get_client_ip(self, request: Request) -> str:
        """Get client IP address from request."""
        # Check for forwarded headers (reverse proxy)
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip
        
        # Fallback to direct connection
        return request.client.host if request.client else "unknown"
    
    async def _validate_csrf_token(self, request: Request) -> bool:
        """Validate CSRF token for state-changing requests."""
        # Get token from header
        csrf_token = request.headers.get(self.config.csrf_token_header.lower())
        
        if not csrf_token:
            return False
        
        # In a real implementation, you would validate the token
        # against a stored value or cryptographic signature
        # For now, just check that it exists and has reasonable length
        return len(csrf_token) >= 16
    
    def _add_security_headers(self, response: Response):
        """Add security headers to response."""
        for header_name, header_value in SECURITY_HEADERS.items():
            response.headers[header_name] = header_value
    
    def _add_cors_headers(self, request: Request, response: Response):
        """Add CORS headers to response."""
        origin = request.headers.get("origin")
        
        # Check if origin is allowed
        if origin and (
            "*" in self.config.allowed_origins or 
            origin in self.config.allowed_origins
        ):
            response.headers["Access-Control-Allow-Origin"] = origin
        elif not origin and "*" in self.config.allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = "*"
        
        response.headers["Access-Control-Allow-Methods"] = ", ".join(self.config.allowed_methods)
        response.headers["Access-Control-Allow-Headers"] = ", ".join(self.config.allowed_headers)
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Max-Age"] = "86400"  # 24 hours
    
    async def _cleanup_rate_limits(self):
        """Clean up old rate limit entries."""
        current_time = time.time()
        
        if current_time - self.last_cleanup < self.cleanup_interval:
            return
        
        # Remove expired entries
        expired_keys = []
        for key, data in self.rate_limit_storage.items():
            # Extract window seconds from key
            try:
                window_seconds = int(key.split(":")[-1])
                if current_time - data.get("window_start", 0) > window_seconds * 2:
                    expired_keys.append(key)
            except (ValueError, IndexError):
                expired_keys.append(key)  # Remove malformed keys
        
        for key in expired_keys:
            del self.rate_limit_storage[key]
        
        self.last_cleanup = current_time
        
        if expired_keys:
            logger.debug(f"Cleaned up {len(expired_keys)} expired rate limit entries")

# Utility functions for middleware configuration
def create_security_middleware(app, **config_overrides) -> SecurityMiddleware:
    """Create security middleware with configuration."""
    config = SecurityConfig(**config_overrides)
    return SecurityMiddleware(app, config)

def add_ip_to_blocklist(middleware: SecurityMiddleware, ip_address: str):
    """Add IP address to blocklist."""
    try:
        # Validate IP address
        ipaddress.ip_address(ip_address)
        middleware.config.blocked_ips.add(ip_address)
        logger.info(f"Added IP to blocklist: {ip_address}")
    except ValueError:
        logger.error(f"Invalid IP address: {ip_address}")

def remove_ip_from_blocklist(middleware: SecurityMiddleware, ip_address: str):
    """Remove IP address from blocklist."""
    middleware.config.blocked_ips.discard(ip_address)
    logger.info(f"Removed IP from blocklist: {ip_address}")

def add_rate_limit_rule(middleware: SecurityMiddleware, rule: RateLimitRule):
    """Add custom rate limit rule."""
    middleware.config.rate_limit_rules.append(rule)
    logger.info(f"Added rate limit rule: {rule.identifier_type} - {rule.requests_per_window}/{rule.window_seconds}s")