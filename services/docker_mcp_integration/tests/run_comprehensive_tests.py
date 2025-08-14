"""Test runner for comprehensive Docker MCP integration tests."""

import asyncio
import sys
import time
import argparse
from pathlib import Path
from typing import List, Dict, Any
import pytest


class ComprehensiveTestRunner:
    """Runner for comprehensive test suites."""
    
    def __init__(self):
        self.test_results = {}
        self.start_time = None
        self.end_time = None
    
    def run_unit_tests(self) -> Dict[str, Any]:
        """Run enhanced unit tests."""
        print("=" * 60)
        print("RUNNING ENHANCED UNIT TESTS")
        print("=" * 60)
        
        unit_test_files = [
            "test_mcp_protocol_adapter_enhanced.py",
            "test_docker_socket_integration_enhanced.py",
            "test_connection_resilience_enhanced.py"
        ]
        
        results = {}
        
        for test_file in unit_test_files:
            print(f"\nRunning {test_file}...")
            
            # Run pytest for specific file
            exit_code = pytest.main([
                "-v",
                "--tb=short",
                "--durations=10",
                f"services/docker_mcp_integration/tests/{test_file}"
            ])
            
            results[test_file] = {
                "exit_code": exit_code,
                "status": "PASSED" if exit_code == 0 else "FAILED"
            }
            
            print(f"Result: {results[test_file]['status']}")
        
        return results
    
    def run_integration_tests(self) -> Dict[str, Any]:
        """Run integration tests."""
        print("\n" + "=" * 60)
        print("RUNNING INTEGRATION TESTS")
        print("=" * 60)
        
        integration_test_files = [
            "test_mcp_server_integration.py",
            "test_aura_service_interactions.py"
        ]
        
        results = {}
        
        for test_file in integration_test_files:
            print(f"\nRunning {test_file}...")
            
            # Run pytest with integration marker
            exit_code = pytest.main([
                "-v",
                "--tb=short",
                "--durations=10",
                "-m", "integration",
                f"services/docker_mcp_integration/tests/{test_file}"
            ])
            
            results[test_file] = {
                "exit_code": exit_code,
                "status": "PASSED" if exit_code == 0 else "FAILED"
            }
            
            print(f"Result: {results[test_file]['status']}")
        
        return results
    
    def run_security_tests(self) -> Dict[str, Any]:
        """Run security tests."""
        print("\n" + "=" * 60)
        print("RUNNING SECURITY TESTS")
        print("=" * 60)
        
        security_test_files = [
            "test_security_comprehensive.py"
        ]
        
        results = {}
        
        for test_file in security_test_files:
            print(f"\nRunning {test_file}...")
            
            # Run pytest with security marker
            exit_code = pytest.main([
                "-v",
                "--tb=short",
                "--durations=10",
                "-m", "security",
                f"services/docker_mcp_integration/tests/{test_file}"
            ])
            
            results[test_file] = {
                "exit_code": exit_code,
                "status": "PASSED" if exit_code == 0 else "FAILED"
            }
            
            print(f"Result: {results[test_file]['status']}")
        
        return results
    
    def run_performance_tests(self) -> Dict[str, Any]:
        """Run performance tests."""
        print("\n" + "=" * 60)
        print("RUNNING PERFORMANCE TESTS")
        print("=" * 60)
        
        performance_test_files = [
            "test_performance_comprehensive.py"
        ]
        
        results = {}
        
        for test_file in performance_test_files:
            print(f"\nRunning {test_file}...")
            
            # Run pytest with performance marker
            exit_code = pytest.main([
                "-v",
                "--tb=short",
                "--durations=10",
                "-m", "performance",
                f"services/docker_mcp_integration/tests/{test_file}"
            ])
            
            results[test_file] = {
                "exit_code": exit_code,
                "status": "PASSED" if exit_code == 0 else "FAILED"
            }
            
            print(f"Result: {results[test_file]['status']}")
        
        return results
    
    def run_all_tests(self) -> Dict[str, Any]:
        """Run all comprehensive tests."""
        self.start_time = time.time()
        
        print("Starting comprehensive test suite for Docker MCP Integration")
        print(f"Start time: {time.ctime(self.start_time)}")
        
        # Run test suites in order
        self.test_results["unit_tests"] = self.run_unit_tests()
        self.test_results["integration_tests"] = self.run_integration_tests()
        self.test_results["security_tests"] = self.run_security_tests()
        self.test_results["performance_tests"] = self.run_performance_tests()
        
        self.end_time = time.time()
        
        return self.test_results
    
    def generate_test_report(self) -> str:
        """Generate comprehensive test report."""
        if not self.test_results:
            return "No test results available"
        
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("COMPREHENSIVE TEST REPORT - DOCKER MCP INTEGRATION")
        report_lines.append("=" * 80)
        
        if self.start_time and self.end_time:
            duration = self.end_time - self.start_time
            report_lines.append(f"Test Duration: {duration:.2f} seconds")
            report_lines.append(f"Start Time: {time.ctime(self.start_time)}")
            report_lines.append(f"End Time: {time.ctime(self.end_time)}")
        
        report_lines.append("")
        
        # Summary statistics
        total_suites = 0
        passed_suites = 0
        failed_suites = 0
        
        for suite_name, suite_results in self.test_results.items():
            total_suites += len(suite_results)
            for test_file, result in suite_results.items():
                if result["status"] == "PASSED":
                    passed_suites += 1
                else:
                    failed_suites += 1
        
        report_lines.append("SUMMARY")
        report_lines.append("-" * 40)
        report_lines.append(f"Total Test Files: {total_suites}")
        report_lines.append(f"Passed: {passed_suites}")
        report_lines.append(f"Failed: {failed_suites}")
        report_lines.append(f"Success Rate: {(passed_suites/total_suites)*100:.1f}%" if total_suites > 0 else "N/A")
        report_lines.append("")
        
        # Detailed results by suite
        for suite_name, suite_results in self.test_results.items():
            report_lines.append(f"{suite_name.upper().replace('_', ' ')}")
            report_lines.append("-" * 40)
            
            for test_file, result in suite_results.items():
                status_symbol = "✓" if result["status"] == "PASSED" else "✗"
                report_lines.append(f"{status_symbol} {test_file}: {result['status']}")
            
            report_lines.append("")
        
        # Recommendations based on results
        report_lines.append("RECOMMENDATIONS")
        report_lines.append("-" * 40)
        
        if failed_suites == 0:
            report_lines.append("✓ All tests passed! The Docker MCP integration is ready for deployment.")
        else:
            report_lines.append(f"✗ {failed_suites} test file(s) failed. Review failures before deployment:")
            
            for suite_name, suite_results in self.test_results.items():
                for test_file, result in suite_results.items():
                    if result["status"] == "FAILED":
                        report_lines.append(f"  - Fix issues in {test_file}")
        
        report_lines.append("")
        report_lines.append("=" * 80)
        
        return "\n".join(report_lines)
    
    def save_report(self, filename: str = None):
        """Save test report to file."""
        if filename is None:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"docker_mcp_test_report_{timestamp}.txt"
        
        report = self.generate_test_report()
        
        with open(filename, 'w') as f:
            f.write(report)
        
        print(f"\nTest report saved to: {filename}")


