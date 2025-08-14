# AURA Troubleshooting Guide

This guide covers common issues and their solutions.

## Antivirus and Security Software Issues

### Slow Build Times or Development Issues
**Symptoms**: 
- npm install takes >5 minutes
- Python imports fail randomly
- Docker builds are extremely slow
- File system watch doesn't detect changes
- Random permission errors

**Cause**: Antivirus software scanning development files in real-time

**Solution**:
1. **Automated Setup (Windows Defender)**:
   ```cmd
   # Run as Administrator
   scripts\setup_antivirus_exclusions.bat
   ```

2. **Manual Setup**: Add these exclusions to your antivirus:
   - AURA project directory (entire folder)
   - `C:\Program Files\nodejs`
   - `C:\Program Files\Docker`
   - Python installation directories
   - `node_modules` folders
   - `.venv_aura` directory

3. **Verify Exclusions**:
   ```powershell
   # Check Windows Defender exclusions
   Get-MpPreference | Select-Object -ExpandProperty ExclusionPath
   ```

**See**: [Complete Antivirus Exclusions Guide](ANTIVIRUS_EXCLUSIONS.md)

### False Positive Detections
**Symptoms**: Development tools or generated files flagged as malware
**Solution**:
- Add process exclusions for `node.exe`, `python.exe`, `docker.exe`
- Whitelist the AURA project directory
- Temporarily disable real-time protection during development (re-enable after)

## Installation Issues

### Docker Issues

#### Docker Daemon Not Running
**Symptoms**: `Cannot connect to the Docker daemon`
**Solution**:
```bash
# Linux/macOS
sudo systemctl start docker

# Windows
# Start Docker Desktop application
```

#### Port Already in Use
**Symptoms**: `Port 8080 is already allocated`
**Solution**:
```bash
# Find what's using the port
netstat -tulpn | grep :8080  # Linux/macOS
netstat -ano | findstr :8080  # Windows

# Kill the process or change ports in .env
echo "LLM_SERVICE_PORT=8081" >> .env
```

#### Permission Denied
**Symptoms**: `Permission denied while trying to connect to Docker`
**Solution**:
```bash
# Add user to docker group (Linux)
sudo usermod -aG docker $USER
newgrp docker

# Or run with sudo (not recommended for production)
sudo docker-compose up -d
```

### Python Environment Issues

#### Python Version Mismatch
**Symptoms**: `Python 3.10+ required`
**Solution**:
```bash
# Install Python 3.10+ using pyenv
curl https://pyenv.run | bash
pyenv install 3.11.0
pyenv local 3.11.0
```

#### Virtual Environment Issues
**Symptoms**: `ModuleNotFoundError` or package conflicts
**Solution**:
```bash
# Clean and recreate virtual environment
rm -rf .venv_aura
python -m venv .venv_aura
source .venv_aura/bin/activate
pip install --upgrade pip
pip install -r requirements-desktop.txt
```

#### gRPC Generation Fails
**Symptoms**: `grpc_tools not found` or `protoc command failed`
**Solution**:
```bash
# Install grpc tools
pip install grpcio-tools

# Manual generation if script fails
python -m grpc_tools.protoc \
  --proto_path=protos \
  --python_out=services/speech_service/grpc_generated \
  --grpc_python_out=services/speech_service/grpc_generated \
  protos/speech.proto
```

## Runtime Issues

### Service Startup Problems

#### Services Fail to Start
**Symptoms**: Services show as "Offline" in desktop app
**Diagnosis**:
```bash
# Check service logs
docker-compose logs speech_service
docker-compose logs llm_service

# Check service health
curl http://localhost:8080/health
curl http://localhost:50052/health
```

**Common Solutions**:
```bash
# Restart specific service
docker-compose restart speech_service

# Rebuild if code changed
docker-compose build speech_service
docker-compose up -d speech_service

# Check resource usage
docker stats
```

#### GPU Not Detected
**Symptoms**: Services fall back to CPU mode
**Solution**:
```bash
# Check NVIDIA Docker runtime
docker run --rm --gpus all nvidia/cuda:11.0-base nvidia-smi

# Install nvidia-container-toolkit if missing
# Ubuntu/Debian:
curl -s -L https://nvidia.github.io/nvidia-container-runtime/gpgkey | sudo apt-key add -
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-container-runtime/$distribution/nvidia-container-runtime.list | sudo tee /etc/apt/sources.list.d/nvidia-container-runtime.list
sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
sudo systemctl restart docker
```

#### Out of Memory Errors
**Symptoms**: Services crash with OOM errors
**Solution**:
```bash
# Reduce GPU memory usage in .env
echo "VLLM_GPU_UTILIZATION=0.5" >> .env

# Or switch to CPU mode
echo "AURA_DEVICE=cpu" >> .env

# Restart services
docker-compose down && docker-compose up -d
```

### Application Issues

#### Desktop App Won't Start
**Symptoms**: PyQt6 errors or blank window
**Solution**:
```bash
# Check PyQt6 installation
pip install --upgrade PyQt6 PyQt6-WebEngine

# Linux: Install system dependencies
sudo apt-get install python3-pyqt6 python3-pyqt6.qtwebengine

# macOS: Install via Homebrew
brew install pyqt6

# Windows: Ensure Visual C++ Redistributable is installed
```

#### Web UI Not Loading
**Symptoms**: Blank page at http://localhost:8090
**Solution**:
```bash
# Check if web server is running
curl http://localhost:8090/health

# Rebuild web UI
cd aura_web_ui
npm install
npm run build
cd ..

# Restart web server
docker-compose restart aura_web_server
```

#### Setup Wizard Issues
**Symptoms**: Setup wizard not appearing or failing validation
**Solution**:
```bash
# Check setup wizard API
curl http://localhost:8090/api/v1/setup/status

# Validate configuration manually
curl -X POST http://localhost:8090/api/v1/setup/validate \
  -H "Content-Type: application/json" \
  -d '{"step": "environment", "data": {}}'

# Reset setup wizard state
curl -X POST http://localhost:8090/api/v1/setup/reset
```

#### Service Management Interface Issues
**Symptoms**: Service status not updating or controls not working
**Solution**:
```bash
# Check service management API
curl http://localhost:8090/api/v1/services/status

# Test service restart functionality
curl -X POST http://localhost:8090/api/v1/services/llm_service/restart

# Check WebSocket connection for real-time updates
# Open browser dev tools and check WebSocket connections
```

#### Chat Not Working
**Symptoms**: Messages don't send or no responses
**Diagnosis**:
```bash
# Test LLM service directly
curl -X POST http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "mistralai/Mistral-7B-Instruct-v0.1",
    "messages": [{"role": "user", "content": "Hello"}]
  }'
```

**Solutions**:
- Check LLM service logs: `docker-compose logs llm_service`
- Verify model is downloaded: `docker-compose exec llm_service ls /app/models`
- Check available memory: `docker stats llm_service`

## Performance Issues

### Slow Response Times
**Symptoms**: Long delays in chat responses
**Solutions**:
```bash
# Check resource usage
docker stats

# Optimize GPU memory
echo "VLLM_GPU_UTILIZATION=0.8" >> .env

# Use smaller model
echo "VLLM_MODEL=microsoft/DialoGPT-small" >> .env

# Enable model caching
echo "HF_HUB_CACHE=/app/.cache/huggingface" >> .env
```

### High Memory Usage
**Symptoms**: System becomes unresponsive
**Solutions**:
```bash
# Limit Docker memory usage
echo "COMPOSE_DOCKER_CLI_BUILD=1" >> .env
echo "DOCKER_BUILDKIT=1" >> .env

# Add memory limits to docker-compose.yml
# deploy:
#   resources:
#     limits:
#       memory: 4G
```

## Network Issues

### Service Communication Failures
**Symptoms**: Services can't reach each other
**Solution**:
```bash
# Check Docker network
docker network ls
docker network inspect aura_default

# Test service connectivity
docker-compose exec llm_service ping memory_service
docker-compose exec llm_service curl http://memory_service:8000/health
```

### External API Failures
**Symptoms**: Search or other external features don't work
**Solution**:
```bash
# Test API keys
curl -H "X-Subscription-Token: $BRAVE_API_KEY" \
  "https://api.search.brave.com/res/v1/web/search?q=test"

# Check firewall/proxy settings
curl -v https://api.search.brave.com
```

### Docker MCP Integration Issues

#### MCP Server Not Found
**Symptoms**: Docker MCP Integration service shows "MCP server unavailable"
**Solution**:
```bash
# Check if Docker Desktop is running
docker info

# Verify MCP Server is enabled in Docker Desktop
# Settings → Features in development → Enable MCP Server

# Test MCP Server connectivity from host
curl http://localhost:3000/health  # or your configured MCP port

# Test from container
docker-compose exec docker_mcp_integration curl http://host.docker.internal:3000/health
```

#### Docker Socket Access Denied
**Symptoms**: "Permission denied" when accessing Docker socket
**Solution**:
```bash
# Check Docker socket permissions
ls -la /var/run/docker.sock

# Ensure socket is mounted in docker-compose.yml
# volumes:
#   - /var/run/docker.sock:/var/run/docker.sock:ro

# Test socket access from container
docker-compose exec docker_mcp_integration ls -la /var/run/docker.sock
```

#### Container Information Not Available
**Symptoms**: Empty container lists or missing container details
**Diagnosis**:
```bash
# Check Docker MCP Integration service logs
docker-compose logs docker_mcp_integration

# Test Docker API access
docker-compose exec docker_mcp_integration docker ps

# Test MCP connection
curl http://localhost:8096/v1/mcp/connection
```

**Solutions**:
```bash
# Restart Docker MCP Integration service
docker-compose restart docker_mcp_integration

# Check service configuration
docker-compose exec docker_mcp_integration env | grep -E "(DOCKER|MCP)"

# Verify network connectivity
docker-compose exec docker_mcp_integration ping host.docker.internal
```

#### MCP Authentication Failures
**Symptoms**: "Authentication failed" or "Unauthorized" errors
**Solution**:
```bash
# Check MCP authentication token in .env
grep MCP_AUTH_TOKEN .env

# Test without authentication first
curl http://localhost:8096/v1/mcp/server

# Verify token format and validity
# Check Docker Desktop MCP Server documentation for token requirements
```

#### Container Self-Awareness Not Working
**Symptoms**: AURA can't see its own services or containers
**Diagnosis**:
```bash
# Check if AURA containers are properly labeled
docker ps --filter "label=com.docker.compose.project=aura"

# Test container discovery
curl http://localhost:8096/v1/docker/containers | jq '.containers[] | select(.is_aura_service == true)'
```

**Solutions**:
```bash
# Ensure containers have proper labels in docker-compose.yml
# labels:
#   - "aura.service.type=llm"
#   - "com.docker.compose.service=llm_service"

# Restart services to apply labels
docker-compose down && docker-compose up -d
```

#### Performance Issues with Container Monitoring
**Symptoms**: High CPU/memory usage from Docker MCP Integration service
**Solution**:
```bash
# Check cache configuration
curl http://localhost:8096/status | jq '.components.cache'

# Adjust cache settings in service configuration
# Reduce polling frequency for container stats
# Increase cache TTL values

# Monitor resource usage
docker stats docker_mcp_integration
```

## Data Issues

### Neo4j Connection Problems
**Symptoms**: Knowledge graph features don't work
**Solution**:
```bash
# Check Neo4j status
docker-compose logs neo4j

# Access Neo4j browser
open http://localhost:7474
# Login: neo4j / your_password_from_.env

# Reset Neo4j data if corrupted
docker-compose down
docker volume rm aura_neo4j_data
docker-compose up -d neo4j
```

### Vector Database Issues
**Symptoms**: Memory/search features don't work
**Solution**:
```bash
# Check ChromaDB/Milvus status
docker-compose logs memory_service
docker-compose logs milvus-standalone

# Reset vector database
docker-compose down
docker volume rm aura_vector_db
docker-compose up -d memory_service
```

## Development Issues

### Code Changes Not Reflected
**Symptoms**: Changes don't appear after restart
**Solution**:
```bash
# Rebuild specific service
docker-compose build speech_service
docker-compose up -d speech_service

# Force rebuild without cache
docker-compose build --no-cache speech_service
```

### gRPC Code Out of Sync
**Symptoms**: gRPC communication errors after proto changes
**Solution**:
```bash
# Regenerate all gRPC code
bash scripts/generate_grpc.sh

# Or manually for specific service
python -m grpc_tools.protoc \
  --proto_path=protos \
  --python_out=services/speech_service/grpc_generated \
  --grpc_python_out=services/speech_service/grpc_generated \
  protos/speech.proto
```

## Getting More Help

### Diagnostic Commands
```bash
# System information
python scripts/system_info.py

# Service health check
python scripts/health_check.py

# Log collection
bash scripts/collect_logs.sh
```

### Log Locations
- **Desktop App**: `aura_desktop_app.log`
- **Docker Services**: `docker-compose logs <service_name>`
- **Neo4j**: `docker-compose logs neo4j`
- **System**: `/var/log/docker/` (Linux)

### Reporting Issues
When reporting issues, please include:
1. Operating system and version
2. Python and Node.js versions
3. Docker and Docker Compose versions
4. Relevant log output
5. Steps to reproduce
6. Expected vs actual behavior

### Community Support
- **GitHub Issues**: For bugs and feature requests
- **Discord**: For real-time help and discussion
- **Documentation**: Check all docs in `/docs` folder

### System Resource Monitoring

**Disk Usage Monitoring**:
```bash
# Check disk usage
docker-compose exec llm_service df -h

# Monitor disk I/O
docker-compose exec llm_service iostat -x 1
```

### Log Analysis

**Centralized Log Collection**:
```bash
# Collect all service logs with timestamps
docker-compose logs -t > aura_full_logs.txt

# Filter logs by service and time
docker-compose logs --since="1h" llm_service

# Search for specific errors
docker-compose logs | grep -i "error\|exception\|failed"
```

**Log Analysis Tools**:
```bash
# Analyze error patterns
grep -c "ERROR" aura_full_logs.txt

# Find most common errors
grep "ERROR" aura_full_logs.txt | sort | uniq -c | sort -nr

# Timeline analysis
grep "ERROR" aura_full_logs.txt | head -20
```

## Diagnostic Tools

AURA includes comprehensive diagnostic tools for troubleshooting and system analysis:

### Deployment Validation
```bash
# Comprehensive deployment validation with structured JSON output (recommended for automation)
python scripts/validate_deployment.py --json > system_info.json

# Human-readable validation report
python scripts/validate_deployment.py
```

**API Endpoint:**
```http
GET /api/v1/diagnostics/deployment
```

### System Health Check
```bash
# Quick health check of all services
python scripts/health_check.py

# Detailed health analysis
curl http://localhost:8097/api/v1/health/status
```

### Log Analysis
```bash
# Collect all service logs with timestamps
docker-compose logs -t > aura_full_logs.txt

# Analyze error patterns
grep -c "ERROR" aura_full_logs.txt

# Find most common errors
grep "ERROR" aura_full_logs.txt | sort | uniq -c | sort -nr
```

## Getting Help

### Before Asking for Help

1. **Run Diagnostics**
   ```bash
   # Collect system information (structured JSON format)
   python scripts/validate_deployment.py --json > system_info.json
   
   # Collect logs
   docker-compose logs > aura_logs.txt
   
   # Check system resources
   docker stats --no-stream > docker_stats.txt
   ```

2. **Document Your Issue**
   - What were you trying to do?
   - What did you expect to happen?
   - What actually happened?
   - What error messages did you see?
   - What troubleshooting steps have you already tried?

3. **Gather Environment Information**
   ```bash
   # System information
   uname -a  # Linux/macOS
   systeminfo  # Windows
   
   # Docker information
   docker version
   docker-compose version
   
   # AURA configuration
   cat .env | grep -v PASSWORD | grep -v TOKEN
   ```

### Information to Include

When reporting issues, please include:

- **System Information**: OS, hardware specs, Docker version
- **AURA Version**: Git commit hash or release version
- **Configuration**: Relevant .env settings (redact sensitive info)
- **Error Messages**: Complete error messages and stack traces
- **Logs**: Relevant service logs showing the issue
- **Steps to Reproduce**: Exact steps that trigger the problem
- **Expected vs Actual**: What you expected vs what happened

### Community Resources

- **GitHub Issues**: Report bugs and feature requests
- **Documentation**: Check docs/ directory for guides
- **Discord/Forum**: Community support and discussions
- **Wiki**: Community-maintained troubleshooting tips

### Professional Support

For enterprise deployments or complex issues:

- **Commercial Support**: Available for production deployments
- **Consulting Services**: Custom deployment and optimization
- **Training**: Team training and best practices workshops

---

## Quick Reference

### Essential Commands

```bash
# System status
docker-compose ps
curl http://localhost:8090/health

# Restart everything
docker-compose down && docker-compose up -d

# View logs
docker-compose logs -f

# System cleanup
docker system prune -a

# Resource monitoring
docker stats
```

### Common Port Mappings

| Service | Internal Port | External Port | Purpose |
|---------|---------------|---------------|---------|
| Web Server | 8090 | 8090 | Main web interface |
| LLM Service | 8091 | 8091 | Language model API |
| Speech Service | 8092 | 8092 | Speech processing |
| Memory Service | 8093 | 8093 | Vector memory |
| Knowledge Service | 8094 | 8094 | Graph database |
| Search Service | 8095 | 8095 | Web search |
| Avatar Service | 8096 | 8096 | Visual avatar |
| Health Monitor | 8097 | 8097 | System monitoring |
| Neo4j | 7687 | 7687 | Graph database |
| Milvus | 19530 | 19530 | Vector database |

### Emergency Recovery

If AURA is completely broken:

```bash
# Nuclear option - complete reset
docker-compose down
docker system prune -a --volumes
docker volume prune

# Remove all AURA data (WARNING: This deletes everything!)
docker volume rm $(docker volume ls -q | grep aura)

# Fresh start
git pull origin main
./scripts/one_click_setup.sh
```

### Performance Optimization Quick Wins

```bash
# Optimize for your system
echo "VLLM_GPU_MEMORY_UTILIZATION=0.8" >> .env
echo "MEMORY_CACHE_SIZE=4GB" >> .env
echo "OMP_NUM_THREADS=4" >> .env

# Restart to apply changes
docker-compose down && docker-compose up -d
```

This troubleshooting guide should help you resolve most common issues with AURA. If you're still having problems after following these steps, please gather the diagnostic information and reach out for help through the appropriate channels.

---
*Last updated: 2025-01-16*\n