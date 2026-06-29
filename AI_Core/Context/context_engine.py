"""
HEXA OS - Context Engine
============================
Tracks and maintains system state, user context, and environmental awareness.
Provides real-time information about running applications, system resources,
active windows, clipboard content, and user activity patterns.
"""

import asyncio
import json
import time
from pathlib import Path
from typing import Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class ActivityType(Enum):
    IDLE = "idle"
    CODING = "coding"
    BROWSING = "browsing"
    READING = "reading"
    WRITING = "writing"
    MEETING = "meeting"
    GAMING = "gaming"
    WATCHING = "watching"
    TERMINAL = "terminal"
    UNKNOWN = "unknown"


@dataclass
class ApplicationState:
    """State of a running application."""
    name: str
    title: str
    pid: int
    window_handle: Optional[int] = None
    is_active: bool = False
    is_minimized: bool = False
    is_maximized: bool = False
    position: tuple[int, int] = (0, 0)
    size: tuple[int, int] = (0, 0)
    memory_mb: float = 0.0
    cpu_percent: float = 0.0
    started_at: Optional[datetime] = None
    last_interacted: Optional[datetime] = None


@dataclass
class SystemState:
    """Current system resource state."""
    cpu_percent: float = 0.0
    ram_percent: float = 0.0
    ram_used_gb: float = 0.0
    ram_total_gb: float = 0.0
    disk_percent: float = 0.0
    disk_used_gb: float = 0.0
    disk_total_gb: float = 0.0
    gpu_percent: float = 0.0
    gpu_memory_percent: float = 0.0
    battery_percent: Optional[float] = None
    battery_charging: bool = False
    temperature: Optional[float] = None
    network_up_speed: float = 0.0
    network_down_speed: float = 0.0
    uptime_seconds: float = 0.0
    active_window: Optional[str] = None
    active_application: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class ClipboardState:
    """Clipboard content state."""
    content: str = ""
    content_type: str = "text"  # text, image, file
    source_app: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    history: list[dict] = field(default_factory=list)


@dataclass
class UserContext:
    """User's current context and activity."""
    activity: ActivityType = ActivityType.UNKNOWN
    active_apps: list[str] = field(default_factory=list)
    current_project: Optional[str] = None
    current_file: Optional[str] = None
    current_directory: Optional[str] = None
    active_browser_tabs: list[str] = field(default_factory=list)
    recent_files: list[str] = field(default_factory=list)
    focus_score: float = 1.0
    session_start: datetime = field(default_factory=datetime.now)
    idle_seconds: float = 0.0
    interaction_count: int = 0


@dataclass
class EnvironmentalContext:
    """External environmental factors."""
    time_of_day: str = "day"
    day_of_week: str = "monday"
    is_weekend: bool = False
    is_work_hours: bool = True
    online: bool = True
    battery_saver: bool = False
    dark_mode: Optional[bool] = None


