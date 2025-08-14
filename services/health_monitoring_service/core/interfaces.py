"""
Core interfaces for the health monitoring system.

Defines the standardized interfaces that all health monitoring components
must implement to ensure consistency and interoperability.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any, Union
import asyncio


class ServiceStatusEnum(Enum):
    """Service health status enumeration."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILED = "failed"
    RECOVERING = "recovering"
    UNKNOWN = "unknown"


class FailureTypeEnum(Enum):
    """Types of service failures."""
    TRANSIENT = "transient"
    RESOURCE = "resource"
    CONFIGURATION = "configuration"
    INFRASTRUCTURE = "infrastructure"
    DISTRIBUTED = "distributed"
    PERFORMANCE_DEGRADATION = "performance_degradation"
    PREDICTED_FAILURE = "predicted_failure"


class NodeTypeEnum(Enum):
    """Types of AURA nodes in distributed setup."""
    PRIMARY = "primary"
    SECONDARY = "secondary"
    CLIENT = "client"
    EDGE = "edge"


class RecoveryStrategyEnum(Enum):
    """Available recovery strategies."""
    RESTART = "restart"
    SCALE = "scale"
    MIGRATE = "migrate"
    FAILOVER = "failover"
    DEGRADE = "degrade"


@dataclass
class HealthStatus:
    """Health status information for a service."""
    service_name: str
    status: ServiceStatusEnum
    last_check: datetime
    response_time: float
    error_details: Optional[str] = None
    metrics: Dict[str, Any] = None
    recovery_attempts: int = 0
    distributed_nodes: List[str] = None
    
    def __post_init__(self):
        if self.metrics is None:
            self.metrics = {}
        if self.distributed_nodes is None:
            self.distributed_nodes = []


@dataclass
class FailureContext:
    """Context information about a service failure."""
    service_name: str
    failure_type: FailureTypeEnum
    failure_count: int
    last_success: datetime
    error_details: str
    resource_constraints: Dict[str, Any] = None
    available_nodes: List[str] = None
    dependency_impact: List[str] = None
    
    def __post_init__(self):
        if self.resource_constraints is None:
            self.resource_constraints = {}
        if self.available_nodes is None:
            self.available_nodes = []
        if self.dependency_impact is None:
            self.dependency_impact = []


@dataclass
class RecoveryProgress:
    """Progress information for service recovery."""
    strategy: RecoveryStrategyEnum
    attempts: int
    max_attempts: int
    current_step: str
    progress_percent: float
    estimated_completion: Optional[datetime] = None
    error_details: Optional[str] = None


@dataclass
class AuraNode:
    """Information about an AURA node in distributed setup."""
    node_id: str
    node_type: NodeTypeEnum
    address: str
    capabilities: List[str]
    resource_capacity: Dict[str, Any]
    current_load: float
    health_status: ServiceStatusEnum
    last_heartbeat: datetime
    
    def __post_init__(self):
        if self.capabilities is None:
            self.capabilities = []
        if self.resource_capacity is None:
            self.resource_capacity = {}


class IHealthChecker(ABC):
    """Interface for service health checkers."""
    
    @abstractmethod
    async def check_health(self, service_name: str, config: Dict[str, Any]) -> HealthStatus:
        """
        Perform health check for a specific service.
        
        Args:
            service_name: Name of the service to check
            config: Service-specific configuration
            
        Returns:
            HealthStatus object with current service status
        """
        pass
    
    @abstractmethod
    async def get_metrics(self, service_name: str) -> Dict[str, Any]:
        """
        Get detailed metrics for a service.
        
        Args:
            service_name: Name of the service
            
        Returns:
            Dictionary of service metrics
        """
        pass


class IRecoveryStrategy(ABC):
    """Interface for service recovery strategies."""
    
    @abstractmethod
    async def can_recover(self, failure_context: FailureContext) -> bool:
        """
        Determine if this strategy can handle the given failure.
        
        Args:
            failure_context: Context information about the failure
            
        Returns:
            True if this strategy can attempt recovery
        """
        pass
    
    @abstractmethod
    async def recover(self, failure_context: FailureContext) -> RecoveryProgress:
        """
        Attempt to recover the failed service.
        
        Args:
            failure_context: Context information about the failure
            
        Returns:
            RecoveryProgress object with recovery status
        """
        pass
    
    @abstractmethod
    async def get_estimated_time(self, failure_context: FailureContext) -> float:
        """
        Estimate recovery time in seconds.
        
        Args:
            failure_context: Context information about the failure
            
        Returns:
            Estimated recovery time in seconds
        """
        pass


