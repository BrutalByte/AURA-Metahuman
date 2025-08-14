"""Access control validation for Docker operations."""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
import structlog

from .security_manager import SecurityContext, SecurityManager
from .audit_logger import AuditLogger

logger = structlog.get_logger(__name__)


class Permission(Enum):
    """Docker operation permissions."""
    # Container permissions
    CONTAINER_LIST = "container:list"
    CONTAINER_INSPECT = "container:inspect"
    CONTAINER_START = "container:start"
    CONTAINER_STOP = "container:stop"
    CONTAINER_RESTART = "container:restart"
    CONTAINER_REMOVE = "container:remove"
    CONTAINER_LOGS = "container:logs"
    CONTAINER_STATS = "container:stats"
    CONTAINER_EXEC = "container:exec"
    CONTAINER_CREATE = "container:create"
    
    # Image permissions
    IMAGE_LIST = "image:list"
    IMAGE_INSPECT = "image:inspect"
    IMAGE_PULL = "image:pull"
    IMAGE_PUSH = "image:push"
    IMAGE_REMOVE = "image:remove"
    IMAGE_BUILD = "image:build"
    
    # Network permissions
    NETWORK_LIST = "network:list"
    NETWORK_INSPECT = "network:inspect"
    NETWORK_CREATE = "network:create"
    NETWORK_REMOVE = "network:remove"
    NETWORK_CONNECT = "network:connect"
    NETWORK_DISCONNECT = "network:disconnect"
    
    # Volume permissions
    VOLUME_LIST = "volume:list"
    VOLUME_INSPECT = "volume:inspect"
    VOLUME_CREATE = "volume:create"
    VOLUME_REMOVE = "volume:remove"
    
    # System permissions
    SYSTEM_INFO = "system:info"
    SYSTEM_VERSION = "system:version"
    SYSTEM_EVENTS = "system:events"
    SYSTEM_PING = "system:ping"
    
    # Administrative permissions
    ADMIN_CONFIG = "admin:config"
    ADMIN_USERS = "admin:users"
    ADMIN_AUDIT = "admin:audit"


class ResourceType(Enum):
    """Docker resource types."""
    CONTAINER = "container"
    IMAGE = "image"
    NETWORK = "network"
    VOLUME = "volume"
    SYSTEM = "system"


@dataclass
class AccessPolicy:
    """Access control policy."""
    policy_id: str
    name: str
    description: str
    permissions: Set[Permission]
    resource_patterns: List[str] = field(default_factory=list)
    time_restrictions: Optional[Dict[str, Any]] = None
    ip_restrictions: List[str] = field(default_factory=list)
    enabled: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class UserRole:
    """User role with permissions."""
    role_id: str
    name: str
    description: str
    policies: List[str]  # Policy IDs
    inherits_from: List[str] = field(default_factory=list)  # Parent role IDs
    enabled: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class UserAssignment:
    """User role assignment."""
    user_id: str
    roles: List[str]  # Role IDs
    direct_permissions: Set[Permission] = field(default_factory=set)
    restrictions: Dict[str, Any] = field(default_factory=dict)
    expires_at: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AccessRequest:
    """Access control request."""
    request_id: str
    user_id: str
    permission: Permission
    resource_type: ResourceType
    resource_id: str
    context: SecurityContext
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AccessDecision:
    """Access control decision."""
    request_id: str
    granted: bool
    reason: str
    matched_policies: List[str] = field(default_factory=list)
    applied_restrictions: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


