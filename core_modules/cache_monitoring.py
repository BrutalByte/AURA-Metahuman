"""
Cache Performance Monitoring and Analytics
Provides detailed monitoring, metrics collection, and performance analysis for the caching system
"""

import asyncio
import time
import logging
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict, deque
import json
import statistics
from enum import Enum

logger = logging.getLogger(__name__)

class MetricType(Enum):
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    TIMER = "timer"

@dataclass
class CacheMetric:
    """Individual cache metric data point."""
    name: str
    value: float
    timestamp: datetime
    labels: Dict[str, str] = field(default_factory=dict)
    metric_type: MetricType = MetricType.GAUGE

@dataclass
class CachePerformanceReport:
    """Comprehensive cache performance report."""
    timestamp: datetime
    time_period: timedelta
    
    # Hit/Miss Statistics
    total_requests: int
    cache_hits: int
    cache_misses: int
    hit_rate: float
    
    # Performance Metrics
    avg_response_time_ms: float
    p50_response_time_ms: float
    p95_response_time_ms: float
    p99_response_time_ms: float
    
    # Cache Level Statistics
    l1_stats: Dict[str, Any]
    l2_stats: Dict[str, Any]
    
    # Memory and Storage
    total_memory_usage_mb: float
    cache_size_entries: int
    eviction_count: int
    
    # Error Statistics
    error_count: int
    error_rate: float
    
    # Top Keys
    most_accessed_keys: List[Tuple[str, int]]
    largest_keys: List[Tuple[str, int]]
    
    # Recommendations
    recommendations: List[str] = field(default_factory=list)

class CacheMonitor:
    """Advanced cache monitoring and analytics system."""
    
    def __init__(self, max_history_points: int = 10000, 
                 report_interval_seconds: int = 300):
        self.max_history_points = max_history_points
        self.report_interval_seconds = report_interval_seconds
        
        # Metrics storage
        self.metrics_history: deque = deque(maxlen=max_history_points)
        self.current_metrics: Dict[str, CacheMetric] = {}
        
        # Performance tracking
        self.request_times: deque = deque(maxlen=1000)
        self.key_access_counts: defaultdict = defaultdict(int)
        self.key_sizes: Dict[str, int] = {}
        self.error_counts: defaultdict = defaultdict(int)
        
        # Monitoring state
        self.monitoring_active = False
        self.monitoring_task: Optional[asyncio.Task] = None
        self.last_report_time = datetime.now()
        
     