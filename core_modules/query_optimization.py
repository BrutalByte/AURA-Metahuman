"""
AURA Query Optimization System
Provides database query optimization, result caching, and performance monitoring
"""

import asyncio
import time
import hashlib
import json
from typing import Dict, Any, Optional, List, Callable, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import logging

from .structured_logging import get_structured_logger, CorrelationManager
from .caching_system import get_cache_manager, CacheConfig, CacheLevel, cached
from .error_handler import handle_error, ErrorSeverity, ErrorCategory

class QueryType(Enum):
    SELECT = "select"
    INSERT = "insert"
    UPDATE = "update"
    DELETE = "delete"
    AGGREGATE = "aggregate"
    JOIN = "join"

class OptimizationStrategy(Enum):
    CACHE_RESULTS = "cache_results"
    BATCH_OPERATIONS = "batch_operations"
    INDEX_HINTS = "index_hints"
    QUERY_REWRITE = "query_rewrite"
    PARALLEL_EXECUTION = "parallel_execution"

@dataclass
class QueryMetrics:
    """Query performance metrics"""
    query_hash: str
    query_type: QueryType
    execution_time: float
    rows_affected: int
    cache_hit: bool
    optimization_applied: List[OptimizationStrategy]
    timestamp: datetime
    correlation_id: Optional[str] = None

@dataclass
class QueryPlan:
    """Query execution plan"""
    original_query: str
    optimized_query: str
    estimated_cost: float
    cache_key: Optional[str] = None
    ttl: Optional[float] = None
    strategies: List[OptimizationStrategy] = field(default_factory=list)

