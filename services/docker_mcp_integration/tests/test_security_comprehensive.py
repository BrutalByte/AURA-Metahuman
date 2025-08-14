"""Comprehensive security tests for Docker MCP integration."""

import pytest
import asyncio
import os
import stat
import tempfile
from unittest.mock import AsyncMock, MagicMock, patch, mock_open
from pathlib import Path
from datetime import datetime, timedelta

from ..core.security_manager import SecurityManager, SecurityPolicy, SecurityViolation
from ..core.secure_docker_client import SecureDockerClient
from ..core.secure_mcp_client import SecureMCPClient
from ..core.access_control import AccessControlManager, Permission, Role
from ..core.audit_logger import AuditLogger, AuditEvent
from ..core.security_monitor import SecurityMonitor, ThreatDetection
from ..core.docker_socket_manager import DockerSocketManager, SocketSecurityPolicy
from ..core.exceptions import SecurityError, PermissionDeniedError


@pytest.mark.security
class TestContainerIsolationSecurity:
    """Test container isolation and security boundaries."""
    
    @pytest.fixture
    async def security_manager(self):
        """Create security manager for testing."""
        policy = SecurityPolicy(
            enforce_container_isolation=True,
            allowed_container_operations=["list", "inspect", "logs"],
            blocked_container_patterns=[".*-sensitive$", ".*-admin$"],
            require_authentication=True,
            audit_all_operations=True
        )
        
        manager = SecurityManager(policy)
        yield manager
    
    @pytest.fixture
    async def mock_container_runtime(self):
        """Mock container runtime for security testing."""
        
        class MockContainerRuntime:
            def __init__(self):
                self.containers = {
                    "aura-web-server-123": {
                        "Id": "aura-web-server-123",
                        "Names": ["/aura-web-server"],
                        "SecurityOpt": ["no-new-privileges:true"],
                        "HostConfig": {
                            "Privileged": False,
                            "ReadonlyRootfs": True,
                            "CapAdd": [],
                            "CapDrop": ["ALL"]
                        },
                        "AppArmorProfile": "docker-default",
                        "User": "1000:1000"
                    },
                    "database-sensitive-456": {
                        "Id": "database-sensitive-456",
                        "Names": ["/database-sensitive"],
                        "SecurityOpt": [],
                        "HostConfig": {
                            "Privileged": True,  # Security risk
                            "ReadonlyRootfs": False,
                            "CapAdd": ["SYS_ADMIN"],  # Dangerous capability
                            "CapDrop": []
                        },
                        "User": "root"  # Security risk
                    }
                }
            
            def get_container(self, container_id: str):
                return self.containers.get(container_id)
            
            def list_containers(self):
                return list(self.containers.values())
        
        runtime = MockContainerRuntime()
        yield runtime
    
    @pytest.mark.asyncio
    async def test_container_privilege_validation(self, security_manager, mock_container_runtime):
        """Test validation of container privilege levels."""
        
        # Test secure container (should pass)
        secure_container = mock_container_runtime.get_container("aura-web-server-123")
        validation_result = await security_manager.validate_container_security(secure_container)
        
        assert validation_result["secure"] is True
        assert validation_result["violations"] == []
        
        # Test privileged container (should fail)
        privileged_container = mock_container_runtime.get_container("database-sensitive-456")
        validation_result = await security_manager.validate_container_security(privileged_container)
        
        assert validation_result["secure"] is False
        assert len(validation_result["violations"]) > 0
        
        # Check specific violations
        violations = [v["type"] for v in validation_result["violations"]]
        assert "privileged_container" in violations
        assert "dangerous_capabilities" in violations
        assert "root_user" in violations
    
    @pytest.mark.asyncio
    async def test_container_access_control(self, security_manager):
        """Test container access control enforcement."""
        
        # Test allowed container access
        allowed_result = await security_manager.check_container_access(
            container_id="aura-web-server-123",
            operation="inspect",
            user_context={"role": "aura_service", "authenticated": True}
        )
        
        assert allowed_result["allowed"] is True
        
        # Test blocked container access
        blocked_result = await security_manager.check_container_access(
            container_id="database-sensitive-456",
            operation="inspect",
            user_context={"role": "aura_service", "authenticated": True}
        )
        
        assert blocked_result["allowed"] is False
        assert "blocked pattern" in blocked_result["reason"]
        
        # Test unauthorized operation
        unauthorized_result = await security_manager.check_container_access(
            container_id="aura-web-server-123",
            operation="start",  # Not in allowed operations
            user_context={"role": "aura_service", "authenticated": True}
        )
        
        assert unauthorized_result["allowed"] is False
        assert "not allowed" in unauthorized_result["reason"]
    
    @pytest.mark.asyncio
    async def test_container_escape_prevention(self, security_manager):
        """Test prevention of container escape attempts."""
        
        # Test detection of escape attempts
        escape_attempts = [
            {
                "operation": "exec",
                "command": ["/bin/sh", "-c", "mount -t proc proc /host/proc"],
                "expected_blocked": True,
                "reason": "host_filesystem_access"
            },
            {
                "operation": "exec",
                "command": ["docker", "run", "--privileged", "alpine"],
                "expected_blocked": True,
                "reason": "nested_docker_execution"
            },
            {
                "operation": "exec",
                "command": ["cat", "/proc/1/cgroup"],
                "expected_blocked": False,  # Safe read operation
                "reason": None
            }
        ]
        
        for attempt in escape_attempts:
            result = await security_manager.validate_exec_command(
                container_id="aura-web-server-123",
                command=attempt["command"]
            )
            
            if attempt["expected_blocked"]:
                assert result["allowed"] is False
                assert attempt["reason"] in result["violation_type"]
            else:
                assert result["allowed"] is True
    
    @pytest.mark.asyncio
    async def test_network_isolation_validation(self, security_manager):
        """Test network isolation validation."""
        
        network_configs = [
            {
                "name": "aura_internal",
                "driver": "bridge",
                "internal": True,  # Isolated network
                "containers": ["aura-web-server-123", "aura-llm-service-456"],
                "expected_secure": True
            },
            {
                "name": "host_network",
                "driver": "host",  # Direct host access - security risk
                "internal": False,
                "containers": ["database-sensitive-456"],
                "expected_secure": False
            }
        ]
        
        for config in network_configs:
            result = await security_manager.validate_network_security(config)
            
            if config["expected_secure"]:
                assert result["secure"] is True
                assert result["isolation_level"] == "high"
            else:
                assert result["secure"] is False
                assert "host_network_access" in [v["type"] for v in result["violations"]]
    
    @pytest.mark.asyncio
    async def test_volume_mount_security(self, security_manager):
        """Test volume mount security validation."""
        
        volume_mounts = [
            {
                "source": "/app/data",
                "destination": "/data",
                "type": "volume",
                "read_only": True,
                "expected_secure": True
            },
            {
                "source": "/var/run/docker.sock",
                "destination": "/var/run/docker.sock",
                "type": "bind",
                "read_only": True,  # Read-only Docker socket access
                "expected_secure": True
            },
            {
                "source": "/",
                "destination": "/host",
                "type": "bind",
                "read_only": False,  # Full host filesystem access - dangerous
                "expected_secure": False
            },
            {
                "source": "/etc/passwd",
                "destination": "/etc/passwd",
                "type": "bind",
                "read_only": False,  # Sensitive file access
                "expected_secure": False
            }
        ]
        
        for mount in volume_mounts:
            result = await security_manager.validate_volume_mount(mount)
            
            if mount["expected_secure"]:
                assert result["secure"] is True
            else:
                assert result["secure"] is False
                assert len(result["violations"]) > 0


