#!/usr/bin/env python3
"""
Test script for graceful degradation system integration
"""

import asyncio
import httpx
import json
import time
from typing import Dict, Any

class GracefulDegradationTester:
    """Test the graceful degradation system integration"""
    
    def __init__(self, base_url: str = "http://localhost:8090"):
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def test_system_status(self) -> Dict[str, Any]:
        """Test comprehensive system status endpoint"""
        print("Testing comprehensive system status...")
        
        try:
            response = await self.client.get(f"{self.base_url}/api/status/comprehensive")
            if response.status_code == 200:
                data = response.json()
                print(f"✓ System status retrieved successfully")
                print(f"  - Graceful degradation available: {data['web_server']['graceful_degradation_available']}")
                print(f"  - Fallback system available: {data['web_server']['fallback_system_available']}")
                print(f"  - Circuit breaker available: {data['web_server']['circuit_breaker_available']}")
                
                if 'degradation' in data:
                    print(f"  - System capability level: {data['degradation']['system_level']}")
                    print(f"  - Available features: {len(data['degradation']['available_features'])}")
                    print(f"  - Degraded features: {len(data['degradation']['degraded_features'])}")
                
                return data
            else:
                print(f"✗ Failed to get system status: {response.status_code}")
                return {}
        except Exception as e:
            print(f"✗ Error testing system status: {e}")
            return {}
    
    async def test_capability_status(self) -> Dict[str, Any]:
        """Test capability status endpoint"""
        print("\nTesting capability status...")
        
        try:
            response = await self.client.get(f"{self.base_url}/api/status/capabilities")
            if response.status_code == 200:
                data = response.json()
                print(f"✓ Capability status retrieved successfully")
                print(f"  - System level: {data['system_level']}")
                print(f"  - Features: {list(data['features'].keys())}")
                return data
            else:
                print(f"✗ Failed to get capability status: {response.status_code}")
                return {}
        except Exception as e:
            print(f"✗ Error testing capability status: {e}")
            return {}
    
    async def test_fallback_endpoints(self):
        """Test fallback endpoints"""
        print("\nTesting fallback endpoints...")
        
        fallback_endpoints = [
            "/api/models/fallback",
            "/api/chat/fallback",
            "/api/memory/fallback",
            "/api/knowledge/fallback",
            "/api/search/fallback",
            "/api/speech/voices/fallback",
            "/api/docker/containers/fallback"
        ]
        
        for endpoint in fallback_endpoints:
            try:
                if endpoint == "/api/chat/fallback":
                    # POST request with message
                    response = await self.client.post(
                        f"{self.base_url}{endpoint}",
                        json={
                            "messages": [
                                {"role": "user", "content": "Hello, how are you?"}
                            ]
                        }
                    )
                else:
                    # GET request
                    response = await self.client.get(f"{self.base_url}{endpoint}")
                
                if response.status_code == 200:
                    data = response.json()
                    print(f"✓ {endpoint}: Working")
                    if 'degraded' in data or 'fallback' in data:
                        print(f"  - Properly marked as degraded/fallback")
                else:
                    print(f"✗ {endpoint}: Failed ({response.status_code})")
                    
            except Exception as e:
                print(f"✗ {endpoint}: Error - {e}")
    
    async def test_circuit_breaker_status(self):
        """Test circuit breaker status"""
        print("\nTesting circuit breaker status...")
        
        try:
            response = await self.client.get(f"{self.base_url}/api/circuit-breaker/status")
            if response.status_code == 200:
                data = response.json()
                print(f"✓ Circuit breaker status retrieved")
                for service, status in data['circuit_breakers'].items():
                    print(f"  - {service}: {status['state']} (failures: {status['failure_count']})")
                return data
            else:
                print(f"✗ Failed to get circuit breaker status: {response.status_code}")
                return {}
        except Exception as e:
            print(f"✗ Error testing circuit breaker status: {e}")
            return {}
    
    async def test_enhanced_chat(self):
        """Test enhanced chat endpoint with degradation awareness"""
        print("\nTesting enhanced chat endpoint...")
        
        try:
            response = await self.client.post(
                f"{self.base_url}/api/chat/enhanced",
                json={
                    "messages": [
                        {"role": "user", "content": "What are your current capabilities?"}
                    ],
                    "model": "test"
                }
            )
            
            print(f"Response status: {response.status_code}")
            
            # Check headers for degradation indicators
            headers = dict(response.headers)
            if 'x-aura-cached' in headers:
                print(f"✓ Response served from cache: {headers['x-aura-cached']}")
                print(f"  - Reason: {headers.get('x-aura-reason', 'unknown')}")
            
            if 'x-aura-degraded' in headers:
                print(f"✓ Response marked as degraded: {headers['x-aura-degraded']}")
            
            if response.status_code == 200:
                data = response.json()
                if 'degraded' in data:
                    print(f"✓ Response properly marked as degraded")
                print(f"✓ Enhanced chat working")
            else:
                print(f"Enhanced chat response: {response.status_code}")
                
        except Exception as e:
            print(f"✗ Error testing enhanced chat: {e}")
    
    async def test_service_health_integration(self):
        """Test integration with service health monitoring"""
        print("\nTesting service health integration...")
        
        try:
            response = await self.client.get(f"{self.base_url}/api/status/all")
            if response.status_code == 200:
                data = response.json()
                print(f"✓ Service health data retrieved")
                
                healthy_services = []
                unhealthy_services = []
                
                for service, status in data.items():
                    if status['status'] in ['healthy', 'ok']:
                        healthy_services.append(service)
                    else:
                        unhealthy_services.append(service)
                
                print(f"  - Healthy services: {len(healthy_services)}")
                print(f"  - Unhealthy services: {len(unhealthy_services)}")
                
                if unhealthy_services:
                    print(f"  - Unhealthy: {unhealthy_services}")
                
                return data
            else:
                print(f"✗ Failed to get service health: {response.status_code}")
                return {}
        except Exception as e:
            print(f"✗ Error testing service health: {e}")
            return {}
    
    async def run_all_tests(self):
        """Run all graceful degradation tests"""
        print("=" * 60)
        print("AURA Graceful Degradation System Test")
        print("=" * 60)
        
        # Test system status
        system_status = await self.test_system_status()
        
        # Test capability status
        capability_status = await self.test_capability_status()
        
        # Test fallback endpoints
        await self.test_fallback_endpoints()
        
        # Test circuit breaker status
        circuit_status = await self.test_circuit_breaker_status()
        
        # Test enhanced chat
        await self.test_enhanced_chat()
        
        # Test service health integration
        service_health = await self.test_service_health_integration()
        
        print("\n" + "=" * 60)
        print("Test Summary")
        print("=" * 60)
        
        if system_status:
            print("✓ System status endpoint working")
        else:
            print("✗ System status endpoint failed")
        
        if capability_status:
            print("✓ Capability status endpoint working")
        else:
            print("✗ Capability status endpoint failed")
        
        if circuit_status:
            print("✓ Circuit breaker status endpoint working")
        else:
            print("✗ Circuit breaker status endpoint failed")
        
        if service_health:
            print("✓ Service health integration working")
        else:
            print("✗ Service health integration failed")
        
        print("\nGraceful degradation system test completed!")
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()

async def main():
    """Main test function"""
    tester = GracefulDegradationTester()
    try:
        await tester.run_all_tests()
    finally:
        await tester.close()

if __name__ == "__main__":
    asyncio.run(main())