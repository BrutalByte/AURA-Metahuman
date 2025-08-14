"""MCP Server discovery and validation for Docker Desktop integration."""

import asyncio
import json
import socket
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from enum import Enum
import aiohttp
import websockets
import structlog
from datetime import datetime, timedelta

logger = structlog.get_logger(__name__)


class MCPTransportType(Enum):
    """MCP transport types."""
    HTTP = "http"
    WEBSOCKET = "websocket"
    STDIO = "stdio"


class MCPCapability(Enum):
    """MCP server capabilities."""
    TOOLS = "tools"
    RESOURCES = "resources"
    PROMPTS = "prompts"
    LOGGING = "logging"
    SAMPLING = "sampling"


@dataclass
class MCPServerInfo:
    """Information about an MCP server."""
    name: str
    version: str
    protocol_version: str
    capabilities: List[MCPCapability]
    transport_type: MCPTransportType
    endpoint_url: str
    is_available: bool = False
    response_time_ms: Optional[float] = None
    last_check: Optional[datetime] = None
    error_message: Optional[str] = None
    server_info: Optional[Dict[str, Any]] = None


@dataclass
class DockerMCPServerInfo:
    """Docker Desktop MCP Server specific information."""
    docker_version: Optional[str] = None
    supports_containers: bool = False
    supports_images: bool = False
    supports_networks: bool = False
    supports_volumes: bool = False
    supports_compose: bool = False
    available_tools: List[str] = None
    available_resources: List[str] = None


