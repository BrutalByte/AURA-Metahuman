#!/usr/bin/env python3
"""
Automated Deployment System for AURA Dependency Manager Enhanced
Provides comprehensive deployment automation with environment management and rollback capabilities
"""

import asyncio
import logging
import time
import json
import yaml
import os
import subprocess
import shutil
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
import tempfile
import hashlib
import tarfile
import docker
import paramiko
from jinja2 import Template, Environment, FileSystemLoader

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DeploymentStage(Enum):
    """Deployment stages."""
    PREPARATION = "preparation"
    VALIDATION = "validation"
    BACKUP = "backup"
    DEPLOYMENT = "deployment"
    VERIFICATION = "verification"
    CLEANUP = "cleanup"
    ROLLBACK = "rollback"

class DeploymentStatus(Enum):
    """Deployment status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"

class Environment(Enum):
    """Deployment environments."""
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TEST = "test"

@dataclass
class DeploymentTarget:
    """Deployment target configuration."""
    name: str
    environment: Environment
    hosts: List[str]
    ssh_config: Dict[str, Any]
    docker_config: Dict[str, Any] = field(default_factory=dict)
    database_config: Dict[str, Any] = field(default_factory=dict)
    load_balancer_config: Dict[str, Any] = field(default_factory=dict)
    monitoring_config: Dict[str, Any] = field(default_factory=dict)

@dataclass
class DeploymentPlan:
    """Deployment execution plan."""
    id: str
    version: str
    target: DeploymentTarget
    artifacts: List[str]
    pre_deployment_tasks: List[Dict[str, Any]] = field(default_factory=list)
    deployment_tasks: List[Dict[str, Any]] = field(default_factory=list)
    post_deployment_tasks: List[Dict[str, Any]] = field(default_factory=list)
    rollback_plan: Optional[Dict[str, Any]] = None
    timeout: int = 3600  # 1 hour default

@dataclass
class DeploymentExecution:
    """Deployment execution state."""
    id: str
    plan_id: str
    status: DeploymentStatus
    current_stage: DeploymentStage
    start_time: datetime
    end_time: Optional[datetime] = None
    logs: List[str] = field(default_factory=list)
    artifacts_deployed: List[str] = field(default_factory=list)
    rollback_data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

class AutomatedDeploymentSystem:
    """Comprehensive automated deployment system."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.deployment_plans: Dict[str, DeploymentPlan] = {}
        self.executions: Dict[str, DeploymentExecution] = {}
        self.deployment_targets: Dict[str, DeploymentTarget] = {}
        
        # Deployment configuration
        self.artifacts_directory = Path(config.get('artifacts_directory', './artifacts'))
        self.templates_directory = Path(config.get('templates_directory', './deployment/templates'))
        self.backup_directory = Path(config.get('backup_directory', './backups'))
        self.logs_directory = Path(config.get('logs_directory', './deployment/logs'))
        
        # Create directories
        for directory in [self.artifacts_directory, self.backup_directory, self.logs_directory]:
            directory.mkdir(parents=True, exist_ok=True)
        
        # Docker client
        try:
            self.docker_client = docker.from_env()
        except Exception as e:
            logger.warning(f"Docker client initialization failed: {e}")
            self.docker_client = None
        
        # Template environment
        self.template_env = Environment(
            loader=FileSystemLoader(str(self.templates_directory)),
            autoescape=True
        )
        
        # Initialize deployment targets
        self._initialize_deployment_targets()
        
        logger.info("Automated deployment system initialized")
    
    def _initialize_deployment_targets(self):
        """Initialize deployment targets from configuration."""
        targets_config = self.config.get('deployment_targets', {})
        
        for target_name, target_config in targets_config.items():
            target = DeploymentTarget(
                name=target_name,
                environment=Environment(target_config['environment']),
                hosts=target_config['hosts'],
                ssh_config=target_config.get('ssh_config', {}),
                docker_config=target_config.get('docker_config', {}),
                database_config=target_config.get('database_config', {}),
                load_balancer_config=target_config.get('load_balancer_config', {}),
                monitoring_config=target_config.get('monitoring_config', {})
            )
            self.deployment_targets[target_name] = target
    
    async def create_deployment_plan(self, version: str, target_name: str, 
                                   custom_config: Dict[str, Any] = None) -> str:
        """Create a deployment plan."""
        if target_name not in self.deployment_targets:
            raise ValueError(f"Deployment target '{target_name}' not found")
        
        target = self.deployment_targets[target_name]
        plan_id = f"deploy_{version}_{target_name}_{int(time.time())}"
        
        # Generate artifacts list
        artifacts = await self._generate_artifacts_list(version, target.environment)
        
        # Create deployment tasks based on environment
        pre_deployment_tasks = self._create_pre_deployment_tasks(target)
        deployment_tasks = self._create_deployment_tasks(target, version)
        post_deployment_tasks = self._create_post_deployment_tasks(target)
        
        # Create rollback plan
        rollback_plan = self._create_rollback_plan(target)
        
        plan = DeploymentPlan(
            id=plan_id,
            version=version,
            target=target,
            artifacts=artifacts,
            pre_deployment_tasks=pre_deployment_tasks,
            deployment_tasks=deployment_tasks,
            post_deployment_tasks=post_deployment_tasks,
            rollback_plan=rollback_plan
        )
        
        # Apply custom configuration
        if custom_config:
            plan = self._apply_custom_config(plan, custom_config)
        
        self.deployment_plans[plan_id] = plan
        
        logger.info(f"Created deployment plan: {plan_id}")
        return plan_id
    
    async def execute_deployment(self, plan_id: str) -> str:
        """Execute a deployment plan."""
        if plan_id not in self.deployment_plans:
            raise ValueError(f"Deployment plan '{plan_id}' not found")
        
        plan = self.deployment_plans[plan_id]
        execution_id = f"exec_{plan_id}_{int(time.time())}"
        
        execution = DeploymentExecution(
            id=execution_id,
            plan_id=plan_id,
            status=DeploymentStatus.PENDING,
            current_stage=DeploymentStage.PREPARATION,
            start_time=datetime.now()
        )
        
        self.executions[execution_id] = execution
        
        # Start deployment in background
        asyncio.create_task(self._execute_deployment_async(execution_id))
        
        logger.info(f"Started deployment execution: {execution_id}")
        return execution_id
    
    async def _execute_deployment_async(self, execution_id: str):
        """Execute deployment asynchronously."""
        execution = self.executions[execution_id]
        plan = self.deployment_plans[execution.plan_id]
        
        try:
            execution.status = DeploymentStatus.IN_PROGRESS
            
            # Stage 1: Preparation
            execution.current_stage = DeploymentStage.PREPARATION
            await self._execute_preparation_stage(execution, plan)
            
            # Stage 2: Validation
            execution.current_stage = DeploymentStage.VALIDATION
            await self._execute_validation_stage(execution, plan)
            
            # Stage 3: Backup
            execution.current_stage = DeploymentStage.BACKUP
            await self._execute_backup_stage(execution, plan)
            
            # Stage 4: Deployment
            execution.current_stage = DeploymentStage.DEPLOYMENT
            await self._execute_deployment_stage(execution, plan)
            
            # Stage 5: Verification
            execution.current_stage = DeploymentStage.VERIFICATION
            await self._execute_verification_stage(execution, plan)
            
            # Stage 6: Cleanup
            execution.current_stage = DeploymentStage.CLEANUP
            await self._execute_cleanup_stage(execution, plan)
            
            execution.status = DeploymentStatus.COMPLETED
            execution.end_time = datetime.now()
            
            logger.info(f"Deployment {execution_id} completed successfully")
            
        except Exception as e:
            execution.status = DeploymentStatus.FAILED
            execution.error = str(e)
            execution.end_time = datetime.now()
            
            logger.error(f"Deployment {execution_id} failed: {e}")
            
            # Attempt rollback
            try:
                await self._execute_rollback(execution, plan)
            except Exception as rollback_error:
                logger.error(f"Rollback failed for {execution_id}: {rollback_error}")
    
    async def _execute_preparation_stage(self, execution: DeploymentExecution, plan: DeploymentPlan):
        """Execute preparation stage."""
        self._log_execution(execution, "Starting preparation stage")
        
        # Validate artifacts
        for artifact in plan.artifacts:
            artifact_path = self.artifacts_directory / artifact
            if not artifact_path.exists():
                raise FileNotFoundError(f"Artifact not found: {artifact}")
        
        # Prepare deployment directory
        deployment_dir = self.artifacts_directory / f"deployment_{execution.id}"
        deployment_dir.mkdir(exist_ok=True)
        
        # Extract and prepare artifacts
        for artifact in plan.artifacts:
            await self._prepare_artifact(artifact, deployment_dir)
        
        # Generate configuration files
        await self._generate_configuration_files(execution, plan, deployment_dir)
        
        self._log_execution(execution, "Preparation stage completed")
    
    async def _execute_validation_stage(self, execution: DeploymentExecution, plan: DeploymentPlan):
        """Execute validation stage."""
        self._log_execution(execution, "Starting validation stage")
        
        # Validate target hosts connectivity
        for host in plan.target.hosts:
            if not await self._validate_host_connectivity(host, plan.target.ssh_config):
                raise ConnectionError(f"Cannot connect to host: {host}")
        
        # Validate Docker environment if needed
        if plan.target.docker_config:
            for host in plan.target.hosts:
                if not await self._validate_docker_environment(host, plan.target):
                    raise RuntimeError(f"Docker environment validation failed on host: {host}")
        
        # Validate database connectivity if needed
        if plan.target.database_config:
            if not await self._validate_database_connectivity(plan.target.database_config):
                raise ConnectionError("Database connectivity validation failed")
        
        # Run pre-deployment tasks
        for task in plan.pre_deployment_tasks:
            await self._execute_task(task, execution, plan)
        
        self._log_execution(execution, "Validation stage completed")
    
    async def _execute_backup_stage(self, execution: DeploymentExecution, plan: DeploymentPlan):
        """Execute backup stage."""
        self._log_execution(execution, "Starting backup stage")
        
        backup_id = f"backup_{execution.id}_{int(time.time())}"
        backup_path = self.backup_directory / backup_id
        backup_path.mkdir(exist_ok=True)
        
        # Backup current deployment
        for host in plan.target.hosts:
            host_backup_path = backup_path / host.replace('.', '_')
            host_backup_path.mkdir(exist_ok=True)
            
            await self._backup_host_deployment(host, plan.target, host_backup_path)
        
        # Backup database if configured
        if plan.target.database_config:
            db_backup_path = backup_path / "database"
            await self._backup_database(plan.target.database_config, db_backup_path)
        
        # Store backup information
        execution.rollback_data['backup_path'] = str(backup_path)
        execution.rollback_data['backup_id'] = backup_id
        
        self._log_execution(execution, f"Backup stage completed: {backup_id}")
    
    async def _execute_deployment_stage(self, execution: DeploymentExecution, plan: DeploymentPlan):
        """Execute deployment stage."""
        self._log_execution(execution, "Starting deployment stage")
        
        deployment_dir = self.artifacts_directory / f"deployment_{execution.id}"
        
        # Deploy to each host
        for host in plan.target.hosts:
            self._log_execution(execution, f"Deploying to host: {host}")
            
            # Upload artifacts
            await self._upload_artifacts(host, plan.target, deployment_dir)
            
            # Execute deployment tasks
            for task in plan.deployment_tasks:
                await self._execute_remote_task(task, host, plan.target, execution)
            
            execution.artifacts_deployed.append(host)
        
        # Update load balancer if configured
        if plan.target.load_balancer_config:
            await self._update_load_balancer(plan.target.load_balancer_config, plan.target.hosts)
        
        self._log_execution(execution, "Deployment stage completed")
    
    async def _execute_verification_stage(self, execution: DeploymentExecution, plan: DeploymentPlan):
        """Execute verification stage."""
        self._log_execution(execution, "Starting verification stage")
        
        # Health checks
        for host in plan.target.hosts:
            if not await self._verify_deployment_health(host, plan.target):
                raise RuntimeError(f"Health check failed for host: {host}")
        
        # Smoke tests
        await self._run_smoke_tests(plan.target)
        
        # Execute post-deployment tasks
        for task in plan.post_deployment_tasks:
            await self._execute_task(task, execution, plan)
        
        self._log_execution(execution, "Verification stage completed")
    
    async def _execute_cleanup_stage(self, execution: DeploymentExecution, plan: DeploymentPlan):
        """Execute cleanup stage."""
        self._log_execution(execution, "Starting cleanup stage")
        
        # Clean up temporary files
        deployment_dir = self.artifacts_directory / f"deployment_{execution.id}"
        if deployment_dir.exists():
            shutil.rmtree(deployment_dir)
        
        # Clean up old backups (keep last 10)
        await self._cleanup_old_backups()
        
        self._log_execution(execution, "Cleanup stage completed")
    
    async def _execute_rollback(self, execution: DeploymentExecution, plan: DeploymentPlan):
        """Execute rollback procedure."""
        self._log_execution(execution, "Starting rollback procedure")
        
        execution.current_stage = DeploymentStage.ROLLBACK
        
        if 'backup_path' not in execution.rollback_data:
            raise RuntimeError("No backup data available for rollback")
        
        backup_path = Path(execution.rollback_data['backup_path'])
        
        # Rollback each host
        for host in plan.target.hosts:
            host_backup_path = backup_path / host.replace('.', '_')
            if host_backup_path.exists():
                await self._rollback_host_deployment(host, plan.target, host_backup_path)
        
        # Rollback database if needed
        db_backup_path = backup_path / "database"
        if db_backup_path.exists() and plan.target.database_config:
            await self._rollback_database(plan.target.database_config, db_backup_path)
        
        execution.status = DeploymentStatus.ROLLED_BACK
        
        self._log_execution(execution, "Rollback procedure completed")
    
    async def _generate_artifacts_list(self, version: str, environment: Environment) -> List[str]:
        """Generate list of artifacts for deployment."""
        artifacts = []
        
        # Core application artifacts
        artifacts.extend([
            f"aura-dependency-manager-{version}.tar.gz",
            f"aura-web-ui-{version}.tar.gz",
            f"aura-config-{version}.tar.gz"
        ])
        
        # Environment-specific artifacts
        if environment == Environment.PRODUCTION:
            artifacts.extend([
                f"aura-monitoring-{version}.tar.gz",
                f"aura-security-{version}.tar.gz"
            ])
        
        return artifacts
    
    def _create_pre_deployment_tasks(self, target: DeploymentTarget) -> List[Dict[str, Any]]:
        """Create pre-deployment tasks."""
        tasks = []
        
        # System preparation
        tasks.append({
            'name': 'system_update',
            'type': 'shell',
            'command': 'sudo apt-get update && sudo apt-get upgrade -y',
            'timeout': 300
        })
        
        # Docker preparation
        if target.docker_config:
            tasks.append({
                'name': 'docker_cleanup',
                'type': 'shell',
                'command': 'docker system prune -f',
                'timeout': 120
            })
        
        # Database preparation
        if target.database_config:
            tasks.append({
                'name': 'database_backup',
                'type': 'database',
                'action': 'backup',
                'config': target.database_config
            })
        
        return tasks
    
    def _create_deployment_tasks(self, target: DeploymentTarget, version: str) -> List[Dict[str, Any]]:
        """Create deployment tasks."""
        tasks = []
        
        # Stop existing services
        tasks.append({
            'name': 'stop_services',
            'type': 'systemctl',
            'action': 'stop',
            'services': ['aura-dependency-manager', 'aura-monitoring', 'nginx']
        })
        
        # Deploy application
        tasks.append({
            'name': 'deploy_application',
            'type': 'shell',
            'command': f'tar -xzf aura-dependency-manager-{version}.tar.gz -C /opt/aura/',
            'timeout': 300
        })
        
        # Update configuration
        tasks.append({
            'name': 'update_configuration',
            'type': 'template',
            'template': 'config_template.yaml',
            'destination': '/etc/aura/config.yaml',
            'variables': target.__dict__
        })
        
        # Database migration
        if target.database_config:
            tasks.append({
                'name': 'database_migration',
                'type': 'shell',
                'command': 'cd /opt/aura && python manage.py migrate',
                'timeout': 600
            })
        
        # Start services
        tasks.append({
            'name': 'start_services',
            'type': 'systemctl',
            'action': 'start',
            'services': ['aura-dependency-manager', 'aura-monitoring', 'nginx']
        })
        
        return tasks
    
    def _create_post_deployment_tasks(self, target: DeploymentTarget) -> List[Dict[str, Any]]:
        """Create post-deployment tasks."""
        tasks = []
        
        # Health checks
        tasks.append({
            'name': 'health_check',
            'type': 'http',
            'url': 'http://localhost:8080/health',
            'expected_status': 200,
            'timeout': 60,
            'retries': 5
        })
        
        # Monitoring setup
        if target.monitoring_config:
            tasks.append({
                'name': 'setup_monitoring',
                'type': 'shell',
                'command': 'systemctl enable prometheus node_exporter',
                'timeout': 60
            })
        
        return tasks
    
    def _create_rollback_plan(self, target: DeploymentTarget) -> Dict[str, Any]:
        """Create rollback plan."""
        return {
            'backup_retention_days': 30,
            'rollback_timeout': 1800,  # 30 minutes
            'verification_required': target.environment == Environment.PRODUCTION,
            'notification_channels': ['email', 'slack'] if target.environment == Environment.PRODUCTION else ['email']
        }   
 def _apply_custom_config(self, plan: DeploymentPlan, custom_config: Dict[str, Any]) -> DeploymentPlan:
        """Apply custom configuration to deployment plan."""
        # Apply timeout override
        if 'timeout' in custom_config:
            plan.timeout = custom_config['timeout']
        
        # Apply custom tasks
        if 'additional_pre_tasks' in custom_config:
            plan.pre_deployment_tasks.extend(custom_config['additional_pre_tasks'])
        
        if 'additional_post_tasks' in custom_config:
            plan.post_deployment_tasks.extend(custom_config['additional_post_tasks'])
        
        return plan
    
    async def _prepare_artifact(self, artifact: str, deployment_dir: Path):
        """Prepare artifact for deployment."""
        artifact_path = self.artifacts_directory / artifact
        
        if artifact.endswith('.tar.gz'):
            # Extract tar.gz files
            with tarfile.open(artifact_path, 'r:gz') as tar:
                tar.extractall(deployment_dir)
        else:
            # Copy other files directly
            shutil.copy2(artifact_path, deployment_dir)
    
    async def _generate_configuration_files(self, execution: DeploymentExecution, 
                                          plan: DeploymentPlan, deployment_dir: Path):
        """Generate configuration files from templates."""
        config_dir = deployment_dir / 'config'
        config_dir.mkdir(exist_ok=True)
        
        # Template variables
        template_vars = {
            'environment': plan.target.environment.value,
            'version': plan.version,
            'hosts': plan.target.hosts,
            'database_config': plan.target.database_config,
            'docker_config': plan.target.docker_config,
            'monitoring_config': plan.target.monitoring_config
        }
        
        # Generate configuration files
        config_templates = [
            'docker-compose.yml.j2',
            'nginx.conf.j2',
            'prometheus.yml.j2',
            'systemd-services.j2'
        ]
        
        for template_name in config_templates:
            try:
                template = self.template_env.get_template(template_name)
                rendered = template.render(**template_vars)
                
                output_file = config_dir / template_name.replace('.j2', '')
                with open(output_file, 'w') as f:
                    f.write(rendered)
                
                self._log_execution(execution, f"Generated config file: {output_file.name}")
                
            except Exception as e:
                logger.warning(f"Failed to generate config from template {template_name}: {e}")
    
    async def _validate_host_connectivity(self, host: str, ssh_config: Dict[str, Any]) -> bool:
        """Validate SSH connectivity to host."""
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            ssh.connect(
                hostname=host,
                username=ssh_config.get('username', 'ubuntu'),
                key_filename=ssh_config.get('key_file'),
                password=ssh_config.get('password'),
                timeout=10
            )
            
            # Test command execution
            stdin, stdout, stderr = ssh.exec_command('echo "connectivity_test"')
            result = stdout.read().decode().strip()
            
            ssh.close()
            
            return result == "connectivity_test"
            
        except Exception as e:
            logger.error(f"Host connectivity validation failed for {host}: {e}")
            return False
    
    async def _validate_docker_environment(self, host: str, target: DeploymentTarget) -> bool:
        """Validate Docker environment on host."""
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            ssh.connect(
                hostname=host,
                username=target.ssh_config.get('username', 'ubuntu'),
                key_filename=target.ssh_config.get('key_file'),
                timeout=10
            )
            
            # Check Docker installation
            stdin, stdout, stderr = ssh.exec_command('docker --version')
            docker_version = stdout.read().decode().strip()
            
            if not docker_version.startswith('Docker version'):
                return False
            
            # Check Docker Compose
            stdin, stdout, stderr = ssh.exec_command('docker-compose --version')
            compose_version = stdout.read().decode().strip()
            
            ssh.close()
            
            return 'docker-compose version' in compose_version
            
        except Exception as e:
            logger.error(f"Docker environment validation failed for {host}: {e}")
            return False
    
    async def _validate_database_connectivity(self, db_config: Dict[str, Any]) -> bool:
        """Validate database connectivity."""
        try:
            import psycopg2
            
            conn = psycopg2.connect(
                host=db_config.get('host', 'localhost'),
                port=db_config.get('port', 5432),
                database=db_config.get('database'),
                user=db_config.get('username'),
                password=db_config.get('password'),
                connect_timeout=10
            )
            
            cursor = conn.cursor()
            cursor.execute('SELECT 1')
            result = cursor.fetchone()
            
            cursor.close()
            conn.close()
            
            return result[0] == 1
            
        except Exception as e:
            logger.error(f"Database connectivity validation failed: {e}")
            return False
    
    async def _execute_task(self, task: Dict[str, Any], execution: DeploymentExecution, 
                          plan: DeploymentPlan):
        """Execute a deployment task."""
        task_name = task.get('name', 'unnamed_task')
        task_type = task.get('type', 'shell')
        
        self._log_execution(execution, f"Executing task: {task_name}")
        
        try:
            if task_type == 'shell':
                await self._execute_shell_task(task)
            elif task_type == 'systemctl':
                await self._execute_systemctl_task(task)
            elif task_type == 'http':
                await self._execute_http_task(task)
            elif task_type == 'template':
                await self._execute_template_task(task)
            elif task_type == 'database':
                await self._execute_database_task(task)
            else:
                raise ValueError(f"Unknown task type: {task_type}")
            
            self._log_execution(execution, f"Task completed: {task_name}")
            
        except Exception as e:
            self._log_execution(execution, f"Task failed: {task_name} - {str(e)}")
            raise
    
    async def _execute_remote_task(self, task: Dict[str, Any], host: str, 
                                 target: DeploymentTarget, execution: DeploymentExecution):
        """Execute a task on a remote host."""
        task_name = task.get('name', 'unnamed_task')
        
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            ssh.connect(
                hostname=host,
                username=target.ssh_config.get('username', 'ubuntu'),
                key_filename=target.ssh_config.get('key_file'),
                timeout=30
            )
            
            if task.get('type') == 'shell':
                command = task.get('command', '')
                stdin, stdout, stderr = ssh.exec_command(command)
                
                # Wait for command completion
                exit_status = stdout.channel.recv_exit_status()
                
                if exit_status != 0:
                    error_output = stderr.read().decode()
                    raise RuntimeError(f"Command failed with exit code {exit_status}: {error_output}")
                
                output = stdout.read().decode()
                self._log_execution(execution, f"Task {task_name} output: {output}")
            
            elif task.get('type') == 'systemctl':
                action = task.get('action', 'start')
                services = task.get('services', [])
                
                for service in services:
                    command = f"sudo systemctl {action} {service}"
                    stdin, stdout, stderr = ssh.exec_command(command)
                    exit_status = stdout.channel.recv_exit_status()
                    
                    if exit_status != 0:
                        error_output = stderr.read().decode()
                        raise RuntimeError(f"Systemctl command failed: {error_output}")
            
            ssh.close()
            
        except Exception as e:
            self._log_execution(execution, f"Remote task failed on {host}: {task_name} - {str(e)}")
            raise
    
    async def _execute_shell_task(self, task: Dict[str, Any]):
        """Execute shell task locally."""
        command = task.get('command', '')
        timeout = task.get('timeout', 300)
        
        process = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
            
            if process.returncode != 0:
                raise RuntimeError(f"Command failed: {stderr.decode()}")
            
            return stdout.decode()
            
        except asyncio.TimeoutError:
            process.kill()
            raise RuntimeError(f"Command timed out after {timeout} seconds")
    
    async def _execute_systemctl_task(self, task: Dict[str, Any]):
        """Execute systemctl task."""
        action = task.get('action', 'start')
        services = task.get('services', [])
        
        for service in services:
            command = f"sudo systemctl {action} {service}"
            await self._execute_shell_task({'command': command, 'timeout': 60})
    
    async def _execute_http_task(self, task: Dict[str, Any]):
        """Execute HTTP health check task."""
        import aiohttp
        
        url = task.get('url')
        expected_status = task.get('expected_status', 200)
        timeout = task.get('timeout', 30)
        retries = task.get('retries', 3)
        
        for attempt in range(retries):
            try:
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as session:
                    async with session.get(url) as response:
                        if response.status == expected_status:
                            return
                        else:
                            raise RuntimeError(f"HTTP check failed: expected {expected_status}, got {response.status}")
            
            except Exception as e:
                if attempt == retries - 1:
                    raise
                await asyncio.sleep(5)  # Wait before retry
    
    async def _execute_template_task(self, task: Dict[str, Any]):
        """Execute template generation task."""
        template_name = task.get('template')
        destination = task.get('destination')
        variables = task.get('variables', {})
        
        template = self.template_env.get_template(template_name)
        rendered = template.render(**variables)
        
        with open(destination, 'w') as f:
            f.write(rendered)
    
    async def _execute_database_task(self, task: Dict[str, Any]):
        """Execute database task."""
        action = task.get('action')
        config = task.get('config', {})
        
        if action == 'backup':
            # Database backup logic would go here
            pass
        elif action == 'migrate':
            # Database migration logic would go here
            pass
    
    async def _upload_artifacts(self, host: str, target: DeploymentTarget, deployment_dir: Path):
        """Upload artifacts to remote host."""
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            ssh.connect(
                hostname=host,
                username=target.ssh_config.get('username', 'ubuntu'),
                key_filename=target.ssh_config.get('key_file'),
                timeout=30
            )
            
            sftp = ssh.open_sftp()
            
            # Create remote directory
            remote_dir = '/tmp/aura_deployment'
            try:
                sftp.mkdir(remote_dir)
            except:
                pass  # Directory might already exist
            
            # Upload files
            for local_file in deployment_dir.rglob('*'):
                if local_file.is_file():
                    relative_path = local_file.relative_to(deployment_dir)
                    remote_file = f"{remote_dir}/{relative_path}"
                    
                    # Create remote directories if needed
                    remote_file_dir = os.path.dirname(remote_file)
                    try:
                        sftp.makedirs(remote_file_dir)
                    except:
                        pass
                    
                    sftp.put(str(local_file), remote_file)
            
            sftp.close()
            ssh.close()
            
        except Exception as e:
            raise RuntimeError(f"Failed to upload artifacts to {host}: {e}")
    
    async def _backup_host_deployment(self, host: str, target: DeploymentTarget, backup_path: Path):
        """Backup current deployment on host."""
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            ssh.connect(
                hostname=host,
                username=target.ssh_config.get('username', 'ubuntu'),
                key_filename=target.ssh_config.get('key_file'),
                timeout=30
            )
            
            # Create backup archive on remote host
            backup_command = "tar -czf /tmp/aura_backup.tar.gz -C /opt/aura ."
            stdin, stdout, stderr = ssh.exec_command(backup_command)
            exit_status = stdout.channel.recv_exit_status()
            
            if exit_status != 0:
                raise RuntimeError(f"Backup creation failed: {stderr.read().decode()}")
            
            # Download backup
            sftp = ssh.open_sftp()
            sftp.get('/tmp/aura_backup.tar.gz', str(backup_path / 'deployment_backup.tar.gz'))
            sftp.close()
            
            # Cleanup remote backup file
            ssh.exec_command('rm /tmp/aura_backup.tar.gz')
            
            ssh.close()
            
        except Exception as e:
            raise RuntimeError(f"Failed to backup deployment on {host}: {e}")
    
    async def _backup_database(self, db_config: Dict[str, Any], backup_path: Path):
        """Backup database."""
        try:
            backup_file = backup_path / 'database_backup.sql'
            
            # Create database backup using pg_dump
            command = f"pg_dump -h {db_config.get('host', 'localhost')} " \
                     f"-p {db_config.get('port', 5432)} " \
                     f"-U {db_config.get('username')} " \
                     f"-d {db_config.get('database')} " \
                     f"-f {backup_file}"
            
            env = os.environ.copy()
            env['PGPASSWORD'] = db_config.get('password', '')
            
            process = await asyncio.create_subprocess_shell(
                command,
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                raise RuntimeError(f"Database backup failed: {stderr.decode()}")
            
        except Exception as e:
            raise RuntimeError(f"Failed to backup database: {e}")
    
    async def _update_load_balancer(self, lb_config: Dict[str, Any], hosts: List[str]):
        """Update load balancer configuration."""
        # This would integrate with specific load balancer APIs
        # For now, just log the action
        logger.info(f"Updating load balancer with hosts: {hosts}")
    
    async def _verify_deployment_health(self, host: str, target: DeploymentTarget) -> bool:
        """Verify deployment health on host."""
        try:
            # Check if services are running
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            ssh.connect(
                hostname=host,
                username=target.ssh_config.get('username', 'ubuntu'),
                key_filename=target.ssh_config.get('key_file'),
                timeout=30
            )
            
            # Check service status
            services = ['aura-dependency-manager', 'nginx']
            for service in services:
                stdin, stdout, stderr = ssh.exec_command(f"systemctl is-active {service}")
                status = stdout.read().decode().strip()
                
                if status != 'active':
                    ssh.close()
                    return False
            
            ssh.close()
            return True
            
        except Exception as e:
            logger.error(f"Health verification failed for {host}: {e}")
            return False
    
    async def _run_smoke_tests(self, target: DeploymentTarget):
        """Run smoke tests against deployment."""
        # Basic smoke tests
        test_endpoints = [
            'http://localhost:8080/health',
            'http://localhost:8080/api/v1/status'
        ]
        
        for endpoint in test_endpoints:
            await self._execute_http_task({
                'url': endpoint,
                'expected_status': 200,
                'timeout': 30,
                'retries': 3
            })
    
    async def _rollback_host_deployment(self, host: str, target: DeploymentTarget, backup_path: Path):
        """Rollback deployment on host."""
        try:
            ssh = paramiko.SSHClient()
            ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            ssh.connect(
                hostname=host,
                username=target.ssh_config.get('username', 'ubuntu'),
                key_filename=target.ssh_config.get('key_file'),
                timeout=30
            )
            
            # Upload backup
            sftp = ssh.open_sftp()
            sftp.put(str(backup_path / 'deployment_backup.tar.gz'), '/tmp/aura_rollback.tar.gz')
            sftp.close()
            
            # Stop services
            ssh.exec_command('sudo systemctl stop aura-dependency-manager nginx')
            
            # Restore backup
            restore_command = "sudo tar -xzf /tmp/aura_rollback.tar.gz -C /opt/aura/"
            stdin, stdout, stderr = ssh.exec_command(restore_command)
            exit_status = stdout.channel.recv_exit_status()
            
            if exit_status != 0:
                raise RuntimeError(f"Rollback restore failed: {stderr.read().decode()}")
            
            # Start services
            ssh.exec_command('sudo systemctl start aura-dependency-manager nginx')
            
            # Cleanup
            ssh.exec_command('rm /tmp/aura_rollback.tar.gz')
            
            ssh.close()
            
        except Exception as e:
            raise RuntimeError(f"Failed to rollback deployment on {host}: {e}")
    
    async def _rollback_database(self, db_config: Dict[str, Any], backup_path: Path):
        """Rollback database."""
        try:
            backup_file = backup_path / 'database_backup.sql'
            
            # Restore database from backup
            command = f"psql -h {db_config.get('host', 'localhost')} " \
                     f"-p {db_config.get('port', 5432)} " \
                     f"-U {db_config.get('username')} " \
                     f"-d {db_config.get('database')} " \
                     f"-f {backup_file}"
            
            env = os.environ.copy()
            env['PGPASSWORD'] = db_config.get('password', '')
            
            process = await asyncio.create_subprocess_shell(
                command,
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                raise RuntimeError(f"Database rollback failed: {stderr.decode()}")
            
        except Exception as e:
            raise RuntimeError(f"Failed to rollback database: {e}")
    
    async def _cleanup_old_backups(self):
        """Clean up old backup files."""
        try:
            # Keep only the last 10 backups
            backup_dirs = sorted(
                [d for d in self.backup_directory.iterdir() if d.is_dir()],
                key=lambda x: x.stat().st_mtime,
                reverse=True
            )
            
            for old_backup in backup_dirs[10:]:
                shutil.rmtree(old_backup)
                logger.info(f"Cleaned up old backup: {old_backup.name}")
                
        except Exception as e:
            logger.warning(f"Failed to cleanup old backups: {e}")
    
    def _log_execution(self, execution: DeploymentExecution, message: str):
        """Log execution message."""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_message = f"[{timestamp}] {message}"
        execution.logs.append(log_message)
        logger.info(f"[{execution.id}] {message}")
    
    def get_deployment_status(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """Get deployment execution status."""
        execution = self.executions.get(execution_id)
        if not execution:
            return None
        
        return {
            'execution_id': execution.id,
            'plan_id': execution.plan_id,
            'status': execution.status.value,
            'current_stage': execution.current_stage.value,
            'start_time': execution.start_time.isoformat(),
            'end_time': execution.end_time.isoformat() if execution.end_time else None,
            'duration': (execution.end_time - execution.start_time).total_seconds() if execution.end_time else None,
            'artifacts_deployed': execution.artifacts_deployed,
            'error': execution.error,
            'logs': execution.logs[-10:]  # Last 10 log entries
        }
    
    def list_deployments(self, limit: int = 50) -> List[Dict[str, Any]]:
        """List recent deployments."""
        executions = sorted(
            self.executions.values(),
            key=lambda x: x.start_time,
            reverse=True
        )[:limit]
        
        return [
            {
                'execution_id': execution.id,
                'plan_id': execution.plan_id,
                'status': execution.status.value,
                'start_time': execution.start_time.isoformat(),
                'duration': (execution.end_time - execution.start_time).total_seconds() if execution.end_time else None
            }
            for execution in executions
        ]
    
    async def rollback_deployment(self, execution_id: str) -> bool:
        """Manually trigger rollback for a deployment."""
        execution = self.executions.get(execution_id)
        if not execution:
            return False
        
        plan = self.deployment_plans.get(execution.plan_id)
        if not plan:
            return False
        
        try:
            await self._execute_rollback(execution, plan)
            return True
        except Exception as e:
            logger.error(f"Manual rollback failed for {execution_id}: {e}")
            return False

# Global deployment system instance
_deployment_system_instance = None

def get_deployment_system(config: Dict[str, Any] = None) -> AutomatedDeploymentSystem:
    """Get the global deployment system instance."""
    global _deployment_system_instance
    
    if _deployment_system_instance is None:
        if config is None:
            config = {
                'artifacts_directory': './artifacts',
                'templates_directory': './deployment/templates',
                'backup_directory': './backups',
                'logs_directory': './deployment/logs',
                'deployment_targets': {
                    'staging': {
                        'environment': 'staging',
                        'hosts': ['staging-01.example.com'],
                        'ssh_config': {
                            'username': 'ubuntu',
                            'key_file': '~/.ssh/id_rsa'
                        }
                    },
                    'production': {
                        'environment': 'production',
                        'hosts': ['prod-01.example.com', 'prod-02.example.com'],
                        'ssh_config': {
                            'username': 'ubuntu',
                            'key_file': '~/.ssh/id_rsa'
                        },
                        'database_config': {
                            'host': 'db.example.com',
                            'port': 5432,
                            'database': 'aura_prod',
                            'username': 'aura_user'
                        }
                    }
                }
            }
        _deployment_system_instance = AutomatedDeploymentSystem(config)
    
    return _deployment_system_instance

if __name__ == "__main__":
    # Example usage
    async def main():
        config = {
            'artifacts_directory': './test_artifacts',
            'deployment_targets': {
                'test': {
                    'environment': 'test',
                    'hosts': ['localhost'],
                    'ssh_config': {
                        'username': 'testuser',
                        'key_file': '~/.ssh/test_key'
                    }
                }
            }
        }
        
        deployment_system = AutomatedDeploymentSystem(config)
        
        # Create deployment plan
        plan_id = await deployment_system.create_deployment_plan('2.0.0', 'test')
        print(f"Created deployment plan: {plan_id}")
        
        # Execute deployment
        execution_id = await deployment_system.execute_deployment(plan_id)
        print(f"Started deployment execution: {execution_id}")
        
        # Monitor deployment
        while True:
            status = deployment_system.get_deployment_status(execution_id)
            if status:
                print(f"Status: {status['status']} - Stage: {status['current_stage']}")
                
                if status['status'] in ['completed', 'failed', 'rolled_back']:
                    break
            
            await asyncio.sleep(5)
        
        print("Deployment finished")
    
    asyncio.run(main())