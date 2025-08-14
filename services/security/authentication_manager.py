#!/usr/bin/env python3
"""
Advanced Authentication and Authorization Manager for AURA Dependency Manager
Provides comprehensive security, user management, and access control capabilities
"""

import asyncio
import logging
import hashlib
import secrets
import time
import jwt
import bcrypt
from typing import Dict, List, Any, Optional, Set, Tuple, Union
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
import threading
from concurrent.futures import ThreadPoolExecutor
import aiohttp
import json
import re
from pathlib import Path
import sqlite3
import aiosqlite
from cryptography.fernet import Fernet
import base64
import uuid

# Import new security components
from .input_validator import InputValidator
from .database_manager import AuthDatabaseManager
from .constants import (
    DEFAULT_JWT_EXPIRY, DEFAULT_SESSION_TIMEOUT, DEFAULT_MAX_FAILED_ATTEMPTS,
    DEFAULT_LOCKOUT_DURATION, DEFAULT_PASSWORD_MIN_LENGTH, ERROR_MESSAGES
)

# Import error handling
from ..common.error_handling import (
    ErrorHandler, ErrorSeverity, CircuitBreakerConfig, 
    get_error_handler, with_error_handling, with_circuit_breaker
)

# Configure logging
logger = logging.getLogger(__name__)

class AuthenticationMethod(Enum):
    """Authentication methods supported."""
    LOCAL = "local"
    JWT = "jwt"
    OAUTH2 = "oauth2"
    LDAP = "ldap"
    API_KEY = "api_key"
    CERTIFICATE = "certificate"

class UserRole(Enum):
    """User roles in the system."""
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"
    API_USER = "api_user"
    GUEST = "guest"

class Permission(Enum):
    """System permissions."""
    # Configuration permissions
    CONFIG_READ = "config:read"
    CONFIG_WRITE = "config:write"
    CONFIG_DELETE = "config:delete"
    
    # Dependency management permissions
    DEPENDENCY_READ = "dependency:read"
    DEPENDENCY_WRITE = "dependency:write"
    DEPENDENCY_DELETE = "dependency:delete"
    DEPENDENCY_SIMULATE = "dependency:simulate"
    
    # Monitoring permissions
    MONITORING_READ = "monitoring:read"
    MONITORING_WRITE = "monitoring:write"
    MONITORING_ALERTS = "monitoring:alerts"
    
    # System administration permissions
    SYSTEM_ADMIN = "system:admin"
    USER_MANAGEMENT = "user:management"
    AUDIT_READ = "audit:read"
    
    # API permissions
    API_READ = "api:read"
    API_WRITE = "api:write"
    API_ADMIN = "api:admin"

@dataclass
class User:
    """User account information."""
    id: str
    username: str
    email: str
    full_name: str
    roles: List[UserRole]
    permissions: Set[Permission]
    created_at: datetime
    last_login: Optional[datetime] = None
    is_active: bool = True
    is_locked: bool = False
    failed_login_attempts: int = 0
    password_hash: Optional[str] = None
    api_keys: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Session:
    """User session information."""
    session_id: str
    user_id: str
    created_at: datetime
    last_accessed: datetime
    expires_at: datetime
    ip_address: str
    user_agent: str
    is_active: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class AuthenticationAttempt:
    """Authentication attempt record."""
    timestamp: datetime
    username: str
    ip_address: str
    user_agent: str
    method: AuthenticationMethod
    success: bool
    failure_reason: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class APIKey:
    """API key information."""
    key_id: str
    key_hash: str
    user_id: str
    name: str
    permissions: Set[Permission]
    created_at: datetime
    expires_at: Optional[datetime] = None
    last_used: Optional[datetime] = None
    is_active: bool = True
    rate_limit: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

