#!/usr/bin/env python3
"""
AURA Dependency Manager Deployment Script

This script handles the deployment of the Dependency Manager Enhancements
including configuration setup, database migration, and service validation.
"""

import os
import sys
import json
import yaml
import shutil
import argparse
import subprocess
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

class DependencyManagerDeployer:
    """Handles deployment of the Dependency Manager Enhancements."""
    
    def __init__(self, environment: str = "production"):
        self.environment = environment
        self.project_root = Path(__file__).parent.parent
        self.config_dir = self.project_root / "config"
        self.data_dir = self.project_root / "data" / "dependency_manager"
        self.backup_dir = self.project_root / "backups" / "dependency_manager"
        self.logs_dir = self.project_root / "logs"
        
        # Ensure directories exist
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
    
    def load_config(self) -> Dict:
        """Load configuration for the specified environment."""
        config_file = self.config_dir / "dependency_manager_config.yaml"
        template_file = self.config_dir / "dependency_manager_config_template.yaml"
        
        if not config_file.exists():
            if template_file.exists():
                print(f"Creating config from template...")
                shutil.copy(template_file, config_file)
            else:
                raise FileNotFoundError("No configuration file or template found")
        
        with open(config_file, 'r') as f:
            config = yaml.safe_load(f)
        
        # Apply environment-specific overrides
        if 'environment_overrides' in config and self.environment in config['environment_overrides']:
            overrides = config['environment_overrides'][self.environment]
            config = self._merge_config(config, overrides)
        
        # Apply environment variable overrides
        config = self._apply_env_overrides(config)
        
        return config
    
    def _merge_config(self, base: Dict, overrides: Dict) -> Dict:
        """Recursively merge configuration overrides."""
        result = base.copy()
        
        for key, value in overrides.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._merge_config(result[key], value)
            else:
                result[key] = value
        
        return result
    
    def _apply_env_overrides(self, config: Dict) -> Dict:
        """Apply environment variable overrides."""
        prefix = "DEPENDENCY_MANAGER_"
        
        for env_var, value in os.environ.items():
            if env_var.startswith(prefix):
                # Convert DEPENDENCY_MANAGER_SERVICE_PORT to ['service', 'port']
                keys = env_var[len(prefix):].lower().split('_')
                
                # Navigate to the config section
                current = config
                for key in keys[:-1]:
                    if key not in current:
                        current[key] = {}
                    current = current[key]
                
                # Set the value (try to convert to appropriate type)
                final_key = keys[-1]
                try:
                    # Try to parse as JSON first (handles booleans, numbers, etc.)
                    current[final_key] = json.loads(value)
                except json.JSONDecodeError:
                    # Fall back to string
                    current[final_key] = value
        
        return config
    
    def validate_config(self, config: Dict) -> List[str]:
        """Validate configuration and return list of issues."""
        issues = []
        
        # Required sections
        required_sections = ['service', 'database', 'api']
        for section in required_sections:
            if section not in config:
                issues.append(f"Missing required configuration section: {section}")
        
        # Service configuration
        if 'service' in config:
            service_config = config['service']
            if 'port' not in service_config:
                issues.append("Missing service.port configuration")
            elif not isinstance(service_config['port'], int) or service_config['port'] <= 0:
                issues.append("service.port must be a positive integer")
        
        # Database configuration
        if 'database' in config:
            db_config = config['database']
            if 'data_directory' not in db_config:
                issues.append("Missing database.data_directory configuration")
        
        # Production-specific validations
        if self.environment == 'production':
            if config.get('service', {}).get('debug', False):
                issues.append("Debug mode should be disabled in production")
            
            if not config.get('api', {}).get('authentication', {}).get('enabled', False):
                issues.append("Authentication should be enabled in production")
            
            if not config.get('security', {}).get('encryption', {}).get('enabled', False):
                issues.append("Encryption should be enabled in production")
        
        return issues
    
    def create_database_migration(self, config: Dict) -> bool:
        """Create database migration scripts if needed."""
        data_dir = Path(config['database']['data_directory'])
        data_dir.mkdir(parents=True, exist_ok=True)
        
        # Create initial data structure if it doesn't exist
        dependency_relations_file = data_dir / "dependency_relations.json"
        if not dependency_relations_file.exists():
            initial_data = {
                "dependency_relations": [],
                "config": {
                    "cascade_threshold": config.get('analysis', {}).get('risk_assessment', {}).get('cascade_threshold', 0.7),
                    "max_parallel_recoveries": config.get('simulation', {}).get('parameters', {}).get('parallel_recovery_limit', 3),
                    "dependency_timeout": 30.0
                },
                "metadata": {
                    "version": "1.0.0",
                    "created_at": datetime.now().isoformat(),
                    "last_updated": datetime.now().isoformat()
                }
            }
            
            with open(dependency_relations_file, 'w') as f:
                json.dump(initial_data, f, indent=2)
            
            print(f"Created initial database file: {dependency_relations_file}")
        
        # Create other required data files
        data_files = [
            "predictions.json",
            "simulations.json", 
            "suggestions.json",
            "metrics.json"
        ]
        
        for filename in data_files:
            file_path = data_dir / filename
            if not file_path.exists():
                with open(file_path, 'w') as f:
                    json.dump({"data": [], "metadata": {"created_at": datetime.now().isoformat()}}, f, indent=2)
                print(f"Created data file: {file_path}")
        
        return True
    
    def backup_existing_data(self, config: Dict) -> Optional[str]:
        """Create backup of existing data before deployment."""
        data_dir = Path(config['database']['data_directory'])
        if not data_dir.exists():
            return None
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"dependency_manager_backup_{timestamp}"
        backup_path = self.backup_dir / backup_name
        
        try:
            shutil.copytree(data_dir, backup_path)
            print(f"Created backup: {backup_path}")
            return str(backup_path)
        except Exception as e:
            print(f"Warning: Failed to create backup: {e}")
            return None
    
    def install_dependencies(self) -> bool:
        """Install required Python dependencies."""
        requirements_file = self.project_root / "services" / "health_monitoring_service" / "requirements.txt"
        
        if not requirements_file.exists():
            print("Warning: requirements.txt not found, skipping dependency installation")
            return True
        
        try:
            print("Installing Python dependencies...")
            subprocess.run([
                sys.executable, "-m", "pip", "install", "-r", str(requirements_file)
            ], check=True, capture_output=True, text=True)
            print("Dependencies installed successfully")
            return True
        except subprocess.CalledProcessError as e:
            print(f"Failed to install dependencies: {e}")
            print(f"Error output: {e.stderr}")
            return False
    
    def setup_feature_toggles(self, config: Dict) -> Dict:
        """Setup feature toggles based on environment and configuration."""
        features = config.get('service', {}).get('features', {})
        
        # Environment-specific feature defaults
        if self.environment == 'development':
            features.setdefault('visualization_enabled', True)
            features.setdefault('prediction_enabled', True)
            features.setdefault('simulation_enabled', True)
            features.setdefault('adaptive_learning_enabled', True)
            features.setdefault('suggestion_system_enabled', True)
            features.setdefault('real_time_updates_enabled', True)
        elif self.environment == 'staging':
            features.setdefault('visualization_enabled', True)
            features.setdefault('prediction_enabled', True)
            features.setdefault('simulation_enabled', False)  # Disable in staging
            features.setdefault('adaptive_learning_enabled', True)
            features.setdefault('suggestion_system_enabled', False)  # Disable in staging
            features.setdefault('real_time_updates_enabled', True)
        elif self.environment == 'production':
            # All features enabled by default in production
            features.setdefault('visualization_enabled', True)
            features.setdefault('prediction_enabled', True)
            features.setdefault('simulation_enabled', True)
            features.setdefault('adaptive_learning_enabled', True)
            features.setdefault('suggestion_system_enabled', True)
            features.setdefault('real_time_updates_enabled', True)
        
        # Save feature toggle configuration
        feature_config_file = self.config_dir / f"features_{self.environment}.json"
        with open(feature_config_file, 'w') as f:
            json.dump(features, f, indent=2)
        
        print(f"Feature toggles configured for {self.environment}:")
        for feature, enabled in features.items():
            status = "✓" if enabled else "✗"
            print(f"  {status} {feature}")
        
        return features
    
    def validate_deployment(self, config: Dict) -> bool:
        """Validate the deployment by running health checks."""
        print("Validating deployment...")
        
        # Check if service is running
        service_url = f"http://{config['service']['host']}:{config['service']['port']}"
        
        try:
            import requests
            
            # Health check
            response = requests.get(f"{service_url}/health", timeout=10)
            if response.status_code != 200:
                print(f"Health check failed: {response.status_code}")
                return False
            
            # API endpoints check
            endpoints_to_check = [
                "/api/v1/dependencies/graph",
                "/api/v1/dependencies/predictions",
                "/api/v1/dependencies/risk-assessment"
            ]
            
            for endpoint in endpoints_to_check:
                try:
                    response = requests.get(f"{service_url}{endpoint}", timeout=5)
                    if response.status_code not in [200, 404]:  # 404 is OK for empty data
                        print(f"Endpoint check failed for {endpoint}: {response.status_code}")
                        return False
                except requests.RequestException as e:
                    print(f"Endpoint check failed for {endpoint}: {e}")
                    return False
            
            print("✓ All validation checks passed")
            return True
            
        except ImportError:
            print("Warning: requests library not available, skipping HTTP validation")
            return True
        except Exception as e:
            print(f"Validation failed: {e}")
            return False
    
    def generate_deployment_report(self, config: Dict, backup_path: Optional[str], 
                                 features: Dict) -> str:
        """Generate deployment report."""
        report = f"""
# Dependency Manager Deployment Report

**Environment:** {self.environment}
**Deployment Time:** {datetime.now().isoformat()}
**Configuration File:** {self.config_dir / 'dependency_manager_config.yaml'}

## Service Configuration
- **Host:** {config['service']['host']}
- **Port:** {config['service']['port']}
- **Debug Mode:** {config['service']['debug']}

## Features Enabled
"""
        
        for feature, enabled in features.items():
            status = "✓" if enabled else "✗"
            report += f"- {status} {feature.replace('_', ' ').title()}\n"
        
        report += f"""
## Data Storage
- **Data Directory:** {config['database']['data_directory']}
- **Backup Directory:** {config['database']['backup_directory']}
"""
        
        if backup_path:
            report += f"- **Backup Created:** {backup_path}\n"
        
        report += f"""
## Security
- **Authentication:** {'Enabled' if config.get('api', {}).get('authentication', {}).get('enabled') else 'Disabled'}
- **Encryption:** {'Enabled' if config.get('security', {}).get('encryption', {}).get('enabled') else 'Disabled'}
- **Rate Limiting:** {'Enabled' if config.get('api', {}).get('rate_limiting', {}).get('enabled') else 'Disabled'}

## Monitoring
- **Metrics Collection:** {'Enabled' if config.get('monitoring', {}).get('metrics', {}).get('enabled') else 'Disabled'}
- **Health Checks:** {'Enabled' if config.get('monitoring', {}).get('health_checks', {}).get('enabled') else 'Disabled'}
- **Audit Logging:** {'Enabled' if config.get('security', {}).get('audit', {}).get('enabled') else 'Disabled'}

## Next Steps
1. Verify service is running: `curl http://{config['service']['host']}:{config['service']['port']}/health`
2. Check logs: `tail -f {self.logs_dir}/dependency_manager.log`
3. Access web interface: `http://{config['service']['host']}:{config['service']['port']}/`
4. Review API documentation: `/docs` endpoint

## Rollback Instructions
If issues occur, you can rollback using:
```bash
python scripts/deploy_dependency_manager.py --rollback {backup_path if backup_path else 'latest'}
```
"""
        
        report_file = self.logs_dir / f"deployment_report_{self.environment}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        with open(report_file, 'w') as f:
            f.write(report)
        
        print(f"Deployment report saved: {report_file}")
        return str(report_file)
    
    def rollback(self, backup_path: str) -> bool:
        """Rollback to a previous backup."""
        if backup_path == 'latest':
            # Find the latest backup
            backups = list(self.backup_dir.glob("dependency_manager_backup_*"))
            if not backups:
                print("No backups found for rollback")
                return False
            backup_path = str(max(backups, key=os.path.getctime))
        
        backup_dir = Path(backup_path)
        if not backup_dir.exists():
            print(f"Backup directory not found: {backup_path}")
            return False
        
        try:
            config = self.load_config()
            data_dir = Path(config['database']['data_directory'])
            
            # Remove current data
            if data_dir.exists():
                shutil.rmtree(data_dir)
            
            # Restore from backup
            shutil.copytree(backup_dir, data_dir)
            print(f"Rollback completed from: {backup_path}")
            return True
            
        except Exception as e:
            print(f"Rollback failed: {e}")
            return False
    
    def deploy(self) -> bool:
        """Execute the complete deployment process."""
        print(f"Starting Dependency Manager deployment for {self.environment} environment...")
        
        try:
            # Load and validate configuration
            config = self.load_config()
            issues = self.validate_config(config)
            
            if issues:
                print("Configuration validation failed:")
                for issue in issues:
                    print(f"  ✗ {issue}")
                return False
            
            print("✓ Configuration validated")
            
            # Create backup
            backup_path = self.backup_existing_data(config)
            
            # Install dependencies
            if not self.install_dependencies():
                print("Failed to install dependencies")
                return False
            
            # Setup database
            if not self.create_database_migration(config):
                print("Failed to setup database")
                return False
            
            print("✓ Database setup completed")
            
            # Setup feature toggles
            features = self.setup_feature_toggles(config)
            
            # Validate deployment
            if not self.validate_deployment(config):
                print("Deployment validation failed")
                return False
            
            # Generate report
            report_file = self.generate_deployment_report(config, backup_path, features)
            
            print(f"\n✓ Deployment completed successfully!")
            print(f"Service URL: http://{config['service']['host']}:{config['service']['port']}")
            print(f"Report: {report_file}")
            
            return True
            
        except Exception as e:
            print(f"Deployment failed: {e}")
            return False

def main():
    parser = argparse.ArgumentParser(description="Deploy AURA Dependency Manager Enhancements")
    parser.add_argument(
        "--environment", "-e",
        choices=["development", "staging", "production"],
        default="production",
        help="Deployment environment"
    )
    parser.add_argument(
        "--rollback", "-r",
        help="Rollback to specified backup (use 'latest' for most recent)"
    )
    parser.add_argument(
        "--validate-only", "-v",
        action="store_true",
        help="Only validate configuration without deploying"
    )
    
    args = parser.parse_args()
    
    deployer = DependencyManagerDeployer(args.environment)
    
    if args.rollback:
        success = deployer.rollback(args.rollback)
        sys.exit(0 if success else 1)
    
    if args.validate_only:
        try:
            config = deployer.load_config()
            issues = deployer.validate_config(config)
            
            if issues:
                print("Configuration validation failed:")
                for issue in issues:
                    print(f"  ✗ {issue}")
                sys.exit(1)
            else:
                print("✓ Configuration is valid")
                sys.exit(0)
        except Exception as e:
            print(f"Validation failed: {e}")
            sys.exit(1)
    
    success = deployer.deploy()
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()