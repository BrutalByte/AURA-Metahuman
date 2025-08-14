# AURA Dependency Manager Enhancements - Deployment Instructions

## Overview

This document provides step-by-step instructions for deploying the enhanced Dependency Manager system in AURA. The deployment includes database migrations, configuration updates, and feature rollout.

## Prerequisites

### System Requirements

- **Operating System**: Linux (Ubuntu 20.04+), macOS 10.15+, or Windows 10+
- **Python**: 3.10 or higher
- **Node.js**: 16.0 or higher
- **Docker**: 20.10 or higher
- **Docker Compose**: 1.29 or higher

### Required Services

- **Neo4j**: 4.4+ (for dependency graph storage)
- **Redis**: 6.0+ (for caching)
- **Prometheus**: 2.30+ (for metrics collection)

### Environment Variables

Set the following environment variables before deployment:

```bash
# Database Configuration
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="your-secure-password"

# Service Configuration
export HEALTH_MONITORING_SERVICE_URL="http://localhost:8097"
export REDIS_URL="redis://localhost:6379/0"
export METRICS_ENDPOINT="http://localhost:9090"

# Security (Production Only)
export JWT_SECRET="your-jwt-secret-key"
export SMTP_PASSWORD="your-smtp-password"
export SLACK_WEBHOOK_URL="your-slack-webhook-url"
```

## Deployment Methods

### Method 1: Automated Deployment (Recommended)

Use the provided deployment script for a fully automated deployment:

```bash
# Clone the repository
git clone <repository-url>
cd aura

# Make the deployment script executable
chmod +x scripts/deploy_dependency_enhancements.sh

# Run deployment for production
./scripts/deploy_dependency_enhancements.sh --env production

# Or for staging
./scripts/deploy_dependency_enhancements.sh --env staging

# Or for development
./scripts/deploy_dependency_enhancements.sh --env development
```

#### Deployment Script Options

```bash
# Perform a dry run (no actual changes)
./scripts/deploy_dependency_enhancements.sh --dry-run

# Skip backup creation
./scripts/deploy_dependency_enhancements.sh --skip-backup

# Skip test execution
./scripts/deploy_dependency_enhancements.sh --skip-tests

# Combine options
./scripts/deploy_dependency_enhancements.sh --env staging --dry-run --skip-tests
```

### Method 2: Manual Deployment

For more control over the deployment process, follow these manual steps:

#### Step 1: Environment Setup

```bash
# Create Python virtual environment
python3 -m venv .venv_aura
source .venv_aura/bin/activate  # Linux/macOS
# or
.venv_aura\Scripts\activate.bat  # Windows

# Install Python dependencies
pip install -r requirements-desktop.txt
pip install scikit-learn numpy pandas matplotlib seaborn plotly
```

#### Step 2: Frontend Setup

```bash
# Navigate to web UI directory
cd aura_web_ui

# Install Node.js dependencies
npm ci

# Build the frontend
npm run build

# Return to project root
cd ..
```

#### Step 3: Database Migration

```bash
# Run database migrations
python3 scripts/migrations/001_create_enhanced_dependency_schema.py

# Verify migration
python3 -c "
from neo4j import GraphDatabase
driver = GraphDatabase.driver('$NEO4J_URI', auth=('$NEO4J_USER', '$NEO4J_PASSWORD'))
with driver.session() as session:
    result = session.run('MATCH (m:Migration) RETURN m.version ORDER BY m.version')
    for record in result:
        print(f'Migration {record[\"m.version\"]} applied')
driver.close()
"
```

#### Step 4: Configuration Deployment

```bash
# Copy enhanced configuration
cp config/dependency_manager_enhanced.yaml config/dependency_manager.yaml

# Validate configuration
python3 -c "
import yaml
with open('config/dependency_manager.yaml', 'r') as f:
    config = yaml.safe_load(f)
print('Configuration validation passed')
"
```

#### Step 5: Service Startup

```bash
# Start infrastructure services
docker-compose up -d neo4j redis prometheus

# Wait for services to be ready
sleep 30

# Start AURA services
docker-compose up -d

# Verify services are running
docker-compose ps
```

#### Step 6: Health Verification

```bash
# Run health checks
python3 scripts/health_check.py --comprehensive

# Test API endpoints
curl -f "${HEALTH_MONITORING_SERVICE_URL}/health"
curl -f "${HEALTH_MONITORING_SERVICE_URL}/api/v1/dependencies/graph"
```

## Environment-Specific Deployment

### Development Environment

```bash
# Set environment
export DEPLOYMENT_ENV=development

# Load development configuration
source config/environments/development.env

# Deploy with development settings
./scripts/deploy_dependency_enhancements.sh --env development
```

**Development Features:**
- Debug logging enabled
- Authentication disabled
- All experimental features enabled
- Hot reload enabled
- Test data generation enabled

### Staging Environment

```bash
# Set environment
export DEPLOYMENT_ENV=staging

# Load staging configuration
source config/environments/staging.env

# Deploy with staging settings
./scripts/deploy_dependency_enhancements.sh --env staging
```

