"""LLM service client for Docker MCP Integration."""

import grpc
import asyncio
import structlog
from typing import Dict, Any, Optional, List

import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'protos')))
import llm_pb2
import llm_pb2_grpc

from ..config import Settings

logger = structlog.get_logger(__name__)


class LLMClient:
    """gRPC client for the AURA LLM Service."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.llm_service_address = settings.aura_llm_service_address  # e.g., llm_service:50051
        self._channel: Optional[grpc.aio.Channel] = None
        self._stub: Optional[llm_pb2_grpc.LLMServiceStub] = None

    async def _get_stub(self) -> llm_pb2_grpc.LLMServiceStub:
        """Returns an initialized gRPC stub."""
        if self._stub is None:
            self._channel = grpc.aio.insecure_channel(self.llm_service_address)
            self._stub = llm_pb2_grpc.LLMServiceStub(self._channel)
            logger.info("LLMClient: gRPC channel and stub initialized", address=self.llm_service_address)
        return self._stub

    async def chat_completion(self, messages: List[Dict[str, str]], model: str = "default", 
                             temperature: float = 0.7, max_tokens: int = 1000) -> Optional[str]:
        """Get chat completion from LLM service."""
        stub = await self._get_stub()
        try:
            # Convert messages to protobuf format
            pb_messages = []
            for msg in messages:
                pb_message = llm_pb2.Message(
                    role=msg.get("role", "user"),
                    content=msg.get("content", "")
                )
                pb_messages.append(pb_message)
            
            request = llm_pb2.ChatCompletionRequest(
                messages=pb_messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=False
            )
            
            response = await stub.ChatCompletion(request)
            
            if response.choices and len(response.choices) > 0:
                choice = response.choices[0]
                content = choice.message.content
                logger.info("LLMClient: ChatCompletion response received", 
                           model=model, response_length=len(content))
                return content
            else:
                logger.warning("LLMClient: No choices in ChatCompletion response")
                return None
                
        except grpc.aio.AioRpcError as e:
            logger.error("LLMClient: ChatCompletion failed", 
                        model=model, error=str(e), exc_info=True)
            return None
        except Exception as e:
            logger.error("LLMClient: Unexpected error in ChatCompletion", 
                        model=model, error=str(e), exc_info=True)
            return None

    async def analyze_container_data(self, container_data: Dict[str, Any]) -> Optional[str]:
        """Analyze container data and provide insights."""
        system_prompt = """You are an expert Docker container analyst. Analyze the provided container information and provide insights about:
1. Container health and status
2. Resource usage patterns
3. Potential issues or optimizations
4. Service dependencies and relationships
5. Recommendations for improvement

Provide a clear, structured analysis that would be helpful for system administrators and developers."""

        user_prompt = f"""Please analyze this Docker container information:

{self._format_container_data(container_data)}

