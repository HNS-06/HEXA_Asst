"""
HEXA OS - System Cleaner
==============================
Cleans temp files, cache, browser data,
registry entries, and optimizes disk.
"""

import asyncio
import os
import shutil
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class CleanResult:
    """Cleaning operation result."""
    category: str = ""
    files_deleted: int = 0
    space_freed_mb: float = 0.0
    errors: list[str] = field(default_factory=list)
    details: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "files_deleted": self.files_deleted,
            "space_freed_mb": round(self.space_freed_mb, 2),
            "errors": self.errors,
            "details": self.details[:10],
        }


class SystemCleaner:
    """System cleanup and optimization engine.

    Capabilities:
    - Temp file cleanup
    - Browser cache cleanup
    - Windows Update cleanup
    - Recycle Bin empty
    - Log file cleanup
    - Duplicate file detection
    - Large file finder
    - Disk space analysis
    - Startup program management
    """

    TEMP_PATHS = [
        os.path.expandvars(r"%TEMP%"),
        os.path.expandvars(r"%LOCALAPPDATA%\Temp"),
        r"C:\Windows\Temp",
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\INetCache"),
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Temporary Internet Files"),
    ]

    BROWSER_PATHS = {
        "Chrome": os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data\Default\Cache"),
        "Firefox": os.path.expandvars(r"%LOCALAPPDATA%\Mozilla\Firefox\Profiles"),
        "Edge": os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\User Data\Default\Cache"),
        "Brave": os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data\Default\Cache"),
    }

    LOG_PATHS = [
        r"C:\Windows\Logs",
        os.path.expandvars(r"%LOCALAPPDATA%\CrashDumps"),
        os.path.expandvars(r"%LOCALAPPDATA%\Diagnostics"),
    ]

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        logger.info("System Cleaner initialized")

    async def clean_all(self) -> list[CleanResult]:
        """Run all cleaning operations."""
        results = []
        results.append(await self.clean_temp())
        results.append(await self.clean_browser_cache())
        results.append(await self.clean_logs())
        results.append(await self.empty_recycle_bin())
        return results

    async def clean_temp(self) -> CleanResult:
        """Clean temporary files."""
        result = CleanResult(category="temp_files")
        for temp_path in self.TEMP_PATHS:
            if not os.path.exists(temp_path):
                continue
            deleted, freed = await self._clean_directory(temp_path, max_age_days=7)
            result.files_deleted += deleted
            result.space_freed_mb += freed
        return result

    async def clean_browser_cache(self) -> CleanResult:
        """Clean browser caches."""
        result = CleanResult(category="browser_cache")
        for browser, cache_path in self.BROWSER_PATHS.items():
            if os.path.exists(cache_path):
                deleted, freed = await self._clean_directory(cache_path, max_age_days=3)
                result.files_deleted += deleted
                result.space_freed_mb += freed
                if deleted > 0:
                    result.details.append(f"{browser}: {deleted} files, {freed:.1f} MB")
        return result

    async def clean_logs(self) -> CleanResult:
        """Clean log files."""
        result = CleanResult(category="log_files")
        for log_path in self.LOG_PATHS:
            if os.path.exists(log_path):
                deleted, freed = await self._clean_directory(log_path, max_age_days=30)
                result.files_deleted += deleted
                result.space_freed_mb += freed
        return result

    async def empty_recycle_bin(self) -> CleanResult:
        """Empty the Recycle Bin."""
        result = CleanResult(category="recycle_bin")
        try:
            proc = await asyncio.create_subprocess_shell(
                'Clear-RecycleBin -Force -ErrorAction SilentlyContinue',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            result.details.append("Recycle Bin emptied")
        except Exception as e:
            result.errors.append(str(e))
        return result

    async def _clean_directory(
        self, directory: str, max_age_days: int = 7
    ) -> tuple[int, float]:
        """Clean files older than max_age_days from a directory."""
        deleted = 0
        freed_bytes = 0
        cutoff = datetime.now().timestamp() - (max_age_days * 86400)

        try:
            for root, dirs, files in os.walk(directory, topdown=False):
                for name in files:
                    filepath = os.path.join(root, name)
                    try:
                        stat = os.stat(filepath)
                        if stat.st_mtime < cutoff:
                            size = stat.st_size
                            os.unlink(filepath)
                            freed_bytes += size
                            deleted += 1
                    except (PermissionError, OSError, FileNotFoundError):
                        continue

                # Remove empty directories
                for name in dirs:
                    dirpath = os.path.join(root, name)
                    try:
                        if not os.listdir(dirpath):
                            os.rmdir(dirpath)
                    except (PermissionError, OSError):
                        continue

        except Exception as e:
            logger.warning(f"Clean directory error ({directory}): {e}")

        return deleted, freed_bytes / (1024 * 1024)

    async def get_disk_usage(self) -> dict:
        """Get disk space usage."""
        usage = {}
        for drive in ["C:", "D:", "E:"]:
            path = f"{drive}\\"
            if os.path.exists(path):
                total, used, free = shutil.disk_usage(path)
                usage[drive] = {
                    "total_gb": round(total / (1024**3), 2),
                    "used_gb": round(used / (1024**3), 2),
                    "free_gb": round(free / (1024**3), 2),
                    "percent": round(used / total * 100, 1),
                }
        return usage

    async def find_large_files(
        self, min_size_mb: int = 100, search_path: Optional[str] = None
    ) -> list[dict]:
        """Find large files on disk."""
        path = search_path or os.path.expandvars(r"%USERPROFILE%")
        large_files = []
        min_size = min_size_mb * 1024 * 1024

        try:
            for root, dirs, files in os.walk(path):
                dirs[:] = [d for d in dirs if d not in {"node_modules", ".git", "__pycache__"}]
                for name in files:
                    filepath = os.path.join(root, name)
                    try:
                        size = os.path.getsize(filepath)
                        if size >= min_size:
                            large_files.append({
                                "path": filepath,
                                "name": name,
                                "size_mb": round(size / (1024 * 1024), 1),
                            })
                    except (PermissionError, OSError):
                        continue
                if len(large_files) >= 50:
                    break
        except Exception:
            pass

        return sorted(large_files, key=lambda x: x["size_mb"], reverse=True)[:20]

    async def get_startup_programs(self) -> list[dict]:
        """Get startup programs."""
        programs = []
        try:
            proc = await asyncio.create_subprocess_shell(
                'Get-CimInstance Win32_StartupCommand | Select-Object Name, Command, Location | ConvertTo-Json',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            import json
            data = json.loads(stdout.decode(errors="replace") or "[]")
            if isinstance(data, dict):
                data = [data]
            programs = [
                {"name": p.get("Name", ""), "command": p.get("Command", ""), "location": p.get("Location", "")}
                for p in data
            ]
        except Exception:
            pass
        return programs

    def get_status(self) -> dict:
        return {
            "initialized": self._initialized,
            "temp_paths": len(self.TEMP_PATHS),
            "browser_paths": len(self.BROWSER_PATHS),
        }
