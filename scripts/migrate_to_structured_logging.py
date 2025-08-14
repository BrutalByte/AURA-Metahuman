#!/usr/bin/env python3
"""
AURA Structured Logging Migration Script
Helps migrate existing services to use structured logging and error handling
"""

import os
import sys
import re
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional

def find_service_files() -> List[Path]:
    """Find all service main.py files"""
    services_dir = Path("services")
    service_files = []
    
    if services_dir.exists():
        for service_dir in services_dir.iterdir():
            if service_dir.is_dir():
                main_file = service_dir / "main.py"
                if main_file.exists():
                    service_files.append(main_file)
    
    return service_files

def analyze_service_file(file_path: Path) -> Dict[str, Any]:
    """Analyze a service file for logging patterns"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    analysis = {
        "file_path": file_path,
        "service_name": file_path.parent.name,
        "has_logging": "import logging" in content,
        "has_structlog": "import structlog" in content,
        "has_fastapi": "from fastapi import" in content,
        "has_grpc": "import grpc" in content,
        "logging_calls": [],
        "error_handling": [],
        "needs_migration": False
    }
    
    # Find logging calls
    logging_patterns = [
        r'logger\.(debug|info|warning|error|critical)\(',
        r'logging\.(debug|info|warning|error|critical)\(',
        r'print\('
    ]
    
    for pattern in logging_patterns:
        matches = re.finditer(pattern, content, re.MULTILINE)
        for match in matches:
            line_num = content[:match.start()].count('\n') + 1
            analysis["logging_calls"].append({
                "line": line_num,
                "pattern": pattern,
                "match": match.group()
            })
    
    # Find error handling patterns
    error_patterns = [
        r'except\s+\w+.*:',
        r'raise\s+\w+',
        r'try:'
    ]
    
    for pattern in error_patterns:
        matches = re.finditer(pattern, content, re.MULTILINE)
        for match in matches:
            line_num = content[:match.start()].count('\n') + 1
            analysis["error_handling"].append({
                "line": line_num,
                "pattern": pattern,
                "match": match.group()
            })
    
    # Determine if migration is needed
    analysis["needs_migration"] = (
        not analysis["has_structlog"] and 
        (analysis["has_logging"] or len(analysis["logging_calls"]) > 0)
    )
    
    return analysis

def generate_migration_plan(analysis: Dict[str, Any]) -> List[str]:
    """Generate migration steps for a service"""
    steps = []
    service_name = analysis["service_name"]
    
    if analysis["needs_migration"]:
        steps.append(f"=== Migration Plan for {service_name} ===")
        
        # Step 1: Add imports
        steps.append("1. Add structured logging imports:")
        steps.append("   from core_modules.structured_logging import get_logger, CorrelationContext")
        steps.append("   from core_modules.error_handler import handle_error, ErrorSeverity, ErrorCategory")
        
        if analysis["has_fastapi"]:
            steps.append("   from core_modules.middleware import setup_middleware")
        
        # Step 2: Initialize logger
        steps.append("\n2. Initialize structured logger:")
        steps.append(f'   logger = get_logger("{service_name}")')
        
        # Step 3: Replace logging calls
        if analysis["logging_calls"]:
            steps.append(f"\n3. Replace {len(analysis['logging_calls'])} logging calls:")
            for call in analysis["logging_calls"][:5]:  # Show first 5
                steps.append(f"   Line {call['line']}: {call['match']}")
            if len(analysis["logging_calls"]) > 5:
                steps.append(f"   ... and {len(analysis['logging_calls']) - 5} more")
        
        # Step 4: Add middleware (if FastAPI)
        if analysis["has_fastapi"]:
            steps.append("\n4. Add middleware to FastAPI app:")
            steps.append(f'   setup_middleware(app, "{service_name}")')
        
        # Step 5: Enhance error handling
        if analysis["error_handling"]:
            steps.append(f"\n5. Enhance {len(analysis['error_handling'])} error handling blocks")
        
        # Step 6: Add correlation context
        steps.append("\n6. Add correlation context to key functions")
        steps.append("   Use @with_correlation_context() decorator")
        
        steps.append("\n" + "="*50)
    
    return steps

def create_backup(file_path: Path) -> Path:
    """Create backup of original file"""
    backup_path = file_path.with_suffix(f"{file_path.suffix}.backup")
    shutil.copy2(file_path, backup_path)
    return backup_path

def apply_basic_migration(file_path: Path, service_name: str) -> bool:
    """Apply basic migration to a service file"""
    try:
        # Create backup
        backup_path = create_backup(file_path)
        print(f"Created backup: {backup_path}")
        
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Add imports at the top (after existing imports)
        import_additions = """
