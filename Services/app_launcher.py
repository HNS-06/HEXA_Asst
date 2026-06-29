"""
HEXA OS - Smart App Launcher
=================================
Intelligent application launcher with search, recently used apps,
installed app detection, and deep linking support.
"""

import asyncio
import os
import subprocess
import json
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class AppInfo:
    """Information about an installed application."""
    name: str = ""
    display_name: str = ""
    exe_path: str = ""
    version: str = ""
    publisher: str = ""
    install_date: str = ""
    install_location: str = ""
    is_uwp: bool = False
    start_menu_path: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "display_name": self.display_name,
            "exe_path": self.exe_path,
            "version": self.version,
            "publisher": self.publisher,
            "install_date": self.install_date,
            "install_location": self.install_location,
            "is_uwp": self.is_uwp,
        }


class AppLauncher:
    """Smart application launcher with advanced features.

    Capabilities:
    - Find any installed application
    - Launch apps with arguments
    - Recently used apps tracking
    - UWP/Store app support
    - Deep link support (ms-settings:, etc.)
    - Process management
    - App search with fuzzy matching
    """

    # Well-known application aliases
    KNOWN_APPS = {
        "chrome": {"exe": "chrome", "display": "Google Chrome", "args": []},
        "google chrome": {"exe": "chrome", "display": "Google Chrome", "args": []},
        "firefox": {"exe": "firefox", "display": "Mozilla Firefox", "args": []},
        "edge": {"exe": "msedge", "display": "Microsoft Edge", "args": []},
        "msedge": {"exe": "msedge", "display": "Microsoft Edge", "args": []},
        "code": {"exe": "code", "display": "Visual Studio Code", "args": []},
        "vs code": {"exe": "code", "display": "Visual Studio Code", "args": []},
        "vscode": {"exe": "code", "display": "Visual Studio Code", "args": []},
        "visual studio code": {"exe": "code", "display": "Visual Studio Code", "args": []},
        "cursor": {"exe": "cursor", "display": "Cursor", "args": []},
        "notepad": {"exe": "notepad", "display": "Notepad", "args": []},
        "explorer": {"exe": "explorer", "display": "File Explorer", "args": []},
        "file explorer": {"exe": "explorer", "display": "File Explorer", "args": []},
        "terminal": {"exe": "wt", "display": "Windows Terminal", "args": []},
        "powershell": {"exe": "pwsh", "display": "PowerShell", "args": []},
        "cmd": {"exe": "cmd", "display": "Command Prompt", "args": []},
        "spotify": {"exe": "spotify", "display": "Spotify", "args": []},
        "discord": {"exe": "discord", "display": "Discord", "args": []},
        "slack": {"exe": "slack", "display": "Slack", "args": []},
        "teams": {"exe": "ms-teams", "display": "Microsoft Teams", "args": []},
        "zoom": {"exe": "zoom", "display": "Zoom", "args": []},
        "obsidian": {"exe": "obsidian", "display": "Obsidian", "args": []},
        "figma": {"exe": "figma", "display": "Figma", "args": []},
        "photoshop": {"exe": "photoshop", "display": "Adobe Photoshop", "args": []},
        "excel": {"exe": "excel", "display": "Microsoft Excel", "args": []},
        "word": {"exe": "winword", "display": "Microsoft Word", "args": []},
        "powerpoint": {"exe": "powerpnt", "display": "Microsoft PowerPoint", "args": []},
        "calculator": {"exe": "calc", "display": "Calculator", "args": []},
        "paint": {"exe": "mspaint", "display": "Paint", "args": []},
        "snipping tool": {"exe": "SnippingTool", "display": "Snipping Tool", "args": []},
        "settings": {"exe": "ms-settings:", "display": "Settings", "args": [], "deep_link": True},
        "task manager": {"exe": "taskmgr", "display": "Task Manager", "args": []},
        "control panel": {"exe": "control", "display": "Control Panel", "args": []},
        "regedit": {"exe": "regedit", "display": "Registry Editor", "args": []},
        "devmgmt": {"exe": "devmgmt.msc", "display": "Device Manager", "args": []},
        "diskmgmt": {"exe": "diskmgmt.msc", "display": "Disk Management", "args": []},
        "services": {"exe": "services.msc", "display": "Services", "args": []},
        "event viewer": {"exe": "eventvwr", "display": "Event Viewer", "args": []},
        "resource monitor": {"exe": "resmon", "display": "Resource Monitor", "args": []},
        "bluetooth": {"exe": "ms-settings:bluetooth", "display": "Bluetooth Settings", "args": [], "deep_link": True},
        "wifi": {"exe": "ms-settings:network-wifi", "display": "WiFi Settings", "args": [], "deep_link": True},
        "display": {"exe": "ms-settings:display", "display": "Display Settings", "args": [], "deep_link": True},
        "sound": {"exe": "ms-settings:sound", "display": "Sound Settings", "args": [], "deep_link": True},
        "battery": {"exe": "ms-settings:batterysaver", "display": "Battery Settings", "args": [], "deep_link": True},
        "notifications": {"exe": "ms-settings:notifications", "display": "Notification Settings", "args": [], "deep_link": True},
        "personalization": {"exe": "ms-settings:personalization", "display": "Personalization", "args": [], "deep_link": True},
        "privacy": {"exe": "ms-settings:privacy", "display": "Privacy Settings", "args": [], "deep_link": True},
        "update": {"exe": "ms-settings:windowsupdate", "display": "Windows Update", "args": [], "deep_link": True},
    }

    # Deep link schemes
    DEEP_LINKS = {
        "ms-settings:": "Windows Settings",
        "ms-contact-support:": "Contact Support",
        "ms-getoffice:": "Get Office",
        "ms-windows-store:": "Microsoft Store",
        "https://": "Web Link",
        "http://": "Web Link",
    }

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._recent_apps: list[dict] = []
        self._installed_cache: dict[str, AppInfo] = {}
        self._max_recent = 20
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the app launcher."""
        if self._initialized:
            return
        await self._load_recent()
        self._initialized = True
        logger.info("App Launcher initialized")

    async def launch(
        self,
        app_name: str,
        args: Optional[list[str]] = None,
        working_dir: Optional[str] = None,
    ) -> dict:
        """Launch an application by name."""
        start = datetime.now()
        app_lower = app_name.lower().strip()

        # Check deep links first
        if app_lower.startswith(("http://", "https://", "ms-settings:", "ms-windows-store:")):
            return await self._launch_deep_link(app_lower)

        # Check known apps
        app_info = self.KNOWN_APPS.get(app_lower)

        if app_info:
            if app_info.get("deep_link"):
                return await self._launch_deep_link(app_info["exe"])

            exe_name = app_info["exe"]
            all_args = (app_info.get("args", []) or []) + (args or [])
            result = await self._run_exe(exe_name, all_args, working_dir)
            result["display_name"] = app_info["display"]
        else:
            # Try to find the executable
            exe_path = await self._find_exe(app_lower)
            if exe_path:
                result = await self._run_exe(exe_path, args or [], working_dir)
                result["display_name"] = app_name
            else:
                # Try as a direct command
                result = await self._run_command(app_name, args or [])

        # Track recently used
        if result.get("success"):
            await self._track_recent(app_name, result.get("display_name", app_name))

        duration = (datetime.now() - start).total_seconds() * 1000
        result["duration_ms"] = round(duration, 1)
        return result

    async def _launch_deep_link(self, url: str) -> dict:
        """Launch a deep link / protocol URL."""
        try:
            proc = await asyncio.create_subprocess_shell(
                f'start "" "{url}"',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            return {"success": True, "app": url, "type": "deep_link"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _run_exe(
        self, exe_name: str, args: list[str], working_dir: Optional[str] = None
    ) -> dict:
        """Run an executable."""
        try:
            cmd = [exe_name] + args
            creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
            proc = subprocess.Popen(
                cmd,
                cwd=working_dir,
                creationflags=creation_flags,
            )
            return {
                "success": True,
                "app": exe_name,
                "pid": proc.pid,
                "type": "exe",
            }
        except FileNotFoundError:
            return {
                "success": False,
                "app": exe_name,
                "error": f"Executable not found: {exe_name}",
                "type": "exe",
            }
        except Exception as e:
            return {"success": False, "app": exe_name, "error": str(e)}

    async def _run_command(self, command: str, args: list[str]) -> dict:
        """Try to run a command directly."""
        try:
            cmd = [command] + args
            proc = subprocess.Popen(
                cmd,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
            )
            return {"success": True, "app": command, "pid": proc.pid, "type": "command"}
        except FileNotFoundError:
            # Try with .exe extension
            try:
                proc = subprocess.Popen(
                    [f"{command}.exe"] + args,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
                )
                return {"success": True, "app": command, "pid": proc.pid, "type": "command"}
            except Exception:
                return {"success": False, "app": command, "error": f"Cannot find: {command}"}
        except Exception as e:
            return {"success": False, "app": command, "error": str(e)}

    async def _find_exe(self, name: str) -> Optional[str]:
        """Find an executable by name."""
        # Check PATH
        for dir_path in os.environ.get("PATH", "").split(os.pathsep):
            exe = os.path.join(dir_path, f"{name}.exe")
            if os.path.isfile(exe):
                return exe

        # Check common install locations
        username = os.getenv("USERNAME", "")
        common_dirs = [
            os.path.expandvars(r"%LOCALAPPDATA%\Programs"),
            os.path.expandvars(r"%PROGRAMFILES%"),
            os.path.expandvars(r"%PROGRAMFILES(X86)%"),
            rf"C:\Users\{username}\AppData\Local",
            rf"C:\Users\{username}\AppData\Roaming",
        ]

        for base_dir in common_dirs:
            if not os.path.exists(base_dir):
                continue
            for root, dirs, files in os.walk(base_dir):
                for f in files:
                    if f.lower() == f"{name}.exe":
                        return os.path.join(root, f)
                if root.count(os.sep) - base_dir.count(os.sep) > 3:
                    dirs.clear()

        return None

    async def search_apps(self, query: str, max_results: int = 10) -> list[dict]:
        """Search for installed applications."""
        results = []
        query_lower = query.lower()

        # Search known apps first
        for alias, info in self.KNOWN_APPS.items():
            if query_lower in alias or query_lower in info.get("display", "").lower():
                results.append({
                    "name": info["display"],
                    "alias": alias,
                    "type": "known",
                    "exe": info["exe"],
                })
                if len(results) >= max_results:
                    break

        # Search filesystem for executables
        if len(results) < max_results:
            username = os.getenv("USERNAME", "")
            search_dirs = [
                rf"C:\Users\{username}\AppData\Local\Programs",
                rf"C:\Program Files",
                rf"C:\Program Files (x86)",
            ]

            for base_dir in search_dirs:
                if not os.path.exists(base_dir):
                    continue
                try:
                    for item in Path(base_dir).rglob(f"*{query}*.exe"):
                        if len(results) >= max_results:
                            break
                        results.append({
                            "name": item.stem,
                            "path": str(item),
                            "type": "filesystem",
                        })
                except PermissionError:
                    continue

        return results[:max_results]

    async def get_recent(self) -> list[dict]:
        """Get recently launched applications."""
        return self._recent_apps[:self._max_recent]

    async def _track_recent(self, app_name: str, display_name: str) -> None:
        """Track a recently used application."""
        entry = {
            "name": app_name,
            "display_name": display_name,
            "timestamp": datetime.now().isoformat(),
        }

        # Remove duplicate
        self._recent_apps = [
            r for r in self._recent_apps if r["name"] != app_name
        ]
        self._recent_apps.insert(0, entry)

        if len(self._recent_apps) > self._max_recent:
            self._recent_apps = self._recent_apps[:self._max_recent]

        await self._save_recent()

    async def _load_recent(self) -> None:
        """Load recent apps from file."""
        recent_file = Path.home() / ".HEXA" / "recent_apps.json"
        try:
            if recent_file.exists():
                with open(recent_file, "r") as f:
                    self._recent_apps = json.load(f)
        except Exception:
            self._recent_apps = []

    async def _save_recent(self) -> None:
        """Save recent apps to file."""
        recent_file = Path.home() / ".HEXA" / "recent_apps.json"
        try:
            recent_file.parent.mkdir(parents=True, exist_ok=True)
            with open(recent_file, "w") as f:
                json.dump(self._recent_apps, f, indent=2)
        except Exception as e:
            logger.debug(f"Failed to save recent apps: {e}")

    async def get_running_processes(self) -> list[dict]:
        """Get list of running processes."""
        try:
            import psutil
            processes = []
            for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
                try:
                    info = proc.info
                    mem_mb = 0
                    if info.get("memory_info"):
                        mem_mb = info["memory_info"].rss / (1024 * 1024)
                    processes.append({
                        "pid": info["pid"],
                        "name": info.get("name", ""),
                        "cpu_percent": info.get("cpu_percent", 0) or 0,
                        "memory_mb": round(mem_mb, 1),
                    })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            processes.sort(key=lambda p: p["memory_mb"], reverse=True)
            return processes[:50]
        except ImportError:
            return []

    async def kill_process(self, pid: int) -> bool:
        """Kill a process by PID."""
        try:
            import psutil
            proc = psutil.Process(pid)
            proc.terminate()
            return True
        except Exception:
            return False

    def get_status(self) -> dict:
        """Get launcher status."""
        return {
            "known_apps": len(self.KNOWN_APPS),
            "deep_links": len(self.DEEP_LINKS),
            "recent_count": len(self._recent_apps),
            "initialized": self._initialized,
        }