**Staging Features:**
- Production-like configuration
- A/B testing enabled
- Some experimental features enabled
- Enhanced monitoring
- Automated testing

### Production Environment

```bash
# Set environment
export DEPLOYMENT_ENV=production

# Load production configuration
source config/environments/production.env

# Deploy with production settings
./scripts/deploy_dependency_enhancements.sh --env production
```

**Production Features:**
- Enhanced security
- Comprehensive monitoring
- Automated backups
- Disaster recovery
- Performance optimization

## Feature Rollout Strategy

The deployment uses feature toggles to enable gradual rollout:

### Phase 1: Core Features (100% rollout)
- Enhanced dependency visualization
- Dynamic dependency configuration
- Basic failure prediction
- Basic simulation capabilities

### Phase 2: Advanced Features (Gradual rollout)
- Real-time prediction updates (75% rollout)
- Advanced simulation scenarios (80% rollout)
- Dependency suggestions (90% rollout)

### Phase 3: Experimental Features (Limited rollout)
- AI-powered insights (Development only)
- Natural language queries (Development only)
- Advanced ML models (Development only)

### Enabling/Disabling Features

Edit `config/feature_toggles.yaml` to control feature rollout:

```yaml
# Enable a feature for all users
enhanced_visualization:
  enabled: true
  rollout_percentage: 100

# Gradual rollout
realtime_predictions:
  enabled: true
  rollout_percentage: 50

# Disable a feature
experimental_feature:
  enabled: false
  rollout_percentage: 0
```

## Post-Deployment Tasks

### 1. Verify Deployment

```bash
# Check service health
curl "${HEALTH_MONITORING_SERVICE_URL}/health"

# Verify database schema
python3 -c "
from neo4j import GraphDatabase
driver = GraphDatabase.driver('$NEO4J_URI', auth=('$NEO4J_USER', '$NEO4J_PASSWORD'))
with driver.session() as session:
    result = session.run('MATCH (s:Service) RETURN count(s) as service_count')
    print(f'Services in database: {result.single()[\"service_count\"]}')
driver.close()
"

# Test frontend
curl -f "${FRONTEND_URL}"
```

### 2. Initialize Prediction Models

```bash
# Train initial prediction models (requires historical data)
python3 -c "
import asyncio
from services.health_monitoring.prediction_engine import PredictiveAnalysisEngine
from services.health_monitoring.dependency_manager import DependencyManager

async def train_models():
    dependency_manager = DependencyManager()
    prediction_engine = PredictiveAnalysisEngine(dependency_manager)
    await prediction_engine.train_prediction_models(historical_days=30)
    print('Prediction models trained successfully')

asyncio.run(train_models())
"
```

### 3. Configure Monitoring

```bash
# Set up Prometheus scraping
# Add to prometheus.yml:
# - job_name: 'aura-dependency-manager'
#   static_configs:
#     - targets: ['localhost:8098']

# Restart Prometheus
docker-compose restart prometheus
```

### 4. Set Up Alerting

Configure alerting rules in `config/dependency_manager.yaml`:

```yaml
monitoring:
  alerts:
    enabled: true
    channels:
      email:
        enabled: true
        to_addresses: ["admin@company.com"]
      slack:
        enabled: true
        webhook_url: "${SLACK_WEBHOOK_URL}"
```

### 5. Create Backup Schedule

```bash
# Add to crontab for automated backups
crontab -e

# Add the following line for daily backups at 2 AM
0 2 * * * /path/to/aura/scripts/backup_database.sh
```

## Rollback Procedures

### Automatic Rollback

If deployment fails, the script will automatically attempt rollback:

```bash
# The deployment script includes automatic rollback on failure
# Backup location will be displayed in the logs
```

### Manual Rollback

If manual rollback is needed:

```bash
# Stop services
docker-compose down

# Restore configuration from backup
cp /path/to/backup/config/* config/

# Restore database (if needed)
# This requires manual intervention with Neo4j admin tools

# Restart services
docker-compose up -d

# Verify rollback
python3 scripts/health_check.py
```

### Database Rollback

```bash
# Run migration rollback
python3 scripts/migrations/001_create_enhanced_dependency_schema.py down

# Verify rollback
python3 -c "
from neo4j import GraphDatabase
driver = GraphDatabase.driver('$NEO4J_URI', auth=('$NEO4J_USER', '$NEO4J_PASSWORD'))
with driver.session() as session:
    result = session.run('MATCH (m:Migration {version: \"001\"}) RETURN count(m) as count')
    count = result.single()['count']
    if count == 0:
        print('Migration 001 successfully rolled back')
    else:
        print('Migration 001 rollback failed')
driver.close()
"
```

## Troubleshooting

### Common Issues

#### 1. Database Connection Failed

