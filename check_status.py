#!/usr/bin/env python3
import subprocess
import sys

def check_status():
    try:
        result = subprocess.run(["docker-compose", "ps"], 
                              capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print("AURA Service Status:")
            print(result.stdout)
        else:
            print("Could not get service status")
    except:
        print("Docker Compose not available")

if __name__ == "__main__":
    check_status()