class IStatusReporter(ABC):
    """Interface for status reporting and broadcasting."""
    
    @abstractmethod
    async def report_status(self, service_name: str, status: HealthStatus) -> None:
        """
        Report service status update.
        
        Args:
            service_name: Name of the service
            status: Current health status
        """
        pass
    
    @abstractmethod
    async def broadcast_update(self, update_data: Dict[str, Any]) -> None:
        """
        Broadcast status update to all connected clients.
        
        Args:
            update_data: Status update information
        """
        pass


class IAlertManager(ABC):
    """Interface for alert generation and management."""
    
    @abstractmethod
    async def generate_alert(self, service_name: str, failure_context: FailureContext) -> None:
        """
        Generate alert for service failure.
        
        Args:
            service_name: Name of the failed service
            failure_context: Context information about the failure
        """
        pass
    
    @abstractmethod
    async def clear_alert(self, service_name: str) -> None:
        """
        Clear alert for recovered service.
        
        Args:
            service_name: Name of the recovered service
        """
        pass


class INodeDiscovery(ABC):
    """Interface for distributed node discovery."""
    
    @abstractmethod
    async def discover_nodes(self) -> List[AuraNode]:
        """
        Discover available AURA nodes on the network.
        
        Returns:
            List of discovered AURA nodes
        """
        pass
    
    @abstractmethod
    async def register_node(self, node: AuraNode) -> bool:
        """
        Register this node with the distributed network.
        
        Args:
            node: Node information to register
            
        Returns:
            True if registration successful
        """
        pass
    
    @abstractmethod
    async def heartbeat(self, node_id: str) -> bool:
        """
        Send heartbeat for node liveness.
        
        Args:
            node_id: ID of the node sending heartbeat
            
        Returns:
            True if heartbeat acknowledged
        """
        pass


class ILoadBalancer(ABC):
    """Interface for distributed load balancing."""
    
    @abstractmethod
    async def select_node(self, service_name: str, available_nodes: List[AuraNode]) -> Optional[AuraNode]:
        """
        Select best node for service placement.
        
        Args:
            service_name: Name of the service to place
            available_nodes: List of available nodes
            
        Returns:
            Selected node or None if no suitable node
        """
        pass
    
    @abstractmethod
    async def distribute_load(self, requests: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Distribute requests across available nodes.
        
        Args:
            requests: List of service requests
            
        Returns:
            Dictionary mapping node IDs to assigned requests
        """
        pass


class IConsensusManager(ABC):
    """Interface for distributed consensus management."""
    
    @abstractmethod
    async def propose_action(self, action: str, data: Dict[str, Any]) -> bool:
        """
        Propose an action for distributed consensus.
        
        Args:
            action: Action to propose
            data: Action data
            
        Returns:
            True if action approved by consensus
        """
        pass
    
    @abstractmethod
    async def vote(self, proposal_id: str, vote: bool) -> None:
        """
        Vote on a consensus proposal.
        
        Args:
            proposal_id: ID of the proposal
            vote: True for approve, False for reject
        """
        pass


class IMetricsCollector(ABC):
    """Interface for metrics collection and analysis."""
    
    @abstractmethod
    async def collect_metrics(self, service_name: str, metrics: Dict[str, Any]) -> None:
        """
        Collect metrics for a service.
        
        Args:
            service_name: Name of the service
            metrics: Metrics data to collect
        """
        pass
    
    @abstractmethod
    async def get_metrics(self, service_name: str, time_range: Optional[tuple] = None) -> Dict[str, Any]:
        """
        Get collected metrics for a service.
        
        Args:
            service_name: Name of the service
            time_range: Optional time range (start, end) for metrics
            
        Returns:
            Collected metrics data
        """
        pass
    
    @abstractmethod
    async def analyze_trends(self, service_name: str) -> Dict[str, Any]:
        """
        Analyze trends in service metrics.
        
        Args:
            service_name: Name of the service
            
        Returns:
            Trend analysis results
        """
        pass


class IConfigurationManager(ABC):
    """Interface for configuration management."""
    
    @abstractmethod
    async def get_config(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value.
        
        Args:
            key: Configuration key
            default: Default value if key not found
            
        Returns:
            Configuration value
        """
        pass
    
    @abstractmethod
    async def set_config(self, key: str, value: Any) -> None:
        """
        Set configuration value.
        
        Args:
            key: Configuration key
            value: Configuration value
        """
        pass
    
    @abstractmethod
    async def reload_config(self) -> None:
        """Reload configuration from source."""
        pass