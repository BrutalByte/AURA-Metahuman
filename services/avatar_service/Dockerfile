# services/avatar_service/Dockerfile
FROM python:3.10-slim

WORKDIR /app

# --- Install espeak-ng (Common phonemizer backend) ---
# Ensure this matches the backend used by phonemizer library
RUN apt-get update && apt-get install -y --no-install-recommends \
    espeak-ng \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# Install phonemizer and its dependencies
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8089

ENV AVATAR_SERVICE_PORT=8089
ENV PYTHONUNBUFFERED=1
ENV LOG_LEVEL=${LOG_LEVEL:-INFO}

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8089"]