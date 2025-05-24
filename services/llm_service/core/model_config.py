# Model configuration module for AURA LLM Service
import os
import logging
from typing import Dict, List, Optional, Any

# Configure logging
logger = logging.getLogger("llm_service.model_config")

# Default model configurations
DEFAULT_MODELS = {
    "mistralai/Mistral-7B-Instruct-v0.1": {
        "context_length": 8192,
        "supports_tools": False,
        "supports_vision": False,
        "default_temperature": 0.7,
        "default_top_p": 0.9,
        "default_max_tokens": 1024,
    },
    "meta-llama/Llama-2-7b-chat-hf": {
        "context_length": 4096,
        "supports_tools": False,
        "supports_vision": False,
        "default_temperature": 0.7,
        "default_top_p": 0.9,
        "default_max_tokens": 1024,
    },
    "mistralai/Mixtral-8x7B-Instruct-v0.1": {
        "context_length": 32768,
        "supports_tools": False,
        "supports_vision": False,
        "default_temperature": 0.7,
        "default_top_p": 0.9,
        "default_max_tokens": 1024,
    }
}

class ModelConfig:
    """Model configuration manager for LLM service."""
    
    def __init__(self):
        self.models = {}
        self.load_model_configs()
    
    def load_model_configs(self):
        """Load model configurations from environment variables or defaults."""
        # Get available models from environment
        available_models_str = os.environ.get("AURA_AVAILABLE_LLM_MODELS", "")
        available_models = [model.strip() for model in available_models_str.split(",") if model.strip()]
        
        # If no models specified, use the default vLLM model
        if not available_models:
            default_model = os.environ.get("VLLM_MODEL", "mistralai/Mistral-7B-Instruct-v0.1")
            available_models = [default_model]
        
        # Load configurations for available models
        for model_name in available_models:
            # Use default config if available, otherwise create a basic config
            if model_name in DEFAULT_MODELS:
                self.models[model_name] = DEFAULT_MODELS[model_name].copy()
            else:
                self.models[model_name] = {
                    "context_length": int(os.environ.get("LLM_CONTEXT_TOKEN_LIMIT", "3000")),
                    "supports_tools": False,
                    "supports_vision": False,
                    "default_temperature": 0.7,
                    "default_top_p": 0.9,
                    "default_max_tokens": 1024,
                }
        
        logger.info(f"Loaded configurations for {len(self.models)} models: {list(self.models.keys())}")
    
    def get_model_config(self, model_name: str) -> Dict[str, Any]:
        """Get configuration for a specific model."""
        if model_name not in self.models:
            logger.warning(f"Model {model_name} not found in configurations, using default settings")
            return {
                "context_length": int(os.environ.get("LLM_CONTEXT_TOKEN_LIMIT", "3000")),
                "supports_tools": False,
                "supports_vision": False,
                "default_temperature": 0.7,
                "default_top_p": 0.9,
                "default_max_tokens": 1024,
            }
        return self.models[model_name]
    
    def get_available_models(self) -> List[str]:
        """Get list of available models."""
        return list(self.models.keys())
    
    def get_model_info(self, model_name: str) -> Dict[str, Any]:
        """Get detailed information about a model for API responses."""
        config = self.get_model_config(model_name)
        return {
            "id": model_name,
            "object": "model",
            "created": 0,  # Placeholder timestamp
            "owned_by": "aura",
            "permission": [],
            "root": model_name,
            "parent": None,
            "context_length": config["context_length"],
            "supports_tools": config["supports_tools"],
            "supports_vision": config["supports_vision"],
        }

# Singleton instance
model_config = ModelConfig()