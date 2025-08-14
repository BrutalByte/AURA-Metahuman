"""
MetricsBuffer - Ring buffer implementation for temporary metrics storage.

This module provides a high-performance ring buffer for temporarily storing
incoming metrics with configurable size limits, batch processing, and
backpressure mechanisms for high load scenarios.
"""

import asyncio
import logging
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Any, Deque
from threading import Lock

from .metrics_models import MetricEntry


@dataclass
class BufferConfig:
    """Configuration for MetricsBuffer behavior."""
    max_size: int = 10000  # Maximum number of entries in buffer
    flush_interval: float = 30.0  # Seconds between automatic flushes
    batch_size: int = 100  # Number of entries to flush in each batch
    max_memory_mb: int = 100  # Maximum memory usage in MB
    backpressure_threshold: float = 0.8  # Trigger backpressure at 80% capacity
    drop_oldest_on_overflow: bool = True  # Drop oldest entries when buffer is full
    enable_compression: bool = False  # Enable compression for stored entries
    
    def __post_init__(self):
        """Validate configuration parameters."""
        if self.max_size <= 0:
            raise ValueError("max_size must be positive")
        if self.flush_interval <= 0:
            raise ValueError("flush_interval must be positive")
        if self.batch_size <= 0:
            raise ValueError("batch_size must be positive")
        if self.batch_size > self.max_size:
            raise ValueError("batch_size cannot exceed max_size")
        if self.max_memory_mb <= 0:
            raise ValueError("max_memory_mb must be positive")
        if not 0.0 <= self.backpressure_threshold <= 1.0:
            raise ValueError("backpressure_threshold must be between 0.0 and 1.0")


@dataclass
class BufferStats:
    """Statistics for buffer operations."""
    total_entries_added: int = 0
    total_entries_flushed: int = 0
    total_entries_dropped: int = 0
    current_size: int = 0
    memory_usage_mb: float = 0.0
    last_flush_time: Optional[datetime] = None
    flush_count: int = 0
    backpressure_events: int = 0
    overflow_events: int = 0


class BackpressureError(Exception):
    """Raised when buffer is under backpressure and cannot accept new entries."""
    pass


class BufferOverflowError(Exception):
    """Raised when buffer overflows and entries are dropped."""
    pass


