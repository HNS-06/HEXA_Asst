"""
HEXA OS - Automation Engine
================================
Controls applications, manages files, automates workflows,
and executes system operations with safety checks.
"""

import asyncio
import os
import shutil
import subprocess
import json
from pathlib import Path
from typing import Optional, Any, Callable
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class AutomationAction(Enum):
    LAUNCH_APP = "launch_app"
    CLOSE_APP = "close_app"
    WINDOW_MANAGE = "window_manage"
    KEYBOARD = "keyboard"
    MOUSE = "mouse"
    FILE_MANAGE = "file_manage"
    CLIPBOARD = "clipboard"
    TERMINAL = "terminal"
    BROWSER = "browser"
    SYSTEM = "system"


@dataclass
class AutomationResult:
    """Result of an automation action."""
    success: bool = False
    action: str = ""
    result: Any = None
    error: Optional[str] = None
    duration_ms: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class AutomationRule:
    """An event-driven automation rule."""
    id: int = 0
    name: str = ""
    description: str = ""
    trigger_type: str = "event"
    trigger_config: dict = field(default_factory=dict)
    actions: list[dict] = field(default_factory=list)
    enabled: bool = True
    last_triggered: Optional[datetime] = None
    trigger_count: int = 0


class AutomationEngine:
    """Handles all system automation and application control.

    Capabilities:
    - Application launching/closing/management
    - Window management (resize, move, minimize, maximize)
    - Keyboard and mouse automation
    - File and folder operations
    - Clipboard management
    - Terminal command execution
    - Event-driven automation rules
    """

    # Common application paths on Windows
    APP_PATHS = {
        "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "firefox": r"C:\Program Files\Mozilla Firefox\firefox.exe",
        "edge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "code": r"C:\Users\{user}\AppData\Local\Programs\Microsoft VS Code\Code.exe",
        "cursor": r"C:\Users\{user}\AppData\Local\Programs\cursor\Cursor.exe",
        "notepad": "notepad.exe",
        "explorer": "explorer.exe",
        "terminal": r"C:\Users\{user}\AppData\Local\Microsoft\WindowsApps\wt.exe",
        "pwsh": "pwsh.exe",
        "spotify": r"C:\Users\{user}\AppData\Roaming\Spotify\Spotify.exe",
        "discord": r"C:\Users\{user}\AppData\Local\Discord\Update.exe",
        "obsidian": r"C:\Users\{user}\AppData\Local\Obsidian\Obsidian.exe",
    }

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._rules: dict[int, AutomationRule] = {}
        self._rule_counter = 0
        self._event_handlers: dict[str, list[Callable]] = {}
        self._safe_mode = True
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the automation engine."""
        if self._initialized:
            return

        if self.config:
            self._safe_mode = self.config.automation.safe_mode

        await self._load_rules()
        self._initialized = True
        logger.info("Automation Engine initialized")

    async def _load_rules(self) -> None:
        """Load automation rules from database."""
        if not self.db:
            return
        try:
            rows = self.db.fetch_all(
                "SELECT * FROM automation_rules WHERE enabled = 1"
            )
            for row in rows:
                rule = AutomationRule(
                    id=row["id"],
                    name=row["name"],
                    description=row["description"],
                    trigger_type=row["trigger_type"],
                    trigger_config=json.loads(row["trigger_config"]),
                    actions=json.loads(row["actions"]),
                    enabled=bool(row["enabled"]),
                )
                self._rules[rule.id] = rule
            logger.info(f"Loaded {len(self._rules)} automation rules")
        except Exception as e:
            logger.error(f"Failed to load rules: {e}")

    # â”€â”€ Application Control â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def launch_application(
        self,
        app_name: str,
        args: Optional[list[str]] = None,
        working_dir: Optional[str] = None,
        wait: bool = False,
    ) -> AutomationResult:
        """Launch an application."""
        import time
        start = time.time()

        try:
            app_lower = app_name.lower().strip()
            exe_path = self.APP_PATHS.get(app_lower)

            if exe_path:
                exe_path = exe_path.replace("{user}", os.getenv("USERNAME", ""))
            else:
                # Try to find in PATH or common locations
                exe_path = await self._find_executable(app_lower)

            if not exe_path:
                return AutomationResult(
                    success=False,
                    action="launch_app",
                    error=f"Application not found: {app_name}",
                    duration_ms=(time.time() - start) * 1000,
                )

            cmd = [exe_path] + (args or [])

            if wait:
                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    cwd=working_dir,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await process.communicate()
                result = AutomationResult(
                    success=process.returncode == 0,
                    action="launch_app",
                    result={"pid": process.pid, "stdout": stdout.decode()},
                    duration_ms=(time.time() - start) * 1000,
                )
            else:
                process = subprocess.Popen(
                    cmd,
                    cwd=working_dir,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
                )
                result = AutomationResult(
                    success=True,
                    action="launch_app",
                    result={"pid": process.pid, "app": app_name},
                    duration_ms=(time.time() - start) * 1000,
                )

            logger.info(f"Launched: {app_name} (pid={result.result.get('pid', 'N/A') if result.result else 'N/A'})")
            await self._emit_event("app_launched", {"app": app_name})
            return result

        except Exception as e:
            return AutomationResult(
                success=False,
                action="launch_app",
                error=str(e),
                duration_ms=(time.time() - start) * 1000,
            )

    async def close_application(
        self,
        app_name: str,
        force: bool = False,
    ) -> AutomationResult:
        """Close an application by name."""
        import time
        start = time.time()

        try:
            # Use taskkill on Windows
            flag = "/F" if force else ""
            process_name = app_name.lower()

            # Remove .exe extension if present
            if process_name.endswith(".exe"):
                process_name = process_name[:-4]

            result = subprocess.run(
                ["taskkill", flag, "/IM", f"{process_name}.exe"],
                capture_output=True,
                text=True,
                timeout=10,
            )

            success = result.returncode == 0
            if success:
                await self._emit_event("app_closed", {"app": app_name})
                logger.info(f"Closed: {app_name}")

            return AutomationResult(
                success=success,
                action="close_app",
                result={"app": app_name, "forced": force},
                error=result.stderr if not success else None,
                duration_ms=(time.time() - start) * 1000,
            )

        except Exception as e:
            return AutomationResult(
                success=False,
                action="close_app",
                error=str(e),
                duration_ms=(time.time() - start) * 1000,
            )

    async def _find_executable(self, name: str) -> Optional[str]:
        """Find an executable by name."""
        import sys
        # Check PATH
        extensions = [".exe", ""] if sys.platform == "win32" else ["", ".sh"]
        for ext in extensions:
            for dir in os.environ.get("PATH", "").split(os.pathsep):
                exe = os.path.join(dir, f"{name}{ext}")
                if os.path.isfile(exe) and os.access(exe, os.X_OK):
                    return exe

        if sys.platform != "win32":
            return shutil.which(name)

        # Check common install locations
        common_dirs = [
            os.path.expandvars(r"%LOCALAPPDATA%\Programs"),
            os.path.expandvars(r"%PROGRAMFILES%"),
            os.path.expandvars(r"%PROGRAMFILES(X86)%"),
        ]
        for base_dir in common_dirs:
            if not os.path.exists(base_dir):
                continue
            for root, dirs, files in os.walk(base_dir):
                for f in files:
                    if f.lower() == f"{name}.exe":
                        return os.path.join(root, f)
                # Don't recurse too deep
                if root.count(os.sep) - base_dir.count(os.sep) > 2:
                    dirs.clear()

        return None

    # â”€â”€ Window Management â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def manage_window(
        self,
        action: str,
        app_name: Optional[str] = None,
        position: Optional[tuple[int, int]] = None,
        size: Optional[tuple[int, int]] = None,
     ) -> AutomationResult:
        """Manage application windows."""
        import time
        import sys
        start = time.time()

        if sys.platform != "win32":
            return AutomationResult(
                success=False,
                action="window_manage",
                error="Not supported on this platform",
            )

        try:
            import win32gui
            import win32con

            hwnd = await self._find_window(app_name) if app_name else win32gui.GetForegroundWindow()

            if not hwnd:
                return AutomationResult(
                    success=False,
                    action="window_manage",
                    error=f"Window not found: {app_name}",
                )

            if action == "maximize":
                win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
            elif action == "minimize":
                win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
            elif action == "restore":
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            elif action == "move" and position:
                rect = win32gui.GetWindowRect(hwnd)
                win32gui.MoveWindow(hwnd, position[0], position[1], rect[2] - rect[0], rect[3] - rect[1], True)
            elif action == "resize" and size:
                rect = win32gui.GetWindowRect(hwnd)
                win32gui.MoveWindow(hwnd, rect[0], rect[1], size[0], size[1], True)
            elif action == "center":
                screen_w = win32gui.GetSystemMetrics(0)
                screen_h = win32gui.GetSystemMetrics(1)
                rect = win32gui.GetWindowRect(hwnd)
                w, h = rect[2] - rect[0], rect[3] - rect[1]
                x = (screen_w - w) // 2
                y = (screen_h - h) // 2
                win32gui.MoveWindow(hwnd, x, y, w, h, True)
            elif action == "focus":
                win32gui.SetForegroundWindow(hwnd)

            return AutomationResult(
                success=True,
                action="window_manage",
                result={"action": action, "hwnd": hwnd},
                duration_ms=(time.time() - start) * 1000,
            )

        except ImportError:
            return AutomationResult(
                success=False,
                action="window_manage",
                error="Win32 API not available",
            )
        except Exception as e:
            return AutomationResult(
                success=False,
                action="window_manage",
                error=str(e),
                duration_ms=(time.time() - start) * 1000,
            )

    async def _find_window(self, title_contains: str) -> Optional[int]:
        """Find a window by partial title match."""
        import sys
        if sys.platform != "win32":
            return None
        try:
            import win32gui

            found = None

            def callback(hwnd, _):
                nonlocal found
                if win32gui.IsWindowVisible(hwnd):
                    title = win32gui.GetWindowText(hwnd)
                    if title_contains.lower() in title.lower():
                        found = hwnd
                return True

            win32gui.EnumWindows(callback, None)
            return found
        except Exception:
            return None

    # â”€â”€ Keyboard & Mouse â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def press_key(self, *keys: str) -> AutomationResult:
        """Press keyboard keys or key combinations."""
        import time
        start = time.time()

        try:
            import pyautogui
            pyautogui.PAUSE = 0.05

            if len(keys) == 1:
                pyautogui.press(keys[0])
            else:
                pyautogui.hotkey(*keys)

            return AutomationResult(
                success=True,
                action="keyboard",
                result={"keys": keys},
                duration_ms=(time.time() - start) * 1000,
            )

        except Exception as e:
            return AutomationResult(success=False, action="keyboard", error=str(e))

    async def type_text(self, text: str, interval: float = 0.02) -> AutomationResult:
        """Type text character by character."""
        import time
        start = time.time()

        try:
            import pyautogui
            pyautogui.PAUSE = interval
            pyautogui.typewrite(text, interval=interval)

            return AutomationResult(
                success=True,
                action="keyboard",
                result={"text": text[:100]},
                duration_ms=(time.time() - start) * 1000,
            )

        except Exception as e:
            return AutomationResult(success=False, action="keyboard", error=str(e))

    async def click(
        self,
        x: Optional[int] = None,
        y: Optional[int] = None,
        button: str = "left",
        clicks: int = 1,
    ) -> AutomationResult:
        """Perform a mouse click."""
        import time
        start = time.time()

        try:
            import pyautogui
            if x is not None and y is not None:
                pyautogui.click(x, y, clicks=clicks, button=button)
            else:
                pyautogui.click(clicks=clicks, button=button)

            return AutomationResult(
                success=True,
                action="mouse",
                result={"x": x, "y": y, "button": button, "clicks": clicks},
                duration_ms=(time.time() - start) * 1000,
            )

        except Exception as e:
            return AutomationResult(success=False, action="mouse", error=str(e))

    # â”€â”€ File Operations â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def file_operation(
        self,
        operation: str,
        source: str,
        destination: Optional[str] = None,
    ) -> AutomationResult:
        """Perform file operations (copy, move, delete, rename)."""
        import time
        start = time.time()

        try:
            src = Path(source)

            if operation == "copy" and destination:
                shutil.copy2(source, destination)
            elif operation == "move" and destination:
                shutil.move(source, destination)
            elif operation == "delete":
                if src.is_file():
                    src.unlink()
                elif src.is_dir():
                    shutil.rmtree(src)
            elif operation == "rename" and destination:
                src.rename(destination)
            elif operation == "create_dir":
                src.mkdir(parents=True, exist_ok=True)
            elif operation == "exists":
                return AutomationResult(
                    success=src.exists(),
                    action="file_manage",
                    result={"path": str(src), "exists": src.exists(), "is_file": src.is_file()},
                )
            else:
                return AutomationResult(
                    success=False,
                    action="file_manage",
                    error=f"Unknown operation: {operation}",
                )

            return AutomationResult(
                success=True,
                action="file_manage",
                result={"operation": operation, "source": source, "destination": destination},
                duration_ms=(time.time() - start) * 1000,
            )

        except Exception as e:
            return AutomationResult(
                success=False,
                action="file_manage",
                error=str(e),
                duration_ms=(time.time() - start) * 1000,
            )

    async def search_files(
        self,
        query: str,
        directory: Optional[str] = None,
        max_results: int = 50,
    ) -> AutomationResult:
        """Search for files matching a query."""
        import time
        start = time.time()

        search_dir = Path(directory) if directory else Path.cwd()
        results = []

        try:
            # Resolve to absolute path to safely count depth
            search_dir = search_dir.resolve()
            base_depth = len(search_dir.parts)
            max_depth = 4 # Limit depth recursion to 4 levels
            
            for item in search_dir.rglob(f"*{query}*"):
                if len(results) >= max_results:
                    break
                # Depth limit check
                if len(item.parts) - base_depth > max_depth:
                    continue
                results.append({
                    "path": str(item),
                    "name": item.name,
                    "is_file": item.is_file(),
                    "size": item.stat().st_size if item.is_file() else 0,
                })

            return AutomationResult(
                success=True,
                action="search_files",
                result=results,
                duration_ms=(time.time() - start) * 1000,
            )

        except Exception as e:
            return AutomationResult(
                success=False,
                action="search_files",
                error=str(e),
                duration_ms=(time.time() - start) * 1000,
            )

    # â”€â”€ Terminal â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def run_command(
        self,
        command: str,
        cwd: Optional[str] = None,
        timeout: int = 30,
    ) -> AutomationResult:
        """Execute a terminal command."""
        import time
        start = time.time()

        try:
            # Safety check in safe mode
            if self._safe_mode:
                dangerous = ["format", "del /s", "rd /s", "rmdir /s", "Remove-Item -Recurse"]
                if any(d in command.lower() for d in dangerous):
                    return AutomationResult(
                        success=False,
                        action="terminal",
                        error="Command blocked by safety mode",
                    )

            shell = "powershell.exe" if os.name == "nt" else "bash"
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                shell=True,
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout,
            )

            return AutomationResult(
                success=process.returncode == 0,
                action="terminal",
                result={
                    "stdout": stdout.decode(errors="replace")[:10000],
                    "stderr": stderr.decode(errors="replace")[:5000],
                    "returncode": process.returncode,
                },
                duration_ms=(time.time() - start) * 1000,
            )

        except asyncio.TimeoutError:
            return AutomationResult(
                success=False,
                action="terminal",
                error=f"Command timed out after {timeout}s",
                duration_ms=(time.time() - start) * 1000,
            )
        except Exception as e:
            return AutomationResult(
                success=False,
                action="terminal",
                error=str(e),
                duration_ms=(time.time() - start) * 1000,
            )

    # â”€â”€ Clipboard â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def get_clipboard(self) -> str:
        """Get current clipboard content."""
        import sys
        if sys.platform != "win32":
            return ""
        try:
            import win32clipboard
            win32clipboard.OpenClipboard()
            try:
                content = win32clipboard.GetClipboardData()
                return content if isinstance(content, str) else str(content)
            finally:
                win32clipboard.CloseClipboard()
        except Exception as e:
            logger.error(f"Clipboard get error: {e}")
            return ""

    async def set_clipboard(self, text: str) -> AutomationResult:
        """Set clipboard content."""
        import sys
        if sys.platform != "win32":
            return AutomationResult(success=False, action="clipboard", error="Not supported on this platform")
        try:
            import win32clipboard
            win32clipboard.OpenClipboard()
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardText(text)
                return AutomationResult(success=True, action="clipboard")
            finally:
                win32clipboard.CloseClipboard()
        except Exception as e:
            return AutomationResult(success=False, action="clipboard", error=str(e))

    # â”€â”€ Automation Rules â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def create_rule(
        self,
        name: str,
        trigger_type: str,
        trigger_config: dict,
        actions: list[dict],
        description: str = "",
    ) -> AutomationRule:
        """Create a new automation rule."""
        rule = AutomationRule(
            id=self._rule_counter + 1,
            name=name,
            description=description,
            trigger_type=trigger_type,
            trigger_config=trigger_config,
            actions=actions,
        )
        self._rule_counter += 1
        self._rules[rule.id] = rule

        if self.db:
            self.db.execute(
                """INSERT INTO automation_rules (name, description, trigger_type, trigger_config, actions)
                   VALUES (?, ?, ?, ?, ?)""",
                (name, description, trigger_type, json.dumps(trigger_config), json.dumps(actions)),
            )

        logger.info(f"Created automation rule: {name}")
        return rule

    async def evaluate_rules(self, event_type: str, event_data: dict) -> list[AutomationResult]:
        """Evaluate all rules against an event."""
        results = []

        for rule in self._rules.values():
            if not rule.enabled:
                continue

            if self._matches_trigger(rule.trigger_type, rule.trigger_config, event_type, event_data):
                logger.info(f"Rule triggered: {rule.name}")
                for action in rule.actions:
                    result = await self._execute_action(action)
                    results.append(result)

                rule.last_triggered = datetime.now()
                rule.trigger_count += 1

        return results

    def _matches_trigger(
        self,
        trigger_type: str,
        trigger_config: dict,
        event_type: str,
        event_data: dict,
    ) -> bool:
        """Check if an event matches a rule trigger."""
        if trigger_type == "event":
            return trigger_config.get("event") == event_type
        elif trigger_type == "condition":
            condition = trigger_config.get("condition", "")
            # Simple condition evaluation
            return self._evaluate_condition(condition, event_data)
        return False

    def _evaluate_condition(self, condition: str, data: dict) -> bool:
        """Evaluate a simple condition string."""
        try:
            # Basic condition evaluation - extend as needed
            if "battery <" in condition:
                threshold = int(condition.split("<")[1].strip())
                return data.get("battery_percent", 100) < threshold
            return False
        except Exception:
            return False

    async def _execute_action(self, action: dict) -> AutomationResult:
        """Execute a single automation action."""
        action_type = action.get("type", "")

        if action_type == "launch_app":
            return await self.launch_application(action.get("app", ""))
        elif action_type == "close_app":
            return await self.close_application(action.get("app", ""))
        elif action_type == "notification":
            return AutomationResult(success=True, action="notification", result=action.get("message"))
        elif action_type == "command":
            return await self.run_command(action.get("command", ""))
        else:
            return AutomationResult(success=False, action=action_type, error="Unknown action type")

    # â”€â”€ Event System â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def _emit_event(self, event_type: str, data: dict) -> None:
        """Emit an event for rule evaluation."""
        await self.evaluate_rules(event_type, data)

        for handler in self._event_handlers.get(event_type, []):
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(data)
                else:
                    handler(data)
            except Exception as e:
                logger.error(f"Event handler error: {e}")

    def on_event(self, event_type: str, handler: Callable) -> None:
        """Register an event handler."""
        if event_type not in self._event_handlers:
            self._event_handlers[event_type] = []
        self._event_handlers[event_type].append(handler)

    def get_status(self) -> dict:
        """Get automation engine status."""
        return {
            "safe_mode": self._safe_mode,
            "active_rules": len([r for r in self._rules.values() if r.enabled]),
            "total_rules": len(self._rules),
            "initialized": self._initialized,
        }
