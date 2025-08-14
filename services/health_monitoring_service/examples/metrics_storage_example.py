#!/usr/bin/env python3
"""
Example demonstrating MetricsStorage functionality.

This example shows how to use the MetricsStorage component for:
- Storing metrics with different types
- Configuring retention policies
- Querying stored metrics
- Managing storage tiers (hot, warm, cold)
"""

import asyncio
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import sys
from pathlib import Path

# Add the parent directory to the path so we can import the modules
sys.path.append(str(Path(__file__).parent.parent))

from core.metrics_storage import (
    MetricsStorage, StorageConfig, StorageTier
)
from core.metrics_models import (
    create_metric_entry_safe, MetricType
)


async def demonstrate_metrics_storage():
    """Demonstrate comprehensive MetricsStorage functionality."""
    
    # Create temporary directory for this example
    temp_dir = tempfile.mkdtemp()
    print(f"Using temporary storage directory: {temp_dir}")
    
    try:
        # Configure storage with short retention periods for demonstration
        config = StorageConfig(
            storage_path=temp_dir,
            hot_retention_hours=1,      # Keep data in memory for 1 hour
            warm_retention_days=7,      # Keep data in fast storage for 7 days
            cold_retention_days=30,     # Keep data in compressed storage for 30 days
            compression_enabled=True,   # Enable compression for cold storage
            partition_strategy="daily", # Partition data by day
            enable_indexing=True,       # Enable indexing for fast queries
            flush_interval_seconds=5,   # Flush to warm storage every 5 seconds
            max_retries=3,             # Retry failed operations 3 times
            batch_size=100             # Process data in batches of 100
        )
        
        # Create storage instance
        storage = MetricsStorage(config)
        
        print("\n=== MetricsStorage Configuration ===")
        print(f"Hot retention: {config.hot_retention_hours} hours")
        print(f"Warm retention: {config.warm_retention_days} days")
        print(f"Cold retention: {config.cold_retention_days} days")
        print(f"Compression enabled: {config.compression_enabled}")
        print(f"Indexing enabled: {config.enable_indexing}")
        
        # Start background tasks
        await storage.start()
        
        print("\n=== Storing Sample Metrics ===")
        
        # Store various types of metrics
        current_time = datetime.utcnow()
        
        # Counter metrics (always increasing)
        for i in range(5):
            entry = create_metric_entry_safe(
                service_name="web_server",
                metric_name="requests_total",
                value=1000 + i * 100,
                timestamp=current_time - timedelta(minutes=i * 10),
                metric_type=MetricType.COUNTER,
                tags={
                    "method": "GET",
                    "status": "200",
                    "endpoint": "/api/users"
                },
                metadata={
                    "source": "nginx",
                    "datacenter": "us-east-1"
                }
            )
            await storage.store_entry(entry)
        
        # Gauge metrics (can go up or down)
        for i in range(5):
            entry = create_metric_entry_safe(
                service_name="database",
                metric_name="cpu_usage_percent",
                value=45.0 + i * 5.0,
                timestamp=current_time - timedelta(minutes=i * 5),
                metric_type=MetricType.GAUGE,
                tags={
                    "instance": "db-primary",
                    "region": "us-east-1"
                },
                metadata={
                    "alert_threshold": 80.0,
                    "critical_threshold": 95.0
                }
            )
            await storage.store_entry(entry)
        
        # Timer metrics (response times)
        for i in range(3):
            entry = create_metric_entry_safe(
                service_name="api_gateway",
                metric_name="response_time_ms",
                value=150.0 + i * 25.0,
                timestamp=current_time - timedelta(minutes=i * 2),
                metric_type=MetricType.TIMER,
                tags={
                    "service": "user-service",
                    "version": "v1.2.3"
                }
            )
            await storage.store_entry(entry)
        
        print(f"Stored {storage.stats.total_entries_stored} metric entries")
        
        # Display storage statistics
        stats = await storage.get_storage_stats()
        print(f"\n=== Storage Statistics ===")
        print(f"Total entries stored: {stats.total_entries_stored}")
        print(f"Hot tier size: {stats.hot_tier_size}")
        print(f"Warm tier size: {stats.warm_tier_size}")
        print(f"Cold tier size: {stats.cold_tier_size}")
        print(f"Memory usage: {stats.memory_usage_mb:.2f} MB")
        print(f"Storage errors: {stats.storage_errors}")
        
        print("\n=== Querying Metrics ===")
        
        # Query all metrics
        all_metrics = await storage.retrieve_entries()
        print(f"Total metrics retrieved: {len(all_metrics)}")
        
        # Query by service name
        web_metrics = await storage.retrieve_entries(service_name="web_server")
        print(f"Web server metrics: {len(web_metrics)}")
        
        # Query by metric name
        cpu_metrics = await storage.retrieve_entries(metric_name="cpu_usage_percent")
        print(f"CPU usage metrics: {len(cpu_metrics)}")
        
        # Query with time range
        recent_time = current_time - timedelta(minutes=15)
        recent_metrics = await storage.retrieve_entries(
            start_time=recent_time,
            end_time=current_time
        )
        print(f"Recent metrics (last 15 minutes): {len(recent_metrics)}")
        
        # Query with limit
        limited_metrics = await storage.retrieve_entries(limit=3)
        print(f"Limited query results: {len(limited_metrics)}")
        
        print("\n=== Sample Metric Details ===")
        if limited_metrics:
            metric = limited_metrics[0]
            print(f"Service: {metric.service_name}")
            print(f"Metric: {metric.metric_name}")
            print(f"Value: {metric.value}")
            print(f"Type: {metric.metric_type.value}")
            print(f"Timestamp: {metric.timestamp}")
            print(f"Tags: {metric.tags}")
            print(f"Metadata: {metric.metadata}")
        
        print("\n=== Testing Data Lifecycle ===")
        
        # Create old entries to test retention policies
        old_time = current_time - timedelta(hours=2)
        old_entry = create_metric_entry_safe(
            service_name="old_service",
            metric_name="old_metric",
            value=999.0,
            timestamp=old_time,
            metric_type=MetricType.GAUGE
        )
        await storage.store_entry(old_entry)
        
        print("Created old metric entry for retention testing")
        
        # Trigger flush to move old data to warm storage
        await storage._flush_hot_to_warm()
        
        updated_stats = await storage.get_storage_stats()
        print(f"After flush - Hot tier: {updated_stats.hot_tier_size}, Warm tier: {updated_stats.warm_tier_size}")
        
        # Check storage directory structure
        print(f"\n=== Storage Directory Structure ===")
        storage_path = Path(temp_dir)
        
        def print_directory_tree(path, prefix=""):
            """Print directory tree structure."""
            if path.is_dir():
                print(f"{prefix}{path.name}/")
                try:
                    items = sorted(path.iterdir())
                    for item in items:
                        if item.is_dir():
                            print_directory_tree(item, prefix + "  ")
                        else:
                            size = item.stat().st_size
                            print(f"{prefix}  {item.name} ({size} bytes)")
                except PermissionError:
                    print(f"{prefix}  [Permission Denied]")
        
        print_directory_tree(storage_path)
        
        print("\n=== Performance Metrics ===")
        print(f"Successful flushes: {storage.stats.successful_flushes}")
        print(f"Failed flushes: {storage.stats.failed_flushes}")
        print(f"Retry attempts: {storage.stats.retry_attempts}")
        
        # Stop storage
        await storage.stop()
        print("\n=== Storage Stopped Successfully ===")
        
    except Exception as e:
        print(f"Error during demonstration: {e}")
        raise
    
    finally:
        # Clean up temporary directory
        shutil.rmtree(temp_dir, ignore_errors=True)
        print(f"Cleaned up temporary directory: {temp_dir}")


