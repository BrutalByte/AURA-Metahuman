import os
file_to_delete = "F:/AURA - Copy/AURA/services/llm_service/conftest.py"
if os.path.exists(file_to_delete):
    os.remove(file_to_delete)
    print(f"Successfully deleted {file_to_delete}")
else:
    print(f"File not found: {file_to_delete}")
