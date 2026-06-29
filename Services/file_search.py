"""
HEXA OS - Deep File Search
===============================
Advanced file search with content search, regex support,
file type filtering, and indexed search.
"""

import asyncio
import os
import re
import fnmatch
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class FileResult:
    """A file search result."""
    path: str = ""
    name: str = ""
    size_bytes: int = 0
    modified: str = ""
    file_type: str = ""
    matching_line: int = 0
    matching_content: str = ""
    is_dir: bool = False

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "name": self.name,
            "size_bytes": self.size_bytes,
            "size_human": self._human_size(),
            "modified": self.modified,
            "file_type": self.file_type,
            "matching_line": self.matching_line,
            "matching_content": self.matching_content,
            "is_dir": self.is_dir,
        }

    def _human_size(self) -> str:
        size = self.size_bytes
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} PB"


@dataclass
class SearchResponse:
    """File search response."""
    query: str = ""
    results: list[FileResult] = field(default_factory=list)
    total_found: int = 0
    search_time_ms: float = 0.0
    search_path: str = ""
    truncated: bool = False

    def to_dict(self) -> dict:
        return {
            "query": self.query,
            "results": [r.to_dict() for r in self.results],
            "total_found": self.total_found,
            "search_time_ms": self.search_time_ms,
            "search_path": self.search_path,
            "truncated": self.truncated,
        }


