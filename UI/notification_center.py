"""
HEXA OS - Notification Center
=================================
Manages desktop notifications, alerts, and user notifications.
"""

import asyncio
import json
from typing import Optional, Callable
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class NotificationSeverity(Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    SUCCESS = "success"
    CRITICAL = "critical"


@dataclass
class Notification:
    """A notification message."""
    id: int = 0
    title: str = ""
    message: str = ""
    severity: NotificationSeverity = NotificationSeverity.INFO
    source: str = "HEXA"
    read: bool = False
    dismissed: bool = False
    actions: list[dict] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)


class NotificationCenter:
    """Manages all notifications from HEXA OS components."""

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._notifications: list[Notification] = []
        self._counter = 0
        self._callbacks: list[Callable] = []
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the notification center."""
        if self._initialized:
            return
        self._initialized = True
        logger.info("Notification Center initialized")

    async def notify(
        self,
        title: str,
        message: str,
        severity: NotificationSeverity = NotificationSeverity.INFO,
        source: str = "HEXA",
        actions: Optional[list[dict]] = None,
    ) -> Notification:
        """Send a notification."""
        self._counter += 1
        notification = Notification(
            id=self._counter,
            title=title,
            message=message,
            severity=severity,
            source=source,
            actions=actions or [],
        )

        self._notifications.append(notification)

        # Keep limited history
        max_notifs = self.config.notifications.max_notifications if self.config else 50
        if len(self._notifications) > max_notifs:
            self._notifications = self._notifications[-max_notifs:]

        # Persist to database
        if self.db:
            try:
                self.db.execute(
                    """INSERT INTO notifications (title, message, severity, source)
                       VALUES (?, ?, ?, ?)""",
                    (title, message, severity.value, source),
                )
            except Exception:
                pass

        # Notify callbacks
        for callback in self._callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(notification)
                else:
                    callback(notification)
            except Exception:
                pass

        logger.debug(f"Notification: [{severity.value}] {title}")
        return notification

    def get_unread(self) -> list[Notification]:
        """Get unread notifications."""
        return [n for n in self._notifications if not n.read]

    def mark_read(self, notification_id: int) -> bool:
        """Mark a notification as read."""
        for n in self._notifications:
            if n.id == notification_id:
                n.read = True
                return True
        return False

    def mark_all_read(self) -> None:
        """Mark all notifications as read."""
        for n in self._notifications:
            n.read = True

    def dismiss(self, notification_id: int) -> bool:
        """Dismiss a notification."""
        for n in self._notifications:
            if n.id == notification_id:
                n.dismissed = True
                return True
        return False

    def get_recent(self, limit: int = 20) -> list[dict]:
        """Get recent notifications."""
        return [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "severity": n.severity.value,
                "source": n.source,
                "read": n.read,
                "created_at": n.created_at.isoformat(),
            }
            for n in self._notifications[-limit:]
        ]

    def register_callback(self, callback: Callable) -> None:
        """Register a notification callback."""
        self._callbacks.append(callback)

    def get_status(self) -> dict:
        """Get notification center status."""
        return {
            "total": len(self._notifications),
            "unread": len(self.get_unread()),
            "initialized": self._initialized,
        }
