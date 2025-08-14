# Backend server management module for AURA LLM Service
import os
import time
import asyncio
import logging
import subprocess
from typing import Dict, List, Optional, Any

import httpx

# Configure logging
logger = logging.getLogger("llm_service.backend_manager")

# Environment variables
VLLM_HOST = os.environ.get("VLLM_HOST", "127.0.0.1")  # Internal binding host for the backend server
VLLM_INTERNAL_PORT = int(os.environ.get("VLLM_INTERNAL_PORT", "8000"))  # Port for the backend server
VLLM_MODEL = os.environ.get("VLLM_MODEL", "mistralai/Mistral-7B-Instruct-v0.1")  # Default vLLM model
LLAMA_CPP_MODEL_PATH = os.environ.get("LLAMA_CPP_MODEL_PATH", "")  # Path to llama.cpp model if used
VLLM_GPU_UTILIZATION = float(os.environ.get("VLLM_GPU_UTILIZATION", 0.90))
BACKEND_PREFERENCE = os.environ.get("AURA_LLM_BACKEND_PREFERENCE", "vllm").lower()  # vllm, llama_cpp
VLLM_STARTUP_TIMEOUT = int(os.environ.get("VLLM_STARTUP_TIMEOUT", "180"))  # Timeout for backend server readiness

