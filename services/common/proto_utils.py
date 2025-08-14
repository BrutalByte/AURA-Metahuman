#!/usr/bin/env python3
"""
Common utilities for proto path resolution across AURA services.
Provides consistent proto import handling for Docker and development environments.
"""

import os
import sys
from typing import List, Optional


def setup_proto_path() -> Optional[str]:
    """
    Setup proto path for imports with fallback strategy.
    
    Returns:
        str: The proto path that was successfully added, or None if none found
    """
    # Priority order: Docker container, local mount, development
    proto_paths = [
        '/app/protos',  # Docker container path
        os.path.join(os.path.dirname(__file__), '..', '..', 'protos'),  # Relative to services/
        os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'protos'))  # Absolute development path
    ]
    
    for proto_path in proto_paths:
        if os.path.exists(proto_path) and os.path.isdir(proto_path):
            if proto_path not in sys.path:
                sys.path.insert(0, proto_path)  # Insert at beginning for priority
            return proto_path
    
    raise ImportError(
        f"Could not find proto directory. Searched paths: {proto_paths}. "
        "Ensure protos are properly mounted or generated."
    )


def validate_proto_imports(required_modules: List[str]) -> bool:
    """
    Validate that required proto modules can be imported.
    
    Args:
        required_modules: List of proto module names (e.g., ['knowledge_pb2', 'knowledge_pb2_grpc'])
    
    Returns:
        bool: True if all modules can be imported
    """
    for module_name in required_modules:
        try:
            __import__(module_name)
        except ImportError as e:
            raise ImportError(f"Failed to import required proto module '{module_name}': {e}")
    
    return True