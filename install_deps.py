import subprocess
import os
import sys

# Get the directory of the current script
script_dir = os.path.dirname(os.path.abspath(__file__))
virtual_env_dir = os.path.join(script_dir, ".venv_aura")
virtual_env_python = os.path.join(virtual_env_dir, "Scripts", "python.exe")
requirements_file = os.path.join(script_dir, "requirements-desktop.txt")

# Create virtual environment if it doesn't exist
if not os.path.exists(virtual_env_dir):
    print(f"Creating virtual environment at {virtual_env_dir}...")
    try:
        subprocess.run([sys.executable, "-m", "venv", virtual_env_dir], check=True)
        print("Virtual environment created successfully.")
    except subprocess.CalledProcessError as e:
        print(f"Error creating virtual environment: {e}")
        exit(1)

def run_pip_install(packages_list, is_requirements_file=False):
    # Construct the command as a single string for shell=True
    cmd_parts = [f'"{virtual_env_python}"', "-m", "pip", "install"]
    if is_requirements_file:
        cmd_parts.extend(["-r", f'"{requirements_file}"'])
    else:
        # For individual packages, if they contain spaces, they also need quoting
        # but for now, assuming simple package names
        cmd_parts.extend(packages_list)

    full_command = " ".join(cmd_parts)

    print(f"Running: {full_command}")
    # Use shell=True and pass the command as a single string
    result = subprocess.run(full_command, capture_output=True, text=True, shell=True)
    print(result.stdout)
    print(result.stderr)
    return result.returncode

# Install desktop requirements from file
print(f"Installing requirements from {requirements_file}...")
if run_pip_install(requirements_file, is_requirements_file=True) != 0:
    print("Error installing desktop requirements.")
    exit(1)

# Install development and testing dependencies
print("Installing development and testing dependencies...")
dev_packages = ["grpcio-tools", "pytest", "pytest-asyncio", "pytest-mock", "httpx", "respx", "pytest-cov"]
if run_pip_install(dev_packages) != 0:
    print("Error installing development and testing dependencies.")
    exit(1)

print("All dependencies installed successfully.")