class FileSearchEngine:
    """Deep file search engine for HEXA OS.

    Capabilities:
    - Filename pattern matching (glob and regex)
    - Content search within files
    - File type filtering
    - Size filtering
    - Date range filtering
    - Exclusion patterns
    - Multi-threaded search
    - Result sorting and limiting
    """

    # Max files to scan before stopping
    MAX_SCAN = 100000
    # Max content matches per file
    MAX_CONTENT_MATCHES = 5

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._initialized = False
        self._excluded_dirs = {
            "node_modules", ".git", "__pycache__", ".venv", "venv",
            ".cache", ".local", "AppData\\Local\\Temp",
            "C:\\Windows", "C:\\Program Files\\WindowsApps",
        }

    async def initialize(self) -> None:
        """Initialize the file search engine."""
        if self._initialized:
            return
        self._initialized = True
        logger.info("File Search Engine initialized")

    async def search(
        self,
        query: str,
        search_path: Optional[str] = None,
        file_pattern: Optional[str] = None,
        content_search: bool = False,
        max_results: int = 50,
        min_size: Optional[int] = None,
        max_size: Optional[int] = None,
        regex: bool = False,
    ) -> SearchResponse:
        """Search for files."""
        import time
        start = time.time()

        path = Path(search_path) if search_path else Path.cwd()
        response = SearchResponse(
            query=query,
            search_path=str(path),
        )

        if not path.exists():
            response.search_time_ms = round((time.time() - start) * 1000, 1)
            return response

        scan_count = 0
        matches = []

        try:
            for root, dirs, files in os.walk(path):
                # Skip excluded directories
                dirs[:] = [
                    d for d in dirs
                    if d not in self._excluded_dirs
                    and not any(ex in os.path.join(root, d) for ex in self._excluded_dirs)
                ]

                scan_count += 1
                if scan_count > self.MAX_SCAN:
                    response.truncated = True
                    break

                # Check directory name match
                dir_name = os.path.basename(root)
                if not regex and fnmatch.fnmatch(dir_name.lower(), f"*{query.lower()}*"):
                    matches.append(FileResult(
                        path=root,
                        name=dir_name,
                        is_dir=True,
                        file_type="directory",
                    ))

                for filename in files:
                    if len(matches) >= max_results:
                        response.truncated = True
                        break

                    filepath = os.path.join(root, filename)

                    # Filename match
                    name_match = False
                    if regex:
                        try:
                            name_match = bool(re.search(query, filename, re.IGNORECASE))
                        except re.error:
                            name_match = query.lower() in filename.lower()
                    else:
                        name_match = (
                            query.lower() in filename.lower()
                            or fnmatch.fnmatch(filename.lower(), f"*{query.lower()}*")
                        )

                    # File pattern filter
                    if file_pattern and not fnmatch.fnmatch(filename.lower(), file_pattern.lower()):
                        continue

                    try:
                        stat = os.stat(filepath)

                        # Size filter
                        if min_size and stat.st_size < min_size:
                            continue
                        if max_size and stat.st_size > max_size:
                            continue

                        # Content search
                        content_match_line = 0
                        content_match_text = ""
                        if content_search and name_match is False:
                            content_match_line, content_match_text = await self._search_content(
                                filepath, query, regex
                            )
                            if content_match_line == 0:
                                continue

                        if name_match or content_match_line > 0:
                            ext = os.path.splitext(filename)[1].lower()
                            matches.append(FileResult(
                                path=filepath,
                                name=filename,
                                size_bytes=stat.st_size,
                                modified=datetime.fromtimestamp(stat.st_mtime).isoformat(),
                                file_type=ext or "unknown",
                                matching_line=content_match_line,
                                matching_content=content_match_text,
                            ))

                    except (PermissionError, OSError):
                        continue

                if len(matches) >= max_results:
                    break

        except Exception as e:
            logger.error(f"File search error: {e}")

        response.results = matches[:max_results]
        response.total_found = len(matches)
        response.search_time_ms = round((time.time() - start) * 1000, 1)

        return response

    async def _search_content(
        self, filepath: str, query: str, regex: bool = False
    ) -> tuple[int, str]:
        """Search for content within a file."""
        try:
            # Only search text files
            ext = os.path.splitext(filepath)[1].lower()
            text_extensions = {
                ".txt", ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp",
                ".h", ".cs", ".go", ".rs", ".rb", ".php", ".html", ".css", ".scss",
                ".json", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
                ".md", ".rst", ".log", ".csv", ".sh", ".bat", ".ps1", ".sql",
                ".r", ".swift", ".kt", ".scala", ".lua", ".perl", ".pl",
            }
            if ext not in text_extensions:
                return 0, ""

            # Check file size (skip very large files)
            if os.path.getsize(filepath) > 10 * 1024 * 1024:  # 10MB
                return 0, ""

            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                for i, line in enumerate(f, 1):
                    if i > 1000:  # Only search first 1000 lines
                        break

                    if regex:
                        try:
                            if re.search(query, line, re.IGNORECASE):
                                return i, line.strip()[:200]
                        except re.error:
                            continue
                    else:
                        if query.lower() in line.lower():
                            return i, line.strip()[:200]

        except (PermissionError, UnicodeDecodeError, OSError):
            pass

        return 0, ""

    async def search_by_extension(
        self,
        extension: str,
        search_path: Optional[str] = None,
        max_results: int = 100,
    ) -> SearchResponse:
        """Search for files by extension."""
        pattern = f"*{extension}" if extension.startswith(".") else f"*.{extension}"
        return await self.search(
            extension.lstrip("."),
            search_path=search_path,
            file_pattern=pattern,
            max_results=max_results,
        )

    async def search_large_files(
        self,
        min_size_mb: int = 100,
        search_path: Optional[str] = None,
        max_results: int = 50,
    ) -> SearchResponse:
        """Find large files."""
        return await self.search(
            "",
            search_path=search_path,
            min_size=min_size_mb * 1024 * 1024,
            max_results=max_results,
        )

    async def search_recent(
        self,
        hours: int = 24,
        search_path: Optional[str] = None,
        max_results: int = 50,
    ) -> SearchResponse:
        """Search for recently modified files."""
        import time
        cutoff = time.time() - (hours * 3600)
        path = Path(search_path) if search_path else Path.cwd()
        results = []

        try:
            for root, dirs, files in os.walk(path):
                dirs[:] = [d for d in dirs if d not in self._excluded_dirs]
                for filename in files:
                    filepath = os.path.join(root, filename)
                    try:
                        stat = os.stat(filepath)
                        if stat.st_mtime >= cutoff:
                            ext = os.path.splitext(filename)[1].lower()
                            results.append(FileResult(
                                path=filepath,
                                name=filename,
                                size_bytes=stat.st_size,
                                modified=datetime.fromtimestamp(stat.st_mtime).isoformat(),
                                file_type=ext or "unknown",
                            ))
                            if len(results) >= max_results:
                                break
                    except (PermissionError, OSError):
                        continue
                if len(results) >= max_results:
                    break
        except Exception as e:
            logger.error(f"Recent files search error: {e}")

        return SearchResponse(
            query=f"files modified in last {hours}h",
            results=results,
            total_found=len(results),
            search_path=str(path),
        )

    async def get_file_info(self, filepath: str) -> Optional[FileResult]:
        """Get detailed information about a specific file."""
        try:
            path = Path(filepath)
            if not path.exists():
                return None

            stat = path.stat()
            return FileResult(
                path=str(path.absolute()),
                name=path.name,
                size_bytes=stat.st_size,
                modified=datetime.fromtimestamp(stat.st_mtime).isoformat(),
                file_type=path.suffix.lower() or "unknown",
                is_dir=path.is_dir(),
            )
        except Exception:
            return None

    def get_status(self) -> dict:
        """Get engine status."""
        return {
            "initialized": self._initialized,
            "excluded_dirs": len(self._excluded_dirs),
            "max_scan": self.MAX_SCAN,
        }
