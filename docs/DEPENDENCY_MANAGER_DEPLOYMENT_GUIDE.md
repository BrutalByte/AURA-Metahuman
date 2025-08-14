# AURA Dependency Manager - Deployment Guide

## Overview

This guide provides comprehensive instructions for deploying the AURA Dependency Manager Enhancements in different environments. The deployment process includes configuration setup, database migration, feature toggles, and validation.

## Prerequisites

### System Requirements

- **Python**: 3.10 or higher
- **Memory**: Minimum 2GB RAM, recommended 4GB+
- **Storage**: Minimum 1GB free space for data and logs
- **Network**: Access to other AURA services (health monitoring, metrics collector)

### Dependencies

- FastAPI and related web framework dependencies
- PyYAML for configuration management
- Requests for HTTP client functionality
- Other dependencies listed in `requirements.txt`

### Environment Setup

1. **Virtual Environment** (recommended):
```bash
python -m venv .venv_aura
source .venv_aura/bin/activate  # Linux/macOS
.venv_aura\Scripts\activate.bat  # Windows
```

2. **Project Structure**:
```
AURA/
├── config/
│   ├── dependency_manager_config_template.yaml
│   └── dependency_manager_config.yaml (created during deployment)
├── scripts/
│   └── deploy_dependency_manager.py
├── services/
│   └── health_monitoring_service/
├── data/
│   └── dependency_manager/ (created during deployment)
├── backups/
│   └── dependency_manager/ (created during deployment)
└── logs/ (created during deployment)
```

## Configuration

### Configuration File

The deployment process uses `config/dependency_manager_config.yaml`. If this file doesn't exist, it will be created from the template during deployment.

### Environment-Specific Configuration

The configuration supports environment-specific overrides:

- **Development**: Debug enabled, all features enabled, relaxed security
- **Staging**: Production-like settings with some features disabled for testing
- **Production**: All security features enabled, optimized performance settings

### Environment Variables

Configuration can be overridden using environment variables with the `DEPENDENCY_MANAGER_` prefix:

```bash
# Override service port
export DEPENDENCY_MANAGER_SERVICE_PORT=8099

# Enable debug mode
export DEPENDENCY_MANAGER_SERVICE_DEBUG=true

# Configure database directory
export DEPENDENCY_MANAGER_DATABASE_DATA_DIRECTORY="/custom/data/path"
```

### Feature Toggles

Features can be enabled/disabled for gradual rollout:

- `visualization_enabled`: Dependency graph visualization
- `prediction_enabled`: Failure prediction engine
- `simulation_enabled`: Failure simulation capabilities
- `adaptive_learning_enabled`: Machine learning suggestions
- `suggestion_system_enabled`: Dependency suggestions
- `real_time_updates_enabled`: WebSocket real-time updates

## Deployment Process

### Quick Deployment

For a standard production deployment:

```bash
# Navigate to project root
cd /path/to/AURA

# Run deployment script
python scripts/deploy_dependency_manager.py --environment production
```

### Step-by-Step Deployment

#### 1. Configuration Validation

First, validate your configuration:

```bash
python scripts/deploy_dependency_manager.py --validate-only --environment production
```

This will check for:
- Required configuration sections
- Valid port numbers and paths
- Production security requirements
- Environment-specific settings

#### 2. Backup Existing Data

The deployment script automatically creates backups, but you can also create manual backups:

```bash
# Manual backup
cp -r data/dependency_manager backups/dependency_manager/manual_backup_$(date +%Y%m%d_%H%M%S)
```

#### 3. Deploy to Environment

```bash
# Development deployment
python scripts/deploy_dependency_manager.py --environment development

# Staging deployment  
python scripts/deploy_dependency_manager.py --environment staging

# Production deployment
python scripts/deploy_dependency_manager.py --environment production
```

#### 4. Verify Deployment

After deployment, verify the service is running:

```bash
# Check health endpoint
curl http://localhost:8097/health

# Check API endpoints
curl http://localhost:8097/api/v1/dependencies/graph

# Check feature availability
curl http://localhost:8097/api/v1/dependencies/predictions
```

## Environment-Specific Deployments

### Development Environment

**Characteristics:**
- Debug mode enabled
- All features enabled
- Relaxed security settings
- Auto-reload enabled
- Development endpoints available

**Deployment:**
```bash
python scripts/deploy_dependency_manager.py --environment development
```

**Configuration highlights:**
```yaml
service:
  debug: true
  port: 8097

api:
  authentication:
    enabled: false

development:
  auto_reload: true
  dev_endpoints:
    enabled: true

logging:
  level: "DEBUG"
```

### Staging Environment

**Characteristics:**
- Production-like settings
- Some features disabled for testing
- Authentication enabled
- Structured logging

