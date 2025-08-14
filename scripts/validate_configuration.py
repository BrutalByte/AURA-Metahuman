#!/usr/bin/env python3
"""
AURA Configuration Validation Script
Validates AURA configuration files and environment setup
"""

import os
import sys
import json
import yaml
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

# Add the project root to the path so we can import our modules
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core_modules.configuration_manager import get_configuration_manager, ConfigValidationResult
from core_modules.structured_logging import get_structured_logger


@dataclass
class ValidationReport:
    """Comprehensive validation report"""
    config_file: str
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    suggestions: List[str]
    environment_issues: List[str]
    missing_files: List[str]
    recommendations: List[str]


class ConfigurationValidator:
    """Comprehensive configuration validator"""
    
    def __init__(self):
        self.logger = get_structured_logger("config_validator", "configuration")
        self.config_manager = get_configuration_manager()
    
    def validate_configuration_file(self, config_path: str) -> ValidationReport:
        """Validate a configuration file"""
        config_path = Path(config_path)
        
        # Initialize report
        report = ValidationReport(
            config_file=str(config_path),
            is_valid=False,
            errors=[],
            warnings=[],
            suggestions=[],
            environment_issues=[],
            missing_files=[],
            recommendations=[]
        )
        
        try:
            # Check if file exists
            if not config_path.exists():
                report.errors.append(f"Configuration file not found: {config_path}")
                return report
            
            # Load configuration
            config = self._load_config_file(config_path)
            if config is None:
                report.errors.append(f"Failed to load configuration file: {config_path}")
                return report
            
            # Validate configuration structure
            validation_result = self.config_manager.validate_configuration(config)
            report.errors.extend(validation_result.errors)
            report.warnings.extend(validation_result.warnings)
            report.suggestions.extend(validation_result.suggestions)
            
            # Validate environment variables
            env_validation = self.config_manager.validate_environment_variables(config)
            if not env_validation["is_valid"]:
                for var_info in env_validation["missing_variables"]:
                    report.environment_issues.append(
                        f"Missing environment variable: {var_info['variable']} (used in {var_info['path']})"
                    )
                
                for var_info in env_validation["invalid_variables"]:
                    report.environment_issues.append(
                        f"Invalid environment variable: {var_info['variable']} - {var_info['issue']}"
                    )
                
                report.suggestions.extend(env_validation["suggestions"])
            
            # Check for required files and directories
            self._check_required_files(config, report)
            
            # Generate recommendations
            self._generate_recommendations(config, report)
            
            # Set overall validity
            report.is_valid = (
                len(report.errors) == 0 and 
                len(report.environment_issues) == 0 and
                len(report.missing_files) == 0
            )
            
        except Exception as e:
            report.errors.append(f"Validation failed: {str(e)}")
            self.logger.error("Configuration validation error", 
                            config_file=str(config_path), error=str(e))
        
        return report
    
    def _load_config_file(self, config_path: Path) -> Optional[Dict[str, Any]]:
        """Load configuration file"""
        try:
            if config_path.suffix.lower() in ['.yaml', '.yml']:
                with open(config_path, 'r') as f:
                    return yaml.safe_load(f)
            elif config_path.suffix.lower() == '.json':
                with open(config_path, 'r') as f:
                    return json.load(f)
            else:
                self.logger.error("Unsupported configuration file format", 
                                suffix=config_path.suffix)
                return None
        except Exception as e:
            self.logger.error("Failed to load configuration file", 
                            config_file=str(config_path), error=str(e))
            return None
    
    def _check_required_files(self, config: Dict[str, Any], report: ValidationReport):
        """Check for required files and directories"""
        
        # Check for Docker Compose file
        docker_compose_files = [
            "docker-compose.yml",
            "docker-compose.yaml",
            "compose.yml",
            "compose.yaml"
        ]
        
        docker_compose_found = False
        for filename in docker_compose_files:
            if Path(filename).exists():
                docker_compose_found = True
                break
        
        if not docker_compose_found:
            report.missing_files.append("Docker Compose file (docker-compose.yml)")
        
        # Check for .env file
        if not Path(".env").exists():
            report.warnings.append(".env file not found - using environment variables directly")
        
        # Check service-specific requirements
        services = config.get("services", {})
        
        # Memory service data directory
        memory_config = services.get("memory_service", {})
        if memory_config:
            persist_dir = memory_config.get("persist_directory")
            if persist_dir and not persist_dir.startswith("${"):
                persist_path = Path(persist_dir)
                if not persist_path.exists():
                    report.warnings.append(f"Memory persist directory will be created: {persist_dir}")
        
        # Check for model directories
        models_dir = Path("models")
        if not models_dir.exists():
            report.warnings.append("Models directory not found - will be created on first run")
        
        # Check for logs directory
        logs_dir = Path("logs")
        if not logs_dir.exists():
            report.warnings.append("Logs directory not found - will be created automatically")
    
    def _generate_recommendations(self, config: Dict[str, Any], report: ValidationReport):
        """Generate configuration recommendations"""
        
        environment = config.get("environment", "development")
        services = config.get("services", {})
        
        # Environment-specific recommendations
        if environment == "production":
            if config.get("debug", False):
                report.recommendations.append("Disable debug mode in production")
            
            if not config.get("security", {}).get("enable_auth", False):
                report.recommendations.append("Enable authentication for production deployment")
            
            # Check for GPU configuration
            llm_config = services.get("llm_service", {})
            if llm_config.get("device") == "cpu":
                report.recommendations.append("Consider enabling GPU acceleration for better performance")
        
        # Performance recommendations
        performance = config.get("performance", {})
        if performance:
            cache_size = performance.get("cache_size", 1000)
            if cache_size < 5000 and environment == "production":
                report.recommendations.append("Consider increasing cache size for production")
            
            pool_size = performance.get("connection_pool_size", 10)
            if pool_size < 20 and environment == "production":
                report.recommendations.append("Consider increasing connection pool size for production")
        
        # Service-specific recommendations
        if not services.get("search_service", {}).get("enabled", False):
            report.recommendations.append("Enable search service for enhanced functionality")
        
        if not services.get("speech_service", {}).get("enabled", False):
            report.recommendations.append("Enable speech service for voice interaction")
        
        # Security recommendations
        if environment in ["production", "staging"]:
            security = config.get("security", {})
            if not security:
                report.recommendations.append("Add security configuration for production deployment")
            
            if not security.get("cors_origins"):
                report.recommendations.append("Configure CORS origins for web security")
    
    def validate_environment_setup(self) -> Dict[str, Any]:
        """Validate overall environment setup"""
        issues = []
        warnings = []
        recommendations = []
        
        # Check Python version
        import sys
        if sys.version_info < (3, 10):
            issues.append(f"Python {sys.version_info.major}.{sys.version_info.minor} detected, Python 3.10+ recommended")
        
        # Check virtual environment
        if not (hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix)):
            warnings.append("Not running in a virtual environment")
        
        # Check Docker
        try:
            import subprocess
            result = subprocess.run(["docker", "--version"], capture_output=True, text=True)
            if result.returncode != 0:
                issues.append("Docker is not installed or not accessible")
        except FileNotFoundError:
            issues.append("Docker is not installed")
        
        # Check Docker Compose
        try:
            result = subprocess.run(["docker-compose", "--version"], capture_output=True, text=True)
            if result.returncode != 0:
                warnings.append("Docker Compose not found")
        except FileNotFoundError:
            warnings.append("Docker Compose not found")
        
        # Check required Python packages
        required_packages = [
            "fastapi", "uvicorn", "pydantic", "aiohttp", "psutil", "yaml"
        ]
        
        missing_packages = []
        for package in required_packages:
            try:
                __import__(package)
            except ImportError:
                missing_packages.append(package)
        
        if missing_packages:
            issues.append(f"Missing required packages: {', '.join(missing_packages)}")
        
        # Check system resources
        try:
            import psutil
            
            # Memory check
            memory_gb = psutil.virtual_memory().total / (1024**3)
            if memory_gb < 8:
                warnings.append(f"Low system memory: {memory_gb:.1f}GB (8GB+ recommended)")
            
            # Disk space check
            disk_free_gb = psutil.disk_usage('/').free / (1024**3)
            if disk_free_gb < 20:
                warnings.append(f"Low disk space: {disk_free_gb:.1f}GB free (20GB+ recommended)")
            
            # CPU check
            cpu_count = psutil.cpu_count()
            if cpu_count < 4:
                warnings.append(f"Limited CPU cores: {cpu_count} (4+ recommended)")
        
        except ImportError:
            warnings.append("Cannot check system resources - psutil not available")
        
        # Generate recommendations
        if issues:
            recommendations.append("Fix critical issues before running AURA")
        
        if warnings:
            recommendations.append("Address warnings for optimal performance")
        
        recommendations.extend([
            "Use a virtual environment for Python dependencies",
            "Ensure adequate system resources for AI workloads",
            "Keep Docker and system packages updated"
        ])
        
        return {
            "is_valid": len(issues) == 0,
            "issues": issues,
            "warnings": warnings,
            "recommendations": recommendations
        }
    
    def generate_config_report(self, config_paths: List[str]) -> Dict[str, Any]:
        """Generate comprehensive configuration report"""
        reports = []
        
        for config_path in config_paths:
            report = self.validate_configuration_file(config_path)
            reports.append(report)
        
        # Environment validation
        env_validation = self.validate_environment_setup()
        
        # Overall summary
        total_configs = len(reports)
        valid_configs = sum(1 for r in reports if r.is_valid)
        total_errors = sum(len(r.errors) for r in reports)
        total_warnings = sum(len(r.warnings) for r in reports)
        
        return {
            "summary": {
                "total_configs": total_configs,
                "valid_configs": valid_configs,
                "total_errors": total_errors,
                "total_warnings": total_warnings,
                "environment_valid": env_validation["is_valid"]
            },
            "config_reports": [
                {
                    "file": r.config_file,
                    "is_valid": r.is_valid,
                    "errors": r.errors,
                    "warnings": r.warnings,
                    "suggestions": r.suggestions,
                    "environment_issues": r.environment_issues,
                    "missing_files": r.missing_files,
                    "recommendations": r.recommendations
                }
                for r in reports
            ],
            "environment": env_validation
        }


