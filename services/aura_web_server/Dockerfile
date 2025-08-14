# services/aura_web_server/Dockerfile
FROM python:3.10-slim

WORKDIR /app

# Install build dependencies if needed by potential future Python libs
# RUN apt-get update && apt-get install -y --no-install-recommends build-essential gcc && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# Install gRPC and other dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the web server code
COPY . .

# --- UI Build Files ---
# Create directory for UI files (volume mount point or copy target)
RUN mkdir -p /app/ui_build
# If building UI separately, copy the built files here:
# COPY ../aura_web_ui/dist /app/ui_build/
# Using a volume mount in docker-compose is common for development

# Expose the service port
EXPOSE 8090

ENV AURA_WEB_SERVER_PORT=8090
ENV UI_BUILD_DIR=/app/ui_build
ENV PYTHONUNBUFFERED=1
ENV LOG_LEVEL=${LOG_LEVEL:-INFO}
# --- Set addresses for proxied services (will be overridden by docker-compose/K8s) ---
ENV AURA_LLM_SERVICE_ADDRESS=llm_service:8080
ENV AURA_SPEECH_SERVICE_ADDRESS=speech_service:50051 
# gRPC Address
ENV AURA_SPEECH_SERVICE_HTTP_ADDRESS=speech_service:50052 
# HTTP Address
ENV AURA_MEMORY_SERVICE_ADDRESS=memory_service:8082
ENV AURA_KNOWLEDGE_SERVICE_ADDRESS=knowledge_service:8092
ENV AURA_SEARCH_SERVICE_ADDRESS=search_service:8091
ENV AURA_AVATAR_SERVICE_ADDRESS=avatar_service:8091

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8090"]
ENV AURA_LLM_SERVICE_ADDRESS=llm_service:8080