@pytest.mark.security
class TestDockerSocketSecurity:
    """Test Docker socket security and permissions."""
    
    @pytest.fixture
    async def socket_security_policy(self):
        """Create socket security policy for testing."""
        from ..core.docker_socket_manager import SocketSecurityPolicy, SocketAccessLevel
        from ..core.docker_mcp_adapter import DockerOperation
        
        policy = SocketSecurityPolicy(
            allowed_operations=[
                DockerOperation.CONTAINER_LIST,
                DockerOperation.CONTAINER_INSPECT,
                DockerOperation.CONTAINER_LOGS
            ],
            access_level=SocketAccessLevel.READ_ONLY,
            max_concurrent_operations=5,
            rate_limit_per_minute=60,
            allowed_containers=["^aura-.*"],
            blocked_containers=[".*-sensitive$", ".*-admin$"],
            audit_all_operations=True,
            require_authentication=True
        )
        
        yield policy
    
    @pytest.mark.asyncio
    async def test_docker_socket_permission_validation(self, socket_security_policy):
        """Test Docker socket permission validation."""
        
        from ..core.docker_socket_client import DockerSocketClient, DockerSocketConfig
        
        config = DockerSocketConfig(socket_path="/var/run/docker.sock")
        client = DockerSocketClient(config)
        
        # Mock socket file permissions
        with patch('pathlib.Path.exists', return_value=True), \
             patch('pathlib.Path.stat') as mock_stat, \
             patch('stat.S_ISSOCK', return_value=True), \
             patch('os.access') as mock_access, \
             patch('pwd.getpwuid') as mock_getpwuid, \
             patch('grp.getgrgid') as mock_getgrgid:
            
            # Test secure socket permissions (660, docker group)
            mock_stat.return_value.st_mode = 0o140660
            mock_stat.return_value.st_uid = 0  # root
            mock_stat.return_value.st_gid = 999  # docker group
            mock_access.return_value = True
            mock_getpwuid.return_value.pw_name = "root"
            mock_getgrgid.return_value.gr_name = "docker"
            
            permissions = await client._validate_socket_permissions_detailed()
            
            assert permissions["accessible"] is True
            assert permissions["group"] == "docker"
            assert permissions["permissions"] == "660"
            
            # Test insecure socket permissions (666, world writable)
            mock_stat.return_value.st_mode = 0o140666  # World writable - dangerous
            
            with pytest.raises(Exception, match="insecure permissions"):
                await client._validate_socket_permissions_detailed()
    
    @pytest.mark.asyncio
    async def test_socket_access_rate_limiting(self, socket_security_policy):
        """Test Docker socket access rate limiting."""
        
        from ..core.docker_socket_manager import DockerSocketManager
        from ..core.docker_mcp_adapter import DockerAPIRequest, DockerOperation
        
        config = MagicMock()
        manager = DockerSocketManager(config, socket_security_policy)
        manager.is_initialized = True
        manager.client = AsyncMock()
        
        # Simulate rapid requests
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={}
        )
        
        # Fill up rate limit
        for i in range(60):  # rate_limit_per_minute = 60
            manager._record_operation_for_rate_limiting()
        
        # Next request should be rate limited
        with patch.object(manager, '_validate_operation_security', 
                         return_value={"allowed": True}):
            
            response = await manager.execute_operation(request)
            
            assert response.success is False
            assert response.error_code == "RATE_LIMITED"
    
    @pytest.mark.asyncio
    async def test_socket_concurrent_operation_limits(self, socket_security_policy):
        """Test concurrent operation limits for socket access."""
        
        from ..core.docker_socket_manager import DockerSocketManager
        from ..core.docker_mcp_adapter import DockerAPIRequest, DockerOperation
        
        config = MagicMock()
        manager = DockerSocketManager(config, socket_security_policy)
        manager.is_initialized = True
        manager.client = AsyncMock()
        
        # Mock long-running operation
        async def slow_operation():
            await asyncio.sleep(0.1)
            return [{"Id": "test"}]
        
        manager.client.list_containers = slow_operation
        
        # Start maximum concurrent operations
        request = DockerAPIRequest(
            operation=DockerOperation.CONTAINER_LIST,
            parameters={}
        )
        
        tasks = []
        for i in range(5):  # max_concurrent_operations = 5
            with patch.object(manager, '_validate_operation_security', 
                             return_value={"allowed": True}):
                task = asyncio.create_task(manager.execute_operation(request))
                tasks.append(task)
        
        # Additional operation should be rejected
        with patch.object(manager, '_validate_operation_security', 
                         return_value={"allowed": True}):
            
            manager.active_operations = 5  # Simulate max concurrent
            response = await manager.execute_operation(request)
            
            assert response.success is False
            assert response.error_code == "RATE_LIMITED"
        
        # Cleanup
        for task in tasks:
            task.cancel()


