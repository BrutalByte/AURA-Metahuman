#!/bin/bash
# Script 1: create_dirs.sh
# Creates the directory structure for the AURA project.
# Run this script FIRST in an empty directory.

# Exit immediately if a command exits with a non-zero status.
set -e

echo "============================================"
echo " AURA Project - Step 1: Creating Directories "
echo "============================================"

echo ">>> Creating base 'aura' directory and subdirectories..."

mkdir -p aura/aura_desktop/app/ui/widgets/view_models/themes
mkdir -p aura/aura_desktop/core
mkdir -p aura/aura_desktop/services/grpc_generated/speech
mkdir -p aura/aura_desktop/services/grpc_generated/avatar

mkdir -p aura/services/speech_service/service/grpc_generated/speech
mkdir -p aura/services/speech_service/integrations
mkdir -p aura/services/speech_service/speakers
mkdir -p aura/services/llm_service/core
mkdir -p aura/services/memory_service/core
mkdir -p aura/services/knowledge_service
mkdir -p aura/services/agent_service/core
mkdir -p aura/services/search_service/core
mkdir -p aura/services/avatar_service/service/generated
mkdir -p aura/services/aura_web_server
mkdir -p aura/services/testing_sandbox

mkdir -p aura/core_modules/self_improvement
mkdir -p aura/core_modules/plugin_system
mkdir -p aura/core_modules/service_dev_system
mkdir -p aura/core_modules/tool_use

mkdir -p aura/protos
mkdir -p aura/plugins/example_plugin
mkdir -p aura/config
mkdir -p aura/scripts

mkdir -p aura/tests/test_desktop
mkdir -p aura/tests/test_services
mkdir -p aura/tests/test_core_modules

mkdir -p aura/data/vector_db
mkdir -p aura/data/knowledge_graph
mkdir -p aura/data/.pip_cache_sandbox

mkdir -p aura/models/llm
mkdir -p aura/models/speech
mkdir -p aura/models/tts

echo "--- Directory structure creation complete."
echo ">>> Next step: Run populate_files.sh from this same directory."