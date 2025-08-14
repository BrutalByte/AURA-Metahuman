# AURA Migration Guide

This guide covers migrating between different versions of AURA, including data migration, configuration updates, and breaking changes.

## Table of Contents

- [Overview](#overview)
- [Migration Strategy](#migration-strategy)
- [Pre-Migration Checklist](#pre-migration-checklist)
- [Version-Specific Migrations](#version-specific-migrations)
- [Data Migration](#data-migration)
- [Configuration Migration](#configuration-migration)
- [Service Migration](#service-migration)
- [Rollback Procedures](#rollback-procedures)
- [Troubleshooting](#troubleshooting)

## Overview

AURA follows semantic versioning (SemVer) for releases:

- **Major versions** (e.g., 1.0.0 → 2.0.0): May include breaking changes
- **Minor versions** (e.g., 1.0.0 → 1.1.0): New features, backward compatible
- **Patch versions** (e.g., 1.0.0 → 1.0.1): Bug fixes, backward compatible

### Migration Types

| Migration Type | Risk Level | Downtime | Data Migration | Config Changes |
|----------------|------------|----------|----------------|----------------|
| **Patch** | Low | Minimal | Rare | None |
| **Minor** | Low-Medium | Short | Sometimes | Minor |
| **Major** | Medium-High | Planned | Likely | Significant |

## Migration Strategy

### General Approach

1. **Backup Everything**: Create complete system backup
2. **Test Migration**: Perform migration on test environment
3. **Plan Downtime**: Schedule maintenance window
4. **Execute Migration**: Follow step-by-step procedures
5. **Validate System**: Verify all functionality works
6. **Monitor**: Watch for issues post-migration

### Migration Environments

```mermaid
graph LR
    PROD[Production] --> BACKUP[Backup]
    BACKUP --> STAGING[Staging]
    STAGING --> TEST[Test Migration]
    TEST --> VALIDATE[Validate]
    VALIDATE --> PROD_MIGRATE[Production Migration]
```

## Pre-Migration Checklist

### System Backup

```bash
#!/bin/bash
# backup-system.sh

BACKUP_DIR="./backups/$(date +%Y%m%d_%H%M%S)"
mkdir -p $BACKUP_DIR

echo "Creating system backup..."

# Backup databases
docker exec neo4j neo4j-admin database dump --database=neo4j --to-path=/backups/
docker cp neo4j:/backups/neo4j.dump $BACKUP_DIR/

docker exec milvus-standalone /opt/milvus/bin/milvus backup --collection-name=default
docker cp milvus-standalone:/tmp/backup $BACKUP_DIR/milvus/

# Backup configuration
cp -r config/ $BACKUP_DIR/
cp .env $BACKUP_DIR/
cp docker-compose.yml $BACKUP_DIR/

# Backup custom plugins
cp -r plugins/ $BACKUP_DIR/

# Backup logs
docker-compose logs > $BACKUP_DIR/system-logs.txt

echo "Backup completed: $BACKUP_DIR"
```

### Environment Validation

```bash
#!/bin/bash
# validate-environment.sh

echo "Validating environment for migration..."

# Check disk space
AVAILABLE_SPACE=$(df / | awk 'NR==2 {print $4}')
REQUIRED_SPACE=10485760  # 10GB in KB

if [ $AVAILABLE_SPACE -lt $REQUIRED_SPACE ]; then
    echo "ERROR: Insufficient disk space. Required: 10GB, Available: $(($AVAILABLE_SPACE/1024/1024))GB"
    exit 1
fi

# Check memory
AVAILABLE_MEMORY=$(free -m | awk 'NR==2{print $7}')
REQUIRED_MEMORY=8192  # 8GB in MB

if [ $AVAILABLE_MEMORY -lt $REQUIRED_MEMORY ]; then
    echo "WARNING: Low available memory. Required: 8GB, Available: ${AVAILABLE_MEMORY}MB"
fi

# Check Docker version
DOCKER_VERSION=$(docker --version | grep -oE '[0-9]+\.[0-9]+\.[0-9]+')
REQUIRED_DOCKER="20.10.0"

if [ "$(printf '%s\n' "$REQUIRED_DOCKER" "$DOCKER_VERSION" | sort -V | head -n1)" != "$REQUIRED_DOCKER" ]; then
    echo "ERROR: Docker version $DOCKER_VERSION is too old. Required: $REQUIRED_DOCKER+"
    exit 1
fi

echo "Environment validation passed"
```

### Pre-Migration Tests

```bash
#!/bin/bash
# pre-migration-tests.sh

echo "Running pre-migration tests..."

# Test current system health
python scripts/validate_deployment.py --json > pre-migration-health.json

# Test database connectivity
docker exec neo4j cypher-shell -u neo4j -p $NEO4J_PASSWORD "MATCH (n) RETURN count(n) as node_count;"
docker exec milvus-standalone /opt/milvus/bin/milvus_cli show collections

# Test API endpoints
curl -f http://localhost:8090/health || exit 1
curl -f http://localhost:8097/api/v1/health/status || exit 1

# Export current configuration
python scripts/export_config.py > pre-migration-config.json

echo "Pre-migration tests completed"
```

## Version-Specific Migrations

### v1.0.0 → v1.1.0 (Minor Update)

#### Changes
- New plugin system enhancements
- Additional API endpoints
- Performance improvements
- New configuration options

#### Migration Steps

```bash
#!/bin/bash
# migrate-v1.0-to-v1.1.sh

echo "Migrating from v1.0.0 to v1.1.0..."

# 1. Stop services
docker-compose down

# 2. Backup current version
./scripts/backup-system.sh

# 3. Update code
git fetch origin
git checkout v1.1.0

# 4. Update configuration
cp .env .env.v1.0.backup
python scripts/migrate_config.py --from=1.0.0 --to=1.1.0

# 5. Update Docker images
docker-compose pull
docker-compose build

# 6. Start services
docker-compose up -d

# 7. Run migration scripts
python scripts/migrate_data.py --version=1.1.0

# 8. Validate migration
python scripts/validate_deployment.py --post-migration

echo "Migration to v1.1.0 completed"
```

#### Configuration Changes

```python
# scripts/migrate_config.py
def migrate_v1_0_to_v1_1(config):
    """Migrate configuration from v1.0 to v1.1"""
    
    # Add new configuration options
    config.setdefault('PLUGIN_SYSTEM_V2', 'true')
    config.setdefault('API_RATE_LIMITING', 'true')
    config.setdefault('ENHANCED_CACHING', 'true')
    
    # Update existing configurations
    if 'LOG_LEVEL' in config:
        # New structured logging format
        config['LOG_FORMAT'] = 'structured'
    
    # Remove deprecated options
    config.pop('LEGACY_API_SUPPORT', None)
    
    return config
```

### v1.x.x → v2.0.0 (Major Update)

#### Breaking Changes
- New authentication system
- Database schema changes
- API endpoint restructuring
- Configuration format changes

#### Migration Steps

```bash
#!/bin/bash
# migrate-v1-to-v2.sh

echo "Migrating from v1.x.x to v2.0.0..."
echo "WARNING: This is a major version upgrade with breaking changes"

# 1. Create comprehensive backup
./scripts/backup-system.sh

# 2. Export all data
python scripts/export_all_data.py --format=v2

# 3. Stop services
docker-compose down

# 4. Update to v2.0.0
git checkout v2.0.0

# 5. Migrate configuration
python scripts/migrate_config.py --from=1.x --to=2.0.0

# 6. Migrate database schema
python scripts/migrate_database.py --from=v1 --to=v2

# 7. Update Docker images
docker-compose build --no-cache

# 8. Start services with migration mode
docker-compose -f docker-compose.migration.yml up -d

# 9. Import migrated data
python scripts/import_migrated_data.py --format=v2

# 10. Switch to production mode
docker-compose down
docker-compose up -d

# 11. Validate migration
python scripts/validate_migration.py --from=v1 --to=v2

echo "Migration to v2.0.0 completed"
```

## Data Migration

### Database Schema Migration

```python
# scripts/migrate_database.py
import asyncio
from neo4j import GraphDatabase
from pymilvus import connections, Collection

class DatabaseMigrator:
    def __init__(self, version_from, version_to):
        self.version_from = version_from
        self.version_to = version_to
        
    async def migrate_neo4j(self):
        """Migrate Neo4j database schema"""
        driver = GraphDatabase.driver("bolt://localhost:7687", 
                                     auth=("neo4j", "password"))
        
        with driver.session() as session:
            # Add new indexes for v2.0
            if self.version_to.startswith('2.'):
                session.run("""
                    CREATE INDEX service_performance_idx 
                    IF NOT EXISTS 
                    FOR (s:Service) ON (s.performance_score)
                """)
                
                # Migrate existing nodes
                session.run("""
                    MATCH (s:Service) 
                    WHERE s.performance_score IS NULL
                    SET s.performance_score = 0.5
                """)
        
        driver.close()
    
    async def migrate_milvus(self):
        """Migrate Milvus collections"""
        connections.connect("default", host="localhost", port="19530")
        
        # Create new collection with updated schema
        if self.version_to.startswith('2.'):
            from pymilvus import FieldSchema, CollectionSchema, DataType
            
            fields = [
                FieldSchema(name="id", dtype=DataType.INT64, is_primary=True),
                FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=768),
                FieldSchema(name="metadata", dtype=DataType.JSON),  # New in v2.0
                FieldSchema(name="timestamp", dtype=DataType.INT64)
            ]
            
            schema = CollectionSchema(fields, "Enhanced memory collection")
            new_collection = Collection("memory_v2", schema)
            
            # Migrate data from old collection
            old_collection = Collection("memory")
            old_data = old_collection.query(expr="id >= 0", output_fields=["*"])
            
            # Transform and insert data
            new_data = self.transform_memory_data(old_data)
            new_collection.insert(new_data)
            
            # Create index
            new_collection.create_index("vector", {"index_type": "IVF_FLAT", "nlist": 1024})
    
    def transform_memory_data(self, old_data):
        """Transform data format for new schema"""
        transformed = []
        for item in old_data:
            transformed.append({
                "id": item["id"],
                "vector": item["vector"],
                "metadata": {"legacy": True, "source": item.get("source", "unknown")},
                "timestamp": item.get("timestamp", 0)
            })
        return transformed
```

### Configuration Migration

```python
# scripts/migrate_config.py
import yaml
import json
from pathlib import Path

class ConfigMigrator:
    def __init__(self, from_version, to_version):
        self.from_version = from_version
        self.to_version = to_version
    
    def migrate_env_file(self):
        """Migrate .env file"""
        env_path = Path('.env')
        backup_path = Path(f'.env.{self.from_version}.backup')
        
        # Backup current config
        if env_path.exists():
            env_path.rename(backup_path)
        
        # Load old config
        old_config = self.load_env_file(backup_path)
        
        # Apply migrations
        new_config = self.apply_migrations(old_config)
        
        # Save new config
        self.save_env_file(env_path, new_config)
    
    def apply_migrations(self, config):
        """Apply version-specific migrations"""
        if self.to_version.startswith('2.'):
            # v2.0 migrations
            config = self.migrate_to_v2(config)
        elif self.to_version.startswith('1.1'):
            # v1.1 migrations
            config = self.migrate_to_v1_1(config)
        
        return config
    
    def migrate_to_v2(self, config):
        """Migrate configuration to v2.0"""
        # Authentication system changes
        if 'AUTH_ENABLED' not in config:
            config['AUTH_ENABLED'] = 'true'
            config['JWT_SECRET'] = self.generate_jwt_secret()
        
        # New service configurations
        config['ENHANCED_MONITORING'] = 'true'
        config['PLUGIN_SYSTEM_V2'] = 'true'
        
        # Remove deprecated options
        deprecated_keys = ['LEGACY_API_SUPPORT', 'OLD_CACHE_SYSTEM']
        for key in deprecated_keys:
            config.pop(key, None)
        
        return config
    
    def generate_jwt_secret(self):
        """Generate secure JWT secret"""
        import secrets
        return secrets.token_urlsafe(32)
```

## Service Migration

### Rolling Updates

```yaml
# docker-compose.rolling-update.yml
version: '3.8'
services:
  aura_web_server:
    image: aura/web-server:${NEW_VERSION}
    deploy:
      update_config:
        parallelism: 1
        delay: 30s
        failure_action: rollback
        monitor: 60s
      rollback_config:
        parallelism: 1
        delay: 30s
        monitor: 60s
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
```

### Blue-Green Deployment

```bash
#!/bin/bash
# blue-green-deployment.sh

echo "Starting blue-green deployment..."

# Current environment is "blue"
CURRENT_ENV="blue"
NEW_ENV="green"

# Deploy to green environment
docker-compose -f docker-compose.${NEW_ENV}.yml up -d

# Wait for green environment to be ready
echo "Waiting for green environment..."
sleep 60

# Health check green environment
if curl -f http://localhost:8091/health; then
    echo "Green environment is healthy"
    
    # Switch traffic to green
    docker-compose -f docker-compose.proxy.yml up -d --force-recreate
    
    # Wait for traffic switch
    sleep 30
    
    # Shutdown blue environment
    docker-compose -f docker-compose.${CURRENT_ENV}.yml down
    
    echo "Blue-green deployment completed"
else
    echo "Green environment failed health check"
    docker-compose -f docker-compose.${NEW_ENV}.yml down
    exit 1
fi
```

## Rollback Procedures

### Automatic Rollback

```bash
#!/bin/bash
# rollback.sh

BACKUP_VERSION=$1
if [ -z "$BACKUP_VERSION" ]; then
    echo "Usage: $0 <backup_version>"
    exit 1
fi

echo "Rolling back to version $BACKUP_VERSION..."

# Stop current services
docker-compose down

# Restore configuration
cp .env.${BACKUP_VERSION}.backup .env
cp docker-compose.${BACKUP_VERSION}.backup.yml docker-compose.yml

# Restore database
docker run --rm -v $(pwd)/backups:/backups -v neo4j_data:/data neo4j:5.15 \
    neo4j-admin database load --from-path=/backups/neo4j-${BACKUP_VERSION}.dump --database=neo4j --overwrite-destination

# Restore Milvus
docker run --rm -v $(pwd)/backups:/backups -v milvus_data:/var/lib/milvus milvusdb/milvus:latest \
    /opt/milvus/bin/milvus restore --backup-path=/backups/milvus-${BACKUP_VERSION}/

# Start services with old version
docker-compose up -d

# Validate rollback
python scripts/validate_deployment.py

echo "Rollback to $BACKUP_VERSION completed"
```

### Manual Rollback Steps

1. **Stop Current Services**
   ```bash
   docker-compose down
   ```

2. **Restore Configuration**
   ```bash
   cp .env.backup .env
   cp docker-compose.backup.yml docker-compose.yml
   ```

3. **Restore Data**
   ```bash
   # Restore databases from backup
   ./scripts/restore-databases.sh <backup_date>
   ```

4. **Start Previous Version**
   ```bash
   docker-compose up -d
   ```

5. **Validate System**
   ```bash
   python scripts/validate_deployment.py
   ```

## Troubleshooting

### Common Migration Issues

#### Database Migration Failures

```bash
# Check database logs
docker-compose logs neo4j
docker-compose logs milvus-standalone

# Verify database connectivity
docker exec neo4j cypher-shell -u neo4j -p password "MATCH (n) RETURN count(n);"

# Check data integrity
python scripts/verify_data_integrity.py
```

#### Configuration Issues

```bash
# Validate configuration
python scripts/validate_config.py

# Check environment variables
docker-compose config

# Compare configurations
diff .env.backup .env
```

#### Service Startup Issues

```bash
# Check service logs
docker-compose logs --tail=100

# Check resource usage
docker stats

# Verify network connectivity
docker network ls
docker network inspect aura_network
```

### Recovery Procedures

#### Partial Migration Failure

```bash
#!/bin/bash
# partial-recovery.sh

echo "Performing partial recovery..."

# Identify failed services
FAILED_SERVICES=$(docker-compose ps --services --filter "status=exited")

for service in $FAILED_SERVICES; do
    echo "Recovering service: $service"
    
    # Restore service configuration
    if [ -f "config/${service}.backup.yml" ]; then
        cp config/${service}.backup.yml config/${service}.yml
    fi
    
    # Restart service
    docker-compose up -d $service
    
    # Wait and verify
    sleep 30
    if docker-compose ps $service | grep -q "Up"; then
        echo "Service $service recovered successfully"
    else
        echo "Failed to recover service $service"
        exit 1
    fi
done

echo "Partial recovery completed"
```

#### Data Corruption Recovery

```bash
#!/bin/bash
# data-recovery.sh

echo "Recovering from data corruption..."

# Stop all services
docker-compose down

# Check backup integrity
python scripts/verify_backup_integrity.py

# Restore from last known good backup
LAST_GOOD_BACKUP=$(ls -t backups/ | head -n1)
echo "Restoring from backup: $LAST_GOOD_BACKUP"

# Restore databases
./scripts/restore-databases.sh $LAST_GOOD_BACKUP

# Restore configuration
cp backups/$LAST_GOOD_BACKUP/.env .env

# Start services
docker-compose up -d

# Verify recovery
python scripts/validate_deployment.py --post-recovery

echo "Data recovery completed"
```

## Best Practices

### Migration Planning

1. **Test Thoroughly**: Always test migrations in staging environment
2. **Plan Downtime**: Schedule maintenance windows for major updates
3. **Backup Everything**: Create comprehensive backups before migration
4. **Monitor Closely**: Watch system metrics during and after migration
5. **Have Rollback Plan**: Prepare rollback procedures before starting

### Automation

```yaml
# .github/workflows/migration-test.yml
name: Migration Test
on:
  pull_request:
    branches: [main]

jobs:
  test-migration:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Setup test environment
        run: |
          docker-compose -f docker-compose.test.yml up -d
          sleep 60
      
      - name: Create test data
        run: python scripts/create_test_data.py
      
      - name: Test migration
        run: |
          ./scripts/test-migration.sh
          python scripts/validate_migration.py
      
      - name: Cleanup
        run: docker-compose -f docker-compose.test.yml down -v
```

### Documentation

- Document all breaking changes
- Provide clear migration instructions
- Include rollback procedures
- Test documentation with real migrations
- Keep migration logs for audit purposes

---

For additional support with migrations, consult the [Troubleshooting Guide](TROUBLESHOOTING.md) or reach out to our [community support](https://discord.gg/aura-ai).