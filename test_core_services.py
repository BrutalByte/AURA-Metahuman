#!/usr/bin/env python3
"""
Test Core AURA Services
Quick test of the essential services to verify the installation
"""

import requests
import time

def test_service(name, url, timeout=5):
    """Test if a service is responding"""
    try:
        response = requests.get(url, timeout=timeout)
        status = "✅ WORKING" if response.status_code == 200 else f"⚠️ HTTP {response.status_code}"
        print(f"{name:20} {status}")
        return response.status_code == 200
    except requests.exceptions.RequestException as e:
        print(f"{name:20} ❌ FAILED - {str(e)[:50]}")
        return False

def main():
    print("🎯 AURA Core Services Test")
    print("=" * 50)
    
    services = [
        ("LLM Service", "http://localhost:8080/health"),
        ("Search Service", "http://localhost:8091/health"),
        ("Neo4j Database", "http://localhost:7474"),
        ("Milvus Vector DB", "http://localhost:9091/metrics"),
    ]
    
    working_services = 0
    total_services = len(services)
    
    for name, url in services:
        if test_service(name, url):
            working_services += 1
        time.sleep(0.5)
    
    print("=" * 50)
    print(f"📊 Results: {working_services}/{total_services} services working")
    
    if working_services >= total_services * 0.75:  # 75% success rate
        print("🎉 AURA Core Installation: SUCCESS")
        print("✅ Essential AI services are operational")
        return 0
    else:
        print("⚠️ AURA Core Installation: PARTIAL")
        print("🔧 Some services need attention")
        return 1

if __name__ == "__main__":
    exit(main())