def print_validation_report(report: ValidationReport):
    """Print human-readable validation report"""
    print(f"\n{'='*60}")
    print(f"Configuration Validation: {report.config_file}")
    print(f"{'='*60}")
    
    # Overall status
    status_icon = "✅" if report.is_valid else "❌"
    print(f"{status_icon} Overall Status: {'VALID' if report.is_valid else 'INVALID'}")
    print()
    
    # Errors
    if report.errors:
        print("❌ ERRORS:")
        for error in report.errors:
            print(f"   • {error}")
        print()
    
    # Environment issues
    if report.environment_issues:
        print("🔧 ENVIRONMENT ISSUES:")
        for issue in report.environment_issues:
            print(f"   • {issue}")
        print()
    
    # Missing files
    if report.missing_files:
        print("📁 MISSING FILES:")
        for file in report.missing_files:
            print(f"   • {file}")
        print()
    
    # Warnings
    if report.warnings:
        print("⚠️  WARNINGS:")
        for warning in report.warnings:
            print(f"   • {warning}")
        print()
    
    # Suggestions
    if report.suggestions:
        print("💡 SUGGESTIONS:")
        for suggestion in report.suggestions:
            print(f"   • {suggestion}")
        print()
    
    # Recommendations
    if report.recommendations:
        print("🎯 RECOMMENDATIONS:")
        for recommendation in report.recommendations:
            print(f"   • {recommendation}")
        print()


