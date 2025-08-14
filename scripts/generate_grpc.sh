#!/bin/bash

# AURA gRPC Code Generation Script
# Generates Python gRPC code from .proto files

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if grpcio-tools is installed
check_grpc_tools() {
    if ! python -c "import grpc_tools.protoc" 2>/dev/null; then
        log_error "grpcio-tools not found. Please install it first:"
        echo "  pip install grpcio-tools"
        exit 1
    fi
}

# Generate gRPC code for a service
generate_service_grpc() {
    local service_name=$1
    local proto_file=$2
    
    log_info "Generating gRPC code for $service_name..."
    
    # Create output directory
    local output_dir="services/${service_name}/grpc_generated"
    mkdir -p "$output_dir"
    
    # Create __init__.py file
    touch "$output_dir/__init__.py"
    
    # Generate Python gRPC code
    python -m grpc_tools.protoc \
        --proto_path=protos \
        --python_out="$output_dir" \
        --grpc_python_out="$output_dir" \
        "$proto_file"
    
    if [ $? -eq 0 ]; then
        log_success "Generated gRPC code for $service_name"
    else
        log_error "Failed to generate gRPC code for $service_name"
        return 1
    fi
}

# Generate gRPC code for desktop app
generate_desktop_grpc() {
    log_info "Generating gRPC code for desktop app..."
    
    # Create output directory
    local output_dir="aura_desktop/services/grpc_generated"
    mkdir -p "$output_dir"
    
    # Create __init__.py file
    touch "$output_dir/__init__.py"
    
    # Generate for all proto files
    for proto_file in protos/*.proto; do
        if [ -f "$proto_file" ]; then
            python -m grpc_tools.protoc \
                --proto_path=protos \
                --python_out="$output_dir" \
                --grpc_python_out="$output_dir" \
                "$proto_file"
        fi
    done
    
    if [ $? -eq 0 ]; then
        log_success "Generated gRPC code for desktop app"
    else
        log_error "Failed to generate gRPC code for desktop app"
        return 1
    fi
}

# Main function
main() {
    echo "=================================================="
    echo "         AURA gRPC Code Generation"
    echo "=================================================="
    echo
    
    # Check prerequisites
    check_grpc_tools
    
    # Check if protos directory exists
    if [ ! -d "protos" ]; then
        log_error "protos directory not found. Please run this script from the AURA root directory."
        exit 1
    fi
    
    # Check if any .proto files exist
    if ! ls protos/*.proto 1> /dev/null 2>&1; then
        log_warning "No .proto files found in protos directory."
        log_info "Creating example proto files..."
        
        # Create example speech.proto
        mkdir -p protos
        cat > protos/speech.proto << 'EOF'
syntax = "proto3";

package speech;

// Speech recognition service
service SpeechService {
    rpc RecognizeSpeech(AudioData) returns (RecognitionResult);
    rpc SynthesizeSpeech(TextRequest) returns (AudioData);
    rpc ListVoices(Empty) returns (VoiceList);
}

// Audio data message
message AudioData {
    bytes audio_data = 1;
    string format = 2;
    int32 sample_rate = 3;
}

// Recognition result
message RecognitionResult {
    string text = 1;
    float confidence = 2;
    string language = 3;
}

// Text to speech request
message TextRequest {
    string text = 1;
    string voice_id = 2;
    float speed = 3;
    float pitch = 4;
}

// Voice information
message Voice {
    string id = 1;
    string name = 2;
    string language = 3;
    string gender = 4;
}

// List of voices
message VoiceList {
    repeated Voice voices = 1;
}

// Empty message
message Empty {}
EOF
        
        log_success "Created example speech.proto"
    fi
    
    # Generate gRPC code for each service
    local services_generated=0
    local services_failed=0
    
    # Map of proto files to services
    declare -A proto_service_map=(
        ["speech.proto"]="speech_service"
        ["llm.proto"]="llm_service"
        ["memory.proto"]="memory_service"
        ["knowledge.proto"]="knowledge_service"
        ["search.proto"]="search_service"
        ["avatar.proto"]="avatar_service"
    )
    
    # Generate for each proto file
    for proto_file in protos/*.proto; do
        if [ -f "$proto_file" ]; then
            local proto_name=$(basename "$proto_file")
            local service_name=${proto_service_map[$proto_name]}
            
            if [ -n "$service_name" ] && [ -d "services/$service_name" ]; then
                if generate_service_grpc "$service_name" "$proto_file"; then
                    ((services_generated++))
                else
                    ((services_failed++))
                fi
            else
                log_warning "No service directory found for $proto_name, skipping..."
            fi
        fi
    done
    
    # Generate for desktop app
    if generate_desktop_grpc; then
        ((services_generated++))
    else
        ((services_failed++))
    fi
    
    echo
    echo "=================================================="
    log_info "gRPC Generation Summary:"
    echo "  Services generated: $services_generated"
    echo "  Services failed: $services_failed"
    
    if [ $services_failed -eq 0 ]; then
        log_success "All gRPC code generated successfully!"
    else
        log_warning "Some services failed to generate. Check the errors above."
    fi
    
    echo
    log_info "Generated files can be found in:"
    echo "  - services/*/grpc_generated/"
    echo "  - aura_desktop/services/grpc_generated/"
    echo
    log_info "Next steps:"
    echo "  1. Import generated modules in your Python code"
    echo "  2. Implement the gRPC service interfaces"
    echo "  3. Test the gRPC communication"
}

# Run main function
main "$@"