# AURA Plugin Development Guide

This guide covers how to create, test, and deploy plugins for the AURA system.

## Table of Contents
- [Overview](#overview)
- [Plugin Architecture](#plugin-architecture)
- [Getting Started](#getting-started)
- [Plugin Structure](#plugin-structure)
- [API Reference](#api-reference)
- [Examples](#examples)
- [Testing](#testing)
- [Deployment](#deployment)
- [Best Practices](#best-practices)

## Overview

AURA's plugin system allows you to extend the assistant's capabilities by adding new commands, integrations, and features. Plugins are Python modules that implement the `AuraPlugin` interface and can:

- Add new chat commands
- Integrate with external APIs
- Process different data types
- Extend the knowledge graph
- Add custom UI components

## Plugin Architecture

```mermaid
graph TB
    subgraph "AURA Core"
        PM[Plugin Manager]
        LLM[LLM Service]
        TOOLS[Tool Executor]
    end
    
    subgraph "Plugin System"
        P1[Weather Plugin]
        P2[Calendar Plugin]
        P3[Custom Plugin]
    end
    
    subgraph "External Services"
        API1[Weather API]
        API2[Calendar API]
        API3[Custom API]
    end
    
    PM --> P1
    PM --> P2
    PM --> P3
    
    P1 --> API1
    P2 --> API2
    P3 --> API3
    
    LLM --> TOOLS
    TOOLS --> PM
```

## Getting Started

### Prerequisites
- AURA development environment set up
- Python 3.10+
- Basic understanding of Python classes and async programming

### Create Your First Plugin

1. **Create plugin directory:**
```bash
mkdir plugins/my_first_plugin
cd plugins/my_first_plugin
```

2. **Create plugin files:**
```bash
touch __init__.py
touch plugin.py
touch requirements.txt
touch README.md
```

3. **Implement the plugin:**
```python
# plugins/my_first_plugin/__init__.py
from .plugin import MyFirstPlugin

__all__ = ['MyFirstPlugin']
```

## Plugin Structure

### Directory Layout
```
plugins/
└── my_plugin/
    ├── __init__.py          # Plugin entry point
    ├── plugin.py            # Main plugin implementation
    ├── requirements.txt     # Plugin dependencies
    ├── README.md           # Plugin documentation
    ├── config.yaml         # Plugin configuration (optional)
    ├── tests/              # Plugin tests (optional)
    │   ├── __init__.py
    │   └── test_plugin.py
    └── assets/             # Static assets (optional)
        └── icon.png
```

### Base Plugin Class

```python
# plugins/my_plugin/plugin.py
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from pydantic import BaseModel

class AuraPlugin(ABC):
    """Base class for all AURA plugins"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.name = self.__class__.__name__
        self.version = "1.0.0"
        self.description = "A sample AURA plugin"
        self.author = "Plugin Developer"
    
    @abstractmethod
    async def initialize(self) -> bool:
        """Initialize the plugin. Return True if successful."""
        pass
    
    @abstractmethod
    def get_commands(self) -> List[str]:
        """Return list of commands this plugin handles"""
        pass
    
    @abstractmethod
    async def execute_command(self, command: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a plugin command"""
        pass
    
    def get_command_schema(self, command: str) -> Optional[BaseModel]:
        """Return Pydantic schema for command arguments"""
        return None
    
    async def cleanup(self):
        """Cleanup resources when plugin is unloaded"""
        pass
```

## API Reference

### Plugin Interface Methods

#### `initialize() -> bool`
Called when the plugin is loaded. Use this to:
- Set up connections to external services
- Load configuration
- Initialize internal state
- Return `True` if initialization succeeds

#### `get_commands() -> List[str]`
Return a list of command names this plugin handles.

#### `execute_command(command: str, args: Dict[str, Any]) -> Dict[str, Any]`
Execute a specific command with given arguments.

#### `get_command_schema(command: str) -> Optional[BaseModel]`
Return a Pydantic model defining the expected arguments for a command.

#### `cleanup()`
Called when the plugin is unloaded. Clean up resources here.

### Available Services

Plugins can access AURA services through the plugin context:

```python
class MyPlugin(AuraPlugin):
    async def execute_command(self, command: str, args: Dict[str, Any]) -> Dict[str, Any]:
        # Access LLM service
        llm_response = await self.context.llm_service.chat(
            messages=[{"role": "user", "content": "Hello"}]
        )
        
        # Access memory service
        memories = await self.context.memory_service.search("user preferences")
        
        # Access knowledge graph
        kg_results = await self.context.knowledge_service.query(
            "MATCH (n:Person) RETURN n.name"
        )
        
        # Access search service
        search_results = await self.context.search_service.web_search("AI news")
        
        return {"status": "success", "data": llm_response}
```

## Examples

### Example 1: Weather Plugin

```python
# plugins/weather_plugin/plugin.py
import aiohttp
from typing import Dict, Any, List
from pydantic import BaseModel
from .base import AuraPlugin

class WeatherArgs(BaseModel):
    location: str
    units: str = "metric"

class WeatherPlugin(AuraPlugin):
    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.name = "WeatherPlugin"
        self.description = "Get weather information for any location"
        self.api_key = config.get("api_key") if config else None
    
    async def initialize(self) -> bool:
        if not self.api_key:
            print("Warning: Weather API key not configured")
            return False
        return True
    
    def get_commands(self) -> List[str]:
        return ["get_weather", "weather_forecast"]
    
    def get_command_schema(self, command: str) -> BaseModel:
        if command in ["get_weather", "weather_forecast"]:
            return WeatherArgs
        return None
    
    async def execute_command(self, command: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if command == "get_weather":
            return await self._get_current_weather(args["location"], args.get("units", "metric"))
        elif command == "weather_forecast":
            return await self._get_forecast(args["location"], args.get("units", "metric"))
        
        return {"error": f"Unknown command: {command}"}
    
    async def _get_current_weather(self, location: str, units: str) -> Dict[str, Any]:
        url = f"http://api.openweathermap.org/data/2.5/weather"
        params = {
            "q": location,
            "appid": self.api_key,
            "units": units
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        "location": data["name"],
                        "temperature": data["main"]["temp"],
                        "description": data["weather"][0]["description"],
                        "humidity": data["main"]["humidity"],
                        "units": units
                    }
                else:
                    return {"error": f"Weather API error: {response.status}"}
```

### Example 2: Task Management Plugin

```python
# plugins/task_plugin/plugin.py
import json
from pathlib import Path
from typing import Dict, Any, List
from pydantic import BaseModel
from datetime import datetime
from .base import AuraPlugin

class TaskArgs(BaseModel):
    title: str
    description: str = ""
    priority: str = "medium"
    due_date: str = None

class TaskListArgs(BaseModel):
    status: str = "all"
    priority: str = "all"

class TaskPlugin(AuraPlugin):
    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.name = "TaskPlugin"
        self.description = "Manage tasks and to-do lists"
        self.tasks_file = Path("data/tasks.json")
        self.tasks = []
    
    async def initialize(self) -> bool:
        # Create data directory if it doesn't exist
        self.tasks_file.parent.mkdir(exist_ok=True)
        
        # Load existing tasks
        if self.tasks_file.exists():
            with open(self.tasks_file, 'r') as f:
                self.tasks = json.load(f)
        
        return True
    
    def get_commands(self) -> List[str]:
        return ["add_task", "list_tasks", "complete_task", "delete_task"]
    
    def get_command_schema(self, command: str) -> BaseModel:
        if command == "add_task":
            return TaskArgs
        elif command == "list_tasks":
            return TaskListArgs
        return None
    
    async def execute_command(self, command: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if command == "add_task":
            return await self._add_task(args)
        elif command == "list_tasks":
            return await self._list_tasks(args)
        elif command == "complete_task":
            return await self._complete_task(args.get("task_id"))
        elif command == "delete_task":
            return await self._delete_task(args.get("task_id"))
        
        return {"error": f"Unknown command: {command}"}
    
    async def _add_task(self, args: Dict[str, Any]) -> Dict[str, Any]:
        task = {
            "id": len(self.tasks) + 1,
            "title": args["title"],
            "description": args.get("description", ""),
            "priority": args.get("priority", "medium"),
            "due_date": args.get("due_date"),
            "status": "pending",
            "created_at": datetime.now().isoformat()
        }
        
        self.tasks.append(task)
        await self._save_tasks()
        
        return {"status": "success", "task": task}
    
    async def _list_tasks(self, args: Dict[str, Any]) -> Dict[str, Any]:
        filtered_tasks = self.tasks
        
        # Filter by status
        status_filter = args.get("status", "all")
        if status_filter != "all":
            filtered_tasks = [t for t in filtered_tasks if t["status"] == status_filter]
        
        # Filter by priority
        priority_filter = args.get("priority", "all")
        if priority_filter != "all":
            filtered_tasks = [t for t in filtered_tasks if t["priority"] == priority_filter]
        
        return {"status": "success", "tasks": filtered_tasks}
    
    async def _save_tasks(self):
        with open(self.tasks_file, 'w') as f:
            json.dump(self.tasks, f, indent=2)
```

### Example 3: Knowledge Graph Plugin

```python
# plugins/knowledge_plugin/plugin.py
from typing import Dict, Any, List
from pydantic import BaseModel
from .base import AuraPlugin

class EntityArgs(BaseModel):
    name: str
    type: str
    properties: Dict[str, Any] = {}

class RelationshipArgs(BaseModel):
    from_entity: str
    to_entity: str
    relationship_type: str
    properties: Dict[str, Any] = {}

class KnowledgePlugin(AuraPlugin):
    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.name = "KnowledgePlugin"
        self.description = "Manage knowledge graph entities and relationships"
    
    async def initialize(self) -> bool:
        return True
    
    def get_commands(self) -> List[str]:
        return ["add_entity", "add_relationship", "query_knowledge", "find_connections"]
    
    def get_command_schema(self, command: str) -> BaseModel:
        if command == "add_entity":
            return EntityArgs
        elif command == "add_relationship":
            return RelationshipArgs
        return None
    
    async def execute_command(self, command: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if command == "add_entity":
            return await self._add_entity(args)
        elif command == "add_relationship":
            return await self._add_relationship(args)
        elif command == "query_knowledge":
            return await self._query_knowledge(args.get("query"))
        elif command == "find_connections":
            return await self._find_connections(args.get("entity"))
        
        return {"error": f"Unknown command: {command}"}
    
    async def _add_entity(self, args: Dict[str, Any]) -> Dict[str, Any]:
        # Use the knowledge service to create a new entity
        result = await self.context.knowledge_service.create_node(
            label=args["type"],
            properties={
                "name": args["name"],
                **args.get("properties", {})
            }
        )
        
        return {"status": "success", "entity": result}
    
    async def _add_relationship(self, args: Dict[str, Any]) -> Dict[str, Any]:
        # Find the entities first
        from_query = f"MATCH (n) WHERE n.name = '{args['from_entity']}' RETURN n"
        to_query = f"MATCH (n) WHERE n.name = '{args['to_entity']}' RETURN n"
        
        from_result = await self.context.knowledge_service.query(from_query)
        to_result = await self.context.knowledge_service.query(to_query)
        
        if not from_result or not to_result:
            return {"error": "One or both entities not found"}
        
        # Create relationship
        result = await self.context.knowledge_service.create_relationship(
            from_node=from_result[0]["n"]["id"],
            to_node=to_result[0]["n"]["id"],
            relationship_type=args["relationship_type"],
            properties=args.get("properties", {})
        )
        
        return {"status": "success", "relationship": result}
```

## Testing

### Unit Testing

Create tests for your plugin:

```python
# plugins/my_plugin/tests/test_plugin.py
import pytest
from unittest.mock import AsyncMock, MagicMock
from ..plugin import MyPlugin

@pytest.fixture
def plugin():
    config = {"api_key": "test_key"}
    return MyPlugin(config)

@pytest.mark.asyncio
async def test_plugin_initialization(plugin):
    result = await plugin.initialize()
    assert result is True

@pytest.mark.asyncio
async def test_get_commands(plugin):
    commands = plugin.get_commands()
    assert isinstance(commands, list)
    assert len(commands) > 0

@pytest.mark.asyncio
async def test_execute_command(plugin):
    # Mock the context
    plugin.context = MagicMock()
    plugin.context.llm_service = AsyncMock()
    
    result = await plugin.execute_command("test_command", {"arg1": "value1"})
    assert "status" in result
```

### Integration Testing

Test your plugin with the full AURA system:

```python
# tests/test_plugin_integration.py
import pytest
from core_modules.plugin_manager import PluginManager

@pytest.mark.asyncio
async def test_plugin_loading():
    plugin_manager = PluginManager()
    await plugin_manager.load_plugin("my_plugin")
    
    assert "my_plugin" in plugin_manager.loaded_plugins
    
    # Test command execution
    result = await plugin_manager.execute_command(
        "my_plugin", "test_command", {"arg1": "value1"}
    )
    
    assert result["status"] == "success"
```

## Deployment

### Local Development

1. **Place plugin in plugins directory:**
```bash
cp -r my_plugin plugins/
```

2. **Install plugin dependencies:**
```bash
source .venv_aura/bin/activate
pip install -r plugins/my_plugin/requirements.txt
```

3. **Restart AURA:**
```bash
python desktop_app.py
```

### Plugin Configuration

Create a configuration file for your plugin:

```yaml
# plugins/my_plugin/config.yaml
name: "My Plugin"
version: "1.0.0"
description: "A sample plugin for AURA"
author: "Your Name"
license: "MIT"

# Plugin-specific configuration
settings:
  api_key: "${MY_PLUGIN_API_KEY}"
  timeout: 30
  retries: 3

# Dependencies
dependencies:
  - requests>=2.28.0
  - aiohttp>=3.8.0

# Permissions (future feature)
permissions:
  - network_access
  - file_system_read
  - knowledge_graph_write
```

## Best Practices

### Code Quality
- Use type hints and Pydantic models for validation
- Implement proper error handling
- Add comprehensive logging
- Follow Python PEP 8 style guidelines

### Performance
- Use async/await for I/O operations
- Implement caching for expensive operations
- Limit resource usage (memory, CPU, network)
- Clean up resources in the `cleanup()` method

### Security
- Validate all input parameters
- Use environment variables for sensitive data
- Implement rate limiting for external API calls
- Follow principle of least privilege

### User Experience
- Provide clear command descriptions
- Return structured, helpful responses
- Handle errors gracefully with user-friendly messages
- Include usage examples in documentation

### Example Plugin Template

```python
# plugins/template_plugin/plugin.py
import asyncio
import logging
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from .base import AuraPlugin

# Configure logging
logger = logging.getLogger(__name__)

class TemplateArgs(BaseModel):
    """Arguments for template command"""
    required_param: str = Field(..., description="A required parameter")
    optional_param: str = Field("default", description="An optional parameter")

class TemplatePlugin(AuraPlugin):
    """Template plugin for AURA - copy and modify this for your own plugins"""
    
    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.name = "TemplatePlugin"
        self.version = "1.0.0"
        self.description = "A template plugin for AURA development"
        self.author = "AURA Team"
        
        # Plugin-specific configuration
        self.api_key = config.get("api_key") if config else None
        self.timeout = config.get("timeout", 30) if config else 30
    
    async def initialize(self) -> bool:
        """Initialize the plugin"""
        try:
            # Perform initialization tasks here
            logger.info(f"Initializing {self.name} v{self.version}")
            
            # Example: Test external API connection
            if self.api_key:
                # Test API connection
                pass
            
            logger.info(f"{self.name} initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize {self.name}: {e}")
            return False
    
    def get_commands(self) -> List[str]:
        """Return list of commands this plugin handles"""
        return ["template_command", "another_command"]
    
    def get_command_schema(self, command: str) -> Optional[BaseModel]:
        """Return Pydantic schema for command arguments"""
        if command == "template_command":
            return TemplateArgs
        return None
    
    async def execute_command(self, command: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a plugin command"""
        try:
            if command == "template_command":
                return await self._template_command(args)
            elif command == "another_command":
                return await self._another_command(args)
            else:
                return {"error": f"Unknown command: {command}"}
                
        except Exception as e:
            logger.error(f"Error executing command {command}: {e}")
            return {"error": f"Command execution failed: {str(e)}"}
    
    async def _template_command(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Implementation of template_command"""
        required_param = args["required_param"]
        optional_param = args.get("optional_param", "default")
        
        # Your command logic here
        result = f"Processed: {required_param} with {optional_param}"
        
        return {
            "status": "success",
            "result": result,
            "timestamp": "2025-01-16T10:30:00Z"
        }
    
    async def _another_command(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Implementation of another_command"""
        # Example: Access AURA services
        if hasattr(self, 'context'):
            # Search memory
            memories = await self.context.memory_service.search("template")
            
            # Query knowledge graph
            kg_results = await self.context.knowledge_service.query(
                "MATCH (n) RETURN count(n) as node_count"
            )
            
            return {
                "status": "success",
                "memories_found": len(memories),
                "kg_nodes": kg_results[0]["node_count"] if kg_results else 0
            }
        
        return {"status": "success", "message": "Command executed"}
    
    async def cleanup(self):
        """Cleanup resources when plugin is unloaded"""
        logger.info(f"Cleaning up {self.name}")
        # Close connections, save state, etc.
```

---
*Last updated: 2025-01-16*