import sys
import os

print("Current working directory:", os.getcwd())
print("Python path (sys.path):")
for p in sys.path:
    print(f"  - {p}")

try:
    from services.auth_service.main import AuthServiceLogic
    print("Successfully imported services.auth_service.main")
except ImportError as e:
    print(f"Failed to import services.auth_service.main: {e}")
