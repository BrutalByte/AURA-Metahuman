# AURA Troubleshooting Guide

## Quick Diagnostics

If you're experiencing issues with AURA, start with these quick diagnostic steps:

```bash
# Check system health
curl http://localhost:8000/health

# Run comprehensive health check
python scripts/health_check.py

# Check service status
docker-compose ps

# View recent logs
tail -n 50 logs/aura.log
```

## Common Issues and Solutions

### 1. AURA Won't Start

#### Symptoms
- Error messages when running startup scripts
- Services fail to start
- Cannot access web interface at localhost:8000

#### Diagnostic Steps
```bash
# Check if port 8000 is already in use
netstat -an | grep 8000  # Linux/macOS
netstat -ano | findstr :8000  # Windows

# Check Docker status
docker --version
docker-compose --version
docker info

# Check system resources
free -h  # Linux
vm_stat  # macOS
systeminfo | findstr "Available Physical Memory"  # Windows
```

#### Solutions

**Port Conflict**:
```bash
# Find and kill process using port 8000
lsof -i :8000  # Linux/macOS
kill -9 <PID>

# Or change AURA port in .env file
echo "AURA_PORT=8080" >> .env
```

**Docker Issues**:
```bash
# Restart Docker service
sudo systemctl restart docker  # Linux
# Restart Docker Desktop on Windows/macOS

# Clean up Docker resources
docker system prune -a
docker volume prune
```

**Insufficient Resources**:
```bash
# Check minimum requirements
# RAM: 8GB minimum, 16GB recommended
# Disk: 20GB free space minimum
# CPU: 4 cores minimum

# Free up memory
docker-compose down
# Close other applications
# Restart system if necessary
```

### 2. Slow Performance

#### Symptoms
- Long response times from AURA
- High CPU/memory usage
- Timeouts in web interface

#### Diagnostic Steps
```bash
# Check resource usage
docker stats
htop  # Linux/macOS
taskmgr  # Windows

# Check GPU usage (if available)
nvidia-smi

# Monitor response times
curl -w "@curl-format.txt" -o /dev/null -s http://localhost:8000/health
```

#### Solutions

**CPU Optimization**:
```bash
# Reduce model size
export VLLM_MODEL=llama-2-7b-chat-q4_0  # Quantized model

# Adjust worker processes
# Edit docker-compose.yml
environment:
  - WORKERS=2  # Reduce from default 4
```

**Memory Optimization**:
```yaml
# Edit llm_config.yaml
model:
  max_model_len: 2048  # Reduce context length
  max_num_seqs: 8      # Reduce batch size
  gpu_memory_fraction: 0.6  # Use less GPU memory
```

**GPU Optimization**:
```bash
# Check GPU memory
nvidia-smi

# Enable GPU acceleration
export AURA_DEVICE=cuda

# Use tensor parallelism for multiple GPUs
# Edit llm_config.yaml
model:
  tensor_parallel_size: 2
```

### 3. Voice Features Not Working

#### Symptoms
- Microphone not detected
- No audio output
- Speech recognition errors
- Text-to-speech failures

#### Diagnostic Steps
```bash
# Check audio devices
arecord -l  # Linux
system_profiler SPAudioDataType  # macOS
# Windows: Check Sound settings in Control Panel

# Test microphone
arecord -d 5 test.wav && aplay test.wav  # Linux
# macOS/Windows: Use built-in voice recorder

# Check browser permissions (for web interface)
# Ensure microphone access is allowed
```

#### Solutions

**Microphone Issues**:
```bash
# Linux: Install audio packages
sudo apt install alsa-utils pulseaudio

# Set default audio device
# Edit speech_config.yaml
audio:
  input_device: 0  # Use device ID from arecord -l
  sample_rate: 16000
  channels: 1
```

**Browser Permissions**:
1. Click the microphone icon in browser address bar
2. Allow microphone access for localhost:8000
3. Refresh the page

**Audio Driver Issues**:
```bash
# Linux: Restart audio services
sudo systemctl restart pulseaudio
sudo systemctl restart alsa-state

# Windows: Update audio drivers
# macOS: Check System Preferences > Security & Privacy > Microphone
```

### 4. Memory/Knowledge Issues

#### Symptoms
- AURA doesn't remember previous conversations
- Knowledge queries return no results
- Memory storage errors

#### Diagnostic Steps
```bash
# Check database status
docker-compose ps | grep -E "(neo4j|milvus)"

# Test database connections
python scripts/test_databases.py

# Check memory service logs
docker-compose logs aura-memory-service
```

#### Solutions

**Database Connection Issues**:
```bash
# Restart database services
docker-compose restart neo4j milvus

# Check database health
curl http://localhost:7474  # Neo4j
curl http://localhost:19530/health  # Milvus
```

