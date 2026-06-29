"""
HEXA OS - Developer Engine
================================
IDE integration, code assistance, build automation,
and development workflow management.
"""

import asyncio
import json
import os
from pathlib import Path
from typing import Optional, Any
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class IDEInfo:
    """Detected IDE information."""
    name: str
    path: str = ""
    version: str = ""
    is_running: bool = False
    pid: Optional[int] = None


@dataclass
class ProjectContext:
    """Development project context."""
    name: str = ""
    path: str = ""
    language: str = ""
    framework: str = ""
    git_repo: bool = False
    git_branch: str = ""
    has_docker: bool = False
    has_package_json: bool = False
    has_requirements: bool = False
    build_system: str = ""
    last_modified: Optional[datetime] = None


class DeveloperEngine:
    """Assists with software development tasks.

    Capabilities:
    - IDE detection and integration
    - Project context understanding
    - Code generation and explanation
    - Build automation
    - Git operations
    - Error diagnosis
    - Documentation lookup
    """

    IDE_PATHS = {
        "VS Code": [
            r"C:\Users\{user}\AppData\Local\Programs\Microsoft VS Code\Code.exe",
            r"{user}\.vscode\extensions",
            "code",
            "/usr/bin/code",
            "/usr/local/bin/code",
            "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code",
        ],
        "Cursor": [
            r"C:\Users\{user}\AppData\Local\Programs\cursor\Cursor.exe",
            "cursor",
            "/Applications/Cursor.app/Contents/Resources/app/bin/cursor",
        ],
        "PyCharm": [
            r"C:\Program Files\JetBrains\PyCharm*\bin\pycharm64.exe",
            r"C:\Users\{user}\AppData\Local\JetBrains\Toolbox\apps\PyCharm*\bin\pycharm64.exe",
            "pycharm",
            "charm",
        ],
        "Android Studio": [
            r"C:\Program Files\Android\Android Studio\bin\studio64.exe",
            "studio",
        ],
    }

    PROJECT_MARKERS = {
        "Python": ["requirements.txt", "setup.py", "pyproject.toml", "Pipfile"],
        "JavaScript": ["package.json"],
        "TypeScript": ["tsconfig.json", "package.json"],
        "Rust": ["Cargo.toml"],
        "Go": ["go.mod"],
        "Java": ["pom.xml", "build.gradle"],
        "C++": ["CMakeLists.txt", "Makefile"],
        "Flutter": ["pubspec.yaml"],
    }

    def __init__(self, db=None, config=None, automation_engine=None) -> None:
        self.db = db
        self.config = config
        self.automation = automation_engine
        self.detected_ides: dict[str, IDEInfo] = {}
        self.current_project: Optional[ProjectContext] = None
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the developer engine."""
        if self._initialized:
            return

        await self._detect_ides()
        self._initialized = True
        logger.info("Developer Engine initialized")

    async def _detect_ides(self) -> None:
        """Detect installed and running IDEs."""
        user = os.getenv("USERNAME", "")

        for ide_name, paths in self.IDE_PATHS.items():
            for path_template in paths:
                path = path_template.replace("{user}", os.path.expanduser("~"))
                # Handle wildcards
                if "*" in path:
                    import glob
                    matches = glob.glob(path)
                    if matches:
                        path = matches[0]
                elif os.path.exists(path):
                    pass
                else:
                    continue

                self.detected_ides[ide_name] = IDEInfo(
                    name=ide_name,
                    path=path,
                )
                logger.debug(f"Detected IDE: {ide_name} at {path}")
                break

        # Check running processes
        try:
            import psutil
            for proc in psutil.process_iter(["name", "pid"]):
                name = proc.info.get("name", "").lower()
                if "code" in name or "cursor" in name or "pycharm" in name:
                    for ide_name in self.detected_ides:
                        if ide_name.lower().replace(" ", "") in name:
                            self.detected_ides[ide_name].is_running = True
                            self.detected_ides[ide_name].pid = proc.info["pid"]
        except Exception:
            pass

    async def analyze_project(self, project_path: str) -> ProjectContext:
        """Analyze a project directory."""
        path = Path(project_path)
        if not path.exists():
            return ProjectContext(path=project_path)

        project = ProjectContext(
            name=path.name,
            path=str(path),
        )

        # Detect language/framework
        for language, markers in self.PROJECT_MARKERS.items():
            for marker in markers:
                if (path / marker).exists():
                    project.language = language
                    break
            if project.language:
                break

        # Git detection
        if (path / ".git").exists():
            project.git_repo = True
            try:
                import subprocess
                result = subprocess.run(
                    ["git", "branch", "--show-current"],
                    cwd=str(path),
                    capture_output=True, text=True, timeout=5
                )
                project.git_branch = result.stdout.strip()
            except Exception:
                pass

        # Docker detection
        project.has_docker = (path / "Dockerfile").exists() or (path / "docker-compose.yml").exists()

        # Package managers
        project.has_package_json = (path / "package.json").exists()
        project.has_requirements = (path / "requirements.txt").exists() or (path / "pyproject.toml").exists()

        # Build system detection
        build_files = {
            "npm": "package.json",
            "cargo": "Cargo.toml",
            "gradle": "build.gradle",
            "cmake": "CMakeLists.txt",
            "make": "Makefile",
            "pip": "requirements.txt",
        }
        for system, file in build_files.items():
            if (path / file).exists():
                project.build_system = system
                break

        try:
            stat = path.stat()
            project.last_modified = datetime.fromtimestamp(stat.st_mtime)
        except Exception:
            pass

        self.current_project = project
        return project

    async def open_in_ide(self, project_path: str, ide_name: Optional[str] = None) -> bool:
        """Open a project in an IDE."""
        if not self.automation:
            return False

        ide = ide_name or "VS Code"
        ide_info = self.detected_ides.get(ide)

        if not ide_info:
            logger.warning(f"IDE not found: {ide}")
            return False

        result = await self.automation.launch_application(
            ide_info.path,
            args=[project_path],
        )
        return result.success

    async def run_build(self, command: Optional[str] = None) -> dict:
        """Run a build command for the current project."""
        if not self.automation or not self.current_project:
            return {"error": "No project context"}

        if not command:
            build_commands = {
                "npm": "npm run build",
                "cargo": "cargo build",
                "pip": "python -m build",
                "make": "make",
                "cmake": "cmake --build .",
            }
            command = build_commands.get(
                self.current_project.build_system,
                "echo 'No build command available'"
            )

        result = await self.automation.run_command(
            command,
            cwd=self.current_project.path,
            timeout=120,
        )
        return {
            "command": command,
            "success": result.success,
            "output": result.result.get("stdout", "") if result.result else "",
            "errors": result.result.get("stderr", "") if result.result else "",
        }

    async def git_status(self) -> dict:
        """Get git status of current project."""
        if not self.automation or not self.current_project:
            return {"error": "No project context"}

        result = await self.automation.run_command(
            "git status --porcelain",
            cwd=self.current_project.path,
        )
        return {
            "branch": self.current_project.git_branch,
            "files": result.result.get("stdout", "").strip().split("\n") if result.result else [],
            "success": result.success,
        }

    async def git_commit(self, message: str) -> dict:
        """Create a git commit."""
        if not self.automation or not self.current_project:
            return {"error": "No project context"}

        await self.automation.run_command("git add -A", cwd=self.current_project.path)
        result = await self.automation.run_command(
            f'git commit -m "{message}"',
            cwd=self.current_project.path,
        )
        return {"success": result.success, "output": result.result.get("stdout", "") if result.result else ""}

    async def explain_error(self, error_text: str, file_path: Optional[str] = None) -> dict:
        """Explain an error and suggest fixes."""
        return {
            "error": error_text,
            "file": file_path,
            "explanation": "Error analysis requires LLM integration.",
            "suggestions": [],
        }

    def get_status(self) -> dict:
        """Get developer engine status."""
        return {
            "detected_ides": {k: {"running": v.is_running, "path": v.path} for k, v in self.detected_ides.items()},
            "current_project": self.current_project.name if self.current_project else None,
            "initialized": self._initialized,
        }
