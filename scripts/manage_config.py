#!/usr/bin/env python3
"""
AURA Configuration Management Script
Helps manage AURA configuration files and environment variables
"""

import os
import sys
import yaml
import json
import argparse
from pathlib import Path
from typing import Dict, Any, Optional
import shutil
from datetime import datetime

class ConfigManager:
    def __init__(self):
        self.root_dir = Path.cwd()
        self.env_file = self.root_dir / '.env'
        self.env_example = self.root_dir / '.env.example'
        self.config_dir = self.root_dir / 'config'
        
    def create_env_from_example(self, force: bool = False) -> bool:
        """Create .env file from .env.example"""
        if self.env_file.exists() and not force:
            print(f"❌ .env file already exists. Use --force to overwrite.")
            return False
        
        if not self.env_example.exists():
            print(f"❌ .env.example not found")
            return False
        
        # Backup existing .env if it exists
        if self.env_file.exists():
            backup_name = f".env.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            shutil.copy2(self.env_file, self.root_dir / backup_name)
            print(f"📋 Backed up existing .env to {backup_name}")
        
        # Copy example to .env
        shutil.copy2(self.env_example, self.env_file)
        print(f"✅ Created .env from .env.example")
        
        # Show required variables
        self.show_required_variables()
        return True
    
    def show_required_variables(self):
        """Show variables that need to be configured"""
        if not self.env_file.exists():
            print("❌ .env file not found")
            return
        
        required_vars = [
            'BRAVE_API_KEY',
            'NEO4J_PASSWORD',
            'HF_TOKEN'
        ]
        
        placeholder_values = [
            'YOUR_BRAVE_API_KEY_HERE',
            'YOUR_HUGGINGFACE_TOKEN_HERE',
            'your_strong_neo4j_password'
        ]
        
        print("\n🔧 Required Configuration:")
        print("=" * 50)
        
        with open(self.env_file, 'r') as f:
            env_content = f.read()
        
        needs_config = []
        
        for var in required_vars:
            if var not in env_content:
                needs_config.append(f"❌ {var}: Not set")
            else:
                # Extract value
                for line in env_content.split('\n'):
                    if line.startswith(f"{var}="):
                        value = line.split('=', 1)[1].strip()
                        if value in placeholder_values or not value:
                            needs_config.append(f"⚠️  {var}: Needs configuration")
                        else:
                            print(f"✅ {var}: Configured")
                        break
        
        if needs_config:
            print("\nVariables needing attention:")
            for item in needs_config:
                print(f"  {item}")
            
            print("\n📖 How to get API keys:")
            print("  • Brave Search API: https://api.search.brave.com/")
            print("  • Hugging Face Token: https://huggingface.co/settings/tokens")
            print("  • Neo4j Password: Choose a strong, unique password")
        else:
            print("\n✅ All required variables are configured!")
    
    def validate_config(self) -> bool:
        """Validate current configuration"""
        print("🔍 Validating AURA configuration...")
        print("=" * 50)
        
        issues = []
        warnings = []
        
        # Check .env file
        if not self.env_file.exists():
            issues.append(".env file not found")
        else:
            print("✅ .env file exists")
            
            # Check required variables
            with open(self.env_file, 'r') as f:
                env_content = f.read()
            
            required_vars = ['BRAVE_API_KEY', 'NEO4J_PASSWORD', 'HF_TOKEN']
            for var in required_vars:
                if var not in env_content:
                    issues.append(f"{var} not set in .env")
                elif f"{var}=YOUR_" in env_content or f"{var}=your_" in env_content:
                    warnings.append(f"{var} has placeholder value")
        
        # Check config directory
        if not self.config_dir.exists():
            warnings.append("config/ directory not found")
        else:
            print("✅ config/ directory exists")
        
        # Check docker-compose.yml
        if not (self.root_dir / 'docker-compose.yml').exists():
            issues.append("docker-compose.yml not found")
        else:
            print("✅ docker-compose.yml exists")
        
        # Check requirements file
        if not (self.root_dir / 'requirements-desktop.txt').exists():
            issues.append("requirements-desktop.txt not found")
        else:
            print("✅ requirements-desktop.txt exists")
        
        # Check virtual environment
        if not (self.root_dir / '.venv_aura').exists():
            warnings.append("Python virtual environment (.venv_aura) not found")
        else:
            print("✅ Python virtual environment exists")
        
        # Check web UI build
        if not (self.root_dir / 'aura_web_ui' / 'dist').exists():
            warnings.append("Web UI not built (aura_web_ui/dist missing)")
        else:
            print("✅ Web UI is built")
        
        # Summary
        print("\n" + "=" * 50)
        if issues:
            print("❌ Critical Issues:")
            for issue in issues:
                print(f"  • {issue}")
        
        if warnings:
            print("⚠️  Warnings:")
            for warning in warnings:
                print(f"  • {warning}")
        
        if not issues and not warnings:
            print("✅ Configuration looks good!")
            return True
        elif not issues:
            print("⚠️  Configuration has warnings but should work")
            return True
        else:
            print("❌ Configuration has critical issues")
            return False
    
    def set_variable(self, key: str, value: str) -> bool:
        """Set an environment variable in .env file"""
        if not self.env_file.exists():
            print("❌ .env file not found. Create it first with --create-env")
            return False
        
        # Read current content
        with open(self.env_file, 'r') as f:
            lines = f.readlines()
        
        # Find and update the variable
        updated = False
        for i, line in enumerate(lines):
            if line.startswith(f"{key}="):
                lines[i] = f"{key}={value}\n"
                updated = True
                break
        
        # If not found, add it
        if not updated:
            lines.append(f"{key}={value}\n")
        
        # Write back
        with open(self.env_file, 'w') as f:
            f.writelines(lines)
        
        print(f"✅ Set {key} in .env file")
        return True
    
    def show_current_config(self):
        """Show current configuration (sanitized)"""
        print("📋 Current AURA Configuration:")
        print("=" * 50)
        
        if not self.env_file.exists():
            print("❌ .env file not found")
            return
        
        sensitive_keys = ['API_KEY', 'TOKEN', 'PASSWORD', 'SECRET']
        
        with open(self.env_file, 'r') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                if '=' in line:
                    key, value = line.split('=', 1)
                    
                    # Sanitize sensitive values
                    if any(sensitive in key.upper() for sensitive in sensitive_keys):
                        if value and value not in ['YOUR_API_KEY_HERE', 'YOUR_HUGGINGFACE_TOKEN_HERE', 'your_strong_neo4j_password']:
                            value = '*' * 8 + value[-4:] if len(value) > 4 else '*' * len(value)
                    
                    print(f"  {key}: {value}")
    
    def reset_config(self, confirm: bool = False) -> bool:
        """Reset configuration to defaults"""
        if not confirm:
            response = input("⚠️  This will reset all configuration. Continue? (y/N): ")
            if response.lower() != 'y':
                print("❌ Reset cancelled")
                return False
        
        # Backup current .env
        if self.env_file.exists():
            backup_name = f".env.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            shutil.copy2(self.env_file, self.root_dir / backup_name)
            print(f"📋 Backed up current .env to {backup_name}")
        
        # Reset from example
        return self.create_env_from_example(force=True)
    
    def generate_secure_passwords(self):
        """Generate secure passwords for services"""
        import secrets
        import string
        
        print("🔐 Generating secure passwords...")
        
        # Generate Neo4j password
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        neo4j_password = ''.join(secrets.choice(alphabet) for _ in range(16))
        
        print(f"Neo4j Password: {neo4j_password}")
        print("\n💡 Add this to your .env file:")
        print(f"NEO4J_PASSWORD={neo4j_password}")
        
        # Offer to set it automatically
        if self.env_file.exists():
            response = input("\nSet this password in .env file automatically? (y/N): ")
            if response.lower() == 'y':
                self.set_variable('NEO4J_PASSWORD', neo4j_password)