class AccessControlManager:
    """Manages access control for Docker operations."""
    
    def __init__(self, security_manager: SecurityManager, audit_logger: AuditLogger):
        self.security_manager = security_manager
        self.audit_logger = audit_logger
        
        # Access control data
        self.policies: Dict[str, AccessPolicy] = {}
        self.roles: Dict[str, UserRole] = {}
        self.user_assignments: Dict[str, UserAssignment] = {}
        
        # Access decision cache
        self.decision_cache: Dict[str, AccessDecision] = {}
        self.cache_ttl = 300  # 5 minutes
        
        # Access statistics
        self.access_stats = {
            "total_requests": 0,
            "granted_requests": 0,
            "denied_requests": 0,
            "cached_decisions": 0
        }
        
        # Initialize default policies and roles
        self._initialize_default_access_control()

    def _initialize_default_access_control(self):
        """Initialize default access control policies and roles."""
        
        # Default policies
        self._create_default_policies()
        
        # Default roles
        self._create_default_roles()

    def _create_default_policies(self):
        """Create default access policies."""
        
        # Read-only policy
        readonly_policy = AccessPolicy(
            policy_id="readonly",
            name="Read-Only Access",
            description="Allows read-only operations on Docker resources",
            permissions={
                Permission.CONTAINER_LIST,
                Permission.CONTAINER_INSPECT,
                Permission.CONTAINER_LOGS,
                Permission.CONTAINER_STATS,
                Permission.IMAGE_LIST,
                Permission.IMAGE_INSPECT,
                Permission.NETWORK_LIST,
                Permission.NETWORK_INSPECT,
                Permission.VOLUME_LIST,
                Permission.VOLUME_INSPECT,
                Permission.SYSTEM_INFO,
                Permission.SYSTEM_VERSION,
                Permission.SYSTEM_PING
            }
        )
        
        # Container management policy
        container_mgmt_policy = AccessPolicy(
            policy_id="container_management",
            name="Container Management",
            description="Allows container lifecycle management operations",
            permissions={
                Permission.CONTAINER_LIST,
                Permission.CONTAINER_INSPECT,
                Permission.CONTAINER_START,
                Permission.CONTAINER_STOP,
                Permission.CONTAINER_RESTART,
                Permission.CONTAINER_LOGS,
                Permission.CONTAINER_STATS,
                Permission.SYSTEM_PING
            }
        )
        
        # Full Docker access policy
        full_access_policy = AccessPolicy(
            policy_id="full_access",
            name="Full Docker Access",
            description="Allows all Docker operations",
            permissions=set(Permission)
        )
        
        # AURA service policy (restricted to AURA containers)
        aura_service_policy = AccessPolicy(
            policy_id="aura_service",
            name="AURA Service Access",
            description="Allows operations on AURA service containers only",
            permissions={
                Permission.CONTAINER_LIST,
                Permission.CONTAINER_INSPECT,
                Permission.CONTAINER_START,
                Permission.CONTAINER_STOP,
                Permission.CONTAINER_RESTART,
                Permission.CONTAINER_LOGS,
                Permission.CONTAINER_STATS,
                Permission.SYSTEM_INFO,
                Permission.SYSTEM_PING
            },
            resource_patterns=[
                "aura-*",
                "*_service",
                "llm_service",
                "speech_service",
                "memory_service",
                "knowledge_service",
                "search_service",
                "avatar_service",
                "docker_mcp_integration"
            ]
        )
        
        self.policies.update({
            "readonly": readonly_policy,
            "container_management": container_mgmt_policy,
            "full_access": full_access_policy,
            "aura_service": aura_service_policy
        })

    def _create_default_roles(self):
        """Create default user roles."""
        
        # Viewer role
        viewer_role = UserRole(
            role_id="viewer",
            name="Viewer",
            description="Read-only access to Docker resources",
            policies=["readonly"]
        )
        
        # Operator role
        operator_role = UserRole(
            role_id="operator",
            name="Operator",
            description="Can manage containers but not create/remove them",
            policies=["readonly", "container_management"]
        )
        
        # AURA service role
        aura_service_role = UserRole(
            role_id="aura_service",
            name="AURA Service",
            description="Can manage AURA service containers",
            policies=["aura_service"]
        )
        
        # Administrator role
        admin_role = UserRole(
            role_id="admin",
            name="Administrator",
            description="Full access to all Docker operations",
            policies=["full_access"]
        )
        
        self.roles.update({
            "viewer": viewer_role,
            "operator": operator_role,
            "aura_service": aura_service_role,
            "admin": admin_role
        })

    async def check_access(
        self, 
        context: SecurityContext, 
        permission: Permission, 
        resource_type: ResourceType,
        resource_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> AccessDecision:
        """Check if user has access to perform operation."""
        
        request_id = f"access_{int(time.time())}_{context.user_id or 'anonymous'}"
        
        request = AccessRequest(
            request_id=request_id,
            user_id=context.user_id or "anonymous",
            permission=permission,
            resource_type=resource_type,
            resource_id=resource_id,
            context=context,
            metadata=metadata or {}
        )
        
        self.access_stats["total_requests"] += 1
        
        # Check cache first
        cache_key = self._get_cache_key(request)
        cached_decision = self._get_cached_decision(cache_key)
        
        if cached_decision:
            self.access_stats["cached_decisions"] += 1
            
            await self.audit_logger.log_authorization(
                cached_decision.granted,
                context,
                permission.value,
                f"{resource_type.value}:{resource_id}",
                None if cached_decision.granted else cached_decision.reason
            )
            
            return cached_decision
        
        # Make access decision
        decision = await self._make_access_decision(request)
        
        # Cache decision
        self._cache_decision(cache_key, decision)
        
        # Update statistics
        if decision.granted:
            self.access_stats["granted_requests"] += 1
        else:
            self.access_stats["denied_requests"] += 1
        
        # Log decision
        await self.audit_logger.log_authorization(
            decision.granted,
            context,
            permission.value,
            f"{resource_type.value}:{resource_id}",
            None if decision.granted else decision.reason
        )
        
        return decision

    async def _make_access_decision(self, request: AccessRequest) -> AccessDecision:
        """Make access control decision."""
        
        user_id = request.user_id
        
        # Get user assignment
        user_assignment = self.user_assignments.get(user_id)
        if not user_assignment:
            return AccessDecision(
                request_id=request.request_id,
                granted=False,
                reason="User not found or not assigned any roles"
            )
        
        # Check if assignment is expired
        if user_assignment.expires_at and user_assignment.expires_at < datetime.utcnow():
            return AccessDecision(
                request_id=request.request_id,
                granted=False,
                reason="User role assignment has expired"
            )
        
        # Check direct permissions first
        if request.permission in user_assignment.direct_permissions:
            # Still need to check resource restrictions
            if await self._check_resource_access(request, user_assignment.restrictions):
                return AccessDecision(
                    request_id=request.request_id,
                    granted=True,
                    reason="Direct permission granted",
                    applied_restrictions=user_assignment.restrictions
                )
        
        # Check role-based permissions
        all_permissions = set()
        matched_policies = []
        
        for role_id in user_assignment.roles:
            role = self.roles.get(role_id)
            if not role or not role.enabled:
                continue
            
            # Get permissions from role policies
            role_permissions, role_policies = await self._get_role_permissions(role)
            all_permissions.update(role_permissions)
            matched_policies.extend(role_policies)
        
        # Check if permission is granted
        if request.permission not in all_permissions:
            return AccessDecision(
                request_id=request.request_id,
                granted=False,
                reason=f"Permission {request.permission.value} not granted by any role"
            )
        
        # Check resource-level access
        if not await self._check_resource_access(request, user_assignment.restrictions):
            return AccessDecision(
                request_id=request.request_id,
                granted=False,
                reason="Resource access denied by policy restrictions",
                matched_policies=matched_policies
            )
        
        # Check time restrictions
        if not await self._check_time_restrictions(request, user_assignment.restrictions):
            return AccessDecision(
                request_id=request.request_id,
                granted=False,
                reason="Access denied due to time restrictions",
                matched_policies=matched_policies
            )
        
        # Check IP restrictions
        if not await self._check_ip_restrictions(request, user_assignment.restrictions):
            return AccessDecision(
                request_id=request.request_id,
                granted=False,
                reason="Access denied due to IP restrictions",
                matched_policies=matched_policies
            )
        
        return AccessDecision(
            request_id=request.request_id,
            granted=True,
            reason="Access granted by role-based permissions",
            matched_policies=matched_policies,
            applied_restrictions=user_assignment.restrictions
        )

    async def _get_role_permissions(self, role: UserRole) -> Tuple[Set[Permission], List[str]]:
        """Get all permissions for a role including inherited permissions."""
        
        permissions = set()
        policies = []
        
        # Get permissions from role policies
        for policy_id in role.policies:
            policy = self.policies.get(policy_id)
            if policy and policy.enabled:
                permissions.update(policy.permissions)
                policies.append(policy_id)
        
        # Get permissions from inherited roles
        for parent_role_id in role.inherits_from:
            parent_role = self.roles.get(parent_role_id)
            if parent_role and parent_role.enabled:
                parent_permissions, parent_policies = await self._get_role_permissions(parent_role)
                permissions.update(parent_permissions)
                policies.extend(parent_policies)
        
        return permissions, policies

    async def _check_resource_access(self, request: AccessRequest, restrictions: Dict[str, Any]) -> bool:
        """Check if user can access specific resource."""
        
        # Check resource patterns from policies
        for policy_id in restrictions.get("allowed_policies", []):
            policy = self.policies.get(policy_id)
            if not policy or not policy.enabled:
                continue
            
            # Check resource patterns
            if policy.resource_patterns:
                resource_name = request.resource_id
                
                for pattern in policy.resource_patterns:
                    if self._match_pattern(resource_name, pattern):
                        return True
                
                # If patterns exist but none match, deny access
                return False
        
        # Check explicit resource restrictions
        blocked_resources = restrictions.get("blocked_resources", [])
        if request.resource_id in blocked_resources:
            return False
        
        allowed_resources = restrictions.get("allowed_resources", [])
        if allowed_resources and request.resource_id not in allowed_resources:
            return False
        
        return True

    async def _check_time_restrictions(self, request: AccessRequest, restrictions: Dict[str, Any]) -> bool:
        """Check time-based access restrictions."""
        
        time_restrictions = restrictions.get("time_restrictions")
        if not time_restrictions:
            return True
        
        current_time = datetime.utcnow()
        
        # Check allowed hours
        allowed_hours = time_restrictions.get("allowed_hours")
        if allowed_hours:
            current_hour = current_time.hour
            if current_hour not in allowed_hours:
                return False
        
        # Check allowed days of week
        allowed_days = time_restrictions.get("allowed_days")
        if allowed_days:
            current_day = current_time.weekday()  # 0 = Monday
            if current_day not in allowed_days:
                return False
        
        # Check date range
        start_date = time_restrictions.get("start_date")
        end_date = time_restrictions.get("end_date")
        
        if start_date and current_time < datetime.fromisoformat(start_date):
            return False
        
        if end_date and current_time > datetime.fromisoformat(end_date):
            return False
        
        return True

    async def _check_ip_restrictions(self, request: AccessRequest, restrictions: Dict[str, Any]) -> bool:
        """Check IP-based access restrictions."""
        
        client_ip = request.context.client_ip
        if not client_ip:
            return True
        
        # Check blocked IPs
        blocked_ips = restrictions.get("blocked_ips", [])
        if client_ip in blocked_ips:
            return False
        
        # Check allowed IPs
        allowed_ips = restrictions.get("allowed_ips", [])
        if allowed_ips and client_ip not in allowed_ips:
            return False
        
        return True

    def _match_pattern(self, text: str, pattern: str) -> bool:
        """Simple pattern matching with wildcards."""
        
        if "*" not in pattern:
            return text == pattern
        
        # Simple wildcard matching
        parts = pattern.split("*")
        if not text.startswith(parts[0]):
            return False
        
        text = text[len(parts[0]):]
        
        for part in parts[1:-1]:
            if part not in text:
                return False
            text = text[text.index(part) + len(part):]
        
        if parts[-1] and not text.endswith(parts[-1]):
            return False
        
        return True

    def _get_cache_key(self, request: AccessRequest) -> str:
        """Generate cache key for access request."""
        
        return f"{request.user_id}:{request.permission.value}:{request.resource_type.value}:{request.resource_id}"

    def _get_cached_decision(self, cache_key: str) -> Optional[AccessDecision]:
        """Get cached access decision."""
        
        decision = self.decision_cache.get(cache_key)
        if not decision:
            return None
        
        # Check if cache entry is expired
        if (datetime.utcnow() - decision.timestamp).total_seconds() > self.cache_ttl:
            del self.decision_cache[cache_key]
            return None
        
        return decision

    def _cache_decision(self, cache_key: str, decision: AccessDecision):
        """Cache access decision."""
        
        self.decision_cache[cache_key] = decision
        
        # Clean up old cache entries periodically
        if len(self.decision_cache) > 1000:
            self._cleanup_cache()

    def _cleanup_cache(self):
        """Clean up expired cache entries."""
        
        current_time = datetime.utcnow()
        expired_keys = []
        
        for key, decision in self.decision_cache.items():
            if (current_time - decision.timestamp).total_seconds() > self.cache_ttl:
                expired_keys.append(key)
        
        for key in expired_keys:
            del self.decision_cache[key]

    # Management methods
    
    def assign_user_role(self, user_id: str, role_ids: List[str], expires_at: Optional[datetime] = None):
        """Assign roles to a user."""
        
        assignment = UserAssignment(
            user_id=user_id,
            roles=role_ids,
            expires_at=expires_at
        )
        
        self.user_assignments[user_id] = assignment
        
        # Clear cache for this user
        self._clear_user_cache(user_id)
        
        logger.info("User roles assigned", user_id=user_id, roles=role_ids)

    def revoke_user_roles(self, user_id: str):
        """Revoke all roles from a user."""
        
        if user_id in self.user_assignments:
            del self.user_assignments[user_id]
            self._clear_user_cache(user_id)
            logger.info("User roles revoked", user_id=user_id)

    def add_user_permission(self, user_id: str, permission: Permission):
        """Add direct permission to user."""
        
        assignment = self.user_assignments.get(user_id)
        if not assignment:
            assignment = UserAssignment(user_id=user_id, roles=[])
            self.user_assignments[user_id] = assignment
        
        assignment.direct_permissions.add(permission)
        assignment.updated_at = datetime.utcnow()
        
        self._clear_user_cache(user_id)
        
        logger.info("Direct permission added", user_id=user_id, permission=permission.value)

    def remove_user_permission(self, user_id: str, permission: Permission):
        """Remove direct permission from user."""
        
        assignment = self.user_assignments.get(user_id)
        if assignment and permission in assignment.direct_permissions:
            assignment.direct_permissions.remove(permission)
            assignment.updated_at = datetime.utcnow()
            
            self._clear_user_cache(user_id)
            
            logger.info("Direct permission removed", user_id=user_id, permission=permission.value)

    def _clear_user_cache(self, user_id: str):
        """Clear cache entries for a specific user."""
        
        keys_to_remove = [key for key in self.decision_cache.keys() if key.startswith(f"{user_id}:")]
        for key in keys_to_remove:
            del self.decision_cache[key]

    def get_user_permissions(self, user_id: str) -> Set[Permission]:
        """Get all permissions for a user."""
        
        assignment = self.user_assignments.get(user_id)
        if not assignment:
            return set()
        
        permissions = assignment.direct_permissions.copy()
        
        # Add role-based permissions
        for role_id in assignment.roles:
            role = self.roles.get(role_id)
            if role and role.enabled:
                for policy_id in role.policies:
                    policy = self.policies.get(policy_id)
                    if policy and policy.enabled:
                        permissions.update(policy.permissions)
        
        return permissions

    def get_access_stats(self) -> Dict[str, Any]:
        """Get access control statistics."""
        
        return {
            **self.access_stats,
            "cache_size": len(self.decision_cache),
            "users": len(self.user_assignments),
            "roles": len(self.roles),
            "policies": len(self.policies),
            "success_rate": (
                self.access_stats["granted_requests"] / 
                max(1, self.access_stats["total_requests"])
            )
        }