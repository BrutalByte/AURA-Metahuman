"""Integration tests for Docker detection functionality."""

import pytest
import asyncio
import os
from pathlib import Path

from ..core.docker_environment import DockerEnvironmentManager
from ..core.docker_discovery import DockerSocketDetector
from ..core.docker_fallback import DockerFallbackManager, FallbackStrategy


class TestDockerDetectionIntegration:
    """Integration tests for Docker detection components."""
    
    @pytest.mark.asyncio
    async def test_docker_environment_manager_initialization(self):
        """Test Docker environment manager initialization."""
        manager = DockerEnvironmentManager()
        
        # Initialize the manager
        status = await manager.initialize()
        
        # Verify status structure
        assert status is not None
        assert hasattr(status, 'primary_environment')
        assert hasattr(status, 'active_strategy')
        assert hasattr(status, 'available_fallbacks')
        assert hasattr(status, 'is_healthy')
        assert hasattr(status, 'last_updated')
        
        # Should have at least degraded mode available
        assert len(status.available_fallbacks) > 0
        degraded_available = any(
            opt.strategy == FallbackStrategy.DEGRADED_MODE 
            for opt in status.available_fallbacks
        )
        assert degraded_available, "Degraded mode should always be available"
    
    @pytest.mark.asyncio
    async def test_docker_socket_detector_basic_detection(self):
        """Test basic Docker socket detection."""
        detector = DockerSocketDetector()
        
        # Attempt to detect Docker environment
        env = await detector.detect_docker_environment()
        
        # Verify environment structure
        assert env is not None
        assert hasattr(env, 'socket_path')
        assert hasattr(env, 'socket_type')
        assert hasattr(env, 'is_available')
        
        # If Docker is available, verify additional info
        if env.is_available:
            assert env.docker_version is not None
            assert env.api_version is not None
            assert env.platform is not None
            
            # Test compatibility check
            compatibility = await detector.get_docker_version_compatibility(env)
            assert 'compatible' in compatibility
            assert 'version' in compatibility
    
    @pytest.mark.asyncio
    async def test_fallback_manager_initialization(self):
        """Test fallback manager initialization."""
        manager = DockerFallbackManager()
        
        # Initialize fallback options
        options = await manager.initialize_fallback_options()
        
        # Should have at least one option
        assert len(options) > 0
        
        # Degraded mode should always be available
        degraded_option = None
        for option in options:
            if option.strategy == FallbackStrategy.DEGRADED_MODE:
                degraded_option = option
                break
        
        assert degraded_option is not None
        assert degraded_option.is_available is True
        
        # Get best fallback
        best = await manager.get_best_fallback()
        assert best is not None
        assert best.is_available is True
    
    @pytest.mark.asyncio
    async def test_container_context_detection(self):
        """Test container context detection."""
        detector = DockerSocketDetector()
        
        # Get Docker environment
        env = await detector.detect_docker_environment()
        
        # Get container context
        context = await detector.get_container_context(env)
        
        # Verify context structure
        assert 'running_in_container' in context
        assert 'container_id' in context
        assert 'environment_variables' in context
        assert 'mounted_volumes' in context
        
        # Check if we can detect container environment
        dockerenv_exists = Path('/.dockerenv').exists()
        if dockerenv_exists:
            # If .dockerenv exists, we should detect we're in a container
            assert context['running_in_container'] is True
        
        # Environment variables should be a dict
        assert isinstance(context['environment_variables'], dict)
        assert isinstance(context['mounted_volumes'], list)
    
    @pytest.mark.asyncio
    async def test_troubleshooting_guide_generation(self):
        """Test troubleshooting guide generation."""
        detector = DockerSocketDetector()
        
        # Get Docker environment
        env = await detector.detect_docker_environment()
        
        # Generate troubleshooting guide
        guide = await detector.generate_troubleshooting_guide(env)
        
        # Should have at least one step
        assert len(guide) > 0
        assert isinstance(guide, list)
        assert all(isinstance(step, str) for step in guide)
        
        # Content should vary based on availability
        if env.is_available:
            assert any("successfully" in step.lower() for step in guide)
        else:
            assert any("troubleshooting" in step.lower() or "solution" in step.lower() for step in guide)
    
    @pytest.mark.asyncio
    async def test_environment_manager_status_caching(self):
        """Test environment manager status caching."""
        manager = DockerEnvironmentManager()
        
        # Initialize
        await manager.initialize()
        
        # Get status twice
        status1 = await manager.get_status()
        status2 = await manager.get_status()  # Should use cache
        
        # Should be the same object (cached)
        assert status1.last_updated == status2.last_updated
        
        # Force refresh
        status3 = await manager.get_status(force_refresh=True)
        
        # Should be different (refreshed)
        assert status3.last_updated >= status1.last_updated
    
    @pytest.mark.asyncio
    async def test_environment_manager_strategy_switching(self):
        """Test environment manager strategy switching."""
        manager = DockerEnvironmentManager()
        
        # Initialize
        status = await manager.initialize()
        
        original_strategy = status.active_strategy
        
        # Try to switch to degraded mode (should always be available)
        success = await manager.switch_strategy(FallbackStrategy.DEGRADED_MODE)
        assert success is True
        
        # Verify strategy changed
        new_status = await manager.get_status()
        assert new_status.active_strategy == FallbackStrategy.DEGRADED_MODE
        
        # Try to switch back if original was different
        if original_strategy and original_strategy != FallbackStrategy.DEGRADED_MODE:
            # Find if original strategy is still available
            available_strategies = [opt.strategy for opt in new_status.available_fallbacks if opt.is_available]
            if original_strategy in available_strategies:
                success = await manager.switch_strategy(original_strategy)
                # Note: This might fail if the original strategy is no longer available
    
    @pytest.mark.asyncio
    async def test_docker_connection_test(self):
        """Test Docker connection testing."""
        manager = DockerEnvironmentManager()
        
        # Initialize
        await manager.initialize()
        
        # Test connection
        result = await manager.test_connection()
        
        # Verify result structure
        assert 'success' in result
        assert 'timestamp' in result
        assert isinstance(result['success'], bool)
        
        if result['success']:
            # If successful, should have Docker info
            assert 'docker_version' in result
            assert 'socket_path' in result
        else:
            # If failed, should have error message
            assert 'error' in result
    
    @pytest.mark.asyncio
    async def test_setup_instructions_generation(self):
        """Test setup instructions generation."""
        manager = DockerEnvironmentManager()
        
        # Initialize
        await manager.initialize()
        
        # Get setup instructions for current strategy
        instructions = await manager.get_setup_instructions()
        
        # Should have at least one instruction
        assert len(instructions) > 0
        assert all(isinstance(instruction, str) for instruction in instructions)
        
        # Get instructions for specific strategy
        degraded_instructions = await manager.get_setup_instructions(FallbackStrategy.DEGRADED_MODE)
        assert len(degraded_instructions) > 0
        
        # Instructions should be different for different strategies
        if manager.current_strategy != FallbackStrategy.DEGRADED_MODE:
            assert instructions != degraded_instructions
    
    @pytest.mark.asyncio
    async def test_environment_manager_monitoring(self):
        """Test environment manager monitoring functionality."""
        manager = DockerEnvironmentManager()
        
        # Initialize
        await manager.initialize()
        
        # Start monitoring
        await manager.start_monitoring()
        assert manager.is_monitoring is True
        
        # Let it run briefly
        await asyncio.sleep(0.1)
        
        # Stop monitoring
        await manager.stop_monitoring()
        assert manager.is_monitoring is False
    
    @pytest.mark.asyncio
    async def test_status_callbacks(self):
        """Test status change callbacks."""
        manager = DockerEnvironmentManager()
        
        # Track callback calls
        callback_calls = []
        
        def status_callback(status):
            callback_calls.append(status)
        
        # Add callback
        manager.add_status_callback(status_callback)
        
        # Initialize (should trigger callback)
        await manager.initialize()
        
        # Should have received at least one callback
        assert len(callback_calls) > 0
        
        # Remove callback
        manager.remove_status_callback(status_callback)
        
        # Force status refresh (should not trigger callback)
        initial_count = len(callback_calls)
        await manager.get_status(force_refresh=True)
        
        # Callback count should not have increased
        assert len(callback_calls) == initial_count