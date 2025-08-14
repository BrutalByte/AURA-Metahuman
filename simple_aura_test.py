#!/usr/bin/env python3
"""
Simple AURA Access Test
Test direct access to AURA's AI capabilities
"""

import requests
import json

def test_llm_service():
    """Test the LLM service directly"""
    try:
        # Test health endpoint
        health_response = requests.get("http://localhost:8080/health", timeout=5)
        if health_response.status_code == 200:
            print("✅ LLM Service is healthy")
            
            # Try to get available endpoints
            try:
                # Test if there's a chat or completion endpoint
                endpoints_to_try = [
                    "http://localhost:8080/v1/chat/completions",
                    "http://localhost:8080/chat",
                    "http://localhost:8080/generate",
                    "http://localhost:8080/completions"
                ]
                
                for endpoint in endpoints_to_try:
                    try:
                        response = requests.get(endpoint, timeout=2)
                        if response.status_code != 404:
                            print(f"✅ Found endpoint: {endpoint} (Status: {response.status_code})")
                    except:
                        pass
                        
            except Exception as e:
                print(f"⚠️ Could not test LLM endpoints: {e}")
                
        return True
    except Exception as e:
        print(f"❌ LLM Service test failed: {e}")
        return False

def test_search_service():
    """Test the search service"""
    try:
        response = requests.get("http://localhost:8091/health", timeout=5)
        if response.status_code == 200:
            print("✅ Search Service is healthy")
            return True
    except Exception as e:
        print(f"❌ Search Service test failed: {e}")
        return False

def test_neo4j():
    """Test Neo4j browser access"""
    try:
        response = requests.get("http://localhost:7474", timeout=5)
        if response.status_code == 200:
            print("✅ Neo4j Browser is accessible")
            return True
    except Exception as e:
        print(f"❌ Neo4j test failed: {e}")
        return False

def main():
    print("🎯 AURA Simple Access Test")
    print("=" * 50)
    
    working_services = 0
    
    if test_llm_service():
        working_services += 1
    
    if test_search_service():
        working_services += 1
        
    if test_neo4j():
        working_services += 1
    
    print("=" * 50)
    print(f"📊 Working Services: {working_services}/3")
    
    if working_services >= 2:
        print("🎉 AURA Core is accessible!")
        print("\n🌐 Access Points:")
        print("• LLM AI Service: http://localhost:8080")
        print("• Search Service: http://localhost:8091") 
        print("• Neo4j Database: http://localhost:7474")
        print("\n💡 You can interact with AURA's AI through these endpoints")
        return 0
    else:
        print("⚠️ AURA has limited accessibility")
        return 1

if __name__ == "__main__":
    exit(main())