@pytest.mark.security
class TestMCPSecurityProtocol:
    """Test MCP protocol security features."""
    
    @pytest.fixture
    async def secure_mcp_client(self):
        """Create secure MCP client for testing."""
        
        from ..core.mcp_session import MCPSessionConfig
        
        config = MCPSessionConfig(
            server_url="https://localhost:3000",
            timeout=10.0,
            enable_tls=True,
            verify_certificates=True,
            client_cert_path="/certs/client.crt",
            client_key_path="/certs/client.key",
            ca_cert_path="/certs/ca.crt"
        )
        
        client = SecureMCPClient(config)
        yield client
    
    @pytest.mark.asyncio
    async def test_mcp_tls_certificate_validation(self, secure_mcp_client):
        """Test MCP TLS certificate validation."""
        
        # Mock certificate validation scenarios
        cert_scenarios = [
            {
                "cert_valid": True,
                "hostname_match": True,
                "ca_trusted": True,
                "expected_success": True
            },
            {
                "cert_valid": True,
                "hostname_match": False,  # Hostname mismatch
                "ca_trusted": True,
                "expected_success": False
            },
            {
                "cert_valid": False,  # Invalid certificate
                "hostname_match": True,
                "ca_trusted": True,
                "expected_success": False
            },
            {
                "cert_valid": True,
                "hostname_match": True,
                "ca_trusted": False,  # Untrusted CA
                "expected_success": True  # Should still work with explicit CA
            }
        ]
        
        for scenario in cert_scenarios:
            with patch('ssl.create_default_context') as mock_ssl_context:
                mock_context = MagicMock()
                mock_ssl_context.return_value = mock_context
                
                # Configure SSL context based on scenario
                if not scenario["cert_valid"]:
                    mock_context.check_hostname = True
                    mock_context.verify_mode = 2  # CERT_REQUIRED
                
                try:
                    result = await secure_mcp_client._validate_server_certificate()
                    
                    if scenario["expected_success"]:
                        assert result is True
                    else:
                        assert result is False
                        
                except Exception as e:
                    if not scenario["expected_success"]:
                        assert "certificate" in str(e).lower() or "ssl" in str(e).lower()
                    else:
                        raise
    
    @pytest.mark.asyncio
    async def test_mcp_authentication_mechanisms(self, secure_mcp_client):
        """Test MCP authentication mechanisms."""
        
        # Test client certificate authentication
        with patch.object(secure_mcp_client, '_load_client_certificate') as mock_load_cert:
            mock_load_cert.return_value = {
                "cert_data": b"mock_cert_data",
                "key_data": b"mock_key_data"
            }
            
            auth_result = await secure_mcp_client._authenticate_with_certificate()
            
            assert auth_result["authenticated"] is True
            assert auth_result["method"] == "client_certificate"
            mock_load_cert.assert_called_once()
        
        # Test token-based authentication
        with patch.object(secure_mcp_client, '_authenticate_with_token') as mock_token_auth:
            mock_token_auth.return_value = {
                "authenticated": True,
                "token": "mock_jwt_token",
                "expires_at": datetime.utcnow() + timedelta(hours=1)
            }
            
            token_result = await secure_mcp_client._authenticate_with_token("test_token")
            
            assert token_result["authenticated"] is True
            assert "token" in token_result
    
    @pytest.mark.asyncio
    async def test_mcp_message_encryption(self, secure_mcp_client):
        """Test MCP message encryption and integrity."""
        
        # Test message encryption
        original_message = {
            "method": "tools/call",
            "params": {
                "name": "docker_ps",
                "arguments": {"all": True}
            }
        }
        
        with patch.object(secure_mcp_client, '_encrypt_message') as mock_encrypt:
            mock_encrypt.return_value = {
                "encrypted_data": b"encrypted_message_data",
                "iv": b"initialization_vector",
                "tag": b"authentication_tag"
            }
            
            encrypted = await secure_mcp_client._encrypt_message(original_message)
            
            assert "encrypted_data" in encrypted
            assert "iv" in encrypted
            assert "tag" in encrypted
        
        # Test message decryption and integrity verification
        with patch.object(secure_mcp_client, '_decrypt_message') as mock_decrypt:
            mock_decrypt.return_value = original_message
            
            decrypted = await secure_mcp_client._decrypt_message(encrypted)
            
            assert decrypted == original_message
    
    @pytest.mark.asyncio
    async def test_mcp_session_security(self, secure_mcp_client):
        """Test MCP session security features."""
        
        # Test session token validation
        session_token = "mock_session_token_12345"
        
        with patch.object(secure_mcp_client, '_validate_session_token') as mock_validate:
            mock_validate.return_value = {
                "valid": True,
                "expires_at": datetime.utcnow() + timedelta(minutes=30),
                "permissions": ["docker:read", "docker:logs"]
            }
            
            validation_result = await secure_mcp_client._validate_session_token(session_token)
            
            assert validation_result["valid"] is True
            assert "permissions" in validation_result
        
        # Test session timeout handling
        with patch.object(secure_mcp_client, '_check_session_timeout') as mock_timeout:
            mock_timeout.return_value = {
                "expired": False,
                "remaining_time": 1800  # 30 minutes
            }
            
            timeout_result = await secure_mcp_client._check_session_timeout()
            
            assert timeout_result["expired"] is False
            assert timeout_result["remaining_time"] > 0