def main():
    """Main function for running comprehensive tests."""
    parser = argparse.ArgumentParser(description="Run comprehensive Docker MCP integration tests")
    parser.add_argument(
        "--suite",
        choices=["unit", "integration", "security", "performance", "all"],
        default="all",
        help="Test suite to run (default: all)"
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Generate and save test report"
    )
    parser.add_argument(
        "--report-file",
        type=str,
        help="Custom filename for test report"
    )
    
    args = parser.parse_args()
    
    runner = ComprehensiveTestRunner()
    
    try:
        if args.suite == "all":
            results = runner.run_all_tests()
        elif args.suite == "unit":
            results = {"unit_tests": runner.run_unit_tests()}
        elif args.suite == "integration":
            results = {"integration_tests": runner.run_integration_tests()}
        elif args.suite == "security":
            results = {"security_tests": runner.run_security_tests()}
        elif args.suite == "performance":
            results = {"performance_tests": runner.run_performance_tests()}
        
        runner.test_results = results
        
        # Print summary report
        print("\n" + runner.generate_test_report())
        
        # Save report if requested
        if args.report:
            runner.save_report(args.report_file)
        
        # Exit with appropriate code
        failed_tests = any(
            result["status"] == "FAILED"
            for suite_results in results.values()
            for result in suite_results.values()
        )
        
        sys.exit(1 if failed_tests else 0)
        
    except KeyboardInterrupt:
        print("\nTest execution interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\nError running tests: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()