def main():
    """Main validation function"""
    parser = argparse.ArgumentParser(description="Validate AURA configuration")
    parser.add_argument("config_files", nargs="*", 
                       help="Configuration files to validate")
    parser.add_argument("--json", action="store_true",
                       help="Output results in JSON format")
    parser.add_argument("--environment-only", action="store_true",
                       help="Only validate environment setup")
    parser.add_argument("--template", 
                       help="Validate against a specific template")
    
    args = parser.parse_args()
    
    validator = ConfigurationValidator()
    
    if args.environment_only:
        # Only validate environment
        env_validation = validator.validate_environment_setup()
        
        if args.json:
            print(json.dumps(env_validation, indent=2))
        else:
            print("\n🔍 ENVIRONMENT VALIDATION")
            print("="*40)
            
            status_icon = "✅" if env_validation["is_valid"] else "❌"
            print(f"{status_icon} Environment: {'VALID' if env_validation['is_valid'] else 'INVALID'}")
            print()
            
            if env_validation["issues"]:
                print("❌ ISSUES:")
                for issue in env_validation["issues"]:
                    print(f"   • {issue}")
                print()
            
            if env_validation["warnings"]:
                print("⚠️  WARNINGS:")
                for warning in env_validation["warnings"]:
                    print(f"   • {warning}")
                print()
            
            if env_validation["recommendations"]:
                print("🎯 RECOMMENDATIONS:")
                for rec in env_validation["recommendations"]:
                    print(f"   • {rec}")
        
        sys.exit(0 if env_validation["is_valid"] else 1)
    
    # Default config files if none provided
    if not args.config_files:
        default_configs = [
            "config/aura_config.yaml",
            "aura_config.yaml",
            ".env"
        ]
        
        args.config_files = [f for f in default_configs if Path(f).exists()]
        
        if not args.config_files:
            print("❌ No configuration files found")
            print("   Looked for: " + ", ".join(default_configs))
            sys.exit(1)
    
    # Validate template if specified
    if args.template:
        config_manager = get_configuration_manager()
        template = config_manager.get_template(args.template)
        if not template:
            print(f"❌ Template not found: {args.template}")
            print("Available templates:")
            for template_info in config_manager.list_templates():
                print(f"   • {template_info['id']}: {template_info['name']}")
            sys.exit(1)
        
        # Generate config from template and validate
        template_config = config_manager.generate_config_from_template(args.template)
        
        # Create temporary file for validation
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(template_config, f)
            temp_path = f.name
        
        try:
            report = validator.validate_configuration_file(temp_path)
            report.config_file = f"Template: {args.template}"
            
            if args.json:
                print(json.dumps({
                    "template": args.template,
                    "validation": {
                        "is_valid": report.is_valid,
                        "errors": report.errors,
                        "warnings": report.warnings,
                        "suggestions": report.suggestions
                    }
                }, indent=2))
            else:
                print_validation_report(report)
            
            sys.exit(0 if report.is_valid else 1)
        finally:
            os.unlink(temp_path)
    
    # Validate configuration files
    if args.json:
        # JSON output
        comprehensive_report = validator.generate_config_report(args.config_files)
        print(json.dumps(comprehensive_report, indent=2))
    else:
        # Human-readable output
        all_valid = True
        
        for config_file in args.config_files:
            report = validator.validate_configuration_file(config_file)
            print_validation_report(report)
            
            if not report.is_valid:
                all_valid = False
        
        # Environment validation
        env_validation = validator.validate_environment_setup()
        
        print(f"\n{'='*60}")
        print("ENVIRONMENT VALIDATION")
        print(f"{'='*60}")
        
        status_icon = "✅" if env_validation["is_valid"] else "❌"
        print(f"{status_icon} Environment: {'VALID' if env_validation['is_valid'] else 'INVALID'}")
        
        if env_validation["issues"]:
            print("\n❌ ISSUES:")
            for issue in env_validation["issues"]:
                print(f"   • {issue}")
        
        if env_validation["warnings"]:
            print("\n⚠️  WARNINGS:")
            for warning in env_validation["warnings"]:
                print(f"   • {warning}")
        
        if env_validation["recommendations"]:
            print("\n🎯 RECOMMENDATIONS:")
            for rec in env_validation["recommendations"]:
                print(f"   • {rec}")
        
        # Final summary
        print(f"\n{'='*60}")
        if all_valid and env_validation["is_valid"]:
            print("✅ CONFIGURATION VALIDATION PASSED")
        else:
            print("❌ CONFIGURATION VALIDATION FAILED")
            print("Please fix the issues above before running AURA.")
        
        sys.exit(0 if (all_valid and env_validation["is_valid"]) else 1)


if __name__ == "__main__":
    main()