# AURA Service Monitoring and Auto-Recovery System
# Provides intelligent service monitoring with automatic recovery capabilities

from .recovery_manager import RecoveryManager, RecoveryOperation
from .enhanced_service_monitor import EnhancedServiceMonitor, get_enhanced_service_monitor
from .models import (
    ServiceState,
    ServiceStatus,
    ServiceMetrics,
    ServiceFailure,
    FailureType,
    RecoveryAction,
    RecoveryStrategy,
    ServiceMonitorConfig,
    SystemMonitoringConfig,
    MonitoringEvent
)

# Import the individual service monitor from the subdirectory
from .service_monitor import ServiceMonitor as IndividualServiceMonitor

# Import from the main service_monitor.py file
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
try:
    from ..service_monitor import (
        ServiceHealth,
        CircuitBreaker,
        CircuitBreakerConfig,
        CircuitState,
        CircuitBreakerOpenError,
        ServiceMonitor,
        get_service_monitor
    )
except ImportError:
    # Fallback definitions if main service_monitor.py doesn't exist
    from dataclasses import dataclass
    from enum import Enum
    
    class CircuitState(Enum):
        CLOSED = "closed"
        OPEN = "open"
        HALF_OPEN = "half_open"
    
    @dataclass
    class ServiceHealth:
        name: str
        status: str
        last_check: float = 0.0
        error_count: int = 0
    
    @dataclass
    class CircuitBreakerConfig:
        failure_threshold: int = 5
        recovery_timeout: int = 60
        expected_exception: type = Exception
    
    class CircuitBreakerOpenError(Exception):
        pass
    
    class CircuitBreaker:
        def __init__(self, config: CircuitBreakerConfig):
            self.config = config
            self.state = CircuitState.CLOSED
            self.failure_count = 0
    
    class ServiceMonitor:
        def __init__(self):
            pass
    
    def get_service_monitor():
        return ServiceMonitor()

__all__ = [
    'IndividualServiceMonitor',
    'RecoveryManager', 
    'RecoveryOperation',
    'EnhancedServiceMonitor',
    'get_enhanced_service_monitor',
    'ServiceState',
    'ServiceStatus', 
    'ServiceMetrics',
    'ServiceFailure',
    'FailureType',
    'RecoveryAction',
    'RecoveryStrategy',
    'ServiceMonitorConfig',
    'SystemMonitoringConfig',
    'MonitoringEvent',
    'ServiceHealth',
    'CircuitBreaker',
    'CircuitBreakerConfig',
    'CircuitState',
    'CircuitBreakerOpenError',
    'ServiceMonitor',
    'get_service_monitor'
]