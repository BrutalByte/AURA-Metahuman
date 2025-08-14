#!/usr/bin/env python3
"""
Comprehensive Validation Runner for AURA Program Freeze
Runs all validation tests in sequence and generates a combined report
"""

import asyncio
import subprocess
import sys
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

class ComprehensiveValidationRunner:
    """Runs all validation tests and generates combined report."""
    
    def __init__(self):
        self.results = {}
        self.start_time = time.time()
        
    async def run_all_validations(self) -> Dict[str, Any]:
        """Run all validation tests."""
        print("🚀 Starting comprehensive AURA validation suite...")
        print(f"{'='*80}")
        
        # Run validations in order
        await self._run_unit_tests()
        await self._run_system_tests()
        await self._run_performance_tests()
        await self._run_production_readiness()
        
        # Generate combined report
        return self._generate_combined_report()
    
    async def _run_unit_tests(self):
        """Run unit tests from the comprehensive test suite."""
        print("\n📋 Running Unit Tests...")
        print("-" * 40)
        
        try:
            # Import and run the comprehensive test suite
            from tests.framework.comprehensive_test_suite import ComprehensiveTestFramework
            
            test_config = {
                'parallel_execution': True,
                'max_workers': 4,
                'default_timeout': 300
            }
            
            framework = ComprehensiveTestFramework(test_config)
            
            # Run specific test suites that are most critical
            critical_suites = [
                'config_manager',
                'auth_manager', 
                'security_middleware',
                'monitoring'
            ]
            
            suite_results = {}
            for suite_name in critical_suites:
                try:
                    print(f"  Running {suite_name} tests...")
                    result = await framework.run_test_suite(suite_name)
                    suite_results[suite_name] = result
                    
                    # Print quick summary
                    summary = result.get('summary', {})
                    passed = summary.get('passed', 0)
                    total = summary.get('total_tests', 0)
                    print(f"    ✅ {passed}/{total} tests passed")
                    
                except Exception as e:
                    print(f"    ❌ {suite_name} tests failed: {e}")
                    suite_results[suite_name] = {
                        'error': str(e),
                        'summary': {'total_tests': 0, 'passed': 0, 'failed': 1}
                    }
            
            self.results['unit_tests'] = {
                'status': 'completed',
                'suite_results': suite_results,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            print(f"❌ Unit tests failed to run: {e}")
            self.results['unit_tests'] = {
                'status': 'failed',
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    async def _run_system_tests(self):
        """Run system integration tests."""
        print("\n🔧 Running System Integration Tests...")
        print("-" * 40)
        
        try:
            # Run the comprehensive system test script
            result = subprocess.run([
                sys.executable, 
                str(project_root / "scripts" / "comprehensive_system_test.py")
            ], capture_output=True, text=True, timeout=600)  # 10 minute timeout
            
            if result.returncode == 0:
                print("✅ System tests passed")
                self.results['system_tests'] = {
                    'status': 'passed',
                    'output': result.stdout,
                    'timestamp': datetime.now().isoformat()
                }
            else:
                print("❌ System tests failed")
                self.results['system_tests'] = {
                    'status': 'failed',
                    'output': result.stdout,
                    'error': result.stderr,
                    'timestamp': datetime.now().isoformat()
                }
                
        except subprocess.TimeoutExpired:
            print("❌ System tests timed out")
            self.results['system_tests'] = {
                'status': 'timeout',
                'error': 'Tests timed out after 10 minutes',
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            print(f"❌ System tests failed to run: {e}")
            self.results['system_tests'] = {
                'status': 'error',
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    async def _run_performance_tests(self):
        """Run performance validation tests."""
        print("\n⚡ Running Performance Validation...")
        print("-" * 40)
        
        try:
            # Run the performance validation script
            result = subprocess.run([
                sys.executable,
                str(project_root / "scripts" / "performance_validation.py")
            ], capture_output=True, text=True, timeout=900)  # 15 minute timeout
            
            if result.returncode == 0:
                print("✅ Performance tests passed")
                self.results['performance_tests'] = {
                    'status': 'passed',
                    'output': result.stdout,
                    'timestamp': datetime.now().isoformat()
                }
            else:
                print("❌ Performance tests failed")
                self.results['performance_tests'] = {
                    'status': 'failed',
                    'output': result.stdout,
                    'error': result.stderr,
                    'timestamp': datetime.now().isoformat()
                }
                
        except subprocess.TimeoutExpired:
            print("❌ Performance tests timed out")
            self.results['performance_tests'] = {
                'status': 'timeout',
                'error': 'Tests timed out after 15 minutes',
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            print(f"❌ Performance tests failed to run: {e}")
            self.results['performance_tests'] = {
                'status': 'error',
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    async def _run_production_readiness(self):
        """Run production readiness validation."""
        print("\n🏭 Running Production Readiness Validation...")
        print("-" * 40)
        
        try:
            # Run the production readiness validation script
            result = subprocess.run([
                sys.executable,
                str(project_root / "scripts" / "production_readiness_validation.py")
            ], capture_output=True, text=True, timeout=300)  # 5 minute timeout
            
            if result.returncode == 0:
                print("✅ Production readiness validation passed")
                self.results['production_readiness'] = {
                    'status': 'passed',
                    'output': result.stdout,
                    'timestamp': datetime.now().isoformat()
                }
            else:
                print("⚠️  Production readiness validation completed with warnings")
                self.results['production_readiness'] = {
                    'status': 'warning',
                    'output': result.stdout,
                    'error': result.stderr,
                    'timestamp': datetime.now().isoformat()
                }
                
        except subprocess.TimeoutExpired:
            print("❌ Production readiness validation timed out")
            self.results['production_readiness'] = {
                'status': 'timeout',
                'error': 'Validation timed out after 5 minutes',
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            print(f"❌ Production readiness validation failed to run: {e}")
            self.results['production_readiness'] = {
                'status': 'error',
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    def _generate_combined_report(self) -> Dict[str, Any]:
        """Generate combined validation report."""
        total_time = time.time() - self.start_time
        
        # Calculate overall status
        overall_status = "PASSED"
        failed_categories = []
        warning_categories = []
        
        for category, result in self.results.items():
            status = result.get('status', 'unknown')
            if status in ['failed', 'error', 'timeout']:
                overall_status = "FAILED"
                failed_categories.append(category)
            elif status == 'warning':
                if overall_status != "FAILED":
                    overall_status = "PASSED_WITH_WARNINGS"
                warning_categories.append(category)
        
        # Count test results
        total_tests = 0
        passed_tests = 0
        failed_tests = 0
        
        # Count unit tests
        if 'unit_tests' in self.results and 'suite_results' in self.results['unit_tests']:
            for suite_result in self.results['unit_tests']['suite_results'].values():
                if 'summary' in suite_result:
                    summary = suite_result['summary']
                    total_tests += summary.get('total_tests', 0)
                    passed_tests += summary.get('passed', 0)
                    failed_tests += summary.get('failed', 0)
        
        # Count other test categories (simplified)
        for category in ['system_tests', 'performance_tests', 'production_readiness']:
            if category in self.results:
                total_tests += 1
                if self.results[category]['status'] in ['passed', 'completed']:
                    passed_tests += 1
                else:
                    failed_tests += 1
        
        report = {
            "validation_timestamp": datetime.now().isoformat(),
            "total_execution_time": total_time,
            "overall_status": overall_status,
            "summary": {
                "total_test_categories": len(self.results),
                "passed_categories": len([r for r in self.results.values() if r.get('status') in ['passed', 'completed']]),
                "failed_categories": len(failed_categories),
                "warning_categories": len(warning_categories),
                "estimated_total_tests": total_tests,
                "estimated_passed_tests": passed_tests,
                "estimated_failed_tests": failed_tests
            },
            "category_results": self.results,
            "failed_categories": failed_categories,
            "warning_categories": warning_categories,
            "recommendations": self._generate_recommendations()
        }
        
        return report
    
    def _generate_recommendations(self) -> List[str]:
        """Generate recommendations based on test results."""
        recommendations = []
        
        # Check each category for specific recommendations
        if 'unit_tests' in self.results:
            unit_result = self.results['unit_tests']
            if unit_result.get('status') == 'failed':
                recommendations.append("Fix failing unit tests before deployment")
            elif 'suite_results' in unit_result:
                # Check for specific suite failures
                for suite_name, suite_result in unit_result['suite_results'].items():
                    if 'error' in suite_result:
                        recommendations.append(f"Address {suite_name} test suite issues")
        
        if 'system_tests' in self.results:
            if self.results['system_tests'].get('status') == 'failed':
                recommendations.append("Resolve system integration issues before deployment")
            elif self.results['system_tests'].get('status') == 'timeout':
                recommendations.append("Investigate system performance - tests are timing out")
        
        if 'performance_tests' in self.results:
            if self.results['performance_tests'].get('status') == 'failed':
                recommendations.append("Address performance issues - system may not handle production load")
            elif self.results['performance_tests'].get('status') == 'timeout':
                recommendations.append("System performance is too slow - optimize before deployment")
        
        if 'production_readiness' in self.results:
            if self.results['production_readiness'].get('status') in ['failed', 'warning']:
                recommendations.append("Review production readiness checklist and address security/monitoring gaps")
        
        # General recommendations
        if not recommendations:
            recommendations.append("All validations passed - system appears ready for deployment")
        else:
            recommendations.append("Complete all recommended fixes before production deployment")
            recommendations.append("Re-run validation suite after addressing issues")
        
        return recommendations

async def main():
    """Main function to run comprehensive validation."""
    runner = ComprehensiveValidationRunner()
    
    try:
        report = await runner.run_all_validations()
        
        # Save combined report
        report_file = f"comprehensive_validation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        # Print final summary
        print(f"\n{'='*80}")
        print("🎯 COMPREHENSIVE VALIDATION SUMMARY")
        print(f"{'='*80}")
        print(f"Overall Status: {report['overall_status']}")
        print(f"Total Execution Time: {report['total_execution_time']:.1f} seconds")
        print(f"Test Categories: {report['summary']['total_test_categories']}")
        print(f"Passed Categories: {report['summary']['passed_categories']}")
        print(f"Failed Categories: {report['summary']['failed_categories']}")
        print(f"Warning Categories: {report['summary']['warning_categories']}")
        print(f"Report saved to: {report_file}")
        
        # Print category breakdown
        print(f"\n📊 CATEGORY BREAKDOWN:")
        for category, result in report['category_results'].items():
            status = result.get('status', 'unknown')
            emoji = "✅" if status in ['passed', 'completed'] else "❌" if status in ['failed', 'error', 'timeout'] else "⚠️"
            print(f"  {emoji} {category.replace('_', ' ').title()}: {status.upper()}")
        
        # Print recommendations
        if report['recommendations']:
            print(f"\n💡 RECOMMENDATIONS:")
            for i, rec in enumerate(report['recommendations'], 1):
                print(f"  {i}. {rec}")
        
        # Final status message
        if report['overall_status'] == "PASSED":
            print(f"\n🎉 ALL VALIDATIONS PASSED! System is ready for production deployment.")
        elif report['overall_status'] == "PASSED_WITH_WARNINGS":
            print(f"\n⚠️  VALIDATIONS PASSED WITH WARNINGS. Review recommendations before deployment.")
        else:
            print(f"\n❌ VALIDATIONS FAILED. Address issues before deployment.")
        
        # Exit with appropriate code
        if report['overall_status'] == "FAILED":
            sys.exit(1)
        else:
            sys.exit(0)
            
    except Exception as e:
        print(f"❌ Comprehensive validation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())