"""Secure MCP client with enhanced security features."""

import asyncio
import json
import time
import uuid
from typing import Dict, Any, Optional
import httpx
import structlog

from .security_manager import SecurityManager, SecurityContext, AuthenticationMethod
from models.mcp import MCPRequest, MCPResponse, MCPError, MCPErrorCode, MCPConnectionConfig

logger = structlog.get_logger(__name__)


class SecureMCPClient:
    """Secure MCP client with TLS encryption and authentication."""

    def __init__(self, config: MCPConnectionConfig, security_manager: SecurityManager):
        self.config = config
        self.security_manager = security_manager
        self.base_url = self.config.server_url
        self._client: Optional[httpx.AsyncClient] = None
        self._session_context: Optional[SecurityContext] = None
        
        # Connection state
        self.is_connected = False
        self.connection_attempts = 0
        self.last_connection_time: Optional[float] = None
        
        # Security metrics
        self.successful_requests = 0
        self.failed_requests = 0
        self.authentication_failures = 0

    async def connect(self) -> bool:
        """Establish secure connection to MCP Server."""
        logger.info("Establishing secure connection to MCP Server", url=self.base_url)
        
        try:
            # Create secure HTTP client
            self._client = self.security_manager.create_secure_http_client(
                base_url=self.base_url,
                timeout=self.config.timeout
            )
            
            # Test connection with ping
            if await self._test_connection():
                self.is_connected = True
                self.connection_attempts = 0
                self.last_connection_time = time.time()
                
                logger.info("Secure MCP connection established successfully")
                return True
            else:
                await self._cleanup_connection()
                return False
                
        except Exception as e:
            logger.error("Failed to establish secure MCP connection", error=str(e))
            await self._cleanup_connection()
            self.connection_attempts += 1
            return False

    async def disconnect(self):
        """Disconnect from MCP Server."""
        logger.info("Disconnecting from MCP Server")
        
        await self._cleanup_connection()
        self.is_connected = False
        self._session_context = None
        
        logger.info("MCP Server disconnected")

    async def _cleanup_connection(self):
        """Clean up connection resources."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def _test_connection(self) -> bool:
        """Test MCP Server connection."""
        try:
            response = await self._make_raw_request("GET", "/health")
            return response.status_code == 200
        except Exception as e:
            logger.error("MCP connection test failed", error=str(e))
            return False

    async def authenticate(self, credentials: Dict[str, str]) -> bool:
        """Authenticate with MCP Server."""
        if not self.is_connected or not self._client:
            logger.error("Cannot authenticate: not connected to MCP Server")
            return False

        try:
            # Prepare authentication request
            auth_data = {
                "method": self.security_manager.config.authentication_method.value,
                "credentials": credentials
            }

            # Make authentication request
            response = await self._make_raw_request(
                "POST", 
                "/auth", 
                json=auth_data
            )

            if response.status_code == 200:
                auth_response = response.json()
                
                # Create session context
                self._session_context = SecurityContext(
                    user_id=auth_response.get("user_id"),
                    session_id=auth_response.get("session_id"),
                    authentication_method=AuthenticationMethod(
                        self.security_manager.config.authentication_method.value
                    ),
                    permissions=auth_response.get("permissions", [])
                )
                
                logger.info("MCP Server authentication successful", 
                           user_id=self._session_context.user_id)
                return True
            else:
                self.authentication_failures += 1
                logger.error("MCP Server authentication failed", 
                           status_code=response.status_code)
                return False

        except Exception as e:
            self.authentication_failures += 1
            logger.error("MCP Server authentication error", error=str(e))
            return False

    async def send_request(self, method: str, params: Optional[Dict[str, Any]] = None) -> MCPResponse:
        """Send secure MCP request to server."""
        if not self.is_connected or not self._client:
            return MCPResponse(
                id=str(uuid.uuid4()),
                success=False,
                error=MCPError(
                    code=MCPErrorCode.CONNECTION_ERROR,
                    message="Not connected to MCP Server"
                )
            )

        request_id = str(uuid.uuid4())
        mcp_request = MCPRequest(id=request_id, method=method, params=params)
        
        logger.info("Sending secure MCP request", 
                   request_id=request_id, method=method)
        
        start_time = time.perf_counter()

        for attempt in range(self.config.retry_attempts + 1):
            try:
                # Prepare secure headers
                headers = await self._prepare_secure_headers()
                
                # Validate request security
                if not self._validate_request_security(method, params):
                    return MCPResponse(
                        id=request_id,
                        success=False,
                        error=MCPError(
                            code=MCPErrorCode.SECURITY_ERROR,
                            message="Request failed security validation"
                        )
                    )

                # Make secure request
                response = await self._client.post(
                    "/mcp",
                    json=mcp_request.dict(by_alias=True, exclude_none=True),
                    headers=headers
                )
                
                # Validate response security
                if not self._validate_response_security(response):
                    return MCPResponse(
                        id=request_id,
                        success=False,
                        error=MCPError(
                            code=MCPErrorCode.SECURITY_ERROR,
                            message="Response failed security validation"
                        )
                    )

                response.raise_for_status()
                response_data = response.json()
                mcp_response = MCPResponse(**response_data)
                
                # Verify response ID
                if mcp_response.id != request_id:
                    logger.warning("MCP response ID mismatch", 
                                 expected=request_id, received=mcp_response.id)

                # Calculate latency
                latency = time.perf_counter() - start_time
                
                if mcp_response.success:
                    self.successful_requests += 1
                else:
                    self.failed_requests += 1

                logger.info("Received secure MCP response", 
                           request_id=request_id, 
                           success=mcp_response.success, 
                           latency_ms=latency * 1000)
                
                return mcp_response

            except httpx.RequestError as e:
                logger.error("Secure MCP request failed: connection error", 
                           request_id=request_id, method=method, 
                           error=str(e), attempt=attempt + 1)
                
                self.failed_requests += 1
                
                if attempt < self.config.retry_attempts:
                    await asyncio.sleep(self.config.retry_delay * (2 ** attempt))
                    continue
                
                return MCPResponse(
                    id=request_id,
                    success=False,
                    error=MCPError(
                        code=MCPErrorCode.CONNECTION_ERROR,
                        message=f"Connection error after {attempt + 1} attempts: {e}"
                    )
                )

            except httpx.HTTPStatusError as e:
                logger.error("Secure MCP request failed: HTTP error", 
                           request_id=request_id, method=method,
                           status_code=e.response.status_code, error=str(e))
                
                self.failed_requests += 1
                
                # Handle authentication errors
                if e.response.status_code == 401:
                    self.authentication_failures += 1
                    return MCPResponse(
                        id=request_id,
                        success=False,
                        error=MCPError(
                            code=MCPErrorCode.AUTHENTICATION_ERROR,
                            message="Authentication failed"
                        )
                    )
                
                return MCPResponse(
                    id=request_id,
                    success=False,
                    error=MCPError(
                        code=MCPErrorCode.SERVER_ERROR,
                        message=f"HTTP error: {e.response.status_code}"
                    )
                )

            except json.JSONDecodeError as e:
                logger.error("Secure MCP response failed: JSON decode error", 
                           request_id=request_id, method=method, error=str(e))
                
                self.failed_requests += 1
                
                return MCPResponse(
                    id=request_id,
                    success=False,
                    error=MCPError(
                        code=MCPErrorCode.PARSE_ERROR,
                        message=f"JSON decode error: {e}"
                    )
                )

            except Exception as e:
                logger.error("Secure MCP request failed: unexpected error", 
                           request_id=request_id, method=method, error=str(e))
                
                self.failed_requests += 1
                
                return MCPResponse(
                    id=request_id,
                    success=False,
                    error=MCPError(
                        code=MCPErrorCode.INTERNAL_ERROR,
                        message=f"Unexpected error: {e}"
                    )
                )

    async def _make_raw_request(
        self, 
        method: str, 
        endpoint: str, 
        **kwargs
    ) -> httpx.Response:
        """Make raw HTTP request to MCP Server."""
        if not self._client:
            raise RuntimeError("HTTP client not initialized")
        
        return await self._client.request(method, endpoint, **kwargs)

    async def _prepare_secure_headers(self) -> Dict[str, str]:
        """Prepare secure headers for MCP requests."""
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "AURA-Docker-MCP-Integration/1.0",
            "X-Request-ID": str(uuid.uuid4()),
            "X-Timestamp": str(int(time.time()))
        }

        # Add authentication headers
        if self.config.authentication_token:
            headers["Authorization"] = f"Bearer {self.config.authentication_token}"
        
        if self.security_manager.config.api_key:
            headers["X-API-Key"] = self.security_manager.config.api_key

        # Add session headers if authenticated
        if self._session_context and self._session_context.session_id:
            headers["X-Session-ID"] = self._session_context.session_id

        return headers

    def _validate_request_security(self, method: str, params: Optional[Dict[str, Any]]) -> bool:
        """Validate request security before sending."""
        
        # Check if method is allowed
        if not self._session_context:
            logger.warning("No session context for request validation")
            return False

        # Validate operation authorization
        if not self.security_manager.authorize_operation(
            self._session_context, method, "mcp_server"
        ):
            return False

        # Validate parameters for Docker operations
        if params and "docker_operation" in params:
            docker_op = params["docker_operation"]
            docker_params = params.get("docker_params", {})
            
            is_valid, error_msg = self.security_manager.validate_docker_operation(
                docker_op, docker_params
            )
            
            if not is_valid:
                logger.warning("Docker operation validation failed", 
                             operation=docker_op, error=error_msg)
                return False

        return True

    def _validate_response_security(self, response: httpx.Response) -> bool:
        """Validate response security."""
        
        # Check response headers for security indicators
        security_headers = [
            "X-Content-Type-Options",
            "X-Frame-Options",
            "X-XSS-Protection"
        ]
        
        missing_headers = [
            header for header in security_headers
            if header not in response.headers
        ]
        
        if missing_headers:
            logger.debug("Response missing security headers", 
                        missing=missing_headers)

        # Validate content type
        content_type = response.headers.get("Content-Type", "")
        if not content_type.startswith("application/json"):
            logger.warning("Unexpected response content type", 
                          content_type=content_type)
            return False

        # Check response size (prevent DoS)
        content_length = response.headers.get("Content-Length")
        if content_length and int(content_length) > 10 * 1024 * 1024:  # 10MB limit
            logger.warning("Response too large", size=content_length)
            return False

        return True

    async def health_check(self) -> Dict[str, Any]:
        """Perform secure health check."""
        
        health_info = {
            "connected": self.is_connected,
            "server_url": self.base_url,
            "authentication_method": self.security_manager.config.authentication_method.value,
            "tls_enabled": self.security_manager.config.enable_tls,
            "certificate_verification": self.security_manager.config.verify_certificates,
            "connection_attempts": self.connection_attempts,
            "last_connection_time": self.last_connection_time,
            "successful_requests": self.successful_requests,
            "failed_requests": self.failed_requests,
            "authentication_failures": self.authentication_failures
        }

        if self.is_connected:
            try:
                # Test secure connection
                response = await self.send_request("ping")
                health_info["ping_successful"] = response.success
                
                if response.success:
                    health_info["server_status"] = "healthy"
                else:
                    health_info["server_status"] = "unhealthy"
                    health_info["error"] = response.error.message if response.error else "Unknown error"
            
            except Exception as e:
                health_info["ping_successful"] = False
                health_info["server_status"] = "error"
                health_info["error"] = str(e)

        return health_info

    def get_security_metrics(self) -> Dict[str, Any]:
        """Get security-related metrics."""
        
        return {
            "total_requests": self.successful_requests + self.failed_requests,
            "successful_requests": self.successful_requests,
            "failed_requests": self.failed_requests,
            "success_rate": (
                self.successful_requests / max(1, self.successful_requests + self.failed_requests)
            ),
            "authentication_failures": self.authentication_failures,
            "connection_attempts": self.connection_attempts,
            "is_authenticated": self._session_context is not None,
            "session_valid": (
                self._session_context is not None and 
                self._session_context.session_id is not None
            ),
            "tls_enabled": self.security_manager.config.enable_tls,
            "certificate_verification": self.security_manager.config.verify_certificates
        }

    async def close(self):
        """Close secure MCP client."""
        logger.info("Closing secure MCP client")
        
        await self.disconnect()
        
        logger.info("Secure MCP client closed")