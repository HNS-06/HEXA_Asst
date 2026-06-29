"""
HEXA OS - Security Manager
================================
Encryption, permissions, audit logging, and plugin sandboxing.
Ensures all operations are secure and traceable.
"""

import os
import json
import hashlib
import secrets
from pathlib import Path
from typing import Optional, Any
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class PermissionLevel(Enum):
    NONE = 0
    READ = 1
    WRITE = 2
    EXECUTE = 3
    ADMIN = 4
    SYSTEM = 5


@dataclass
class Permission:
    """A specific permission grant."""
    resource: str
    level: PermissionLevel
    granted_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    granted_by: str = "system"

    @property
    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return datetime.now() > self.expires_at


@dataclass
class AuditEntry:
    """An audit log entry."""
    timestamp: datetime = field(default_factory=datetime.now)
    event_type: str = ""
    source: str = ""
    action: str = ""
    resource: str = ""
    result: str = ""
    details: dict = field(default_factory=dict)
    severity: str = "info"


@dataclass
class SecurityPolicy:
    """Security policy configuration."""
    encryption_enabled: bool = True
    audit_logging: bool = True
    permission_system: bool = True
    plugin_sandbox: bool = True
    max_plugin_permissions: int = 10
    voice_auth_enabled: bool = False
    emergency_shutdown_key: str = "ctrl+alt+shift+q"
    allowed_domains: list[str] = field(default_factory=list)
    blocked_commands: list[str] = field(default_factory=list)