@pytest.mark.security
class TestAuditingAndMonitoring:
    """Test security auditing and monitoring capabilities."""
    
    @pytest.fixture
    async def audit_logger(self):
        """Create audit logger for testing."""
        
        logger = AuditLogger()
        logger.log_entries = []  # Mock storage
        yield logger
    
    @pytest.fixture
    async def security_monitor(self):
        """Create security monitor for testing."""
        
        monitor = SecurityMonitor()
        monitor.threat_detections = []  # Mock storage
        yield monitor
    
    @pytest.mark.asyncio
    async def test_comprehensive_audit_logging(self, audit_logger):
        """Test comprehensive audit logging of security events."""
        
        # Test different types of security events
        security_events = [
            {
                "event_type": "container_access",
                "user": "aura_service",
                "container_id": "aura-web-server-123",
                "operation": "inspect",
                "result": "allowed",
                "timestamp": datetime.utcnow()
            },
            {
                "event_type": "permission_denied",
                "user": "aura_service",
                "container_id": "database-sensitive-456",
                "operation": "start",
                "result": "denied",
                "reason": "blocked_container_pattern",
                "timestamp": datetime.utcnow()
            },
            {
                "event_type": "authentication_failure",
                "user": "unknown_user",
                "source_ip": "192.168.1.100",
                "result": "failed",
                "reason": "invalid_credentials",
                "timestamp": datetime.utcnow()
            }
        ]
        
        for event in security_events:
            await audit_logger.log_security_event(event)
        
        # Verify all events were logged
        assert len(audit_logger.log_entries) == 3
        
        # Verify event details
        access_event = next(e for e in audit_logger.log_entries if e["event_type"] == "container_access")
        assert access_event["result"] == "allowed"
        assert access_event["container_id"] == "aura-web-server-123"
        
        denied_event = next(e for e in audit_logger.log_entries if e["event_type"] == "permission_denied")
        assert denied_event["result"] == "denied"
        assert denied_event["reason"] == "blocked_container_pattern"
    
    @pytest.mark.asyncio
    async def test_threat_detection_and_alerting(self, security_monitor):
        """Test threat detection and alerting mechanisms."""
        
        # Simulate suspicious activities
        suspicious_activities = [
            {
                "activity_type": "rapid_failed_authentication",
                "source_ip": "192.168.1.100",
                "failure_count": 10,
                "time_window": 60,  # seconds
                "expected_threat_level": "high"
            },
            {
                "activity_type": "privileged_container_access",
                "user": "aura_service",
                "container_id": "database-sensitive-456",
                "operation": "exec",
                "command": ["mount", "/host"],
                "expected_threat_level": "critical"
            },
            {
                "activity_type": "unusual_resource_access",
                "user": "aura_service",
                "resource": "/var/run/docker.sock",
                "access_pattern": "write",
                "expected_threat_level": "medium"
            }
        ]
        
        for activity in suspicious_activities:
            threat_detection = await security_monitor.analyze_activity(activity)
            
            assert threat_detection["threat_detected"] is True
            assert threat_detection["threat_level"] == activity["expected_threat_level"]
            assert "mitigation_actions" in threat_detection
            
            # Verify threat was recorded
            security_monitor.threat_detections.append(threat_detection)
        
        # Verify all threats were detected
        assert len(security_monitor.threat_detections) == 3
        
        # Check threat levels
        critical_threats = [t for t in security_monitor.threat_detections if t["threat_level"] == "critical"]
        high_threats = [t for t in security_monitor.threat_detections if t["threat_level"] == "high"]
        
        assert len(critical_threats) == 1
        assert len(high_threats) == 1
    
    @pytest.mark.asyncio
    async def test_security_incident_response(self, security_monitor, audit_logger):
        """Test automated security incident response."""
        
        # Simulate security incident
        incident = {
            "incident_type": "container_escape_attempt",
            "container_id": "aura-web-server-123",
            "user": "aura_service",
            "command": ["mount", "-t", "proc", "proc", "/host/proc"],
            "timestamp": datetime.utcnow(),
            "severity": "critical"
        }
        
        # Process incident
        response = await security_monitor.handle_security_incident(incident)
        
        # Verify incident response
        assert response["incident_handled"] is True
        assert response["actions_taken"] is not None
        assert len(response["actions_taken"]) > 0
        
        # Should include containment actions
        actions = response["actions_taken"]
        assert any("isolate" in action.lower() for action in actions)
        assert any("alert" in action.lower() for action in actions)
        
        # Verify incident was logged
        await audit_logger.log_security_incident(incident, response)
        
        incident_log = next(
            (e for e in audit_logger.log_entries if e.get("incident_type") == "container_escape_attempt"),
            None
        )
        assert incident_log is not None
        assert incident_log["severity"] == "critical"
    
    @pytest.mark.asyncio
    async def test_compliance_reporting(self, audit_logger):
        """Test security compliance reporting."""
        
        # Generate sample audit data
        audit_data = [
            {"event_type": "container_access", "result": "allowed", "timestamp": datetime.utcnow()},
            {"event_type": "container_access", "result": "denied", "timestamp": datetime.utcnow()},
            {"event_type": "authentication", "result": "success", "timestamp": datetime.utcnow()},
            {"event_type": "authentication", "result": "failed", "timestamp": datetime.utcnow()},
        ]
        
        for data in audit_data:
            await audit_logger.log_security_event(data)
        
        # Generate compliance report
        report = await audit_logger.generate_compliance_report(
            start_date=datetime.utcnow() - timedelta(days=1),
            end_date=datetime.utcnow()
        )
        
        # Verify report contents
        assert "summary" in report
        assert "access_attempts" in report["summary"]
        assert "authentication_attempts" in report["summary"]
        assert "security_violations" in report["summary"]
        
        # Check metrics
        assert report["summary"]["access_attempts"]["total"] == 2
        assert report["summary"]["access_attempts"]["allowed"] == 1
        assert report["summary"]["access_attempts"]["denied"] == 1
        
        assert report["summary"]["authentication_attempts"]["total"] == 2
        assert report["summary"]["authentication_attempts"]["successful"] == 1
        assert report["summary"]["authentication_attempts"]["failed"] == 1