**Memory Configuration**:
```yaml
# Edit memory_config.yaml
vector_store:
  collection_size: 10000
  embedding_dim: 384
  similarity_threshold: 0.7

# Check disk space for databases
df -h  # Linux/macOS
dir  # Windows
```

**Data Corruption**:
```bash
# Backup current data
python scripts/backup.py --memory

# Reset memory database
docker-compose down
docker volume rm aura_milvus_data
docker-compose up -d

# Restore from backup if needed
python scripts/restore.py --memory --backup-file memory_backup.tar.gz
```

### 5. Authentication Problems

#### Symptoms
- Cannot log in to web interface
- API authentication failures
- Session timeouts

#### Diagnostic Steps
```bash
# Check authentication service
curl http://localhost:8000/api/v1/auth/health

# View authentication logs
docker-compose logs aura-web-server | grep -i auth

# Test user creation
python scripts/manage_users.py list
```

#### Solutions

**Password Issues**:
```bash
# Reset admin password
python scripts/manage_users.py reset-password --username admin

# Create new admin user
python scripts/manage_users.py create --username newadmin --email admin@example.com --role admin
```

**Session Configuration**:
```yaml
# Edit webserver_config.yaml
session:
  timeout: 3600  # 1 hour
  secure: false  # Set to true for HTTPS
  same_site: lax
```

**Database Issues**:
```bash
# Check authentication database
sqlite3 data/auth.db ".tables"

# Reset authentication database
rm data/auth.db
python scripts/init_auth_db.py
```

### 6. Docker-Related Issues

#### Symptoms
- Container startup failures
- Image pull errors
- Volume mount issues

#### Diagnostic Steps
```bash
# Check Docker daemon
docker info

# Check container logs
docker-compose logs --tail=50

# Check disk space
docker system df
```

#### Solutions

**Container Startup Failures**:
```bash
# Check container status
docker-compose ps

# Restart specific service
docker-compose restart aura-llm-service

# Rebuild containers
docker-compose build --no-cache
docker-compose up -d
```

**Image Pull Issues**:
```bash
# Pull images manually
docker pull aura/web-server:latest
docker pull aura/llm-service:latest

# Use local builds if pull fails
docker-compose build
```

**Volume Issues**:
```bash
# Check volume mounts
docker volume ls
docker volume inspect aura_neo4j_data

# Fix permissions (Linux)
sudo chown -R $USER:$USER ./data
sudo chmod -R 755 ./data
```

### 7. Network and Connectivity Issues

#### Symptoms
- Cannot access web interface
- API requests timeout
- Service-to-service communication failures

#### Diagnostic Steps
```bash
# Check network connectivity
curl -I http://localhost:8000

# Check Docker network
docker network ls
docker network inspect aura_default

# Check firewall settings
sudo ufw status  # Linux
# Windows: Check Windows Firewall
# macOS: Check System Preferences > Security & Privacy > Firewall
```

#### Solutions

**Port Access Issues**:
```bash
# Check if port is accessible
telnet localhost 8000

# Open firewall port (Linux)
sudo ufw allow 8000

# Change port if needed
# Edit .env file
AURA_PORT=8080
```

**Docker Network Issues**:
```bash
# Recreate Docker network
docker-compose down
docker network prune
docker-compose up -d
```

**Proxy/VPN Issues**:
```bash
# Bypass proxy for localhost
export NO_PROXY=localhost,127.0.0.1

# Check VPN settings
# Ensure localhost traffic is not routed through VPN
```

## Advanced Troubleshooting

### Log Analysis

#### Viewing Logs
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f aura-llm-service

# System logs
tail -f logs/aura.log
tail -f logs/error.log

# Filter logs by level
grep -i "error" logs/aura.log
grep -i "warning" logs/aura.log
```

#### Common Log Patterns

**Memory Issues**:
```
OutOfMemoryError
CUDA out of memory
Failed to allocate memory
```

**Network Issues**:
```
Connection refused
Timeout
Failed to connect
```

**Authentication Issues**:
```
Authentication failed
Invalid token
Session expired
```

### Performance Profiling

#### CPU Profiling
```bash
# Install profiling tools
pip install py-spy

# Profile Python processes
py-spy top --pid $(pgrep -f "python.*llm_service")

# Generate flame graph
py-spy record -o profile.svg --pid $(pgrep -f "python.*llm_service")
```

#### Memory Profiling
```bash
# Monitor memory usage
docker stats --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}"

# Python memory profiling
pip install memory-profiler
python -m memory_profiler scripts/test_memory.py
```

#### GPU Profiling
```bash
# Monitor GPU usage
nvidia-smi -l 1

# Detailed GPU profiling
nvtop  # If available
```

### Database Troubleshooting

#### Neo4j Issues
```bash
# Check Neo4j status
curl http://localhost:7474/db/data/

# Neo4j browser
# Open http://localhost:7474 in browser

