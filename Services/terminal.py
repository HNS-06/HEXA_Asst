"""
HEXA OS - Terminal Emulator
================================
Built-in terminal with command history, auto-complete,
session management, and multi-shell support.
"""

import asyncio
import os
import subprocess
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class TerminalCommand:
    """A terminal command with metadata."""
    command: str = ""
    output: str = ""
    return_code: int = 0
    cwd: str = ""
    timestamp: str = ""
    duration_ms: float = 0.0

    def to_dict(self) -> dict:
        return {
            "command": self.command,
            "output": self.output[:5000],
            "return_code": self.return_code,
            "cwd": self.cwd,
            "timestamp": self.timestamp,
            "duration_ms": self.duration_ms,
        }


class TerminalEmulator:
    """Built-in terminal emulator.

    Capabilities:
    - Multi-shell support (PowerShell, CMD, Bash)
    - Command history with search
    - Working directory management
    - Environment variable access
    - Pipe and redirect support
    - Command aliases
    - Auto-complete suggestions
    """

    SHELLS = {
        "powershell": "powershell.exe",
        "cmd": "cmd.exe",
        "pwsh": "pwsh.exe",
        "bash": "bash.exe",
    }

    DANGEROUS_COMMANDS = {
        "format", "del /s", "rd /s", "rmdir /s", "Remove-Item -Recurse",
        "shutdown", "restart", "bcdedit", "diskpart", "cipher /w",
    }

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._history: list[TerminalCommand] = []
        self._max_history = 500
        self._cwd = os.getcwd()
        self._shell = "powershell"
        self._env = dict(os.environ)
        self._aliases: dict[str, str] = {
            "ll": "dir",
            "ls": "dir",
            "cls": "clear",
            "cat": "type",
            "grep": "findstr",
        }
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        logger.info("Terminal Emulator initialized")

    async def execute(
        self,
        command: str,
        cwd: Optional[str] = None,
        timeout: int = 30,
        shell: Optional[str] = None,
    ) -> TerminalCommand:
        """Execute a terminal command."""
        import time
        start = time.time()

        # Apply aliases
        parts = command.split()
        if parts and parts[0] in self._aliases:
            parts[0] = self._aliases[parts[0]]
            command = " ".join(parts)

        # Safety check
        if self._is_dangerous(command):
            return TerminalCommand(
                command=command,
                output="Command blocked by safety policy",
                return_code=-1,
                timestamp=datetime.now().isoformat(),
            )

        exec_dir = cwd or self._cwd
        shell_exe = self.SHELLS.get(shell or self._shell, self.SHELLS["powershell"])

        result = TerminalCommand(
            command=command,
            cwd=exec_dir,
            timestamp=datetime.now().isoformat(),
        )

        try:
            if shell_exe.endswith("powershell.exe") or shell_exe.endswith("pwsh.exe"):
                full_cmd = [shell_exe, "-NoProfile", "-NonInteractive", "-Command", command]
            elif shell_exe.endswith("cmd.exe"):
                full_cmd = [shell_exe, "/c", command]
            else:
                full_cmd = [shell_exe, "-c", command]

            proc = await asyncio.create_subprocess_exec(
                *full_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=exec_dir,
                env=self._env,
            )

            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )

            result.output = stdout.decode(errors="replace")
            if stderr:
                err = stderr.decode(errors="replace")
                if err.strip():
                    result.output += f"\n[STDERR] {err}"
            result.return_code = proc.returncode or 0

        except asyncio.TimeoutError:
            result.output = f"Command timed out after {timeout}s"
            result.return_code = -1
        except FileNotFoundError:
            result.output = f"Shell not found: {shell_exe}"
            result.return_code = -1
        except Exception as e:
            result.output = f"Error: {str(e)}"
            result.return_code = -1

        result.duration_ms = round((time.time() - start) * 1000, 1)
        self._history.append(result)

        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history // 2:]

        return result

    def _is_dangerous(self, command: str) -> bool:
        cmd_lower = command.lower().strip()
        return any(d in cmd_lower for d in self.DANGEROUS_COMMANDS)

    def get_history(self, limit: int = 50) -> list[TerminalCommand]:
        return self._history[-limit:]

    def search_history(self, query: str) -> list[TerminalCommand]:
        return [c for c in self._history if query.lower() in c.command.lower()]

    def set_cwd(self, path: str) -> bool:
        if os.path.isdir(path):
            self._cwd = os.path.abspath(path)
            return True
        return False

    def add_alias(self, alias: str, command: str) -> None:
        self._aliases[alias] = command

    def set_env(self, key: str, value: str) -> None:
        self._env[key] = value

    def get_status(self) -> dict:
        return {
            "initialized": self._initialized,
            "shell": self._shell,
            "cwd": self._cwd,
            "history_size": len(self._history),
            "aliases": len(self._aliases),
        }
