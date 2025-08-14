import os

base_path = r"F:\AURA - Copy\AURA"
os.makedirs(os.path.join(base_path, "aura_web_ui"), exist_ok=True)
os.makedirs(os.path.join(base_path, "aura_web_ui", "src"), exist_ok=True)
print("Directories created successfully.")