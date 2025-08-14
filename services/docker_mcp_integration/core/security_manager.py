"""Security manager for Docker MCP Integration service."""

import asyncio
import hashlib
import hmac
import json
import os
import ssl
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum
import secrets
import structlog
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import httpx

logger = structlog.get_logger(__name__)


class SecurityLevel(Enum):
    """Security levels for operations."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AuthenticationMethod(Enum):
    """Authentication methods."""
    NONE = "none"
    TOKEN = "token"
    CERTIFICATE = "certificate"
    MUTUAL_TLS = "mutual_tls"
    API_KEY = "api_key"


@dataclass
class SecurityConfig:
    """Security configuration."""
    enable_tls: bool = True
    verify_certificates: bool = True
    min_tls_version: str = "TLSv1.2"
    cipher_suites: List[str] = field(default_factory=lambda: [
        "ECDHE-RSA-AES256-GCM-SHA384",
        "ECDHE-RSA-AES128-GCM-SHA256",
        "ECDHE-RSA-AES256-SHA384",
        "ECDHE-RSA-AES128-SHA256"
    ])
    
    # Certificate paths
    ca_cert_path: Optional[str] = None
    client_cert_path: Optional[str] = None
    client_key_path: Optional[str] = None
    
    # Authentication
    authentication_method: AuthenticationMethod = AuthenticationMethod.TOKEN
    api_key: Optional[str] = None
    token_secret: Optional[str] = None
    token_expiry_hours: int = 24
    
    # Access control
    allowed_operations: List[str] = field(default_factory=lambda: [
        "list", "get", "start", "stop", "restart", "logs", "stats"
    ])
    blocked_operations: List[str] = field(default_factory=list)
    
    # Rate limiting
    enable_rate_limiting: bool = True
    max_requests_per_minute: int = 100
    max_requests_per_hour: int = 1000
    
    # Security monitoring
    enable_audit_logging: bool = True
    enable_intrusion_detection: bool = True
    max_failed_attempts: int = 5
    lockout_duration_minutes: int = 15


@dataclass
class SecurityContext:
    """Security context for operations."""
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    client_ip: Optional[str] = None
    user_agent: Optional[str] = None
    authentication_method: Optional[AuthenticationMethod] = None
    permissions: List[str] = field(default_factory=list)
    security_level: SecurityLevel = SecurityLevel.MEDIUM
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class SecurityEvent:
    """Security event for audit logging."""
    event_type: str
    severity: str
    message: str
    context: SecurityContext
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


class SecurityManager:
    """Manages security for Docker MCP Integration service."""
    
    def __init__(self, config: SecurityConfig):
        self.config = config
        self.security_events: List[SecurityEvent] = []
        self.failed_attempts: Dict[str, List[datetime]] = {}
        self.locked_clients: Dict[str, datetime] = {}
        self.active_sessions: Dict[str, SecurityContext] = {}
        self.rate_limits: Dict[str, List[datetime]] = {}
        
        # Initialize TLS context
        self.tls_context: Optional[ssl.SSLContext] = None
        self._initialize_tls()
        
        # Initialize encryption key
        self.encryption_key = self._derive_encryption_key()
    
    def _initialize_tls(self):
        """Initialize TLS context with security settings."""
        if not self.config.enable_tls:
            logger.warning("TLS is disabled - this is not recommended for production")
            return
        
        try:
            # Create SSL context
            self.tls_context = ssl.create_default_context()
            
            # Set minimum TLS version
            if self.config.min_tls_version == "TLSv1.3":
                self.tls_context.minimum_version = ssl.TLSVersion.TLSv1_3
            elif self.config.min_tls_version == "TLSv1.2":
                self.tls_context.minimum_version = ssl.TLSVersion.TLSv1_2
            else:
                logger.warning("Unsupported TLS version, using TLSv1.2", 
                             version=self.config.min_tls_version)
                self.tls_context.minimum_version = ssl.TLSVersion.TLSv1_2
            
            # Configure certificate verification
            if self.config.verify_certificates:
                self.tls_context.check_hostname = True
                self.tls_context.verify_mode = ssl.CERT_REQUIRED
            else:
                logger.warning("Certificate verification is disabled")
                self.tls_context.check_hostname = False
                self.tls_context.verify_mode = ssl.CERT_NONE
            
            # Load CA certificate if provided
            if self.config.ca_cert_path and Path(self.config.ca_cert_path).exists():
                self.tls_context.load_verify_locations(self.config.ca_cert_path)
                logger.info("Loaded CA certificate", path=self.config.ca_cert_path)
            
            # Load client certificate if provided
            if (self.config.client_cert_path and self.config.client_key_path and
                Path(self.config.client_cert_path).exists() and 
                Path(self.config.client_key_path).exists()):
                
                self.tls_context.load_cert_chain(
                    self.config.client_cert_path,
                    self.config.client_key_path
                )
                logger.info("Loaded client certificate", 
                           cert_path=self.config.client_cert_path)
            
            # Set cipher suites
            if self.config.cipher_suites:
                cipher_string = ":".join(self.config.cipher_suites)
                self.tls_context.set_ciphers(cipher_string)
                logger.debug("Configured cipher suites", ciphers=cipher_string)
            
            logger.info("TLS context initialized successfully")
            
        except Exception as e:
            logger.error("Failed to initialize TLS context", error=str(e))
            raise
    
    def _derive_encryption_key(self) -> bytes:
        """Derive encryption key from token secret."""
        if not self.config.token_secret:
            # Generate a random key if no secret is provided
            return secrets.token_bytes(32)
        
        # Derive key from secret using PBKDF2
        salt = b"docker_mcp_integration_salt"
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        return kdf.derive(self.config.token_secret.encode())
    
    def get_tls_context(self) -> Optional[ssl.SSLContext]:
        """Get TLS context for secure connections."""
        return self.tls_context
    
    def create_secure_http_client(self, base_url: str, timeout: float = 30.0) -> httpx.AsyncClient:
        """Create secure HTTP client with TLS configuration."""
        
        # Configure TLS verification
        if self.config.enable_tls and self.tls_context:
            verify = self.tls_context
        elif self.config.verify_certificates:
            verify = True
        else:
            verify = False
            logger.warning("Creating HTTP client without certificate verification")
        
        # Create client with security settings
        client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            verify=verify,
            limits=httpx.Limits(
                max_keepalive_connections=10,
                max_connections=20,
                keepalive_expiry=30.0
            )
        )
        
        return client
    
    def generate_api_token(self, user_id: str, permissions: List[str]) -> str:
        """Generate secure API token."""
        
        payload = {
            "user_id": user_id,
            "permissions": permissions,
            "issued_at": int(time.time()),
            "expires_at": int(time.time()) + (self.config.token_expiry_hours * 3600),
            "nonce": secrets.token_hex(16)
        }
        
        # Serialize and encrypt payload
        payload_json = json.dumps(payload, sort_keys=True)
        encrypted_payload = self._encrypt_data(payload_json.encode())
        
        # Create HMAC signature
        signature = hmac.new(
            self.encryption_key,
            encrypted_payload,
            hashlib.sha256
        ).hexdigest()
        
        # Combine encrypted payload and signature
        token_data = {
            "payload": encrypted_payload.hex(),
            "signature": signature
        }
        
        return json.dumps(token_data)
    
    def validate_api_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Validate API token and return payload."""
        
        try:
            # Parse token
            token_data = json.loads(token)
            encrypted_payload = bytes.fromhex(token_data["payload"])
            signature = token_data["signature"]
            
            # Verify signature
            expected_signature = hmac.new(
                self.encryption_key,
                encrypted_payload,
                hashlib.sha256
            ).hexdigest()
            
            if not hmac.compare_digest(signature, expected_signature):
                logger.warning("Token signature verification failed")
                return None
            
            # Decrypt payload
            decrypted_payload = self._decrypt_data(encrypted_payload)
            payload = json.loads(decrypted_payload.decode())
            
            # Check expiration
            if payload["expires_at"] < int(time.time()):
                logger.warning("Token has expired", user_id=payload.get("user_id"))
                return None
            
            return payload
            
        except Exception as e:
            logger.error("Token validation failed", error=str(e))
            return None
    
    def _encrypt_data(self, data: bytes) -> bytes:
        """Encrypt data using AES-GCM."""
        
        # Generate random IV
        iv = secrets.token_bytes(12)
        
        # Create cipher
        cipher = Cipher(
            algorithms.AES(self.encryption_key),
            modes.GCM(iv)
        )
        encryptor = cipher.encryptor()
        
        # Encrypt data
        ciphertext = encryptor.update(data) + encryptor.finalize()
        
        # Combine IV, tag, and ciphertext
        return iv + encryptor.tag + ciphertext
    
    def _decrypt_data(self, encrypted_data: bytes) -> bytes:
        """Decrypt data using AES-GCM."""
        
        # Extract IV, tag, and ciphertext
        iv = encrypted_data[:12]
        tag = encrypted_data[12:28]
        ciphertext = encrypted_data[28:]
        
        # Create cipher
        cipher = Cipher(
            algorithms.AES(self.encryption_key),
            modes.GCM(iv, tag)
        )
        decryptor = cipher.decryptor()
        
        # Decrypt data
        return decryptor.update(ciphertext) + decryptor.finalize()
    
    def authenticate_request(self, headers: Dict[str, str], client_ip: str) -> Optional[SecurityContext]:
        """Authenticate incoming request."""
        
        # Check if client is locked out
        if self._is_client_locked(client_ip):
            self._log_security_event(
                "authentication_blocked",
                "high",
                f"Authentication blocked for locked client: {client_ip}",
                SecurityContext(client_ip=client_ip)
            )
            return None
        
        # Extract authentication information
        auth_header = headers.get("Authorization", "")
        api_key_header = headers.get("X-API-Key", "")
        
        context = SecurityContext(
            client_ip=client_ip,
            user_agent=headers.get("User-Agent"),
            timestamp=datetime.utcnow()
        )
        
        # Authenticate based on method
        if self.config.authentication_method == AuthenticationMethod.NONE:
            context.authentication_method = AuthenticationMethod.NONE
            context.permissions = self.config.allowed_operations.copy()
            return context
        
        elif self.config.authentication_method == AuthenticationMethod.TOKEN:
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
                payload = self.validate_api_token(token)
                
                if payload:
                    context.user_id = payload["user_id"]
                    context.permissions = payload["permissions"]
                    context.authentication_method = AuthenticationMethod.TOKEN
                    context.session_id = secrets.token_hex(16)
                    
                    self.active_sessions[context.session_id] = context
                    
                    self._log_security_event(
                        "authentication_success",
                        "info",
                        f"Token authentication successful for user: {context.user_id}",
                        context
                    )
                    
                    return context
        
        elif self.config.authentication_method == AuthenticationMethod.API_KEY:
            if api_key_header and api_key_header == self.config.api_key:
                context.authentication_method = AuthenticationMethod.API_KEY
                context.permissions = self.config.allowed_operations.copy()
                context.session_id = secrets.token_hex(16)
                
                self.active_sessions[context.session_id] = context
                
                self._log_security_event(
                    "authentication_success",
                    "info",
                    "API key authentication successful",
                    context
                )
                
                return context
        
        # Authentication failed
        self._record_failed_attempt(client_ip)
        
        self._log_security_event(
            "authentication_failed",
            "warning",
            f"Authentication failed for client: {client_ip}",
            context
        )
        
        return None
    
    def authorize_operation(self, context: SecurityContext, operation: str, resource: str) -> bool:
        """Authorize operation for given context."""
        
        # Check if operation is blocked
        if operation in self.config.blocked_operations:
            self._log_security_event(
                "authorization_denied",
                "warning",
                f"Operation {operation} is blocked",
                context,
                {"operation": operation, "resource": resource}
            )
            return False
        
        # Check if operation is allowed
        if operation not in context.permissions:
            self._log_security_event(
                "authorization_denied",
                "warning",
                f"Operation {operation} not permitted for user",
                context,
                {"operation": operation, "resource": resource}
            )
            return False
        
        # Check rate limits
        if not self._check_rate_limit(context.client_ip or "unknown"):
            self._log_security_event(
                "rate_limit_exceeded",
                "warning",
                "Rate limit exceeded",
                context,
                {"operation": operation, "resource": resource}
            )
            return False
        
        self._log_security_event(
            "authorization_granted",
            "info",
            f"Operation {operation} authorized",
            context,
            {"operation": operation, "resource": resource}
        )
        
        return True
    
    def validate_docker_operation(self, operation: str, params: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate Docker operation parameters for security."""
        
        # Check for dangerous operations
        dangerous_operations = [
            "exec", "attach", "export", "import", "load", "save"
        ]
        
        if operation in dangerous_operations:
            return False, f"Operation {operation} is not allowed for security reasons"
        
        # Validate container operations
        if operation in ["start", "stop", "restart", "kill", "remove"]:
            container_id = params.get("container_id")
            if not container_id:
                return False, "Container ID is required"
            
            # Validate container ID format (basic validation)
            if not isinstance(container_id, str) or len(container_id) < 12:
                return False, "Invalid container ID format"
        
        # Validate image operations
        if operation in ["pull", "push", "tag", "remove_image"]:
            image_name = params.get("image_name")
            if not image_name:
                return False, "Image name is required"
            
            # Check for suspicious image names
            suspicious_patterns = ["../", "~", "$", "`", ";", "|", "&"]
            if any(pattern in image_name for pattern in suspicious_patterns):
                return False, "Image name contains suspicious characters"
        
        # Validate volume operations
        if operation in ["create_volume", "remove_volume"]:
            volume_name = params.get("volume_name")
            if not volume_name:
                return False, "Volume name is required"
            
            # Validate volume name
            if not volume_name.replace("_", "").replace("-", "").isalnum():
                return False, "Volume name contains invalid characters"
        
        return True, "Operation validated successfully"
    
    def _is_client_locked(self, client_ip: str) -> bool:
        """Check if client is locked due to failed attempts."""
        
        if client_ip in self.locked_clients:
            lockout_time = self.locked_clients[client_ip]
            lockout_duration = timedelta(minutes=self.config.lockout_duration_minutes)
            
            if datetime.utcnow() - lockout_time < lockout_duration:
                return True
            else:
                # Lockout expired, remove from locked clients
                del self.locked_clients[client_ip]
        
        return False
    
    def _record_failed_attempt(self, client_ip: str):
        """Record failed authentication attempt."""
        
        now = datetime.utcnow()
        
        if client_ip not in self.failed_attempts:
            self.failed_attempts[client_ip] = []
        
        # Add current attempt
        self.failed_attempts[client_ip].append(now)
        
        # Remove attempts older than 1 hour
        one_hour_ago = now - timedelta(hours=1)
        self.failed_attempts[client_ip] = [
            attempt for attempt in self.failed_attempts[client_ip]
            if attempt > one_hour_ago
        ]
        
        # Check if client should be locked
        if len(self.failed_attempts[client_ip]) >= self.config.max_failed_attempts:
            self.locked_clients[client_ip] = now
            
            self._log_security_event(
                "client_locked",
                "high",
                f"Client locked due to {self.config.max_failed_attempts} failed attempts",
                SecurityContext(client_ip=client_ip)
            )
    
    def _check_rate_limit(self, client_ip: str) -> bool:
        """Check if client is within rate limits."""
        
        if not self.config.enable_rate_limiting:
            return True
        
        now = datetime.utcnow()
        
        if client_ip not in self.rate_limits:
            self.rate_limits[client_ip] = []
        
        # Remove old requests
        one_minute_ago = now - timedelta(minutes=1)
        one_hour_ago = now - timedelta(hours=1)
        
        self.rate_limits[client_ip] = [
            request_time for request_time in self.rate_limits[client_ip]
            if request_time > one_hour_ago
        ]
        
        # Check limits
        recent_requests = [
            request_time for request_time in self.rate_limits[client_ip]
            if request_time > one_minute_ago
        ]
        
        if len(recent_requests) >= self.config.max_requests_per_minute:
            return False
        
        if len(self.rate_limits[client_ip]) >= self.config.max_requests_per_hour:
            return False
        
        # Record current request
        self.rate_limits[client_ip].append(now)
        
        return True
    
    def _log_security_event(
        self, 
        event_type: str, 
        severity: str, 
        message: str, 
        context: SecurityContext,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Log security event."""
        
        event = SecurityEvent(
            event_type=event_type,
            severity=severity,
            message=message,
            context=context,
            metadata=metadata or {}
        )
        
        self.security_events.append(event)
        
        # Log to structured logger
        logger.bind(
            event_type=event_type,
            severity=severity,
            user_id=context.user_id,
            client_ip=context.client_ip,
            session_id=context.session_id,
            **event.metadata
        ).info(message)
        
        # Keep only recent events (last 1000)
        if len(self.security_events) > 1000:
            self.security_events = self.security_events[-1000:]
    
    def get_security_status(self) -> Dict[str, Any]:
        """Get current security status."""
        
        return {
            "tls_enabled": self.config.enable_tls,
            "certificate_verification": self.config.verify_certificates,
            "authentication_method": self.config.authentication_method.value,
            "rate_limiting_enabled": self.config.enable_rate_limiting,
            "audit_logging_enabled": self.config.enable_audit_logging,
            "active_sessions": len(self.active_sessions),
            "locked_clients": len(self.locked_clients),
            "recent_security_events": len([
                event for event in self.security_events
                if event.timestamp > datetime.utcnow() - timedelta(hours=1)
            ]),
            "failed_attempts_tracked": len(self.failed_attempts)
        }
    
    def get_security_events(
        self, 
        limit: int = 100, 
        severity: Optional[str] = None,
        event_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get security events with optional filtering."""
        
        events = self.security_events
        
        # Filter by severity
        if severity:
            events = [event for event in events if event.severity == severity]
        
        # Filter by event type
        if event_type:
            events = [event for event in events if event.event_type == event_type]
        
        # Sort by timestamp (most recent first)
        events.sort(key=lambda x: x.timestamp, reverse=True)
        
        # Limit results
        events = events[:limit]
        
        # Convert to dict format
        return [
            {
                "event_type": event.event_type,
                "severity": event.severity,
                "message": event.message,
                "user_id": event.context.user_id,
                "client_ip": event.context.client_ip,
                "session_id": event.context.session_id,
                "timestamp": event.timestamp.isoformat(),
                "metadata": event.metadata
            }
            for event in events
        ]
    
    def cleanup_expired_sessions(self):
        """Clean up expired sessions and rate limit data."""
        
        now = datetime.utcnow()
        
        # Clean up expired sessions (older than 24 hours)
        expired_sessions = [
            session_id for session_id, context in self.active_sessions.items()
            if now - context.timestamp > timedelta(hours=24)
        ]
        
        for session_id in expired_sessions:
            del self.active_sessions[session_id]
        
        # Clean up old rate limit data
        one_hour_ago = now - timedelta(hours=1)
        for client_ip in list(self.rate_limits.keys()):
            self.rate_limits[client_ip] = [
                request_time for request_time in self.rate_limits[client_ip]
                if request_time > one_hour_ago
            ]
            
            if not self.rate_limits[client_ip]:
                del self.rate_limits[client_ip]
        
        # Clean up old failed attempts
        for client_ip in list(self.failed_attempts.keys()):
            self.failed_attempts[client_ip] = [
                attempt for attempt in self.failed_attempts[client_ip]
                if attempt > one_hour_ago
            ]
            
            if not self.failed_attempts[client_ip]:
                del self.failed_attempts[client_ip]
        
        logger.debug("Security cleanup completed", 
                    expired_sessions=len(expired_sessions))