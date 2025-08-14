#!/usr/bin/env python3
"""
AURA Test Runner
Comprehensive test execution with reporting and analysis
"""

import os
import sys
import subprocess
import argparse
import time
from pathlib import Path
from typing import List, Dict, Any
import json

class AuraTestRunner:
    """Comprehensive test runner for AURA"""
    
    def __init__(self):
        self.root_dir = Path(__file__).parent.parent
        self.test_dir = self.root_dir / "tests"
        self.reports_dir = self.root_dir / "test_reports"
        
        # Ensure reports directory exists
        self.reports_dir.mkdir(exist_ok=True)
        
        # Test categories
        self.test_categories = {
            "unit": "Unit tests (fast, isolated)",
            "integration": "Integration tests (may require services)",
            "slow": "Slow running tests",
            "performance": "Performance and benchmark tests",
            "smoke": "Basic smoke tests"
        }
    
    def run_command(self, cmd: List[str], capture_output: bool = True) -> subprocess.CompletedProcess:
        """Run a command and return the result"""
        print(f"🔧 Running: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                cwd=self.root_dir,
                capture_output=capture_output,
                text=True,
                timeout=600  # 10 minute timeout
            )
            return result
        except subprocess.TimeoutExpired:
            print("❌ Command timed out")
            raise
        except Exception as e:
            print(f"❌ Command failed: {e}")
            raise
    
    def check_dependencies(self) -> bool:
        """Check if test dependencies are installed"""
        print("🔍 Checking test dependencies...")
        
        required_packages = [
            "pytest",
            "pytest-asyncio", 
            "pytest-cov",
            "pytest-mock",
            "aiohttp"
        ]
        
        missing_packages = []
        
        for package in required_packages:
            try:
                __import__(package.replace("-", "_"))
            except ImportError:
                missing_packages.append(package)
        
        if missing_packages:
            print(f"❌ Missing test dependencies: {', '.join(missing_packages)}")
            print("Install with: pip install pytest pytest-asyncio pytest-cov pytest-mock aiohttp")
            return False
        
        print("✅ All test dependencies are installed")
        return True
    
    def run_tests(
        self,
        test_path: str = "",
        markers: List[str] = None,
        verbose: bool = True,
        coverage: bool = True,
        parallel: bool = False,
        fail_fast: bool = False,
        output_format: str = "terminal"
    ) -> Dict[str, Any]:
        """Run tests with specified options"""
        
        if not self.check_dependencies():
            return {"success": False, "error": "Missing dependencies"}
        
        # Build pytest command
        cmd = ["python", "-m", "pytest"]
        
        # Test path
        if test_path:
            cmd.append(test_path)
        else:
            cmd.append(str(self.test_dir))
        
        # Markers
        if markers:
            for marker in markers:
                cmd.extend(["-m", marker])
        
        # Verbosity
        if verbose:
            cmd.append("-v")
        else:
            cmd.append("-q")
        
        # Coverage
        if coverage:
            cmd.extend([
                "--cov=core_modules",
                "--cov-report=html:test_reports/htmlcov",
                "--cov-report=term-missing",
                "--cov-report=xml:test_reports/coverage.xml"
            ])
        
        # Parallel execution
        if parallel:
            cmd.extend(["-n", "auto"])
        
        # Fail fast
        if fail_fast:
            cmd.append("-x")
        
        # Output format
        if output_format == "junit":
            cmd.extend(["--junit-xml=test_reports/junit.xml"])
        elif output_format == "json":
            cmd.extend(["--json-report", "--json-report-file=test_reports/report.json"])
        
        # Additional options
        cmd.extend([
            "--tb=short",
            "--durations=10",
            f"--html=test_reports/report.html",
            "--self-contained-html"
        ])
        
        print(f"🚀 Running tests...")
        start_time = time.time()
        
        try:
            result = self.run_command(cmd, capture_output=False)
            end_time = time.time()
            
            test_result = {
                "success": result.returncode == 0,
                "duration": end_time - start_time,
                "return_code": result.returncode,
                "command": " ".join(cmd)
            }
            
            if result.returncode == 0:
                print(f"✅ Tests completed successfully in {test_result['duration']:.2f}s")
            else:
                print(f"❌ Tests failed with return code {result.returncode}")
            
            return test_result
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "duration": time.time() - start_time
            }
    
    def run_smoke_tests(self) -> Dict[str, Any]:
        """Run basic smoke tests"""
        print("💨 Running smoke tests...")
        return self.run_tests(
            markers=["smoke"],
            verbose=False,
            coverage=False,
            fail_fast=True
        )
    
    def run_unit_tests(self) -> Dict[str, Any]:
        """Run unit tests"""
        print("🧪 Running unit tests...")
        return self.run_tests(
            markers=["unit"],
            coverage=True,
            parallel=True
        )
    
    def run_integration_tests(self) -> Dict[str, Any]:
        """Run integration tests"""
        print("🔗 Running integration tests...")
        return self.run_tests(
            markers=["integration"],
            coverage=True,
            parallel=False  # Integration tests may conflict
        )
    
    def run_performance_tests(self) -> Dict[str, Any]:
        """Run performance tests"""
        print("⚡ Running performance tests...")
        return self.run_tests(
            markers=["performance"],
            coverage=False,
            verbose=True
        )
    
    def run_all_tests(self) -> Dict[str, Any]:
        """Run all tests"""
        print("🎯 Running all tests...")
        return self.run_tests(
            coverage=True,
            parallel=True
        )
    
    def lint_code(self) -> Dict[str, Any]:
        """Run code linting"""
        print("🔍 Running code linting...")
        
        lint_results = {}
        
        # Check if flake8 is available
        try:
            result = self.run_command(["python", "-m", "flake8", "core_modules", "tests"])
            lint_results["flake8"] = {
                "success": result.returncode == 0,
                "output": result.stdout + result.stderr
            }
        except Exception as e:
            lint_results["flake8"] = {"success": False, "error": str(e)}
        
        # Check if black is available
        try:
            result = self.run_command(["python", "-m", "black", "--check", "core_modules", "tests"])
            lint_results["black"] = {
                "success": result.returncode == 0,
                "output": result.stdout + result.stderr
            }
        except Exception as e:
            lint_results["black"] = {"success": False, "error": str(e)}
        
        return lint_results
    
    def format_code(self) -> Dict[str, Any]:
        """Format code with black"""
        print("🎨 Formatting code...")
        
        try:
            result = self.run_command(["python", "-m", "black", "core_modules", "tests"])
            return {
                "success": result.returncode == 0,
                "output": result.stdout + result.stderr
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def type_check(self) -> Dict[str, Any]:
        """Run type checking with mypy"""
        print("🔍 Running type checking...")
        
        try:
            result = self.run_command(["python", "-m", "mypy", "core_modules"])
            return {
                "success": result.returncode == 0,
                "output": result.stdout + result.stderr
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def generate_coverage_report(self) -> Dict[str, Any]:
        """Generate detailed coverage report"""
        print("📊 Generating coverage report...")
        
        try:
            # Run tests with coverage
            test_result = self.run_tests(coverage=True, verbose=False)
            
            if not test_result["success"]:
                return {"success": False, "error": "Tests failed"}
            
            # Generate additional coverage formats
            coverage_commands = [
                ["python", "-m", "coverage", "html", "-d", "test_reports/htmlcov"],
                ["python", "-m", "coverage", "xml", "-o", "test_reports/coverage.xml"],
                ["python", "-m", "coverage", "json", "-o", "test_reports/coverage.json"]
            ]
            
            for cmd in coverage_commands:
                try:
                    self.run_command(cmd)
                except Exception as e:
                    print(f"⚠️  Coverage command failed: {e}")
            
            # Get coverage percentage
            result = self.run_command(["python", "-m", "coverage", "report", "--format=total"])
            coverage_percent = float(result.stdout.strip()) if result.stdout.strip() else 0
            
            return {
                "success": True,
                "coverage_percent": coverage_percent,
                "reports_generated": [
                    "test_reports/htmlcov/index.html",
                    "test_reports/coverage.xml",
                    "test_reports/coverage.json"
                ]
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def run_security_scan(self) -> Dict[str, Any]:
        """Run security scanning with bandit"""
        print("🔒 Running security scan...")
        
        try:
            result = self.run_command([
                "python", "-m", "bandit", "-r", "core_modules",
                "-f", "json", "-o", "test_reports/security.json"
            ])
            
            return {
                "success": result.returncode == 0,
                "output": result.stdout + result.stderr,
                "report_file": "test_reports/security.json"
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def run_full_quality_check(self) -> Dict[str, Any]:
        """Run comprehensive quality checks"""
        print("🎯 Running full quality check...")
        
        results = {}
        
        # Run tests
        results["tests"] = self.run_all_tests()
        
        # Run linting
        results["linting"] = self.lint_code()
        
        # Run type checking
        results["type_check"] = self.type_check()
        
        # Generate coverage
        results["coverage"] = self.generate_coverage_report()
        
        # Security scan
        results["security"] = self.run_security_scan()
        
        # Overall success
        overall_success = all(
            result.get("success", False) 
            for result in results.values()
            if isinstance(result, dict)
        )
        
        results["overall_success"] = overall_success
        
        return results
    
    def print_summary(self, results: Dict[str, Any]):
        """Print test results summary"""
        print("\n" + "=" * 60)
        print("                TEST RESULTS SUMMARY")
        print("=" * 60)
        
        if isinstance(results, dict) and "overall_success" in results:
            # Full quality check results
            for check_name, result in results.items():
                if check_name == "overall_success":
                    continue
                
                if isinstance(result, dict):
                    status = "✅ PASS" if result.get("success", False) else "❌ FAIL"
                    print(f"{check_name.upper():<15} {status}")
                    
                    if "coverage_percent" in result:
                        print(f"                Coverage: {result['coverage_percent']:.1f}%")
            
            print("-" * 60)
            overall_status = "✅ ALL CHECKS PASSED" if results["overall_success"] else "❌ SOME CHECKS FAILED"
            print(f"OVERALL:        {overall_status}")
            
        else:
            # Single test run results
            status = "✅ PASS" if results.get("success", False) else "❌ FAIL"
            duration = results.get("duration", 0)
            print(f"STATUS:         {status}")
            print(f"DURATION:       {duration:.2f}s")
            
            if "error" in results:
                print(f"ERROR:          {results['error']}")
        
        print("=" * 60)
        print(f"Reports saved to: {self.reports_dir}")
        print("=" * 60)

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="AURA Test Runner")
    
    # Test type selection
    test_group = parser.add_mutually_exclusive_group()
    test_group.add_argument("--smoke", action="store_true", help="Run smoke tests")
    test_group.add_argument("--unit", action="store_true", help="Run unit tests")
    test_group.add_argument("--integration", action="store_true", help="Run integration tests")
    test_group.add_argument("--performance", action="store_true", help="Run performance tests")
    test_group.add_argument("--all", action="store_true", help="Run all tests")
    test_group.add_argument("--quality", action="store_true", help="Run full quality check")
    
    # Test options
    parser.add_argument("--path", help="Specific test path to run")
    parser.add_argument("--markers", nargs="+", help="Test markers to run")
    parser.add_argument("--no-coverage", action="store_true", help="Disable coverage reporting")
    parser.add_argument("--parallel", action="store_true", help="Run tests in parallel")
    parser.add_argument("--fail-fast", action="store_true", help="Stop on first failure")
    parser.add_argument("--format", choices=["terminal", "junit", "json"], 
                       default="terminal", help="Output format")
    
    # Code quality options
    parser.add_argument("--lint", action="store_true", help="Run code linting")
    parser.add_argument("--format-code", action="store_true", help="Format code with black")
    parser.add_argument("--type-check", action="store_true", help="Run type checking")
    parser.add_argument("--security", action="store_true", help="Run security scan")
    parser.add_argument("--coverage-only", action="store_true", help="Generate coverage report only")
    
    args = parser.parse_args()
    
    runner = AuraTestRunner()
    
    # Handle code quality options
    if args.lint:
        results = runner.lint_code()
    elif args.format_code:
        results = runner.format_code()
    elif args.type_check:
        results = runner.type_check()
    elif args.security:
        results = runner.run_security_scan()
    elif args.coverage_only:
        results = runner.generate_coverage_report()
    elif args.quality:
        results = runner.run_full_quality_check()
    
    # Handle test type selection
    elif args.smoke:
        results = runner.run_smoke_tests()
    elif args.unit:
        results = runner.run_unit_tests()
    elif args.integration:
        results = runner.run_integration_tests()
    elif args.performance:
        results = runner.run_performance_tests()
    elif args.all:
        results = runner.run_all_tests()
    
    # Handle custom test run
    else:
        results = runner.run_tests(
            test_path=args.path or "",
            markers=args.markers,
            coverage=not args.no_coverage,
            parallel=args.parallel,
            fail_fast=args.fail_fast,
            output_format=args.format
        )
    
    # Print summary
    runner.print_summary(results)
    
    # Exit with appropriate code
    if isinstance(results, dict):
        if "overall_success" in results:
            sys.exit(0 if results["overall_success"] else 1)
        else:
            sys.exit(0 if results.get("success", False) else 1)
    else:
        sys.exit(1)

if __name__ == "__main__":
    main()