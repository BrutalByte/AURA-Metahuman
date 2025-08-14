"""
MetricsQueryEngine - Efficient querying and retrieval of metrics data.

This module provides optimized query processing, filtering, pagination,
and caching for metrics data access.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum
import json
from collections import defaultdict

from .metrics_models import MetricEntry, MetricSummary, MetricType
from .metrics_storage import MetricsStorage
from .metrics_aggregator import MetricsAggregator


class SortOrder(Enum):
    """Sort order for query results."""
    ASC = "asc"
    DESC = "desc"


class QueryOperator(Enum):
    """Query operators for filtering."""
    EQ = "eq"      # Equal
    NE = "ne"      # Not equal
    GT = "gt"      # Greater than
    GTE = "gte"    # Greater than or equal
    LT = "lt"      # Less than
    LTE = "lte"    # Less than or equal
    IN = "in"      # In list
    LIKE = "like"  # String contains


@dataclass
class QueryFilter:
    """Filter condition for queries."""
    field: str
    operator: QueryOperator
    value: Any
    
    def __post_init__(self):
        """Validate filter parameters."""
        if not self.field:
            raise ValueError("Filter field cannot be empty")
        if not isinstance(self.operator, QueryOperator):
            raise ValueError("Operator must be a QueryOperator enum")


@dataclass
class QueryRequest:
    """Request for metrics query."""
    service_name: Optional[str] = None
    metric_name: Optional[str] = None
    metric_type: Optional[MetricType] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    tags: Optional[Dict[str, str]] = None
    filters: List[QueryFilter] = field(default_factory=list)
    sort_by: str = "timestamp"
    sort_order: SortOrder = SortOrder.ASC
    limit: Optional[int] = None
    offset: int = 0
    include_metadata: bool = True
    
    def __post_init__(self):
        """Validate query request parameters."""
        if self.limit is not None and self.limit <= 0:
            raise ValueError("Limit must be positive")
        if self.offset < 0:
            raise ValueError("Offset must be non-negative")
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValueError("Start time must be before end time")


@dataclass
class QueryResponse:
    """Response from metrics query."""
    entries: List[MetricEntry]
    total_count: int
    page_count: int
    has_more: bool
    query_time_ms: float
    cache_hit: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class QueryConfig:
    """Configuration for query engine."""
    default_page_size: int = 100
    max_page_size: int = 1000
    query_timeout_seconds: int = 30
    cache_ttl_seconds: int = 300
    max_cache_size: int = 1000
    enable_query_optimization: bool = True
    
    def __post_init__(self):
        """Validate query configuration."""
        if self.default_page_size <= 0:
            raise ValueError("Default page size must be positive")
        if self.max_page_size <= 0:
            raise ValueError("Max page size must be positive")
        if self.default_page_size > self.max_page_size:
            raise ValueError("Default page size cannot exceed max page size")
        if self.query_timeout_seconds <= 0:
            raise ValueError("Query timeout must be positive")
        if self.cache_ttl_seconds <= 0:
            raise ValueError("Cache TTL must be positive")


@dataclass
class CacheEntry:
    """Cache entry for query results."""
    response: QueryResponse
    timestamp: datetime
    query_hash: str


class MetricsQueryEngine:
    """
    Efficient query engine for metrics data with optimization and caching.
    
    Provides advanced filtering, sorting, pagination, and caching capabilities
    for high-performance metrics data access.
    """
    
    def __init__(self,
                 storage: MetricsStorage,
                 aggregator: Optional[MetricsAggregator] = None,
                 config: Optional[QueryConfig] = None):
        """
        Initialize query engine.
        
        Args:
            storage: MetricsStorage instance for data access
            aggregator: Optional MetricsAggregator for statistical queries
            config: Query engine configuration
        """
        self.storage = storage
        self.aggregator = aggregator
        self.config = config or QueryConfig()
        self.logger = logging.getLogger(__name__)
        
        # Query cache
        self._query_cache: Dict[str, CacheEntry] = {}
        self._cache_access_times: Dict[str, datetime] = {}
        
        # Query statistics
        self._query_count = 0
        self._cache_hits = 0
        self._total_query_time = 0.0
        
        self.logger.info("MetricsQueryEngine initialized")
    
    async def execute_query(self, request: QueryRequest) -> QueryResponse:
        """
        Execute a metrics query.
        
        Args:
            request: Query request parameters
            
        Returns:
            Query response with results and metadata
        """
        start_time = datetime.utcnow()
        
        try:
            # Generate query hash for caching
            query_hash = self._generate_query_hash(request)
            
            # Check cache first
            cached_response = self._get_cached_response(query_hash)
            if cached_response:
                self._cache_hits += 1
                cached_response.cache_hit = True
                return cached_response
            
            # Execute query
            response = await self._execute_query_internal(request)
            
            # Cache the response
            self._cache_response(query_hash, response)
            
            # Update statistics
            query_time = (datetime.utcnow() - start_time).total_seconds() * 1000
            response.query_time_ms = query_time
            self._query_count += 1
            self._total_query_time += query_time
            
            return response
            
        except Exception as e:
            self.logger.error(f"Error executing query: {e}")
            raise
    
    async def get_metric_summary(self,
                               service_name: str,
                               metric_name: str,
                               start_time: Optional[datetime] = None,
                               end_time: Optional[datetime] = None) -> Optional[MetricSummary]:
        """
        Get statistical summary for a metric.
        
        Args:
            service_name: Name of the service
            metric_name: Name of the metric
            start_time: Start of time range
            end_time: End of time range
            
        Returns:
            MetricSummary or None if no aggregator available
        """
        if not self.aggregator:
            self.logger.warning("No aggregator available for summary queries")
            return None
        
        return await self.aggregator.get_metric_summary(
            service_name, metric_name, start_time, end_time
        )
    
    async def get_service_metrics(self,
                                service_name: str,
                                hours: int = 1) -> Dict[str, List[MetricEntry]]:
        """
        Get all metrics for a service within a time range.
        
        Args:
            service_name: Name of the service
            hours: Number of hours to look back
            
        Returns:
            Dictionary mapping metric names to entries
        """
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)
        
        request = QueryRequest(
            service_name=service_name,
            start_time=start_time,
            end_time=end_time,
            limit=self.config.max_page_size
        )
        
        response = await self.execute_query(request)
        
        # Group by metric name
        metrics_by_name = defaultdict(list)
        for entry in response.entries:
            metrics_by_name[entry.metric_name].append(entry)
        
        return dict(metrics_by_name)
    
    async def search_metrics(self,
                           search_term: str,
                           limit: int = 50) -> List[MetricEntry]:
        """
        Search metrics by service name or metric name.
        
        Args:
            search_term: Term to search for
            limit: Maximum number of results
            
        Returns:
            List of matching metric entries
        """
        # Create filters for service name and metric name
        filters = [
            QueryFilter("service_name", QueryOperator.LIKE, search_term),
            QueryFilter("metric_name", QueryOperator.LIKE, search_term)
        ]
        
        # Execute multiple queries (OR logic)
        all_entries = []
        
        for filter_condition in filters:
            request = QueryRequest(
                filters=[filter_condition],
                limit=limit,
                sort_by="timestamp",
                sort_order=SortOrder.DESC
            )
            
            response = await self.execute_query(request)
            all_entries.extend(response.entries)
        
        # Remove duplicates and sort
        seen = set()
        unique_entries = []
        
        for entry in all_entries:
            entry_key = (entry.service_name, entry.metric_name, entry.timestamp)
            if entry_key not in seen:
                seen.add(entry_key)
                unique_entries.append(entry)
        
        # Sort by timestamp descending
        unique_entries.sort(key=lambda x: x.timestamp, reverse=True)
        
        return unique_entries[:limit]
    
    def get_query_statistics(self) -> Dict[str, Any]:
        """Get query engine statistics."""
        cache_hit_rate = (self._cache_hits / self._query_count * 100 
                         if self._query_count > 0 else 0)
        avg_query_time = (self._total_query_time / self._query_count 
                         if self._query_count > 0 else 0)
        
        return {
            "total_queries": self._query_count,
            "cache_hits": self._cache_hits,
            "cache_hit_rate_percent": cache_hit_rate,
            "average_query_time_ms": avg_query_time,
            "cache_size": len(self._query_cache),
            "max_cache_size": self.config.max_cache_size
        }
    
    def clear_cache(self) -> None:
        """Clear the query cache."""
        self._query_cache.clear()
        self._cache_access_times.clear()
        self.logger.info("Query cache cleared")
    
    async def _execute_query_internal(self, request: QueryRequest) -> QueryResponse:
        """Internal query execution logic."""
        # Set default limit if not specified
        limit = request.limit or self.config.default_page_size
        limit = min(limit, self.config.max_page_size)
        
        # Retrieve entries from storage
        entries = await self.storage.retrieve_entries(
            service_name=request.service_name,
            metric_name=request.metric_name,
            start_time=request.start_time,
            end_time=request.end_time,
            limit=limit + request.offset + 1  # Get one extra to check if there are more
        )
        
        # Apply additional filters
        filtered_entries = self._apply_filters(entries, request.filters)
        
        # Apply tag filters
        if request.tags:
            filtered_entries = self._apply_tag_filters(filtered_entries, request.tags)
        
        # Apply metric type filter
        if request.metric_type:
            filtered_entries = [
                entry for entry in filtered_entries
                if entry.metric_type == request.metric_type
            ]
        
        # Sort entries
        sorted_entries = self._sort_entries(filtered_entries, request.sort_by, request.sort_order)
        
        # Calculate pagination
        total_count = len(sorted_entries)
        start_idx = request.offset
        end_idx = start_idx + limit
        
        page_entries = sorted_entries[start_idx:end_idx]
        has_more = end_idx < total_count
        page_count = (total_count + limit - 1) // limit  # Ceiling division
        
        # Remove metadata if not requested
        if not request.include_metadata:
            for entry in page_entries:
                entry.metadata = {}
        
        return QueryResponse(
            entries=page_entries,
            total_count=total_count,
            page_count=page_count,
            has_more=has_more,
            query_time_ms=0.0,  # Will be set by caller
            metadata={
                "query_filters_applied": len(request.filters),
                "tag_filters_applied": len(request.tags) if request.tags else 0,
                "sort_by": request.sort_by,
                "sort_order": request.sort_order.value
            }
        )
    
    def _apply_filters(self, entries: List[MetricEntry], filters: List[QueryFilter]) -> List[MetricEntry]:
        """Apply query filters to entries."""
        if not filters:
            return entries
        
        filtered_entries = []
        
        for entry in entries:
            include_entry = True
            
            for filter_condition in filters:
                if not self._evaluate_filter(entry, filter_condition):
                    include_entry = False
                    break
            
            if include_entry:
                filtered_entries.append(entry)
        
        return filtered_entries
    
    def _evaluate_filter(self, entry: MetricEntry, filter_condition: QueryFilter) -> bool:
        """Evaluate a single filter condition against an entry."""
        try:
            # Get field value from entry
            field_value = getattr(entry, filter_condition.field, None)
            
            if field_value is None:
                return False
            
            # Apply operator
            if filter_condition.operator == QueryOperator.EQ:
                return field_value == filter_condition.value
            elif filter_condition.operator == QueryOperator.NE:
                return field_value != filter_condition.value
            elif filter_condition.operator == QueryOperator.GT:
                return field_value > filter_condition.value
            elif filter_condition.operator == QueryOperator.GTE:
                return field_value >= filter_condition.value
            elif filter_condition.operator == QueryOperator.LT:
                return field_value < filter_condition.value
            elif filter_condition.operator == QueryOperator.LTE:
                return field_value <= filter_condition.value
            elif filter_condition.operator == QueryOperator.IN:
                return field_value in filter_condition.value
            elif filter_condition.operator == QueryOperator.LIKE:
                return str(filter_condition.value).lower() in str(field_value).lower()
            
            return False
            
        except Exception as e:
            self.logger.error(f"Error evaluating filter: {e}")
            return False
    
    def _apply_tag_filters(self, entries: List[MetricEntry], tag_filters: Dict[str, str]) -> List[MetricEntry]:
        """Apply tag filters to entries."""
        filtered_entries = []
        
        for entry in entries:
            include_entry = True
            
            for tag_key, tag_value in tag_filters.items():
                entry_tag_value = entry.tags.get(tag_key)
                if entry_tag_value != tag_value:
                    include_entry = False
                    break
            
            if include_entry:
                filtered_entries.append(entry)
        
        return filtered_entries
    
    def _sort_entries(self, entries: List[MetricEntry], sort_by: str, sort_order: SortOrder) -> List[MetricEntry]:
        """Sort entries by specified field and order."""
        try:
            reverse = (sort_order == SortOrder.DESC)
            
            if sort_by == "timestamp":
                return sorted(entries, key=lambda x: x.timestamp, reverse=reverse)
            elif sort_by == "service_name":
                return sorted(entries, key=lambda x: x.service_name, reverse=reverse)
            elif sort_by == "metric_name":
                return sorted(entries, key=lambda x: x.metric_name, reverse=reverse)
            elif sort_by == "value":
                # Only sort by value if all values are numeric
                try:
                    return sorted(entries, 
                                key=lambda x: float(x.value) if isinstance(x.value, (int, float)) else 0,
                                reverse=reverse)
                except (ValueError, TypeError):
                    # Fall back to string sorting
                    return sorted(entries, key=lambda x: str(x.value), reverse=reverse)
            else:
                # Default to timestamp sorting
                return sorted(entries, key=lambda x: x.timestamp, reverse=reverse)
                
        except Exception as e:
            self.logger.error(f"Error sorting entries: {e}")
            return entries
    
    def _generate_query_hash(self, request: QueryRequest) -> str:
        """Generate a hash for query caching."""
        try:
            # Create a dictionary with all query parameters
            query_dict = {
                "service_name": request.service_name,
                "metric_name": request.metric_name,
                "metric_type": request.metric_type.value if request.metric_type else None,
                "start_time": request.start_time.isoformat() if request.start_time else None,
                "end_time": request.end_time.isoformat() if request.end_time else None,
                "tags": request.tags,
                "filters": [(f.field, f.operator.value, f.value) for f in request.filters],
                "sort_by": request.sort_by,
                "sort_order": request.sort_order.value,
                "limit": request.limit,
                "offset": request.offset,
                "include_metadata": request.include_metadata
            }
            
            # Convert to JSON string and hash
            query_json = json.dumps(query_dict, sort_keys=True, default=str)
            return str(hash(query_json))
            
        except Exception as e:
            self.logger.error(f"Error generating query hash: {e}")
            return str(hash(str(request)))
    
    def _get_cached_response(self, query_hash: str) -> Optional[QueryResponse]:
        """Get cached response if available and not expired."""
        try:
            cache_entry = self._query_cache.get(query_hash)
            
            if cache_entry:
                # Check if cache entry is still valid
                age = (datetime.utcnow() - cache_entry.timestamp).total_seconds()
                
                if age <= self.config.cache_ttl_seconds:
                    # Update access time
                    self._cache_access_times[query_hash] = datetime.utcnow()
                    return cache_entry.response
                else:
                    # Remove expired entry
                    del self._query_cache[query_hash]
                    if query_hash in self._cache_access_times:
                        del self._cache_access_times[query_hash]
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error getting cached response: {e}")
            return None
    
    def _cache_response(self, query_hash: str, response: QueryResponse) -> None:
        """Cache a query response."""
        try:
            # Check cache size limit
            if len(self._query_cache) >= self.config.max_cache_size:
                self._evict_oldest_cache_entry()
            
            # Create cache entry
            cache_entry = CacheEntry(
                response=response,
                timestamp=datetime.utcnow(),
                query_hash=query_hash
            )
            
            # Store in cache
            self._query_cache[query_hash] = cache_entry
            self._cache_access_times[query_hash] = datetime.utcnow()
            
        except Exception as e:
            self.logger.error(f"Error caching response: {e}")
    
    def _evict_oldest_cache_entry(self) -> None:
        """Evict the oldest cache entry to make room for new ones."""
        try:
            if not self._cache_access_times:
                return
            
            # Find oldest entry
            oldest_hash = min(self._cache_access_times.keys(),
                            key=lambda k: self._cache_access_times[k])
            
            # Remove from cache
            if oldest_hash in self._query_cache:
                del self._query_cache[oldest_hash]
            del self._cache_access_times[oldest_hash]
            
        except Exception as e:
            self.logger.error(f"Error evicting cache entry: {e}")