def main():
    parser = argparse.ArgumentParser(description="AURA Configuration Management")
    parser.add_argument('--create-env', action='store_true', 
                       help='Create .env file from .env.example')
    parser.add_argument('--force', action='store_true',
                       help='Force overwrite existing files')
    parser.add_argument('--validate', action='store_true',
                       help='Validate current configuration')
    parser.add_argument('--show-config', action='store_true',
                       help='Show current configuration (sanitized)')
    parser.add_argument('--show-required', action='store_true',
                       help='Show required variables that need configuration')
    parser.add_argument('--set', nargs=2, metavar=('KEY', 'VALUE'),
                       help='Set environment variable')
    parser.add_argument('--reset', action='store_true',
                       help='Reset configuration to defaults')
    parser.add_argument('--generate-passwords', action='store_true',
                       help='Generate secure passwords')
    
    args = parser.parse_args()
    
    config_manager = ConfigManager()
    
    if args.create_env:
        config_manager.create_env_from_example(args.force)
    elif args.validate:
        config_manager.validate_config()
    elif args.show_config:
        config_manager.show_current_config()
    elif args.show_required:
        config_manager.show_required_variables()
    elif args.set:
        config_manager.set_variable(args.set[0], args.set[1])
    elif args.reset:
        config_manager.reset_config()
    elif args.generate_passwords:
        config_manager.generate_secure_passwords()
    else:
        # Default: show status and help
        print("🔧 AURA Configuration Manager")
        print("=" * 40)
        
        if config_manager.validate_config():
            print("\n✅ Configuration is ready!")
        else:
            print("\n❌ Configuration needs attention")
            print("\nQuick fixes:")
            print("  python scripts/manage_config.py --create-env")
            print("  python scripts/manage_config.py --show-required")
        
        print(f"\nFor more options: python {sys.argv[0]} --help")

if __name__ == '__main__':
    main()