FROM nvidia/cuda:12.1.1-devel-ubuntu22.04

WORKDIR /app

# Install Python and pip
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-dev \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s /usr/bin/python3 /usr/bin/python

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8091

ENV SEARCH_SERVICE_PORT=8091
ENV PYTHONUNBUFFERED=1
# BRAVE_API_KEY MUST BE SET via docker-compose using .env file
# 1 hour cache default
ENV SEARCH_CACHE_TTL_SECONDS=3600
# Max cache entries
ENV SEARCH_CACHE_MAX_SIZE=500
ENV LOG_LEVEL=${LOG_LEVEL:-INFO}

CMD ["python", "main.py"]