class SecurityManager:
    """Manages all security aspects of HEXA OS.

    Responsibilities:
    - Data encryption/decryption
    - Permission management
    - Audit logging
    - Plugin sandboxing
    - Key management
    - Emergency shutdown
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._encryption_key: Optional[bytes] = None
        self._permissions: dict[str, list[Permission]] = {}
        self._policy = SecurityPolicy()
        self._audit_log: list[AuditEntry] = []
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize security manager."""
        if self._initialized:
            return

        if self.config:
            self._policy.encryption_enabled = self.config.security.encryption_enabled
            self._policy.audit_logging = self.config.security.audit_logging
            self._policy.permission_system = self.config.security.permission_system
            self._policy.plugin_sandbox = self.config.security.plugin_sandbox
            self._policy.max_plugin_permissions = self.config.security.max_plugin_permissions

        await self._init_encryption()
        self._initialized = True
        logger.info("Security Manager initialized")

    async def _init_encryption(self) -> None:
        """Initialize encryption key."""
        key_file = Path(os.path.expanduser("~/.HEXA/.security_key"))

        if key_file.exists():
            self._encryption_key = key_file.read_bytes()
        else:
            self._encryption_key = secrets.token_bytes(32)
            key_file.parent.mkdir(parents=True, exist_ok=True)
            key_file.write_bytes(self._encryption_key)
            # Set restrictive permissions on Windows
            try:
                import stat
                os.chmod(str(key_file), stat.S_IRUSR | stat.S_IWUSR)
            except Exception:
                pass

        logger.info("Encryption initialized")

    # â”€â”€ Encryption â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def encrypt(self, data: str) -> str:
        """Encrypt a string using Fernet symmetric encryption."""
        if not self._policy.encryption_enabled or not self._encryption_key:
            return data

        try:
            from cryptography.fernet import Fernet
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
            import base64

            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=self._encryption_key[:16],
                iterations=100000,
            )
            key = base64.urlsafe_b64encode(kdf.derive(self._encryption_key))
            fernet = Fernet(key)
            return fernet.encrypt(data.encode()).decode()

        except ImportError:
            logger.warning("cryptography not available, encryption disabled")
            return data
        except Exception as e:
            logger.error(f"Encryption error: {e}")
            return data

    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt an encrypted string."""
        if not self._policy.encryption_enabled or not self._encryption_key:
            return encrypted_data

        try:
            from cryptography.fernet import Fernet
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
            import base64

            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=self._encryption_key[:16],
                iterations=100000,
            )
            key = base64.urlsafe_b64encode(kdf.derive(self._encryption_key))
            fernet = Fernet(key)
            return fernet.decrypt(encrypted_data.encode()).decode()

        except ImportError:
            return encrypted_data
        except Exception as e:
            logger.error(f"Decryption error: {e}")
            return encrypted_data

    def hash_data(self, data: str) -> str:
        """Create a SHA-256 hash of data."""
        return hashlib.sha256(data.encode()).hexdigest()

    # â”€â”€ Permissions â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def check_permission(
        self,
        resource: str,
        required_level: PermissionLevel,
        requester: str = "system",
    ) -> bool:
        """Check if a requester has the required permission level."""
        if not self._policy.permission_system:
            return True

        permissions = self._permissions.get(requester, [])
        for perm in permissions:
            if perm.resource == resource or perm.resource == "*":
                if perm.level.value >= required_level.value and not perm.is_expired:
                    return True

        # System always has full permissions
        if requester == "system":
            return True

        self.audit_event(
            "permission_denied",
            source=requester,
            action=f"access:{resource}",
            details={"required": required_level.value},
            severity="warning",
        )
        return False

    def grant_permission(
        self,
        resource: str,
        level: PermissionLevel,
        grantee: str,
        granted_by: str = "system",
        expires_hours: Optional[int] = None,
    ) -> Permission:
        """Grant a permission to a requester."""
        expires_at = None
        if expires_hours:
            from datetime import timedelta
            expires_at = datetime.now() + timedelta(hours=expires_hours)

        perm = Permission(
            resource=resource,
            level=level,
            granted_by=granted_by,
            expires_at=expires_at,
        )

        if grantee not in self._permissions:
            self._permissions[grantee] = []
        self._permissions[grantee].append(perm)

        self.audit_event(
            "permission_granted",
            source=granted_by,
            action=f"grant:{resource}",
            details={"grantee": grantee, "level": level.value},
        )

        logger.info(f"Permission granted: {grantee} -> {resource} ({level.name})")
        return perm

    def revoke_permission(self, resource: str, grantee: str) -> bool:
        """Revoke a specific permission."""
        if grantee in self._permissions:
            before = len(self._permissions[grantee])
            self._permissions[grantee] = [
                p for p in self._permissions[grantee]
                if p.resource != resource
            ]
            revoked = before > len(self._permissions[grantee])
            if revoked:
                self.audit_event(
                    "permission_revoked",
                    action=f"revoke:{resource}",
                    details={"grantee": grantee},
                )
            return revoked
        return False

    # â”€â”€ Audit Logging â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def audit_event(
        self,
        event_type: str,
        source: str = "system",
        action: str = "",
        resource: str = "",
        result: str = "success",
        details: Optional[dict] = None,
        severity: str = "info",
    ) -> None:
        """Log a security audit event."""
        entry = AuditEntry(
            event_type=event_type,
            source=source,
            action=action,
            resource=resource,
            result=result,
            details=details or {},
            severity=severity,
        )

        self._audit_log.append(entry)

        # Keep audit log manageable
        if len(self._audit_log) > 10000:
            self._audit_log = self._audit_log[-5000:]

        # Persist to database
        if self.db:
            try:
                self.db.execute(
                    """INSERT INTO events (event_type, severity, source, message, data)
                       VALUES (?, ?, ?, ?, ?)""",
                    (event_type, severity, source,
                     f"{action} on {resource}: {result}",
                     json.dumps(details or {})),
                )
            except Exception:
                pass

        # Log to file
        log_msg = f"[AUDIT] {event_type} | {source} | {action} | {resource} | {result}"
        if severity in ("warning", "error", "critical"):
            logger.warning(log_msg)
        else:
            logger.info(log_msg)

    def get_audit_log(
        self,
        event_type: Optional[str] = None,
        source: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict]:
        """Retrieve audit log entries."""
        entries = self._audit_log

        if event_type:
            entries = [e for e in entries if e.event_type == event_type]
        if source:
            entries = [e for e in entries if e.source == source]

        return [
            {
                "timestamp": e.timestamp.isoformat(),
                "event_type": e.event_type,
                "source": e.source,
                "action": e.action,
                "resource": e.resource,
                "result": e.result,
                "severity": e.severity,
            }
            for e in entries[-limit:]
        ]

    # â”€â”€ Plugin Security â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def validate_plugin_permissions(self, plugin_permissions: list[str]) -> bool:
        """Validate that a plugin's requested permissions are within policy limits."""
        if len(plugin_permissions) > self._policy.max_plugin_permissions:
            logger.warning(
                f"Plugin requests {len(plugin_permissions)} permissions "
                f"(max: {self._policy.max_plugin_permissions})"
            )
            return False

        # Check for blocked permissions
        blocked = ["system.admin", "file.delete_all", "network.unrestricted"]
        for perm in plugin_permissions:
            if perm in blocked:
                logger.warning(f"Plugin requests blocked permission: {perm}")
                return False

        return True

    def create_plugin_sandbox(self, plugin_id: str) -> dict:
        """Create a sandbox configuration for a plugin."""
        return {
            "plugin_id": plugin_id,
            "permissions": [],
            "max_memory_mb": 256,
            "max_cpu_percent": 10,
            "network_access": False,
            "file_access": "restricted",
            "system_access": False,
            "created_at": datetime.now().isoformat(),
        }

    # â”€â”€ Emergency â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def emergency_shutdown(self) -> bool:
        """Execute emergency shutdown procedures."""
        logger.critical("EMERGENCY SHUTDOWN INITIATED")

        self.audit_event(
            "emergency_shutdown",
            source="system",
            severity="critical",
        )

        # Stop all non-essential processes
        # Clear sensitive data from memory
        # Save audit log
        # Notify user

        return True

    def get_security_status(self) -> dict:
        """Get current security status."""
        return {
            "encryption_enabled": self._policy.encryption_enabled,
            "audit_logging": self._policy.audit_logging,
            "permission_system": self._policy.permission_system,
            "plugin_sandbox": self._policy.plugin_sandbox,
            "total_permissions": sum(len(perms) for perms in self._permissions.values()),
            "audit_entries": len(self._audit_log),
            "initialized": self._initialized,
        }