# Check Neo4j logs
docker-compose logs neo4j

# Reset Neo4j database
docker-compose down
docker volume rm aura_neo4j_data
docker-compose up -d neo4j
```

#### Milvus Issues
```bash
# Check Milvus status
curl http://localhost:19530/health

# Milvus logs
docker-compose logs milvus

# Reset Milvus database
docker-compose down
docker volume rm aura_milvus_data
docker-compose up -d milvus
```

### Configuration Debugging

#### Validate Configuration
```bash
# Check configuration syntax
python scripts/validate_config.py

# Test configuration loading
python -c "
import yaml
with open('config/llm_config.yaml') as f:
    config = yaml.safe_load(f)
    print('Config loaded successfully')
"
```

#### Environment Variables
```bash
# Check environment variables
env | grep AURA
docker-compose config  # Shows resolved configuration
```

## Recovery Procedures

### Complete System Reset

If AURA is completely broken, follow these steps:

```bash
# 1. Stop all services
docker-compose down

# 2. Remove all containers and volumes
docker-compose down -v
docker system prune -a

# 3. Remove data directories
rm -rf data/ logs/ .cache/

# 4. Reset configuration
cp .env.example .env
# Edit .env with your settings

# 5. Restart from scratch
./scripts/one_click_setup.sh
```

### Partial Recovery

#### Reset Specific Components

**Reset Memory System**:
```bash
docker-compose stop aura-memory-service milvus
docker volume rm aura_milvus_data
docker-compose up -d milvus aura-memory-service
```

**Reset Knowledge Base**:
```bash
docker-compose stop aura-knowledge-service neo4j
docker volume rm aura_neo4j_data
docker-compose up -d neo4j aura-knowledge-service
```

**Reset User Authentication**:
```bash
rm data/auth.db
python scripts/init_auth_db.py
python scripts/manage_users.py create --username admin --email admin@example.com --role admin
```

### Backup and Restore

#### Create Backup
```bash
# Full system backup
python scripts/backup.py --full --output backup_$(date +%Y%m%d).tar.gz

# Specific component backup
python scripts/backup.py --memory --output memory_backup.tar.gz
python scripts/backup.py --knowledge --output knowledge_backup.tar.gz
```

#### Restore from Backup
```bash
# Full restore
python scripts/restore.py --backup-file backup_20240115.tar.gz

# Specific component restore
python scripts/restore.py --memory --backup-file memory_backup.tar.gz
```

## Getting Help

### Self-Help Resources

1. **Check Documentation**: Review user guide and API docs
2. **Search Issues**: Look for similar problems on GitHub
3. **Community Forum**: Ask questions in our Discord
4. **Log Analysis**: Review error logs for clues

### Reporting Issues

When reporting issues, include:

1. **System Information**:
   ```bash
   # Run system info script
   python scripts/system_info.py
   ```

2. **Error Logs**:
   ```bash
   # Collect recent logs
   tail -n 100 logs/aura.log > error_logs.txt
   docker-compose logs --tail=100 > docker_logs.txt
   ```

3. **Configuration**:
   ```bash
   # Sanitized configuration (remove sensitive data)
   python scripts/export_config.py --sanitize
   ```

4. **Steps to Reproduce**: Detailed steps that led to the issue

5. **Expected vs Actual Behavior**: What you expected vs what happened

### Emergency Contacts

- **Critical Issues**: Create GitHub issue with "urgent" label
- **Security Issues**: Email security@aura.ai
- **Community Support**: Discord server
- **Documentation Issues**: GitHub documentation repository

## Prevention

### Regular Maintenance

```bash
# Weekly maintenance script
#!/bin/bash
# Update AURA
git pull origin main
docker-compose pull

# Clean up old data
python scripts/cleanup.py --older-than 7d

# Backup data
python scripts/backup.py --incremental

# Check system health
python scripts/health_check.py

# Update logs
logrotate /etc/logrotate.d/aura
```

### Monitoring Setup

```bash
# Set up monitoring alerts
python scripts/setup_monitoring.py

# Configure log rotation
sudo cp config/logrotate.conf /etc/logrotate.d/aura

# Set up automated backups
crontab -e
# Add: 0 2 * * * /path/to/aura/scripts/backup.py --incremental
```

### Best Practices

1. **Regular Updates**: Keep AURA and dependencies updated
2. **Monitor Resources**: Watch CPU, memory, and disk usage
3. **Backup Data**: Regular automated backups
4. **Log Monitoring**: Set up log alerts for errors
5. **Security Updates**: Keep system and Docker updated
6. **Configuration Management**: Version control your configuration
7. **Testing**: Test changes in development environment first

---

Remember: Most issues can be resolved by checking logs, verifying configuration, and ensuring adequate system resources. When in doubt, try the "turn it off and on again" approach with `docker-compose down && docker-compose up -d`! 🔧