**Deployment:**
```bash
python scripts/deploy_dependency_manager.py --environment staging
```

**Configuration highlights:**
```yaml
service:
  debug: false

api:
  authentication:
    enabled: true

service:
  features:
    simulation_enabled: false
    suggestion_system_enabled: false

logging:
  level: "INFO"
```

### Production Environment

**Characteristics:**
- All security features enabled
- Optimized performance settings
- Comprehensive monitoring
- Audit logging enabled

**Deployment:**
```bash
python scripts/deploy_dependency_manager.py --environment production
```

**Configuration highlights:**
```yaml
service:
  debug: false

api:
  authentication:
    enabled: true
  rate_limiting:
    enabled: true

security:
  encryption:
    enabled: true
  access_control:
    enabled: true
  audit:
    enabled: true

logging:
  level: "WARNING"
  structured:
    enabled: true
```

## Database Migration

### Initial Setup

The deployment script automatically creates the initial database structure:

```json
{
  "dependency_relations": [],
  "config": {
    "cascade_threshold": 0.7,
    "max_parallel_recoveries": 3,
    "dependency_timeout": 30.0
  },
  "metadata": {
    "version": "1.0.0",
    "created_at": "2024-01-20T14:30:00Z",
    "last_updated": "2024-01-20T14:30:00Z"
  }
}
```

### Data Files Created

- `dependency_relations.json`: Core dependency data
- `predictions.json`: Failure predictions
- `simulations.json`: Simulation results
- `suggestions.json`: Learning suggestions
- `metrics.json`: Performance metrics

### Migration Scripts

For future schema changes, create migration scripts in `scripts/migrations/`:

```python
# scripts/migrations/001_add_confidence_levels.py
def migrate_up(data_dir):
    """Add confidence levels to existing relations."""
    # Migration logic here
    pass

def migrate_down(data_dir):
    """Rollback confidence levels."""
    # Rollback logic here
    pass
```

## Monitoring and Validation

### Health Checks

The service provides comprehensive health checks:

```bash
# Basic health check
curl http://localhost:8097/health

# Detailed health information
curl http://localhost:8097/health/detailed
```

**Response format:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-20T14:30:00Z",
  "version": "1.0.0",
  "components": {
    "database": "healthy",
    "prediction_engine": "healthy",
    "simulation_engine": "healthy",
    "learning_module": "healthy"
  },
  "metrics": {
    "uptime_seconds": 3600,
    "total_dependencies": 25,
    "active_predictions": 2,
    "simulation_count": 10
  }
}
```

### Log Monitoring

Monitor deployment and runtime logs:

```bash
# Deployment logs
tail -f logs/dependency_manager.log

# Audit logs (production)
tail -f logs/dependency_manager_audit.log

# Error logs
grep ERROR logs/dependency_manager.log
```

### Performance Monitoring

Key metrics to monitor:

- **API Response Times**: Should be < 500ms for most endpoints
- **Memory Usage**: Monitor for memory leaks
- **Prediction Accuracy**: Track prediction success rates
- **Simulation Performance**: Monitor execution times

## Rollback Procedures

### Automatic Rollback

If deployment fails, the script provides rollback capabilities:

```bash
# Rollback to latest backup
python scripts/deploy_dependency_manager.py --rollback latest

# Rollback to specific backup
python scripts/deploy_dependency_manager.py --rollback /path/to/backup
```

### Manual Rollback

1. **Stop the service**:
```bash
# If running as systemd service
sudo systemctl stop dependency-manager

# If running directly
pkill -f "dependency_manager"
```

2. **Restore data**:
```bash
# Remove current data
rm -rf data/dependency_manager

# Restore from backup
cp -r backups/dependency_manager/dependency_manager_backup_YYYYMMDD_HHMMSS data/dependency_manager
```

3. **Restore configuration**:
```bash
# Restore previous config if needed
cp config/dependency_manager_config.yaml.backup config/dependency_manager_config.yaml
```

4. **Restart service**:
```bash
# Restart with previous version
python services/health_monitoring_service/main.py
```

## Troubleshooting

### Common Issues

#### 1. Port Already in Use

**Error**: `Address already in use`

**Solution**:
```bash
# Find process using the port
lsof -i :8097

# Kill the process
kill -9 <PID>

# Or change port in configuration
export DEPENDENCY_MANAGER_SERVICE_PORT=8098
```

#### 2. Permission Denied

**Error**: `Permission denied` when creating directories

**Solution**:
```bash
# Ensure proper permissions
sudo chown -R $USER:$USER /path/to/AURA
chmod -R 755 /path/to/AURA

