# AURA Backup and Migration Guide

## Overview

This guide covers comprehensive backup strategies, data migration procedures, and disaster recovery for AURA installations. Whether you're upgrading, moving to new hardware, or implementing disaster recovery, this guide provides the tools and procedures you need.

## Table of Contents

1. [Backup Strategies](#backup-strategies)
2. [Automated Backup System](#automated-backup-system)
3. [Manual Backup Procedures](#manual-backup-procedures)
4. [Migration Procedures](#migration-procedures)
5. [Disaster Recovery](#disaster-recovery)
6. [Cloud Backup Integration](#cloud-backup-integration)
7. [Backup Verification](#backup-verification)
8. [Troubleshooting](#troubleshooting)

## Backup Strategies

### What to Backup

AURA consists of several components that need to be backed up:

#### Critical Data
- **Neo4j Database**: Knowledge graph and relationships
- **Redis Data**: Cache and session information
- **Milvus Vectors**: Semantic memory embeddings
- **User Data**: Conversations, preferences, and settings
- **Configuration Files**: All YAML and environment configurations

#### System Components
- **AI Models**: Downloaded and custom-trained models
- **Plugins**: Custom plugins and extensions
- **Logs**: System and application logs
- **SSL Certificates**: Security certificates and keys
- **Docker Volumes**: Persistent volume data

#### Application Code
- **Custom Modifications**: Any local code changes
- **Configuration Templates**: Custom deployment templates
- **Scripts**: Custom automation and deployment scripts

### Backup Types

#### Full Backup
- Complete system backup including all data and configurations
- Recommended frequency: Weekly
- Storage requirement: 50-500GB depending on models and data

#### Incremental Backup
- Only changes since last backup
- Recommended frequency: Daily
- Storage requirement: 1-10GB per backup

#### Differential Backup
- Changes since last full backup
- Recommended frequency: Daily
- Storage requirement: 5-50GB per backup

#### Configuration Backup
- Only configuration files and settings
- Recommended frequency: Before any changes
- Storage requirement: <100MB

## Automated Backup System

### Backup Script

```bash
#!/bin/bash
# scripts/backup.sh - Comprehensive AURA backup script

set -e

# Configuration
BACKUP_BASE_DIR="${BACKUP_DIR:-/backups}"
BACKUP_TYPE="${1:-full}"  # full, incremental, config
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="$BACKUP_BASE_DIR/aura_backup_$TIMESTAMP"
LOG_FILE="$BACKUP_DIR/backup.log"

# Cloud backup settings
CLOUD_BACKUP_ENABLED="${CLOUD_BACKUP_ENABLED:-false}"
CLOUD_PROVIDER="${CLOUD_PROVIDER:-aws}"  # aws, gcp, azure
BACKUP_BUCKET="${BACKUP_BUCKET:-aura-backups}"

# Retention settings
BACKUP_RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
FULL_BACKUP_RETENTION="${FULL_BACKUP_RETENTION:-12}"  # Keep 12 full backups

# Create backup directory
mkdir -p "$BACKUP_DIR"
exec 1> >(tee -a "$LOG_FILE")
exec 2>&1

echo "=== AURA Backup Started at $(date) ==="
echo "Backup Type: $BACKUP_TYPE"
echo "Backup Directory: $BACKUP_DIR"

# Function to check service status
check_services() {
    echo "Checking AURA services..."
    if ! docker-compose ps | grep -q "Up"; then
        echo "WARNING: Some AURA services are not running"
        echo "Backup may be incomplete. Continue? (y/N)"
        read -r response
        if [[ ! "$response" =~ ^[Yy]$ ]]; then
            echo "Backup cancelled by user"
            exit 1
        fi
    fi
}

# Function to backup databases
backup_databases() {
    echo "Backing up databases..."
    
    # Neo4j backup
    echo "  - Backing up Neo4j database..."
    if docker-compose ps neo4j | grep -q "Up"; then
        docker exec aura_neo4j_1 neo4j-admin backup \
            --backup-dir=/tmp/backup \
            --name=neo4j-backup-$TIMESTAMP \
            --verbose || echo "WARNING: Neo4j backup failed"
        
        docker cp aura_neo4j_1:/tmp/backup/neo4j-backup-$TIMESTAMP \
            "$BACKUP_DIR/neo4j-backup.tar.gz" || echo "WARNING: Neo4j copy failed"
    else
        echo "    Neo4j not running, skipping database backup"
    fi
    
    # Redis backup
    echo "  - Backing up Redis data..."
    if docker-compose ps redis | grep -q "Up"; then
        docker exec aura_redis_1 redis-cli BGSAVE
        sleep 5  # Wait for background save to complete
        docker cp aura_redis_1:/data/dump.rdb "$BACKUP_DIR/redis-dump.rdb" || echo "WARNING: Redis backup failed"
    else
        echo "    Redis not running, skipping cache backup"
    fi
    
    # Milvus backup
    echo "  - Backing up Milvus vectors..."
    if docker-compose ps milvus | grep -q "Up"; then
        docker exec aura_milvus_1 tar -czf /tmp/milvus-backup.tar.gz /var/lib/milvus || echo "WARNING: Milvus backup failed"
        docker cp aura_milvus_1:/tmp/milvus-backup.tar.gz "$BACKUP_DIR/" || echo "WARNING: Milvus copy failed"
    else
        echo "    Milvus not running, skipping vector backup"
    fi
}

# Function to backup configuration
backup_configuration() {
    echo "Backing up configuration files..."
    
    # Configuration files
    if [ -d "config" ]; then
        tar -czf "$BACKUP_DIR/config-backup.tar.gz" config/ || echo "WARNING: Config backup failed"
    fi
    
    # Environment files
    if [ -f ".env" ]; then
        cp .env "$BACKUP_DIR/env-backup" || echo "WARNING: .env backup failed"
    fi
    
    # Docker compose files
    tar -czf "$BACKUP_DIR/docker-compose-backup.tar.gz" docker-compose*.yml || echo "WARNING: Docker compose backup failed"
    
    # SSL certificates
    if [ -d "ssl" ]; then
        tar -czf "$BACKUP_DIR/ssl-backup.tar.gz" ssl/ || echo "WARNING: SSL backup failed"
    fi
}

# Function to backup models
backup_models() {
    echo "Backing up AI models..."
    
    if [ -d "models" ]; then
        # Create model inventory
        find models/ -name "*.bin" -o -name "*.safetensors" -o -name "*.gguf" > "$BACKUP_DIR/model-inventory.txt"
        
        # Backup models (this can be large)
        if [ "$BACKUP_TYPE" = "full" ]; then
            tar -czf "$BACKUP_DIR/models-backup.tar.gz" models/ || echo "WARNING: Models backup failed"
        else
            echo "  - Skipping models backup for incremental backup"
            echo "  - Model inventory saved to model-inventory.txt"
        fi
    else
        echo "  - No models directory found"
    fi
}

# Function to backup logs
backup_logs() {
    echo "Backing up logs..."
    
    if [ -d "logs" ]; then
        # Only backup recent logs to save space
        find logs/ -name "*.log" -mtime -7 -exec tar -czf "$BACKUP_DIR/logs-backup.tar.gz" {} + || echo "WARNING: Logs backup failed"
    fi
    
    # Docker logs
    echo "  - Backing up Docker logs..."
    docker-compose logs --no-color > "$BACKUP_DIR/docker-logs.txt" 2>/dev/null || echo "WARNING: Docker logs backup failed"
}

# Function to backup custom code
backup_custom_code() {
    echo "Backing up custom code and plugins..."
    
    # Custom plugins
    if [ -d "plugins" ]; then
        tar -czf "$BACKUP_DIR/plugins-backup.tar.gz" plugins/ || echo "WARNING: Plugins backup failed"
    fi
    
    # Custom scripts
    if [ -d "scripts" ]; then
        tar -czf "$BACKUP_DIR/scripts-backup.tar.gz" scripts/ || echo "WARNING: Scripts backup failed"
    fi
    
    # Any local modifications
    if [ -d ".git" ]; then
        git diff HEAD > "$BACKUP_DIR/local-changes.patch" 2>/dev/null || echo "No local changes detected"
        git log --oneline -10 > "$BACKUP_DIR/git-history.txt" 2>/dev/null || echo "No git history available"
    fi
}

# Function to create backup manifest
create_manifest() {
    echo "Creating backup manifest..."
    
    cat > "$BACKUP_DIR/manifest.json" << EOF
{
  "backup_info": {
    "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
    "type": "$BACKUP_TYPE",
    "aura_version": "$(cat VERSION 2>/dev/null || echo 'unknown')",
    "hostname": "$(hostname)",
    "user": "$(whoami)"
  },
  "system_info": {
    "os": "$(uname -s)",
    "architecture": "$(uname -m)",
    "docker_version": "$(docker --version 2>/dev/null || echo 'not available')",
    "docker_compose_version": "$(docker-compose --version 2>/dev/null || echo 'not available')"
  },
  "backup_contents": {
    "databases": {
      "neo4j": $([ -f "$BACKUP_DIR/neo4j-backup.tar.gz" ] && echo "true" || echo "false"),
      "redis": $([ -f "$BACKUP_DIR/redis-dump.rdb" ] && echo "true" || echo "false"),
      "milvus": $([ -f "$BACKUP_DIR/milvus-backup.tar.gz" ] && echo "true" || echo "false")
    },
    "configuration": $([ -f "$BACKUP_DIR/config-backup.tar.gz" ] && echo "true" || echo "false"),
    "models": $([ -f "$BACKUP_DIR/models-backup.tar.gz" ] && echo "true" || echo "false"),
    "logs": $([ -f "$BACKUP_DIR/logs-backup.tar.gz" ] && echo "true" || echo "false"),
    "custom_code": $([ -f "$BACKUP_DIR/plugins-backup.tar.gz" ] && echo "true" || echo "false")
  },
  "backup_size": "$(du -sh "$BACKUP_DIR" | cut -f1)",
  "file_count": $(find "$BACKUP_DIR" -type f | wc -l)
}
EOF
}

# Function to upload to cloud storage
upload_to_cloud() {
    if [ "$CLOUD_BACKUP_ENABLED" = "true" ]; then
        echo "Uploading backup to cloud storage ($CLOUD_PROVIDER)..."
        
        case "$CLOUD_PROVIDER" in
            "aws")
                if command -v aws >/dev/null 2>&1; then
                    aws s3 sync "$BACKUP_DIR" "s3://$BACKUP_BUCKET/aura-backups/$(basename "$BACKUP_DIR")/" \
                        --storage-class STANDARD_IA || echo "WARNING: AWS upload failed"
                else
                    echo "WARNING: AWS CLI not found, skipping cloud upload"
                fi
                ;;
            "gcp")
                if command -v gsutil >/dev/null 2>&1; then
                    gsutil -m rsync -r "$BACKUP_DIR" "gs://$BACKUP_BUCKET/aura-backups/$(basename "$BACKUP_DIR")/" || echo "WARNING: GCP upload failed"
                else
                    echo "WARNING: gsutil not found, skipping cloud upload"
                fi
                ;;
            "azure")
                if command -v az >/dev/null 2>&1; then
                    az storage blob upload-batch \
                        --destination "$BACKUP_BUCKET" \
                        --source "$BACKUP_DIR" \
                        --destination-path "aura-backups/$(basename "$BACKUP_DIR")" || echo "WARNING: Azure upload failed"
                else
                    echo "WARNING: Azure CLI not found, skipping cloud upload"
                fi
                ;;
            *)
                echo "WARNING: Unknown cloud provider: $CLOUD_PROVIDER"
                ;;
        esac
    fi
}

# Function to cleanup old backups
cleanup_old_backups() {
    echo "Cleaning up old backups..."
    
    # Remove backups older than retention period
    find "$BACKUP_BASE_DIR" -name "aura_backup_*" -type d -mtime +$BACKUP_RETENTION_DAYS -exec rm -rf {} + 2>/dev/null || true
    
    # Keep only specified number of full backups
    if [ "$BACKUP_TYPE" = "full" ]; then
        ls -1t "$BACKUP_BASE_DIR"/aura_backup_* 2>/dev/null | tail -n +$((FULL_BACKUP_RETENTION + 1)) | xargs rm -rf 2>/dev/null || true
    fi
    
    echo "Cleanup completed"
}

# Main backup execution
main() {
    check_services
    
    case "$BACKUP_TYPE" in
        "full")
            backup_databases
            backup_configuration
            backup_models
            backup_logs
            backup_custom_code
            ;;
        "incremental")
            backup_databases
            backup_configuration
            backup_logs
            ;;
        "config")
            backup_configuration
            ;;
        *)
            echo "ERROR: Unknown backup type: $BACKUP_TYPE"
            echo "Usage: $0 [full|incremental|config]"
            exit 1
            ;;
    esac
    
    create_manifest
    upload_to_cloud
    cleanup_old_backups
    
    echo "=== Backup completed successfully at $(date) ==="
    echo "Backup location: $BACKUP_DIR"
    echo "Backup size: $(du -sh "$BACKUP_DIR" | cut -f1)"
    echo "Backup manifest: $BACKUP_DIR/manifest.json"
}

# Execute main function
main "$@"
```

### Automated Backup Scheduling

#### Cron Configuration

```bash
# Add to crontab (crontab -e)

# Full backup every Sunday at 2 AM
0 2 * * 0 /path/to/aura/scripts/backup.sh full >> /var/log/aura-backup.log 2>&1

# Incremental backup every day at 2 AM (except Sunday)
0 2 * * 1-6 /path/to/aura/scripts/backup.sh incremental >> /var/log/aura-backup.log 2>&1

# Configuration backup before any changes
# (manually triggered before updates)
```

#### Systemd Timer (Alternative to Cron)

```ini
# /etc/systemd/system/aura-backup.timer
[Unit]
Description=AURA Backup Timer
Requires=aura-backup.service

[Timer]
OnCalendar=daily
Persistent=true

[Install]
WantedBy=timers.target
```

```ini
# /etc/systemd/system/aura-backup.service
[Unit]
Description=AURA Backup Service
After=docker.service

[Service]
Type=oneshot
User=aura
WorkingDirectory=/opt/aura
ExecStart=/opt/aura/scripts/backup.sh incremental
```

## Manual Backup Procedures

### Quick Backup Commands

```bash
# Full system backup
./scripts/backup.sh full

# Configuration only backup
./scripts/backup.sh config

# Database backup only
docker exec aura_neo4j_1 neo4j-admin backup --backup-dir=/tmp/backup --name=manual-backup
docker exec aura_redis_1 redis-cli BGSAVE
docker cp aura_redis_1:/data/dump.rdb ./redis-backup.rdb

# Models backup
tar -czf models-backup-$(date +%Y%m%d).tar.gz models/

# Configuration backup
tar -czf config-backup-$(date +%Y%m%d).tar.gz config/ .env docker-compose*.yml
```

### Pre-Update Backup

```bash
#!/bin/bash
# scripts/pre-update-backup.sh

echo "Creating pre-update backup..."

# Stop services gracefully
docker-compose down

# Create backup
./scripts/backup.sh full

# Restart services
docker-compose up -d

echo "Pre-update backup completed"
echo "Backup location: $(ls -1t /backups/aura_backup_* | head -1)"
```

## Migration Procedures

### Migration Between Servers

#### Source Server (Export)

```bash
#!/bin/bash
# scripts/export-for-migration.sh

set -e

EXPORT_DIR="/tmp/aura-migration-$(date +%Y%m%d_%H%M%S)"
mkdir -p "$EXPORT_DIR"

echo "Exporting AURA for migration..."

# Stop services
docker-compose down

# Export databases
echo "Exporting databases..."
docker run --rm -v aura_neo4j_data:/data -v "$EXPORT_DIR":/backup alpine tar czf /backup/neo4j-data.tar.gz -C /data .
docker run --rm -v aura_redis_data:/data -v "$EXPORT_DIR":/backup alpine tar czf /backup/redis-data.tar.gz -C /data .
docker run --rm -v aura_milvus_data:/data -v "$EXPORT_DIR":/backup alpine tar czf /backup/milvus-data.tar.gz -C /data .

# Export configuration and code
echo "Exporting configuration..."
tar -czf "$EXPORT_DIR/aura-code.tar.gz" --exclude='.git' --exclude='logs' --exclude='backups' .

# Create migration manifest
cat > "$EXPORT_DIR/migration-manifest.json" << EOF
{
  "export_date": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "aura_version": "$(cat VERSION 2>/dev/null || echo 'unknown')",
  "source_hostname": "$(hostname)",
  "docker_version": "$(docker --version)",
  "export_contents": [
    "neo4j-data.tar.gz",
    "redis-data.tar.gz", 
    "milvus-data.tar.gz",
    "aura-code.tar.gz"
  ]
}
EOF

echo "Migration export completed: $EXPORT_DIR"
echo "Transfer this directory to the target server"
```

#### Target Server (Import)

```bash
#!/bin/bash
# scripts/import-from-migration.sh

set -e

IMPORT_DIR="$1"

if [ -z "$IMPORT_DIR" ] || [ ! -d "$IMPORT_DIR" ]; then
    echo "Usage: $0 <import-directory>"
    echo "Import directory should contain migration files from source server"
    exit 1
fi

echo "Importing AURA from migration..."

# Verify migration files
if [ ! -f "$IMPORT_DIR/migration-manifest.json" ]; then
    echo "ERROR: Migration manifest not found"
    exit 1
fi

# Stop any existing services
docker-compose down 2>/dev/null || true

# Remove existing volumes (WARNING: This will delete existing data)
echo "WARNING: This will delete any existing AURA data"
echo "Continue? (y/N)"
read -r response
if [[ ! "$response" =~ ^[Yy]$ ]]; then
    echo "Migration cancelled"
    exit 1
fi

docker volume rm aura_neo4j_data aura_redis_data aura_milvus_data 2>/dev/null || true

# Extract code
echo "Extracting AURA code..."
tar -xzf "$IMPORT_DIR/aura-code.tar.gz"

# Create volumes and import data
echo "Importing databases..."
docker volume create aura_neo4j_data
docker volume create aura_redis_data
docker volume create aura_milvus_data

docker run --rm -v aura_neo4j_data:/data -v "$IMPORT_DIR":/backup alpine tar xzf /backup/neo4j-data.tar.gz -C /data
docker run --rm -v aura_redis_data:/data -v "$IMPORT_DIR":/backup alpine tar xzf /backup/redis-data.tar.gz -C /data
docker run --rm -v aura_milvus_data:/data -v "$IMPORT_DIR":/backup alpine tar xzf /backup/milvus-data.tar.gz -C /data

# Start services
echo "Starting AURA services..."
docker-compose up -d

# Wait for services to be ready
echo "Waiting for services to start..."
sleep 30

# Verify migration
echo "Verifying migration..."
if curl -f http://localhost:8000/health >/dev/null 2>&1; then
    echo "✅ Migration completed successfully"
    echo "AURA is running at http://localhost:8000"
else
    echo "❌ Migration verification failed"
    echo "Check logs: docker-compose logs"
    exit 1
fi
```

### Version Migration

#### Database Schema Migration

```bash
#!/bin/bash
# scripts/migrate-database-schema.sh

set -e

OLD_VERSION="$1"
NEW_VERSION="$2"

if [ -z "$OLD_VERSION" ] || [ -z "$NEW_VERSION" ]; then
    echo "Usage: $0 <old-version> <new-version>"
    exit 1
fi

echo "Migrating database schema from $OLD_VERSION to $NEW_VERSION..."

# Backup before migration
./scripts/backup.sh full

# Run version-specific migrations
case "$OLD_VERSION" in
    "1.9.0")
        echo "Migrating from 1.9.0..."
        # Add specific migration steps
        docker exec aura_neo4j_1 cypher-shell -u neo4j -p "$NEO4J_PASSWORD" \
            "CREATE INDEX IF NOT EXISTS FOR (n:User) ON (n.id)"
        ;;
    "1.8.0")
        echo "Migrating from 1.8.0..."
        # Add specific migration steps
        ;;
    *)
        echo "No specific migration steps for version $OLD_VERSION"
        ;;
esac

echo "Database schema migration completed"
```

## Disaster Recovery

### Recovery Procedures

#### Complete System Recovery

```bash
#!/bin/bash
# scripts/disaster-recovery.sh

set -e

BACKUP_DIR="$1"

if [ -z "$BACKUP_DIR" ] || [ ! -d "$BACKUP_DIR" ]; then
    echo "Usage: $0 <backup-directory>"
    exit 1
fi

echo "Starting disaster recovery from $BACKUP_DIR..."

# Verify backup integrity
if [ ! -f "$BACKUP_DIR/manifest.json" ]; then
    echo "ERROR: Backup manifest not found"
    exit 1
fi

# Install AURA if not present
if [ ! -f "docker-compose.yml" ]; then
    echo "AURA not found, installing..."
    git clone https://github.com/aura/aura.git .
fi

# Stop any running services
docker-compose down 2>/dev/null || true

# Restore configuration
echo "Restoring configuration..."
if [ -f "$BACKUP_DIR/config-backup.tar.gz" ]; then
    tar -xzf "$BACKUP_DIR/config-backup.tar.gz"
fi

if [ -f "$BACKUP_DIR/env-backup" ]; then
    cp "$BACKUP_DIR/env-backup" .env
fi

if [ -f "$BACKUP_DIR/docker-compose-backup.tar.gz" ]; then
    tar -xzf "$BACKUP_DIR/docker-compose-backup.tar.gz"
fi

# Restore databases
echo "Restoring databases..."
docker volume rm aura_neo4j_data aura_redis_data aura_milvus_data 2>/dev/null || true

if [ -f "$BACKUP_DIR/neo4j-backup.tar.gz" ]; then
    docker volume create aura_neo4j_data
    docker run --rm -v aura_neo4j_data:/data -v "$BACKUP_DIR":/backup alpine tar xzf /backup/neo4j-backup.tar.gz -C /data
fi

if [ -f "$BACKUP_DIR/redis-dump.rdb" ]; then
    docker volume create aura_redis_data
    docker run --rm -v aura_redis_data:/data -v "$BACKUP_DIR":/backup alpine cp /backup/redis-dump.rdb /data/
fi

if [ -f "$BACKUP_DIR/milvus-backup.tar.gz" ]; then
    docker volume create aura_milvus_data
    docker run --rm -v aura_milvus_data:/data -v "$BACKUP_DIR":/backup alpine tar xzf /backup/milvus-backup.tar.gz -C /data
fi

# Restore models
echo "Restoring AI models..."
if [ -f "$BACKUP_DIR/models-backup.tar.gz" ]; then
    tar -xzf "$BACKUP_DIR/models-backup.tar.gz"
fi

# Restore custom code
echo "Restoring custom code..."
if [ -f "$BACKUP_DIR/plugins-backup.tar.gz" ]; then
    tar -xzf "$BACKUP_DIR/plugins-backup.tar.gz"
fi

if [ -f "$BACKUP_DIR/scripts-backup.tar.gz" ]; then
    tar -xzf "$BACKUP_DIR/scripts-backup.tar.gz"
fi

# Start services
echo "Starting AURA services..."
docker-compose up -d

# Wait for services
echo "Waiting for services to start..."
sleep 60

# Verify recovery
echo "Verifying disaster recovery..."
if curl -f http://localhost:8000/health >/dev/null 2>&1; then
    echo "✅ Disaster recovery completed successfully"
    echo "AURA is running at http://localhost:8000"
else
    echo "❌ Disaster recovery verification failed"
    echo "Check logs: docker-compose logs"
    exit 1
fi
```

### Recovery Testing

```bash
#!/bin/bash
# scripts/test-recovery.sh

set -e

echo "Testing disaster recovery procedures..."

# Create test backup
echo "Creating test backup..."
./scripts/backup.sh full

LATEST_BACKUP=$(ls -1t /backups/aura_backup_* | head -1)
echo "Using backup: $LATEST_BACKUP"

# Simulate disaster (in test environment only)
echo "Simulating disaster scenario..."
docker-compose down
docker volume rm aura_neo4j_data aura_redis_data aura_milvus_data 2>/dev/null || true

# Test recovery
echo "Testing recovery..."
./scripts/disaster-recovery.sh "$LATEST_BACKUP"

# Verify functionality
echo "Verifying recovered system..."
sleep 30

if curl -f http://localhost:8000/health >/dev/null 2>&1; then
    echo "✅ Recovery test passed"
else
    echo "❌ Recovery test failed"
    exit 1
fi
```

## Cloud Backup Integration

### AWS S3 Integration

```bash
# Configure AWS credentials
aws configure

# Set environment variables
export CLOUD_BACKUP_ENABLED=true
export CLOUD_PROVIDER=aws
export BACKUP_BUCKET=my-aura-backups
export AWS_DEFAULT_REGION=us-west-2

# Create S3 bucket with versioning
aws s3 mb s3://my-aura-backups
aws s3api put-bucket-versioning \
    --bucket my-aura-backups \
    --versioning-configuration Status=Enabled

# Set lifecycle policy
aws s3api put-bucket-lifecycle-configuration \
    --bucket my-aura-backups \
    --lifecycle-configuration file://s3-lifecycle.json
```

### Google Cloud Storage Integration

```bash
# Authenticate with GCP
gcloud auth login

# Set environment variables
export CLOUD_BACKUP_ENABLED=true
export CLOUD_PROVIDER=gcp
export BACKUP_BUCKET=my-aura-backups

# Create GCS bucket
gsutil mb gs://my-aura-backups

# Set lifecycle policy
gsutil lifecycle set gcs-lifecycle.json gs://my-aura-backups
```

### Azure Blob Storage Integration

```bash
# Login to Azure
az login

# Set environment variables
export CLOUD_BACKUP_ENABLED=true
export CLOUD_PROVIDER=azure
export BACKUP_BUCKET=my-aura-backups

# Create storage account and container
az storage account create \
    --name aurbackupstorage \
    --resource-group aura-rg \
    --location eastus \
    --sku Standard_LRS

az storage container create \
    --name my-aura-backups \
    --account-name aurbackupstorage
```

## Backup Verification

### Verification Script

```bash
#!/bin/bash
# scripts/verify-backup.sh

set -e

BACKUP_DIR="$1"

if [ -z "$BACKUP_DIR" ] || [ ! -d "$BACKUP_DIR" ]; then
    echo "Usage: $0 <backup-directory>"
    exit 1
fi

echo "Verifying backup integrity: $BACKUP_DIR"

# Check manifest
if [ ! -f "$BACKUP_DIR/manifest.json" ]; then
    echo "❌ Backup manifest missing"
    exit 1
fi

echo "✅ Backup manifest found"

# Verify file integrity
echo "Checking file integrity..."

# Check database backups
if [ -f "$BACKUP_DIR/neo4j-backup.tar.gz" ]; then
    if tar -tzf "$BACKUP_DIR/neo4j-backup.tar.gz" >/dev/null 2>&1; then
        echo "✅ Neo4j backup integrity OK"
    else
        echo "❌ Neo4j backup corrupted"
        exit 1
    fi
fi

if [ -f "$BACKUP_DIR/redis-dump.rdb" ]; then
    if file "$BACKUP_DIR/redis-dump.rdb" | grep -q "Redis"; then
        echo "✅ Redis backup integrity OK"
    else
        echo "❌ Redis backup corrupted"
        exit 1
    fi
fi

# Check configuration backup
if [ -f "$BACKUP_DIR/config-backup.tar.gz" ]; then
    if tar -tzf "$BACKUP_DIR/config-backup.tar.gz" >/dev/null 2>&1; then
        echo "✅ Configuration backup integrity OK"
    else
        echo "❌ Configuration backup corrupted"
        exit 1
    fi
fi

# Check models backup
if [ -f "$BACKUP_DIR/models-backup.tar.gz" ]; then
    if tar -tzf "$BACKUP_DIR/models-backup.tar.gz" >/dev/null 2>&1; then
        echo "✅ Models backup integrity OK"
    else
        echo "❌ Models backup corrupted"
        exit 1
    fi
fi

echo "✅ Backup verification completed successfully"
```

### Automated Verification

```bash
# Add to crontab for regular verification
# Verify latest backup every day at 3 AM
0 3 * * * /path/to/aura/scripts/verify-backup.sh $(ls -1t /backups/aura_backup_* | head -1) >> /var/log/aura-backup-verify.log 2>&1
```

## Troubleshooting

### Common Backup Issues

#### Insufficient Disk Space

```bash
# Check available space
df -h

# Clean up old backups
find /backups -name "aura_backup_*" -mtime +30 -exec rm -rf {} +

# Compress old backups
find /backups -name "aura_backup_*" -mtime +7 -not -name "*.tar.gz" -exec tar -czf {}.tar.gz {} \; -exec rm -rf {} \;
```

#### Database Backup Failures

```bash
# Check database connectivity
docker exec aura_neo4j_1 cypher-shell -u neo4j -p "$NEO4J_PASSWORD" "RETURN 1"

# Check database disk space
docker exec aura_neo4j_1 df -h

# Manual database backup
docker exec aura_neo4j_1 neo4j-admin backup --backup-dir=/tmp --name=manual-backup --verbose
```

#### Cloud Upload Failures

```bash
# Test cloud connectivity
aws s3 ls  # For AWS
gsutil ls  # For GCP
az storage container list  # For Azure

# Check credentials
aws sts get-caller-identity  # For AWS
gcloud auth list  # For GCP
az account show  # For Azure

# Test upload with small file
echo "test" > test.txt
aws s3 cp test.txt s3://your-bucket/test.txt
```

### Recovery Issues

#### Service Won't Start After Recovery

```bash
# Check Docker logs
docker-compose logs

# Check service health
curl http://localhost:8000/health

# Restart individual services
docker-compose restart aura-web-server
docker-compose restart aura-llm-service

# Check database connectivity
docker exec aura_neo4j_1 cypher-shell -u neo4j -p "$NEO4J_PASSWORD" "RETURN 1"
```

#### Data Corruption After Recovery

```bash
# Verify database integrity
docker exec aura_neo4j_1 neo4j-admin check-consistency

# Check Redis data
docker exec aura_redis_1 redis-cli ping

# Restore from earlier backup
./scripts/disaster-recovery.sh /backups/aura_backup_YYYYMMDD_HHMMSS
```

## Best Practices

### Backup Best Practices

1. **Regular Testing**: Test recovery procedures monthly
2. **Multiple Locations**: Store backups in multiple locations
3. **Encryption**: Encrypt sensitive backups
4. **Monitoring**: Monitor backup success/failure
5. **Documentation**: Keep recovery procedures updated

### Security Considerations

1. **Access Control**: Limit backup access to authorized personnel
2. **Encryption**: Encrypt backups containing sensitive data
3. **Network Security**: Use secure connections for cloud uploads
4. **Audit Trail**: Log all backup and recovery operations

### Performance Optimization

1. **Incremental Backups**: Use incremental backups for daily operations
2. **Compression**: Compress large files to save space
3. **Parallel Operations**: Run backup operations in parallel when possible
4. **Off-Peak Hours**: Schedule backups during low-usage periods

---

This comprehensive backup and migration guide ensures that your AURA installation is protected against data loss and can be successfully migrated or recovered when needed.