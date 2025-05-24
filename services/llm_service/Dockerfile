# Base image selection depends on vLLM version and target CUDA version
# Using CUDA 12.1 compatible image for vLLM 0.4.0
FROM nvidia/cuda:12.1.0-devel-ubuntu22.04

# Set environment variables to avoid interactive prompts during installation
ENV DEBIAN_FRONTEND=noninteractive

# Install system dependencies
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-dev \
    git \
    wget \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root user
RUN useradd -m -u 1000 appuser

# Set up working directory
WORKDIR /app

# Copy requirements file
COPY requirements.txt .

# Install Python dependencies
RUN pip3 install --no-cache-dir -r requirements.txt

# Switch to non-root user after installations
USER appuser

# Create cache directory for HuggingFace
RUN mkdir -p /home/appuser/.cache

# Copy the application code as the non-root user
COPY --chown=appuser:appuser . .

# Expose the wrapper service port
EXPOSE 8080

# Set environment variables for runtime configuration
ENV LLM_SERVICE_PORT=8080
ENV VLLM_INTERNAL_PORT=8000
ENV VLLM_HOST=127.0.0.1
ENV VLLM_MODEL=mistralai/Mistral-7B-Instruct-v0.1
ENV AURA_LLM_BACKEND_PREFERENCE=vllm
ENV AURA_AVAILABLE_LLM_MODELS=${VLLM_MODEL}
ENV VLLM_GPU_UTILIZATION=0.90
ENV LLM_CONTEXT_TOKEN_LIMIT=3000
ENV TIKTOKEN_ENCODING=cl100k_base
ENV HF_HOME=/home/appuser/.cache/huggingface
ENV TRANSFORMERS_CACHE=/home/appuser/.cache/huggingface/hub
ENV HF_HUB_CACHE=/home/appuser/.cache/huggingface/hub
ENV LOG_LEVEL=INFO

# Command to run the application
CMD ["python3", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "${LLM_SERVICE_PORT}"]