#!/usr/bin/env python3
"""
Test Extended AURA Services
Test additional services beyond the core AI functionality
"""

import requests
import time

def test_service(name, url, timeout=5):
    """Test if a service is responding"""
    try:
        response = requests.get(url, timeout=timeout)
        status = "✅ WORKING" if response.status_code == 200 else f"⚠️ HTTP {response.status_code}"
        print(f"{name:25} {status}")
        return response.status_code == 200
    except requests.exceptions.RequestException as e:
        print(f"{name:25} ❌ FAILED - {str(e)[:50]}")
        return False

def main():
    print("🎯 AURA Extended Services Test")
    print("=" * 60)
    
    # Core services (should be working)
    core_services = [
        ("LLM Service", "http://localhost:8080/health"),
        ("Search Service", "http://localhost:8091/health"),
    ]
    
    # Extended services (may have issues)
    extended_services = [
        ("Web Interface", "http://localhost:8090"),
        ("Memory Service", "http://localhost:8001/health"),
        ("Knowledge Service", "http://localhost:8092/health"),
        ("Health Monitor", "http://localhost:8097/health"),
        ("Neo4j Browser", "http://localhost:7474"),
        ("Docker MCP", "http://localhost:8096/health"),
    ]
    
    print("🔧 Core AI Services:")
    core_working = 0
    for name, url in core_services:
        if test_service(name, url):
            core_working += 1
        time.sleep(0.5)
    
    print("\n🌐 Extended Services:")
    extended_working = 0
    for name, url in extended_services:
        if test_service(name, url):
            extended_working += 1
        time.sleep(0.5)
    
    print("=" * 60)
    print(f"📊 Core Services: {core_working}/{len(core_services)} working")
    print(f"📊 Extended Services: {extended_working}/{len(extended_services)} working")
    print(f"📊 Total: {core_working + extended_working}/{len(core_services) + len(extended_services)} working")
    
    if core_working == len(core_services):
        print("🎉 AURA Core: FULLY OPERATIONAL")
        print("✅ Essential AI functionality is working")
        
        if extended_working >= len(extended_services) * 0.5:
            print("🌟 AURA Extended: MOSTLY OPERATIONAL")
            return 0
        else:
            print("🔧 AURA Extended: NEEDS ATTENTION")
            return 0  # Still success since core is working
    else:
        print("⚠️ AURA Core: ISSUES DETECTED")
        return 1

if __name__ == "__main__":
    exit(main())