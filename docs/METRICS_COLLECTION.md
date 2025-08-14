# AURA Metrics Collection System

The AURA Metrics Collection System provides comprehensive monitoring, analysis, and storage of performance and health metrics across all AURA services. This system is designed for high-performance, real-time processing with advanced analytics capabilities.

## Table of Contents
- [Overview](#overview)
- [Architecture](#architecture)
- [Core Components](#core-components)
- [Data Models](#data-models)
- [Storage Architecture](#storage-architecture)
- [Query System](#query-system)
- [Analytics and Insights](#analytics-and-insights)
- [Error Handling](#error-handling)
- [Performance Optimizations](#performance-optimizations)
- [API Reference](#api-reference)
- [Configuration](#configuration)
- [Monitoring and Observability](#monitoring-and-observability)

## Overview

The Metrics Collection System is a high-performance, scalable component that aggregates health and performance data from all AURA services. It provides:

- **Real-time Collection**: Sub-second metric ingestion with validation and sanitization
- **Multi-tier Storage**: Hot/warm/cold storage architecture with automatic lifecycle management
- **Advanced Analytics**: Statistical analysis, anomaly detection, and predictive insights
- **High Performance**: Asynchronous processing, intelligent caching, and connection pooling
- **Comprehensive Monitoring**: Complete observability of system performance and health

## Architecture

```mermaid
graph TB
    subgraph "Data Sources"
        SVC1[LLM Service]
        SVC2[Speech Service]
        SVC3[Memory Service]
        SVC4[Knowledge Service]
        SVC5[Other Services]
    end
    
    subgraph "Metrics Collection System"
        COLLECTOR[MetricsCollector<br/>Validation & Processing]
        BUFFER[MetricsBuffer<br/>Ring Buffer & Backpressure]
        STORAGE[MetricsStorage<br/>Multi-tier Storage]
        AGGREGATOR[MetricsAggregator<br/>Real-time Analytics]
        QUERY[QueryEngine<br/>Advanced Querying]
        TRENDS[TrendAnalyzer<br/>Pattern Recognition]
    end
    
    subgraph "Storage Tiers"
        HOT[(Hot Storage<br/>In-Memory)]
        WARM[(Warm Storage<br/>SQLite)]
        COLD[(Cold Storage<br/>Compressed Files)]
    end
    
    subgraph "Analytics Output"
        API[REST API]
        ALERTS[Alert System]
        DASHBOARD[Monitoring Dashboard]
    end
    
    SVC1 --> COLLECTOR
    SVC2 --> COLLECTOR
    SVC3 --> COLLECTOR
    SVC4 --> COLLECTOR
    SVC5 --> COLLECTOR
    
    COLLECTOR --> BUFFER
    BUFFER --> STORAGE
    STORAGE --> HOT
    STORAGE --> WARM
    STORAGE --> COLD
    
    COLLECTOR --> AGGREGATOR
    AGGREGATOR --> QUERY
    QUERY --> TRENDS
    
    QUERY --> API
    AGGREGATOR --> ALERTS
    TRENDS --> DASHBOARD
```

## Core Components

### MetricsCollector
The central component responsible for metric ingestion and processing.

**Key Features:**
- Asynchronous metric collection with validation
- Data sanitization to remove sensitive information
- Batch processing for high-throughput scenarios
- Integration with buffer and storage systems
- Real-time aggregator updates

**Usage Example:**
```python
from core.metrics_collector import MetricsCollector, CollectorConfig

# Initialize collector
config = CollectorConfig(
    enable_validation=True,
    enable_sanitization=True,
    batch_size=100
)
collector = MetricsCollector(config=config)
await collector.initialize()

# Collect metrics
metrics_data = {
    "cpu_usage": 75.5,
    "memory_usage": {"value": 80.2, "type": "gauge"},
    "request_count": {"value": 100, "type": "counter", "tags": {"endpoint": "/api/v1"}}
}

results = await collector.collect_metrics("web_service", metrics_data)
print(f"Added: {results['added']}, Rejected: {results['rejected']}")
```

### MetricsBuffer
High-performance ring buffer for temporary metric storage.

**Key Features:**
- Configurable size limits and overflow handling
- Backpressure mechanisms for high-load scenarios
- Automatic flushing based on time and size thresholds
- Thread-safe operations with optimized locking
- Memory usage tracking and optimization

**Configuration:**
```python
from core.metrics_buffer import BufferConfig

config = BufferConfig(
    max_size=10000,              # Maximum entries
    flush_interval=30.0,         # Seconds between flushes
    batch_size=100,              # Entries per flush batch
    backpressure_threshold=0.8,  # Trigger backpressure at 80%
    drop_oldest_on_overflow=True # Drop old entries when full
)
```

### MetricsStorage
Multi-tier storage system with automatic data lifecycle management.

**Storage Tiers:**
- **Hot Storage**: Recent metrics (last 24 hours) in memory for fast access
- **Warm Storage**: Recent metrics (last 30 days) in SQLite database
- **Cold Storage**: Historical metrics (>30 days) in compressed files

**Key Features:**
- Automatic data tier transitions based on age
- Compression for cold storage to save space
- Indexing for efficient queries
- Retention policies with automatic cleanup
- Concurrent I/O operations with thread pool

### MetricsAggregator
Real-time statistical analysis and aggregation engine.

**Analytics Capabilities:**
- Statistical summaries (mean, median, percentiles, std dev)
- Moving averages and rate of change calculations
- Anomaly detection and outlier identification
- Cross-service correlation analysis
- Real-time threshold monitoring

**Example Usage:**
```python
# Get metric summary
summary = await collector.get_metric_summary(
    service_name="web_service",
    metric_name="response_time",
    start_time=datetime.utcnow() - timedelta(hours=1)
)

print(f"Mean: {summary.mean}, P95: {summary.percentiles['95']}")

# Detect anomalies
anomalies = await aggregator.detect_anomalies(
    service_name="web_service",
    metric_name="cpu_usage",
    lookback_hours=24
)
```

### QueryEngine
Advanced querying system with filtering, pagination, and caching.

**Query Capabilities:**
- Time range filtering
- Service and metric name filtering
- Tag-based filtering
- Statistical aggregation
- Result pagination
- Query result caching

**Example Queries:**
```python
from core.metrics_query_engine import QueryRequest, QueryFilter

# Complex query with filters
request = QueryRequest(
    service_name="web_service",
    metric_name="response_time",
    start_time=datetime.utcnow() - timedelta(hours=1),
    filters=[
        QueryFilter(field="tags.endpoint", operator="equals", value="/api/v1"),
        QueryFilter(field="value", operator="greater_than", value=100)
    ],
    limit=100,
    sort_order=SortOrder.DESC
)

response = await query_engine.execute_query(request)
```

## Data Models

### MetricEntry
Core data structure for individual metrics.

```python
@dataclass
class MetricEntry:
    service_name: str           # Source service
    metric_name: str           # Metric identifier
    value: Union[float, int, str]  # Metric value
    timestamp: datetime        # When metric was recorded
    metric_type: MetricType    # GAUGE, COUNTER, TIMER, etc.
    tags: Dict[str, str]       # Key-value metadata
    metadata: Dict[str, Any]   # Additional context
```

**Supported Metric Types:**
- `GAUGE`: Point-in-time values (CPU usage, memory usage)
- `COUNTER`: Monotonically increasing values (request count, error count)
- `TIMER`: Duration measurements (response time, processing time)
- `HISTOGRAM`: Distribution of values
- `SUMMARY`: Statistical summaries

### MetricSummary
Statistical summary of metrics over time periods.

```python
@dataclass
class MetricSummary:
    service_name: str
    metric_name: str
    time_range: Tuple[datetime, datetime]
    count: int
    mean: float
    median: float
    std_dev: float
    percentiles: Dict[str, float]  # P50, P90, P95, P99
    min_value: float
    max_value: float
```

## Storage Architecture

### Data Lifecycle Management

```mermaid
graph LR
    COLLECT[New Metrics] --> HOT[Hot Storage<br/>In-Memory<br/>0-24 hours]
    HOT --> WARM[Warm Storage<br/>SQLite DB<br/>1-30 days]
    WARM --> COLD[Cold Storage<br/>Compressed Files<br/>30+ days]
    COLD --> DELETE[Automatic Cleanup<br/>After Retention Period]
```

### Storage Configuration
```yaml
storage:
  hot_retention_hours: 24      # Keep in memory for 24 hours
  warm_retention_days: 30      # Keep in database for 30 days
  cold_retention_days: 365     # Keep compressed for 1 year
  compression_enabled: true    # Enable compression for cold storage
  partition_strategy: "daily"  # Partition by day
```

### Indexing Strategy
- **Service Index**: Fast lookup by service name
- **Metric Index**: Efficient metric name queries
- **Time Index**: Optimized time range queries
- **Tag Index**: Quick tag-based filtering
- **Composite Index**: Multi-field query optimization

## Query System

### Query Types

#### Basic Queries
```python
# Get all metrics for a service
entries = await collector.get_metrics(service_name="web_service")

# Get specific metric with time range
entries = await collector.get_metrics(
    service_name="web_service",
    metric_name="cpu_usage",
    start_time=datetime.utcnow() - timedelta(hours=1),
    limit=100
)
```

#### Advanced Queries
```python
# Query with complex filters
request = QueryRequest(
    service_name="web_service",
    filters=[
        QueryFilter("tags.environment", "equals", "production"),
        QueryFilter("value", "greater_than", 80.0)
    ],
    aggregation=AggregationType.MEAN,
    group_by=["tags.instance"],
    limit=50
)

response = await query_engine.execute_query(request)
```

#### Search Functionality
```python
# Search across all metrics
results = await query_engine.search_metrics(
    query="cpu",
    limit=20,
    include_tags=True
)
```

### Query Optimization
- **Result Caching**: Automatic caching of query results with TTL
- **Index Usage**: Intelligent index selection for optimal performance
- **Query Planning**: Cost-based query optimization
- **Parallel Processing**: Concurrent execution for complex queries

## Analytics and Insights

### Statistical Analysis
The system provides comprehensive statistical analysis:

```python
# Get detailed statistics
stats = await aggregator.get_metric_statistics(
    service_name="web_service",
    metric_name="response_time",
    time_window=timedelta(hours=1)
)

print(f"Mean: {stats.mean}")
print(f"P95: {stats.percentiles['95']}")
print(f"Anomalies: {len(stats.anomalies)}")
```

### Anomaly Detection
Advanced anomaly detection using statistical methods:

- **Z-Score Analysis**: Identify values outside normal distribution
- **Moving Average Deviation**: Detect sudden changes in trends
- **Seasonal Pattern Recognition**: Account for cyclical behaviors
- **Threshold Monitoring**: Alert on configurable thresholds

### Trend Analysis
```python
# Analyze trends over time
analysis = await collector.analyze_trends(
    service_name="web_service",
    metric_name="cpu_usage",
    lookback_hours=24
)

print(f"Trend direction: {analysis['trend_direction']}")
print(f"Anomaly count: {analysis['anomaly_count']}")
```

### Predictive Insights
- **Trend Prediction**: Forecast future metric values
- **Capacity Planning**: Predict resource requirements
- **Failure Prediction**: Early warning system for potential issues
- **Performance Optimization**: Identify optimization opportunities

## Error Handling

### Comprehensive Error Management
The system includes robust error handling with:

- **Circuit Breakers**: Prevent cascade failures
- **Retry Logic**: Exponential backoff for transient failures
- **Graceful Degradation**: Continue operation with reduced functionality
- **Error Classification**: Structured error categorization
- **Recovery Strategies**: Automatic error recovery

### Error Types
```python
class MetricsErrorType(Enum):
    COLLECTION_ERROR = "collection_error"
    STORAGE_ERROR = "storage_error"
    BUFFER_ERROR = "buffer_error"
    VALIDATION_ERROR = "validation_error"
    QUERY_ERROR = "query_error"
    AGGREGATION_ERROR = "aggregation_error"
    NETWORK_ERROR = "network_error"
    TIMEOUT_ERROR = "timeout_error"
```

### Error Recovery
```python
# Automatic retry with backoff
await error_handler.retry_with_backoff(
    func=storage.store_entries,
    config=RetryConfig(max_attempts=3, base_delay=1.0),
    error_type=MetricsErrorType.STORAGE_ERROR,
    component="storage",
    operation="store_entries"
)
```

## Performance Optimizations

### High-Performance Features
- **Asynchronous Processing**: Non-blocking operations throughout
- **Connection Pooling**: Efficient database connection management
- **Intelligent Caching**: Multi-level caching with TTL management
- **Batch Processing**: Optimized batch operations for high throughput
- **Memory Management**: Efficient memory usage with periodic cleanup

### Benchmarks
Typical performance characteristics:
- **Collection Rate**: 10,000+ metrics/second
- **Query Response**: <100ms for most queries
- **Storage Efficiency**: 70%+ compression ratio for cold storage
- **Memory Usage**: <100MB for 1M metrics in hot storage

### Optimization Techniques
```python
# Batch collection for high throughput
entries = [create_metric_entry(...) for _ in range(1000)]
results = buffer.add_entries(entries)

# Efficient querying with pagination
request = QueryRequest(limit=100, offset=0)
while True:
    response = await query_engine.execute_query(request)
    if not response.entries:
        break
    process_entries(response.entries)
    request.offset += 100
```

## API Reference

### REST API Endpoints

#### Collection Endpoints
```http
POST /api/v1/metrics/collect/{service_name}
Content-Type: application/json

{
    "cpu_usage": 75.5,
    "memory_usage": {"value": 80.2, "type": "gauge"},
    "request_count": {"value": 100, "type": "counter"}
}
```

#### Query Endpoints
```http
GET /api/v1/metrics/{service_name}?start_time=2024-01-01T00:00:00Z&limit=100
GET /api/v1/metrics/{service_name}/{metric_name}/summary
GET /api/v1/metrics/search?q=cpu&limit=20
```

#### Analytics Endpoints
```http
GET /api/v1/metrics/{service_name}/{metric_name}/trends?lookback_hours=24
GET /api/v1/metrics/{service_name}/{metric_name}/anomalies
GET /api/v1/metrics/aggregated?services=web,api&type=mean
```

#### Health and Status
```http
GET /api/v1/metrics/health
GET /api/v1/metrics/stats
GET /api/v1/metrics/buffer/status
```

### Python API

#### Basic Usage
```python
from core.metrics_collector import MetricsCollector

collector = MetricsCollector()
await collector.initialize()

# Collect single metric
success = await collector.collect_single_metric(
    service_name="web_service",
    metric_name="response_time",
    value=150.5,
    metric_type=MetricType.TIMER
)

# Get metrics
entries = await collector.get_metrics(
    service_name="web_service",
    start_time=datetime.utcnow() - timedelta(hours=1)
)
```

#### Advanced Usage
```python
# Custom configuration
config = CollectorConfig(
    buffer_config=BufferConfig(max_size=50000),
    storage_config=StorageConfig(hot_retention_hours=48),
    enable_real_time_processing=True
)

collector = MetricsCollector(config=config)

# Batch collection
metrics_data = {
    "metric1": {"value": 100, "tags": {"env": "prod"}},
    "metric2": {"value": 200, "type": "counter"}
}
results = await collector.collect_metrics("service", metrics_data)
```

## Configuration

### Collector Configuration
```python
@dataclass
class CollectorConfig:
    buffer_config: BufferConfig = None
    storage_config: StorageConfig = None
    aggregator_config: AggregatorConfig = None
    enable_real_time_processing: bool = True
    enable_validation: bool = True
    enable_sanitization: bool = True
    batch_size: int = 100
    flush_interval_seconds: int = 30
```

### Environment Variables
```bash
# Metrics Collection Settings
METRICS_BUFFER_SIZE=10000
METRICS_FLUSH_INTERVAL=30
METRICS_STORAGE_PATH=/data/metrics
METRICS_HOT_RETENTION_HOURS=24
METRICS_WARM_RETENTION_DAYS=30
METRICS_COLD_RETENTION_DAYS=365

# Performance Settings
METRICS_ENABLE_COMPRESSION=true
METRICS_BATCH_SIZE=100
METRICS_CONNECTION_POOL_SIZE=10
METRICS_CACHE_TTL_SECONDS=300
```

### YAML Configuration
```yaml
metrics_collection:
  collector:
    enable_validation: true
    enable_sanitization: true
    batch_size: 100
    
  buffer:
    max_size: 10000
    flush_interval: 30.0
    backpressure_threshold: 0.8
    
  storage:
    hot_retention_hours: 24
    warm_retention_days: 30
    cold_retention_days: 365
    compression_enabled: true
    
  aggregator:
    window_size_minutes: 5
    update_interval_seconds: 10
    enable_anomaly_detection: true
```

## Monitoring and Observability

### System Metrics
The metrics collection system exports its own performance metrics:

```python
# Get collector statistics
stats = collector.get_collector_stats()
print(f"Total collected: {stats['total_metrics_collected']}")
print(f"Collection errors: {stats['collection_errors']}")
print(f"Buffer fill: {stats['buffer_stats']['fill_percentage']}%")
```

### Health Monitoring
```python
# Check system health
health = await collector.get_health_status()
print(f"Status: {health['status']}")
print(f"Components: {health['components']}")
```

### Performance Monitoring
- **Collection Rate**: Metrics collected per second
- **Processing Latency**: Time from collection to storage
- **Query Performance**: Query execution times
- **Storage Efficiency**: Storage utilization and compression ratios
- **Error Rates**: Error frequency by type and component

### Alerting Integration
```python
# Configure alerts
alert_config = {
    "collection_errors": {"threshold": 10, "window": "5m"},
    "buffer_full": {"threshold": 90, "window": "1m"},
    "query_latency": {"threshold": 1000, "window": "5m"}
}
```

## Best Practices

### Collection Best Practices
1. **Use appropriate metric types** for different data
2. **Include relevant tags** for filtering and grouping
3. **Avoid high-cardinality tags** that create too many unique series
4. **Batch metrics** when collecting many at once
5. **Handle collection errors** gracefully in your services

### Query Best Practices
1. **Use time ranges** to limit query scope
2. **Leverage indexes** by filtering on indexed fields
3. **Use pagination** for large result sets
4. **Cache frequently used queries**
5. **Monitor query performance** and optimize slow queries

### Storage Best Practices
1. **Configure appropriate retention periods** for your use case
2. **Monitor storage usage** and adjust retention as needed
3. **Use compression** for long-term storage
4. **Regular cleanup** of expired data
5. **Backup critical metrics** for disaster recovery

---

The AURA Metrics Collection System provides a comprehensive, high-performance solution for monitoring and analyzing system metrics. With its advanced features and robust architecture, it enables deep insights into system behavior and performance optimization opportunities.

*Last updated: 2025-01-28*