"""Docker API to MCP translation layer and adapter."""

import asyncio
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, asdict
from datetime import datetime
from enum import Enum
import structlog

from .mcp_session import MCPSessionManager, MCPSessionConfig
# MCPMessage is not available in the current simplified implementation

logger = structlog.get_logger(__name__)


class DockerOperation(Enum):
    """Docker operations that can be translated to MCP calls."""
    # Container operations
    CONTAINER_LIST = "container_list"
    CONTAINER_INSPECT = "container_inspect"
    CONTAINER_START = "container_start"
    CONTAINER_STOP = "container_stop"
    CONTAINER_RESTART = "container_restart"
    CONTAINER_REMOVE = "container_remove"
    CONTAINER_LOGS = "container_logs"
    CONTAINER_STATS = "container_stats"
    CONTAINER_EXEC = "container_exec"
    
    # Image operations
    IMAGE_LIST = "image_list"
    IMAGE_INSPECT = "image_inspect"
    IMAGE_PULL = "image_pull"
    IMAGE_REMOVE = "image_remove"
    IMAGE_BUILD = "image_build"
    
    # Network operations
    NETWORK_LIST = "network_list"
    NETWORK_INSPECT = "network_inspect"
    NETWORK_CREATE = "network_create"
    NETWORK_REMOVE = "network_remove"
    
    # Volume operations
    VOLUME_LIST = "volume_list"
    VOLUME_INSPECT = "volume_inspect"
    VOLUME_CREATE = "volume_create"
    VOLUME_REMOVE = "volume_remove"
    
    # System operations
    SYSTEM_INFO = "system_info"
    SYSTEM_VERSION = "system_version"
    SYSTEM_PING = "system_ping"
    SYSTEM_EVENTS = "system_events"


@dataclass
class DockerAPIRequest:
    """Docker API request structure."""
    operation: DockerOperation
    parameters: Dict[str, Any]
    filters: Optional[Dict[str, Any]] = None
    options: Optional[Dict[str, Any]] = None


@dataclass
class DockerAPIResponse:
    """Docker API response structure."""
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    error_code: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class MCPToolMapping:
    """Mapping between Docker operations and MCP tools."""
    docker_operation: DockerOperation
    mcp_tool_name: str
    parameter_mapping: Dict[str, str]
    response_transformer: Optional[str] = None