class ContextEngine:
    """Maintains real-time awareness of the system and user context.

    Continuously monitors:
    - Running applications and their states
    - System resource usage
    - Active window and user focus
    - Clipboard content
    - User activity patterns
    - Environmental factors (time, day, connectivity)
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self.system_state = SystemState()
        self.user_context = UserContext()
        self.clipboard = ClipboardState()
        self.environment = EnvironmentalContext()
        self.running_apps: dict[str, ApplicationState] = {}
        self._monitoring = False
        self._monitor_task: Optional[asyncio.Task] = None
        self._clipboard_last = ""
        self._state_history: list[SystemState] = []
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the context engine and start monitoring."""
        if self._initialized:
            return

        self._update_environment()
        await self._snapshot_system_state()
        self._initialized = True
        logger.info("Context Engine initialized")

    async def start_monitoring(self, interval_seconds: int = 5) -> None:
        """Start continuous system monitoring."""
        if self._monitoring:
            return

        self._monitoring = True
        self._monitor_task = asyncio.create_task(self._monitor_loop(interval_seconds))
        logger.info(f"Context monitoring started (interval={interval_seconds}s)")

    async def stop_monitoring(self) -> None:
        """Stop continuous monitoring."""
        self._monitoring = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
        logger.info("Context monitoring stopped")

    async def _monitor_loop(self, interval_seconds: int) -> None:
        """Main monitoring loop."""
        while self._monitoring:
            try:
                await self._snapshot_system_state()
                await self._update_running_apps()
                await self._check_clipboard()
                self._update_environment()
                self._detect_activity()

                # Store state snapshot periodically
                self._state_history.append(self.system_state)
                if len(self._state_history) > 100:
                    self._state_history = self._state_history[-50:]

                # Persist to database periodically
                if len(self._state_history) % 12 == 0 and self.db:
                    await self._persist_state()

                await asyncio.sleep(interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Context monitor error: {e}")
                await asyncio.sleep(interval_seconds)

    async def _snapshot_system_state(self) -> None:
        """Capture current system resource state."""
        try:
            import psutil

            self.system_state.cpu_percent = psutil.cpu_percent(interval=0.1)
            mem = psutil.virtual_memory()
            self.system_state.ram_percent = mem.percent
            self.system_state.ram_used_gb = mem.used / (1024 ** 3)
            self.system_state.ram_total_gb = mem.total / (1024 ** 3)

            disk = psutil.disk_usage("/")
            self.system_state.disk_percent = disk.percent
            self.system_state.disk_used_gb = disk.used / (1024 ** 3)
            self.system_state.disk_total_gb = disk.total / (1024 ** 3)

            battery = psutil.sensors_battery()
            if battery:
                self.system_state.battery_percent = battery.percent
                self.system_state.battery_charging = battery.power_plugged

            self.system_state.uptime_seconds = time.time() - psutil.boot_time()
            self.system_state.timestamp = datetime.now()

            # Active window
            try:
                import sys
                if sys.platform == "win32":
                    import win32gui
                    hwnd = win32gui.GetForegroundWindow()
                    self.system_state.active_window = win32gui.GetWindowText(hwnd)
                else:
                    self.system_state.active_window = "Linux/Mac Active Window"
            except Exception:
                pass

            # GPU info (best effort)
            try:
                import GPUtil
                gpus = GPUtil.getGPUs()
                if gpus:
                    self.system_state.gpu_percent = gpus[0].load * 100
                    self.system_state.gpu_memory_percent = gpus[0].memoryUtil * 100
            except Exception:
                pass

        except ImportError:
            logger.debug("psutil not available for system monitoring")
        except Exception as e:
            logger.error(f"System snapshot error: {e}")

    async def _update_running_apps(self) -> None:
        """Update the list of running applications."""
        try:
            import psutil

            current_pids = set()
            for proc in psutil.process_iter(["pid", "name", "exe", "memory_info", "cpu_percent"]):
                try:
                    info = proc.info
                    name = info.get("name", "")
                    exe = info.get("exe", "")

                    # Filter for GUI applications
                    if exe and any(
                        kw in exe.lower()
                        for kw in ["program files", "appdata", "local", "chrome", "firefox", "code", "cursor"]
                    ):
                        current_pids.add(info["pid"])
                        if name not in self.running_apps:
                            self.running_apps[name] = ApplicationState(
                                name=name,
                                title=name,
                                pid=info["pid"],
                                started_at=datetime.now(),
                            )

                        app = self.running_apps[name]
                        app.memory_mb = info.get("memory_info", None)
                        if app.memory_mb and hasattr(app.memory_mb, "rss"):
                            app.memory_mb = app.memory_mb.rss / (1024 * 1024)
                        app.cpu_percent = info.get("cpu_percent", 0) or 0

                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            # Remove exited apps
            exited = [name for name, app in self.running_apps.items() if app.pid not in current_pids]
            for name in exited:
                del self.running_apps[name]

            self.user_context.active_apps = list(self.running_apps.keys())

        except Exception as e:
            logger.error(f"App update error: {e}")

    async def _check_clipboard(self) -> None:
        """Monitor clipboard for changes."""
        if not self.config or not self.config.automation.clipboard_monitor:
            return

        import sys
        if sys.platform != "win32":
            return

        try:
            import win32clipboard
            win32clipboard.OpenClipboard()
            try:
                content = win32clipboard.GetClipboardData()
                if content and content != self._clipboard_last:
                    self._clipboard_last = content
                    self.clipboard.content = content[:10000]  # Limit size
                    self.clipboard.timestamp = datetime.now()

                    # Store in history
                    self.clipboard.history.append({
                        "content": content[:200],
                        "timestamp": datetime.now().isoformat(),
                        "app": self.system_state.active_application,
                    })
                    if len(self.clipboard.history) > 50:
                        self.clipboard.history = self.clipboard.history[-30:]

                    logger.debug(f"Clipboard changed: {content[:50]}...")
            finally:
                win32clipboard.CloseClipboard()
        except Exception:
            pass

    def _update_environment(self) -> None:
        """Update environmental context."""
        now = datetime.now()
        self.environment.time_of_day = (
            "morning" if 5 <= now.hour < 12
            else "afternoon" if 12 <= now.hour < 17
            else "evening" if 17 <= now.hour < 21
            else "night"
        )
        self.environment.day_of_week = now.strftime("%A").lower()
        self.environment.is_weekend = now.weekday() >= 5
        self.environment.is_work_hours = 9 <= now.hour < 18 and not self.environment.is_weekend

    def _detect_activity(self) -> None:
        """Detect user's current activity from context."""
        active = self.system_state.active_window or ""
        active_lower = active.lower()

        if any(kw in active_lower for kw in ["visual studio", "cursor", "pycharm", "intellij", "sublime"]):
            self.user_context.activity = ActivityType.CODING
        elif any(kw in active_lower for kw in ["chrome", "firefox", "edge", "brave", "opera"]):
            self.user_context.activity = ActivityType.BROWSING
        elif any(kw in active_lower for kw in ["terminal", "powershell", "cmd", "windows terminal"]):
            self.user_context.activity = ActivityType.TERMINAL
        elif any(kw in active_lower for kw in ["zoom", "teams", "meet", "discord"]):
            self.user_context.activity = ActivityType.MEETING
        elif any(kw in active_lower for kw in ["notepad", "word", "obsidian"]):
            self.user_context.activity = ActivityType.WRITING
        elif any(kw in active_lower for kw in ["steam", "game"]):
            self.user_context.activity = ActivityType.GAMING
        elif any(kw in active_lower for kw in ["vlc", "youtube", "netflix"]):
            self.user_context.activity = ActivityType.WATCHING
        else:
            self.user_context.activity = ActivityType.UNKNOWN

    async def _persist_state(self) -> None:
        """Persist current state to database."""
        if not self.db:
            return
        try:
            state_data = {
                "cpu": self.system_state.cpu_percent,
                "ram": self.system_state.ram_percent,
                "disk": self.system_state.disk_percent,
                "gpu": self.system_state.gpu_percent,
                "battery": self.system_state.battery_percent,
                "active_window": self.system_state.active_window,
                "activity": self.user_context.activity.value,
                "active_apps": self.user_context.active_apps[:10],
            }
            self.db.execute(
                "INSERT INTO system_state (state_type, data) VALUES (?, ?)",
                ("snapshot", json.dumps(state_data)),
            )
        except Exception as e:
            logger.error(f"State persistence error: {e}")

    # â”€â”€ Public API â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def get_current_context(self) -> dict:
        """Get the full current context as a dictionary."""
        return {
            "system": {
                "cpu_percent": self.system_state.cpu_percent,
                "ram_percent": self.system_state.ram_percent,
                "ram_used_gb": round(self.system_state.ram_used_gb, 2),
                "disk_percent": self.system_state.disk_percent,
                "gpu_percent": self.system_state.gpu_percent,
                "battery_percent": self.system_state.battery_percent,
                "active_window": self.system_state.active_window,
            },
            "user": {
                "activity": self.user_context.activity.value,
                "active_apps": self.user_context.active_apps[:10],
                "current_project": self.user_context.current_project,
                "current_file": self.user_context.current_file,
                "session_duration": (datetime.now() - self.user_context.session_start).total_seconds(),
            },
            "environment": {
                "time_of_day": self.environment.time_of_day,
                "day_of_week": self.environment.day_of_week,
                "is_weekend": self.environment.is_weekend,
                "is_work_hours": self.environment.is_work_hours,
            },
            "clipboard": {
                "has_content": bool(self.clipboard.content),
                "content_preview": self.clipboard.content[:100] if self.clipboard.content else "",
                "last_changed": self.clipboard.timestamp.isoformat(),
            },
            "timestamp": datetime.now().isoformat(),
        }

    def get_resource_alerts(self) -> list[dict]:
        """Check for resource threshold alerts."""
        alerts = []
        if not self.config:
            return alerts

        mon = self.config.monitoring
        if self.system_state.cpu_percent > mon.cpu_alert_threshold:
            alerts.append({"type": "cpu", "severity": "warning", "value": self.system_state.cpu_percent})
        if self.system_state.ram_percent > mon.ram_alert_threshold:
            alerts.append({"type": "ram", "severity": "warning", "value": self.system_state.ram_percent})
        if self.system_state.disk_percent > mon.disk_alert_threshold:
            alerts.append({"type": "disk", "severity": "critical", "value": self.system_state.disk_percent})
        if self.system_state.battery_percent and self.system_state.battery_percent < mon.battery_alert_threshold:
            alerts.append({"type": "battery", "severity": "critical", "value": self.system_state.battery_percent})
        if self.system_state.temperature and self.system_state.temperature > mon.temperature_alert_threshold:
            alerts.append({"type": "temperature", "severity": "critical", "value": self.system_state.temperature})

        return alerts

    def set_current_project(self, project_path: str) -> None:
        """Set the current working project."""
        self.user_context.current_project = project_path
        self.user_context.current_directory = str(Path(project_path).parent)

    def set_current_file(self, file_path: str) -> None:
        """Set the current file being worked on."""
        self.user_context.current_file = file_path
        if file_path not in self.user_context.recent_files:
            self.user_context.recent_files.insert(0, file_path)
            self.user_context.recent_files = self.user_context.recent_files[:20]

    async def get_history_summary(self, hours: int = 24) -> dict:
        """Get a summary of context over the past N hours."""
        return {
            "unique_apps_used": len(set(
                s.active_window for s in self._state_history[-hours * 12:]
                if s.active_window
            )),
            "average_cpu": sum(
                s.cpu_percent for s in self._state_history[-hours * 12:]
            ) / max(len(self._state_history[-hours * 12:]), 1),
            "average_ram": sum(
                s.ram_percent for s in self._state_history[-hours * 12:]
            ) / max(len(self._state_history[-hours * 12:]), 1),
            "snapshots_count": len(self._state_history),
        }
