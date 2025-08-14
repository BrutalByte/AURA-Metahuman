#!/usr/bin/env python3
"""
Production Readiness Validation Script for AURA Program Freeze
Validates security configurations, backup procedures, and monitoring systems
"""

import os
import json
import subprocess
import yaml
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
import sys

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

@dataclass
class ValidationResult:
    """Validation result data structure."""
    check_name: str
    category: str
    status: str  # passed, failed, warning
    message: str
    details: Dict[str, Any] = field(default_factory=dict)

class ProductionReadinessValidator:
    """Production readiness validation framework."""
    
    def __init__(self):
        self.results: List[ValidationResult] = []
        self.logger = self._setup_logging()
        
    def _setup_logging(self) -> logging.Logger:
        """Setup logging for validation."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        return logging.getLogger(__name__)
    
    def run_all_validations(self) -> Dict[str, Any]:
        """Run all production readiness validations."""
        self.logger.info("Starting production readiness validation")
        
        # Security validations
        self._validate_security_configurations()
        self._validate_container_isolation()
        self._validate_secrets_management()
        self._validate_network_security()
        
        # Backup and recovery validations
        self._validate_backup_procedures()
        self._validate_recovery_procedures()
        self._validate_data_persistence()
        
        # Monitoring and alerting validations
        self._validate_monitoring_systems()
        self._validate_alerting_configuration()
        self._validate_logging_configuration()
        
        # Deployment validations
        self._validate_deployment_configuration()
        self._validate_environment_configuration()
        self._validate_resource_limits()
        
        return self._generate_validation_report()
    
    def _validate_security_configurations(self):
        """Validate security configurations."""
        self.logger.info("Validating security configurations")
        
        # Check environment variables for sensitive data
        self._check_env_security()
        
        # Check configuration files for security settings
        self._check_config_security()
        
        # Check Docker security settings
        self._check_docker_security()
        
        # Check file permissions
        self._check_file_permissions()
    
    def _check_env_security(self):
        """Check environment variable security."""
        env_file = project_root / ".env"
        
        if not env_file.exists():
            self.results.append(ValidationResult(
                check_name="env_file_exists",
                category="security",
                status="warning",
                message=".env file not found - using defaults may be insecure"
            ))
            return
        
        # Check for secure password generation
        with open(env_file, 'r') as f:
            env_content = f.read()
        
        security_checks = [
            ("NEO4J_PASSWORD", "Neo4j password should be set"),
            ("JWT_SECRET", "JWT secret should be configured"),
            ("ENCRYPTION_KEY", "Encryption key should be set")
        ]
        
        for var_name, message in security_checks:
            if var_name not in env_content:
                self.results.append(ValidationResult(
                    check_name=f"env_{var_name.lower()}",
                    category="security",
                    status="warning",
                    message=f"{message}: {var_name} not found in .env"
                ))
            elif f"{var_name}=password" in env_content or f"{var_name}=123" in env_content:
                self.results.append(ValidationResult(
                    check_name=f"env_{var_name.lower()}_weak",
                    category="security",
                    status="failed",
                    message=f"Weak {var_name} detected - should use strong password"
                ))
            else:
                self.results.append(ValidationResult(
                    check_name=f"env_{var_name.lower()}",
                    category="security",
                    status="passed",
                    message=f"{var_name} is configured"
                ))
    
    def _check_config_security(self):
        """Check configuration file security."""
        config_dir = project_root / "config"
        
        if not config_dir.exists():
            self.results.append(ValidationResult(
                check_name="config_dir_exists",
                category="security",
                status="warning",
                message="Config directory not found"
            ))
            return
        
        # Check for security-related configurations
        security_configs = [
            "webserver_config.yaml",
            "auth_config.yaml"
        ]
        
        for config_file in security_configs:
            config_path = config_dir / config_file
            if config_path.exists():
                try:
                    with open(config_path, 'r') as f:
                        config = yaml.safe_load(f)
                    
                    # Check for security settings
                    if 'security' in config:
                        self.results.append(ValidationResult(
                            check_name=f"config_security_{config_file}",
                            category="security",
                            status="passed",
                            message=f"Security configuration found in {config_file}"
                        ))
                    else:
                        self.results.append(ValidationResult(
                            check_name=f"config_security_{config_file}",
                            category="security",
                            status="warning",
                            message=f"No security section in {config_file}"
                        ))
                        
                except Exception as e:
                    self.results.append(ValidationResult(
                        check_name=f"config_parse_{config_file}",
                        category="security",
                        status="failed",
                        message=f"Failed to parse {config_file}: {e}"
                    ))
    
    def _check_docker_security(self):
        """Check Docker security configurations."""
        compose_file = project_root / "docker-compose.yml"
        
        if not compose_file.exists():
            self.results.append(ValidationResult(
                check_name="docker_compose_exists",
                category="security",
                status="failed",
                message="docker-compose.yml not found"
            ))
            return
        
        try:
            with open(compose_file, 'r') as f:
                compose_config = yaml.safe_load(f)
            
            services = compose_config.get('services', {})
            
            # Check for security configurations
            security_checks = []
            
            for service_name, service_config in services.items():
                # Check for user specification (not running as root)
                if 'user' in service_config:
                    security_checks.append(f"{service_name} has user specification")
                else:
                    self.results.append(ValidationResult(
                        check_name=f"docker_user_{service_name}",
                        category="security",
                        status="warning",
                        message=f"Service {service_name} may run as root"
                    ))
                
                # Check for read-only root filesystem
                if service_config.get('read_only'):
                    security_checks.append(f"{service_name} has read-only filesystem")
                
                # Check for capability drops
                if 'cap_drop' in service_config:
                    security_checks.append(f"{service_name} drops capabilities")
            
            if security_checks:
                self.results.append(ValidationResult(
                    check_name="docker_security_features",
                    category="security",
                    status="passed",
                    message="Docker security features configured",
                    details={"features": security_checks}
                ))
            else:
                self.results.append(ValidationResult(
                    check_name="docker_security_features",
                    category="security",
                    status="warning",
                    message="Limited Docker security features configured"
                ))
                
        except Exception as e:
            self.results.append(ValidationResult(
                check_name="docker_compose_parse",
                category="security",
                status="failed",
                message=f"Failed to parse docker-compose.yml: {e}"
            ))
    
    def _check_file_permissions(self):
        """Check file permissions for security."""
        sensitive_files = [
            ".env",
            "config/",
            "scripts/",
            "docker-compose.yml"
        ]
        
        for file_path in sensitive_files:
            full_path = project_root / file_path
            
            if full_path.exists():
                # Check if file is world-readable
                stat_info = full_path.stat()
                permissions = oct(stat_info.st_mode)[-3:]
                
                # Check for world-readable permissions (last digit > 4)
                if int(permissions[-1]) >= 4:
                    self.results.append(ValidationResult(
                        check_name=f"file_permissions_{file_path.replace('/', '_')}",
                        category="security",
                        status="warning",
                        message=f"{file_path} is world-readable (permissions: {permissions})"
                    ))
                else:
                    self.results.append(ValidationResult(
                        check_name=f"file_permissions_{file_path.replace('/', '_')}",
                        category="security",
                        status="passed",
                        message=f"{file_path} has secure permissions"
                    ))
    
    def _validate_container_isolation(self):
        """Validate container isolation settings."""
        self.logger.info("Validating container isolation")
        
        # Check if containers are running
        try:
            result = subprocess.run(['docker-compose', 'ps'], 
                                  capture_output=True, text=True, cwd=project_root)
            
            if result.returncode == 0:
                # Check for network isolation
                result = subprocess.run(['docker', 'network', 'ls'], 
                                      capture_output=True, text=True)
                
                if 'aura' in result.stdout:
                    self.results.append(ValidationResult(
                        check_name="container_network_isolation",
                        category="security",
                        status="passed",
                        message="Custom Docker network configured for isolation"
                    ))
                else:
                    self.results.append(ValidationResult(
                        check_name="container_network_isolation",
                        category="security",
                        status="warning",
                        message="Using default Docker network - consider custom network"
                    ))
            else:
                self.results.append(ValidationResult(
                    check_name="container_status",
                    category="security",
                    status="warning",
                    message="Containers not running - cannot validate isolation"
                ))
                
        except Exception as e:
            self.results.append(ValidationResult(
                check_name="container_isolation_check",
                category="security",
                status="failed",
                message=f"Failed to check container isolation: {e}"
            ))
    
    def _validate_secrets_management(self):
        """Validate secrets management."""
        self.logger.info("Validating secrets management")
        
        # Check for Docker secrets usage
        compose_file = project_root / "docker-compose.yml"
        
        if compose_file.exists():
            try:
                with open(compose_file, 'r') as f:
                    compose_config = yaml.safe_load(f)
                
                if 'secrets' in compose_config:
                    self.results.append(ValidationResult(
                        check_name="docker_secrets",
                        category="security",
                        status="passed",
                        message="Docker secrets configured"
                    ))
                else:
                    self.results.append(ValidationResult(
                        check_name="docker_secrets",
                        category="security",
                        status="warning",
                        message="Docker secrets not configured - using environment variables"
                    ))
                    
            except Exception as e:
                self.results.append(ValidationResult(
                    check_name="secrets_validation",
                    category="security",
                    status="failed",
                    message=f"Failed to validate secrets: {e}"
                ))
    
    def _validate_network_security(self):
        """Validate network security settings."""
        self.logger.info("Validating network security")
        
        # Check for exposed ports
        compose_file = project_root / "docker-compose.yml"
        
        if compose_file.exists():
            try:
                with open(compose_file, 'r') as f:
                    compose_config = yaml.safe_load(f)
                
                services = compose_config.get('services', {})
                exposed_ports = []
                
                for service_name, service_config in services.items():
                    if 'ports' in service_config:
                        for port in service_config['ports']:
                            exposed_ports.append(f"{service_name}: {port}")
                
                if exposed_ports:
                    self.results.append(ValidationResult(
                        check_name="exposed_ports",
                        category="security",
                        status="warning",
                        message="Services expose ports to host",
                        details={"exposed_ports": exposed_ports}
                    ))
                else:
                    self.results.append(ValidationResult(
                        check_name="exposed_ports",
                        category="security",
                        status="passed",
                        message="No ports exposed to host"
                    ))
                    
            except Exception as e:
                self.results.append(ValidationResult(
                    check_name="network_security_check",
                    category="security",
                    status="failed",
                    message=f"Failed to check network security: {e}"
                ))
    
    def _validate_backup_procedures(self):
        """Validate backup procedures."""
        self.logger.info("Validating backup procedures")
        
        # Check for backup scripts
        backup_scripts = [
            "scripts/backup.py",
            "scripts/backup.sh",
            "backup.py",
            "backup.sh"
        ]
        
        backup_script_found = False
        for script in backup_scripts:
            script_path = project_root / script
            if script_path.exists():
                backup_script_found = True
                self.results.append(ValidationResult(
                    check_name="backup_script_exists",
                    category="backup",
                    status="passed",
                    message=f"Backup script found: {script}"
                ))
                break
        
        if not backup_script_found:
            self.results.append(ValidationResult(
                check_name="backup_script_exists",
                category="backup",
                status="warning",
                message="No backup script found - manual backup procedures needed"
            ))
        
        # Check for data directories that need backup
        data_dirs = [
            "data/",
            "models/",
            "config/",
            "logs/"
        ]
        
        backup_targets = []
        for data_dir in data_dirs:
            dir_path = project_root / data_dir
            if dir_path.exists():
                backup_targets.append(data_dir)
        
        if backup_targets:
            self.results.append(ValidationResult(
                check_name="backup_targets_identified",
                category="backup",
                status="passed",
                message="Data directories identified for backup",
                details={"backup_targets": backup_targets}
            ))
    
    def _validate_recovery_procedures(self):
        """Validate recovery procedures."""
        self.logger.info("Validating recovery procedures")
        
        # Check for recovery documentation
        recovery_docs = [
            "docs/recovery.md",
            "docs/disaster-recovery.md",
            "RECOVERY.md",
            "docs/backup-recovery.md"
        ]
        
        recovery_doc_found = False
        for doc in recovery_docs:
            doc_path = project_root / doc
            if doc_path.exists():
                recovery_doc_found = True
                self.results.append(ValidationResult(
                    check_name="recovery_documentation",
                    category="backup",
                    status="passed",
                    message=f"Recovery documentation found: {doc}"
                ))
                break
        
        if not recovery_doc_found:
            self.results.append(ValidationResult(
                check_name="recovery_documentation",
                category="backup",
                status="warning",
                message="No recovery documentation found"
            ))
        
        # Check for recovery scripts
        recovery_scripts = [
            "scripts/restore.py",
            "scripts/restore.sh",
            "restore.py",
            "restore.sh"
        ]
        
        recovery_script_found = False
        for script in recovery_scripts:
            script_path = project_root / script
            if script_path.exists():
                recovery_script_found = True
                self.results.append(ValidationResult(
                    check_name="recovery_script_exists",
                    category="backup",
                    status="passed",
                    message=f"Recovery script found: {script}"
                ))
                break
        
        if not recovery_script_found:
            self.results.append(ValidationResult(
                check_name="recovery_script_exists",
                category="backup",
                status="warning",
                message="No recovery script found"
            ))
    
    def _validate_data_persistence(self):
        """Validate data persistence configuration."""
        self.logger.info("Validating data persistence")
        
        compose_file = project_root / "docker-compose.yml"
        
        if compose_file.exists():
            try:
                with open(compose_file, 'r') as f:
                    compose_config = yaml.safe_load(f)
                
                # Check for volumes
                if 'volumes' in compose_config:
                    volumes = compose_config['volumes']
                    self.results.append(ValidationResult(
                        check_name="docker_volumes_configured",
                        category="backup",
                        status="passed",
                        message=f"Docker volumes configured: {list(volumes.keys())}"
                    ))
                else:
                    self.results.append(ValidationResult(
                        check_name="docker_volumes_configured",
                        category="backup",
                        status="warning",
                        message="No Docker volumes configured - data may not persist"
                    ))
                
                # Check services for volume mounts
                services = compose_config.get('services', {})
                services_with_volumes = []
                
                for service_name, service_config in services.items():
                    if 'volumes' in service_config:
                        services_with_volumes.append(service_name)
                
                if services_with_volumes:
                    self.results.append(ValidationResult(
                        check_name="services_with_persistent_data",
                        category="backup",
                        status="passed",
                        message="Services configured with persistent volumes",
                        details={"services": services_with_volumes}
                    ))
                    
            except Exception as e:
                self.results.append(ValidationResult(
                    check_name="data_persistence_check",
                    category="backup",
                    status="failed",
                    message=f"Failed to check data persistence: {e}"
                ))
    
    def _validate_monitoring_systems(self):
        """Validate monitoring systems."""
        self.logger.info("Validating monitoring systems")
        
        # Check for monitoring configuration
        monitoring_configs = [
            "config/monitoring.yaml",
            "config/prometheus.yml",
            "config/grafana.yml"
        ]
        
        monitoring_found = False
        for config in monitoring_configs:
            config_path = project_root / config
            if config_path.exists():
                monitoring_found = True
                self.results.append(ValidationResult(
                    check_name="monitoring_config_exists",
                    category="monitoring",
                    status="passed",
                    message=f"Monitoring configuration found: {config}"
                ))
                break
        
        if not monitoring_found:
            self.results.append(ValidationResult(
                check_name="monitoring_config_exists",
                category="monitoring",
                status="warning",
                message="No monitoring configuration found"
            ))
        
        # Check for health monitoring service
        compose_file = project_root / "docker-compose.yml"
        
        if compose_file.exists():
            try:
                with open(compose_file, 'r') as f:
                    compose_config = yaml.safe_load(f)
                
                services = compose_config.get('services', {})
                
                monitoring_services = [
                    'health-monitoring',
                    'prometheus',
                    'grafana',
                    'monitoring'
                ]
                
                found_monitoring_services = []
                for service_name in services.keys():
                    if any(monitor in service_name.lower() for monitor in monitoring_services):
                        found_monitoring_services.append(service_name)
                
                if found_monitoring_services:
                    self.results.append(ValidationResult(
                        check_name="monitoring_services_configured",
                        category="monitoring",
                        status="passed",
                        message="Monitoring services configured",
                        details={"services": found_monitoring_services}
                    ))
                else:
                    self.results.append(ValidationResult(
                        check_name="monitoring_services_configured",
                        category="monitoring",
                        status="warning",
                        message="No dedicated monitoring services found"
                    ))
                    
            except Exception as e:
                self.results.append(ValidationResult(
                    check_name="monitoring_services_check",
                    category="monitoring",
                    status="failed",
                    message=f"Failed to check monitoring services: {e}"
                ))
    
    def _validate_alerting_configuration(self):
        """Validate alerting configuration."""
        self.logger.info("Validating alerting configuration")
        
        # Check for alerting configuration files
        alerting_configs = [
            "config/alerts.yaml",
            "config/alertmanager.yml",
            "config/notifications.yaml"
        ]
        
        alerting_found = False
        for config in alerting_configs:
            config_path = project_root / config
            if config_path.exists():
                alerting_found = True
                self.results.append(ValidationResult(
                    check_name="alerting_config_exists",
                    category="monitoring",
                    status="passed",
                    message=f"Alerting configuration found: {config}"
                ))
                break
        
        if not alerting_found:
            self.results.append(ValidationResult(
                check_name="alerting_config_exists",
                category="monitoring",
                status="warning",
                message="No alerting configuration found"
            ))
    
    def _validate_logging_configuration(self):
        """Validate logging configuration."""
        self.logger.info("Validating logging configuration")
        
        # Check for log directories
        log_dirs = [
            "logs/",
            "log/",
            "/var/log/aura/"
        ]
        
        log_dir_found = False
        for log_dir in log_dirs:
            log_path = Path(log_dir) if log_dir.startswith('/') else project_root / log_dir
            if log_path.exists():
                log_dir_found = True
                self.results.append(ValidationResult(
                    check_name="log_directory_exists",
                    category="monitoring",
                    status="passed",
                    message=f"Log directory found: {log_dir}"
                ))
                break
        
        if not log_dir_found:
            self.results.append(ValidationResult(
                check_name="log_directory_exists",
                category="monitoring",
                status="warning",
                message="No log directory found"
            ))
        
        # Check for logging configuration
        logging_configs = [
            "config/logging.yaml",
            "config/log_config.yaml",
            "logging.conf"
        ]
        
        logging_config_found = False
        for config in logging_configs:
            config_path = project_root / config
            if config_path.exists():
                logging_config_found = True
                self.results.append(ValidationResult(
                    check_name="logging_config_exists",
                    category="monitoring",
                    status="passed",
                    message=f"Logging configuration found: {config}"
                ))
                break
        
        if not logging_config_found:
            self.results.append(ValidationResult(
                check_name="logging_config_exists",
                category="monitoring",
                status="warning",
                message="No logging configuration found - using defaults"
            ))
    
    def _validate_deployment_configuration(self):
        """Validate deployment configuration."""
        self.logger.info("Validating deployment configuration")
        
        # Check for deployment scripts
        deployment_scripts = [
            "scripts/deploy.py",
            "scripts/deploy.sh",
            "deploy.py",
            "deploy.sh"
        ]
        
        deployment_script_found = False
        for script in deployment_scripts:
            script_path = project_root / script
            if script_path.exists():
                deployment_script_found = True
                self.results.append(ValidationResult(
                    check_name="deployment_script_exists",
                    category="deployment",
                    status="passed",
                    message=f"Deployment script found: {script}"
                ))
                break
        
        if not deployment_script_found:
            self.results.append(ValidationResult(
                check_name="deployment_script_exists",
                category="deployment",
                status="warning",
                message="No deployment script found"
            ))
        
        # Check for environment-specific configurations
        env_configs = [
            "config/production.yaml",
            "config/staging.yaml",
            ".env.production",
            ".env.staging"
        ]
        
        env_config_found = False
        for config in env_configs:
            config_path = project_root / config
            if config_path.exists():
                env_config_found = True
                self.results.append(ValidationResult(
                    check_name="environment_config_exists",
                    category="deployment",
                    status="passed",
                    message=f"Environment-specific configuration found: {config}"
                ))
        
        if not env_config_found:
            self.results.append(ValidationResult(
                check_name="environment_config_exists",
                category="deployment",
                status="warning",
                message="No environment-specific configurations found"
            ))
    
    def _validate_environment_configuration(self):
        """Validate environment configuration."""
        self.logger.info("Validating environment configuration")
        
        # Check for required environment variables
        required_env_vars = [
            "AURA_ENVIRONMENT",
            "AURA_LOG_LEVEL"
        ]
        
        for env_var in required_env_vars:
            if env_var in os.environ:
                self.results.append(ValidationResult(
                    check_name=f"env_var_{env_var.lower()}",
                    category="deployment",
                    status="passed",
                    message=f"Environment variable {env_var} is set"
                ))
            else:
                self.results.append(ValidationResult(
                    check_name=f"env_var_{env_var.lower()}",
                    category="deployment",
                    status="warning",
                    message=f"Environment variable {env_var} not set"
                ))
    
    def _validate_resource_limits(self):
        """Validate resource limits configuration."""
        self.logger.info("Validating resource limits")
        
        compose_file = project_root / "docker-compose.yml"
        
        if compose_file.exists():
            try:
                with open(compose_file, 'r') as f:
                    compose_config = yaml.safe_load(f)
                
                services = compose_config.get('services', {})
                services_with_limits = []
                
                for service_name, service_config in services.items():
                    if 'deploy' in service_config and 'resources' in service_config['deploy']:
                        services_with_limits.append(service_name)
                    elif 'mem_limit' in service_config or 'cpus' in service_config:
                        services_with_limits.append(service_name)
                
                if services_with_limits:
                    self.results.append(ValidationResult(
                        check_name="resource_limits_configured",
                        category="deployment",
                        status="passed",
                        message="Resource limits configured for services",
                        details={"services": services_with_limits}
                    ))
                else:
                    self.results.append(ValidationResult(
                        check_name="resource_limits_configured",
                        category="deployment",
                        status="warning",
                        message="No resource limits configured - may cause resource contention"
                    ))
                    
            except Exception as e:
                self.results.append(ValidationResult(
                    check_name="resource_limits_check",
                    category="deployment",
                    status="failed",
                    message=f"Failed to check resource limits: {e}"
                ))
    
    def _generate_validation_report(self) -> Dict[str, Any]:
        """Generate production readiness validation report."""
        # Categorize results
        results_by_category = {}
        for result in self.results:
            if result.category not in results_by_category:
                results_by_category[result.category] = []
            results_by_category[result.category].append(result)
        
        # Calculate statistics
        total_checks = len(self.results)
        passed_checks = len([r for r in self.results if r.status == "passed"])
        failed_checks = len([r for r in self.results if r.status == "failed"])
        warning_checks = len([r for r in self.results if r.status == "warning"])
        
        # Determine overall readiness
        overall_status = "READY"
        if failed_checks > 0:
            overall_status = "NOT_READY"
        elif warning_checks > failed_checks:
            overall_status = "READY_WITH_WARNINGS"
        
        # Category statistics
        category_stats = {}
        for category, results in results_by_category.items():
            category_stats[category] = {
                "total": len(results),
                "passed": len([r for r in results if r.status == "passed"]),
                "failed": len([r for r in results if r.status == "failed"]),
                "warnings": len([r for r in results if r.status == "warning"])
            }
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "production_readiness": {
                "overall_status": overall_status,
                "summary": {
                    "total_checks": total_checks,
                    "passed": passed_checks,
                    "failed": failed_checks,
                    "warnings": warning_checks,
                    "readiness_score": (passed_checks / total_checks * 100) if total_checks > 0 else 0
                },
                "category_statistics": category_stats,
                "failed_checks": [
                    {
                        "check": r.check_name,
                        "category": r.category,
                        "message": r.message
                    }
                    for r in self.results if r.status == "failed"
                ],
                "warnings": [
                    {
                        "check": r.check_name,
                        "category": r.category,
                        "message": r.message
                    }
                    for r in self.results if r.status == "warning"
                ]
            },
            "detailed_results": [
                {
                    "check_name": r.check_name,
                    "category": r.category,
                    "status": r.status,
                    "message": r.message,
                    "details": r.details
                }
                for r in self.results
            ]
        }
        
        return report

def main():
    """Main function to run production readiness validation."""
    validator = ProductionReadinessValidator()
    
    try:
        report = validator.run_all_validations()
        
        # Save report to file
        report_file = f"production_readiness_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        # Print summary
        readiness = report["production_readiness"]
        print(f"\n{'='*60}")
        print("PRODUCTION READINESS VALIDATION RESULTS")
        print(f"{'='*60}")
        print(f"Overall Status: {readiness['overall_status']}")
        print(f"Readiness Score: {readiness['summary']['readiness_score']:.1f}%")
        print(f"Total Checks: {readiness['summary']['total_checks']}")
        print(f"Passed: {readiness['summary']['passed']}")
        print(f"Failed: {readiness['summary']['failed']}")
        print(f"Warnings: {readiness['summary']['warnings']}")
        print(f"Report saved to: {report_file}")
        
        # Print category breakdown
        print(f"\nCATEGORY BREAKDOWN:")
        for category, stats in readiness["category_statistics"].items():
            print(f"  {category.upper()}:")
            print(f"    Passed: {stats['passed']}/{stats['total']}")
            if stats['failed'] > 0:
                print(f"    Failed: {stats['failed']}")
            if stats['warnings'] > 0:
                print(f"    Warnings: {stats['warnings']}")
        
        # Print failed checks
        if readiness["failed_checks"]:
            print(f"\nFAILED CHECKS:")
            for failed_check in readiness["failed_checks"]:
                print(f"  ❌ {failed_check['category']}/{failed_check['check']}: {failed_check['message']}")
        
        # Print warnings
        if readiness["warnings"]:
            print(f"\nWARNINGS:")
            for warning in readiness["warnings"]:
                print(f"  ⚠️  {warning['category']}/{warning['check']}: {warning['message']}")
        
        # Final status
        if readiness["overall_status"] == "READY":
            print("\n✅ System is ready for production deployment!")
        elif readiness["overall_status"] == "READY_WITH_WARNINGS":
            print("\n⚠️  System is ready for production with warnings - review recommendations")
        else:
            print("\n❌ System is NOT ready for production - address failed checks")
        
        # Exit with appropriate code
        if readiness["summary"]["failed"] > 0:
            sys.exit(1)
        else:
            sys.exit(0)
            
    except Exception as e:
        print(f"Production readiness validation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()