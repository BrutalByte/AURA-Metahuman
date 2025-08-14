#!/usr/bin/env python3
"""
Integration test runner for Docker MCP integration service.

This script runs comprehensive integration tests including:
- End-to-end MCP Server communication tests
- AURA service integration tests  
- Docker-in-Docker scenario tests
"""

import asyncio
import sys
import os
import subprocess
import argparse
from pathlib import Path
from typing import List, Dict, Any

# Add the service directory to Python path
service_dir = Path(__file__).parent.parent
sys.path.insert(0, str(service_dir))

def run_pytest_command(test_files: List[str], markers: List[str] = None, verbose: bool = True) -> int:
    """Run pytest with specified parameters."""
    
    cmd = ["python", "-m", "pytest"]
    
    # Add test files
    cmd.extend(test_files)
    
    # Add markers
    if markers:
        for marker in markers:
            cmd.extend(["-m", marker])
    
    # Add verbosity
    if verbose:
        cmd.append("-v")
    
    # Add other useful options
    cmd.extend([
        "--tb=short",  # Short traceback format
        "--strict-markers",  # Strict marker checking
        "--disable-warnings",  # Disable warnings for cleaner output
        "-x",  # Stop on first failure
    ])
    
    print(f"Running command: {' '.join(cmd)}")
    print("-" * 80)
    
    return subprocess.run(cmd, cwd=service_dir).returncode

def main():
    """Main test runner function."""
    
    parser = argparse.ArgumentParser(description="Run Docker MCP integration tests")
    parser.add_argument(
        "--test-type", 
        choices=["all", "mcp", "aura", "docker-in-docker", "comprehensive"],
        default="all",
        help="Type of integration tests to run"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose output"
    )
    parser.add_argument(
        "--parallel", "-p",
        action="store_true", 
        help="Run tests in parallel (requires pytest-xdist)"
    )
    parser.add_argument(
        "--coverage",
        action="store_true",
        help="Run with coverage reporting"
    )
    
    args = parser.parse_args()
    
    # Define test files and markers
    test_configs = {
        "mcp": {
            "files": ["tests/test_mcp_server_integration.py"],
            "markers": ["integration"],
            "description": "MCP Server communication tests"
        },
        "aura": {
            "files": ["tests/test_aura_service_interactions.py"],
            "markers": ["integration"],
            "description": "AURA service integration tests"
        },
        "docker-in-docker": {
            "files": ["tests/test_mcp_server_integration.py::TestDockerInDockerScenarios"],
            "markers": ["integration"],
            "description": "Docker-in-Docker scenario tests"
        },
        "comprehensive": {
            "files": ["tests/test_comprehensive_integration.py"],
            "markers": ["integration"],
            "description": "Comprehensive end-to-end integration tests"
        },
        "all": {
            "files": [
                "tests/test_mcp_server_integration.py",
                "tests/test_aura_service_interactions.py", 
                "tests/test_comprehensive_integration.py"
            ],
            "markers": ["integration"],
            "description": "All integration tests"
        }
    }
    
    config = test_configs[args.test_type]
    
    print(f"Running {config['description']}")
    print(f"Test files: {', '.join(config['files'])}")
    print(f"Markers: {', '.join(config['markers'])}")
    print("=" * 80)
    
    # Build pytest command
    cmd = ["python", "-m", "pytest"]
    
    # Add test files
    cmd.extend(config["files"])
    
    # Add markers
    for marker in config["markers"]:
        cmd.extend(["-m", marker])
    
    # Add verbosity
    if args.verbose:
        cmd.append("-v")
    
    # Add parallel execution
    if args.parallel:
        cmd.extend(["-n", "auto"])
    
    # Add coverage
    if args.coverage:
        cmd.extend([
            "--cov=core",
            "--cov=models", 
            "--cov=api",
            "--cov-report=html",
            "--cov-report=term-missing"
        ])
    
    # Add other options
    cmd.extend([
        "--tb=short",
        "--strict-markers",
        "--disable-warnings",
        "-x"  # Stop on first failure
    ])
    
    print(f"Executing: {' '.join(cmd)}")
    print("-" * 80)
    
    # Run the tests
    result = subprocess.run(cmd, cwd=service_dir)
    
    if result.returncode == 0:
        print("\n" + "=" * 80)
        print("✅ All integration tests passed!")
        print("=" * 80)
    else:
        print("\n" + "=" * 80)
        print("❌ Some integration tests failed!")
        print("=" * 80)
    
    return result.returncode

if __name__ == "__main__":
    sys.exit(main())