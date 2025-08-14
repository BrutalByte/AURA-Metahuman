"""
MetricsStorage - Persistent storage for metrics data.

This module provides storage capabilities for metrics with retention policies,
partitioning, and efficient querying for the health monitoring system.
"""

import asyncio
import logging
import gzip
import shutil
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum
import json
import os
from pathlib import Path
import sqlite3
from contextlib import asynccontextmanager
import threading
from concurrent.futures import ThreadPoolExecutor

from .metrics_models import MetricEntry, MetricSummary, TrendAnalysis, MetricType


class StorageTier(Enum):
    """Storage tiers for different data retention periods."""
    HOT = "hot"      # Recent data (last 24 hours) - in memory
    WARM = "warm"    # Recent data (last 30 days) - fast storage
    COLD = "cold"    # Historical data (>30 days) - compressed storage


@dataclass
class StorageConfig:
    """Configuration for metrics storage."""
    hot_retention_hours: int = 24
    warm_retention_days: int = 30
    cold_retention_days: int = 365
    storage_path: str = "./data/metrics"
    compression_enabled: bool = True
    partition_strategy: str = "daily"  # "daily", "hourly", "monthly"
    max_memory_mb: int = 500
    flush_interval_seconds: int = 60
    cleanup_interval_hours: int = 1
    max_retries: int = 3
    retry_delay_seconds: int = 5
    enable_indexing: bool = True
    batch_size: int = 1000
    connection_pool_size: int = 5
    
    def __post_init__(self):
        """Validate storage configuration."""
        if self.hot_retention_hours <= 0:
            raise ValueError("Hot retention hours must be positive")
        if self.warm_retention_days <= 0:
            raise ValueError("Warm retention days must be positive")
        if self.cold_retention_days <= 0:
            raise ValueError("Cold retention days must be positive")
        if self.max_memory_mb <= 0:
            raise ValueError("Max memory MB must be positive")
        if self.flush_interval_seconds <= 0:
            raise ValueError("Flush interval seconds must be positive")
        if self.cleanup_interval_hours <= 0:
            raise ValueError("Cleanup interval hours must be positive")
        if self.max_retries < 0:
            raise ValueError("Max retries must be non-negative")
        if self.retry_delay_seconds <= 0:
            raise ValueError("Retry delay seconds must be positive")
        if self.batch_size <= 0:
            raise ValueError("Batch size must be positive")
        if self.connection_pool_size <= 0:
            raise ValueError("Connection pool size must be positive")


@dataclass
class StorageStats:
    """Statistics for storage operations."""
    total_entries_stored: int = 0
    total_entries_retrieved: int = 0
    hot_tier_size: int = 0
    warm_tier_size: int = 0
    cold_tier_size: int = 0
    memory_usage_mb: float = 0.0
    last_cleanup_time: Optional[datetime] = None
    storage_errors: int = 0
    retry_attempts: int = 0
    successful_flushes: int = 0
    failed_flushes: int = 0
    compression_ratio: float = 0.0
    index_size_mb: float = 0.0


