#!/usr/bin/env python3
"""Configuration validation script for Docker MCP Integration."""

import sys
import argparse
from pathlib import Path
from typing import List

from config import (
    get_settings, 
    validate_configuration, 
    validate_runtime_configuration,
    print_configuration_summary,
    load_yaml_config,
    ConfigurationError
)


def validate_config_file(config_path: str) -> bool:
    """Validate a specific configuration file."""
    try:
        config_data = load_yaml_config(config_path)
        errors = validate_configuration(config_data)
        
        if errors:
            print(f"❌ Configuration file {config_path} has errors:")
            for error in errors:
                print(f"  - {error}")
            return False
        else:
            print(f"✅ Configuration file {config_path} is valid")
            return True
    
    except ConfigurationError as e:
        print(f"❌ Configuration file {config_path} error: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error validating {config_path}: {e}")
        return False


def validate_runtime_config() -> bool:
    """Validate runtime configuration."""
    try:
        issues = validate_runtime_configuration()
        
        if issues:
            print("⚠️  Runtime configuration issues:")
            for issue in issues:
                print(f"  - {issue}")
            return False
        else:
            print("✅ Runtime configuration is valid")
            return True
    
    except Exception as e:
        print(f"❌ Error validating runtime configuration: {e}")
        return False


def main():
    """Main validation function."""
    parser = argparse.ArgumentParser(description="Validate Docker MCP Integration configuration")
    parser.add_argument(
        "--config", 
        type=str, 
        help="Specific configuration file to validate"
    )
    parser.add_argument(
        "--runtime", 
        action="store_true", 
        help="Validate runtime configuration"
    )
    parser.add_argument(
        "--summary", 
        action="store_true", 
        help="Print configuration summary"
    )
    parser.add_argument(
        "--all", 
        action="store_true", 
        help="Run all validations"
    )
    
    args = parser.parse_args()
    
    success = True
    
    if args.config:
        success &= validate_config_file(args.config)
    
    if args.runtime or args.all:
        success &= validate_runtime_config()
    
    if args.summary or args.all:
        try:
            print_configuration_summary()
        except Exception as e:
            print(f"❌ Error printing configuration summary: {e}")
            success = False
    
    if not any([args.config, args.runtime, args.summary, args.all]):
        # Default behavior - validate current configuration
        try:
            settings = get_settings()
            print("✅ Configuration loaded successfully")
            
            # Check for runtime issues
            issues = validate_runtime_configuration()
            if issues:
                print("⚠️  Runtime configuration warnings:")
                for issue in issues:
                    print(f"  - {issue}")
            
            print_configuration_summary()
            
        except Exception as e:
            print(f"❌ Configuration validation failed: {e}")
            success = False
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()