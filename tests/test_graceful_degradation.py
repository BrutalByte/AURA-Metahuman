"""
Tests for AURA Graceful Degradation System
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from core_modules.graceful_degradation import (
    GracefulDegradationManager, CapabilityLevel, FeatureCategory,
    ServiceDependency, FeatureCapability, get_degradation_manager,
    is_feature_available, get_system_capability_level, requires_feature
)
from core_modules.service_monitor import ServiceHealth, ServiceStatus

class TestGracefulDegradationManager:
    """Test GracefulDegradationManager class"""
    
    def test_degradation_manager_initialization(self, degradation_manager):
        """Test degradation manager initialization"""
        assert isinstance(degradation_manager.features, dict)
        assert isinstance(degradation_manager.degradation_callbacks, list)
        assert degradation_manager.current_system_level == CapabilityLevel.FULL
        
        # Should have default features
        assert len(degradation_manager.features) > 0
        assert "basic_chat" in degradation_manager.features
        assert "voice_input" in degradation_manager.features
    
    def test_register_feature(self, degradation_manager):
        """Test registering a new feature"""
        feature = FeatureCapability(
            name="test_feature",
            category=FeatureCategory.CHAT,
            dependencies=[
                ServiceDependency("test_service", required=True)
            ]
        )
        
        degradation_manager.register_feature(feature)
        
        assert "test_feature" in degradation_manager.features
        assert degradation_manager.features["test_feature"] == feature
    
    def test_unregister_feature(self, degradation_manager):
        """Test unregistering a feature"""
        # Register a feature first
        feature = FeatureCapability(
            name="test_feature",
            category=FeatureCategory.CHAT,
            dependencies=[]
        )
        degradation_manager.register_feature(feature)
        assert "test_feature" in degradation_manager.features
        
        # Unregister it
        degradation_manager.unregister_feature("test_feature")
        assert "test_feature" not in degradation_manager.features
    
    def test_evaluate_feature_capability_full(self, degradation_manager):
        """Test evaluating feature capability when all services are healthy"""
        feature = FeatureCapability(
            name="test_feature",
            category=FeatureCategory.CHAT,
            dependencies=[
                ServiceDependency("service1", required=True),
                ServiceDependency("service2", required=False)
            ]
        )
        
        # Mock healthy services
        service_health = {
            "service1": ServiceHealth(
                name="service1",
                status=ServiceStatus.HEALTHY,
                last_check=None
            ),
            "service2": ServiceHealth(
                name="service2", 
                status=ServiceStatus.HEALTHY,
                last_check=None
            )
        }
        
        level = degradation_manager._evaluate_feature_capability(feature, service_health)
        assert level == CapabilityLevel.FULL
    
    def test_evaluate_feature_capability_reduced(self, degradation_manager):
        """Test evaluating feature capability when optional service is down"""
        feature = FeatureCapability(
            name="test_feature",
            category=FeatureCategory.CHAT,
            dependencies=[
                ServiceDependency("service1", required=True),
                ServiceDependency("service2", required=False)
            ]
        )
        
        # Mock service health with optional service down
        service_health = {
            "service1": ServiceHealth(
                name="service1",
                status=ServiceStatus.HEALTHY,
                last_check=None
            ),
            "service2": ServiceHealth(
                name="service2",
                status=ServiceStatus.UNHEALTHY,
                last_check=None
            )
        }
        
        level = degradation_manager._evaluate_feature_capability(feature, service_health)
        assert level == CapabilityLevel.REDUCED
    
    def test_evaluate_feature_capability_offline(self, degradation_manager):
        """Test evaluating feature capability when required service is down"""
        feature = FeatureCapability(
            name="test_feature",
            category=FeatureCategory.CHAT,
            dependencies=[
                ServiceDependency("service1", required=True),
                ServiceDependency("service2", required=False)
            ]
        )
        
        # Mock service health with required service down
        service_health = {
            "service1": ServiceHealth(
                name="service1",
                status=ServiceStatus.UNHEALTHY,
                last_check=None
            ),
            "service2": ServiceHealth(
                name="service2",
                status=ServiceStatus.HEALTHY,
                last_check=None
            )
        }
        
        level = degradation_manager._evaluate_feature_capability(feature, service_health)
        assert level == CapabilityLevel.OFFLINE
    
    def test_calculate_system_level_full(self, degradation_manager):
        """Test calculating system level when all features are full"""
        # Set all features to full capability
        for feature in degradation_manager.features.values():
            feature.current_level = CapabilityLevel.FULL
        
        system_level = degradation_manager._calculate_system_level()
        assert system_level == CapabilityLevel.FULL
    
    def test_calculate_system_level_minimal(self, degradation_manager):
        """Test calculating system level when critical features are offline"""
        # Set basic_chat (critical) to offline
        if "basic_chat" in degradation_manager.features:
            degradation_manager.features["basic_chat"].current_level = CapabilityLevel.OFFLINE
        
        system_level = degradation_manager._calculate_system_level()
        assert system_level == CapabilityLevel.MINIMAL
    
    def test_calculate_system_level_reduced(self, degradation_manager):
        """Test calculating system level with some features degraded"""
        # Set some features to reduced/offline but keep critical ones working
        feature_names = list(degradation_manager.features.keys())
        if len(feature_names) >= 2:
            # Set non-critical features to offline
            for name in feature_names[:2]:
                if name != "basic_chat":  # Keep critical feature working
                    degradation_manager.features[name].current_level = CapabilityLevel.OFFLINE
        
        system_level = degradation_manager._calculate_system_level()
        # Should be reduced or minimal depending on how many features are offline
        assert system_level in [CapabilityLevel.REDUCED, CapabilityLevel.MINIMAL]
    
    @pytest.mark.asyncio
    async def test_handle_feature_degradation(self, degradation_manager):
        """Test handling feature degradation"""
        fallback_called = False
        
        async def test_fallback(feature):
            nonlocal fallback_called
            fallback_called = True
        
        feature = FeatureCapability(
            name="test_feature",
            category=FeatureCategory.CHAT,
            dependencies=[],
            fallback_handler=test_fallback,
            user_message="Test feature is degraded"
        )
        
        await degradation_manager._handle_feature_degradation(feature)
        
        assert fallback_called
    
    def test_degradation_callbacks(self, degradation_manager):
        """Test degradation callbacks are called"""
        callback_called = False
        callback_data = None
        
        def test_callback(degraded_features, old_level, new_level):
            nonlocal callback_called, callback_data
            callback_called = True
            callback_data = (degraded_features, old_level, new_level)
        
        degradation_manager.add_degradation_callback(test_callback)
        
        # Simulate degradation
        degradation_manager._notify_degradation_callbacks(
            [("test_feature", CapabilityLevel.FULL, CapabilityLevel.REDUCED)],
            CapabilityLevel.FULL,
            CapabilityLevel.REDUCED
        )
        
        assert callback_called
        assert callback_data[1] == CapabilityLevel.FULL
        assert callback_data[2] == CapabilityLevel.REDUCED
    
    def test_get_feature_status(self, degradation_manager):
        """Test getting feature status"""
        # Test existing feature
        if degradation_manager.features:
            feature_name = list(degradation_manager.features.keys())[0]
            status = degradation_manager.get_feature_status(feature_name)
            assert isinstance(status, CapabilityLevel)
        
        # Test non-existent feature
        status = degradation_manager.get_feature_status("non_existent")
        assert status is None
    
    def test_is_feature_available(self, degradation_manager):
        """Test checking if feature is available"""
        # Add test feature
        feature = FeatureCapability(
            name="test_feature",
            category=FeatureCategory.CHAT,
            dependencies=[]
        )
        degradation_manager.register_feature(feature)
        
        # Feature should be available by default (FULL capability)
        assert degradation_manager.is_feature_available("test_feature")
        
        # Set feature to offline
        feature.current_level = CapabilityLevel.OFFLINE
        assert not degradation_manager.is_feature_available("test_feature")
        
        # Set feature to reduced (should still be available)
        feature.current_level = CapabilityLevel.REDUCED
        assert degradation_manager.is_feature_available("test_feature")
    
    def test_get_available_features(self, degradation_manager):
        """Test getting list of available features"""
        # Add test features
        feature1 = FeatureCapability(
            name="available_feature",
            category=FeatureCategory.CHAT,
            dependencies=[]
        )
        feature2 = FeatureCapability(
            name="offline_feature", 
            category=FeatureCategory.VOICE,
            dependencies=[]
        )
        
        degradation_manager.register_feature(feature1)
        degradation_manager.register_feature(feature2)
        
        # Set one feature offline
        feature2.current_level = CapabilityLevel.OFFLINE
        
        available = degradation_manager.get_available_features()
        
        assert "available_feature" in available
        assert "offline_feature" not in available
    
    def test_get_degraded_features(self, degradation_manager):
        """Test getting list of degraded features"""
        # Add test features
        feature1 = FeatureCapability(
            name="full_feature",
            category=FeatureCategory.CHAT,
            dependencies=[]
        )
        feature2 = FeatureCapability(
            name="reduced_feature",
            category=FeatureCategory.VOICE,
            dependencies=[]
        )
        
        degradation_manager.register_feature(feature1)
        degradation_manager.register_feature(feature2)
        
        # Set one feature to reduced
        feature2.current_level = CapabilityLevel.REDUCED
        
        degraded = degradation_manager.get_degraded_features()
        
        assert "full_feature" not in degraded
        assert "reduced_feature" in degraded
    
    def test_get_user_notifications(self, degradation_manager):
        """Test getting user notifications"""
        # Add feature with user message
        feature = FeatureCapability(
            name="test_feature",
            category=FeatureCategory.CHAT,
            dependencies=[],
            user_message="Test feature is temporarily unavailable"
        )
        degradation_manager.register_feature(feature)
        
        # Set feature to reduced (should show notification)
        feature.current_level = CapabilityLevel.REDUCED
        
        notifications = degradation_manager.get_user_notifications()
        
        assert len(notifications) > 0
        assert "Test feature is temporarily unavailable" in notifications
    
    def test_export_capability_report(self, degradation_manager):
        """Test exporting capability report"""
        report = degradation_manager.export_capability_report()
        
        assert "timestamp" in report
        assert "system_level" in report
        assert "features" in report
        assert "available_features" in report
        assert "degraded_features" in report
        assert "user_notifications" in report
        
        # Check feature details
        if degradation_manager.features:
            feature_name = list(degradation_manager.features.keys())[0]
            assert feature_name in report["features"]
            
            feature_data = report["features"][feature_name]
            assert "category" in feature_data
            assert "current_level" in feature_data
            assert "dependencies" in feature_data

class TestConvenienceFunctions:
    """Test convenience functions"""
    
    def test_is_feature_available_function(self):
        """Test is_feature_available convenience function"""
        # This tests the global function
        # Note: This might interact with global state
        result = is_feature_available("basic_chat")
        assert isinstance(result, bool)
    
    def test_get_system_capability_level_function(self):
        """Test get_system_capability_level convenience function"""
        level = get_system_capability_level()
        assert isinstance(level, CapabilityLevel)
    
    def test_requires_feature_decorator_available(self):
        """Test requires_feature decorator when feature is available"""
        @requires_feature("basic_chat", fallback_result="fallback")
        def test_function():
            return "success"
        
        # Assuming basic_chat is available by default
        result = test_function()
        # Result depends on actual feature availability
        assert result in ["success", "fallback"]
    
    @pytest.mark.asyncio
    async def test_requires_feature_decorator_async(self):
        """Test requires_feature decorator with async function"""
        @requires_feature("basic_chat", fallback_result="async_fallback")
        async def test_async_function():
            return "async_success"
        
        result = await test_async_function()
        assert result in ["async_success", "async_fallback"]

class TestFeatureCapability:
    """Test FeatureCapability class"""
    
    def test_feature_capability_creation(self):
        """Test creating a FeatureCapability"""
        dependencies = [
            ServiceDependency("service1", required=True),
            ServiceDependency("service2", required=False, fallback_service="service3")
        ]
        
        feature = FeatureCapability(
            name="test_feature",
            category=FeatureCategory.CHAT,
            dependencies=dependencies,
            user_message="Test message"
        )
        
        assert feature.name == "test_feature"
        assert feature.category == FeatureCategory.CHAT
        assert len(feature.dependencies) == 2
        assert feature.current_level == CapabilityLevel.FULL
        assert feature.user_message == "Test message"
    
    def test_service_dependency_creation(self):
        """Test creating a ServiceDependency"""
        dep = ServiceDependency(
            service_name="test_service",
            required=True,
            fallback_service="backup_service"
        )
        
        assert dep.service_name == "test_service"
        assert dep.required is True
        assert dep.fallback_service == "backup_service"

@pytest.mark.integration
class TestGracefulDegradationIntegration:
    """Integration tests for graceful degradation"""
    
    @pytest.mark.asyncio
    async def test_service_health_integration(self, degradation_manager):
        """Test integration with service health changes"""
        # Mock service monitor
        with patch.object(degradation_manager, 'service_monitor') as mock_monitor:
            mock_health = {
                "llm_service": ServiceHealth(
                    name="llm_service",
                    status=ServiceStatus.UNHEALTHY,
                    last_check=None
                )
            }
            mock_monitor.get_all_status.return_value = mock_health
            
            # Evaluate system capabilities
            await degradation_manager._evaluate_system_capabilities()
            
            # Check that features depending on llm_service are affected
            basic_chat_status = degradation_manager.get_feature_status("basic_chat")
            assert basic_chat_status == CapabilityLevel.OFFLINE
    
    @pytest.mark.asyncio
    async def test_fallback_handlers_called(self, degradation_manager):
        """Test that fallback handlers are called during degradation"""
        fallback_calls = []
        
        async def test_fallback(feature):
            fallback_calls.append(feature.name)
        
        # Register feature with fallback
        feature = FeatureCapability(
            name="test_feature",
            category=FeatureCategory.CHAT,
            dependencies=[ServiceDependency("failing_service", required=True)],
            fallback_handler=test_fallback
        )
        degradation_manager.register_feature(feature)
        
        # Mock service health with failing service
        with patch.object(degradation_manager, 'service_monitor') as mock_monitor:
            mock_health = {
                "failing_service": ServiceHealth(
                    name="failing_service",
                    status=ServiceStatus.UNHEALTHY,
                    last_check=None
                )
            }
            mock_monitor.get_all_status.return_value = mock_health
            
            # Evaluate capabilities (should trigger fallback)
            await degradation_manager._evaluate_system_capabilities()
            
            # Wait for async fallback to complete
            await asyncio.sleep(0.1)
            
            assert "test_feature" in fallback_calls
    
    def test_system_level_calculation_realistic(self, degradation_manager):
        """Test system level calculation with realistic scenario"""
        # Simulate scenario where some services are down
        feature_states = {
            "basic_chat": CapabilityLevel.FULL,      # Critical - working
            "contextual_chat": CapabilityLevel.REDUCED,  # Memory service down
            "voice_input": CapabilityLevel.OFFLINE,      # Speech service down
            "voice_output": CapabilityLevel.OFFLINE,     # Speech service down
            "web_search": CapabilityLevel.OFFLINE,       # Search service down
            "knowledge_queries": CapabilityLevel.FULL,   # Knowledge service working
        }
        
        # Set feature states
        for feature_name, level in feature_states.items():
            if feature_name in degradation_manager.features:
                degradation_manager.features[feature_name].current_level = level
        
        system_level = degradation_manager._calculate_system_level()
        
        # Should be reduced since critical features work but many others don't
        assert system_level in [CapabilityLevel.REDUCED, CapabilityLevel.MINIMAL]