class MetricsStorage:
    """
    Persistent storage for metrics with tiered retention and efficient querying.
    
    Provides hot, warm, and cold storage tiers with automatic data lifecycle
    management and configurable retention policies.
    """
    
    def __init__(self, config: Optional[StorageConfig] = None):
        """
        Initialize metrics storage.
        
        Args:
            config: Storage configuration settings
        """
        self.config = config or StorageConfig()
        self.logger = logging.getLogger(__name__)
        self.stats = StorageStats()
        
        # Storage tiers
        self._hot_storage: Dict[str, List[MetricEntry]] = {}  # In-memory
        self._warm_storage_path = Path(self.config.storage_path) / "warm"
        self._cold_storage_path = Path(self.config.storage_path) / "cold"
        self._index_path = Path(self.config.storage_path) / "index"
        
        # Background tasks
        self._cleanup_task: Optional[asyncio.Task] = None
        self._flush_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()
        
        # Thread pool for I/O operations
        self._executor = ThreadPoolExecutor(max_workers=self.config.connection_pool_size)
        
        # Storage locks for thread safety
        self._hot_storage_lock = threading.RLock()
        self._warm_storage_lock = threading.RLock()
        self._cold_storage_lock = threading.RLock()
        
        # Index for efficient querying
        self._service_index: Dict[str, Set[str]] = {}  # service_name -> set of partitions
        self._time_index: Dict[str, Tuple[datetime, datetime]] = {}  # partition -> (start, end)
        
        # Create storage directories
        self._warm_storage_path.mkdir(parents=True, exist_ok=True)
        self._cold_storage_path.mkdir(parents=True, exist_ok=True)
        self._index_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize SQLite index database
        self._init_index_database()
        
        self.logger.info(f"MetricsStorage initialized with path: {self.config.storage_path}")
    
    def _init_index_database(self) -> None:
        """Initialize SQLite database for indexing."""
        if not self.config.enable_indexing:
            return
            
        try:
            db_path = self._index_path / "metrics_index.db"
            conn = sqlite3.connect(str(db_path))
            
            # Create index tables
            conn.execute("""
                CREATE TABLE IF NOT EXISTS partition_index (
                    partition_name TEXT PRIMARY KEY,
                    storage_tier TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    service_names TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    entry_count INTEGER DEFAULT 0,
                    compressed BOOLEAN DEFAULT FALSE,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS service_index (
                    service_name TEXT NOT NULL,
                    partition_name TEXT NOT NULL,
                    metric_names TEXT NOT NULL,
                    entry_count INTEGER DEFAULT 0,
                    PRIMARY KEY (service_name, partition_name)
                )
            """)
            
            # Create indexes for efficient querying
            conn.execute("CREATE INDEX IF NOT EXISTS idx_partition_time ON partition_index(start_time, end_time)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_service_name ON service_index(service_name)")
            
            conn.commit()
            conn.close()
            
            self.logger.info("Index database initialized successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize index database: {e}")
            # Continue without indexing if database fails
            self.config.enable_indexing = False

    async def start(self) -> None:
        """Start background storage tasks."""
        if self._cleanup_task is None or self._cleanup_task.done():
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        
        if self._flush_task is None or self._flush_task.done():
            self._flush_task = asyncio.create_task(self._flush_loop())
        
        # Load existing indexes
        await self._load_indexes()
        
        self.logger.info("MetricsStorage background tasks started")
    
    async def stop(self) -> None:
        """Stop storage and flush remaining data."""
        self.logger.info("Stopping MetricsStorage...")
        
        # Signal shutdown
        self._shutdown_event.set()
        
        # Wait for background tasks
        tasks = [self._cleanup_task, self._flush_task]
        for task in tasks:
            if task and not task.done():
                try:
                    await asyncio.wait_for(task, timeout=10.0)
                except asyncio.TimeoutError:
                    self.logger.warning(f"Task {task} did not complete within timeout")
                    task.cancel()
        
        # Final flush
        await self._flush_hot_to_warm()
        
        # Shutdown thread pool
        self._executor.shutdown(wait=True)
        
        self.logger.info("MetricsStorage stopped")
    
    async def store_entry(self, entry: MetricEntry) -> None:
        """
        Store a metric entry in the appropriate tier with retry logic.
        
        Args:
            entry: The metric entry to store
        """
        for attempt in range(self.config.max_retries + 1):
            try:
                # Store in hot tier (in-memory) with thread safety
                with self._hot_storage_lock:
                    service_key = f"{entry.service_name}:{entry.metric_name}"
                    
                    if service_key not in self._hot_storage:
                        self._hot_storage[service_key] = []
                    
                    self._hot_storage[service_key].append(entry)
                    self.stats.total_entries_stored += 1
                    self.stats.hot_tier_size += 1
                
                # Update memory usage estimate
                self._update_memory_usage()
                
                self.logger.debug(f"Stored entry for {service_key}")
                return
                
            except Exception as e:
                self.stats.storage_errors += 1
                
                if attempt < self.config.max_retries:
                    self.stats.retry_attempts += 1
                    self.logger.warning(f"Storage attempt {attempt + 1} failed, retrying: {e}")
                    await asyncio.sleep(self.config.retry_delay_seconds * (2 ** attempt))
                else:
                    self.logger.error(f"Failed to store entry after {self.config.max_retries + 1} attempts: {e}")
                    raise
    
    async def store_entries(self, entries: List[MetricEntry]) -> int:
        """
        Store multiple metric entries.
        
        Args:
            entries: List of metric entries to store
            
        Returns:
            Number of entries successfully stored
        """
        stored_count = 0
        
        for entry in entries:
            try:
                await self.store_entry(entry)
                stored_count += 1
            except Exception as e:
                self.logger.error(f"Failed to store entry: {e}")
        
        return stored_count
    
    async def retrieve_entries(self,
                             service_name: Optional[str] = None,
                             metric_name: Optional[str] = None,
                             start_time: Optional[datetime] = None,
                             end_time: Optional[datetime] = None,
                             limit: Optional[int] = None) -> List[MetricEntry]:
        """
        Retrieve metric entries based on filters.
        
        Args:
            service_name: Filter by service name
            metric_name: Filter by metric name
            start_time: Filter by start time
            end_time: Filter by end time
            limit: Maximum number of entries to return
            
        Returns:
            List of matching metric entries
        """
        try:
            entries = []
            
            # Search hot storage
            entries.extend(await self._search_hot_storage(
                service_name, metric_name, start_time, end_time
            ))
            
            # Search warm storage if needed
            if self._should_search_warm_storage(start_time):
                entries.extend(await self._search_warm_storage(
                    service_name, metric_name, start_time, end_time
                ))
            
            # Search cold storage if needed
            if self._should_search_cold_storage(start_time):
                entries.extend(await self._search_cold_storage(
                    service_name, metric_name, start_time, end_time
                ))
            
            # Sort by timestamp
            entries.sort(key=lambda x: x.timestamp)
            
            # Apply limit
            if limit and len(entries) > limit:
                entries = entries[:limit]
            
            self.stats.total_entries_retrieved += len(entries)
            return entries
            
        except Exception as e:
            self.logger.error(f"Error retrieving entries: {e}")
            raise
    
    async def get_storage_stats(self) -> StorageStats:
        """Get current storage statistics."""
        self._update_memory_usage()
        return StorageStats(
            total_entries_stored=self.stats.total_entries_stored,
            total_entries_retrieved=self.stats.total_entries_retrieved,
            hot_tier_size=self.stats.hot_tier_size,
            warm_tier_size=self.stats.warm_tier_size,
            cold_tier_size=self.stats.cold_tier_size,
            memory_usage_mb=self.stats.memory_usage_mb,
            last_cleanup_time=self.stats.last_cleanup_time,
            storage_errors=self.stats.storage_errors
        )
    
    def _update_memory_usage(self) -> None:
        """Update memory usage estimate."""
        total_entries = sum(len(entries) for entries in self._hot_storage.values())
        # Rough estimate: 1KB per entry
        self.stats.memory_usage_mb = (total_entries * 1024) / (1024 * 1024)
    
    async def _search_hot_storage(self,
                                service_name: Optional[str],
                                metric_name: Optional[str],
                                start_time: Optional[datetime],
                                end_time: Optional[datetime]) -> List[MetricEntry]:
        """Search hot storage for matching entries."""
        matching_entries = []
        
        for service_key, entries in self._hot_storage.items():
            # Filter by service/metric name
            if service_name or metric_name:
                key_service, key_metric = service_key.split(':', 1)
                if service_name and key_service != service_name:
                    continue
                if metric_name and key_metric != metric_name:
                    continue
            
            # Filter by time range
            for entry in entries:
                if start_time and entry.timestamp < start_time:
                    continue
                if end_time and entry.timestamp > end_time:
                    continue
                
                matching_entries.append(entry)
        
        return matching_entries
    
    async def _search_warm_storage(self,
                                 service_name: Optional[str],
                                 metric_name: Optional[str],
                                 start_time: Optional[datetime],
                                 end_time: Optional[datetime]) -> List[MetricEntry]:
        """Search warm storage for matching entries."""
        try:
            matching_entries = []
            
            # Get relevant partitions from index
            partitions = await self._get_relevant_partitions(
                StorageTier.WARM, service_name, start_time, end_time
            )
            
            for partition in partitions:
                partition_path = self._warm_storage_path / partition
                if not partition_path.exists():
                    continue
                
                # Search files in partition
                for file_path in partition_path.glob("*.json"):
                    if service_name:
                        # Check if file matches service filter (handle underscore replacement)
                        file_service = file_path.stem.split('_')[0]
                        if file_service != service_name:
                            continue
                    
                    entries = await self._load_entries_from_file(file_path)
                    
                    # Filter entries
                    for entry in entries:
                        if self._matches_filters(entry, service_name, metric_name, start_time, end_time):
                            matching_entries.append(entry)
            
            return matching_entries
            
        except Exception as e:
            self.logger.error(f"Error searching warm storage: {e}")
            return []
    
    async def _search_cold_storage(self,
                                 service_name: Optional[str],
                                 metric_name: Optional[str],
                                 start_time: Optional[datetime],
                                 end_time: Optional[datetime]) -> List[MetricEntry]:
        """Search cold storage for matching entries."""
        try:
            matching_entries = []
            
            # Get relevant partitions from index
            partitions = await self._get_relevant_partitions(
                StorageTier.COLD, service_name, start_time, end_time
            )
            
            for partition in partitions:
                partition_path = self._cold_storage_path / partition
                if not partition_path.exists():
                    continue
                
                # Search files in partition (may be compressed)
                for file_path in partition_path.glob("*.json*"):
                    if service_name:
                        # Check if file matches service filter (handle underscore replacement)
                        file_service = file_path.stem.split('_')[0]
                        if file_service != service_name:
                            continue
                    
                    entries = await self._load_entries_from_file(file_path)
                    
                    # Filter entries
                    for entry in entries:
                        if self._matches_filters(entry, service_name, metric_name, start_time, end_time):
                            matching_entries.append(entry)
            
            return matching_entries
            
        except Exception as e:
            self.logger.error(f"Error searching cold storage: {e}")
            return []
    
    def _should_search_warm_storage(self, start_time: Optional[datetime]) -> bool:
        """Determine if warm storage should be searched."""
        if start_time is None:
            return True
        
        warm_cutoff = datetime.utcnow() - timedelta(hours=self.config.hot_retention_hours)
        return start_time < warm_cutoff
    
    def _should_search_cold_storage(self, start_time: Optional[datetime]) -> bool:
        """Determine if cold storage should be searched."""
        if start_time is None:
            return True
        
        cold_cutoff = datetime.utcnow() - timedelta(days=self.config.warm_retention_days)
        return start_time < cold_cutoff
    
    async def _flush_loop(self) -> None:
        """Background task to flush hot data to warm storage."""
        self.logger.info("Storage flush loop started")
        
        while not self._shutdown_event.is_set():
            try:
                await asyncio.wait_for(
                    self._shutdown_event.wait(),
                    timeout=self.config.flush_interval_seconds
                )
                break
            except asyncio.TimeoutError:
                pass
            
            try:
                await self._flush_hot_to_warm()
                self.stats.successful_flushes += 1
            except Exception as e:
                self.stats.failed_flushes += 1
                self.logger.error(f"Flush operation failed: {e}")
        
        self.logger.info("Storage flush loop stopped")
    
    async def _flush_hot_to_warm(self) -> None:
        """Flush hot storage data to warm storage."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=self.config.hot_retention_hours)
            flushed_count = 0
            
            for service_key, entries in list(self._hot_storage.items()):
                # Separate old and new entries
                old_entries = [e for e in entries if e.timestamp < cutoff_time]
                new_entries = [e for e in entries if e.timestamp >= cutoff_time]
                
                if old_entries:
                    # Write old entries to warm storage
                    await self._write_to_warm_storage(service_key, old_entries)
                    flushed_count += len(old_entries)
                    
                    # Update hot storage
                    if new_entries:
                        self._hot_storage[service_key] = new_entries
                    else:
                        del self._hot_storage[service_key]
            
            if flushed_count > 0:
                self.stats.hot_tier_size -= flushed_count
                self.stats.warm_tier_size += flushed_count
                self.logger.debug(f"Flushed {flushed_count} entries to warm storage")
            
        except Exception as e:
            self.logger.error(f"Error flushing to warm storage: {e}")
    
    async def _write_to_warm_storage(self, service_key: str, entries: List[MetricEntry]) -> None:
        """Write entries to warm storage files with indexing."""
        try:
            # Create partition based on strategy
            partition = self._get_partition_name(entries[0].timestamp)
            partition_path = self._warm_storage_path / partition
            partition_path.mkdir(exist_ok=True)
            
            # Write to file (replace colons with underscores for Windows compatibility)
            safe_service_key = service_key.replace(':', '_')
            file_path = partition_path / f"{safe_service_key}.json"
            
            # Convert entries to dictionaries
            entries_data = []
            service_names = set()
            metric_names = set()
            min_time = min(entry.timestamp for entry in entries)
            max_time = max(entry.timestamp for entry in entries)
            
            for entry in entries:
                entry_dict = {
                    "service_name": entry.service_name,
                    "metric_name": entry.metric_name,
                    "value": entry.value,
                    "timestamp": entry.timestamp.isoformat(),
                    "metric_type": entry.metric_type.value,
                    "tags": entry.tags,
                    "metadata": entry.metadata
                }
                entries_data.append(entry_dict)
                service_names.add(entry.service_name)
                metric_names.add(entry.metric_name)
            
            # Load existing data if file exists
            existing_data = []
            if file_path.exists():
                try:
                    with open(file_path, 'r') as f:
                        existing_data = json.load(f)
                except Exception as e:
                    self.logger.warning(f"Could not load existing data from {file_path}: {e}")
                    existing_data = []
            
            existing_data.extend(entries_data)
            
            # Write data to file (use synchronous I/O for now to avoid aiofiles dependency issues)
            with open(file_path, 'w') as f:
                json.dump(existing_data, f, indent=2)
            
            # Update indexes
            await self._update_partition_index(
                partition, StorageTier.WARM, min_time, max_time,
                service_names, str(file_path), len(entries_data)
            )
            
            await self._update_service_index(
                service_names, partition, metric_names, len(entries_data)
            )
            
        except Exception as e:
            self.logger.error(f"Error writing to warm storage: {e}")
            raise
    
    def _get_partition_name(self, timestamp: datetime) -> str:
        """Get partition name based on timestamp and strategy."""
        if self.config.partition_strategy == "daily":
            return timestamp.strftime("%Y-%m-%d")
        elif self.config.partition_strategy == "hourly":
            return timestamp.strftime("%Y-%m-%d-%H")
        elif self.config.partition_strategy == "monthly":
            return timestamp.strftime("%Y-%m")
        else:
            return "default"
    
    async def _cleanup_loop(self) -> None:
        """Background task for data cleanup and retention."""
        self.logger.info("Storage cleanup loop started")
        
        cleanup_interval = self.config.cleanup_interval_hours * 3600
        
        while not self._shutdown_event.is_set():
            try:
                await asyncio.wait_for(
                    self._shutdown_event.wait(),
                    timeout=cleanup_interval
                )
                break
            except asyncio.TimeoutError:
                pass
            
            await self._cleanup_expired_data()
            await self._move_warm_to_cold()
        
        self.logger.info("Storage cleanup loop stopped")
    
    async def _cleanup_expired_data(self) -> None:
        """Clean up expired data based on retention policies."""
        try:
            self.stats.last_cleanup_time = datetime.utcnow()
            
            # Clean up warm storage
            await self._cleanup_warm_storage()
            
            # Clean up cold storage
            await self._cleanup_cold_storage()
            
            self.logger.debug("Data cleanup completed")
            
        except Exception as e:
            self.logger.error(f"Error during data cleanup: {e}")
    
    async def _cleanup_warm_storage(self) -> None:
        """Clean up expired warm storage data by moving to cold storage."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(days=self.config.warm_retention_days)
            moved_count = 0
            
            # Scan warm storage for expired partitions
            for partition_dir in self._warm_storage_path.iterdir():
                if not partition_dir.is_dir():
                    continue
                
                # Parse partition time
                partition_time = self._parse_partition_time(partition_dir.name)
                if partition_time and partition_time < cutoff_time:
                    # This partition is expired, move to cold storage
                    cold_partition_path = self._cold_storage_path / partition_dir.name
                    
                    # Count entries before moving
                    entry_count = await self._count_entries_in_partition(partition_dir)
                    moved_count += entry_count
                    
                    # Create cold storage partition
                    cold_partition_path.mkdir(exist_ok=True)
                    
                    # Move and compress files
                    for file_path in partition_dir.glob("*.json"):
                        await self._compress_and_move_file(file_path, cold_partition_path)
                    
                    # Remove warm partition
                    shutil.rmtree(partition_dir)
                    
                    # Update index
                    await self._update_partition_tier(partition_dir.name, StorageTier.COLD)
            
            if moved_count > 0:
                self.stats.warm_tier_size -= moved_count
                self.stats.cold_tier_size += moved_count
                self.logger.info(f"Moved {moved_count} entries from warm to cold storage")
                
        except Exception as e:
            self.logger.error(f"Error cleaning up warm storage: {e}")

    async def _move_warm_to_cold(self) -> None:
        """Move data from warm to cold storage based on retention policy."""
        await self._cleanup_warm_storage()

    async def _compress_and_move_file(self, source_path: Path, dest_dir: Path) -> None:
        """Compress a file and move it to destination directory."""
        try:
            dest_path = dest_dir / f"{source_path.name}.gz"
            
            def compress_file():
                with open(source_path, 'rb') as f_in:
                    with gzip.open(dest_path, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
            
            # Run compression in thread pool
            await asyncio.get_event_loop().run_in_executor(
                self._executor, compress_file
            )
            
            # Calculate compression ratio
            original_size = source_path.stat().st_size
            compressed_size = dest_path.stat().st_size
            if original_size > 0:
                ratio = compressed_size / original_size
                self.stats.compression_ratio = (self.stats.compression_ratio + ratio) / 2
            
        except Exception as e:
            self.logger.error(f"Error compressing file {source_path}: {e}")
            raise

    async def _update_partition_index(self, partition_name: str, tier: StorageTier,
                                    start_time: datetime, end_time: datetime,
                                    service_names: Set[str], file_path: str,
                                    entry_count: int) -> None:
        """Update partition index with new partition information."""
        if not self.config.enable_indexing:
            return
        
        try:
            db_path = self._index_path / "metrics_index.db"
            service_names_str = ",".join(sorted(service_names))
            
            def update_index():
                conn = sqlite3.connect(str(db_path))
                conn.execute("""
                    INSERT OR REPLACE INTO partition_index 
                    (partition_name, storage_tier, start_time, end_time, service_names, file_path, entry_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    partition_name, tier.value, start_time.isoformat(), end_time.isoformat(),
                    service_names_str, file_path, entry_count
                ))
                conn.commit()
                conn.close()
            
            await asyncio.get_event_loop().run_in_executor(
                self._executor, update_index
            )
            
        except Exception as e:
            self.logger.error(f"Error updating partition index: {e}")

    async def _update_service_index(self, service_names: Set[str], partition_name: str,
                                  metric_names: Set[str], entry_count: int) -> None:
        """Update service index with new service information."""
        if not self.config.enable_indexing:
            return
        
        try:
            db_path = self._index_path / "metrics_index.db"
            metric_names_str = ",".join(sorted(metric_names))
            
            def update_index():
                conn = sqlite3.connect(str(db_path))
                for service_name in service_names:
                    conn.execute("""
                        INSERT OR REPLACE INTO service_index 
                        (service_name, partition_name, metric_names, entry_count)
                        VALUES (?, ?, ?, ?)
                    """, (service_name, partition_name, metric_names_str, entry_count))
                conn.commit()
                conn.close()
            
            await asyncio.get_event_loop().run_in_executor(
                self._executor, update_index
            )
            
        except Exception as e:
            self.logger.error(f"Error updating service index: {e}")

    async def _update_partition_tier(self, partition_name: str, new_tier: StorageTier) -> None:
        """Update partition tier in index."""
        if not self.config.enable_indexing:
            return
        
        try:
            db_path = self._index_path / "metrics_index.db"
            
            def update_tier():
                conn = sqlite3.connect(str(db_path))
                conn.execute(
                    "UPDATE partition_index SET storage_tier = ?, compressed = ? WHERE partition_name = ?",
                    (new_tier.value, new_tier == StorageTier.COLD, partition_name)
                )
                conn.commit()
                conn.close()
            
            await asyncio.get_event_loop().run_in_executor(
                self._executor, update_tier
            )
            
        except Exception as e:
            self.logger.error(f"Error updating partition tier: {e}")
    
    async def _cleanup_cold_storage(self) -> None:
        """Clean up expired cold storage data."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(days=self.config.cold_retention_days)
            deleted_count = 0
            
            # Scan cold storage for expired partitions
            for partition_dir in self._cold_storage_path.iterdir():
                if not partition_dir.is_dir():
                    continue
                
                # Parse partition time
                partition_time = self._parse_partition_time(partition_dir.name)
                if partition_time and partition_time < cutoff_time:
                    # This partition is expired, delete it
                    entry_count = await self._count_entries_in_partition(partition_dir)
                    deleted_count += entry_count
                    
                    # Remove partition directory
                    shutil.rmtree(partition_dir)
                    
                    # Update index
                    await self._remove_partition_from_index(partition_dir.name, StorageTier.COLD)
            
            if deleted_count > 0:
                self.stats.cold_tier_size -= deleted_count
                self.logger.info(f"Cleaned up {deleted_count} expired entries from cold storage")
                
        except Exception as e:
            self.logger.error(f"Error cleaning up cold storage: {e}")

    async def _load_entries_from_file(self, file_path: Path) -> List[MetricEntry]:
        """Load metric entries from a file (handles compression)."""
        try:
            # Check if file is compressed
            if file_path.suffix == '.gz':
                with gzip.open(file_path, 'rt') as f:
                    data = f.read()
            else:
                with open(file_path, 'r') as f:
                    data = f.read()
            
            entries_data = json.loads(data)
            entries = []
            
            for entry_dict in entries_data:
                entry = MetricEntry(
                    service_name=entry_dict['service_name'],
                    metric_name=entry_dict['metric_name'],
                    value=entry_dict['value'],
                    timestamp=datetime.fromisoformat(entry_dict['timestamp']),
                    metric_type=MetricType(entry_dict['metric_type']),
                    tags=entry_dict.get('tags', {}),
                    metadata=entry_dict.get('metadata', {})
                )
                entries.append(entry)
            
            return entries
            
        except Exception as e:
            self.logger.error(f"Error loading entries from {file_path}: {e}")
            return []

    def _matches_filters(self, entry: MetricEntry,
                        service_name: Optional[str],
                        metric_name: Optional[str],
                        start_time: Optional[datetime],
                        end_time: Optional[datetime]) -> bool:
        """Check if entry matches the given filters."""
        if service_name and entry.service_name != service_name:
            return False
        
        if metric_name and entry.metric_name != metric_name:
            return False
        
        if start_time and entry.timestamp < start_time:
            return False
        
        if end_time and entry.timestamp > end_time:
            return False
        
        return True

    async def _get_relevant_partitions(self, tier: StorageTier,
                                     service_name: Optional[str],
                                     start_time: Optional[datetime],
                                     end_time: Optional[datetime]) -> List[str]:
        """Get relevant partitions for a query using the index."""
        if not self.config.enable_indexing:
            # Fallback: scan all partitions
            return await self._scan_all_partitions(tier)
        
        try:
            db_path = self._index_path / "metrics_index.db"
            
            def query_partitions():
                conn = sqlite3.connect(str(db_path))
                query = "SELECT partition_name FROM partition_index WHERE storage_tier = ?"
                params = [tier.value]
                
                if start_time:
                    query += " AND end_time >= ?"
                    params.append(start_time.isoformat())
                
                if end_time:
                    query += " AND start_time <= ?"
                    params.append(end_time.isoformat())
                
                if service_name:
                    query += " AND service_names LIKE ?"
                    params.append(f"%{service_name}%")
                
                cursor = conn.execute(query, params)
                partitions = [row[0] for row in cursor.fetchall()]
                conn.close()
                return partitions
            
            # Run database query in thread pool
            partitions = await asyncio.get_event_loop().run_in_executor(
                self._executor, query_partitions
            )
            
            return partitions
            
        except Exception as e:
            self.logger.error(f"Error querying partition index: {e}")
            return await self._scan_all_partitions(tier)

    async def _scan_all_partitions(self, tier: StorageTier) -> List[str]:
        """Fallback method to scan all partitions when index is unavailable."""
        try:
            if tier == StorageTier.WARM:
                storage_path = self._warm_storage_path
            else:
                storage_path = self._cold_storage_path
            
            partitions = []
            for item in storage_path.iterdir():
                if item.is_dir():
                    partitions.append(item.name)
            
            return partitions
            
        except Exception as e:
            self.logger.error(f"Error scanning partitions: {e}")
            return []

    async def _get_expired_partitions(self, tier: StorageTier, cutoff_time: datetime) -> List[str]:
        """Get partitions that are older than the cutoff time."""
        if not self.config.enable_indexing:
            # Fallback: check all partitions
            return await self._scan_expired_partitions(tier, cutoff_time)
        
        try:
            db_path = self._index_path / "metrics_index.db"
            
            def query_expired():
                conn = sqlite3.connect(str(db_path))
                cursor = conn.execute(
                    "SELECT partition_name FROM partition_index WHERE storage_tier = ? AND end_time < ?",
                    (tier.value, cutoff_time.isoformat())
                )
                partitions = [row[0] for row in cursor.fetchall()]
                conn.close()
                return partitions
            
            partitions = await asyncio.get_event_loop().run_in_executor(
                self._executor, query_expired
            )
            
            return partitions
            
        except Exception as e:
            self.logger.error(f"Error querying expired partitions: {e}")
            return await self._scan_expired_partitions(tier, cutoff_time)

    async def _scan_expired_partitions(self, tier: StorageTier, cutoff_time: datetime) -> List[str]:
        """Fallback method to scan for expired partitions."""
        try:
            if tier == StorageTier.WARM:
                storage_path = self._warm_storage_path
            else:
                storage_path = self._cold_storage_path
            
            expired_partitions = []
            
            for item in storage_path.iterdir():
                if item.is_dir():
                    # Parse partition name to get time
                    partition_time = self._parse_partition_time(item.name)
                    if partition_time and partition_time < cutoff_time:
                        expired_partitions.append(item.name)
            
            return expired_partitions
            
        except Exception as e:
            self.logger.error(f"Error scanning expired partitions: {e}")
            return []

    def _parse_partition_time(self, partition_name: str) -> Optional[datetime]:
        """Parse partition name to extract timestamp."""
        try:
            if self.config.partition_strategy == "daily":
                return datetime.strptime(partition_name, "%Y-%m-%d")
            elif self.config.partition_strategy == "hourly":
                return datetime.strptime(partition_name, "%Y-%m-%d-%H")
            elif self.config.partition_strategy == "monthly":
                return datetime.strptime(partition_name, "%Y-%m")
            else:
                return None
        except ValueError:
            return None

    async def _count_entries_in_partition(self, partition_path: Path) -> int:
        """Count total entries in a partition."""
        try:
            total_count = 0
            
            for file_path in partition_path.glob("*.json*"):
                entries = await self._load_entries_from_file(file_path)
                total_count += len(entries)
            
            return total_count
            
        except Exception as e:
            self.logger.error(f"Error counting entries in partition {partition_path}: {e}")
            return 0

    async def _remove_partition_from_index(self, partition_name: str, tier: StorageTier) -> None:
        """Remove partition from index database."""
        if not self.config.enable_indexing:
            return
        
        try:
            db_path = self._index_path / "metrics_index.db"
            
            def remove_from_index():
                conn = sqlite3.connect(str(db_path))
                conn.execute(
                    "DELETE FROM partition_index WHERE partition_name = ? AND storage_tier = ?",
                    (partition_name, tier.value)
                )
                conn.execute(
                    "DELETE FROM service_index WHERE partition_name = ?",
                    (partition_name,)
                )
                conn.commit()
                conn.close()
            
            await asyncio.get_event_loop().run_in_executor(
                self._executor, remove_from_index
            )
            
        except Exception as e:
            self.logger.error(f"Error removing partition from index: {e}")

    async def _load_indexes(self) -> None:
        """Load existing indexes into memory."""
        if not self.config.enable_indexing:
            return
        
        try:
            db_path = self._index_path / "metrics_index.db"
            if not db_path.exists():
                return
            
            def load_indexes():
                conn = sqlite3.connect(str(db_path))
                
                # Load service index
                cursor = conn.execute("SELECT service_name, partition_name FROM service_index")
                for service_name, partition_name in cursor.fetchall():
                    if service_name not in self._service_index:
                        self._service_index[service_name] = set()
                    self._service_index[service_name].add(partition_name)
                
                # Load time index
                cursor = conn.execute("SELECT partition_name, start_time, end_time FROM partition_index")
                for partition_name, start_time, end_time in cursor.fetchall():
                    self._time_index[partition_name] = (
                        datetime.fromisoformat(start_time),
                        datetime.fromisoformat(end_time)
                    )
                
                conn.close()
            
            await asyncio.get_event_loop().run_in_executor(
                self._executor, load_indexes
            )
            
            self.logger.info("Loaded existing indexes into memory")
            
        except Exception as e:
            self.logger.error(f"Error loading indexes: {e}")