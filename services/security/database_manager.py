#!/usr/bin/env python3
"""
Database Manager for Authentication System
Optimized for async operations and connection pooling
"""

import asyncio
import logging
import aiosqlite
from typing import Dict, List, Any, Optional, Tuple
from contextlib import asynccontextmanager
from pathlib import Path
import json
from datetime import datetime

logger = logging.getLogger(__name__)

class AuthDatabaseManager:
    """Optimized database manager for authentication operations."""
    
    def __init__(self, db_path: str, max_connections: int = 10):
        self.db_path = db_path
        self.max_connections = max_connections
        self._connection_pool: List[aiosqlite.Connection] = []
        self._pool_lock = asyncio.Lock()
        self._initialized = False
    
    async def initialize(self):
        """Initialize database and connection pool."""
        if self._initialized:
            return
        
        # Ensure directory exists
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Create initial connection to set up schema
        async with aiosqlite.connect(self.db_path) as conn:
            await self._create_schema(conn)
        
        # Initialize connection pool
        for _ in range(self.max_connections):
            conn = await aiosqlite.connect(self.db_path)
            conn.row_factory = aiosqlite.Row  # Enable dict-like access
            self._connection_pool.append(conn)
        
        self._initialized = True
        logger.info(f"Database manager initialized with {self.max_connections} connections")
    
    async def close(self):
        """Close all connections in the pool."""
        async with self._pool_lock:
            for conn in self._connection_pool:
                await conn.close()
            self._connection_pool.clear()
        self._initialized = False
    
    @asynccontextmanager
    async def get_connection(self):
        """Get a connection from the pool."""
        if not self._initialized:
            await self.initialize()
        
        async with self._pool_lock:
            if not self._connection_pool:
                # Create new connection if pool is empty
                conn = await aiosqlite.connect(self.db_path)
                conn.row_factory = aiosqlite.Row
            else:
                conn = self._connection_pool.pop()
        
        try:
            yield conn
        finally:
            async with self._pool_lock:
                if len(self._connection_pool) < self.max_connections:
                    self._connection_pool.append(conn)
                else:
                    await conn.close()
    
    async def _create_schema(self, conn: aiosqlite.Connection):
        """Create database schema."""
        schema_queries = [
            '''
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
                metadata TEXT DEFAULT '{}',
                UNIQUE(username),
                UNIQUE(email)
            )
            ''',
            '''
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
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            ''',
            '''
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
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            ''',
            '''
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
            ''',
            # Indexes for performance
            'CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)',
            'CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)',
            'CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id)',
            'CREATE INDEX IF NOT EXISTS idx_sessions_expires_at ON sessions(expires_at)',
            'CREATE INDEX IF NOT EXISTS idx_api_keys_user_id ON api_keys(user_id)',
            'CREATE INDEX IF NOT EXISTS idx_api_keys_hash ON api_keys(key_hash)',
            'CREATE INDEX IF NOT EXISTS idx_auth_attempts_timestamp ON auth_attempts(timestamp)',
            'CREATE INDEX IF NOT EXISTS idx_auth_attempts_username ON auth_attempts(username)'
        ]
        
        for query in schema_queries:
            await conn.execute(query)
        
        await conn.commit()
    
    async def create_user(self, user_data: Dict[str, Any]) -> bool:
        """Create a new user."""
        try:
            async with self.get_connection() as conn:
                await conn.execute('''
                    INSERT INTO users (id, username, email, full_name, password_hash, roles, created_at, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    user_data['id'], user_data['username'], user_data['email'],
                    user_data['full_name'], user_data['password_hash'],
                    json.dumps(user_data['roles']), user_data['created_at'].isoformat(),
                    json.dumps(user_data.get('metadata', {}))
                ))
                await conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error creating user: {e}")
            return False
    
    async def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Get user by username."""
        try:
            async with self.get_connection() as conn:
                async with conn.execute('SELECT * FROM users WHERE username = ?', (username,)) as cursor:
                    row = await cursor.fetchone()
                    if row:
                        return dict(row)
                    return None
        except Exception as e:
            logger.error(f"Error getting user by username: {e}")
            return None
    
    async def update_user_login_info(self, user_id: str, last_login: datetime, 
                                   failed_attempts: int = 0, is_locked: bool = False) -> bool:
        """Update user login information."""
        try:
            async with self.get_connection() as conn:
                await conn.execute('''
                    UPDATE users 
                    SET last_login = ?, failed_login_attempts = ?, is_locked = ?
                    WHERE id = ?
                ''', (last_login.isoformat(), failed_attempts, is_locked, user_id))
                await conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error updating user login info: {e}")
            return False
    
    async def create_session(self, session_data: Dict[str, Any]) -> bool:
        """Create a new session."""
        try:
            async with self.get_connection() as conn:
                await conn.execute('''
                    INSERT INTO sessions (session_id, user_id, created_at, last_accessed, expires_at, ip_address, user_agent)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    session_data['session_id'], session_data['user_id'],
                    session_data['created_at'].isoformat(),
                    session_data['last_accessed'].isoformat(),
                    session_data['expires_at'].isoformat(),
                    session_data['ip_address'], session_data['user_agent']
                ))
                await conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error creating session: {e}")
            return False
    
    async def cleanup_expired_sessions(self, current_time: datetime) -> int:
        """Clean up expired sessions and return count of deleted sessions."""
        try:
            async with self.get_connection() as conn:
                cursor = await conn.execute(
                    'DELETE FROM sessions WHERE expires_at < ?',
                    (current_time.isoformat(),)
                )
                await conn.commit()
                return cursor.rowcount
        except Exception as e:
            logger.error(f"Error cleaning up expired sessions: {e}")
            return 0
    
    async def record_auth_attempt(self, attempt_data: Dict[str, Any]) -> bool:
        """Record authentication attempt."""
        try:
            async with self.get_connection() as conn:
                await conn.execute('''
                    INSERT INTO auth_attempts (timestamp, username, ip_address, user_agent, method, success, failure_reason, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    attempt_data['timestamp'].isoformat(),
                    attempt_data['username'], attempt_data['ip_address'],
                    attempt_data['user_agent'], attempt_data['method'],
                    attempt_data['success'], attempt_data.get('failure_reason'),
                    json.dumps(attempt_data.get('metadata', {}))
                ))
                await conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error recording auth attempt: {e}")
            return False
    
    async def get_auth_statistics(self) -> Dict[str, Any]:
        """Get authentication statistics."""
        try:
            async with self.get_connection() as conn:
                # Get user count
                async with conn.execute('SELECT COUNT(*) FROM users') as cursor:
                    user_count = (await cursor.fetchone())[0]
                
                # Get active session count
                async with conn.execute('SELECT COUNT(*) FROM sessions WHERE is_active = 1') as cursor:
                    session_count = (await cursor.fetchone())[0]
                
                # Get recent failed attempts
                async with conn.execute('''
                    SELECT COUNT(*) FROM auth_attempts 
                    WHERE success = 0 AND timestamp > datetime('now', '-1 hour')
                ''') as cursor:
                    recent_failures = (await cursor.fetchone())[0]
                
                return {
                    'total_users': user_count,
                    'active_sessions': session_count,
                    'recent_failed_attempts': recent_failures
                }
        except Exception as e:
            logger.error(f"Error getting auth statistics: {e}")
            return {'error': str(e)}