Provide insights and recommendations based on this data."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        return await self.chat_completion(messages, temperature=0.3, max_tokens=1500)

    async def generate_docker_command(self, natural_language_request: str, 
                                    container_context: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """Generate Docker commands from natural language requests."""
        system_prompt = """You are a Docker command expert. Convert natural language requests into proper Docker commands.
Always provide safe, well-formed Docker commands. If a request is unclear or potentially dangerous, ask for clarification.
Focus on container management operations like start, stop, restart, logs, stats, inspect, etc.

Format your response as:
COMMAND: <docker command>
EXPLANATION: <brief explanation of what the command does>
SAFETY: <any safety considerations>"""

        context_info = ""
        if container_context:
            context_info = f"\nContainer context:\n{self._format_container_data(container_context)}\n"

        user_prompt = f"""Convert this request to a Docker command: {natural_language_request}{context_info}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        return await self.chat_completion(messages, temperature=0.2, max_tokens=800)

    async def suggest_container_optimizations(self, containers: List[Dict[str, Any]]) -> Optional[str]:
        """Suggest optimizations for container configuration and resource usage."""
        system_prompt = """You are a Docker optimization expert. Analyze container configurations and resource usage to suggest improvements.
Focus on:
1. Resource allocation optimization
2. Container configuration improvements
3. Performance tuning recommendations
4. Security best practices
5. Scaling suggestions

Provide practical, actionable recommendations."""

        containers_summary = self._create_containers_summary(containers)
        
        user_prompt = f"""Analyze these containers and suggest optimizations:

{containers_summary}

Provide specific recommendations for improving performance, resource usage, and configuration."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        return await self.chat_completion(messages, temperature=0.4, max_tokens=2000)

    async def explain_container_logs(self, logs: str, container_name: str, 
                                   service_type: Optional[str] = None) -> Optional[str]:
        """Explain container logs and identify potential issues."""
        system_prompt = """You are a log analysis expert. Analyze container logs to:
1. Identify errors, warnings, and important events
2. Explain what the logs indicate about container health
3. Suggest troubleshooting steps for any issues found
4. Highlight patterns that might indicate problems

Provide clear explanations that help developers understand what's happening."""

        service_context = f" (AURA {service_type} service)" if service_type else ""
        
        user_prompt = f"""Analyze these logs from container '{container_name}'{service_context}:

{logs}

Explain what these logs indicate and identify any issues or important patterns."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        return await self.chat_completion(messages, temperature=0.3, max_tokens=1200)

    async def generate_troubleshooting_steps(self, problem_description: str, 
                                           container_context: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """Generate troubleshooting steps for container issues."""
        system_prompt = """You are a Docker troubleshooting expert. Provide step-by-step troubleshooting guidance for container issues.
Include:
1. Diagnostic commands to gather information
2. Common causes and solutions
3. Preventive measures
4. When to escalate or seek additional help

Make the steps clear and actionable."""

        context_info = ""
        if container_context:
            context_info = f"\nContainer context:\n{self._format_container_data(container_context)}\n"

        user_prompt = f"""Provide troubleshooting steps for this issue: {problem_description}{context_info}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        return await self.chat_completion(messages, temperature=0.3, max_tokens=1500)

    def _format_container_data(self, container_data: Dict[str, Any]) -> str:
        """Format container data for LLM analysis."""
        formatted = []
        
        # Basic info
        formatted.append(f"Container: {container_data.get('name', 'unknown')}")
        formatted.append(f"ID: {container_data.get('id', 'unknown')}")
        formatted.append(f"Image: {container_data.get('image', 'unknown')}")
        formatted.append(f"Status: {container_data.get('status', 'unknown')}")
        
        # Service info
        if container_data.get('is_aura_service'):
            formatted.append(f"AURA Service Type: {container_data.get('service_type', 'unknown')}")
        
        # Resource usage
        if 'resource_usage' in container_data and container_data['resource_usage']:
            usage = container_data['resource_usage']
            formatted.append(f"CPU Usage: {usage.get('cpu_percent', 0):.2f}%")
            formatted.append(f"Memory Usage: {usage.get('memory_usage', 0):,} bytes ({usage.get('memory_percent', 0):.2f}%)")
        
        # Networks and ports
        if 'networks' in container_data:
            networks = [net.get('name', 'unknown') for net in container_data['networks']]
            formatted.append(f"Networks: {', '.join(networks)}")
        
        if 'ports' in container_data:
            ports = [f"{p.get('container_port')}:{p.get('host_port')}" for p in container_data['ports']]
            formatted.append(f"Ports: {', '.join(ports)}")
        
        # Timestamps
        if 'created_at' in container_data:
            formatted.append(f"Created: {container_data['created_at']}")
        if 'started_at' in container_data:
            formatted.append(f"Started: {container_data['started_at']}")
        
        return "\n".join(formatted)

    def _create_containers_summary(self, containers: List[Dict[str, Any]]) -> str:
        """Create a summary of multiple containers for analysis."""
        summary = []
        
        total_containers = len(containers)
        aura_services = [c for c in containers if c.get('is_aura_service', False)]
        running_containers = [c for c in containers if c.get('status') == 'running']
        
        summary.append(f"Total Containers: {total_containers}")
        summary.append(f"AURA Services: {len(aura_services)}")
        summary.append(f"Running Containers: {len(running_containers)}")
        summary.append("")
        
        # Service breakdown
        if aura_services:
            summary.append("AURA Services:")
            for service in aura_services:
                service_type = service.get('service_type', 'unknown')
                status = service.get('status', 'unknown')
                name = service.get('name', 'unknown')
                
                resource_info = ""
                if 'resource_usage' in service and service['resource_usage']:
                    usage = service['resource_usage']
                    cpu = usage.get('cpu_percent', 0)
                    mem = usage.get('memory_percent', 0)
                    resource_info = f" (CPU: {cpu:.1f}%, Mem: {mem:.1f}%)"
                
                summary.append(f"  - {service_type}: {name} [{status}]{resource_info}")
            summary.append("")
        
        # Resource usage summary
        if containers:
            total_cpu = sum(c.get('resource_usage', {}).get('cpu_percent', 0) for c in containers if c.get('resource_usage'))
            avg_cpu = total_cpu / len(containers) if containers else 0
            
            total_memory = sum(c.get('resource_usage', {}).get('memory_usage', 0) for c in containers if c.get('resource_usage'))
            
            summary.append(f"Resource Usage Summary:")
            summary.append(f"  - Average CPU: {avg_cpu:.2f}%")
            summary.append(f"  - Total Memory: {total_memory:,} bytes")
        
        return "\n".join(summary)

    async def close(self):
        """Close the gRPC channel."""
        if self._channel:
            await self._channel.close()
            self._channel = None
            self._stub = None
            logger.info("LLMClient: gRPC channel closed.")