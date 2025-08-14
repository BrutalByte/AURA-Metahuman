#!/usr/bin/env python3
"""Configuration management CLI for Docker MCP Integration."""

import sys
import json
import argparse
from pathlib import Path
from typing import Dict, Any, Optional

from config import (
    get_settings,
    load_yaml_config,
    merge_environment_config,
    validate_configuration,
    ConfigurationError,
    Settings
)


class ConfigManager:
    """Configuration management utility."""
    
    def __init__(self):
        self.config_paths = self._get_config_paths()
    
    def _get_config_paths(self) -> Dict[str, Path]:
        """Get all possible configuration file paths."""
        base_dir = Path(__file__).parent
        return {
            'global': base_dir.parent.parent / "config" / "docker_mcp_config.yaml",
            'service': base_dir / "config.yaml",
            'env_dev': base_dir / "config.development.yaml",
            'env_test': base_dir / "config.testing.yaml",
            'env_prod': base_dir / "config.production.yaml",
        }
    
    def list_configs(self) -> None:
        """List all configuration files and their status."""
        print("Configuration Files:")
        print("=" * 50)
        
        for name, path in self.config_paths.items():
            status = "✅ EXISTS" if path.exists() else "❌ MISSING"
            print(f"{name:12} | {status:10} | {path}")
        
        print("\nEnvironment Variables:")
        print("=" * 50)
        import os
        env_vars = [k for k in os.environ.keys() if k.startswith(('DOCKER_MCP_', 'MCP_', 'AURA__', 'CACHE__', 'SECURITY__', 'MONITORING__', 'DISCOVERY__'))]
        for var in sorted(env_vars):
            print(f"{var} = {os.environ[var]}")
    
    def show_config(self, environment: Optional[str] = None, format_type: str = "yaml") -> None:
        """Show current configuration."""
        try:
            if environment:
                # Load and merge config for specific environment
                config_data = {}
                for path in self.config_paths.values():
                    if path.exists():
                        config_data.update(load_yaml_config(path))
                
                config_data = merge_environment_config(config_data, environment)
                
                if format_type == "json":
                    print(json.dumps(config_data, indent=2, default=str))
                else:
                    import yaml
                    print(yaml.dump(config_data, default_flow_style=False))
            else:
                # Show current runtime configuration
                settings = get_settings()
                config_dict = settings.dict()
                
                if format_type == "json":
                    print(json.dumps(config_dict, indent=2, default=str))
                else:
                    import yaml
                    print(yaml.dump(config_dict, default_flow_style=False))
        
        except Exception as e:
            print(f"Error showing configuration: {e}", file=sys.stderr)
            sys.exit(1)
    
    def validate_config(self, config_file: Optional[str] = None) -> bool:
        """Validate configuration."""
        try:
            if config_file:
                config_data = load_yaml_config(config_file)
                errors = validate_configuration(config_data)
            else:
                # Validate current configuration
                settings = get_settings()
                errors = []
            
            if errors:
                print("Configuration Validation Errors:")
                print("=" * 40)
                for error in errors:
                    print(f"❌ {error}")
                return False
            else:
                print("✅ Configuration is valid")
                return True
        
        except Exception as e:
            print(f"Validation error: {e}", file=sys.stderr)
            return False
    
    def create_config_template(self, environment: str, output_file: Optional[str] = None) -> None:
        """Create configuration template for specific environment."""
        template = {
            'service': {
                'name': 'docker-mcp-integration',
                'port': 8096,
                'grpc_port': 50056,
                'environment': environment,
                'debug': environment == 'development'
            },
            'docker': {
                'socket_path': '/var/run/docker.sock',
                'timeout': 30
            },
            'mcp': {
                'server_url': 'http://host.docker.internal:3000',
                'timeout': 30,
                'retry_attempts': 3
            },
            'monitoring': {
                'log_level': 'DEBUG' if environment == 'development' else 'INFO'
            }
        }
        
        import yaml
        yaml_content = yaml.dump(template, default_flow_style=False)
        
        if output_file:
            with open(output_file, 'w') as f:
                f.write(yaml_content)
            print(f"Configuration template created: {output_file}")
        else:
            print(yaml_content)
    
    def test_config(self, config_file: Optional[str] = None) -> bool:
        """Test configuration by attempting to load it."""
        try:
            if config_file:
                config_data = load_yaml_config(config_file)
                settings = Settings(**config_data)
            else:
                settings = get_settings()
            
            print("Configuration Test Results:")
            print("=" * 30)
            print(f"✅ Service: {settings.service_name}")
            print(f"✅ Environment: {settings.environment}")
            print(f"✅ Docker Socket: {settings.docker.socket_path}")
            print(f"✅ MCP Server: {settings.mcp.server_url}")
            print(f"✅ Cache Enabled: {settings.cache.enabled}")
            print(f"✅ Monitoring Enabled: {settings.monitoring.enabled}")
            
            return True
        
        except Exception as e:
            print(f"❌ Configuration test failed: {e}")
            return False
    
    def export_config(self, output_file: str, format_type: str = "yaml", environment: Optional[str] = None) -> None:
        """Export configuration to file."""
        try:
            if environment:
                # Export environment-specific config
                config_data = {}
                for path in self.config_paths.values():
                    if path.exists():
                        config_data.update(load_yaml_config(path))
                config_data = merge_environment_config(config_data, environment)
            else:
                # Export current runtime config
                settings = get_settings()
                config_data = settings.dict()
            
            output_path = Path(output_file)
            
            if format_type == "json":
                with open(output_path, 'w') as f:
                    json.dump(config_data, f, indent=2, default=str)
            else:
                import yaml
                with open(output_path, 'w') as f:
                    yaml.dump(config_data, f, default_flow_style=False)
            
            print(f"Configuration exported to: {output_path}")
        
        except Exception as e:
            print(f"Export error: {e}", file=sys.stderr)
            sys.exit(1)


