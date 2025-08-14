"""LLM service integration for intelligent Docker operations."""

import asyncio
import json
import structlog
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum

from .llm_client import LLMClient
from ..models.container import ContainerInfo, ContainerStatus, AuraServiceType
from ..config import Settings

logger = structlog.get_logger(__name__)


class AnalysisType(str, Enum):
    """Types of container analysis."""
    HEALTH_CHECK = "health_check"
    PERFORMANCE_ANALYSIS = "performance_analysis"
    OPTIMIZATION_SUGGESTIONS = "optimization_suggestions"
    TROUBLESHOOTING = "troubleshooting"
    LOG_ANALYSIS = "log_analysis"
    COMMAND_GENERATION = "command_generation"


@dataclass
class ContainerAnalysis:
    """Container analysis result."""
    analysis_id: str
    analysis_type: AnalysisType
    container_id: str
    container_name: str
    timestamp: datetime
    analysis_result: str
    confidence_score: float
    recommendations: List[str]
    metadata: Dict[str, Any]


class LLMIntegration:
    """Integrates Docker container operations with AURA's LLM service for intelligent operations."""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.llm_client = LLMClient(settings)
        self._analysis_cache: Dict[str, ContainerAnalysis] = {}
        self._cache_lock = asyncio.Lock()
        
    async def initialize(self) -> None:
        """Initialize the LLM integration."""
        logger.info("Initializing LLM integration")
        
        # Test LLM connectivity
        try:
            test_response = await self.llm_client.chat_completion([
                {"role": "user", "content": "Hello, are you ready to help with Docker container analysis?"}
            ])
            
            if test_response:
                logger.info("LLM integration initialized successfully")
            else:
                logger.warning("LLM integration initialized but test failed")
                
        except Exception as e:
            logger.error("Failed to initialize LLM integration", error=str(e), exc_info=True)
    
    async def analyze_container_health(self, container: ContainerInfo) -> Optional[ContainerAnalysis]:
        """Analyze container health using LLM."""
        try:
            analysis_id = f"health_{container.id}_{datetime.utcnow().timestamp()}"
            
            # Prepare container data for analysis
            container_data = self._prepare_container_data(container)
            
            # Get LLM analysis
            analysis_result = await self.llm_client.analyze_container_data(container_data)
            
            if not analysis_result:
                logger.error("Failed to get LLM analysis for container health", 
                           container_id=container.id)
                return None
            
            # Extract recommendations from analysis
            recommendations = self._extract_recommendations(analysis_result)
            
            # Calculate confidence score based on container status and resource usage
            confidence_score = self._calculate_health_confidence(container)
            
            analysis = ContainerAnalysis(
                analysis_id=analysis_id,
                analysis_type=AnalysisType.HEALTH_CHECK,
                container_id=container.id,
                container_name=container.name,
                timestamp=datetime.utcnow(),
                analysis_result=analysis_result,
                confidence_score=confidence_score,
                recommendations=recommendations,
                metadata={
                    "container_status": container.status.value,
                    "is_aura_service": container.is_aura_service,
                    "service_type": container.service_type.value if container.service_type else None,
                    "resource_usage": self._get_resource_usage_summary(container)
                }
            )
            
            # Cache the analysis
            async with self._cache_lock:
                self._analysis_cache[analysis_id] = analysis
            
            logger.info("Container health analysis completed", 
                       container_id=container.id, confidence_score=confidence_score)
            return analysis
            
        except Exception as e:
            logger.error("Error analyzing container health", 
                        container_id=container.id, error=str(e), exc_info=True)
            return None
    
    async def analyze_container_performance(self, containers: List[ContainerInfo]) -> Optional[ContainerAnalysis]:
        """Analyze container performance patterns using LLM."""
        try:
            analysis_id = f"performance_{datetime.utcnow().timestamp()}"
            
            # Prepare containers data for analysis
            containers_data = [self._prepare_container_data(c) for c in containers]
            
            # Get LLM performance analysis
            analysis_result = await self.llm_client.suggest_container_optimizations(containers_data)
            
            if not analysis_result:
                logger.error("Failed to get LLM performance analysis")
                return None
            
            # Extract recommendations
            recommendations = self._extract_recommendations(analysis_result)
            
            # Calculate confidence based on data quality
            confidence_score = self._calculate_performance_confidence(containers)
            
            analysis = ContainerAnalysis(
                analysis_id=analysis_id,
                analysis_type=AnalysisType.PERFORMANCE_ANALYSIS,
                container_id="multiple",
                container_name="system_wide",
                timestamp=datetime.utcnow(),
                analysis_result=analysis_result,
                confidence_score=confidence_score,
                recommendations=recommendations,
                metadata={
                    "containers_analyzed": len(containers),
                    "aura_services_count": len([c for c in containers if c.is_aura_service]),
                    "running_containers": len([c for c in containers if c.status == ContainerStatus.RUNNING]),
                    "total_cpu_usage": sum(c.resource_usage.cpu_percent for c in containers if c.resource_usage),
                    "total_memory_usage": sum(c.resource_usage.memory_usage for c in containers if c.resource_usage)
                }
            )
            
            # Cache the analysis
            async with self._cache_lock:
                self._analysis_cache[analysis_id] = analysis
            
            logger.info("Container performance analysis completed", 
                       containers_count=len(containers), confidence_score=confidence_score)
            return analysis
            
        except Exception as e:
            logger.error("Error analyzing container performance", error=str(e), exc_info=True)
            return None
    
    async def generate_docker_command(self, natural_request: str, 
                                    container_context: Optional[ContainerInfo] = None) -> Optional[str]:
        """Generate Docker commands from natural language requests."""
        try:
            context_data = None
            if container_context:
                context_data = self._prepare_container_data(container_context)
            
            command_response = await self.llm_client.generate_docker_command(
                natural_request, context_data
            )
            
            if command_response:
                logger.info("Docker command generated", 
                           request=natural_request, 
                           container_context=container_context.name if container_context else None)
            
            return command_response
            
        except Exception as e:
            logger.error("Error generating Docker command", 
                        request=natural_request, error=str(e), exc_info=True)
            return None
    
    async def analyze_container_logs(self, container: ContainerInfo, logs: str) -> Optional[ContainerAnalysis]:
        """Analyze container logs using LLM."""
        try:
            analysis_id = f"logs_{container.id}_{datetime.utcnow().timestamp()}"
            
            # Get LLM log analysis
            analysis_result = await self.llm_client.explain_container_logs(
                logs, 
                container.name,
                container.service_type.value if container.service_type else None
            )
            
            if not analysis_result:
                logger.error("Failed to get LLM log analysis", container_id=container.id)
                return None
            
            # Extract recommendations
            recommendations = self._extract_recommendations(analysis_result)
            
            # Calculate confidence based on log content
            confidence_score = self._calculate_log_confidence(logs)
            
            analysis = ContainerAnalysis(
                analysis_id=analysis_id,
                analysis_type=AnalysisType.LOG_ANALYSIS,
                container_id=container.id,
                container_name=container.name,
                timestamp=datetime.utcnow(),
                analysis_result=analysis_result,
                confidence_score=confidence_score,
                recommendations=recommendations,
                metadata={
                    "log_length": len(logs),
                    "service_type": container.service_type.value if container.service_type else None,
                    "container_status": container.status.value,
                    "log_patterns": self._detect_log_patterns(logs)
                }
            )
            
            # Cache the analysis
            async with self._cache_lock:
                self._analysis_cache[analysis_id] = analysis
            
            logger.info("Container log analysis completed", 
                       container_id=container.id, confidence_score=confidence_score)
            return analysis
            
        except Exception as e:
            logger.error("Error analyzing container logs", 
                        container_id=container.id, error=str(e), exc_info=True)
            return None
    
    async def generate_troubleshooting_steps(self, problem_description: str, 
                                           container: Optional[ContainerInfo] = None) -> Optional[str]:
        """Generate troubleshooting steps for container issues."""
        try:
            context_data = None
            if container:
                context_data = self._prepare_container_data(container)
            
            troubleshooting_steps = await self.llm_client.generate_troubleshooting_steps(
                problem_description, context_data
            )
            
            if troubleshooting_steps:
                logger.info("Troubleshooting steps generated", 
                           problem=problem_description,
                           container=container.name if container else None)
            
            return troubleshooting_steps
            
        except Exception as e:
            logger.error("Error generating troubleshooting steps", 
                        problem=problem_description, error=str(e), exc_info=True)
            return None
    
    async def suggest_container_optimizations(self, containers: List[ContainerInfo]) -> Optional[str]:
        """Suggest optimizations for container configuration."""
        try:
            containers_data = [self._prepare_container_data(c) for c in containers]
            
            optimization_suggestions = await self.llm_client.suggest_container_optimizations(containers_data)
            
            if optimization_suggestions:
                logger.info("Container optimization suggestions generated", 
                           containers_count=len(containers))
            
            return optimization_suggestions
            
        except Exception as e:
            logger.error("Error generating optimization suggestions", error=str(e), exc_info=True)
            return None
    
    async def analyze_aura_service_health(self, aura_services: List[ContainerInfo]) -> Optional[ContainerAnalysis]:
        """Analyze AURA service health and interactions."""
        try:
            analysis_id = f"aura_health_{datetime.utcnow().timestamp()}"
            
            # Create AURA-specific analysis prompt
            system_prompt = """You are an AURA system health analyst. Analyze the health and interactions of AURA microservices.
Focus on:
1. Service availability and status
2. Resource usage patterns across services
3. Service dependencies and communication
4. Potential bottlenecks or issues
5. Recommendations for improving system reliability

Consider the AURA architecture with services like LLM, Speech, Memory, Knowledge, Search, Avatar, and Web services."""

            # Prepare service data
            services_summary = self._create_aura_services_summary(aura_services)
            
            user_prompt = f"""Analyze the health of these AURA services:

{services_summary}

Provide insights about system health, service interactions, and recommendations for improvement."""

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]
            
            analysis_result = await self.llm_client.chat_completion(messages, temperature=0.3, max_tokens=2000)
            
            if not analysis_result:
                logger.error("Failed to get AURA service health analysis")
                return None
            
            # Extract recommendations
            recommendations = self._extract_recommendations(analysis_result)
            
            # Calculate confidence based on service status
            confidence_score = self._calculate_aura_health_confidence(aura_services)
            
            analysis = ContainerAnalysis(
                analysis_id=analysis_id,
                analysis_type=AnalysisType.HEALTH_CHECK,
                container_id="aura_system",
                container_name="aura_services",
                timestamp=datetime.utcnow(),
                analysis_result=analysis_result,
                confidence_score=confidence_score,
                recommendations=recommendations,
                metadata={
                    "aura_services_count": len(aura_services),
                    "running_services": len([s for s in aura_services if s.status == ContainerStatus.RUNNING]),
                    "service_types": [s.service_type.value for s in aura_services if s.service_type],
                    "total_cpu": sum(s.resource_usage.cpu_percent for s in aura_services if s.resource_usage),
                    "total_memory": sum(s.resource_usage.memory_usage for s in aura_services if s.resource_usage)
                }
            )
            
            # Cache the analysis
            async with self._cache_lock:
                self._analysis_cache[analysis_id] = analysis
            
            logger.info("AURA service health analysis completed", 
                       services_count=len(aura_services), confidence_score=confidence_score)
            return analysis
            
        except Exception as e:
            logger.error("Error analyzing AURA service health", error=str(e), exc_info=True)
            return None
    
    def _prepare_container_data(self, container: ContainerInfo) -> Dict[str, Any]:
        """Prepare container data for LLM analysis."""
        return {
            "id": container.id,
            "name": container.name,
            "image": container.image,
            "status": container.status.value,
            "state": container.state,
            "is_aura_service": container.is_aura_service,
            "service_type": container.service_type.value if container.service_type else None,
            "created_at": container.created_at.isoformat(),
            "started_at": container.started_at.isoformat() if container.started_at else None,
            "ports": [{"container_port": p.container_port, "host_port": p.host_port} for p in container.ports],
            "networks": [{"name": n.name, "ip_address": n.ip_address} for n in container.networks],
            "volumes": [{"source": v.source, "destination": v.destination} for v in container.volumes],
            "resource_usage": {
                "cpu_percent": container.resource_usage.cpu_percent if container.resource_usage else 0,
                "memory_usage": container.resource_usage.memory_usage if container.resource_usage else 0,
                "memory_percent": container.resource_usage.memory_percent if container.resource_usage else 0,
                "network_io": {
                    "rx_bytes": container.resource_usage.network_io.rx_bytes if container.resource_usage else 0,
                    "tx_bytes": container.resource_usage.network_io.tx_bytes if container.resource_usage else 0
                } if container.resource_usage else {},
                "disk_io": {
                    "read_bytes": container.resource_usage.disk_io.read_bytes if container.resource_usage else 0,
                    "write_bytes": container.resource_usage.disk_io.write_bytes if container.resource_usage else 0
                } if container.resource_usage else {}
            },
            "labels": container.labels,
            "environment_vars_count": len(container.environment)
        }
    
    def _extract_recommendations(self, analysis_text: str) -> List[str]:
        """Extract recommendations from LLM analysis text."""
        recommendations = []
        
        # Look for common recommendation patterns
        lines = analysis_text.split('\n')
        in_recommendations = False
        
        for line in lines:
            line = line.strip()
            
            # Check for recommendation section headers
            if any(keyword in line.lower() for keyword in ['recommendation', 'suggest', 'should', 'consider']):
                in_recommendations = True
                if line.startswith('-') or line.startswith('•') or line.startswith('*'):
                    recommendations.append(line[1:].strip())
                elif ':' in line and not line.endswith(':'):
                    recommendations.append(line.split(':', 1)[1].strip())
                continue
            
            # Extract bullet points and numbered items
            if in_recommendations and (line.startswith('-') or line.startswith('•') or line.startswith('*')):
                recommendations.append(line[1:].strip())
            elif line and line[0].isdigit() and '.' in line:
                recommendations.append(line.split('.', 1)[1].strip())
        
        # If no structured recommendations found, look for sentences with action words
        if not recommendations:
            action_words = ['should', 'consider', 'recommend', 'suggest', 'need to', 'must', 'ought to']
            sentences = analysis_text.replace('\n', ' ').split('.')
            
            for sentence in sentences:
                sentence = sentence.strip()
                if any(word in sentence.lower() for word in action_words) and len(sentence) > 20:
                    recommendations.append(sentence)
        
        return recommendations[:10]  # Limit to top 10 recommendations
    
    def _calculate_health_confidence(self, container: ContainerInfo) -> float:
        """Calculate confidence score for health analysis."""
        confidence = 0.5  # Base confidence
        
        # Status-based confidence
        if container.status == ContainerStatus.RUNNING:
            confidence += 0.3
        elif container.status in [ContainerStatus.STOPPED, ContainerStatus.EXITED]:
            confidence += 0.1
        
        # Resource usage availability
        if container.resource_usage:
            confidence += 0.2
            
            # Stable resource usage indicates good health
            if 0 < container.resource_usage.cpu_percent < 80:
                confidence += 0.1
            if 0 < container.resource_usage.memory_percent < 85:
                confidence += 0.1
        
        # AURA service gets higher confidence
        if container.is_aura_service:
            confidence += 0.1
        
        return min(confidence, 1.0)
    
    def _calculate_performance_confidence(self, containers: List[ContainerInfo]) -> float:
        """Calculate confidence score for performance analysis."""
        if not containers:
            return 0.0
        
        confidence = 0.4  # Base confidence
        
        # More containers = better analysis
        confidence += min(len(containers) * 0.05, 0.3)
        
        # Resource data availability
        containers_with_metrics = [c for c in containers if c.resource_usage]
        if containers_with_metrics:
            confidence += 0.3 * (len(containers_with_metrics) / len(containers))
        
        return min(confidence, 1.0)
    
    def _calculate_log_confidence(self, logs: str) -> float:
        """Calculate confidence score for log analysis."""
        confidence = 0.3  # Base confidence
        
        # Log length affects confidence
        if len(logs) > 1000:
            confidence += 0.3
        elif len(logs) > 100:
            confidence += 0.2
        
        # Structured logs get higher confidence
        if any(pattern in logs for pattern in ['INFO', 'ERROR', 'WARN', 'DEBUG']):
            confidence += 0.2
        
        # Timestamps indicate structured logging
        if any(pattern in logs for pattern in ['2024', '2025', 'T', 'Z']):
            confidence += 0.1
        
        return min(confidence, 1.0)
    
    def _calculate_aura_health_confidence(self, aura_services: List[ContainerInfo]) -> float:
        """Calculate confidence score for AURA service health analysis."""
        if not aura_services:
            return 0.0
        
        confidence = 0.5  # Base confidence
        
        # All core services present
        service_types = {s.service_type for s in aura_services if s.service_type}
        core_services = {AuraServiceType.LLM, AuraServiceType.MEMORY, AuraServiceType.KNOWLEDGE, AuraServiceType.WEB}
        
        if core_services.issubset(service_types):
            confidence += 0.3
        
        # Running services
        running_count = len([s for s in aura_services if s.status == ContainerStatus.RUNNING])
        confidence += 0.2 * (running_count / len(aura_services))
        
        return min(confidence, 1.0)
    
    def _get_resource_usage_summary(self, container: ContainerInfo) -> Dict[str, Any]:
        """Get resource usage summary for metadata."""
        if not container.resource_usage:
            return {}
        
        return {
            "cpu_percent": container.resource_usage.cpu_percent,
            "memory_percent": container.resource_usage.memory_percent,
            "memory_usage_mb": container.resource_usage.memory_usage / (1024 * 1024),
            "network_rx_mb": container.resource_usage.network_io.rx_bytes / (1024 * 1024),
            "network_tx_mb": container.resource_usage.network_io.tx_bytes / (1024 * 1024)
        }
    
    def _detect_log_patterns(self, logs: str) -> List[str]:
        """Detect patterns in logs."""
        patterns = []
        
        # Error patterns
        if 'error' in logs.lower():
            patterns.append("errors_detected")
        if 'exception' in logs.lower():
            patterns.append("exceptions_detected")
        if 'failed' in logs.lower():
            patterns.append("failures_detected")
        
        # Performance patterns
        if any(word in logs.lower() for word in ['slow', 'timeout', 'latency']):
            patterns.append("performance_issues")
        
        # Service patterns
        if any(word in logs.lower() for word in ['grpc', 'http', 'api']):
            patterns.append("service_communication")
        
        return patterns
    
    def _create_aura_services_summary(self, aura_services: List[ContainerInfo]) -> str:
        """Create a summary of AURA services for analysis."""
        summary = []
        
        summary.append(f"AURA Services Analysis ({len(aura_services)} services)")
        summary.append("=" * 50)
        
        for service in aura_services:
            service_type = service.service_type.value if service.service_type else "unknown"
            status = service.status.value
            
            resource_info = ""
            if service.resource_usage:
                cpu = service.resource_usage.cpu_percent
                mem = service.resource_usage.memory_percent
                resource_info = f" | CPU: {cpu:.1f}% | Memory: {mem:.1f}%"
            
            summary.append(f"{service_type.upper()}: {service.name} [{status}]{resource_info}")
            
            # Add network and port info
            if service.networks:
                networks = ", ".join([net.name for net in service.networks])
                summary.append(f"  Networks: {networks}")
            
            if service.ports:
                ports = ", ".join([f"{p.container_port}:{p.host_port}" for p in service.ports])
                summary.append(f"  Ports: {ports}")
            
            summary.append("")
        
        return "\n".join(summary)
    
    async def get_cached_analysis(self, analysis_id: str) -> Optional[ContainerAnalysis]:
        """Get cached analysis result."""
        async with self._cache_lock:
            return self._analysis_cache.get(analysis_id)
    
    async def get_recent_analyses(self, container_id: Optional[str] = None, 
                                 analysis_type: Optional[AnalysisType] = None,
                                 limit: int = 10) -> List[ContainerAnalysis]:
        """Get recent analyses with optional filtering."""
        async with self._cache_lock:
            analyses = list(self._analysis_cache.values())
        
        # Filter by container_id
        if container_id:
            analyses = [a for a in analyses if a.container_id == container_id]
        
        # Filter by analysis_type
        if analysis_type:
            analyses = [a for a in analyses if a.analysis_type == analysis_type]
        
        # Sort by timestamp (most recent first) and limit
        analyses.sort(key=lambda x: x.timestamp, reverse=True)
        return analyses[:limit]
    
    async def close(self) -> None:
        """Close the LLM integration."""
        await self.llm_client.close()
        logger.info("LLM integration closed")