class BackendManager:
    """Manager for LLM backend server (vLLM or llama.cpp)."""
    
    def __init__(self):
        self.backend_process: Optional[subprocess.Popen] = None
        self.backend_type = "unknown"
        self.backend_ready = asyncio.Event()
        self.client = None
    
    def detect_hardware(self) -> Dict:
        """Detect available hardware for LLM inference."""
        hw_info = {"gpus": [], "cpu_info": {}}
        
        # Check for NVIDIA GPUs using nvidia-smi
        try:
            result = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader"], 
                                capture_output=True, text=True, check=True)
            
            for i, line in enumerate(result.stdout.strip().split('\n')):
                if line.strip():
                    name, total_mem, free_mem = [part.strip() for part in line.split(',')]
                    hw_info["gpus"].append({
                        "index": i,
                        "name": name,
                        "total_memory": total_mem,
                        "free_memory": free_mem
                    })
            
            logger.info(f"Detected {len(hw_info['gpus'])} NVIDIA GPUs")
        except (subprocess.SubprocessError, FileNotFoundError):
            logger.warning("No NVIDIA GPUs detected or nvidia-smi not available")
        
        # Get basic CPU info
        try:
            import multiprocessing
            hw_info["cpu_info"] = {
                "cores": multiprocessing.cpu_count(),
            }
            logger.info(f"Detected {hw_info['cpu_info']['cores']} CPU cores")
        except Exception as e:
            logger.warning(f"Failed to get CPU info: {e}")
        
        return hw_info
    
    def choose_backend_strategy(self, hw_info: Dict, preference: str = "vllm") -> Dict:
        """Selects the LLM backend (vllm/llama.cpp) and generates startup args based on hardware and preference."""
        strategy = {"backend": "unknown", "args": [], "error_message": None}
        
        # Check if we have GPUs available
        has_gpus = len(hw_info.get("gpus", [])) > 0
        
        # Choose backend based on preference and available hardware
        if preference == "llama_cpp":
            if LLAMA_CPP_MODEL_PATH:
                chosen_backend = "llama_cpp"
            else:
                # Fallback to vLLM if GPUs exist? Or fail? Fail for now if preference cannot be met.
                logger.error("Preference is llama_cpp, but LLAMA_CPP_MODEL_PATH not set.")
                chosen_backend = "error"
                strategy["error_message"] = "LLAMA_CPP_MODEL_PATH not set but llama_cpp backend requested"
        elif preference == "vllm":
            if has_gpus:
                chosen_backend = "vllm"
            else:
                logger.warning("Preference is vllm, but no GPUs detected. Trying llama.cpp as fallback.")
                if LLAMA_CPP_MODEL_PATH:
                    chosen_backend = "llama_cpp"
                else:
                    logger.error("vLLM preferred but no GPU; llama_cpp fallback path not set.")
                    chosen_backend = "error"
                    strategy["error_message"] = "vllm preferred but no GPU; llama_cpp fallback path not set."
        elif preference == "auto":
            if has_gpus:
                chosen_backend = "vllm"
            elif LLAMA_CPP_MODEL_PATH:
                chosen_backend = "llama_cpp"
            else:
                logger.error("Auto-detect failed: No GPUs for vLLM and no valid LLAMA_CPP_MODEL_PATH for llama.cpp.")
                chosen_backend = "error"
                strategy["error_message"] = "Auto-detect failed: No suitable backend found"
        else:
            logger.error(f"Unknown backend preference: {preference}")
            chosen_backend = "error"
            strategy["error_message"] = f"Unknown backend preference: {preference}"
        
        strategy["backend"] = chosen_backend
        
        # Generate command-line arguments for the chosen backend
        common_args = ["--host", VLLM_HOST, "--port", str(VLLM_INTERNAL_PORT)]
        if chosen_backend == "vllm":
            backend_args = [
                "--model", VLLM_MODEL,
                "--gpu-memory-utilization", str(VLLM_GPU_UTILIZATION),
                "--tensor-parallel-size", str(len(hw_info.get("gpus", []))),
            ]
            strategy["args"] = common_args + backend_args
        elif chosen_backend == "llama_cpp":
            backend_args = [
                "--model", LLAMA_CPP_MODEL_PATH,
                "--n_ctx", str(int(os.environ.get("LLM_CONTEXT_TOKEN_LIMIT", "3000"))),
            ]
            strategy["args"] = common_args + backend_args
        
        return strategy
    
    async def wait_for_backend_ready(self, url: str) -> bool:
        """Wait for the backend server to be ready."""
        start_time = time.time()
        async with httpx.AsyncClient() as client:
            while True:
                try:
                    response = await client.get(url)
                    if response.status_code == 200:
                        logger.info(f"Backend server at {url} is ready!")
                        return True
                except httpx.RequestError:
                    await asyncio.sleep(1)
                
                if time.time() - start_time > VLLM_STARTUP_TIMEOUT:
                    logger.error(f"Backend server at {url} did not become ready within {VLLM_STARTUP_TIMEOUT} seconds.")
                    return False
    
    async def log_stream(self, stream, log_level):
        """Log lines from a stream at the specified log level."""
        while True:
            line = await asyncio.to_thread(stream.readline)
            if not line:
                break
            logger.log(log_level, line.rstrip())
    
    async def start_backend_server(self):
        """Start the backend server (vLLM or llama.cpp) as a subprocess."""
        # Detect hardware
        hw_info = self.detect_hardware()
        
        # Choose backend strategy
        strategy = self.choose_backend_strategy(hw_info, BACKEND_PREFERENCE)
        self.backend_type = strategy["backend"]
        backend_args = strategy["args"]
        
        if strategy["backend"] == "error":
            logger.error(f"Failed to select backend: {strategy['error_message']}")
            return
        
        # Start the appropriate backend server
        if self.backend_type == "vllm":
            # Check if vllm module is importable
            try:
                import vllm
                logger.info("vLLM library found.")
            except ImportError:
                strategy["backend"]="error"
                strategy["error_message"]="vLLM backend chosen but library not installed."
                return
            command = ["python3", "-m", "vllm.entrypoints.openai.api_server"] + backend_args
        elif self.backend_type == "llama_cpp":
            # Check if llama_cpp module is importable
            try:
                import llama_cpp
                logger.info("llama-cpp-python library found.")
            except ImportError:
                strategy["backend"]="error"
                strategy["error_message"]="llama-cpp-python backend chosen but library not installed."
                return
            command = ["python3", "-m", "llama_cpp.server"] + backend_args
        else:
            logger.error(f"Unknown backend type: {self.backend_type}")
            return
        
        logger.info(f"Starting backend server with command: {' '.join(command)}")
        
        try:
            # Start the backend server as a subprocess
            self.backend_process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
            
            # Set up background tasks to log stdout/stderr
            asyncio.create_task(self.log_stream(self.backend_process.stdout, logging.INFO))
            asyncio.create_task(self.log_stream(self.backend_process.stderr, logging.ERROR))
            
            # Wait for the backend server to be ready
            backend_health_url = f"http://{VLLM_HOST}:{VLLM_INTERNAL_PORT}/health"
            logger.info(f"Waiting up to {VLLM_STARTUP_TIMEOUT}s for backend server at {backend_health_url}...")
            
            # Check if the backend server is ready
            if await self.wait_for_backend_ready(backend_health_url):
                self.backend_ready.set()
                logger.info(f"Backend server ({self.backend_type}) is ready!")
                
                # Initialize the client
                self.client = httpx.AsyncClient(
                    base_url=f"http://{VLLM_HOST}:{VLLM_INTERNAL_PORT}/v1", 
                    timeout=120.0
                )
        except Exception as e:
            logger.error(f"Failed to start backend server: {e}")
    
    async def shutdown(self):
        """Terminate the backend server."""
        if self.backend_process:
            logger.info("Terminating backend server...")
            self.backend_process.terminate()
            try:
                self.backend_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                logger.warning("Backend server did not terminate gracefully, killing...")
                self.backend_process.kill()
            logger.info("Backend server terminated.")
            
            # Close the client
            if self.client:
                await self.client.aclose()
                self.client = None

# Singleton instance
backend_manager = BackendManager()