# AURA structured logging and error handling
from core_modules.structured_logging import get_logger, CorrelationContext, with_correlation_context
from core_modules.error_handler import handle_error, ErrorSeverity, ErrorCategory
"""
        
        # Find where to insert imports (after last import statement)
        import_pattern = r'((?:^(?:import|from)\s+.*\n)+)'
        import_match = re.search(import_pattern, content, re.MULTILINE)
        
        if import_match:
            insert_pos = import_match.end()
            content = content[:insert_pos] + import_additions + content[insert_pos:]
        else:
            # Insert at the beginning if no imports found
            content = import_additions + "\n" + content
        
        # Add logger initialization
        logger_init = f'\n# Initialize structured logger\nlogger = get_logger("{service_name}")\n'
        
        # Find a good place to insert logger (after imports, before main code)
        config_pattern = r'(# Configure logging.*?\n)'
        config_match = re.search(config_pattern, content, re.MULTILINE | re.DOTALL)
        
        if config_match:
            # Replace existing logging configuration
            content = content.replace(config_match.group(1), logger_init)
        else:
            # Insert after imports
            content = content.replace(import_additions, import_additions + logger_init)
        
        # Replace basic logging calls
        replacements = [
            (r'logging\.basicConfig\([^)]*\)', '# Logging configured via structured_logging'),
            (r'logging\.getLogger\([^)]*\)', 'logger'),
            (r'logger = logging\.getLogger\([^)]*\)', f'logger = get_logger("{service_name}")'),
        ]
        
        for pattern, replacement in replacements:
            content = re.sub(pattern, replacement, content)
        
        # Write modified content
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print(f"Applied basic migration to {file_path}")
        return True
        
    except Exception as e:
        print(f"Error migrating {file_path}: {e}")
        # Restore backup
        if backup_path.exists():
            shutil.copy2(backup_path, file_path)
        return False

def add_middleware_to_fastapi(file_path: Path, service_name: str) -> bool:
    """Add middleware to FastAPI services"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check if FastAPI app is created
        app_pattern = r'app\s*=\s*FastAPI\([^)]*\)'
        app_match = re.search(app_pattern, content)
        
        if app_match:
            # Add middleware import if not present
            if "from core_modules.middleware import setup_middleware" not in content:
                middleware_import = "from core_modules.middleware import setup_middleware\n"
                # Insert after other imports
                import_pattern = r'((?:^(?:import|from)\s+.*\n)+)'
                import_match = re.search(import_pattern, content, re.MULTILINE)
                if import_match:
                    insert_pos = import_match.end()
                    content = content[:insert_pos] + middleware_import + content[insert_pos:]
            
            # Add middleware setup after app creation
            middleware_setup = f'\n# Setup structured logging middleware\nsetup_middleware(app, "{service_name}")\n'
            
            insert_pos = app_match.end()
            content = content[:insert_pos] + middleware_setup + content[insert_pos:]
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            print(f"Added middleware to {file_path}")
            return True
    
    except Exception as e:
        print(f"Error adding middleware to {file_path}: {e}")
        return False
    
    return False

def main():
    """Main migration script"""
    print("AURA Structured Logging Migration Tool")
    print("=" * 40)
    
    # Find all service files
    service_files = find_service_files()
    
    if not service_files:
        print("No service files found in services/ directory")
        return
    
    print(f"Found {len(service_files)} service files")
    
    # Analyze each service
    analyses = []
    for file_path in service_files:
        analysis = analyze_service_file(file_path)
        analyses.append(analysis)
        
        print(f"\n{analysis['service_name']}:")
        print(f"  - Has logging: {analysis['has_logging']}")
        print(f"  - Has structlog: {analysis['has_structlog']}")
        print(f"  - Has FastAPI: {analysis['has_fastapi']}")
        print(f"  - Logging calls: {len(analysis['logging_calls'])}")
        print(f"  - Needs migration: {analysis['needs_migration']}")
    
    # Generate migration plans
    print("\n" + "=" * 50)
    print("MIGRATION PLANS")
    print("=" * 50)
    
    for analysis in analyses:
        if analysis["needs_migration"]:
            plan = generate_migration_plan(analysis)
            for step in plan:
                print(step)
    
    # Ask for confirmation
    print("\nDo you want to apply automatic migration? (y/N): ", end="")
    response = input().strip().lower()
    
    if response == 'y':
        print("\nApplying migrations...")
        
        for analysis in analyses:
            if analysis["needs_migration"]:
                service_name = analysis["service_name"]
                file_path = analysis["file_path"]
                
                print(f"\nMigrating {service_name}...")
                
                # Apply basic migration
                if apply_basic_migration(file_path, service_name):
                    # Add middleware if FastAPI
                    if analysis["has_fastapi"]:
                        add_middleware_to_fastapi(file_path, service_name)
                    
                    print(f"✓ Migration completed for {service_name}")
                else:
                    print(f"✗ Migration failed for {service_name}")
        
        print("\nMigration complete!")
        print("\nNext steps:")
        print("1. Review the migrated files")
        print("2. Test each service")
        print("3. Update any custom logging calls")
        print("4. Add correlation context decorators to key functions")
        print("5. Remove backup files when satisfied")
    
    else:
        print("Migration cancelled. No files were modified.")

if __name__ == "__main__":
    main()