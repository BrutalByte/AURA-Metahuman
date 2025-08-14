"""
Complete Metrics Collection System Example

This example demonstrates how to use the complete metrics collection system
including collection, storage, aggregation, and querying capabilities.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.metrics_collector import (
    MetricsCollector, CollectorConfig
)
from core.metrics_buffer import BufferConfig
from core.metrics_storage import StorageConfig
from core.metrics_aggregator import AggregatorConfig
from core.metrics_query_engine import (
    QueryConfig, QueryRequest, SortOrder
)
from core.metrics_models import MetricType


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    """Main example function."""
    
    # 1. Configure the metrics collection system
    config = CollectorConfig(
        buffer_config=BufferConfig(
            max_size=10000,
            flush_interval=30.0,
            batch_size=100,
            backpressure_threshold=0.8
        ),
        storage_config=StorageConfig(
            storage_path="./example_metrics_data",
            hot_retention_hours=24,
            warm_retention_days=30,
            compression_enabled=True
        ),
        aggregator_config=AggregatorConfig(
            window_size_minutes=60,
            anomaly_threshold=2.0,
            update_interval_seconds=30
        ),
        query_config=QueryConfig(
            default_page_size=100,
            cache_ttl_seconds=300
        ),
        enable_real_time_processing=True,
        enable_validation=True,
        enable_sanitization=True
    )
    
    # 2. Initialize the metrics collector
    collector = MetricsCollector(config=config)
    await collector.initialize()
    
    try:
        # 3. Collect various types of metrics
        await demonstrate_metrics_collection(collector)
        
        # 4. Query and analyze metrics
        await demonstrate_metrics_querying(collector)
        
        # 5. Demonstrate real-time analysis
        await demonstrate_real_time_analysis(collector)
        
        # 6. Show system statistics
        await demonstrate_system_statistics(collector)
        
    finally:
        # 7. Clean shutdown
        await collector.shutdown()


async def demonstrate_metrics_collection(collector: MetricsCollector):
    """Demonstrate different ways to collect metrics."""
    logger.info("=== Demonstrating Metrics Collection ===")
    
    # Example 1: Simple metrics collection
    simple_metrics = {
        "cpu_usage": 75.5,
        "memory_usage": 82.3,
        "disk_usage": 45.7
    }
    
    results = await collector.collect_metrics("web_server", simple_metrics)
    logger.info(f"Simple metrics collection results: {results}")
    
    # Example 2: Structured metrics with metadata
    structured_metrics = {
        "request_count": {
            "value": 1250,
            "type": "counter",
            "tags": {
                "endpoint": "/api/v1/users",
                "method": "GET",
                "status": "200"
            },
            "metadata": {
                "version": "1.2.3",
                "region": "us-east-1"
            }
        },
        "response_time": {
            "value": 145.7,
            "type": "timer",
            "tags": {
                "endpoint": "/api/v1/users",
                "method": "GET"
            }
        }
    }
    
    results = await collector.collect_metrics("api_server", structured_metrics)
    logger.info(f"Structured metrics collection results: {results}")
    
    # Example 3: Single metric collection
    success = await collector.collect_single_metric(
        service_name="database",
        metric_name="connection_pool_size",
        value=25,
        metric_type=MetricType.GAUGE,
        tags={"pool": "primary", "database": "users"},
        metadata={"max_connections": 100}
    )
    logger.info(f"Single metric collection success: {success}")
    
    # Example 4: Batch collection for multiple services
    services_data = {
        "load_balancer": {
            "active_connections": 150,
            "requests_per_second": 45.2,
            "error_rate": 0.02
        },
        "cache_server": {
            "hit_rate": 0.85,
            "memory_usage": 67.3,
            "evictions_per_minute": 12
        },
        "message_queue": {
            "queue_depth": 234,
            "messages_per_second": 78.5,
            "consumer_lag": 1.2
        }
    }
    
    for service_name, metrics in services_data.items():
        results = await collector.collect_metrics(service_name, metrics)
        logger.info(f"Metrics for {service_name}: {results}")
    
    # Wait a bit for processing
    await asyncio.sleep(2)


async def demonstrate_metrics_querying(collector: MetricsCollector):
    """Demonstrate different ways to query metrics."""
    logger.info("=== Demonstrating Metrics Querying ===")
    
    # Example 1: Simple query by service
    entries = await collector.get_metrics(service_name="web_server")
    logger.info(f"Found {len(entries)} entries for web_server")
    
    # Example 2: Query with time range
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(minutes=30)
    
    entries = await collector.get_metrics(
        service_name="api_server",
        start_time=start_time,
        end_time=end_time
    )
    logger.info(f"Found {len(entries)} entries for api_server in last 30 minutes")
    
    # Example 3: Advanced query using query engine
    query_request = QueryRequest(
        service_name="api_server",
        metric_name="response_time",
        limit=10,
        sort_order=SortOrder.DESC
    )
    
    response = await collector.query_engine.execute_query(query_request)
    logger.info(f"Advanced query returned {len(response.entries)} entries")
    logger.info(f"Query took {response.query_time_ms:.2f}ms, cache hit: {response.cache_hit}")
    
    # Example 4: Search functionality
    search_results = await collector.query_engine.search_metrics("cpu", limit=5)
    logger.info(f"Search for 'cpu' returned {len(search_results)} results")
    
    # Example 5: Service-specific metrics
    service_metrics = await collector.query_engine.get_service_metrics("database", hours=1)
    logger.info(f"Database service has {len(service_metrics)} different metrics")
    for metric_name, entries in service_metrics.items():
        logger.info(f"  {metric_name}: {len(entries)} entries")


async def demonstrate_real_time_analysis(collector: MetricsCollector):
    """Demonstrate real-time analysis capabilities."""
    logger.info("=== Demonstrating Real-time Analysis ===")
    
    # Generate some trending data
    logger.info("Generating trending data...")
    base_cpu = 50.0
    for i in range(20):
        # Simulate increasing CPU usage with some noise
        cpu_value = base_cpu + (i * 2) + (i % 3) * 5
        await collector.collect_single_metric(
            service_name="trending_service",
            metric_name="cpu_usage",
            value=cpu_value,
            tags={"instance": "i-123456"}
        )
        await asyncio.sleep(0.1)  # Small delay
    
    # Wait for processing
    await asyncio.sleep(2)
    
    # Example 1: Get metric summary
    summary = await collector.get_metric_summary(
        service_name="trending_service",
        metric_name="cpu_usage"
    )
    
    if summary:
        logger.info(f"CPU Usage Summary for trending_service:")
        logger.info(f"  Count: {summary.count}")
        logger.info(f"  Mean: {summary.mean:.2f}")
        logger.info(f"  Min/Max: {summary.min_value:.2f}/{summary.max_value:.2f}")
        logger.info(f"  Std Dev: {summary.std_dev:.2f}")
        if summary.percentiles:
            logger.info(f"  P95: {summary.percentiles.get('p95', 'N/A')}")
    
    # Example 2: Trend analysis
    trend_analysis = await collector.analyze_trends(
        service_name="trending_service",
        metric_name="cpu_usage",
        lookback_hours=1
    )
    
    logger.info(f"Trend Analysis Results:")
    logger.info(f"  Service: {trend_analysis.get('service_name')}")
    logger.info(f"  Metric: {trend_analysis.get('metric_name')}")
    logger.info(f"  Anomalies detected: {trend_analysis.get('anomaly_count', 0)}")
    
    # Example 3: Aggregated metrics across services
    services = ["web_server", "api_server", "database"]
    aggregated = await collector.get_aggregated_metrics(services, "mean")
    
    if aggregated and "error" not in aggregated:
        logger.info("Aggregated metrics across services:")
        for service, metrics in aggregated.items():
            logger.info(f"  {service}: {len(metrics)} metrics")


async def demonstrate_system_statistics(collector: MetricsCollector):
    """Demonstrate system statistics and monitoring."""
    logger.info("=== System Statistics ===")
    
    # Get collector statistics
    stats = collector.get_collector_stats()
    
    logger.info("Collector Statistics:")
    logger.info(f"  Total metrics collected: {stats['total_metrics_collected']}")
    logger.info(f"  Total metrics processed: {stats['total_metrics_processed']}")
    logger.info(f"  Collection errors: {stats['collection_errors']}")
    
    logger.info("Buffer Statistics:")
    buffer_stats = stats['buffer_stats']
    logger.info(f"  Current size: {buffer_stats['current_size']}")
    logger.info(f"  Total added: {buffer_stats['total_added']}")
    logger.info(f"  Total flushed: {buffer_stats['total_flushed']}")
    logger.info(f"  Total dropped: {buffer_stats['total_dropped']}")
    logger.info(f"  Memory usage: {buffer_stats['memory_usage_mb']:.2f} MB")
    logger.info(f"  Backpressure events: {buffer_stats['backpressure_events']}")
    
    if 'query_stats' in stats:
        logger.info("Query Engine Statistics:")
        query_stats = stats['query_stats']
        logger.info(f"  Total queries: {query_stats['total_queries']}")
        logger.info(f"  Cache hits: {query_stats['cache_hits']}")
        logger.info(f"  Cache hit rate: {query_stats['cache_hit_rate_percent']:.1f}%")
        logger.info(f"  Average query time: {query_stats['average_query_time_ms']:.2f}ms")
    
    # Get storage statistics
    storage_stats = await collector.storage.get_storage_stats()
    logger.info("Storage Statistics:")
    logger.info(f"  Total entries stored: {storage_stats.total_entries_stored}")
    logger.info(f"  Total entries retrieved: {storage_stats.total_entries_retrieved}")
    logger.info(f"  Hot tier size: {storage_stats.hot_tier_size}")
    logger.info(f"  Storage memory usage: {storage_stats.memory_usage_mb:.2f} MB")
    logger.info(f"  Storage errors: {storage_stats.storage_errors}")


async def demonstrate_error_handling():
    """Demonstrate error handling and resilience."""
    logger.info("=== Demonstrating Error Handling ===")
    
    # Create collector with invalid configuration to show validation
    try:
        invalid_config = CollectorConfig(
            buffer_config=BufferConfig(max_size=-1)  # Invalid
        )
        collector = MetricsCollector(config=invalid_config)
    except ValueError as e:
        logger.info(f"Configuration validation caught error: {e}")
    
    # Demonstrate graceful handling of invalid metrics
    collector = MetricsCollector()
    await collector.initialize()
    
    try:
        # Try to collect invalid metrics
        invalid_metrics = {
            "": "empty_name",  # Invalid empty metric name
            "valid_metric": "valid_value",
            "negative_counter": {"value": -10, "type": "counter"}  # Invalid negative counter
        }
        
        results = await collector.collect_metrics("test_service", invalid_metrics)
        logger.info(f"Invalid metrics handling results: {results}")
        
    finally:
        await collector.shutdown()


if __name__ == "__main__":
    # Run the main example
    asyncio.run(main())
    
    # Run error handling demonstration
    asyncio.run(demonstrate_error_handling())