class MetricsBuffer:
    """
    High-performance ring buffer for temporary metrics storage.
    
    Provides configurable buffering with automatic flushing, backpressure
    mechanisms, and overflow handling for high-load scenarios.
    
    Can be used as an async context manager for automatic lifecycle management:
    
    async with MetricsBuffer(config) as buffer:
        buffer.add_entry(entry)
        # Automatic cleanup on exit
    """
    
    def __init__(
        self,
        config: Optional[BufferConfig] = None,
        flush_callback: Optional[Callable[[List[MetricEntry]], None]] = None
    ):
        """
        Initialize the metrics buffer.
        
        Args:
            config: Buffer configuration settings
            flush_callback: Callback function to handle flushed entries
        """
        self.config = config or BufferConfig()
        self.flush_callback = flush_callback
        self.logger = logging.getLogger(__name__)
        
        # Ring buffer implementation using deque
        self._buffer: Deque[MetricEntry] = deque(maxlen=self.config.max_size)
        self._lock = Lock()  # Thread safety for buffer operations
        
        # Statistics tracking
        self.stats = BufferStats()
        
        # Flush control
        self._last_flush_time = time.time()
        self._flush_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()
        
        # Backpressure control
        self._backpressure_active = False
        
        # Memory calculation optimization
        self._memory_calc_counter = 0
        self._memory_calc_interval = 100  # Update memory estimate every 100 entries
        
        # Constants for memory calculation
        self._MEMORY_SAMPLE_SIZE = 10
        self._BYTES_TO_MB = 1024 * 1024
        self._OBJECT_OVERHEAD_BYTES = 64
        
        self.logger.info(f"MetricsBuffer initialized with max_size={self.config.max_size}, "
                        f"flush_interval={self.config.flush_interval}s")
    
    async def start(self) -> None:
        """Start the buffer's background flush task."""
        if self._flush_task is None or self._flush_task.done():
            self._flush_task = asyncio.create_task(self._flush_loop())
            self.logger.info("MetricsBuffer flush loop started")
    
    async def stop(self) -> None:
        """Stop the buffer and flush remaining entries."""
        self.logger.info("Stopping MetricsBuffer...")
        
        # Signal shutdown
        self._shutdown_event.set()
        
        # Wait for flush task to complete
        if self._flush_task and not self._flush_task.done():
            try:
                await asyncio.wait_for(self._flush_task, timeout=5.0)
            except asyncio.TimeoutError:
                self.logger.warning("Flush task did not complete within timeout")
                self._flush_task.cancel()
        
        # Flush any remaining entries
        await self._flush_buffer(force=True)
        
        self.logger.info("MetricsBuffer stopped")
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.stop()
        return False
    
    def add_entry(self, entry: MetricEntry) -> None:
        """
        Add a metric entry to the buffer.
        
        Args:
            entry: The metric entry to add
            
        Raises:
            BackpressureError: If buffer is under backpressure
            BufferOverflowError: If buffer overflows and entries are dropped
            ValueError: If entry is None or invalid
        """
        if entry is None:
            raise ValueError("Entry cannot be None")
        
        with self._lock:
            self._check_backpressure()
            self._handle_overflow()
            self._add_entry_to_buffer(entry)
            self._update_backpressure_state()
    
    def _check_backpressure(self) -> None:
        """Check and handle backpressure conditions."""
        if self._should_apply_backpressure():
            current_size = len(self._buffer)
            fill_percentage = (current_size / self.config.max_size) * 100.0
            self.stats.backpressure_events += 1
            self._backpressure_active = True
            raise BackpressureError(
                f"Buffer at {fill_percentage:.1f}% capacity, "
                f"backpressure threshold: {self.config.backpressure_threshold * 100:.1f}%"
            )
    
    def _handle_overflow(self) -> None:
        """Handle buffer overflow conditions."""
        current_size = len(self._buffer)
        will_overflow = current_size >= self.config.max_size
        
        if will_overflow and not self.config.drop_oldest_on_overflow:
            raise BufferOverflowError(
                f"Buffer full at {current_size} entries, cannot add new entry"
            )
        
        if will_overflow and self.config.drop_oldest_on_overflow:
            self.stats.total_entries_dropped += 1
            self.stats.overflow_events += 1
            self.logger.warning("Buffer overflow: dropping oldest entry")
    
    def _add_entry_to_buffer(self, entry: MetricEntry) -> None:
        """Add entry to buffer and update statistics."""
        self._buffer.append(entry)
        self.stats.total_entries_added += 1
        self.stats.current_size = len(self._buffer)
        
        # Update memory usage periodically to avoid performance impact
        self._memory_calc_counter += 1
        if self._memory_calc_counter >= self._memory_calc_interval:
            self._update_memory_usage()
            self._memory_calc_counter = 0
    
    def _update_backpressure_state(self) -> None:
        """Update backpressure state based on current conditions."""
        if self._backpressure_active and not self._should_apply_backpressure():
            self._backpressure_active = False
    
    def add_entries(self, entries: List[MetricEntry]) -> Dict[str, int]:
        """
        Add multiple metric entries to the buffer.
        
        Args:
            entries: List of metric entries to add
            
        Returns:
            Dictionary with counts of added, dropped, and rejected entries
        """
        results = {
            "added": 0,
            "dropped": 0,
            "rejected": 0
        }
        
        for entry in entries:
            try:
                self.add_entry(entry)
                results["added"] += 1
            except BackpressureError:
                results["rejected"] += 1
                self.logger.debug(f"Entry rejected due to backpressure: {entry.service_name}.{entry.metric_name}")
            except BufferOverflowError:
                results["dropped"] += 1
                self.logger.warning(f"Entry dropped due to overflow: {entry.service_name}.{entry.metric_name}")
        
        return results
    
    def get_entries(self, count: Optional[int] = None) -> List[MetricEntry]:
        """
        Get entries from the buffer without removing them.
        
        Args:
            count: Maximum number of entries to return (None for all)
            
        Returns:
            List of metric entries
        """
        with self._lock:
            if count is None:
                return list(self._buffer)
            else:
                return list(self._buffer)[:count]
    
    def peek_oldest(self, count: int = 1) -> List[MetricEntry]:
        """
        Peek at the oldest entries in the buffer.
        
        Args:
            count: Number of entries to peek at
            
        Returns:
            List of oldest metric entries
        """
        with self._lock:
            return list(self._buffer)[:count]
    
    def peek_newest(self, count: int = 1) -> List[MetricEntry]:
        """
        Peek at the newest entries in the buffer.
        
        Args:
            count: Number of entries to peek at
            
        Returns:
            List of newest metric entries
        """
        with self._lock:
            return list(self._buffer)[-count:]
    
    def clear(self) -> int:
        """
        Clear all entries from the buffer.
        
        Returns:
            Number of entries that were cleared
        """
        with self._lock:
            count = len(self._buffer)
            self._buffer.clear()
            self.stats.current_size = 0
            self.stats.memory_usage_mb = 0.0
            self._backpressure_active = False
            self.logger.info(f"Buffer cleared: {count} entries removed")
            return count
    
    def get_fill_percentage(self) -> float:
        """
        Get the current fill percentage of the buffer.
        
        Returns:
            Fill percentage (0.0 to 100.0)
        """
        with self._lock:
            return self._get_fill_percentage_unsafe()
    
    def _get_fill_percentage_unsafe(self) -> float:
        """
        Get fill percentage without acquiring lock.
        
        Note: This method assumes the caller already holds the lock.
        
        Returns:
            Fill percentage (0.0 to 100.0)
        """
        return (len(self._buffer) / self.config.max_size) * 100.0
    
    def get_stats(self) -> BufferStats:
        """
        Get current buffer statistics.
        
        Returns:
            BufferStats object with current statistics
        """
        with self._lock:
            # Update current stats
            self.stats.current_size = len(self._buffer)
            self._update_memory_usage()
            return BufferStats(
                total_entries_added=self.stats.total_entries_added,
                total_entries_flushed=self.stats.total_entries_flushed,
                total_entries_dropped=self.stats.total_entries_dropped,
                current_size=self.stats.current_size,
                memory_usage_mb=self.stats.memory_usage_mb,
                last_flush_time=self.stats.last_flush_time,
                flush_count=self.stats.flush_count,
                backpressure_events=self.stats.backpressure_events,
                overflow_events=self.stats.overflow_events
            )
    
    def is_backpressure_active(self) -> bool:
        """
        Check if backpressure is currently active.
        
        Returns:
            True if backpressure is active
        """
        return self._backpressure_active
    
    async def force_flush(self) -> int:
        """
        Force an immediate flush of the buffer.
        
        Returns:
            Number of entries flushed
        """
        return await self._flush_buffer(force=True)
    
    def _should_apply_backpressure(self) -> bool:
        """
        Check if backpressure should be applied based on current buffer state.
        
        Note: This method assumes the caller already holds the lock.
        
        Returns:
            True if backpressure should be applied
        """
        fill_ratio = len(self._buffer) / self.config.max_size
        memory_ratio = self.stats.memory_usage_mb / self.config.max_memory_mb
        
        return (fill_ratio >= self.config.backpressure_threshold or 
                memory_ratio >= self.config.backpressure_threshold)
    
    def _update_memory_usage(self) -> None:
        """Update the estimated memory usage of the buffer."""
        if not self._buffer:
            self.stats.memory_usage_mb = 0.0
            return
            
        sample_size = min(self._MEMORY_SAMPLE_SIZE, len(self._buffer))
        total_size = sum(self._estimate_entry_size(self._buffer[i]) for i in range(sample_size))
        
        avg_entry_size = total_size / sample_size
        estimated_size_mb = (len(self._buffer) * avg_entry_size) / self._BYTES_TO_MB
        self.stats.memory_usage_mb = estimated_size_mb
    
    def _estimate_entry_size(self, entry: MetricEntry) -> int:
        """
        Estimate the memory size of a single metric entry.
        
        Args:
            entry: The metric entry to estimate
            
        Returns:
            Estimated size in bytes
        """
        base_size = (
            self._get_string_size(entry.service_name) +
            self._get_string_size(entry.metric_name) +
            self._get_string_size(str(entry.value))
        )
        
        tags_size = sum(
            self._get_string_size(k) + self._get_string_size(v) 
            for k, v in entry.tags.items()
        )
        
        metadata_size = sum(
            self._get_string_size(str(k)) + self._get_string_size(str(v))
            for k, v in entry.metadata.items()
        )
        
        return base_size + tags_size + metadata_size + self._OBJECT_OVERHEAD_BYTES
    
    @staticmethod
    def _get_string_size(text: str) -> int:
        """Get the UTF-8 encoded size of a string."""
        return len(text.encode('utf-8'))
    
    async def _flush_loop(self) -> None:
        """Background task that periodically flushes the buffer."""
        self.logger.info("Buffer flush loop started")
        
        while not self._shutdown_event.is_set():
            try:
                # Wait for flush interval or shutdown
                await asyncio.wait_for(
                    self._shutdown_event.wait(),
                    timeout=self.config.flush_interval
                )
                # If we get here, shutdown was signaled
                break
            except asyncio.TimeoutError:
                # Timeout reached, time to flush
                pass
            
            # Check if flush is needed
            if self._should_flush():
                await self._flush_buffer()
        
        self.logger.info("Buffer flush loop stopped")
    
    def _should_flush(self) -> bool:
        """
        Check if buffer should be flushed based on time and size criteria.
        
        Returns:
            True if buffer should be flushed
        """
        with self._lock:
            current_time = time.time()
            time_since_last_flush = current_time - self._last_flush_time
            current_size = len(self._buffer)
            
            # Flush if time interval has passed and buffer is not empty
            time_flush = (time_since_last_flush >= self.config.flush_interval and 
                         current_size > 0)
            
            # Flush if buffer has reached batch size
            size_flush = current_size >= self.config.batch_size
            
            # Flush if memory usage is high
            memory_flush = self.stats.memory_usage_mb >= self.config.max_memory_mb * 0.9
            
            return time_flush or size_flush or memory_flush
    
    async def _flush_buffer(self, force: bool = False) -> int:
        """
        Flush entries from the buffer to the callback.
        
        Args:
            force: Force flush even if conditions are not met
            
        Returns:
            Number of entries flushed
        """
        entries_to_flush = []
        
        with self._lock:
            if not force and not self._should_flush():
                return 0
            
            # Determine how many entries to flush
            current_size = len(self._buffer)
            if force:
                # Flush all entries
                flush_count = current_size
            else:
                # Flush up to batch_size entries
                flush_count = min(current_size, self.config.batch_size)
            
            if flush_count == 0:
                return 0
            
            # Extract entries to flush
            for _ in range(flush_count):
                if self._buffer:
                    entries_to_flush.append(self._buffer.popleft())
            
            # Update stats
            self.stats.total_entries_flushed += len(entries_to_flush)
            self.stats.current_size = len(self._buffer)
            self.stats.last_flush_time = datetime.utcnow()
            self.stats.flush_count += 1
            self._last_flush_time = time.time()
            
            # Update memory usage
            self._update_memory_usage()
        
        # Call flush callback outside of lock to avoid blocking
        if entries_to_flush and self.flush_callback:
            try:
                if asyncio.iscoroutinefunction(self.flush_callback):
                    await self.flush_callback(entries_to_flush)
                else:
                    self.flush_callback(entries_to_flush)
            except Exception as e:
                self.logger.error(f"Error in flush callback: {e}")
                # Re-add entries to buffer if callback fails
                with self._lock:
                    # Add back to front of buffer
                    for entry in reversed(entries_to_flush):
                        self._buffer.appendleft(entry)
                    self.stats.total_entries_flushed -= len(entries_to_flush)
                    self.stats.current_size = len(self._buffer)
                    self._update_memory_usage()
                raise
        
        if entries_to_flush:
            self.logger.debug(f"Flushed {len(entries_to_flush)} entries from buffer")
        
        return len(entries_to_flush)
    
    def export_buffer_metrics(self) -> Dict[str, Any]:
        """
        Export buffer performance metrics for monitoring.
        
        Returns:
            Dictionary containing buffer performance metrics
        """
        with self._lock:
            return {
                "buffer_size": len(self._buffer),
                "buffer_capacity": self.config.max_size,
                "fill_percentage": self._get_fill_percentage_unsafe(),
                "memory_usage_mb": self.stats.memory_usage_mb,
                "total_entries_added": self.stats.total_entries_added,
                "total_entries_flushed": self.stats.total_entries_flushed,
                "total_entries_dropped": self.stats.total_entries_dropped,
                "backpressure_events": self.stats.backpressure_events,
                "overflow_events": self.stats.overflow_events,
                "flush_count": self.stats.flush_count,
                "backpressure_active": self._backpressure_active,
                "last_flush_time": self.stats.last_flush_time.isoformat() if self.stats.last_flush_time else None
            }