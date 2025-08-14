
import asyncio
import json
import time
import uuid
from typing import Dict, Any, Optional

import httpx
import structlog

from config import Settings
from models.mcp import MCPRequest, MCPResponse, MCPError, MCPErrorCode, MCPConnectionConfig

logger = structlog.get_logger(__name__)

class MCPClient:
    """Handles communication with the Docker Desktop MCP Server."""

    def __init__(self, settings: Settings, service_manager: Any):
        self.settings = settings
        self.mcp_config: MCPConnectionConfig = settings.mcp
        self.base_url = self.mcp_config.server_url
        self._client: Optional[httpx.AsyncClient] = None
        self.service_manager = service_manager # Store ServiceManager for metrics

    async def _get_client(self) -> httpx.AsyncClient:
        """Returns an initialized httpx.AsyncClient instance."""
        if self._client is None:
            self._client = httpx.AsyncClient(base_url=self.base_url, timeout=self.mcp_config.timeout)
        return self._client

    async def send_request(self, method: str, params: Optional[Dict[str, Any]] = None) -> MCPResponse:
        """Sends an MCP request to the server and awaits a response."""
        request_id = str(uuid.uuid4())
        mcp_request = MCPRequest(id=request_id, method=method, params=params)
        
        logger.info("Sending MCP request", request_id=request_id, method=method, params=params)
        self.service_manager._mcp_requests_total += 1 # Increment total MCP requests
        start_time = time.perf_counter() # Start latency measurement

        for attempt in range(self.mcp_config.retry_attempts + 1):
            try:
                client = await self._get_client()
                response = await client.post(
                    "/mcp", # Assuming a /mcp endpoint for requests
                    json=mcp_request.dict(by_alias=True, exclude_none=True),
                    headers={'Authorization': f'Bearer {self.mcp_config.authentication_token}'} if self.mcp_config.authentication_token else None
                )
                response.raise_for_status() # Raise an exception for 4xx/5xx responses
                
                response_data = response.json()
                mcp_response = MCPResponse(**response_data)
                
                if mcp_response.id != request_id:
                    logger.warning("Received MCP response with mismatched ID", expected_id=request_id, received_id=mcp_response.id)

                # Calculate latency
                latency = time.perf_counter() - start_time
                
                logger.info("Received MCP response", request_id=request_id, success=mcp_response.success, latency_ms=latency*1000)
                
                # Update legacy metrics
                self.service_manager._mcp_request_latency_sum += latency
                
                # Update performance monitor
                if hasattr(self.service_manager, 'performance_monitor') and self.service_manager.performance_monitor:
                    self.service_manager.performance_monitor.record_mcp_request(method, mcp_response.success, latency)
                
                return mcp_response

            except httpx.RequestError as e:
                logger.error("MCP request failed: connection error", request_id=request_id, method=method, error=str(e), exc_info=True, attempt=attempt + 1)
                self.service_manager._requests_failed += 1 # Increment failed requests
                
                # Record error in performance monitor
                if hasattr(self.service_manager, 'performance_monitor') and self.service_manager.performance_monitor:
                    self.service_manager.performance_monitor.record_error('mcp_connection_error', str(e), {'method': method, 'attempt': attempt + 1})
                
                if attempt < self.mcp_config.retry_attempts:
                    await asyncio.sleep(self.mcp_config.retry_delay * (2 ** attempt)) # Exponential backoff
                    continue
                
                # Record final failure in performance monitor
                latency = time.perf_counter() - start_time
                if hasattr(self.service_manager, 'performance_monitor') and self.service_manager.performance_monitor:
                    self.service_manager.performance_monitor.record_mcp_request(method, False, latency)
                
                return MCPResponse(
                    id=request_id,
                    success=False,
                    error=MCPError(code=MCPErrorCode.CONNECTION_ERROR, message=f"Connection error after {attempt + 1} attempts: {e}")
                )
            except httpx.HTTPStatusError as e:
                logger.error("MCP request failed: HTTP error", request_id=request_id, method=method, status_code=e.response.status_code, error=str(e), exc_info=True)
                self.service_manager._requests_failed += 1 # Increment failed requests
                
                # Record error in performance monitor
                latency = time.perf_counter() - start_time
                if hasattr(self.service_manager, 'performance_monitor') and self.service_manager.performance_monitor:
                    self.service_manager.performance_monitor.record_mcp_request(method, False, latency)
                    self.service_manager.performance_monitor.record_error('mcp_http_error', f"HTTP {e.response.status_code}", {'method': method, 'status_code': e.response.status_code})
                
                return MCPResponse(
                    id=request_id,
                    success=False,
                    error=MCPError(code=MCPErrorCode.SERVER_ERROR, message=f"HTTP error: {e.response.status_code} - {e.response.text}")
                )
            except json.JSONDecodeError as e:
                logger.error("MCP response failed: JSON decode error", request_id=request_id, method=method, error=str(e), exc_info=True)
                self.service_manager._requests_failed += 1 # Increment failed requests
                
                # Record error in performance monitor
                latency = time.perf_counter() - start_time
                if hasattr(self.service_manager, 'performance_monitor') and self.service_manager.performance_monitor:
                    self.service_manager.performance_monitor.record_mcp_request(method, False, latency)
                    self.service_manager.performance_monitor.record_error('mcp_json_error', str(e), {'method': method})
                
                return MCPResponse(
                    id=request_id,
                    success=False,
                    error=MCPError(code=MCPErrorCode.PARSE_ERROR, message=f"JSON decode error: {e}")
                )
            except Exception as e:
                logger.error("MCP request failed: unexpected error", request_id=request_id, method=method, error=str(e), exc_info=True)
                self.service_manager._requests_failed += 1 # Increment failed requests
                
                # Record error in performance monitor
                latency = time.perf_counter() - start_time
                if hasattr(self.service_manager, 'performance_monitor') and self.service_manager.performance_monitor:
                    self.service_manager.performance_monitor.record_mcp_request(method, False, latency)
                    self.service_manager.performance_monitor.record_error('mcp_unexpected_error', str(e), {'method': method})
                
                return MCPResponse(
                    id=request_id,
                    success=False,
                    error=MCPError(code=MCPErrorCode.INTERNAL_ERROR, message=f"Unexpected error: {e}")
                )

    async def close(self):
        """Closes the underlying HTTP client session."""
        if self._client:
            await self._client.aclose()
            self._client = None
            logger.info("MCPClient HTTP client closed.")
