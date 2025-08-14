#!/usr/bin/env python3
"""
Enhanced Metrics Collector for AURA System
Collects and aggregates system metrics for monitoring and analysis
"""

import asyncio
import logging
import time
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import psutil
import threading
from collections import defaultdict, deque

logger = logging.getLogger(__name__)

@dataclass
class Metric:
    """Individual metric data point."""
    name: str
    value: float
    timestamp: datetime
    tags: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class MetricSeries:
    """Time series of metrics."""
    name: str
    values: deque = field(default_factory=lambda: deque(maxlen=1000))
    tags: Dict[str, str] = field(default_factory=dict)

class EnhancedMetricsCollector:
    """Enhanced metrics collection and aggregation system."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.metrics: Dict[str, MetricSeries] = {}
        self.collectors: List[Callable] = []
        self.running = False
        self.collection_task = None
        
        # Configuration
        self.collection_interval = config.get('collection_interval', 30)  # seconds
        self.retention_period = config.get('retention_period', 86400)  # 24 hours
        self.max_metrics_per_series = config.get('max_metrics_per_series', 1000)
        
        # Threading
        self.lock = threading.RLock()
        
        # Initialize built-in collectors
        self._initialize_system_collectors()
        
        logger.info("Enhanced metrics collector initialized")
    
    def _initialize_system_collectors(self):
        """Initialize built-in system metric collectors."""
        self.collectors.extend([
            self._collect_cpu_metrics,
            self._collect_memory_metrics,
            self._collect_disk_metrics,
            self._collect_network_metrics,
            self._collect_process_metrics
        ])
    
    async def start(self):
        """Start metrics collection."""
        if self.running:
            logger.warning("Metrics collector is already running")
            return
        
        self.running = True
        logger.info("Starting enhanced metrics collector")
        
        # Start collection loop
        self.collection_task = asyncio.create_task(self._collection_loop())
        
        logger.info("Enhanced metrics collector started")
    
    async def stop(self):
        """Stop metrics collection."""
        if not self.running:
            return
        
        self.running = False
        logger.info("Stopping enhanced metrics collector")
        
        # Cancel collection task
        if self.collection_task:
            self.collection_task.cancel()
            try:
                await self.collection_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Enhanced metrics collector stopped")
    
    async def _collection_loop(self):
        """Main metrics collection loop."""
        while self.running:
            try:
                await self._collect_all_metrics()
                await asyncio.sleep(self.collection_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in metrics collection loop: {e}")
                await asyncio.sleep(5)  # Brief pause before retry
    
    async def _collect_all_metrics(self):
        """Collect metrics from all registered collectors."""
        collection_start = time.time()
        
        for collector in self.collectors:
            try:
                if asyncio.iscoroutinefunction(collector):
                    await collector()
                else:
                    collector()
            except Exception as e:
                logger.error(f"Error in metric collector {collector.__name__}: {e}")
        
        # Record collection performance
        collection_time = time.time() - collection_start
        await self.record_metric("metrics.collection_time", collection_time)
        
        # Cleanup old metrics
        await self._cleanup_old_metrics()
    
    async def _collect_cpu_metrics(self):
        """Collect CPU metrics."""
        cpu_percent = psutil.cpu_percent(interval=None)
        cpu_count = psutil.cpu_count()
        load_avg = psutil.getloadavg() if hasattr(psutil, 'getloadavg') else (0, 0, 0)
        
        await self.record_metric("system.cpu.percent", cpu_percent)
        await self.record_metric("system.cpu.count", cpu_count)
        await self.record_metric("system.cpu.load_1m", load_avg[0])
        await self.record_metric("system.cpu.load_5m", load_avg[1])
        await self.record_metric("system.cpu.load_15m", load_avg[2])
    
    async def _collect_memory_metrics(self):
        """Collect memory metrics."""
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()
        
        await self.record_metric("system.memory.total", memory.total)
        await self.record_metric("system.memory.available", memory.available)
        await self.record_metric("system.memory.used", memory.used)
        await self.record_metric("system.memory.percent", memory.percent)
        await self.record_metric("system.swap.total", swap.total)
        await self.record_metric("system.swap.used", swap.used)
        await self.record_metric("system.swap.percent", swap.percent)
    
    async def _collect_disk_metrics(self):
        """Collect disk metrics."""
        disk_usage = psutil.disk_usage('/')
        disk_io = psutil.disk_io_counters()
        
        await self.record_metric("system.disk.total", disk_usage.total)
        await self.record_metric("system.disk.used", disk_usage.used)
        await self.record_metric("system.disk.free", disk_usage.free)
        await self.record_metric("system.disk.percent", disk_usage.percent)
        
        if disk_io:
            await self.record_metric("system.disk.read_bytes", disk_io.read_bytes)
            await self.record_metric("system.disk.write_bytes", disk_io.write_bytes)
            await self.record_metric("system.disk.read_count", disk_io.read_count)
            await self.record_metric("system.disk.write_count", disk_io.write_count)
    
    async def _collect_network_metrics(self):
        """Collect network metrics."""
        net_io = psutil.net_io_counters()
        
        if net_io:
            await self.record_metric("system.network.bytes_sent", net_io.bytes_sent)
            await self.record_metric("system.network.bytes_recv", net_io.bytes_recv)
            await self.record_metric("system.network.packets_sent", net_io.packets_sent)
            await self.record_metric("system.network.packets_recv", net_io.packets_recv)
    
    async def _collect_process_metrics(self):
        """Collect process-specific metrics."""
        process = psutil.Process()
        
        await self.record_metric("process.cpu.percent", process.cpu_percent())
        await self.record_metric("process.memory.rss", process.memory_info().rss)
        await self.record_metric("process.memory.vms", process.memory_info().vms)
        await self.record_metric("process.threads", process.num_threads())
        await self.record_metric("process.fds", process.num_fds() if hasattr(process, 'num_fds') else 0)
    
    async def record_metric(self, name: str, value: float, tags: Dict[str, str] = None, 
                          metadata: Dict[str, Any] = None):
        """Record a metric value."""
        metric = Metric(
            name=name,
            value=value,
            timestamp=datetime.now(),
            tags=tags or {},
            metadata=metadata or {}
        )
        
        with self.lock:
            if name not in self.metrics:
                self.metrics[name] = MetricSeries(
                    name=name,
                    values=deque(maxlen=self.max_metrics_per_series),
                    tags=tags or {}
                )
            
            self.metrics[name].values.append(metric)
    
    async def get_metric_series(self, name: str, 
                              start_time: Optional[datetime] = None,
                              end_time: Optional[datetime] = None) -> Optional[List[Metric]]:
        """Get metric series data."""
        with self.lock:
            if name not in self.metrics:
                return None
            
            series = self.metrics[name]
            values = list(series.values)
            
            # Filter by time range if specified
            if start_time or end_time:
                filtered_values = []
                for metric in values:
                    if start_time and metric.timestamp < start_time:
                        continue
                    if end_time and metric.timestamp > end_time:
                        continue
                    filtered_values.append(metric)
                return filtered_values
            
            return values
    
    async def get_latest_metric(self, name: str) -> Optional[Metric]:
        """Get the latest value for a metric."""
        with self.lock:
            if name not in self.metrics or not self.metrics[name].values:
                return None
            
            return self.metrics[name].values[-1]
    
    async def get_metric_statistics(self, name: str, 
                                  window_minutes: int = 60) -> Optional[Dict[str, float]]:
        """Get statistical summary of a metric over a time window."""
        end_time = datetime.now()
        start_time = end_time - timedelta(minutes=window_minutes)
        
        values = await self.get_metric_series(name, start_time, end_time)
        if not values:
            return None
        
        metric_values = [m.value for m in values]
        
        return {
            'count': len(metric_values),
            'min': min(metric_values),
            'max': max(metric_values),
            'avg': sum(metric_values) / len(metric_values),
            'latest': metric_values[-1] if metric_values else 0
        }
    
    async def _cleanup_old_metrics(self):
        """Remove old metric data beyond retention period."""
        cutoff_time = datetime.now() - timedelta(seconds=self.retention_period)
        
        with self.lock:
            for series in self.metrics.values():
                # Remove old values
                while series.values and series.values[0].timestamp < cutoff_time:
                    series.values.popleft()
    
    def add_collector(self, collector: Callable):
        """Add a custom metric collector."""
        self.collectors.append(collector)
        logger.info(f"Added custom metric collector: {collector.__name__}")
    
    def remove_collector(self, collector: Callable):
        """Remove a metric collector."""
        if collector in self.collectors:
            self.collectors.remove(collector)
            logger.info(f"Removed metric collector: {collector.__name__}")
    
    async def get_all_metric_names(self) -> List[str]:
        """Get list of all available metric names."""
        with self.lock:
            return list(self.metrics.keys())
    
    async def export_metrics(self, format_type: str = "json") -> Dict[str, Any]:
        """Export metrics in specified format."""
        with self.lock:
            if format_type == "json":
                export_data = {}
                for name, series in self.metrics.items():
                    export_data[name] = {
                        'tags': series.tags,
                        'values': [
                            {
                                'timestamp': m.timestamp.isoformat(),
                                'value': m.value,
                                'tags': m.tags,
                                'metadata': m.metadata
                            }
                            for m in series.values
                        ]
                    }
                return export_data
            else:
                raise ValueError(f"Unsupported export format: {format_type}")