```bash
# Check Neo4j status
docker-compose logs neo4j

# Verify connection
python3 -c "
from neo4j import GraphDatabase
try:
    driver = GraphDatabase.driver('$NEO4J_URI', auth=('$NEO4J_USER', '$NEO4J_PASSWORD'))
    driver.verify_connectivity()
    print('Database connection successful')
    driver.close()
except Exception as e:
    print(f'Database connection failed: {e}')
"
```

#### 2. Frontend Build Failed

```bash
# Check Node.js version
node --version

# Clear npm cache
npm cache clean --force

# Reinstall dependencies
cd aura_web_ui
rm -rf node_modules package-lock.json
npm install
npm run build
```

#### 3. Migration Failed

```bash
# Check migration logs
python3 scripts/migrations/001_create_enhanced_dependency_schema.py 2>&1 | tee migration.log

# Verify database schema
python3 -c "
from neo4j import GraphDatabase
driver = GraphDatabase.driver('$NEO4J_URI', auth=('$NEO4J_USER', '$NEO4J_PASSWORD'))
with driver.session() as session:
    result = session.run('CALL db.schema.visualization()')
    print('Database schema verified')
driver.close()
"
```

#### 4. Service Health Check Failed

```bash
# Check service logs
docker-compose logs health-monitoring

# Verify service configuration
python3 -c "
import yaml
with open('config/dependency_manager.yaml', 'r') as f:
    config = yaml.safe_load(f)
    print(f'Health monitoring URL: {config.get(\"api\", {}).get(\"server\", {}).get(\"host\", \"unknown\")}')
"

# Test service endpoints manually
curl -v "${HEALTH_MONITORING_SERVICE_URL}/health"
```

### Performance Issues

#### 1. Slow Database Queries

```bash
# Check Neo4j query performance
# Connect to Neo4j browser at http://localhost:7474
# Run: CALL db.stats.retrieve('GRAPH COUNTS')

# Verify indexes are created
python3 -c "
from neo4j import GraphDatabase
driver = GraphDatabase.driver('$NEO4J_URI', auth=('$NEO4J_USER', '$NEO4J_PASSWORD'))
with driver.session() as session:
    result = session.run('CALL db.indexes()')
    for record in result:
        print(f'Index: {record[\"name\"]} - {record[\"state\"]}')
driver.close()
"
```

#### 2. High Memory Usage

```bash
# Check container memory usage
docker stats

# Adjust memory limits in docker-compose.yml
# Or in environment configuration files
```

#### 3. Slow Frontend Loading

```bash
# Check frontend bundle size
cd aura_web_ui
npm run analyze

# Optimize build
npm run build -- --analyze
```

## Monitoring and Maintenance

### Health Monitoring

```bash
# Set up automated health checks
crontab -e

# Add health check every 5 minutes
*/5 * * * * /path/to/aura/scripts/health_check.py --alert-on-failure
```

### Log Monitoring

```bash
# Monitor application logs
tail -f logs/dependency_manager.log

# Monitor Docker logs
docker-compose logs -f --tail=100
```

### Performance Monitoring

```bash
# Check Prometheus metrics
curl "${METRICS_ENDPOINT}/api/v1/query?query=up"

# Monitor system resources
htop
iostat -x 1
```

### Database Maintenance

```bash
# Regular database maintenance
python3 -c "
from neo4j import GraphDatabase
driver = GraphDatabase.driver('$NEO4J_URI', auth=('$NEO4J_USER', '$NEO4J_PASSWORD'))
with driver.session() as session:
    # Clean up old data
    session.run('MATCH (p:Prediction) WHERE p.prediction_time < datetime() - duration({days: 30}) DELETE p')
    print('Database maintenance completed')
driver.close()
"
```

## Security Considerations

### Production Security Checklist

- [ ] Change default passwords
- [ ] Enable SSL/TLS encryption
- [ ] Configure firewall rules
- [ ] Enable authentication
- [ ] Set up audit logging
- [ ] Configure rate limiting
- [ ] Implement input validation
- [ ] Set up monitoring alerts
- [ ] Regular security updates
- [ ] Backup encryption

### Security Configuration

```bash
# Generate secure JWT secret
export JWT_SECRET=$(openssl rand -base64 32)

# Set up SSL certificates
sudo certbot certonly --standalone -d your-domain.com

# Configure firewall
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

## Support and Documentation

### Additional Resources

- [Developer Guide](dependency-manager-enhancements-developer-guide.md)
- [API Reference](dependency-manager-api-reference.md)
- [Code Examples](dependency-manager-code-examples.md)
- [Architecture Documentation](../architecture.md)

### Getting Help

1. Check the troubleshooting section above
2. Review application logs
3. Consult the developer documentation
4. Create an issue in the GitHub repository
5. Contact the development team

### Reporting Issues

When reporting deployment issues, include:

- Environment details (OS, Python version, Node.js version)
- Deployment method used
- Error messages and logs
- Configuration files (sanitized)
- Steps to reproduce the issue

---

**Note**: This deployment guide assumes familiarity with Docker, Python, and basic system administration. For production deployments, consider involving your DevOps or infrastructure team.