# Or run with appropriate user
sudo -u aura python scripts/deploy_dependency_manager.py
```

#### 3. Configuration Validation Errors

**Error**: Configuration validation failures

**Solution**:
1. Check the configuration file syntax
2. Verify all required sections are present
3. Ensure environment-specific settings are correct
4. Use the validation command:
```bash
python scripts/deploy_dependency_manager.py --validate-only
```

#### 4. Database Connection Issues

**Error**: Cannot access database files

**Solution**:
```bash
# Check directory permissions
ls -la data/dependency_manager/

# Ensure data directory exists
mkdir -p data/dependency_manager

# Check disk space
df -h
```

#### 5. Service Dependencies

**Error**: Cannot connect to health monitoring service

**Solution**:
1. Verify health monitoring service is running
2. Check network connectivity
3. Update service URLs in configuration
4. Temporarily disable integration for testing

### Debug Mode

Enable debug mode for troubleshooting:

```bash
export DEPENDENCY_MANAGER_SERVICE_DEBUG=true
python scripts/deploy_dependency_manager.py --environment development
```

Debug mode provides:
- Detailed error messages
- Request/response logging
- Development endpoints
- Auto-reload on code changes

### Log Analysis

Analyze logs for issues:

```bash
# Check for errors
grep -i error logs/dependency_manager.log

# Check for warnings
grep -i warning logs/dependency_manager.log

# Monitor real-time logs
tail -f logs/dependency_manager.log | grep -E "(ERROR|WARNING|CRITICAL)"
```

## Production Considerations

### Security

1. **Authentication**: Always enable authentication in production
2. **Encryption**: Enable data encryption for sensitive environments
3. **Access Control**: Configure role-based access control
4. **Audit Logging**: Enable comprehensive audit logging
5. **Network Security**: Use HTTPS and restrict network access

### Performance

1. **Resource Allocation**: Allocate sufficient CPU and memory
2. **Caching**: Enable caching for better performance
3. **Rate Limiting**: Configure appropriate rate limits
4. **Connection Pooling**: Use connection pooling for database operations

### Monitoring

1. **Health Checks**: Set up automated health monitoring
2. **Metrics Collection**: Enable comprehensive metrics
3. **Alerting**: Configure alerts for critical issues
4. **Log Aggregation**: Use centralized logging systems

### Backup and Recovery

1. **Automated Backups**: Schedule regular backups
2. **Backup Retention**: Configure appropriate retention policies
3. **Recovery Testing**: Regularly test recovery procedures
4. **Disaster Recovery**: Plan for disaster recovery scenarios

## Integration with AURA Services

### Health Monitoring Service

The dependency manager integrates with the health monitoring service:

```yaml
integration:
  health_monitoring:
    enabled: true
    url: "http://localhost:8096"
    timeout_seconds: 10
    retry_attempts: 3
```

### Metrics Collector

Integration with metrics collection:

```yaml
integration:
  metrics_collector:
    enabled: true
    url: "http://localhost:8095"
    timeout_seconds: 5
```

### WebSocket Integration

Real-time updates via WebSocket:

```yaml
integration:
  websocket:
    enabled: true
    port: 8098
    max_connections: 100
    heartbeat_interval_seconds: 30
```

## Maintenance

### Regular Maintenance Tasks

1. **Log Rotation**: Ensure logs are rotated regularly
2. **Data Cleanup**: Clean up old simulation results and predictions
3. **Backup Verification**: Verify backup integrity
4. **Performance Monitoring**: Monitor system performance
5. **Security Updates**: Keep dependencies updated

### Scheduled Tasks

Set up cron jobs for maintenance:

```bash
# Daily backup cleanup (keep 30 days)
0 2 * * * find /path/to/AURA/backups/dependency_manager -name "dependency_manager_backup_*" -mtime +30 -delete

# Weekly log rotation
0 3 * * 0 logrotate /path/to/AURA/config/logrotate.conf

# Monthly performance report
0 4 1 * * python /path/to/AURA/scripts/generate_performance_report.py
```

## Support and Documentation

### Additional Resources

- **API Documentation**: Available at `/docs` endpoint when service is running
- **Developer Guide**: `docs/DEPENDENCY_MANAGER_DEVELOPER_GUIDE.md`
- **API Reference**: `docs/DEPENDENCY_MANAGER_API_REFERENCE.md`
- **Configuration Reference**: `config/dependency_manager_config_template.yaml`

### Getting Help

1. **Check Logs**: Always check logs first for error details
2. **Validate Configuration**: Use the validation command
3. **Review Documentation**: Check relevant documentation sections
4. **Test in Development**: Reproduce issues in development environment
5. **Contact Support**: Reach out to the development team with detailed error information

This deployment guide provides comprehensive instructions for successfully deploying the AURA Dependency Manager Enhancements in any environment. Follow the appropriate sections based on your deployment needs and environment requirements.