def main():
    """Main CLI function."""
    parser = argparse.ArgumentParser(description="Docker MCP Integration Configuration Manager")
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # List command
    list_parser = subparsers.add_parser('list', help='List configuration files and environment variables')
    
    # Show command
    show_parser = subparsers.add_parser('show', help='Show current configuration')
    show_parser.add_argument('--environment', '-e', help='Show config for specific environment')
    show_parser.add_argument('--format', '-f', choices=['yaml', 'json'], default='yaml', help='Output format')
    
    # Validate command
    validate_parser = subparsers.add_parser('validate', help='Validate configuration')
    validate_parser.add_argument('--config', '-c', help='Specific config file to validate')
    
    # Template command
    template_parser = subparsers.add_parser('template', help='Create configuration template')
    template_parser.add_argument('environment', choices=['development', 'testing', 'production'], help='Environment')
    template_parser.add_argument('--output', '-o', help='Output file path')
    
    # Test command
    test_parser = subparsers.add_parser('test', help='Test configuration')
    test_parser.add_argument('--config', '-c', help='Specific config file to test')
    
    # Export command
    export_parser = subparsers.add_parser('export', help='Export configuration')
    export_parser.add_argument('output', help='Output file path')
    export_parser.add_argument('--format', '-f', choices=['yaml', 'json'], default='yaml', help='Output format')
    export_parser.add_argument('--environment', '-e', help='Export config for specific environment')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    manager = ConfigManager()
    
    try:
        if args.command == 'list':
            manager.list_configs()
        elif args.command == 'show':
            manager.show_config(args.environment, args.format)
        elif args.command == 'validate':
            success = manager.validate_config(args.config)
            sys.exit(0 if success else 1)
        elif args.command == 'template':
            manager.create_config_template(args.environment, args.output)
        elif args.command == 'test':
            success = manager.test_config(args.config)
            sys.exit(0 if success else 1)
        elif args.command == 'export':
            manager.export_config(args.output, args.format, args.environment)
    
    except KeyboardInterrupt:
        print("\nOperation cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()