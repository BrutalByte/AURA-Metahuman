FROM python:3.10-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    python3-dev \
    espeak-ng \
    ffmpeg \
    libsndfile1 \
    libsamplerate0 \
    rubberband-cli \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install numpy separately as it's a dependency for other packages
RUN pip install --no-cache-dir numpy

# Upgrade pip
RUN pip install --upgrade pip

# Copy requirements for other packages
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy service code
COPY . .

# Generate gRPC code
RUN python -m grpc_tools.protoc \
    --proto_path=protos \
    --python_out=. \
    --grpc_python_out=. \
    protos/speech.proto

EXPOSE 50051
EXPOSE 50052

CMD ["python", "main.py"]