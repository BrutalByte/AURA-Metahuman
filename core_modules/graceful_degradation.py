"""
AURA Graceful Degradation System
Allows system to continue functioning with reduced capabilities when services fail
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Callable, Set
from enum import Enum
from dataclasses import dataclass
from datetime import datetime
import json

from .service_monitor import IndividualServiceMonitor as ServiceMonitor, ServiceStatus, get_enhanced_service_monitor as get_service_monitor
from .error_handler import ErrorHandler, ErrorSeverity, ErrorCategory, get_error_handler

class CapabilityLevel(Enum):
    FULL = "full"
    REDUCED = "reduced"
    MINIMAL = "minimal"
    OFFLINE = "offline"

class FeatureCategory(Enum):
    CHAT = "chat"
    VOICE = "voice"
    MEMORY = "memory"
    KNOWLEDGE = "knowledge"
    SEARCH = "search"
    AVATAR = "avatar"
    PLUGINS = "plugins"

@dataclass
class ServiceDependency:
    service_name: str
    required: bool = True
    fallback_service: Optional[str] = None

@dataclass
class FeatureCapability:
    name: str
    category: FeatureCategory
    dependencies: List[ServiceDependency]
    current_level: CapabilityLevel = CapabilityLevel.FULL
    fallback_handler: Optional[Callable] = None
    user_message: Optional[str] = None

class GracefulDegradationManager:
    """Manages system degradation when services become unavailable"""
    
    def __init__(self):
        self.service_monitor = get_service_monitor()
        self.error_handler = get_error_handler()
        self.logger = logging.getLogger("graceful_degradation")
        
        # Feature definitions
        self.features: Dict[str, FeatureCapability] = {}
        self.degradation_callbacks: List[Callable] = []
        self.current_system_level = CapabilityLevel.FULL
        
        # Initialize default features
        self._initialize_default_features()
        
        # Register health callback
        self.service_monitor.add_health_callback(self._on_service_health_change)
    
    def _initialize_default_features(self):
        """Initialize default AURA features and their dependencies"""
        
        # Chat functionality
        self.register_feature(FeatureCapability(
            name="basic_chat",
            category=FeatureCategory.CHAT,
            dependencies=[
                ServiceDependency("llm_service", required=True),
                ServiceDependency("web_server", required=True)
            ],
            fallback_handler=self._chat_fallback,
            user_message="Chat functionality is limited due to service issues."
        ))
        
        # Advanced chat with memory
        self.register_feature(FeatureCapability(
            name="contextual_chat",
            category=FeatureCategory.CHAT,
            dependencies=[
                ServiceDependency("llm_service", required=True),
                ServiceDependency("memory_service", required=False),
                ServiceDependency("web_server", required=True)
            ],
            fallback_handler=self._contextual_chat_fallback,
            user_message="Chat memory is temporarily unavailable."
        ))
        
        # Voice recognition
        self.register_feature(FeatureCapability(
            name="voice_input",
            category=FeatureCategory.VOICE,
            dependencies=[
                ServiceDependency("speech_service", required=True)
            ],
            fallback_handler=self._voice_input_fallback,
            user_message="Voice input is temporarily unavailable. Please use text input."
        ))
        
        # Voice synthesis
        self.register_feature(FeatureCapability(
            name="voice_output",
            category=FeatureCategory.VOICE,
            dependencies=[
                ServiceDependency("speech_service", required=True)
            ],
            fallback_handler=self._voice_output_fallback,
            user_message="Voice output is temporarily unavailable."
        ))
        
        # Memory search
        self.register_feature(FeatureCapability(
            name="memory_search",
            category=FeatureCategory.MEMORY,
            dependencies=[
                ServiceDependency("memory_service", required=True)
            ],
            fallback_handler=self._memory_search_fallback,
            user_message="Memory search is temporarily unavailable."
        ))
        
        # Knowledge graph queries
        self.register_feature(FeatureCapability(
            name="knowledge_queries",
            category=FeatureCategory.KNOWLEDGE,
            dependencies=[
                ServiceDependency("knowledge_service", required=True)
            ],
            fallback_handler=self._knowledge_fallback,
            user_message="Knowledge graph queries are temporarily unavailable."
        ))
        
        # Web search
        self.register_feature(FeatureCapability(
            name="web_search",
            category=FeatureCategory.SEARCH,
            dependencies=[
                ServiceDependency("search_service", required=True)
            ],
            fallback_handler=self._web_search_fallback,
            user_message="Web search is temporarily unavailable."
        ))
        
        # Avatar display
        self.register_feature(FeatureCapability(
            name="avatar_display",
            category=FeatureCategory.AVATAR,
            dependencies=[
                ServiceDependency("avatar_service", required=True)
            ],
            fallback_handler=self._avatar_fallback,
            user_message="Avatar display is temporarily unavailable."
        ))
    
    def register_feature(self, feature: FeatureCapability):
        """Register a feature for degradation management"""
        self.features[feature.name] = feature
        self.logger.info(f"Registered feature: {feature.name}")
    
    def unregister_feature(self, feature_name: str):
        """Unregister a feature"""
        if feature_name in self.features:
            del self.features[feature_name]
            self.logger.info(f"Unregistered feature: {feature_name}")
    
    def _on_service_health_change(self, service_name: str, health):
        """Handle service health changes"""
        asyncio.create_task(self._evaluate_system_capabilities())
    
    async def _evaluate_system_capabilities(self):
        """Evaluate current system capabilities based on service health"""
        
        # Get current service health
        service_health = self.service_monitor.get_all_status()
        
        # Evaluate each feature
        degraded_features = []
        
        for feature_name, feature in self.features.items():
            old_level = feature.current_level
            new_level = self._evaluate_feature_capability(feature, service_health)
            
            if new_level != old_level:
                feature.current_level = new_level
                degraded_features.append((feature_name, old_level, new_level))
                
                # Log the change
                self.logger.info(f"Feature {feature_name} changed from {old_level.value} to {new_level.value}")
                
                # Handle degradation
                if new_level != CapabilityLevel.FULL:
                    await self._handle_feature_degradation(feature)
        
        # Update overall system level
        old_system_level = self.current_system_level
        new_system_level = self._calculate_system_level()
        
        if new_system_level != old_system_level:
            self.current_system_level = new_system_level
            self.logger.warning(f"System capability changed from {old_system_level.value} to {new_system_level.value}")
            
            # Notify callbacks
            self._notify_degradation_callbacks(degraded_features, old_system_level, new_system_level)
    
    def _evaluate_feature_capability(self, feature: FeatureCapability, service_health: Dict) -> CapabilityLevel:
        """Evaluate capability level for a specific feature"""
        
        required_services_healthy = True
        optional_services_healthy = True
        
        for dependency in feature.dependencies:
            service_name = dependency.service_name
            health = service_health.get(service_name)
            
            if health is None or health.status != ServiceStatus.HEALTHY:
                if dependency.required:
                    required_services_healthy = False
                else:
                    optional_services_healthy = False
        
        # Determine capability level
        if not required_services_healthy:
            return CapabilityLevel.OFFLINE
        elif not optional_services_healthy:
            return CapabilityLevel.REDUCED
        else:
            return CapabilityLevel.FULL
    
    def _calculate_system_level(self) -> CapabilityLevel:
        """Calculate overall system capability level"""
        
        feature_levels = [feature.current_level for feature in self.features.values()]
        
        # If any critical features are offline, system is minimal
        critical_features = ["basic_chat"]
        for feature_name in critical_features:
            if feature_name in self.features:
                if self.features[feature_name].current_level == CapabilityLevel.OFFLINE:
                    return CapabilityLevel.MINIMAL
        
        # Count feature levels
        offline_count = feature_levels.count(CapabilityLevel.OFFLINE)
        reduced_count = feature_levels.count(CapabilityLevel.REDUCED)
        total_features = len(feature_levels)
        
        # Determine system level
        if offline_count == 0 and reduced_count == 0:
            return CapabilityLevel.FULL
        elif offline_count / total_features > 0.5:
            return CapabilityLevel.MINIMAL
        else:
            return CapabilityLevel.REDUCED
    
    async def _handle_feature_degradation(self, feature: FeatureCapability):
        """Handle degradation of a specific feature"""
        
        if feature.fallback_handler:
            try:
                await feature.fallback_handler(feature)
            except Exception as e:
                self.logger.error(f"Fallback handler failed for {feature.name}: {e}")
        
        # Log user-friendly message
        if feature.user_message:
            self.logger.warning(f"User notification: {feature.user_message}")
    
    def add_degradation_callback(self, callback: Callable):
        """Add callback for degradation events"""
        self.degradation_callbacks.append(callback)
    
    def _notify_degradation_callbacks(self, degraded_features, old_level, new_level):
        """Notify degradation callbacks"""
        for callback in self.degradation_callbacks:
            try:
                callback(degraded_features, old_level, new_level)
            except Exception as e:
                self.logger.error(f"Degradation callback error: {e}")
    
    # Fallback handlers
    async def _chat_fallback(self, feature: FeatureCapability):
        """Fallback for basic chat functionality"""
        self.logger.info("Activating chat fallback mode")
        # Could implement simple rule-based responses or cached responses
    
    async def _contextual_chat_fallback(self, feature: FeatureCapability):
        """Fallback for contextual chat (without memory)"""
        self.logger.info("Chat will continue without memory context")
    
    async def _voice_input_fallback(self, feature: FeatureCapability):
        """Fallback for voice input"""
        self.logger.info("Voice input disabled, text input only")
    
    async def _voice_output_fallback(self, feature: FeatureCapability):
        """Fallback for voice output"""
        self.logger.info("Voice output disabled, text output only")
    
    async def _memory_search_fallback(self, feature: FeatureCapability):
        """Fallback for memory search"""
        self.logger.info("Memory search disabled, using basic context only")
    
    async def _knowledge_fallback(self, feature: FeatureCapability):
        """Fallback for knowledge graph queries"""
        self.logger.info("Knowledge graph queries disabled")
    
    async def _web_search_fallback(self, feature: FeatureCapability):
        """Fallback for web search"""
        self.logger.info("Web search disabled, using cached information only")
    
    async def _avatar_fallback(self, feature: FeatureCapability):
        """Fallback for avatar display"""
        self.logger.info("Avatar display disabled")
    
    # Public interface methods
    def get_feature_status(self, feature_name: str) -> Optional[CapabilityLevel]:
        """Get current status of a feature"""
        feature = self.features.get(feature_name)
        return feature.current_level if feature else None
    
    def get_all_feature_status(self) -> Dict[str, CapabilityLevel]:
        """Get status of all features"""
        return {name: feature.current_level for name, feature in self.features.items()}
    
    def get_system_capability_level(self) -> CapabilityLevel:
        """Get current system capability level"""
        return self.current_system_level
    
    def is_feature_available(self, feature_name: str) -> bool:
        """Check if a feature is currently available"""
        status = self.get_feature_status(feature_name)
        return status is not None and status != CapabilityLevel.OFFLINE
    
    def get_available_features(self) -> List[str]:
        """Get list of currently available features"""
        return [
            name for name, feature in self.features.items()
            if feature.current_level != CapabilityLevel.OFFLINE
        ]
    
    def get_degraded_features(self) -> List[str]:
        """Get list of currently degraded features"""
        return [
            name for name, feature in self.features.items()
            if feature.current_level in [CapabilityLevel.REDUCED, CapabilityLevel.MINIMAL]
        ]
    
    def get_user_notifications(self) -> List[str]:
        """Get user-friendly notifications about current limitations"""
        notifications = []
        
        for feature in self.features.values():
            if feature.current_level != CapabilityLevel.FULL and feature.user_message:
                notifications.append(feature.user_message)
        
        return notifications
    
    def export_capability_report(self) -> Dict[str, Any]:
        """Export comprehensive capability report"""
        
        return {
            "timestamp": datetime.now().isoformat(),
            "system_level": self.current_system_level.value,
            "features": {
                name: {
                    "category": feature.category.value,
                    "current_level": feature.current_level.value,
                    "dependencies": [
                        {
                            "service": dep.service_name,
                            "required": dep.required,
                            "fallback": dep.fallback_service
                        }
                        for dep in feature.dependencies
                    ],
                    "user_message": feature.user_message
                }
                for name, feature in self.features.items()
            },
            "available_features": self.get_available_features(),
            "degraded_features": self.get_degraded_features(),
            "user_notifications": self.get_user_notifications()
        }

# Global degradation manager instance
_global_degradation_manager: Optional[GracefulDegradationManager] = None

def get_degradation_manager() -> GracefulDegradationManager:
    """Get global degradation manager instance"""
    global _global_degradation_manager
    if _global_degradation_manager is None:
        _global_degradation_manager = GracefulDegradationManager()
    return _global_degradation_manager

# Convenience functions
def is_feature_available(feature_name: str) -> bool:
    """Check if a feature is currently available"""
    return get_degradation_manager().is_feature_available(feature_name)

def get_system_capability_level() -> CapabilityLevel:
    """Get current system capability level"""
    return get_degradation_manager().get_system_capability_level()

def get_user_notifications() -> List[str]:
    """Get current user notifications about system limitations"""
    return get_degradation_manager().get_user_notifications()

# Decorator for feature-dependent functions
def requires_feature(feature_name: str, fallback_result=None):
    """Decorator to check if a feature is available before executing function"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            if is_feature_available(feature_name):
                return await func(*args, **kwargs)
            else:
                logging.warning(f"Function {func.__name__} skipped - feature {feature_name} not available")
                return fallback_result
        
        def sync_wrapper(*args, **kwargs):
            if is_feature_available(feature_name):
                return func(*args, **kwargs)
            else:
                logging.warning(f"Function {func.__name__} skipped - feature {feature_name} not available")
                return fallback_result
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator