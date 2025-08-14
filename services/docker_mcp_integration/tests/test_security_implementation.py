"""Tests for security implementation."""

import asyncio
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock

from core.security_manager import SecurityManager, SecurityConfig, SecurityContext, AuthenticationMethod
from core.secure_mcp_client import SecureMCPClient
from core.secure_docker_client import SecureDockerClient, SecureDockerConfig
from core.audit_logger import AuditLogger, AuditLogStorage, AuditEventType, AuditSeverity
from core.security_monitor import SecurityMonitor, AlertSeverity, ThreatLevel
from core.access_control import AccessControlManager, Permission, ResourceType
from models.mcp import MCPConnectionConfig


@pytest.fixture
def security_config():
    """Create security configuration for testing."""
    return SecurityConfig(
        enable_tls=True,
        verify_certificates=False,  # For testing
        authentication_method=AuthenticationMethod.TOKEN,
        token_secret="test_secret_key_for_testing",
        allowed_operations=["list", "get", "start", "stop", "restart"],
        enable_rate_limiting=True,
        max_requests_per_minute=10,
        max_requests_per_hour=100
    )


@pytest.fixture
def security_manager(security_config):
    """Create security manager for testing."""
    return SecurityManager(security_config)


@pytest.fixture
async def audit_storage():
    """Create audit log storage for testing."""
    storage = AuditLogStorage("test_logs/audit")
    await storage.start()
    yield storage
    await storage.stop()


@pytest.fixture
async def audit_logger(audit_storage):
    """Create audit logger for testing."""
    logger = AuditLogger(audit_storage)
    await logger.start()
    yield logger
    await logger.stop()


@pytest.fixture
def security_monitor(audit_logger):
    """Create security monitor for testing."""
    return SecurityMonitor(audit_logger)


@pytest.fixture
def access_control(security_manager, audit_logger):
    """Create access control manager for testing."""
    return AccessControlManager(security_manager, audit_logger)


class TestSecurityManager:
    """Test security manager functionality."""
    
    def test_security_manager_initialization(self, security_manager):
        """Test security manager initializes correctly."""
        assert security_manager.config.enable_tls is True
        assert security_manager.config.authentication_method == AuthenticationMethod.TOKEN
        assert security_manager.tls_context is not None
    
    def test_generate_api_token(self, security_manager):
        """Test API token generation."""
        user_id = "test_user"
        permissions = ["list", "get"]
        
        token = security_manager.generate_api_token(user_id, permissions)
        assert isinstance(token, str)
        assert len(token) > 0
        
        # Validate token
        payload = security_manager.validate_api_token(token)
        assert payload is not None
        assert payload["user_id"] == user_id
        assert payload["permissions"] == permissions
    
    def test_invalid_token_validation(self, security_manager):
        """Test validation of invalid tokens."""
        invalid_token = "invalid_token"
        payload = security_manager.validate_api_token(invalid_token)
        assert payload is None
    
    def test_authentication_request(self, security_manager):
        """Test request authentication."""
        # Generate valid token
        token = security_manager.generate_api_token("test_user", ["list"])
        
        headers = {
            "Authorization": f"Bearer {token}",
            "User-Agent": "Test Client"
        }
        
        context = security_manager.authenticate_request(headers, "127.0.0.1")
        assert context is not None
        assert context.user_id == "test_user"
        assert "list" in context.permissions
    
    def test_failed_authentication(self, security_manager):
        """Test failed authentication."""
        headers = {
            "Authorization": "Bearer invalid_token",
            "User-Agent": "Test Client"
        }
        
        context = security_manager.authenticate_request(headers, "127.0.0.1")
        assert context is None
    
    def test_operation_authorization(self, security_manager):
        """Test operation authorization."""
        context = SecurityContext(
            user_id="test_user",
            permissions=["list", "get"],
            client_ip="127.0.0.1"
        )
        
        # Authorized operation
        assert security_manager.authorize_operation(context, "list", "containers") is True
        
        # Unauthorized operation
        assert security_manager.authorize_operation(context, "remove", "containers") is False
    
    def test_docker_operation_validation(self, security_manager):
        """Test Docker operation validation."""
        # Valid operation
        is_valid, message = security_manager.validate_docker_operation(
            "start", {"container_id": "test_container_123"}
        )
        assert is_valid is True
        
        # Invalid operation (missing container ID)
        is_valid, message = security_manager.validate_docker_operation(
            "start", {}
        )
        assert is_valid is False
        assert "Container ID is required" in message
        
        # Dangerous operation
        is_valid, message = security_manager.validate_docker_operation(
            "exec", {"container_id": "test", "command": ["rm", "-rf", "/"]}
        )
        assert is_valid is False


class TestSecureMCPClient:
    """Test secure MCP client functionality."""
    
    @pytest.fixture
    def mcp_config(self):
        """Create MCP configuration for testing."""
        return MCPConnectionConfig(
            server_url="https://test-mcp-server:3000",
            timeout=30,
            enable_tls=True,
            verify_certificates=False,
            authentication_token="test_token"
        )
    
    def test_secure_mcp_client_initialization(self, mcp_config, security_manager):
        """Test secure MCP client initialization."""
        client = SecureMCPClient(mcp_config, security_manager)
        assert client.config == mcp_config
        assert client.security_manager == security_manager
        assert client.is_connected is False


class TestSecureDockerClient:
    """Test secure Docker client functionality."""
    
    @pytest.fixture
    def docker_config(self):
        """Create Docker configuration for testing."""
        return SecureDockerConfig(
            socket_path="/var/run/docker.sock",
            enable_operation_validation=True,
            enable_resource_limits=True,
            max_container_memory=1024*1024*1024,  # 1GB
            allowed_image_registries=["docker.io", "ghcr.io"]
        )
    
    def test_secure_docker_client_initialization(self, docker_config, security_manager):
        """Test secure Docker client initialization."""
        client = SecureDockerClient(docker_config, security_manager)
        assert client.secure_config == docker_config
        assert client.security_manager == security_manager
    
    def test_container_operation_validation(self, docker_config, security_manager):
        """Test container operation validation."""
        client = SecureDockerClient(docker_config, security_manager)
        
        # Valid container operation
        is_valid, error = client._validate_container_operation(
            "start_container", {"container_id": "test_container_123"}
        )
        assert is_valid is True
        
        # Invalid container ID
        is_valid, error = client._validate_container_operation(
            "start_container", {"container_id": "invalid/../id"}
        )
        assert is_valid is False
        assert "suspicious characters" in error
    
    def test_image_name_validation(self, docker_config, security_manager):
        """Test image name validation."""
        client = SecureDockerClient(docker_config, security_manager)
        
        # Valid image
        is_valid, error = client._validate_image_name("nginx:1.20")
        assert is_valid is True
        
        # Blocked pattern
        is_valid, error = client._validate_image_name("malware:latest")
        assert is_valid is False
        
        # Suspicious characters
        is_valid, error = client._validate_image_name("nginx; rm -rf /")
        assert is_valid is False


class TestAuditLogger:
    """Test audit logging functionality."""
    
    @pytest.mark.asyncio
    async def test_audit_event_logging(self, audit_logger):
        """Test audit event logging."""
        context = SecurityContext(
            user_id="test_user",
            client_ip="127.0.0.1"
        )
        
        await audit_logger.log_authentication(
            success=True,
            context=context,
            method="token"
        )
        
        await audit_logger.log_docker_operation(
            operation="start_container",
            context=context,
            resource="container:test_123",
            success=True
        )
        
        # Flush events
        await audit_logger.storage.flush()
        
        # Verify events were logged
        events = await audit_logger.get_events(limit=10)
        assert len(events) >= 2
        
        # Check authentication event
        auth_events = [e for e in events if e.get("event_type") == "authentication"]
        assert len(auth_events) >= 1
        assert auth_events[0]["user_id"] == "test_user"
        assert auth_events[0]["success"] is True
    
    @pytest.mark.asyncio
    async def test_audit_event_filtering(self, audit_logger):
        """Test audit event filtering."""
        context = SecurityContext(user_id="test_user")
        
        # Log different types of events
        await audit_logger.log_authentication(True, context)
        await audit_logger.log_authorization(False, context, "remove", "container")
        await audit_logger.log_security_violation("rate_limit", context, "Too many requests")
        
        await audit_logger.storage.flush()
        
        # Filter by event type
        auth_events = await audit_logger.get_events(
            event_type=AuditEventType.AUTHENTICATION
        )
        assert len(auth_events) >= 1
        assert all(e["event_type"] == "authentication" for e in auth_events)
        
        # Filter by severity
        warning_events = await audit_logger.get_events(
            severity=AuditSeverity.WARNING
        )
        assert len(warning_events) >= 2  # authorization failure + security violation


class TestSecurityMonitor:
    """Test security monitoring functionality."""
    
    @pytest.mark.asyncio
    async def test_security_monitor_initialization(self, security_monitor):
        """Test security monitor initialization."""
        assert len(security_monitor.rules) > 0
        assert security_monitor.monitoring_active is False
        assert security_monitor.current_threat_level == ThreatLevel.GREEN
    
    @pytest.mark.asyncio
    async def test_failed_authentication_rule(self, security_monitor, audit_logger):
        """Test failed authentication detection rule."""
        context = SecurityContext(client_ip="192.168.1.100")
        
        # Generate multiple failed authentication events
        for i in range(6):
            await audit_logger.log_authentication(
                success=False,
                context=context,
                method="token",
                error_message="Invalid token"
            )
        
        await audit_logger.storage.flush()
        
        # Get the failed authentication rule
        failed_auth_rule = next(
            rule for rule in security_monitor.rules 
            if rule.rule_id == "failed_auth"
        )
        
        # Get recent events
        events = await audit_logger.get_events(limit=100)
        
        # Evaluate rule
        alert = await failed_auth_rule.evaluate(events, {})
        
        assert alert is not None
        assert alert.alert_type == "failed_authentication"
        assert alert.severity == AlertSeverity.HIGH
        assert alert.client_ip == "192.168.1.100"


class TestAccessControl:
    """Test access control functionality."""
    
    def test_access_control_initialization(self, access_control):
        """Test access control manager initialization."""
        assert len(access_control.policies) > 0
        assert len(access_control.roles) > 0
        assert "readonly" in access_control.policies
        assert "viewer" in access_control.roles
    
    def test_user_role_assignment(self, access_control):
        """Test user role assignment."""
        user_id = "test_user"
        role_ids = ["viewer", "operator"]
        
        access_control.assign_user_role(user_id, role_ids)
        
        assignment = access_control.user_assignments.get(user_id)
        assert assignment is not None
        assert assignment.roles == role_ids
    
    def test_user_permissions(self, access_control):
        """Test user permission retrieval."""
        user_id = "test_user"
        access_control.assign_user_role(user_id, ["viewer"])
        
        permissions = access_control.get_user_permissions(user_id)
        assert Permission.CONTAINER_LIST in permissions
        assert Permission.CONTAINER_INSPECT in permissions
        assert Permission.CONTAINER_REMOVE not in permissions
    
    @pytest.mark.asyncio
    async def test_access_decision(self, access_control):
        """Test access control decision making."""
        user_id = "test_user"
        context = SecurityContext(user_id=user_id, client_ip="127.0.0.1")
        
        # Assign viewer role
        access_control.assign_user_role(user_id, ["viewer"])
        
        # Test allowed operation
        decision = await access_control.check_access(
            context,
            Permission.CONTAINER_LIST,
            ResourceType.CONTAINER,
            "test_container"
        )
        assert decision.granted is True
        
        # Test denied operation
        decision = await access_control.check_access(
            context,
            Permission.CONTAINER_REMOVE,
            ResourceType.CONTAINER,
            "test_container"
        )
        assert decision.granted is False


@pytest.mark.asyncio
async def test_security_integration(security_manager, audit_logger, security_monitor, access_control):
    """Test integration between security components."""
    
    # Start monitoring
    await security_monitor.start()
    
    try:
        # Create user and assign role
        user_id = "integration_test_user"
        context = SecurityContext(user_id=user_id, client_ip="127.0.0.1")
        access_control.assign_user_role(user_id, ["operator"])
        
        # Test successful operation
        decision = await access_control.check_access(
            context,
            Permission.CONTAINER_START,
            ResourceType.CONTAINER,
            "test_container"
        )
        assert decision.granted is True
        
        # Log the operation
        await audit_logger.log_docker_operation(
            operation="start_container",
            context=context,
            resource="container:test_container",
            success=True,
            duration_ms=150.5
        )
        
        # Simulate security violation
        await audit_logger.log_security_violation(
            violation_type="suspicious_operation",
            context=context,
            details="Attempted to access restricted resource"
        )
        
        await audit_logger.storage.flush()
        
        # Wait for monitoring to process events
        await asyncio.sleep(0.1)
        
        # Check that events were logged
        events = await audit_logger.get_events(limit=10)
        assert len(events) >= 2
        
        # Verify access control statistics
        stats = access_control.get_access_stats()
        assert stats["total_requests"] >= 1
        assert stats["granted_requests"] >= 1
        
    finally:
        await security_monitor.stop()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])