class QueryOptimizer:
    """Query optimization engine"""
    
    def __init__(self, cache_id: str = "query_cache"):
        self.cache_id = cache_id
        self.logger = get_structured_logger("query_optimizer", "query_optimization")
        self.metrics: List[QueryMetrics] = []
        self.query_patterns: Dict[str, QueryPlan] = {}
        
        # Initialize query cache
        asyncio.create_task(self._initialize_cache())
    
    async def _initialize_cache(self):
        """Initialize query result cache"""
        try:
            cache_manager = get_cache_manager()
            
            # Check if cache already exists
            cache = await cache_manager.get_cache(self.cache_id)
            if not cache:
                # Create multi-level cache for query results
                config = CacheConfig(
                    max_size=5000,
                    default_ttl=1800.0,  # 30 minutes
                    levels=[CacheLevel.MEMORY, CacheLevel.REDIS],
                    enable_compression=True,
                    compression_threshold=1024
                )
                await cache_manager.create_cache(self.cache_id, config)
                
            self.logger.info("Query cache initialized", cache_id=self.cache_id)
            
        except Exception as e:
            self.logger.error("Failed to initialize query cache", error=str(e))
    
    def analyze_query(self, query: str, params: Optional[Dict[str, Any]] = None) -> QueryPlan:
        """Analyze query and create optimization plan"""
        
        # Generate query hash for caching and tracking
        query_hash = self._generate_query_hash(query, params)
        
        # Check if we have a cached plan
        if query_hash in self.query_patterns:
            return self.query_patterns[query_hash]
        
        # Analyze query structure
        query_type = self._detect_query_type(query)
        optimized_query = query
        strategies = []
        estimated_cost = 1.0
        
        # Apply optimization strategies
        if query_type == QueryType.SELECT:
            strategies.append(OptimizationStrategy.CACHE_RESULTS)
            
            # Check for expensive operations
            if any(keyword in query.upper() for keyword in ['JOIN', 'GROUP BY', 'ORDER BY']):
                estimated_cost = 5.0
                strategies.append(OptimizationStrategy.INDEX_HINTS)
            
            # Check for aggregations
            if any(func in query.upper() for func in ['COUNT', 'SUM', 'AVG', 'MAX', 'MIN']):
                estimated_cost = 3.0
                strategies.append(OptimizationStrategy.CACHE_RESULTS)
        
        elif query_type in [QueryType.INSERT, QueryType.UPDATE, QueryType.DELETE]:
            # Batch operations for bulk changes
            if params and isinstance(params, list) and len(params) > 1:
                strategies.append(OptimizationStrategy.BATCH_OPERATIONS)
        
        # Create query plan
        plan = QueryPlan(
            original_query=query,
            optimized_query=optimized_query,
            estimated_cost=estimated_cost,
            strategies=strategies
        )
        
        # Add caching for SELECT queries
        if QueryType.SELECT in [query_type] and OptimizationStrategy.CACHE_RESULTS in strategies:
            plan.cache_key = query_hash
            plan.ttl = self._calculate_cache_ttl(query, estimated_cost)
        
        # Cache the plan
        self.query_patterns[query_hash] = plan
        
        self.logger.debug("Query analyzed", 
                         query_hash=query_hash,
                         query_type=query_type.value,
                         strategies=[s.value for s in strategies],
                         estimated_cost=estimated_cost)
        
        return plan
    
    async def execute_optimized_query(self, 
                                    query: str, 
                                    params: Optional[Dict[str, Any]] = None,
                                    executor: Optional[Callable] = None) -> Any:
        """Execute query with optimizations applied"""
        
        if not executor:
            raise ValueError("Query executor function is required")
        
        start_time = time.time()
        plan = self.analyze_query(query, params)
        cache_hit = False
        result = None
        
        try:
            # Try cache first for SELECT queries
            if (plan.cache_key and 
                OptimizationStrategy.CACHE_RESULTS in plan.strategies):
                
                cache_manager = get_cache_manager()
                cache = await cache_manager.get_cache(self.cache_id)
                
                if cache:
                    cached_result = await cache.get(plan.cache_key)
                    if cached_result is not None:
                        cache_hit = True
                        result = cached_result
                        
                        self.logger.debug("Query result served from cache", 
                                        query_hash=plan.cache_key)
            
            # Execute query if not cached
            if result is None:
                if OptimizationStrategy.BATCH_OPERATIONS in plan.strategies:
                    result = await self._execute_batch_query(plan, params, executor)
                else:
                    result = await executor(plan.optimized_query, params)
                
                # Cache result for SELECT queries
                if (plan.cache_key and 
                    OptimizationStrategy.CACHE_RESULTS in plan.strategies and
                    cache):
                    await cache.set(plan.cache_key, result, plan.ttl)
            
            # Record metrics
            execution_time = time.time() - start_time
            await self._record_metrics(plan, execution_time, result, cache_hit)
            
            return result
            
        except Exception as e:
            execution_time = time.time() - start_time
            
            # Record failed query metrics
            await self._record_metrics(plan, execution_time, None, cache_hit, error=str(e))
            
            # Handle error through error system
            handle_error(
                exception=e,
                severity=ErrorSeverity.MEDIUM,
                category=ErrorCategory.SYSTEM,
                service="query_optimizer",
                query_hash=plan.cache_key,
                execution_time=execution_time
            )
            
            raise
    
    async def _execute_batch_query(self, 
                                 plan: QueryPlan, 
                                 params: List[Dict[str, Any]], 
                                 executor: Callable) -> Any:
        """Execute query in batches for better performance"""
        
        if not isinstance(params, list):
            return await executor(plan.optimized_query, params)
        
        batch_size = 100  # Configurable batch size
        results = []
        
        for i in range(0, len(params), batch_size):
            batch_params = params[i:i + batch_size]
            
            try:
                batch_result = await executor(plan.optimized_query, batch_params)
                results.append(batch_result)
                
            except Exception as e:
                self.logger.error("Batch query execution failed", 
                                batch_index=i // batch_size,
                                error=str(e))
                raise
        
        return results
    
    async def _record_metrics(self, 
                            plan: QueryPlan, 
                            execution_time: float, 
                            result: Any, 
                            cache_hit: bool,
                            error: Optional[str] = None):
        """Record query execution metrics"""
        
        # Determine rows affected
        rows_affected = 0
        if result is not None:
            if isinstance(result, list):
                rows_affected = len(result)
            elif isinstance(result, dict) and 'rowcount' in result:
                rows_affected = result['rowcount']
            elif hasattr(result, 'rowcount'):
                rows_affected = result.rowcount
        
        # Get correlation context
        correlation_context = CorrelationManager.get_correlation_context()
        correlation_id = correlation_context.get('correlation_id')
        
        # Create metrics entry
        metrics = QueryMetrics(
            query_hash=plan.cache_key or self._generate_query_hash(plan.original_query),
            query_type=self._detect_query_type(plan.original_query),
            execution_time=execution_time,
            rows_affected=rows_affected,
            cache_hit=cache_hit,
            optimization_applied=plan.strategies,
            timestamp=datetime.now(),
            correlation_id=correlation_id
        )
        
        # Store metrics
        self.metrics.append(metrics)
        
        # Keep only recent metrics (last 1000 entries)
        if len(self.metrics) > 1000:
            self.metrics = self.metrics[-1000:]
        
        # Log metrics
        self.logger.info("Query executed", 
                        query_hash=metrics.query_hash,
                        query_type=metrics.query_type.value,
                        execution_time=execution_time,
                        rows_affected=rows_affected,
                        cache_hit=cache_hit,
                        strategies=[s.value for s in plan.strategies],
                        error=error)
    
    def _detect_query_type(self, query: str) -> QueryType:
        """Detect query type from SQL"""
        query_upper = query.strip().upper()
        
        if query_upper.startswith('SELECT'):
            if any(func in query_upper for func in ['COUNT', 'SUM', 'AVG', 'MAX', 'MIN', 'GROUP BY']):
                return QueryType.AGGREGATE
            elif 'JOIN' in query_upper:
                return QueryType.JOIN
            else:
                return QueryType.SELECT
        elif query_upper.startswith('INSERT'):
            return QueryType.INSERT
        elif query_upper.startswith('UPDATE'):
            return QueryType.UPDATE
        elif query_upper.startswith('DELETE'):
            return QueryType.DELETE
        else:
            return QueryType.SELECT  # Default
    
    def _generate_query_hash(self, query: str, params: Optional[Dict[str, Any]] = None) -> str:
        """Generate hash for query and parameters"""
        query_data = {
            'query': query.strip(),
            'params': params or {}
        }
        
        query_str = json.dumps(query_data, sort_keys=True, default=str)
        return hashlib.md5(query_str.encode()).hexdigest()
    
    def _calculate_cache_ttl(self, query: str, estimated_cost: float) -> float:
        """Calculate cache TTL based on query characteristics"""
        base_ttl = 1800.0  # 30 minutes
        
        # Longer TTL for expensive queries
        if estimated_cost > 3.0:
            return base_ttl * 2
        
        # Shorter TTL for simple queries
        if estimated_cost < 2.0:
            return base_ttl * 0.5
        
        return base_ttl
    
    def get_query_statistics(self) -> Dict[str, Any]:
        """Get query performance statistics"""
        if not self.metrics:
            return {
                "total_queries": 0,
                "cache_hit_rate": 0.0,
                "average_execution_time": 0.0,
                "query_types": {},
                "optimization_strategies": {}
            }
        
        total_queries = len(self.metrics)
        cache_hits = sum(1 for m in self.metrics if m.cache_hit)
        total_execution_time = sum(m.execution_time for m in self.metrics)
        
        # Query type distribution
        query_types = {}
        for metric in self.metrics:
            query_type = metric.query_type.value
            query_types[query_type] = query_types.get(query_type, 0) + 1
        
        # Optimization strategy usage
        optimization_strategies = {}
        for metric in self.metrics:
            for strategy in metric.optimization_applied:
                strategy_name = strategy.value
                optimization_strategies[strategy_name] = optimization_strategies.get(strategy_name, 0) + 1
        
        return {
            "total_queries": total_queries,
            "cache_hit_rate": cache_hits / total_queries,
            "average_execution_time": total_execution_time / total_queries,
            "query_types": query_types,
            "optimization_strategies": optimization_strategies,
            "recent_queries": len([m for m in self.metrics if m.timestamp > datetime.now() - timedelta(hours=1)])
        }
    
    async def clear_cache(self):
        """Clear query result cache"""
        try:
            cache_manager = get_cache_manager()
            cache = await cache_manager.get_cache(self.cache_id)
            
            if cache:
                await cache.clear()
                self.logger.info("Query cache cleared", cache_id=self.cache_id)
            
        except Exception as e:
            self.logger.error("Failed to clear query cache", error=str(e))
    
    async def invalidate_cache_pattern(self, pattern: str):
        """Invalidate cache entries matching pattern"""
        try:
            cache_manager = get_cache_manager()
            cache = await cache_manager.get_cache(self.cache_id)
            
            if cache and hasattr(cache.backends.get(CacheLevel.MEMORY), 'keys'):
                memory_backend = cache.backends[CacheLevel.MEMORY]
                matching_keys = await memory_backend.keys(pattern)
                
                for key in matching_keys:
                    await cache.delete(key)
                
                self.logger.info("Cache pattern invalidated", 
                               pattern=pattern, 
                               keys_invalidated=len(matching_keys))
            
        except Exception as e:
            self.logger.error("Failed to invalidate cache pattern", 
                            pattern=pattern, 
                            error=str(e))

# Global query optimizer instance
_global_query_optimizer: Optional[QueryOptimizer] = None

def get_query_optimizer() -> QueryOptimizer:
    """Get global query optimizer instance"""
    global _global_query_optimizer
    if _global_query_optimizer is None:
        _global_query_optimizer = QueryOptimizer()
    return _global_query_optimizer

# Decorator for query optimization
def optimized_query(cache_ttl: Optional[float] = None):
    """Decorator for automatic query optimization"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            optimizer = get_query_optimizer()
            
            # Extract query from function arguments
            query = args[0] if args else kwargs.get('query')
            params = args[1] if len(args) > 1 else kwargs.get('params')
            
            if not query:
                # No query found, execute function directly
                return await func(*args, **kwargs)
            
            # Create executor function
            async def executor(optimized_query, optimized_params):
                # Replace original query with optimized version
                new_args = list(args)
                if args:
                    new_args[0] = optimized_query
                    if len(new_args) > 1:
                        new_args[1] = optimized_params
                else:
                    kwargs['query'] = optimized_query
                    if optimized_params:
                        kwargs['params'] = optimized_params
                
                return await func(*new_args, **kwargs)
            
            return await optimizer.execute_optimized_query(query, params, executor)
        
        def sync_wrapper(*args, **kwargs):
            # For sync functions, run in event loop
            import asyncio
            
            try:
                loop = asyncio.get_event_loop()
                return loop.run_until_complete(async_wrapper(*args, **kwargs))
            except RuntimeError:
                return asyncio.run(async_wrapper(*args, **kwargs))
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator