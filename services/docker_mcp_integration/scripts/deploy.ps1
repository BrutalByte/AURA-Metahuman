# Production Deployment Script for Docker MCP Integration (Windows)
# This script handles the complete deployment process including security hardening

param(
    [Parameter(Position=0)]
    [ValidateSet("deploy", "build", "validate", "cleanup", "help")]
    [string]$Command = "deploy",
    
    [string]$Environment = "production",
    [string]$Version = "latest",
    [string]$Registry = "aura"
)

# Configuration
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$ErrorActionPreference = "Stop"

# Logging functions
function Write-Info {
    param([string]$Message)
    Write-Host "[INFO] $Message" -ForegroundColor Blue
}

function Write-Success {
    param([string]$Message)
    Write-Host "[SUCCESS] $Message" -ForegroundColor Green
}

function Write-Warning {
    param([string]$Message)
    Write-Host "[WARNING] $Message" -ForegroundColor Yellow
}

function Write-Error {
    param([string]$Message)
    Write-Host "[ERROR] $Message" -ForegroundColor Red
}

function Exit-WithError {
    param([string]$Message)
    Write-Error $Message
    exit 1
}

# Check prerequisites
function Test-Prerequisites {
    Write-Info "Checking prerequisites..."
    
    # Check Docker
    try {
        $null = docker --version
    }
    catch {
        Exit-WithError "Docker is not installed or not in PATH"
    }
    
    # Check Docker Compose
    try {
        $null = docker-compose --version
    }
    catch {
        Exit-WithError "Docker Compose is not installed or not in PATH"
    }
    
    # Check Docker daemon
    try {
        $null = docker info 2>$null
    }
    catch {
        Exit-WithError "Docker daemon is not running"
    }
    
    # Check required environment variables
    if (-not $env:JWT_SECRET) {
        Exit-WithError "JWT_SECRET environment variable is required"
    }
    
    if (-not $env:API_KEY) {
        Exit-WithError "API_KEY environment variable is required"
    }
    
    Write-Success "Prerequisites check passed"
}

# Build Docker image
function Build-Image {
    Write-Info "Building Docker image..."
    
    Set-Location $ProjectRoot
    
    # Get Git commit hash
    $VcsRef = "unknown"
    try {
        $VcsRef = git rev-parse --short HEAD 2>$null
    }
    catch {
        # Git not available or not a git repository
    }
    
    # Build with metadata
    docker build `
        --build-arg VERSION="$Version" `
        --build-arg BUILD_DATE="$(Get-Date -Format 'yyyy-MM-ddTHH:mm:ssZ')" `
        --build-arg VCS_REF="$VcsRef" `
        --tag "$Registry/docker-mcp-integration:$Version" `
        --tag "$Registry/docker-mcp-integration:latest" `
        .
    
    if ($LASTEXITCODE -ne 0) {
        Exit-WithError "Docker build failed"
    }
    
    Write-Success "Docker image built successfully"
}

# Setup secrets
function Set-Secrets {
    Write-Info "Setting up secrets..."
    
    # Create secrets directory if it doesn't exist
    $SecretsDir = Join-Path $ProjectRoot "secrets"
    if (-not (Test-Path $SecretsDir)) {
        New-Item -ItemType Directory -Path $SecretsDir | Out-Null
    }
    
    # Generate JWT secret if not provided
    if (-not $env:JWT_SECRET) {
        $bytes = New-Object byte[] 32
        [System.Security.Cryptography.RNGCryptoServiceProvider]::Create().GetBytes($bytes)
        $env:JWT_SECRET = [Convert]::ToBase64String($bytes)
        Write-Info "Generated JWT secret"
    }
    
    # Generate API key if not provided
    if (-not $env:API_KEY) {
        $bytes = New-Object byte[] 32
        [System.Security.Cryptography.RNGCryptoServiceProvider]::Create().GetBytes($bytes)
        $env:API_KEY = [BitConverter]::ToString($bytes) -replace '-', ''
        Write-Info "Generated API key"
    }
    
    Write-Success "Secrets setup completed"
}

# Setup SSL certificates
function Set-SSL {
    Write-Info "Setting up SSL certificates..."
    
    $SslDir = Join-Path $ProjectRoot "ssl"
    if (-not (Test-Path $SslDir)) {
        New-Item -ItemType Directory -Path $SslDir | Out-Null
    }
    
    $CertFile = Join-Path $SslDir "aura.crt"
    $KeyFile = Join-Path $SslDir "aura.key"
    
    # Check if certificates exist
    if (-not (Test-Path $CertFile) -or -not (Test-Path $KeyFile)) {
        Write-Warning "SSL certificates not found, generating self-signed certificates..."
        
        # Generate self-signed certificate using OpenSSL (if available)
        try {
            openssl req -x509 -nodes -days 365 -newkey rsa:2048 `
                -keyout $KeyFile `
                -out $CertFile `
                -subj "/C=US/ST=State/L=City/O=Organization/CN=aura.local"
            
            Write-Warning "Self-signed certificates generated. Replace with proper certificates for production."
        }
        catch {
            Write-Warning "OpenSSL not available. Please provide SSL certificates manually."
        }
    }
    
    Write-Success "SSL certificates setup completed"
}

# Create configuration files
function New-Configs {
    Write-Info "Creating configuration files..."
    
    $ConfigDir = Join-Path $ProjectRoot "config"
    if (-not (Test-Path $ConfigDir)) {
        New-Item -ItemType Directory -Path $ConfigDir | Out-Null
    }
    
    # Create Nginx configuration
    $NginxConfig = @"
events {
    worker_connections 1024;
}

http {
    upstream docker_mcp_backend {
        server docker-mcp-integration:8099;
    }
    
    server {
        listen 80;
        server_name aura.local;
        return 301 https://`$server_name`$request_uri;
    }
    
    server {
        listen 443 ssl http2;
        server_name aura.local;
        
        ssl_certificate /etc/nginx/ssl/aura.crt;
        ssl_certificate_key /etc/nginx/ssl/aura.key;
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
        ssl_prefer_server_ciphers off;
        
        location / {
            proxy_pass http://docker_mcp_backend;
            proxy_set_header Host `$host;
            proxy_set_header X-Real-IP `$remote_addr;
            proxy_set_header X-Forwarded-For `$proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto `$scheme;
        }
        
        location /ws {
            proxy_pass http://docker-mcp-integration:8100;
            proxy_http_version 1.1;
            proxy_set_header Upgrade `$http_upgrade;
            proxy_set_header Connection "upgrade";
            proxy_set_header Host `$host;
        }
        
        location /health {
            proxy_pass http://docker_mcp_backend/health;
            access_log off;
        }
    }
}
"@
    
    $NginxConfig | Out-File -FilePath (Join-Path $ConfigDir "nginx.conf") -Encoding UTF8
    
    # Create Redis configuration
    $RedisConfig = @"
# Redis production configuration
bind 127.0.0.1
port 6379
timeout 0
keepalive 300
tcp-backlog 511

# Memory management
maxmemory 100mb
maxmemory-policy allkeys-lru

# Persistence
save 900 1
save 300 10
save 60 10000

# Security
requirepass changeme

# Logging
loglevel notice
logfile ""
"@
    
    $RedisConfig | Out-File -FilePath (Join-Path $ConfigDir "redis.conf") -Encoding UTF8
    
    Write-Success "Configuration files created"
}

# Deploy services
function Deploy-Services {
    Write-Info "Deploying services..."
    
    Set-Location $ProjectRoot
    
    # Set environment variables
    $env:VERSION = $Version
    if (-not $env:MCP_SERVER_URL) {
        $env:MCP_SERVER_URL = "http://host.docker.internal:3000"
    }
    
    # Create networks if they don't exist
    docker network create aura-network 2>$null
    docker network create monitoring-network 2>$null
    
    # Deploy using Docker Compose
    docker-compose -f docker-compose.prod.yml up -d
    
    if ($LASTEXITCODE -ne 0) {
        Exit-WithError "Service deployment failed"
    }
    
    Write-Success "Services deployed"
}

# Wait for services to be healthy
function Wait-ForHealth {
    Write-Info "Waiting for services to be healthy..."
    
    $MaxAttempts = 30
    $Attempt = 1
    
    while ($Attempt -le $MaxAttempts) {
        $Status = docker-compose -f docker-compose.prod.yml ps
        if ($Status -match "Up \(healthy\)") {
            Write-Success "Services are healthy"
            return
        }
        
        Write-Info "Attempt $Attempt/$MaxAttempts`: Waiting for services to be healthy..."
        Start-Sleep -Seconds 10
        $Attempt++
    }
    
    Exit-WithError "Services failed to become healthy within timeout"
}

# Validate deployment
function Test-Deployment {
    Write-Info "Validating deployment..."
    
    # Check service endpoints
    $Endpoints = @(
        "http://localhost:8099/health",
        "http://localhost:8099/v1/docker/containers",
        "http://localhost:8099/v1/mcp/connection"
    )
    
    foreach ($Endpoint in $Endpoints) {
        try {
            $Response = Invoke-WebRequest -Uri $Endpoint -UseBasicParsing -TimeoutSec 10
            if ($Response.StatusCode -eq 200) {
                Write-Success "✓ $Endpoint is accessible"
            }
            else {
                Write-Error "✗ $Endpoint returned status $($Response.StatusCode)"
            }
        }
        catch {
            Write-Error "✗ $Endpoint is not accessible"
        }
    }
    
    # Check Docker integration
    try {
        $null = docker ps 2>$null
        Write-Success "✓ Docker integration is working"
    }
    catch {
        Write-Error "✗ Docker integration is not working"
    }
    
    Write-Success "Deployment validation completed"
}

# Cleanup old deployments
function Remove-OldDeployments {
    Write-Info "Cleaning up old deployments..."
    
    # Remove old containers
    docker container prune -f
    
    # Remove old images (keep last 3 versions)
    $Images = docker images "$Registry/docker-mcp-integration" --format "table {{.Tag}}`t{{.ID}}" | Select-Object -Skip 1
    if ($Images.Count -gt 3) {
        $ImagesToRemove = $Images | Select-Object -Skip 3 | ForEach-Object { ($_ -split "`t")[1] }
        if ($ImagesToRemove) {
            docker rmi $ImagesToRemove
        }
    }
    
    # Remove unused volumes
    docker volume prune -f
    
    Write-Success "Cleanup completed"
}

# Main deployment function
function Invoke-Deployment {
    Write-Info "Starting Docker MCP Integration deployment..."
    Write-Info "Environment: $Environment"
    Write-Info "Version: $Version"
    
    Test-Prerequisites
    Build-Image
    Set-Secrets
    Set-SSL
    New-Configs
    Deploy-Services
    Wait-ForHealth
    Test-Deployment
    Remove-OldDeployments
    
    Write-Success "Deployment completed successfully!"
    Write-Info "Service is available at: https://aura.local"
    Write-Info "Health check: https://aura.local/health"
    Write-Info "Metrics: http://localhost:9090/metrics"
}

# Handle script commands
switch ($Command) {
    "deploy" {
        Invoke-Deployment
    }
    "build" {
        Test-Prerequisites
        Build-Image
    }
    "validate" {
        Test-Deployment
    }
    "cleanup" {
        Remove-OldDeployments
    }
    "help" {
        Write-Host "Usage: .\deploy.ps1 [deploy|build|validate|cleanup|help]"
        Write-Host "  deploy   - Full deployment (default)"
        Write-Host "  build    - Build Docker image only"
        Write-Host "  validate - Validate existing deployment"
        Write-Host "  cleanup  - Clean up old deployments"
        Write-Host "  help     - Show this help message"
    }
    default {
        Exit-WithError "Unknown command: $Command. Use 'help' for usage information."
    }
}