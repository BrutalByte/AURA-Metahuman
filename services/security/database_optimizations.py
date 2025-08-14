#!/usr/bin/env python3
"""
Database Optimization Utilities for Authentication
Provides batched operations and query optimization
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import aiosqlite

logger = logging.getLogger(__name__)

class BatchDatabaseOperations:
    """Optimized database operations for authentication."""
    
    def __init__(self, db_connection: aiosqlite.Connection):
        self.db_connection = db_connection
        self._batch_queue: List[Dict[str, Any]] = []
        self._batch_lock = asyncio.Lock()
        self._batch_size = 100
        self._batch_timeout = 5.0  # seconds
    
    async def batch_update_users(self, user_updates: List[Dict[str, Any]]):
        """Batch update multiple users."""
        if not user_updates:
            return
        
        try:
            # Prepare batch update
            update_data = [
                (
                    update['last_login'].isoformat() if update.get('last_login') else None,
                    update.get('is_locked', False),
                    update.get('failed_login_attempts', 0),
                    update['user_id']
                )
                for update in user_updates
            ]
            
            await self.db_connection.executemany('''
                UPDATE users SET 
                    last_login = ?, 
                    is_locked = ?, 
                    failed_login_attempts = ?
                WHERE id = ?
            ''', update_data)
            
            await self.db_connection.commit()
            logger.debug(f"Batch updated {len(user_updates)} users")
            
        except Exception as e:
            logger.error(f"Batch user update failed: {e}")
            await self.db_connection.rollback()
            raise
    
    async def batch_record_auth_attempts(self, attempts: List[Dict[str, Any]]):
        """Batch record authentication attempts."""
        if not attempts:
            return
        
        try:
            attempt_data = [
                (
                    attempt['timestamp'].isoformat(),
                    attempt['username'],
                    attempt['ip_address'],
                    attempt['user_agent'],
                    attempt['method'],
                    attempt['success'],
                    attempt.get('failure_reason'),
                    attempt.get('metadata', '{}')
                )
                for attempt in attempts
            ]
            
            await self.db_connection.executemany('''
                INSERT INTO auth_attempts 
                (timestamp, username, ip_address, user_agent, method, success, failure_reason, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', attempt_data)
            
            await self.db_connection.commit()
            logger.debug(f"Batch recorded {len(attempts)} auth attempts")
            
        except Exception as e:
            logger.error(f"Batch auth attempt recording failed: {e}")
            await self.db_connection.rollback()
            raise
    
    async def get_user_by_username_optimized(self, username: str) -> Optional[Dict[str, Any]]:
        """Optimized user lookup with prepared statement."""
        try:
            async with self.db_connection.execute(
                'SELECT * FROM users WHERE username = ? AND is_active = 1',
                (username,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    return {
                        'id': row[0],
                        'username': row[1],
                        'email': row[2],
                        'full_name': row[3],
                        'password_hash': row[4],
                        'roles': row[5],
                        'created_at': row[6],
                        'last_login': row[7],
                        'is_active': row[8],
                        'is_locked': row[9],
                        'failed_login_attempts': row[10],
                        'metadata': row[11]
                    }
                return None
        except Exception as e:
            logger.error(f"Optimized user lookup failed: {e}")
            return None
    
    async def cleanup_old_sessions_batch(self, cutoff_time: datetime, batch_size: int = 1000):
        """Batch cleanup of old sessions."""
        try:
            deleted_count = 0
            while True:
                # Delete in batches to avoid locking the table too long
                cursor = await self.db_connection.execute('''
                    DELETE FROM sessions 
                    WHERE expires_at < ? 
                    LIMIT ?
                ''', (cutoff_time.isoformat(), batch_size))
                
                batch_deleted = cursor.rowcount
                if batch_deleted == 0:
                    break
                
                deleted_count += batch_deleted
                await self.db_connection.commit()
                
                # Small delay to prevent overwhelming the database
                await asyncio.sleep(0.1)
            
            if deleted_count > 0:
                logger.info(f"Batch cleaned up {deleted_count} expired sessions")
                
        except Exception as e:
            logger.error(f"Batch session cleanup failed: {e}")
            await self.db_connection.rollback()
            raise