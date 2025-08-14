import os
import shutil

volume_path = "F:/AURA - Copy/AURA/volumes/milvus"
if os.path.exists(volume_path):
    shutil.rmtree(volume_path)
    print(f"Directory {volume_path} removed successfully.")
else:
    print(f"Directory {volume_path} does not exist.")