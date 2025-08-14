"""
AURA Configuration Management System
Provides configuration validation, templates, and environment setup guidance
"""

import os
import json
import yaml
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from pathlib import Path
import re
from datetime import datetime

from .structured_logging import get_structured_logger


@dataclass
class ConfigValidationResult:
    """Result of configuration validation"""
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)


@dataclass
class ConfigTemplate:
    """Configuration template"""
    name: str
    description: str
    config: Dict[str, Any]
    requirements: List[str] = field(default_factory=list)
    optional_features: List[str] = field(default_factory=list)


class ConfigurationManager:
    """Manages AURA configuration validation and templates"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self.logger = get_structured_logger("config_manager", "configuration")
        self.templates = self._load_templates()
        self.validators = self._setup_validators()
    
    def _load_templates(self) -> Dict[str, ConfigTemplate]:
        """Load configuration templates"""
        templates = {}
        
        # Development template
        templates["development"] = ConfigTemplate(
            name="Development",
            description="Configuration for local development",
            config={
                "environment": "development",
                "debug": True,
                "log_level": "DEBUG",
                "services": {
                    "llm_service": {
                        "model": "microsoft/DialoGPT-medium",
                        "device": "cpu",
                        "max_length": 1000
                    },
                    "speech_service": {
                        "enabled": True,
                        "model": "openai/whisper-base"
                    },
                    "memory_service": {
                        "backend": "chromadb",
                        "persist_directory": "./data/memory"
                    },
                    "knowledge_service": {
                        "neo4j_uri": "bolt://localhost:7687",
                        "neo4j_user": "neo4j",
                        "neo4j_password": "${NEO4J_PASSWORD}"
                    },
                    "search_service": {
                        "enabled": False,  # Optional in development
                        "brave_api_key": "${BRAVE_API_KEY}"
                    }
                },
                "performance": {
                    "enable_caching": True,
                    "cache_size": 1000,
                    "connection_pool_size": 10
                }
            },
            requirements=["docker", "docker-compose", "python>=3.10"],
            optional_features=["gpu", "brave_api_key"]
        )
        
        # Production template
        templates["production"] = ConfigTemplate(
            name="Production",
            description="Configuration for production deployment",
            config={
                "environment": "production",
                "debug": False,
                "log_level": "INFO",
                "services": {
                    "llm_service": {
                        "model": "microsoft/DialoGPT-large",
                        "device": "cuda",
                        "max_length": 2000,
                        "batch_size": 4
                    },
                    "speech_service": {
                        "enabled": True,
                        "model": "openai/whisper-large-v2",
                        "device": "cuda"
                    },
                    "memory_service": {
                        "backend": "milvus",
                        "host": "localhost",
                        "port": 19530
                    },
                    "knowledge_service": {
                        "neo4j_uri": "bolt://localhost:7687",
                        "neo4j_user": "neo4j",
                        "neo4j_password": "${NEO4J_PASSWORD}"
                    },
                    "search_service": {
                        "enabled": True,
                        "brave_api_key": "${BRAVE_API_KEY}"
                    }
                },
                "performance": {
                    "enable_caching": True,
                    "cache_size": 10000,
                    "connection_pool_size": 50,
                    "enable_metrics": True
                },
                "security": {
                    "enable_auth": True,
                    "jwt_secret": "${JWT_SECRET}",
                    "cors_origins": ["https://yourdomain.com"]
                }
            },
            requirements=["docker", "docker-compose", "python>=3.10", "nvidia-docker", "gpu"],
            optional_features=["monitoring", "backup"]
        )
        
        # Minimal template
        templates["minimal"] = ConfigTemplate(
            name="Minimal",
            description="Minimal configuration with basic features only",
            config={
                "environment": "minimal",
                "debug": False,
                "log_level": "WARNING",
                "services": {
                    "llm_service": {
                        "model": "microsoft/DialoGPT-small",
                        "device": "cpu",
                        "max_length": 500
                    },
                    "memory_service": {
                        "backend": "chromadb",
                        "persist_directory": "./data/memory"
                    },
                    "knowledge_service": {
                        "neo4j_uri": "bolt://localhost:7687",
                        "neo4j_user": "neo4j",
                        "neo4j_password": "${NEO4J_PASSWORD}"
                    }
                },
                "performance": {
                    "enable_caching": False,
                    "connection_pool_size": 5
                }
            },
            requirements=["docker", "docker-compose", "python>=3.10"],
            optional_features=[]
        )
        
        return templates
    
    def _setup_validators(self) -> Dict[str, callable]:
        """Setup configuration validators"""
        return {
            "environment": self._validate_environment,
            "services": self._validate_services,
            "performance": self._validate_performance,
            "security": self._validate_security,
            "api_keys": self._validate_api_keys,
            "paths": self._validate_paths,
            "network": self._validate_network
        }
    
    def validate_configuration(self, config: Dict[str, Any]) -> ConfigValidationResult:
        """Validate a configuration"""
        result = ConfigValidationResult(is_valid=True)
        
        try:
            # Run all validators
            for validator_name, validator_func in self.validators.items():
                try:
                    validator_result = validator_func(config)
                    if validator_result:
                        result.errors.extend(validator_result.get("errors", []))
                        result.warnings.extend(validator_result.get("warnings", []))
                        result.suggestions.extend(validator_result.get("suggestions", []))
                except Exception as e:
                    result.errors.append(f"Validator {validator_name} failed: {str(e)}")
            
            # Set overall validity
            result.is_valid = len(result.errors) == 0
            
            self.logger.info("Configuration validation completed",
                           is_valid=result.is_valid,
                           errors=len(result.errors),
                           warnings=len(result.warnings))
            
        except Exception as e:
            result.is_valid = False
            result.errors.append(f"Configuration validation failed: {str(e)}")
            self.logger.error("Configuration validation error", error=str(e))
        
        return result
    
    def _validate_environment(self, config: Dict[str, Any]) -> Dict[str, List[str]]:
        """Validate environment configuration"""
        errors = []
        warnings = []
        suggestions = []
        
        environment = config.get("environment", "development")
        
        if environment not in ["development", "production", "testing", "minimal"]:
            errors.append(f"Invalid environment: {environment}")
        
        if environment == "production":
            if config.get("debug", False):
                warnings.append("Debug mode is enabled in production")
            
            if config.get("log_level", "INFO") == "DEBUG":
                warnings.append("Debug logging is enabled in production")
        
        return {"errors": errors, "warnings": warnings, "suggestions": suggestions}
    
    def _validate_services(self, config: Dict[str, Any]) -> Dict[str, List[str]]:
        """Validate services configuration"""
        errors = []
        warnings = []
        suggestions = []
        
        services = config.get("services", {})
        
        # Required services
        required_services = ["llm_service", "memory_service", "knowledge_service"]
        for service in required_services:
            if service not in services:
                errors.append(f"Required service missing: {service}")
        
        # Validate LLM service
        llm_config = services.get("llm_service", {})
        if llm_config:
            device = llm_config.get("device", "cpu")
            if device == "cuda":
                suggestions.append("GPU acceleration enabled - ensure NVIDIA drivers are installed")
            
            model = llm_config.get("model", "")
            if not model:
                errors.append("LLM service model not specified")
        
        # Validate speech service
        speech_config = services.get("speech_service", {})
        if speech_config and speech_config.get("enabled", False):
            if not speech_config.get("model"):
                errors.append("Speech service enabled but model not specified")
        
        # Validate search service
        search_config = services.get("search_service", {})
        if search_config and search_config.get("enabled", False):
            if not search_config.get("brave_api_key"):
                warnings.append("Search service enabled but Brave API key not configured")
        
        return {"errors": errors, "warnings": warnings, "suggestions": suggestions}
    
    def _validate_performance(self, config: Dict[str, Any]) -> Dict[str, List[str]]:
        """Validate performance configuration"""
        errors = []
        warnings = []
        suggestions = []
        
        performance = config.get("performance", {})
        
        if performance:
            cache_size = performance.get("cache_size", 1000)
            if cache_size < 100:
                warnings.append("Cache size is very small, may impact performance")
            elif cache_size > 50000:
                warnings.append("Cache size is very large, may consume excessive memory")
            
            pool_size = performance.get("connection_pool_size", 10)
            if pool_size < 5:
                warnings.append("Connection pool size is small, may limit concurrency")
            elif pool_size > 100:
                warnings.append("Connection pool size is large, may consume excessive resources")
        
        return {"errors": errors, "warnings": warnings, "suggestions": suggestions}
    
    def _validate_security(self, config: Dict[str, Any]) -> Dict[str, List[str]]:
        """Validate security configuration"""
        errors = []
        warnings = []
        suggestions = []
        
        security = config.get("security", {})
        
        if config.get("environment") == "production":
            if not security.get("enable_auth", False):
                warnings.append("Authentication is disabled in production")
            
            if not security.get("jwt_secret"):
                errors.append("JWT secret is required for production")
            
            cors_origins = security.get("cors_origins", [])
            if "*" in cors_origins:
                warnings.append("CORS allows all origins - security risk in production")
        
        return {"errors": errors, "warnings": warnings, "suggestions": suggestions}
    
    def _validate_api_keys(self, config: Dict[str, Any]) -> Dict[str, List[str]]:
        """Validate API keys configuration"""
        errors = []
        warnings = []
        suggestions = []
        
        services = config.get("services", {})
        
        # Check for placeholder values
        def check_placeholder(value, service_name, key_name):
            if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                env_var = value[2:-1]
                if not os.getenv(env_var):
                    warnings.append(f"{service_name} {key_name} uses environment variable {env_var} which is not set")
        
        # Check search service API key
        search_config = services.get("search_service", {})
        if search_config.get("enabled", False):
            api_key = search_config.get("brave_api_key")
            if api_key:
                check_placeholder(api_key, "search_service", "brave_api_key")
        
        # Check knowledge service password
        knowledge_config = services.get("knowledge_service", {})
        if knowledge_config:
            password = knowledge_config.get("neo4j_password")
            if password:
                check_placeholder(password, "knowledge_service", "neo4j_password")
        
        return {"errors": errors, "warnings": warnings, "suggestions": suggestions}
    
    def _validate_paths(self, config: Dict[str, Any]) -> Dict[str, List[str]]:
        """Validate file paths configuration"""
        errors = []
        warnings = []
        suggestions = []
        
        services = config.get("services", {})
        
        # Check memory service paths
        memory_config = services.get("memory_service", {})
        if memory_config:
            persist_dir = memory_config.get("persist_directory")
            if persist_dir and not persist_dir.startswith("./"):
                # Check if absolute path exists
                if not os.path.exists(persist_dir):
                    warnings.append(f"Memory persist directory does not exist: {persist_dir}")
        
        return {"errors": errors, "warnings": warnings, "suggestions": suggestions}
    
    def _validate_network(self, config: Dict[str, Any]) -> Dict[str, List[str]]:
        """Validate network configuration"""
        errors = []
        warnings = []
        suggestions = []
        
        services = config.get("services", {})
        
        # Check Neo4j URI
        knowledge_config = services.get("knowledge_service", {})
        if knowledge_config:
            uri = knowledge_config.get("neo4j_uri", "")
            if uri and not re.match(r"^bolt://.*:\d+$", uri):
                errors.append(f"Invalid Neo4j URI format: {uri}")
        
        # Check Milvus configuration
        memory_config = services.get("memory_service", {})
        if memory_config and memory_config.get("backend") == "milvus":
            host = memory_config.get("host")
            port = memory_config.get("port")
            
            if not host:
                errors.append("Milvus host not specified")
            
            if not port or not isinstance(port, int):
                errors.append("Milvus port not specified or invalid")
        
        return {"errors": errors, "warnings": warnings, "suggestions": suggestions}
    
    def get_template(self, template_name: str) -> Optional[ConfigTemplate]:
        """Get configuration template by name"""
        return self.templates.get(template_name)
    
    def list_templates(self) -> List[Dict[str, Any]]:
        """List available configuration templates"""
        return [
            {
                "name": template.name,
                "id": template_id,
                "description": template.description,
                "requirements": template.requirements,
                "optional_features": template.optional_features
            }
            for template_id, template in self.templates.items()
        ]
    
    def generate_config_from_template(self, template_name: str, 
                                    overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Generate configuration from template with overrides"""
        template = self.get_template(template_name)
        if not template:
            raise ValueError(f"Template not found: {template_name}")
        
        config = template.config.copy()
        
        if overrides:
            config = self._deep_merge(config, overrides)
        
        return config
    
    def _deep_merge(self, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        """Deep merge two dictionaries"""
        result = base.copy()
        
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        
        return result
    
    def save_config(self, config: Dict[str, Any], filename: str) -> bool:
        """Save configuration to file"""
        try:
            filepath = self.config_dir / filename
            filepath.parent.mkdir(parents=True, exist_ok=True)
            
            if filename.endswith('.yaml') or filename.endswith('.yml'):
                with open(filepath, 'w') as f:
                    yaml.dump(config, f, default_flow_style=False, indent=2)
            elif filename.endswith('.json'):
                with open(filepath, 'w') as f:
                    json.dump(config, f, indent=2)
            else:
                raise ValueError(f"Unsupported file format: {filename}")
            
            self.logger.info("Configuration saved", filename=filename)
            return True
            
        except Exception as e:
            self.logger.error("Failed to save configuration", 
                            filename=filename, error=str(e))
            return False
    
    def load_config(self, filename: str) -> Optional[Dict[str, Any]]:
        """Load configuration from file"""
        try:
            filepath = self.config_dir / filename
            
            if not filepath.exists():
                self.logger.warning("Configuration file not found", filename=filename)
                return None
            
            if filename.endswith('.yaml') or filename.endswith('.yml'):
                with open(filepath, 'r') as f:
                    config = yaml.safe_load(f)
            elif filename.endswith('.json'):
                with open(filepath, 'r') as f:
                    config = json.load(f)
            else:
                raise ValueError(f"Unsupported file format: {filename}")
            
            self.logger.info("Configuration loaded", filename=filename)
            return config
            
        except Exception as e:
            self.logger.error("Failed to load configuration", 
                            filename=filename, error=str(e))
            return None
    
    def validate_environment_variables(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Validate that required environment variables are set"""
        missing_vars = []
        invalid_vars = []
        suggestions = []
        
        def extract_env_vars(obj, path=""):
            """Recursively extract environment variable references"""
            if isinstance(obj, dict):
                for key, value in obj.items():
                    extract_env_vars(value, f"{path}.{key}" if path else key)
            elif isinstance(obj, str) and obj.startswith("${") and obj.endswith("}"):
                env_var = obj[2:-1]
                env_value = os.getenv(env_var)
                
                if env_value is None:
                    missing_vars.append({
                        "variable": env_var,
                        "path": path,
                        "placeholder": obj
                    })
                elif not env_value.strip():
                    invalid_vars.append({
                        "variable": env_var,
                        "path": path,
                        "issue": "empty value"
                    })
        
        extract_env_vars(config)
        
        # Generate suggestions for missing variables
        for var_info in missing_vars:
            var_name = var_info["variable"]
            if "PASSWORD" in var_name:
                suggestions.append(f"Set {var_name} to a secure password (12+ characters)")
            elif "API_KEY" in var_name:
                suggestions.append(f"Obtain {var_name} from the respective service provider")
            elif "SECRET" in var_name:
                suggestions.append(f"Generate a secure random value for {var_name}")
            else:
                suggestions.append(f"Set {var_name} environment variable")
        
        return {
            "missing_variables": missing_vars,
            "invalid_variables": invalid_vars,
            "suggestions": suggestions,
            "is_valid": len(missing_vars) == 0 and len(invalid_vars) == 0
        }
    
    def generate_env_file(self, config: Dict[str, Any], 
                         template_name: str = "development") -> str:
        """Generate .env file content from configuration"""
        env_vars = set()
        
        def extract_env_vars(obj):
            """Recursively extract environment variable references"""
            if isinstance(obj, dict):
                for value in obj.values():
                    extract_env_vars(value)
            elif isinstance(obj, str) and obj.startswith("${") and obj.endswith("}"):
                env_vars.add(obj[2:-1])
        
        extract_env_vars(config)
        
        # Generate .env file content
        lines = [
            "# AURA Configuration Environment Variables",
            f"# Generated on {datetime.now().isoformat()}",
            f"# Template: {template_name}",
            "",
        ]
        
        # Add common variables with examples
        env_examples = {
            "NEO4J_PASSWORD": "your_secure_neo4j_password_here",
            "BRAVE_API_KEY": "your_brave_search_api_key_here",
            "HF_TOKEN": "your_huggingface_token_here",
            "JWT_SECRET": "your_jwt_secret_key_here",
            "OPENAI_API_KEY": "your_openai_api_key_here"
        }
        
        for var in sorted(env_vars):
            example_value = env_examples.get(var, f"your_{var.lower()}_here")
            lines.append(f"{var}={example_value}")
        
        lines.extend([
            "",
            "# Optional: Override default settings",
            "# AURA_DEVICE=cuda",
            "# VLLM_MODEL=microsoft/DialoGPT-large",
            "# LOG_LEVEL=INFO",
            ""
        ])
        
        return "\n".join(lines)


# Global configuration manager instance
_global_config_manager: Optional[ConfigurationManager] = None


def get_configuration_manager() -> ConfigurationManager:
    """Get global configuration manager instance"""
    global _global_config_manager
    if _global_config_manager is None:
        _global_config_manager = ConfigurationManager()
    return _global_config_manager