class MCPServerDiscovery:
    """Discovers and validates MCP servers, specifically Docker Desktop's MCP server."""
    
    def __init__(self):
        self.discovered_servers: Dict[str, MCPServerInfo] = {}
        self.docker_mcp_server: Optional[MCPServerInfo] = None
        self.docker_mcp_info: Optional[DockerMCPServerInfo] = None
        
        # Common MCP server endpoints to check
        self.common_endpoints = [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://host.docker.internal:3000",
            "ws://localhost:3000",
            "ws://127.0.0.1:3000",
            "ws://host.docker.internal:3000",
            "http://localhost:8080",
            "http://127.0.0.1:8080",
            "http://host.docker.internal:8080",
        ]
        
        # Docker Desktop specific endpoints
        self.docker_desktop_endpoints = [
            "http://localhost:3000/mcp",
            "http://127.0.0.1:3000/mcp",
            "http://host.docker.internal:3000/mcp",
            "ws://localhost:3000/mcp",
            "ws://127.0.0.1:3000/mcp",
            "ws://host.docker.internal:3000/mcp",
        ]
    
    async def discover_mcp_servers(self) -> Dict[str, MCPServerInfo]:
        """
        Discover available MCP servers.
        
        Returns:
            Dictionary of discovered MCP servers
        """
        logger.info("Starting MCP server discovery")
        
        # Check common endpoints
        all_endpoints = self.common_endpoints + self.docker_desktop_endpoints
        
        # Test endpoints concurrently
        tasks = []
        for endpoint in all_endpoints:
            if endpoint.startswith("ws://"):
                tasks.append(self._test_websocket_endpoint(endpoint))
            else:
                tasks.append(self._test_http_endpoint(endpoint))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.debug("Endpoint test failed", 
                           endpoint=all_endpoints[i], 
                           error=str(result))
                continue
            
            if result:
                server_info = result
                self.discovered_servers[server_info.name] = server_info
                logger.info("Discovered MCP server", 
                           name=server_info.name,
                           endpoint=server_info.endpoint_url,
                           version=server_info.version)
        
        # Try to identify Docker Desktop MCP server
        await self._identify_docker_mcp_server()
        
        logger.info("MCP server discovery completed", 
                   total_discovered=len(self.discovered_servers),
                   docker_mcp_found=self.docker_mcp_server is not None)
        
        return self.discovered_servers
    
    async def _test_http_endpoint(self, endpoint: str) -> Optional[MCPServerInfo]:
        """Test HTTP MCP endpoint."""
        try:
            timeout = aiohttp.ClientTimeout(total=5.0)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                start_time = asyncio.get_event_loop().time()
                
                # Try MCP initialization request
                mcp_request = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {
                            "tools": {},
                            "resources": {}
                        },
                        "clientInfo": {
                            "name": "aura-docker-mcp-integration",
                            "version": "1.0.0"
                        }
                    }
                }
                
                async with session.post(
                    endpoint,
                    json=mcp_request,
                    headers={"Content-Type": "application/json"}
                ) as response:
                    
                    response_time = (asyncio.get_event_loop().time() - start_time) * 1000
                    
                    if response.status == 200:
                        data = await response.json()
                        
                        if "result" in data:
                            return await self._parse_mcp_response(
                                endpoint, 
                                MCPTransportType.HTTP, 
                                data["result"],
                                response_time
                            )
                    
                    # Try simple health check if MCP init failed
                    async with session.get(f"{endpoint}/health") as health_response:
                        if health_response.status == 200:
                            health_data = await health_response.json()
                            return await self._parse_health_response(
                                endpoint,
                                MCPTransportType.HTTP,
                                health_data,
                                response_time
                            )
        
        except Exception as e:
            logger.debug("HTTP endpoint test failed", endpoint=endpoint, error=str(e))
            return None
    
    async def _test_websocket_endpoint(self, endpoint: str) -> Optional[MCPServerInfo]:
        """Test WebSocket MCP endpoint."""
        try:
            start_time = asyncio.get_event_loop().time()
            
            async with websockets.connect(
                endpoint,
                timeout=5.0,
                ping_interval=None
            ) as websocket:
                
                # Send MCP initialization
                mcp_request = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {
                            "tools": {},
                            "resources": {}
                        },
                        "clientInfo": {
                            "name": "aura-docker-mcp-integration",
                            "version": "1.0.0"
                        }
                    }
                }
                
                await websocket.send(json.dumps(mcp_request))
                
                # Wait for response
                response_data = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                response_time = (asyncio.get_event_loop().time() - start_time) * 1000
                
                data = json.loads(response_data)
                
                if "result" in data:
                    return await self._parse_mcp_response(
                        endpoint,
                        MCPTransportType.WEBSOCKET,
                        data["result"],
                        response_time
                    )
        
        except Exception as e:
            logger.debug("WebSocket endpoint test failed", endpoint=endpoint, error=str(e))
            return None
    
    async def _parse_mcp_response(
        self, 
        endpoint: str, 
        transport: MCPTransportType, 
        result: Dict[str, Any],
        response_time: float
    ) -> MCPServerInfo:
        """Parse MCP initialization response."""
        
        server_info = result.get("serverInfo", {})
        capabilities_data = result.get("capabilities", {})
        
        # Parse capabilities
        capabilities = []
        if "tools" in capabilities_data:
            capabilities.append(MCPCapability.TOOLS)
        if "resources" in capabilities_data:
            capabilities.append(MCPCapability.RESOURCES)
        if "prompts" in capabilities_data:
            capabilities.append(MCPCapability.PROMPTS)
        if "logging" in capabilities_data:
            capabilities.append(MCPCapability.LOGGING)
        if "sampling" in capabilities_data:
            capabilities.append(MCPCapability.SAMPLING)
        
        return MCPServerInfo(
            name=server_info.get("name", f"mcp-server-{endpoint.split('/')[-1]}"),
            version=server_info.get("version", "unknown"),
            protocol_version=result.get("protocolVersion", "unknown"),
            capabilities=capabilities,
            transport_type=transport,
            endpoint_url=endpoint,
            is_available=True,
            response_time_ms=response_time,
            last_check=datetime.utcnow(),
            server_info=server_info
        )
    
    async def _parse_health_response(
        self,
        endpoint: str,
        transport: MCPTransportType,
        health_data: Dict[str, Any],
        response_time: float
    ) -> MCPServerInfo:
        """Parse health check response for non-MCP servers."""
        
        return MCPServerInfo(
            name=health_data.get("name", f"server-{endpoint.split('/')[-1]}"),
            version=health_data.get("version", "unknown"),
            protocol_version="unknown",
            capabilities=[],
            transport_type=transport,
            endpoint_url=endpoint,
            is_available=True,
            response_time_ms=response_time,
            last_check=datetime.utcnow(),
            server_info=health_data
        )
    
    async def _identify_docker_mcp_server(self):
        """Identify which discovered server is Docker Desktop's MCP server."""
        
        for server_name, server_info in self.discovered_servers.items():
            # Check if this looks like Docker Desktop MCP server
            if await self._is_docker_mcp_server(server_info):
                self.docker_mcp_server = server_info
                self.docker_mcp_info = await self._get_docker_mcp_capabilities(server_info)
                logger.info("Identified Docker Desktop MCP server", 
                           name=server_name,
                           endpoint=server_info.endpoint_url)
                break
    
    async def _is_docker_mcp_server(self, server_info: MCPServerInfo) -> bool:
        """Check if a server is Docker Desktop's MCP server."""
        
        # Check server name/info for Docker indicators
        server_name = server_info.name.lower()
        if "docker" in server_name:
            return True
        
        # Check if server has Docker-related capabilities
        if not server_info.is_available:
            return False
        
        try:
            # Try to get tools list to see if Docker tools are available
            tools = await self._get_server_tools(server_info)
            docker_tools = [
                "docker_container_list",
                "docker_container_inspect",
                "docker_image_list",
                "docker_ps",
                "docker_info"
            ]
            
            # If any Docker tools are found, this is likely the Docker MCP server
            for tool in docker_tools:
                if any(tool.lower() in t.lower() for t in tools):
                    return True
            
            # Check resources for Docker-related resources
            resources = await self._get_server_resources(server_info)
            docker_resources = [
                "containers",
                "images",
                "networks",
                "volumes"
            ]
            
            for resource in docker_resources:
                if any(resource.lower() in r.lower() for r in resources):
                    return True
        
        except Exception as e:
            logger.debug("Error checking if server is Docker MCP", 
                        server=server_info.name, error=str(e))
        
        return False
    
    async def _get_server_tools(self, server_info: MCPServerInfo) -> List[str]:
        """Get list of tools from MCP server."""
        
        if not server_info.is_available or MCPCapability.TOOLS not in server_info.capabilities:
            return []
        
        try:
            if server_info.transport_type == MCPTransportType.HTTP:
                return await self._get_tools_http(server_info)
            elif server_info.transport_type == MCPTransportType.WEBSOCKET:
                return await self._get_tools_websocket(server_info)
        except Exception as e:
            logger.debug("Error getting server tools", 
                        server=server_info.name, error=str(e))
        
        return []
    
    async def _get_tools_http(self, server_info: MCPServerInfo) -> List[str]:
        """Get tools via HTTP."""
        
        timeout = aiohttp.ClientTimeout(total=5.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            request = {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/list",
                "params": {}
            }
            
            async with session.post(
                server_info.endpoint_url,
                json=request,
                headers={"Content-Type": "application/json"}
            ) as response:
                
                if response.status == 200:
                    data = await response.json()
                    if "result" in data and "tools" in data["result"]:
                        return [tool.get("name", "") for tool in data["result"]["tools"]]
        
        return []
    
    async def _get_tools_websocket(self, server_info: MCPServerInfo) -> List[str]:
        """Get tools via WebSocket."""
        
        async with websockets.connect(
            server_info.endpoint_url,
            timeout=5.0,
            ping_interval=None
        ) as websocket:
            
            request = {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/list",
                "params": {}
            }
            
            await websocket.send(json.dumps(request))
            response_data = await asyncio.wait_for(websocket.recv(), timeout=5.0)
            data = json.loads(response_data)
            
            if "result" in data and "tools" in data["result"]:
                return [tool.get("name", "") for tool in data["result"]["tools"]]
        
        return []
    
    async def _get_server_resources(self, server_info: MCPServerInfo) -> List[str]:
        """Get list of resources from MCP server."""
        
        if not server_info.is_available or MCPCapability.RESOURCES not in server_info.capabilities:
            return []
        
        try:
            if server_info.transport_type == MCPTransportType.HTTP:
                return await self._get_resources_http(server_info)
            elif server_info.transport_type == MCPTransportType.WEBSOCKET:
                return await self._get_resources_websocket(server_info)
        except Exception as e:
            logger.debug("Error getting server resources", 
                        server=server_info.name, error=str(e))
        
        return []
    
    async def _get_resources_http(self, server_info: MCPServerInfo) -> List[str]:
        """Get resources via HTTP."""
        
        timeout = aiohttp.ClientTimeout(total=5.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            request = {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "resources/list",
                "params": {}
            }
            
            async with session.post(
                server_info.endpoint_url,
                json=request,
                headers={"Content-Type": "application/json"}
            ) as response:
                
                if response.status == 200:
                    data = await response.json()
                    if "result" in data and "resources" in data["result"]:
                        return [resource.get("uri", "") for resource in data["result"]["resources"]]
        
        return []
    
    async def _get_resources_websocket(self, server_info: MCPServerInfo) -> List[str]:
        """Get resources via WebSocket."""
        
        async with websockets.connect(
            server_info.endpoint_url,
            timeout=5.0,
            ping_interval=None
        ) as websocket:
            
            request = {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "resources/list",
                "params": {}
            }
            
            await websocket.send(json.dumps(request))
            response_data = await asyncio.wait_for(websocket.recv(), timeout=5.0)
            data = json.loads(response_data)
            
            if "result" in data and "resources" in data["result"]:
                return [resource.get("uri", "") for resource in data["result"]["resources"]]
        
        return []
    
    async def _get_docker_mcp_capabilities(self, server_info: MCPServerInfo) -> DockerMCPServerInfo:
        """Get Docker-specific capabilities from MCP server."""
        
        docker_info = DockerMCPServerInfo()
        
        try:
            # Get available tools
            tools = await self._get_server_tools(server_info)
            docker_info.available_tools = tools
            
            # Check for Docker capabilities based on available tools
            tool_names = [tool.lower() for tool in tools]
            
            docker_info.supports_containers = any(
                "container" in tool or "ps" in tool 
                for tool in tool_names
            )
            
            docker_info.supports_images = any(
                "image" in tool 
                for tool in tool_names
            )
            
            docker_info.supports_networks = any(
                "network" in tool 
                for tool in tool_names
            )
            
            docker_info.supports_volumes = any(
                "volume" in tool 
                for tool in tool_names
            )
            
            docker_info.supports_compose = any(
                "compose" in tool 
                for tool in tool_names
            )
            
            # Get available resources
            resources = await self._get_server_resources(server_info)
            docker_info.available_resources = resources
            
            # Try to get Docker version from server info
            if server_info.server_info:
                docker_info.docker_version = server_info.server_info.get("dockerVersion")
        
        except Exception as e:
            logger.error("Error getting Docker MCP capabilities", error=str(e))
        
        return docker_info
    
    async def validate_docker_mcp_server(self) -> Tuple[bool, str]:
        """
        Validate Docker Desktop MCP server functionality.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not self.docker_mcp_server:
            return False, "Docker MCP server not found"
        
        if not self.docker_mcp_server.is_available:
            return False, f"Docker MCP server not available: {self.docker_mcp_server.error_message}"
        
        try:
            # Test basic connectivity
            if not await self._test_mcp_connectivity(self.docker_mcp_server):
                return False, "Failed to connect to Docker MCP server"
            
            # Test Docker-specific functionality
            if not await self._test_docker_functionality(self.docker_mcp_server):
                return False, "Docker MCP server lacks required Docker functionality"
            
            return True, "Docker MCP server validation successful"
        
        except Exception as e:
            return False, f"Docker MCP server validation failed: {str(e)}"
    
    async def _test_mcp_connectivity(self, server_info: MCPServerInfo) -> bool:
        """Test basic MCP connectivity."""
        
        try:
            if server_info.transport_type == MCPTransportType.HTTP:
                return await self._test_http_connectivity(server_info)
            elif server_info.transport_type == MCPTransportType.WEBSOCKET:
                return await self._test_websocket_connectivity(server_info)
        except Exception as e:
            logger.debug("MCP connectivity test failed", error=str(e))
        
        return False
    
    async def _test_http_connectivity(self, server_info: MCPServerInfo) -> bool:
        """Test HTTP connectivity."""
        
        timeout = aiohttp.ClientTimeout(total=5.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            # Send a simple ping request
            request = {
                "jsonrpc": "2.0",
                "id": 999,
                "method": "ping",
                "params": {}
            }
            
            async with session.post(
                server_info.endpoint_url,
                json=request,
                headers={"Content-Type": "application/json"}
            ) as response:
                
                return response.status in [200, 404]  # 404 is OK if method not found
    
    async def _test_websocket_connectivity(self, server_info: MCPServerInfo) -> bool:
        """Test WebSocket connectivity."""
        
        async with websockets.connect(
            server_info.endpoint_url,
            timeout=5.0,
            ping_interval=None
        ) as websocket:
            
            # Send a simple ping
            request = {
                "jsonrpc": "2.0",
                "id": 999,
                "method": "ping",
                "params": {}
            }
            
            await websocket.send(json.dumps(request))
            
            # Wait for any response (even error is OK)
            try:
                await asyncio.wait_for(websocket.recv(), timeout=2.0)
                return True
            except asyncio.TimeoutError:
                # No response is also OK for ping
                return True
    
    async def _test_docker_functionality(self, server_info: MCPServerInfo) -> bool:
        """Test Docker-specific functionality."""
        
        if not self.docker_mcp_info:
            return False
        
        # Check if server supports at least containers
        if not self.docker_mcp_info.supports_containers:
            return False
        
        # Try to call a Docker tool
        try:
            if server_info.transport_type == MCPTransportType.HTTP:
                return await self._test_docker_tool_http(server_info)
            elif server_info.transport_type == MCPTransportType.WEBSOCKET:
                return await self._test_docker_tool_websocket(server_info)
        except Exception as e:
            logger.debug("Docker functionality test failed", error=str(e))
        
        return False
    
    async def _test_docker_tool_http(self, server_info: MCPServerInfo) -> bool:
        """Test Docker tool via HTTP."""
        
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            # Try to list containers
            request = {
                "jsonrpc": "2.0",
                "id": 100,
                "method": "tools/call",
                "params": {
                    "name": "docker_ps",  # Common Docker tool name
                    "arguments": {}
                }
            }
            
            async with session.post(
                server_info.endpoint_url,
                json=request,
                headers={"Content-Type": "application/json"}
            ) as response:
                
                if response.status == 200:
                    data = await response.json()
                    # Even if the call fails, if we get a proper JSON-RPC response,
                    # it means the server is working
                    return "jsonrpc" in data
        
        return False
    
    async def _test_docker_tool_websocket(self, server_info: MCPServerInfo) -> bool:
        """Test Docker tool via WebSocket."""
        
        async with websockets.connect(
            server_info.endpoint_url,
            timeout=10.0,
            ping_interval=None
        ) as websocket:
            
            request = {
                "jsonrpc": "2.0",
                "id": 100,
                "method": "tools/call",
                "params": {
                    "name": "docker_ps",
                    "arguments": {}
                }
            }
            
            await websocket.send(json.dumps(request))
            response_data = await asyncio.wait_for(websocket.recv(), timeout=5.0)
            data = json.loads(response_data)
            
            # Even if the call fails, if we get a proper JSON-RPC response,
            # it means the server is working
            return "jsonrpc" in data
    
    async def get_mcp_server_health(self, server_name: str) -> Dict[str, Any]:
        """Get health information for a specific MCP server."""
        
        if server_name not in self.discovered_servers:
            return {
                "available": False,
                "error": "Server not found"
            }
        
        server_info = self.discovered_servers[server_name]
        
        # Refresh server status
        start_time = asyncio.get_event_loop().time()
        
        try:
            is_healthy = await self._test_mcp_connectivity(server_info)
            response_time = (asyncio.get_event_loop().time() - start_time) * 1000
            
            return {
                "available": is_healthy,
                "response_time_ms": response_time,
                "last_check": datetime.utcnow().isoformat(),
                "endpoint": server_info.endpoint_url,
                "transport": server_info.transport_type.value,
                "capabilities": [cap.value for cap in server_info.capabilities],
                "version": server_info.version,
                "protocol_version": server_info.protocol_version
            }
        
        except Exception as e:
            return {
                "available": False,
                "error": str(e),
                "last_check": datetime.utcnow().isoformat()
            }
    
    def get_docker_mcp_server(self) -> Optional[MCPServerInfo]:
        """Get Docker Desktop MCP server info."""
        return self.docker_mcp_server
    
    def get_docker_mcp_capabilities(self) -> Optional[DockerMCPServerInfo]:
        """Get Docker MCP server capabilities."""
        return self.docker_mcp_info
    
    def get_all_servers(self) -> Dict[str, MCPServerInfo]:
        """Get all discovered MCP servers."""
        return self.discovered_servers