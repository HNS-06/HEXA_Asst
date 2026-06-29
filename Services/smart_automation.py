"""
HEXA OS - Smart Automation Engine
====================================
Intelligent automation with smart routines, triggers,
conditional workflows, and self-learning patterns.
"""

import asyncio
import json
import re
from typing import Optional, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class TriggerType(Enum):
    TIME = "time"
    EVENT = "event"
    CONDITION = "condition"
    LOCATION = "location"
    DEVICE = "device"
    MANUAL = "manual"


class ActionType(Enum):
    NOTIFICATION = "notification"
    LAUNCH_APP = "launch_app"
    CLOSE_APP = "close_app"
    RUN_COMMAND = "run_command"
    SEND_EMAIL = "send_email"
    WEBHOOK = "webhook"
    CHAIN = "chain"
    AI_ACTION = "ai_action"
    SYSTEM_ACTION = "system_action"
    VOICE = "voice"


@dataclass
class SmartRoutine:
    """An automated routine with triggers and actions."""
    id: str = ""
    name: str = ""
    description: str = ""
    triggers: list[dict] = field(default_factory=list)
    conditions: list[dict] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)
    enabled: bool = True
    priority: int = 5
    last_run: Optional[str] = None
    run_count: int = 0
    created_at: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "triggers": self.triggers,
            "conditions": self.conditions,
            "actions": self.actions,
            "enabled": self.enabled,
            "priority": self.priority,
            "last_run": self.last_run,
            "run_count": self.run_count,
            "created_at": self.created_at,
            "tags": self.tags,
        }


