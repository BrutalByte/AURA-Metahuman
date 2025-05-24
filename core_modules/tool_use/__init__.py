"""
Tool Use System for AURA.

This module provides the core functionality for defining, registering, and executing tools.
"""

import inspect
import json
import logging
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Type, Union, get_type_hints
from pydantic import BaseModel, Field, create_model

logger = logging.getLogger(__name__)

class ToolCategory(str, Enum):
    """Categories for organizing tools."""
    SYSTEM = "system"
    WEB = "web"
    KNOWLEDGE = "knowledge"
    FILE = "file"
    COMMUNICATION = "communication"
    UTILITY = "utility"
    PLUGIN = "plugin"
    DEVELOPMENT = "development"
    CUSTOM = "custom"

class ToolMetadata(BaseModel):
    """Metadata for a tool."""
    name: str
    description: str
    category: ToolCategory = ToolCategory.UTILITY
    requires_confirmation: bool = False
    is_dangerous: bool = False
    is_experimental: bool = False
    version: str = "1.0.0"
    author: str = "AURA"

class Tool:
    """Base class for all tools."""
    
    metadata: ToolMetadata
    
    def __init__(self, func: Callable):
        """
        Initialize the tool with a function.
        
        Args:
            func: The function to execute when the tool is called.
        """
        self.func = func
        self._validate_metadata()
        self._build_schema()
    
    def _validate_metadata(self):
        """Validate that the tool has metadata."""
        if not hasattr(self, 'metadata'):
            raise ValueError("Tool must have metadata")
    
    def _build_schema(self):
        """Build the JSON schema for the tool's parameters and return type."""
        # Get type hints for the function
        hints = get_type_hints(self.func)
        
        # Get the return type
        return_type = hints.pop('return', Any)
        
        # Get the parameter types
        param_types = {}
        for name, type_hint in hints.items():
            param_types[name] = type_hint
        
        # Get the function signature
        sig = inspect.signature(self.func)
        
        # Build parameter schema
        param_fields = {}
        for name, param in sig.parameters.items():
            if name == 'self':
                continue
                
            # Get the type hint
            type_hint = param_types.get(name, Any)
            
            # Get the default value
            default = ... if param.default is inspect.Parameter.empty else param.default
            
            # Add to fields
            param_fields[name] = (type_hint, default)
        
        # Create a Pydantic model for the parameters
        self.param_model = create_model(f"{self.metadata.name}Params", **param_fields)
        
        # Store the return type
        self.return_type = return_type
    
    def get_schema(self) -> Dict[str, Any]:
        """
        Get the JSON schema for the tool.
        
        Returns:
            Dict[str, Any]: The tool schema.