class AdvancedAuthenticationManager:
    """Advanced authentication and authorization manager."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.users: Dict[str, User] = {}
        self.sessions: Dict[str, Session] = {}
        self.api_keys: Dict[str, APIKey] = {}
        self.auth_attempts: List[AuthenticationAttempt] = []
        
        # Configuration with secure defaults
        self.jwt_secret = config.get('jwt_secret', secrets.token_urlsafe(32))
        self.jwt_algorithm = config.get('jwt_algorithm', 'HS256')
        self.jwt_expiry = config.get('jwt_expiry', DEFAULT_JWT_EXPIRY)
        self.session_timeout = config.get('session_timeout', DEFAULT_SESSION_TIMEOUT)
        self.max_failed_attempts = config.get('max_failed_attempts', DEFAULT_MAX_FAILED_ATTEMPTS)
        self.lockout_duration = config.get('lockout_duration', DEFAULT_LOCKOUT_DURATION)
        self.password_min_length = config.get('password_min_length', DEFAULT_PASSWORD_MIN_LENGTH)
        self.require_password_complexity = config.get('require_password_complexity', True)
        
        # Initialize new security components
        self.input_validator = InputValidator()
        self.db_manager = AuthDatabaseManager(
            db_path=config.get('database_path', '/var/lib/aura/auth.db'),
            max_connections=config.get('max_db_connections', 10)
        )
        
        # Initialize error handling
        self.error_handler = get_error_handler("authentication_manager")
        self.error_handler.add_circuit_breaker("database", CircuitBreakerConfig(
            failure_threshold=5,
            recovery_timeout=60,
            success_threshold=3
        ))
        self.error_handler.add_circuit_breaker("jwt", CircuitBreakerConfig(
            failure_threshold=10,
            recovery_timeout=30,
            success_threshold=2
        ))
        
        # Register fallback strategies
        self.error_handler.register_fallback("authentication", self._authentication_fallback)
        self.error_handler.register_fallback("session_validation", self._session_validation_fallback)
        
        # Rate limiting
        self.rate_limits: Dict[str, List[float]] = {}
        self.default_rate_limit = config.get('default_rate_limit', 1000)  # requests per hour
        
        # Threading
        self.lock = threading.RLock()
        self.executor = ThreadPoolExecutor(max_workers=4)
        
        # Role-permission mapping
        self.role_permissions = self._initialize_role_permissions()
        
        # Background tasks
        self.cleanup_task = None
        self.running = False
        
        logger.info("Advanced authentication manager initialized with enhanced security components")
    
    def _validate_username(self, username: str) -> bool:
        """Validate username format."""
        if not username or len(username) < 3 or len(username) > 50:
            return False
        
        # Allow alphanumeric, underscore, hyphen, and dot
        import re
        pattern = r'^[a-zA-Z0-9._-]+$'
        return bool(re.match(pattern, username))
    
    def _validate_email(self, email: str) -> bool:
        """Validate email format."""
        if not email or len(email) > 254:
            return False
        
        import re
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))
    
    def _hash_password(self, password: str) -> str:
        """Hash password using bcrypt."""
        salt = bcrypt.gensalt()
        return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')
    
    def _verify_password(self, password: str, password_hash: str) -> bool:
        """Verify password against hash."""
        try:
            return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
        except Exception as e:
            logger.error(f"Password verification error: {e}")
            return False
    
    def _hash_api_key(self, api_key: str) -> str:
        """Hash API key for storage."""
        return hashlib.sha256(api_key.encode()).hexdigest()
    
    @with_circuit_breaker("authentication_manager", "database")
    async def _update_user_in_db(self, user: User):
        """Update user in database."""
        try:
            await self.db_manager.update_user_login_info(
                user_id=user.id,
                last_login=user.last_login or datetime.now(),
                failed_attempts=user.failed_login_attempts,
                is_locked=user.is_locked
            )
        except Exception as e:
            await self.error_handler.handle_error(e, "update_user_in_db", ErrorSeverity.MEDIUM)
            raise
    
    async def _update_api_key_in_db(self, api_key: APIKey):
        """Update API key in database."""
        try:
            await self.db_connection.execute('''
                UPDATE api_keys SET last_used = ? WHERE key_id = ?
            ''', (
                api_key.last_used.isoformat() if api_key.last_used else None,
                api_key.key_id
            ))
            await self.db_connection.commit()
        except Exception as e:
            logger.error(f"Error updating API key in database: {e}")
    
    async def _record_auth_attempt(self, attempt: AuthenticationAttempt):
        """Record authentication attempt."""
        try:
            attempt_data = {
                'timestamp': attempt.timestamp,
                'username': attempt.username,
                'ip_address': attempt.ip_address,
                'user_agent': attempt.user_agent,
                'method': attempt.method.value,
                'success': attempt.success,
                'failure_reason': attempt.failure_reason,
                'metadata': attempt.metadata
            }
            
            await self.db_manager.record_auth_attempt(attempt_data)
            
            # Also store in memory for quick access
            self.auth_attempts.append(attempt)
            
        except Exception as e:
            logger.error(f"Error recording auth attempt: {e}")
    
    async def _check_rate_limit(self, identifier: str, rate_limit: Optional[int]) -> bool:
        """Check if identifier is within rate limits."""
        if not rate_limit:
            rate_limit = self.default_rate_limit
        
        current_time = time.time()
        hour_ago = current_time - 3600  # 1 hour window
        
        # Clean old entries
        if identifier in self.rate_limits:
            self.rate_limits[identifier] = [
                timestamp for timestamp in self.rate_limits[identifier]
                if timestamp > hour_ago
            ]
        else:
            self.rate_limits[identifier] = []
        
        # Check limit
        if len(self.rate_limits[identifier]) >= rate_limit:
            return False
        
        # Add current request
        self.rate_limits[identifier].append(current_time)
        return True
    
    def _initialize_role_permissions(self) -> Dict[UserRole, Set[Permission]]:
        """Initialize role-permission mappings."""
        return {
            UserRole.ADMIN: {
                Permission.CONFIG_READ, Permission.CONFIG_WRITE, Permission.CONFIG_DELETE,
                Permission.DEPENDENCY_READ, Permission.DEPENDENCY_WRITE, Permission.DEPENDENCY_DELETE,
                Permission.DEPENDENCY_SIMULATE, Permission.MONITORING_READ, Permission.MONITORING_WRITE,
                Permission.MONITORING_ALERTS, Permission.SYSTEM_ADMIN, Permission.USER_MANAGEMENT,
                Permission.AUDIT_READ, Permission.API_READ, Permission.API_WRITE, Permission.API_ADMIN
            },
            UserRole.OPERATOR: {
                Permission.CONFIG_READ, Permission.CONFIG_WRITE,
                Permission.DEPENDENCY_READ, Permission.DEPENDENCY_WRITE, Permission.DEPENDENCY_SIMULATE,
                Permission.MONITORING_READ, Permission.MONITORING_WRITE, Permission.MONITORING_ALERTS,
                Permission.API_READ, Permission.API_WRITE
            },
            UserRole.VIEWER: {
                Permission.CONFIG_READ, Permission.DEPENDENCY_READ,
                Permission.MONITORING_READ, Permission.API_READ
            },
            UserRole.API_USER: {
                Permission.API_READ, Permission.API_WRITE,
                Permission.DEPENDENCY_READ, Permission.DEPENDENCY_WRITE,
                Permission.MONITORING_READ
            },
            UserRole.GUEST: {
                Permission.CONFIG_READ, Permission.DEPENDENCY_READ, Permission.MONITORING_READ
            }
        }
    
    async def start(self):
        """Start the authentication manager."""
        if self.running:
            logger.warning("Authentication manager is already running")
            return
        
        self.running = True
        logger.info("Starting advanced authentication manager")
        
        # Initialize database manager
        await self.db_manager.initialize()
        
        # Initialize legacy database (for backward compatibility)
        await self._initialize_database()
        
        # Load existing data
        await self._load_users()
        await self._load_api_keys()
        
        # Create default admin user if none exists
        await self._create_default_admin()
        
        # Start cleanup task
        self.cleanup_task = asyncio.create_task(self._cleanup_loop())
        
        logger.info("Advanced authentication manager started with enhanced security")
    
    async def stop(self):
        """Stop the authentication manager."""
        if not self.running:
            return
        
        self.running = False
        logger.info("Stopping advanced authentication manager")
        
        # Cancel cleanup task
        if self.cleanup_task:
            self.cleanup_task.cancel()
            try:
                await self.cleanup_task
            except asyncio.CancelledError:
                pass
        
        # Close database managers
        await self.db_manager.close()
        if self.db_connection:
            await self.db_connection.close()
        
        self.executor.shutdown(wait=True)
        
        logger.info("Advanced authentication manager stopped")
    
    async def _initialize_database(self):
        """Initialize the authentication database."""
        try:
            await self._setup_database_connection()
            await self._create_database_tables()
            logger.info("Authentication database initialized")
            
        except Exception as e:
            logger.error(f"Error initializing authentication database: {e}")
            raise
    
    async def _setup_database_connection(self):
        """Setup database connection and ensure directory exists."""
        # Initialize the database manager
        await self.db_manager.initialize()
        
        # Keep legacy connection for backward compatibility during migration
        self.db_path = self.config.get('database_path', '/var/lib/aura/auth.db')
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db_connection = await aiosqlite.connect(self.db_path)
    
    async def _create_database_tables(self):
        """Create all required database tables."""
        # Users table
        await self.db_connection.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                password_hash TEXT,
                roles TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_login TEXT,
                is_active BOOLEAN DEFAULT 1,
                is_locked BOOLEAN DEFAULT 0,
                failed_login_attempts INTEGER DEFAULT 0,
                metadata TEXT DEFAULT '{}'
            )
        ''')
        
        # Sessions table
        await self.db_connection.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_accessed TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                ip_address TEXT NOT NULL,
                user_agent TEXT NOT NULL,
                is_active BOOLEAN DEFAULT 1,
                metadata TEXT DEFAULT '{}',
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        # API keys table
        await self.db_connection.execute('''
            CREATE TABLE IF NOT EXISTS api_keys (
                key_id TEXT PRIMARY KEY,
                key_hash TEXT UNIQUE NOT NULL,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                permissions TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT,
                last_used TEXT,
                is_active BOOLEAN DEFAULT 1,
                rate_limit INTEGER,
                metadata TEXT DEFAULT '{}',
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        # Authentication attempts table
        await self.db_connection.execute('''
            CREATE TABLE IF NOT EXISTS auth_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                username TEXT NOT NULL,
                ip_address TEXT NOT NULL,
                user_agent TEXT NOT NULL,
                method TEXT NOT NULL,
                success BOOLEAN NOT NULL,
                failure_reason TEXT,
                metadata TEXT DEFAULT '{}'
            )
        ''')
        
        await self.db_connection.commit()
    
    async def _load_users(self):
        """Load users from database."""
        try:
            async with self.db_connection.execute('SELECT * FROM users') as cursor:
                async for row in cursor:
                    user = User(
                        id=row[0],
                        username=row[1],
                        email=row[2],
                        full_name=row[3],
                        password_hash=row[4],
                        roles=[UserRole(role) for role in json.loads(row[5])],
                        created_at=datetime.fromisoformat(row[6]),
                        last_login=datetime.fromisoformat(row[7]) if row[7] else None,
                        is_active=bool(row[8]),
                        is_locked=bool(row[9]),
                        failed_login_attempts=row[10],
                        metadata=json.loads(row[11])
                    )
                    
                    # Calculate permissions from roles
                    user.permissions = set()
                    for role in user.roles:
                        user.permissions.update(self.role_permissions.get(role, set()))
                    
                    self.users[user.id] = user
            
            logger.info(f"Loaded {len(self.users)} users from database")
            
        except Exception as e:
            logger.error(f"Error loading users: {e}")
    
    async def _load_api_keys(self):
        """Load API keys from database."""
        try:
            async with self.db_connection.execute('SELECT * FROM api_keys') as cursor:
                async for row in cursor:
                    api_key = APIKey(
                        key_id=row[0],
                        key_hash=row[1],
                        user_id=row[2],
                        name=row[3],
                        permissions={Permission(perm) for perm in json.loads(row[4])},
                        created_at=datetime.fromisoformat(row[5]),
                        expires_at=datetime.fromisoformat(row[6]) if row[6] else None,
                        last_used=datetime.fromisoformat(row[7]) if row[7] else None,
                        is_active=bool(row[8]),
                        rate_limit=row[9],
                        metadata=json.loads(row[10])
                    )
                    
                    self.api_keys[api_key.key_id] = api_key
            
            logger.info(f"Loaded {len(self.api_keys)} API keys from database")
            
        except Exception as e:
            logger.error(f"Error loading API keys: {e}")
    
    async def _create_default_admin(self):
        """Create default admin user if none exists."""
        admin_users = [user for user in self.users.values() if UserRole.ADMIN in user.roles]
        
        if not admin_users:
            logger.info("No admin users found, creating default admin")
            
            default_password = secrets.token_urlsafe(16)
            
            await self.create_user(
                username="admin",
                email="admin@aura.local",
                full_name="System Administrator",
                password=default_password,
                roles=[UserRole.ADMIN]
            )
            
            logger.warning(f"Created default admin user with password: {default_password}")
            logger.warning("Please change the default password immediately!")
    
    async def _cleanup_loop(self):
        """Background cleanup task."""
        while self.running:
            try:
                await self._cleanup_expired_sessions()
                await self._cleanup_old_auth_attempts()
                await asyncio.sleep(3600)  # Run every hour
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")
                await asyncio.sleep(3600)
    
    async def _cleanup_expired_sessions(self):
        """Clean up expired sessions."""
        current_time = datetime.now()
        expired_sessions = [
            session_id for session_id, session in self.sessions.items()
            if session.expires_at < current_time
        ]
        
        # Remove from memory
        for session_id in expired_sessions:
            del self.sessions[session_id]
        
        # Use database manager for cleanup
        if expired_sessions:
            deleted_count = await self.db_manager.cleanup_expired_sessions(current_time)
            logger.info(f"Cleaned up {deleted_count} expired sessions from database")
    
    async def _cleanup_old_auth_attempts(self):
        """Clean up old authentication attempts."""
        cutoff_time = datetime.now() - timedelta(days=30)
        
        await self.db_connection.execute(
            'DELETE FROM auth_attempts WHERE timestamp < ?',
            (cutoff_time.isoformat(),)
        )
        await self.db_connection.commit()
        
        # Also clean up in-memory attempts
        self.auth_attempts = [
            attempt for attempt in self.auth_attempts
            if attempt.timestamp > cutoff_time
        ]
    
    @with_error_handling("authentication_manager", "create_user", ErrorSeverity.HIGH)
    async def create_user(self, username: str, email: str, full_name: str,
                         password: str, roles: List[UserRole],
                         metadata: Dict[str, Any] = None) -> str:
        """Create a new user."""
        try:
            # Validate input
            if not self._validate_username(username):
                raise ValueError("Invalid username format")
            
            if not self._validate_email(email):
                raise ValueError("Invalid email format")
            
            # Validate password using InputValidator
            password_validation = await self.input_validator.validate_password(password)
            if not password_validation.valid:
                raise ValueError(f"Password validation failed: {', '.join(password_validation.errors)}")
            
            # Check if user already exists
            if any(user.username == username for user in self.users.values()):
                raise ValueError("Username already exists")
            
            if any(user.email == email for user in self.users.values()):
                raise ValueError("Email already exists")
            
            # Create user
            user_id = str(uuid.uuid4())
            password_hash = self._hash_password(password)
            
            user = User(
                id=user_id,
                username=username,
                email=email,
                full_name=full_name,
                roles=roles,
                permissions=set(),
                created_at=datetime.now(),
                password_hash=password_hash,
                metadata=metadata or {}
            )
            
            # Calculate permissions from roles
            for role in roles:
                user.permissions.update(self.role_permissions.get(role, set()))
            
            # Store in memory
            with self.lock:
                self.users[user_id] = user
            
            # Store in database using database manager
            user_data = {
                'id': user_id,
                'username': username,
                'email': email,
                'full_name': full_name,
                'password_hash': password_hash,
                'roles': [role.value for role in roles],
                'created_at': user.created_at,
                'metadata': metadata or {}
            }
            
            success = await self.db_manager.create_user(user_data)
            if not success:
                raise Exception("Failed to create user in database")
            
            logger.info(f"Created user: {username} ({user_id})")
            return user_id
            
        except Exception as e:
            logger.error(f"Error creating user {username}: {e}")
            raise
    
    @with_error_handling("authentication_manager", "authenticate_user", ErrorSeverity.MEDIUM)
    async def authenticate_user(self, username: str, password: str,
                              ip_address: str, user_agent: str) -> Optional[str]:
        """Authenticate a user with username and password."""
        attempt = AuthenticationAttempt(
            timestamp=datetime.now(),
            username=username,
            ip_address=ip_address,
            user_agent=user_agent,
            method=AuthenticationMethod.LOCAL,
            success=False
        )
        
        try:
            # Find user
            user = None
            for u in self.users.values():
                if u.username == username:
                    user = u
                    break
            
            if not user:
                attempt.failure_reason = "User not found"
                await self._record_auth_attempt(attempt)
                return None
            
            # Check if user is locked
            if user.is_locked:
                attempt.failure_reason = "Account locked"
                await self._record_auth_attempt(attempt)
                return None
            
            # Check if user is active
            if not user.is_active:
                attempt.failure_reason = "Account disabled"
                await self._record_auth_attempt(attempt)
                return None
            
            # Verify password
            if not self._verify_password(password, user.password_hash):
                # Increment failed attempts
                user.failed_login_attempts += 1
                
                # Lock account if too many failed attempts
                if user.failed_login_attempts >= self.max_failed_attempts:
                    user.is_locked = True
                    await self._update_user_in_db(user)
                    attempt.failure_reason = "Account locked due to too many failed attempts"
                else:
                    await self._update_user_in_db(user)
                    attempt.failure_reason = "Invalid password"
                
                await self._record_auth_attempt(attempt)
                return None
            
            # Reset failed attempts on successful login
            user.failed_login_attempts = 0
            user.last_login = datetime.now()
            await self._update_user_in_db(user)
            
            # Create session
            session_id = await self._create_session(user.id, ip_address, user_agent)
            
            attempt.success = True
            await self._record_auth_attempt(attempt)
            
            logger.info(f"User authenticated: {username}")
            return session_id
            
        except Exception as e:
            attempt.failure_reason = f"Authentication error: {str(e)}"
            await self._record_auth_attempt(attempt)
            logger.error(f"Error authenticating user {username}: {e}")
            return None
    
    async def authenticate_jwt(self, token: str) -> Optional[str]:
        """Authenticate using JWT token."""
        try:
            # Decode JWT
            payload = jwt.decode(token, self.jwt_secret, algorithms=[self.jwt_algorithm])
            
            user_id = payload.get('user_id')
            if not user_id:
                return None
            
            # Check if user exists and is active
            user = self.users.get(user_id)
            if not user or not user.is_active or user.is_locked:
                return None
            
            # Update last access time
            user.last_login = datetime.now()
            
            return user_id
            
        except jwt.ExpiredSignatureError:
            logger.debug("JWT token expired")
            return None
        except jwt.InvalidTokenError:
            logger.debug("Invalid JWT token")
            return None
        except Exception as e:
            logger.error(f"Error authenticating JWT: {e}")
            return None
    
    async def authenticate_api_key(self, api_key: str, ip_address: str) -> Optional[Tuple[str, Set[Permission]]]:
        """Authenticate using API key."""
        try:
            # Hash the provided key
            key_hash = self._hash_api_key(api_key)
            
            # Find matching API key
            api_key_obj = None
            for key_obj in self.api_keys.values():
                if key_obj.key_hash == key_hash:
                    api_key_obj = key_obj
                    break
            
            if not api_key_obj:
                return None
            
            # Check if key is active
            if not api_key_obj.is_active:
                return None
            
            # Check if key is expired
            if api_key_obj.expires_at and api_key_obj.expires_at < datetime.now():
                return None
            
            # Check rate limiting
            if not await self._check_rate_limit(api_key_obj.key_id, api_key_obj.rate_limit):
                return None
            
            # Update last used time
            api_key_obj.last_used = datetime.now()
            await self._update_api_key_in_db(api_key_obj)
            
            return api_key_obj.user_id, api_key_obj.permissions
            
        except Exception as e:
            logger.error(f"Error authenticating API key: {e}")
            return None
    
    async def _create_session(self, user_id: str, ip_address: str, user_agent: str) -> str:
        """Create a new user session."""
        session_id = secrets.token_urlsafe(32)
        
        session = Session(
            session_id=session_id,
            user_id=user_id,
            created_at=datetime.now(),
            last_accessed=datetime.now(),
            expires_at=datetime.now() + timedelta(seconds=self.session_timeout),
            ip_address=ip_address,
            user_agent=user_agent
        )
        
        # Store in memory
        with self.lock:
            self.sessions[session_id] = session
        
        # Store in database using database manager
        session_data = {
            'session_id': session_id,
            'user_id': user_id,
            'created_at': session.created_at,
            'last_accessed': session.last_accessed,
            'expires_at': session.expires_at,
            'ip_address': ip_address,
            'user_agent': user_agent
        }
        
        success = await self.db_manager.create_session(session_data)
        if not success:
            logger.warning(f"Failed to store session {session_id} in database")
        
        return session_id
    
    async def validate_session(self, session_id: str) -> Optional[str]:
        """Validate a session and return user ID."""
        session = self.sessions.get(session_id)
        
        if not session:
            return None
        
        # Check if session is active
        if not session.is_active:
            return None
        
        # Check if session is expired
        if session.expires_at < datetime.now():
            await self._invalidate_session(session_id)
            return None
        
        # Update last accessed time
        session.last_accessed = datetime.now()
        
        return session.user_id
    
    async def _invalidate_session(self, session_id: str):
        """Invalidate a session."""
        if session_id in self.sessions:
            del self.sessions[session_id]
        
        await self.db_connection.execute(
            'DELETE FROM sessions WHERE session_id = ?',
            (session_id,)
        )
        await self.db_connection.commit()
    
    async def create_jwt_token(self, user_id: str) -> str:
        """Create a JWT token for a user."""
        user = self.users.get(user_id)
        if not user:
            raise ValueError("User not found")
        
        payload = {
            'user_id': user_id,
            'username': user.username,
            'roles': [role.value for role in user.roles],
            'iat': datetime.utcnow(),
            'exp': datetime.utcnow() + timedelta(seconds=self.jwt_expiry)
        }
        
        token = jwt.encode(payload, self.jwt_secret, algorithm=self.jwt_algorithm)
        return token
    
    async def create_api_key(self, user_id: str, name: str, permissions: Set[Permission],
                           expires_at: Optional[datetime] = None,
                           rate_limit: Optional[int] = None) -> str:
        """Create a new API key for a user."""
        try:
            # Validate user exists
            if user_id not in self.users:
                raise ValueError("User not found")
            
            # Generate API key
            api_key = secrets.token_urlsafe(32)
            key_hash = self._hash_api_key(api_key)
            key_id = str(uuid.uuid4())
            
            api_key_obj = APIKey(
                key_id=key_id,
                key_hash=key_hash,
                user_id=user_id,
                name=name,
                permissions=permissions,
                created_at=datetime.now(),
                expires_at=expires_at,
                rate_limit=rate_limit or self.default_rate_limit
            )
            
            # Store in memory
            with self.lock:
                self.api_keys[key_id] = api_key_obj
            
            # Store in database
            await self.db_connection.execute('''
                INSERT INTO api_keys (key_id, key_hash, user_id, name, permissions, created_at, expires_at, rate_limit)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                key_id, key_hash, user_id, name,
                json.dumps([perm.value for perm in permissions]),
                api_key_obj.created_at.isoformat(),
                expires_at.isoformat() if expires_at else None,
                rate_limit
            ))
            await self.db_connection.commit()
            
            logger.info(f"Created API key: {name} for user {user_id}")
            return api_key
            
        except Exception as e:
            logger.error(f"Error creating API key: {e}")
            raise
    
    async def revoke_api_key(self, key_id: str) -> bool:
        """Revoke an API key."""
        try:
            if key_id not in self.api_keys:
                return False
            
            # Remove from memory
            with self.lock:
                del self.api_keys[key_id]
            
            # Remove from database
            await self.db_connection.execute(
                'DELETE FROM api_keys WHERE key_id = ?',
                (key_id,)
            )
            await self.db_connection.commit()
            
            logger.info(f"Revoked API key: {key_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error revoking API key {key_id}: {e}")
            return False
    
    async def check_permission(self, user_id: str, permission: Permission) -> bool:
        """Check if a user has a specific permission."""
        user = self.users.get(user_id)
        if not user:
            return False
        
        return permission in user.permissions
    
    async def check_permissions(self, user_id: str, permissions: Set[Permission]) -> bool:
        """Check if a user has all specified permissions."""
        user = self.users.get(user_id)
        if not user:
            return False
        
        return permissions.issubset(user.permissions)
    
    async def _check_rate_limit(self, identifier: str, limit: Optional[int]) -> bool:
        """Check rate limiting for an identifier."""
        if limit is None:
            limit = self.default_rate_limit
        
        current_time = time.time()
        hour_ago = current_time - 3600  # 1 hour
        
        # Clean old entries
        if identifier in self.rate_limits:
            self.rate_limits[identifier] = [
                timestamp for timestamp in self.rate_limits[identifier]
                if timestamp > hour_ago
            ]
        else:
            self.rate_limits[identifier] = []
        
        # Check if limit exceeded
        if len(self.rate_limits[identifier]) >= limit:
            return False
        
        # Add current request
        self.rate_limits[identifier].append(current_time)
        return True
    
    def _validate_username(self, username: str) -> bool:
        """Validate username format using InputValidator."""
        try:
            return self.input_validator.validate_username(username)
        except (AttributeError, TypeError):
            # Fallback validation if InputValidator not properly integrated
            if not username or len(username) < 3 or len(username) > 50:
                return False
            
            # Allow alphanumeric, underscore, hyphen, and dot
            return re.match(r'^[a-zA-Z0-9._-]+$', username) is not None
    
    def _validate_email(self, email: str) -> bool:
        """Validate email format using InputValidator."""
        try:
            return self.input_validator.validate_email(email)
        except (AttributeError, TypeError):
            # Fallback validation if InputValidator not properly integrated
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            return re.match(email_pattern, email) is not None
    
    def _validate_password(self, password: str) -> bool:
        """Validate password complexity using InputValidator."""
        try:
            return self.input_validator.validate_password(password, {
                'min_length': self.password_min_length,
                'require_complexity': self.require_password_complexity
            })
        except (AttributeError, TypeError):
            # Fallback validation if InputValidator not properly integrated
            if len(password) < self.password_min_length:
                return False
            
            if not self.require_password_complexity:
                return True
            
            # Check for at least one uppercase, lowercase, digit, and special character
            has_upper = any(c.isupper() for c in password)
            has_lower = any(c.islower() for c in password)
            has_digit = any(c.isdigit() for c in password)
            has_special = any(c in '!@#$%^&*()_+-=[]{}|;:,.<>?' for c in password)
            
            return has_upper and has_lower and has_digit and has_special
    
    def _hash_password(self, password: str) -> str:
        """Hash a password using bcrypt."""
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
        return hashed.decode('utf-8')
    
    def _verify_password(self, password: str, hashed: str) -> bool:
        """Verify a password against its hash."""
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    
    def _hash_api_key(self, api_key: str) -> str:
        """Hash an API key."""
        return hashlib.sha256(api_key.encode()).hexdigest()
    
    async def _update_user_in_db(self, user: User):
        """Update user in database."""
        await self.db_connection.execute('''
            UPDATE users SET last_login = ?, is_active = ?, is_locked = ?, 
                           failed_login_attempts = ?, metadata = ?
            WHERE id = ?
        ''', (
            user.last_login.isoformat() if user.last_login else None,
            user.is_active, user.is_locked, user.failed_login_attempts,
            json.dumps(user.metadata), user.id
        ))
        await self.db_connection.commit()
    
    async def _update_api_key_in_db(self, api_key: APIKey):
        """Update API key in database."""
        await self.db_connection.execute('''
            UPDATE api_keys SET last_used = ?, is_active = ?, metadata = ?
            WHERE key_id = ?
        ''', (
            api_key.last_used.isoformat() if api_key.last_used else None,
            api_key.is_active, json.dumps(api_key.metadata), api_key.key_id
        ))
        await self.db_connection.commit()
    
    async def _record_auth_attempt(self, attempt: AuthenticationAttempt):
        """Record an authentication attempt."""
        # Store in memory (limited)
        self.auth_attempts.append(attempt)
        if len(self.auth_attempts) > 1000:  # Keep only last 1000 attempts
            self.auth_attempts = self.auth_attempts[-1000:]
        
        # Store in database
        await self.db_connection.execute('''
            INSERT INTO auth_attempts (timestamp, username, ip_address, user_agent, method, success, failure_reason, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            attempt.timestamp.isoformat(), attempt.username, attempt.ip_address,
            attempt.user_agent, attempt.method.value, attempt.success,
            attempt.failure_reason, json.dumps(attempt.metadata)
        ))
        await self.db_connection.commit()
    
    async def get_user_info(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user information."""
        user = self.users.get(user_id)
        if not user:
            return None
        
        return {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'full_name': user.full_name,
            'roles': [role.value for role in user.roles],
            'permissions': [perm.value for perm in user.permissions],
            'created_at': user.created_at.isoformat(),
            'last_login': user.last_login.isoformat() if user.last_login else None,
            'is_active': user.is_active,
            'is_locked': user.is_locked,
            'metadata': user.metadata
        }
    
    async def list_users(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """List all users."""
        users = list(self.users.values())[offset:offset + limit]
        return [await self.get_user_info(user.id) for user in users]
    
    async def get_auth_statistics(self) -> Dict[str, Any]:
        """Get authentication statistics."""
        # Get statistics from database manager
        db_stats = await self.db_manager.get_auth_statistics()
        
        # Combine with in-memory statistics
        total_users = len(self.users)
        active_users = len([u for u in self.users.values() if u.is_active])
        locked_users = len([u for u in self.users.values() if u.is_locked])
        active_sessions = len([s for s in self.sessions.values() if s.is_active])
        total_api_keys = len(self.api_keys)
        active_api_keys = len([k for k in self.api_keys.values() if k.is_active])
        
        # Recent authentication attempts
        recent_attempts = len([
            a for a in self.auth_attempts
            if a.timestamp > datetime.now() - timedelta(hours=24)
        ])
        
        successful_attempts = len([
            a for a in self.auth_attempts
            if a.timestamp > datetime.now() - timedelta(hours=24) and a.success
        ])
        
        # Merge database and in-memory statistics
        combined_stats = {
            'total_users': max(total_users, db_stats.get('total_users', 0)),
            'active_users': active_users,
            'locked_users': locked_users,
            'active_sessions': max(active_sessions, db_stats.get('active_sessions', 0)),
            'total_api_keys': total_api_keys,
            'active_api_keys': active_api_keys,
            'recent_auth_attempts_24h': recent_attempts,
            'successful_auth_attempts_24h': successful_attempts,
            'auth_success_rate_24h': (successful_attempts / recent_attempts * 100) if recent_attempts > 0 else 0,
            'database_stats': db_stats
        }
        
        return combined_stats
    
    async def _authentication_fallback(self, username: str, password: str, 
                                     ip_address: str, user_agent: str) -> Optional[str]:
        """Fallback authentication when primary method fails."""
        logger.warning("Using authentication fallback - limited functionality")
        
        # Basic in-memory authentication without database
        user = self.users.get(username)
        if user and user.is_active and not user.is_locked:
            if self._verify_password(password, user.password_hash):
                # Create a temporary session without database storage
                session_id = secrets.token_urlsafe(32)
                session = Session(
                    session_id=session_id,
                    user_id=user.id,
                    created_at=datetime.now(),
                    last_accessed=datetime.now(),
                    expires_at=datetime.now() + timedelta(hours=1),  # Shorter expiry for fallback
                    ip_address=ip_address,
                    user_agent=user_agent,
                    is_active=True
                )
                
                # Store only in memory
                with self.lock:
                    self.sessions[session_id] = session
                
                logger.info(f"Fallback authentication successful for user: {username}")
                return session_id
        
        return None
    
    async def _session_validation_fallback(self, session_id: str) -> Optional[str]:
        """Fallback session validation when primary method fails."""
        logger.warning("Using session validation fallback")
        
        # Only check in-memory sessions
        session = self.sessions.get(session_id)
        if session and session.is_active and session.expires_at > datetime.now():
            return session.user_id
        
        return None

# Global authentication manager instance
_auth_manager_instance = None

def get_auth_manager(config: Dict[str, Any] = None) -> AdvancedAuthenticationManager:
    """Get the global authentication manager instance."""
    global _auth_manager_instance
    
    if _auth_manager_instance is None:
        if config is None:
            config = {
                'jwt_secret': secrets.token_urlsafe(32),
                'jwt_expiry': 3600,
                'session_timeout': 86400,
                'max_failed_attempts': 5,
                'lockout_duration': 900,
                'password_min_length': 8,
                'require_password_complexity': True,
                'database_path': '/var/lib/aura/auth.db',
                'default_rate_limit': 1000
            }
        _auth_manager_instance = AdvancedAuthenticationManager(config)
    
    return _auth_manager_instance

if __name__ == "__main__":
    # Example usage
    async def main():
        config = {
            'database_path': './auth_test.db',
            'jwt_secret': 'test_secret_key_32_characters_long',
            'password_min_length': 6,
            'require_password_complexity': False
        }
        
        auth_manager = AdvancedAuthenticationManager(config)
        await auth_manager.start()
        
        # Create a test user
        user_id = await auth_manager.create_user(
            username="testuser",
            email="test@example.com",
            full_name="Test User",
            password="testpass123",
            roles=[UserRole.OPERATOR]
        )
        
        # Authenticate user
        session_id = await auth_manager.authenticate_user(
            username="testuser",
            password="testpass123",
            ip_address="127.0.0.1",
            user_agent="Test Client"
        )
        
        print(f"User authenticated with session: {session_id}")
        
        # Create JWT token
        jwt_token = await auth_manager.create_jwt_token(user_id)
        print(f"JWT token created: {jwt_token[:50]}...")
        
        # Create API key
        api_key = await auth_manager.create_api_key(
            user_id=user_id,
            name="Test API Key",
            permissions={Permission.API_READ, Permission.DEPENDENCY_READ}
        )
        print(f"API key created: {api_key[:20]}...")
        
        # Get statistics
        stats = await auth_manager.get_auth_statistics()
        print(f"Auth statistics: {stats}")
        
        await auth_manager.stop()
    
    asyncio.run(main())