class DockerMCPAdapter:
    """Adapter that translates Docker API calls to MCP protocol messages."""
    
    def __init__(self, session_manager: MCPSessionManager):
        self.session_manager = session_manager
        
        # Tool mappings - these will be discovered from the MCP server
        self.tool_mappings: Dict[DockerOperation, MCPToolMapping] = {}
        self.available_tools: List[str] = []
        self.available_resources: List[str] = []
        
        # Response transformers
        self.response_transformers = {
            "container_list": self._transform_container_list,
            "container_inspect": self._transform_container_inspect,
            "image_list": self._transform_image_list,
            "network_list": self._transform_network_list,
            "volume_list": self._transform_volume_list,
            "system_info": self._transform_system_info,
        }
        
        # Error mappings
        self.error_mappings = {
            "CONTAINER_NOT_FOUND": "Container not found",
            "IMAGE_NOT_FOUND": "Image not found",
            "NETWORK_NOT_FOUND": "Network not found",
            "VOLUME_NOT_FOUND": "Volume not found",
            "PERMISSION_DENIED": "Permission denied",
            "DOCKER_DAEMON_ERROR": "Docker daemon error",
            "INVALID_PARAMETER": "Invalid parameter",
        }
        
        # Initialize default tool mappings
        self._initialize_default_mappings()
    
    def _initialize_default_mappings(self):
        """Initialize default Docker operation to MCP tool mappings."""
        
        # Common Docker MCP tool names (these may vary by implementation)
        default_mappings = [
            # Container operations
            MCPToolMapping(
                docker_operation=DockerOperation.CONTAINER_LIST,
                mcp_tool_name="docker_ps",
                parameter_mapping={"all": "all", "filters": "filters"}
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.CONTAINER_INSPECT,
                mcp_tool_name="docker_inspect",
                parameter_mapping={"container_id": "container", "container": "container"},
                response_transformer="container_inspect"
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.CONTAINER_START,
                mcp_tool_name="docker_start",
                parameter_mapping={"container_id": "container", "container": "container"}
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.CONTAINER_STOP,
                mcp_tool_name="docker_stop",
                parameter_mapping={"container_id": "container", "container": "container", "timeout": "timeout"}
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.CONTAINER_RESTART,
                mcp_tool_name="docker_restart",
                parameter_mapping={"container_id": "container", "container": "container", "timeout": "timeout"}
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.CONTAINER_LOGS,
                mcp_tool_name="docker_logs",
                parameter_mapping={
                    "container_id": "container", 
                    "container": "container",
                    "follow": "follow",
                    "tail": "tail",
                    "since": "since"
                }
            ),
            
            # Image operations
            MCPToolMapping(
                docker_operation=DockerOperation.IMAGE_LIST,
                mcp_tool_name="docker_images",
                parameter_mapping={"all": "all", "filters": "filters"},
                response_transformer="image_list"
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.IMAGE_INSPECT,
                mcp_tool_name="docker_image_inspect",
                parameter_mapping={"image_id": "image", "image": "image"}
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.IMAGE_PULL,
                mcp_tool_name="docker_pull",
                parameter_mapping={"image": "image", "tag": "tag"}
            ),
            
            # Network operations
            MCPToolMapping(
                docker_operation=DockerOperation.NETWORK_LIST,
                mcp_tool_name="docker_network_ls",
                parameter_mapping={"filters": "filters"},
                response_transformer="network_list"
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.NETWORK_INSPECT,
                mcp_tool_name="docker_network_inspect",
                parameter_mapping={"network_id": "network", "network": "network"}
            ),
            
            # Volume operations
            MCPToolMapping(
                docker_operation=DockerOperation.VOLUME_LIST,
                mcp_tool_name="docker_volume_ls",
                parameter_mapping={"filters": "filters"},
                response_transformer="volume_list"
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.VOLUME_INSPECT,
                mcp_tool_name="docker_volume_inspect",
                parameter_mapping={"volume_name": "volume", "volume": "volume"}
            ),
            
            # System operations
            MCPToolMapping(
                docker_operation=DockerOperation.SYSTEM_INFO,
                mcp_tool_name="docker_info",
                parameter_mapping={},
                response_transformer="system_info"
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.SYSTEM_VERSION,
                mcp_tool_name="docker_version",
                parameter_mapping={}
            ),
            MCPToolMapping(
                docker_operation=DockerOperation.SYSTEM_PING,
                mcp_tool_name="docker_ping",
                parameter_mapping={}
            ),
        ]
        
        # Store mappings by operation
        for mapping in default_mappings:
            self.tool_mappings[mapping.docker_operation] = mapping
    
    async def initialize(self) -> bool:
        """Initialize the adapter by discovering available MCP tools."""
        
        logger.info("Initializing Docker MCP adapter")
        
        try:
            if not self.session_manager.is_active():
                logger.error("MCP session not active - cannot initialize adapter")
                return False
            
            # Discover available tools
            await self._discover_available_tools()
            
            # Update tool mappings based on discovered tools
            await self._update_tool_mappings()
            
            logger.info("Docker MCP adapter initialized successfully",
                       available_tools=len(self.available_tools),
                       mapped_operations=len(self.tool_mappings))
            
            return True
        
        except Exception as e:
            logger.error("Failed to initialize Docker MCP adapter", error=str(e))
            return False
    
    async def _discover_available_tools(self):
        """Discover available tools from the MCP server."""
        
        try:
            response = await self.session_manager.send_request("tools/list", {})
            
            if response and not response.error and response.result:
                tools = response.result.get("tools", [])
                self.available_tools = [tool.get("name", "") for tool in tools if tool.get("name")]
                
                logger.info("Discovered MCP tools", count=len(self.available_tools))
                logger.debug("Available tools", tools=self.available_tools)
            else:
                error_msg = response.error.get("message", "Unknown error") if response and response.error else "No response"
                logger.warning("Failed to discover MCP tools", error=error_msg)
        
        except Exception as e:
            logger.error("Error discovering MCP tools", error=str(e))
    
    async def _update_tool_mappings(self):
        """Update tool mappings based on discovered tools."""
        
        # Remove mappings for tools that don't exist
        operations_to_remove = []
        
        for operation, mapping in self.tool_mappings.items():
            if mapping.mcp_tool_name not in self.available_tools:
                operations_to_remove.append(operation)
        
        for operation in operations_to_remove:
            logger.debug("Removing mapping for unavailable tool", 
                        operation=operation.value,
                        tool=self.tool_mappings[operation].mcp_tool_name)
            del self.tool_mappings[operation]
        
        # Try to discover additional mappings based on tool names
        await self._discover_additional_mappings()
    
    async def _discover_additional_mappings(self):
        """Discover additional tool mappings based on available tool names."""
        
        # Common patterns for Docker MCP tools
        tool_patterns = {
            "docker_container_list": DockerOperation.CONTAINER_LIST,
            "docker_container_ls": DockerOperation.CONTAINER_LIST,
            "docker_ps": DockerOperation.CONTAINER_LIST,
            "docker_container_inspect": DockerOperation.CONTAINER_INSPECT,
            "docker_container_start": DockerOperation.CONTAINER_START,
            "docker_container_stop": DockerOperation.CONTAINER_STOP,
            "docker_container_restart": DockerOperation.CONTAINER_RESTART,
            "docker_container_remove": DockerOperation.CONTAINER_REMOVE,
            "docker_container_rm": DockerOperation.CONTAINER_REMOVE,
            "docker_container_logs": DockerOperation.CONTAINER_LOGS,
            "docker_logs": DockerOperation.CONTAINER_LOGS,
            "docker_image_list": DockerOperation.IMAGE_LIST,
            "docker_image_ls": DockerOperation.IMAGE_LIST,
            "docker_images": DockerOperation.IMAGE_LIST,
            "docker_image_inspect": DockerOperation.IMAGE_INSPECT,
            "docker_image_pull": DockerOperation.IMAGE_PULL,
            "docker_pull": DockerOperation.IMAGE_PULL,
            "docker_network_list": DockerOperation.NETWORK_LIST,
            "docker_network_ls": DockerOperation.NETWORK_LIST,
            "docker_volume_list": DockerOperation.VOLUME_LIST,
            "docker_volume_ls": DockerOperation.VOLUME_LIST,
            "docker_info": DockerOperation.SYSTEM_INFO,
            "docker_version": DockerOperation.SYSTEM_VERSION,
            "docker_ping": DockerOperation.SYSTEM_PING,
        }
        
        for tool_name in self.available_tools:
            if tool_name in tool_patterns:
                operation = tool_patterns[tool_name]
                
                # Only add if we don't already have a mapping
                if operation not in self.tool_mappings:
                    mapping = MCPToolMapping(
                        docker_operation=operation,
                        mcp_tool_name=tool_name,
                        parameter_mapping=self._get_default_parameter_mapping(operation)
                    )
                    self.tool_mappings[operation] = mapping
                    
                    logger.debug("Added discovered tool mapping", 
                               operation=operation.value,
                               tool=tool_name)
    
    def _get_default_parameter_mapping(self, operation: DockerOperation) -> Dict[str, str]:
        """Get default parameter mapping for an operation."""
        
        mappings = {
            DockerOperation.CONTAINER_LIST: {"all": "all", "filters": "filters"},
            DockerOperation.CONTAINER_INSPECT: {"container_id": "container", "container": "container"},
            DockerOperation.CONTAINER_START: {"container_id": "container", "container": "container"},
            DockerOperation.CONTAINER_STOP: {"container_id": "container", "container": "container"},
            DockerOperation.CONTAINER_RESTART: {"container_id": "container", "container": "container"},
            DockerOperation.CONTAINER_LOGS: {"container_id": "container", "container": "container"},
            DockerOperation.IMAGE_LIST: {"all": "all", "filters": "filters"},
            DockerOperation.IMAGE_INSPECT: {"image_id": "image", "image": "image"},
            DockerOperation.NETWORK_LIST: {"filters": "filters"},
            DockerOperation.VOLUME_LIST: {"filters": "filters"},
        }
        
        return mappings.get(operation, {})
    
    async def execute_docker_operation(self, request: DockerAPIRequest) -> DockerAPIResponse:
        """Execute a Docker operation via MCP translation."""
        
        logger.debug("Executing Docker operation", operation=request.operation.value)
        
        try:
            # Check if operation is supported
            if request.operation not in self.tool_mappings:
                return DockerAPIResponse(
                    success=False,
                    error=f"Operation {request.operation.value} not supported",
                    error_code="OPERATION_NOT_SUPPORTED"
                )
            
            mapping = self.tool_mappings[request.operation]
            
            # Translate parameters
            mcp_params = await self._translate_parameters(request, mapping)
            
            # Execute MCP tool call
            response = await self.session_manager.send_request(
                "tools/call",
                {
                    "name": mapping.mcp_tool_name,
                    "arguments": mcp_params
                }
            )
            
            if not response:
                return DockerAPIResponse(
                    success=False,
                    error="No response from MCP server",
                    error_code="MCP_NO_RESPONSE"
                )
            
            # Handle MCP errors
            if response.error:
                return await self._handle_mcp_error(response.error)
            
            # Transform response
            if response.result:
                transformed_data = await self._transform_response(
                    response.result, 
                    request.operation,
                    mapping.response_transformer
                )
                
                return DockerAPIResponse(
                    success=True,
                    data=transformed_data,
                    metadata={
                        "mcp_tool": mapping.mcp_tool_name,
                        "operation": request.operation.value
                    }
                )
            else:
                return DockerAPIResponse(
                    success=True,
                    data=None,
                    metadata={
                        "mcp_tool": mapping.mcp_tool_name,
                        "operation": request.operation.value
                    }
                )
        
        except Exception as e:
            logger.error("Error executing Docker operation", 
                        operation=request.operation.value, 
                        error=str(e))
            
            return DockerAPIResponse(
                success=False,
                error=str(e),
                error_code="EXECUTION_ERROR"
            )
    
    async def _translate_parameters(self, request: DockerAPIRequest, mapping: MCPToolMapping) -> Dict[str, Any]:
        """Translate Docker API parameters to MCP tool parameters."""
        
        mcp_params = {}
        
        # Map parameters using the mapping
        for docker_param, mcp_param in mapping.parameter_mapping.items():
            if docker_param in request.parameters:
                mcp_params[mcp_param] = request.parameters[docker_param]
        
        # Add any additional parameters that don't need mapping
        for param, value in request.parameters.items():
            if param not in mapping.parameter_mapping and param not in mcp_params:
                mcp_params[param] = value
        
        # Handle filters specially
        if request.filters:
            if "filters" in mapping.parameter_mapping:
                mcp_params[mapping.parameter_mapping["filters"]] = request.filters
            else:
                mcp_params["filters"] = request.filters
        
        # Handle options
        if request.options:
            mcp_params.update(request.options)
        
        return mcp_params
    
    async def _handle_mcp_error(self, mcp_error: Dict[str, Any]) -> DockerAPIResponse:
        """Handle MCP errors and translate to Docker API errors."""
        
        error_code = mcp_error.get("code", "UNKNOWN_ERROR")
        error_message = mcp_error.get("message", "Unknown error")
        error_data = mcp_error.get("data")
        
        # Map MCP errors to Docker API errors
        docker_error_code = self._map_mcp_error_code(error_code, error_message)
        docker_error_message = self._map_mcp_error_message(error_code, error_message)
        
        logger.warning("MCP error occurred", 
                      mcp_code=error_code,
                      mcp_message=error_message,
                      docker_code=docker_error_code)
        
        return DockerAPIResponse(
            success=False,
            error=docker_error_message,
            error_code=docker_error_code,
            metadata={
                "mcp_error_code": error_code,
                "mcp_error_message": error_message,
                "mcp_error_data": error_data
            }
        )
    
    def _map_mcp_error_code(self, mcp_code: Union[str, int], mcp_message: str) -> str:
        """Map MCP error codes to Docker API error codes."""
        
        # Convert numeric codes to strings
        if isinstance(mcp_code, int):
            mcp_code = str(mcp_code)
        
        # Common MCP error code mappings
        code_mappings = {
            "-32601": "METHOD_NOT_FOUND",  # Method not found
            "-32602": "INVALID_PARAMS",    # Invalid params
            "-32603": "INTERNAL_ERROR",    # Internal error
            "-32700": "PARSE_ERROR",       # Parse error
            "-32600": "INVALID_REQUEST",   # Invalid request
        }
        
        if mcp_code in code_mappings:
            return code_mappings[mcp_code]
        
        # Message-based mappings
        message_lower = mcp_message.lower()
        
        if "not found" in message_lower:
            if "container" in message_lower:
                return "CONTAINER_NOT_FOUND"
            elif "image" in message_lower:
                return "IMAGE_NOT_FOUND"
            elif "network" in message_lower:
                return "NETWORK_NOT_FOUND"
            elif "volume" in message_lower:
                return "VOLUME_NOT_FOUND"
            else:
                return "RESOURCE_NOT_FOUND"
        
        elif "permission" in message_lower or "denied" in message_lower:
            return "PERMISSION_DENIED"
        
        elif "timeout" in message_lower:
            return "TIMEOUT_ERROR"
        
        elif "connection" in message_lower:
            return "CONNECTION_ERROR"
        
        else:
            return "DOCKER_API_ERROR"
    
    def _map_mcp_error_message(self, mcp_code: Union[str, int], mcp_message: str) -> str:
        """Map MCP error messages to user-friendly Docker API error messages."""
        
        docker_code = self._map_mcp_error_code(mcp_code, mcp_message)
        
        if docker_code in self.error_mappings:
            return self.error_mappings[docker_code]
        
        # Return original message if no mapping found
        return mcp_message
    
    async def _transform_response(
        self, 
        mcp_result: Any, 
        operation: DockerOperation,
        transformer_name: Optional[str]
    ) -> Any:
        """Transform MCP response to Docker API format."""
        
        # Use specific transformer if specified
        if transformer_name and transformer_name in self.response_transformers:
            transformer = self.response_transformers[transformer_name]
            return await transformer(mcp_result)
        
        # Use operation-based transformer
        operation_transformers = {
            DockerOperation.CONTAINER_LIST: self._transform_container_list,
            DockerOperation.CONTAINER_INSPECT: self._transform_container_inspect,
            DockerOperation.IMAGE_LIST: self._transform_image_list,
            DockerOperation.NETWORK_LIST: self._transform_network_list,
            DockerOperation.VOLUME_LIST: self._transform_volume_list,
            DockerOperation.SYSTEM_INFO: self._transform_system_info,
        }
        
        if operation in operation_transformers:
            transformer = operation_transformers[operation]
            return await transformer(mcp_result)
        
        # Return raw result if no transformer
        return mcp_result
    
    async def _transform_container_list(self, mcp_result: Any) -> List[Dict[str, Any]]:
        """Transform container list response."""
        
        if isinstance(mcp_result, dict) and "containers" in mcp_result:
            containers = mcp_result["containers"]
        elif isinstance(mcp_result, list):
            containers = mcp_result
        else:
            # Try to extract from various possible formats
            if hasattr(mcp_result, 'get'):
                containers = mcp_result.get("content", mcp_result.get("data", [mcp_result]))
            else:
                containers = [mcp_result] if mcp_result else []
        
        transformed = []
        
        for container in containers:
            if isinstance(container, dict):
                transformed_container = {
                    "Id": container.get("id", container.get("Id", "")),
                    "Names": container.get("names", container.get("Names", [])),
                    "Image": container.get("image", container.get("Image", "")),
                    "ImageID": container.get("image_id", container.get("ImageID", "")),
                    "Command": container.get("command", container.get("Command", "")),
                    "Created": container.get("created", container.get("Created", 0)),
                    "Ports": container.get("ports", container.get("Ports", [])),
                    "Labels": container.get("labels", container.get("Labels", {})),
                    "State": container.get("state", container.get("State", "")),
                    "Status": container.get("status", container.get("Status", "")),
                    "HostConfig": container.get("host_config", container.get("HostConfig", {})),
                    "NetworkSettings": container.get("network_settings", container.get("NetworkSettings", {})),
                    "Mounts": container.get("mounts", container.get("Mounts", [])),
                }
                transformed.append(transformed_container)
        
        return transformed
    
    async def _transform_container_inspect(self, mcp_result: Any) -> Dict[str, Any]:
        """Transform container inspect response."""
        
        if isinstance(mcp_result, dict):
            # Already in good format, just ensure standard fields
            return {
                "Id": mcp_result.get("id", mcp_result.get("Id", "")),
                "Created": mcp_result.get("created", mcp_result.get("Created", "")),
                "Path": mcp_result.get("path", mcp_result.get("Path", "")),
                "Args": mcp_result.get("args", mcp_result.get("Args", [])),
                "State": mcp_result.get("state", mcp_result.get("State", {})),
                "Image": mcp_result.get("image", mcp_result.get("Image", "")),
                "Config": mcp_result.get("config", mcp_result.get("Config", {})),
                "NetworkSettings": mcp_result.get("network_settings", mcp_result.get("NetworkSettings", {})),
                "Mounts": mcp_result.get("mounts", mcp_result.get("Mounts", [])),
                "Name": mcp_result.get("name", mcp_result.get("Name", "")),
                **mcp_result  # Include all other fields
            }
        
        return mcp_result
    
    async def _transform_image_list(self, mcp_result: Any) -> List[Dict[str, Any]]:
        """Transform image list response."""
        
        if isinstance(mcp_result, dict) and "images" in mcp_result:
            images = mcp_result["images"]
        elif isinstance(mcp_result, list):
            images = mcp_result
        else:
            images = [mcp_result] if mcp_result else []
        
        transformed = []
        
        for image in images:
            if isinstance(image, dict):
                transformed_image = {
                    "Id": image.get("id", image.get("Id", "")),
                    "RepoTags": image.get("repo_tags", image.get("RepoTags", [])),
                    "RepoDigests": image.get("repo_digests", image.get("RepoDigests", [])),
                    "Parent": image.get("parent", image.get("Parent", "")),
                    "Comment": image.get("comment", image.get("Comment", "")),
                    "Created": image.get("created", image.get("Created", 0)),
                    "Container": image.get("container", image.get("Container", "")),
                    "DockerVersion": image.get("docker_version", image.get("DockerVersion", "")),
                    "Author": image.get("author", image.get("Author", "")),
                    "Config": image.get("config", image.get("Config", {})),
                    "Architecture": image.get("architecture", image.get("Architecture", "")),
                    "Os": image.get("os", image.get("Os", "")),
                    "Size": image.get("size", image.get("Size", 0)),
                    "VirtualSize": image.get("virtual_size", image.get("VirtualSize", 0)),
                    "Labels": image.get("labels", image.get("Labels", {})),
                }
                transformed.append(transformed_image)
        
        return transformed
    
    async def _transform_network_list(self, mcp_result: Any) -> List[Dict[str, Any]]:
        """Transform network list response."""
        
        if isinstance(mcp_result, dict) and "networks" in mcp_result:
            networks = mcp_result["networks"]
        elif isinstance(mcp_result, list):
            networks = mcp_result
        else:
            networks = [mcp_result] if mcp_result else []
        
        transformed = []
        
        for network in networks:
            if isinstance(network, dict):
                transformed_network = {
                    "Name": network.get("name", network.get("Name", "")),
                    "Id": network.get("id", network.get("Id", "")),
                    "Created": network.get("created", network.get("Created", "")),
                    "Scope": network.get("scope", network.get("Scope", "")),
                    "Driver": network.get("driver", network.get("Driver", "")),
                    "EnableIPv6": network.get("enable_ipv6", network.get("EnableIPv6", False)),
                    "IPAM": network.get("ipam", network.get("IPAM", {})),
                    "Internal": network.get("internal", network.get("Internal", False)),
                    "Attachable": network.get("attachable", network.get("Attachable", False)),
                    "Ingress": network.get("ingress", network.get("Ingress", False)),
                    "Containers": network.get("containers", network.get("Containers", {})),
                    "Options": network.get("options", network.get("Options", {})),
                    "Labels": network.get("labels", network.get("Labels", {})),
                }
                transformed.append(transformed_network)
        
        return transformed
    
    async def _transform_volume_list(self, mcp_result: Any) -> Dict[str, Any]:
        """Transform volume list response."""
        
        if isinstance(mcp_result, dict) and "volumes" in mcp_result:
            volumes = mcp_result["volumes"]
        elif isinstance(mcp_result, list):
            volumes = mcp_result
        else:
            volumes = [mcp_result] if mcp_result else []
        
        transformed_volumes = []
        
        for volume in volumes:
            if isinstance(volume, dict):
                transformed_volume = {
                    "CreatedAt": volume.get("created_at", volume.get("CreatedAt", "")),
                    "Driver": volume.get("driver", volume.get("Driver", "")),
                    "Labels": volume.get("labels", volume.get("Labels", {})),
                    "Mountpoint": volume.get("mountpoint", volume.get("Mountpoint", "")),
                    "Name": volume.get("name", volume.get("Name", "")),
                    "Options": volume.get("options", volume.get("Options", {})),
                    "Scope": volume.get("scope", volume.get("Scope", "")),
                    "Status": volume.get("status", volume.get("Status", {})),
                    "UsageData": volume.get("usage_data", volume.get("UsageData", {})),
                }
                transformed_volumes.append(transformed_volume)
        
        return {
            "Volumes": transformed_volumes,
            "Warnings": []
        }
    
    async def _transform_system_info(self, mcp_result: Any) -> Dict[str, Any]:
        """Transform system info response."""
        
        if isinstance(mcp_result, dict):
            # Ensure standard Docker info fields
            return {
                "ID": mcp_result.get("id", mcp_result.get("ID", "")),
                "Containers": mcp_result.get("containers", mcp_result.get("Containers", 0)),
                "ContainersRunning": mcp_result.get("containers_running", mcp_result.get("ContainersRunning", 0)),
                "ContainersPaused": mcp_result.get("containers_paused", mcp_result.get("ContainersPaused", 0)),
                "ContainersStopped": mcp_result.get("containers_stopped", mcp_result.get("ContainersStopped", 0)),
                "Images": mcp_result.get("images", mcp_result.get("Images", 0)),
                "Driver": mcp_result.get("driver", mcp_result.get("Driver", "")),
                "DriverStatus": mcp_result.get("driver_status", mcp_result.get("DriverStatus", [])),
                "SystemStatus": mcp_result.get("system_status", mcp_result.get("SystemStatus", [])),
                "Plugins": mcp_result.get("plugins", mcp_result.get("Plugins", {})),
                "MemoryLimit": mcp_result.get("memory_limit", mcp_result.get("MemoryLimit", False)),
                "SwapLimit": mcp_result.get("swap_limit", mcp_result.get("SwapLimit", False)),
                "KernelMemory": mcp_result.get("kernel_memory", mcp_result.get("KernelMemory", False)),
                "CpuCfsPeriod": mcp_result.get("cpu_cfs_period", mcp_result.get("CpuCfsPeriod", False)),
                "CpuCfsQuota": mcp_result.get("cpu_cfs_quota", mcp_result.get("CpuCfsQuota", False)),
                "CPUShares": mcp_result.get("cpu_shares", mcp_result.get("CPUShares", False)),
                "CPUSet": mcp_result.get("cpu_set", mcp_result.get("CPUSet", False)),
                "IPv4Forwarding": mcp_result.get("ipv4_forwarding", mcp_result.get("IPv4Forwarding", False)),
                "BridgeNfIptables": mcp_result.get("bridge_nf_iptables", mcp_result.get("BridgeNfIptables", False)),
                "BridgeNfIp6tables": mcp_result.get("bridge_nf_ip6tables", mcp_result.get("BridgeNfIp6tables", False)),
                "Debug": mcp_result.get("debug", mcp_result.get("Debug", False)),
                "NFd": mcp_result.get("nfd", mcp_result.get("NFd", 0)),
                "OomKillDisable": mcp_result.get("oom_kill_disable", mcp_result.get("OomKillDisable", False)),
                "NGoroutines": mcp_result.get("ngoroutines", mcp_result.get("NGoroutines", 0)),
                "SystemTime": mcp_result.get("system_time", mcp_result.get("SystemTime", "")),
                "LoggingDriver": mcp_result.get("logging_driver", mcp_result.get("LoggingDriver", "")),
                "CgroupDriver": mcp_result.get("cgroup_driver", mcp_result.get("CgroupDriver", "")),
                "NEventsListener": mcp_result.get("nevents_listener", mcp_result.get("NEventsListener", 0)),
                "KernelVersion": mcp_result.get("kernel_version", mcp_result.get("KernelVersion", "")),
                "OperatingSystem": mcp_result.get("operating_system", mcp_result.get("OperatingSystem", "")),
                "OSType": mcp_result.get("os_type", mcp_result.get("OSType", "")),
                "Architecture": mcp_result.get("architecture", mcp_result.get("Architecture", "")),
                "IndexServerAddress": mcp_result.get("index_server_address", mcp_result.get("IndexServerAddress", "")),
                "NCPU": mcp_result.get("ncpu", mcp_result.get("NCPU", 0)),
                "MemTotal": mcp_result.get("mem_total", mcp_result.get("MemTotal", 0)),
                "DockerRootDir": mcp_result.get("docker_root_dir", mcp_result.get("DockerRootDir", "")),
                "HttpProxy": mcp_result.get("http_proxy", mcp_result.get("HttpProxy", "")),
                "HttpsProxy": mcp_result.get("https_proxy", mcp_result.get("HttpsProxy", "")),
                "NoProxy": mcp_result.get("no_proxy", mcp_result.get("NoProxy", "")),
                "Name": mcp_result.get("name", mcp_result.get("Name", "")),
                "Labels": mcp_result.get("labels", mcp_result.get("Labels", [])),
                "ExperimentalBuild": mcp_result.get("experimental_build", mcp_result.get("ExperimentalBuild", False)),
                "ServerVersion": mcp_result.get("server_version", mcp_result.get("ServerVersion", "")),
                **mcp_result  # Include all other fields
            }
        
        return mcp_result
    
    def get_supported_operations(self) -> List[DockerOperation]:
        """Get list of supported Docker operations."""
        return list(self.tool_mappings.keys())
    
    def is_operation_supported(self, operation: DockerOperation) -> bool:
        """Check if a Docker operation is supported."""
        return operation in self.tool_mappings
    
    def get_tool_mapping(self, operation: DockerOperation) -> Optional[MCPToolMapping]:
        """Get MCP tool mapping for a Docker operation."""
        return self.tool_mappings.get(operation)
    
    async def get_adapter_status(self) -> Dict[str, Any]:
        """Get adapter status information."""
        
        return {
            "initialized": len(self.tool_mappings) > 0,
            "session_active": self.session_manager.is_active(),
            "available_tools": len(self.available_tools),
            "supported_operations": len(self.tool_mappings),
            "operations": [op.value for op in self.tool_mappings.keys()],
            "tool_mappings": {
                op.value: mapping.mcp_tool_name 
                for op, mapping in self.tool_mappings.items()
            }
        }