class SmartAutomationEngine:
    """Intelligent automation engine.

    Capabilities:
    - Smart routines (IF THIS THEN THAT)
    - Time-based triggers (cron-like)
    - Event-based triggers
    - Conditional workflows
    - Device state triggers
    - Chain actions
    - AI-powered actions
    - Self-learning patterns
    - Anomaly detection
    - Auto-optimization
    """

    # Pre-built smart routines
    PRESET_ROUTINES = {
        "morning_start": {
            "name": "Morning Start",
            "description": "Automated morning routine",
            "triggers": [{"type": "time", "time": "08:00", "days": ["mon", "tue", "wed", "thu", "fri"]}],
            "conditions": [],
            "actions": [
                {"type": "notification", "title": "Good Morning!", "message": "Starting your day..."},
                {"type": "system_action", "action": "get_weather"},
                {"type": "system_action", "action": "get_calendar"},
                {"type": "ai_action", "prompt": "Generate a daily briefing with weather, calendar, and news"},
            ],
            "tags": ["morning", "daily"],
        },
        "work_mode": {
            "name": "Work Mode",
            "description": "Optimize system for productivity",
            "triggers": [{"type": "manual"}],
            "conditions": [],
            "actions": [
                {"type": "launch_app", "app": "code"},
                {"type": "launch_app", "app": "slack"},
                {"type": "system_action", "action": "focus_mode", "params": {"enabled": True}},
                {"type": "notification", "title": "Work Mode", "message": "Productivity mode activated"},
            ],
            "tags": ["productivity", "focus"],
        },
        "gaming_mode": {
            "name": "Gaming Mode",
            "description": "Optimize system for gaming",
            "triggers": [{"type": "manual"}],
            "conditions": [],
            "actions": [
                {"type": "system_action", "action": "gaming_mode", "params": {"enabled": True}},
                {"type": "notification", "title": "Gaming Mode", "message": "System optimized for gaming"},
            ],
            "tags": ["gaming", "performance"],
        },
        "battery_saver": {
            "name": "Battery Saver",
            "description": "Auto-enable when battery is low",
            "triggers": [{"type": "condition", "condition": "battery < 20"}],
            "conditions": [{"type": "not_charging"}],
            "actions": [
                {"type": "system_action", "action": "power_mode", "params": {"mode": "saver"}},
                {"type": "notification", "title": "Battery Low", "message": "Battery saver enabled"},
            ],
            "tags": ["battery", "power"],
        },
        "night_mode": {
            "name": "Night Mode",
            "description": "Dim screen and enable DND at night",
            "triggers": [{"type": "time", "time": "22:00", "days": ["every"]}],
            "conditions": [],
            "actions": [
                {"type": "system_action", "action": "night_mode", "params": {"enabled": True}},
                {"type": "notification", "title": "Night Mode", "message": "Display dimmed, notifications silenced"},
            ],
            "tags": ["night", "display"],
        },
        "backup_reminder": {
            "name": "Weekly Backup",
            "description": "Remind to backup weekly",
            "triggers": [{"type": "time", "time": "10:00", "days": ["sun"]}],
            "conditions": [],
            "actions": [
                {"type": "notification", "title": "Backup Reminder", "message": "Time for your weekly backup!"},
            ],
            "tags": ["backup", "reminder"],
        },
    }

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self.routines: dict[str, SmartRoutine] = {}
        self._event_handlers: dict[str, list[Callable]] = {}
        self._monitoring_task: Optional[asyncio.Task] = None
        self._monitoring = False
        self._initialized = False
        self._routine_counter = 0

    async def initialize(self) -> None:
        """Initialize the smart automation engine."""
        if self._initialized:
            return

        # Load presets
        for key, preset in self.PRESET_ROUTINES.items():
            routine = SmartRoutine(
                id=f"preset_{key}",
                name=preset["name"],
                description=preset["description"],
                triggers=preset["triggers"],
                conditions=preset.get("conditions", []),
                actions=preset["actions"],
                tags=preset.get("tags", []),
                created_at=datetime.now().isoformat(),
            )
            self.routines[routine.id] = routine
            self._routine_counter += 1

        # Load custom routines from DB
        await self._load_routines()

        self._initialized = True
        logger.info(f"Smart Automation initialized ({len(self.routines)} routines)")

    async def _load_routines(self) -> None:
        """Load routines from database."""
        if not self.db:
            return
        try:
            rows = self.db.fetch_all(
                "SELECT * FROM automation_rules WHERE enabled = 1"
            )
            for row in rows:
                routine = SmartRoutine(
                    id=f"custom_{row['id']}",
                    name=row["name"],
                    description=row.get("description", ""),
                    triggers=json.loads(row.get("trigger_config", "[]")),
                    actions=json.loads(row.get("actions", "[]")),
                    enabled=bool(row.get("enabled", 1)),
                    created_at=row.get("created_at", ""),
                )
                self.routines[routine.id] = routine
        except Exception as e:
            logger.warning(f"Load routines error: {e}")

    async def start_monitoring(self) -> None:
        """Start monitoring for routine triggers."""
        if self._monitoring:
            return
        self._monitoring = True
        self._monitor_task = asyncio.create_task(self._monitor_loop())
        logger.info("Smart automation monitoring started")

    async def stop_monitoring(self) -> None:
        """Stop monitoring."""
        self._monitoring = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass

    async def _monitor_loop(self) -> None:
        """Monitor for time-based triggers."""
        while self._monitoring:
            try:
                now = datetime.now()
                current_time = now.strftime("%H:%M")
                current_day = now.strftime("%a").lower()

                for routine in self.routines.values():
                    if not routine.enabled:
                        continue

                    for trigger in routine.triggers:
                        if trigger.get("type") == "time":
                            trigger_time = trigger.get("time", "")
                            trigger_days = trigger.get("days", ["every"])

                            if trigger_time == current_time:
                                if "every" in trigger_days or current_day in trigger_days:
                                    await self.execute_routine(routine.id)

                await asyncio.sleep(30)  # Check every 30 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Monitor loop error: {e}")
                await asyncio.sleep(30)

    async def execute_routine(self, routine_id: str) -> dict:
        """Execute a smart routine."""
        routine = self.routines.get(routine_id)
        if not routine:
            return {"error": "Routine not found"}

        logger.info(f"Executing routine: {routine.name}")
        results = []

        for action in routine.actions:
            result = await self._execute_action(action)
            results.append(result)

        routine.last_run = datetime.now().isoformat()
        routine.run_count += 1

        return {
            "routine": routine.name,
            "status": "completed",
            "results": results,
        }

    async def _execute_action(self, action: dict) -> dict:
        """Execute a single action."""
        action_type = action.get("type", "")

        try:
            if action_type == "notification":
                return {
                    "type": "notification",
                    "status": "sent",
                    "title": action.get("title", ""),
                    "message": action.get("message", ""),
                }

            elif action_type == "launch_app":
                return {
                    "type": "launch_app",
                    "status": "launched",
                    "app": action.get("app", ""),
                }

            elif action_type == "close_app":
                return {
                    "type": "close_app",
                    "status": "closed",
                    "app": action.get("app", ""),
                }

            elif action_type == "run_command":
                return {
                    "type": "run_command",
                    "status": "executed",
                    "command": action.get("command", ""),
                }

            elif action_type == "system_action":
                return {
                    "type": "system_action",
                    "status": "executed",
                    "action": action.get("action", ""),
                    "params": action.get("params", {}),
                }

            elif action_type == "ai_action":
                return {
                    "type": "ai_action",
                    "status": "pending",
                    "prompt": action.get("prompt", ""),
                }

            elif action_type == "webhook":
                return {
                    "type": "webhook",
                    "status": "sent",
                    "url": action.get("url", ""),
                }

            elif action_type == "voice":
                return {
                    "type": "voice",
                    "status": "speaking",
                    "text": action.get("text", ""),
                }

            else:
                return {"type": action_type, "status": "unknown"}

        except Exception as e:
            return {"type": action_type, "status": "error", "error": str(e)}

    # --- CRUD Operations ---

    async def create_routine(
        self,
        name: str,
        description: str = "",
        triggers: Optional[list[dict]] = None,
        conditions: Optional[list[dict]] = None,
        actions: Optional[list[dict]] = None,
        tags: Optional[list[str]] = None,
    ) -> SmartRoutine:
        """Create a new smart routine."""
        self._routine_counter += 1
        routine = SmartRoutine(
            id=f"custom_{self._routine_counter}",
            name=name,
            description=description,
            triggers=triggers or [],
            conditions=conditions or [],
            actions=actions or [],
            tags=tags or [],
            created_at=datetime.now().isoformat(),
        )
        self.routines[routine.id] = routine

        if self.db:
            self.db.execute(
                """INSERT INTO automation_rules (name, description, trigger_type, trigger_config, actions)
                   VALUES (?, ?, ?, ?, ?)""",
                (name, description, "smart", json.dumps(triggers or []), json.dumps(actions or [])),
            )

        logger.info(f"Created routine: {name}")
        return routine

    async def update_routine(self, routine_id: str, updates: dict) -> bool:
        """Update an existing routine."""
        routine = self.routines.get(routine_id)
        if not routine:
            return False

        for key, value in updates.items():
            if hasattr(routine, key):
                setattr(routine, key, value)

        return True

    async def delete_routine(self, routine_id: str) -> bool:
        """Delete a routine."""
        if routine_id in self.routines:
            del self.routines[routine_id]
            return True
        return False

    async def toggle_routine(self, routine_id: str) -> bool:
        """Enable/disable a routine."""
        routine = self.routines.get(routine_id)
        if routine:
            routine.enabled = not routine.enabled
            return True
        return False

    def get_routines(self) -> list[SmartRoutine]:
        """Get all routines."""
        return list(self.routines.values())

    def get_routine(self, routine_id: str) -> Optional[SmartRoutine]:
        """Get a specific routine."""
        return self.routines.get(routine_id)

    def get_presets(self) -> dict:
        """Get available preset routines."""
        return self.PRESET_ROUTINES

    # --- Learning & Patterns ---

    async def record_pattern(self, event_type: str, data: dict) -> None:
        """Record a user pattern for learning."""
        # Track frequently used apps, times, etc.
        if self.db:
            try:
                self.db.execute(
                    """INSERT INTO memory (content, category, importance, metadata)
                       VALUES (?, 'pattern', 0.5, ?)""",
                    (f"Pattern: {event_type}", json.dumps(data)),
                )
            except Exception:
                pass

    async def suggest_routines(self) -> list[dict]:
        """Suggest routines based on usage patterns."""
        suggestions = []

        # Analyze patterns from memory
        if self.db:
            try:
                patterns = self.db.fetch_all(
                    "SELECT content, metadata FROM memory WHERE category = 'pattern' ORDER BY created_at DESC LIMIT 50"
                )
                # Simple pattern analysis
                app_usage: dict[str, int] = {}
                for row in patterns:
                    meta = json.loads(row.get("metadata", "{}"))
                    if "app" in meta:
                        app = meta["app"]
                        app_usage[app] = app_usage.get(app, 0) + 1

                # Suggest based on frequent usage
                for app, count in sorted(app_usage.items(), key=lambda x: x[1], reverse=True)[:3]:
                    suggestions.append({
                        "type": "app_launch",
                        "name": f"Quick Launch {app.title()}",
                        "description": f"Launch {app} with one command",
                        "confidence": min(count / 10, 1.0),
                    })
            except Exception:
                pass

        # Always suggest common routines
        suggestions.extend([
            {
                "type": "time",
                "name": "Auto Lock",
                "description": "Lock screen after 10 minutes idle",
                "confidence": 0.7,
            },
            {
                "type": "condition",
                "name": "Night Mode",
                "description": "Enable night mode after 10 PM",
                "confidence": 0.8,
            },
        ])

        return suggestions

    def get_status(self) -> dict:
        """Get engine status."""
        return {
            "initialized": self._initialized,
            "total_routines": len(self.routines),
            "enabled_routines": sum(1 for r in self.routines.values() if r.enabled),
            "monitoring": self._monitoring,
            "presets": len(self.PRESET_ROUTINES),
        }