async def demonstrate_advanced_features():
    """Demonstrate advanced MetricsStorage features."""
    
    temp_dir = tempfile.mkdtemp()
    print(f"\n=== Advanced Features Demo ===")
    print(f"Using directory: {temp_dir}")
    
    try:
        # Configure storage with different partitioning strategy
        config = StorageConfig(
            storage_path=temp_dir,
            partition_strategy="hourly",  # Partition by hour instead of day
            compression_enabled=True,
            enable_indexing=True
        )
        
        storage = MetricsStorage(config)
        await storage.start()
        
        # Store metrics across different hours
        base_time = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        
        for hour_offset in range(3):
            for i in range(2):
                entry = create_metric_entry_safe(
                    service_name=f"service_{hour_offset}",
                    metric_name="hourly_metric",
                    value=float(hour_offset * 10 + i),
                    timestamp=base_time - timedelta(hours=hour_offset, minutes=i * 30),
                    metric_type=MetricType.GAUGE,
                    tags={"hour": str(hour_offset)}
                )
                await storage.store_entry(entry)
        
        print(f"Stored metrics across multiple hours with hourly partitioning")
        
        # Test concurrent operations
        print("Testing concurrent storage operations...")
        
        async def store_batch(batch_id: int, count: int):
            """Store a batch of metrics concurrently."""
            for i in range(count):
                entry = create_metric_entry_safe(
                    service_name=f"concurrent_service_{batch_id}",
                    metric_name="concurrent_metric",
                    value=float(batch_id * 100 + i),
                    timestamp=datetime.utcnow(),
                    metric_type=MetricType.COUNTER
                )
                await storage.store_entry(entry)
        
        # Run multiple batches concurrently
        tasks = [store_batch(i, 5) for i in range(3)]
        await asyncio.gather(*tasks)
        
        final_stats = await storage.get_storage_stats()
        print(f"Final statistics after concurrent operations:")
        print(f"  Total entries: {final_stats.total_entries_stored}")
        print(f"  Memory usage: {final_stats.memory_usage_mb:.2f} MB")
        print(f"  Storage errors: {final_stats.storage_errors}")
        
        await storage.stop()
        
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


async def main():
    """Run all demonstrations."""
    print("MetricsStorage Comprehensive Example")
    print("=" * 50)
    
    await demonstrate_metrics_storage()
    await demonstrate_advanced_features()
    
    print("\n" + "=" * 50)
    print("Example completed successfully!")


if __name__ == "__main__":
    asyncio.run(main())