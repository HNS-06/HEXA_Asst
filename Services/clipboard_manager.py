"""
HEXA OS - Clipboard Manager
================================
Advanced clipboard with history, pinned items,
search, images, and cross-device sync.
"""

import json
import time
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class ClipboardItem:
    """A clipboard entry."""
    content: str = ""
    content_type: str = "text"  # text, image, file, code
    source_app: str = ""
    timestamp: str = ""
    is_pinned: bool = False
    tags: list[str] = field(default_factory=list)
    preview: str = ""

    def to_dict(self) -> dict:
        return {
            "content": self.content[:2000],
            "content_type": self.content_type,
            "source_app": self.source_app,
            "timestamp": self.timestamp,
            "is_pinned": self.is_pinned,
            "tags": self.tags,
            "preview": self.preview[:200],
        }


class ClipboardManager:
    """Advanced clipboard manager.

    Capabilities:
    - Clipboard history tracking
    - Pin important items
    - Search clipboard history
    - Content type detection (text, code, URL, email)
    - Auto-categorization
    - Cross-device sync via file
    - Maximum history limit
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._history: list[ClipboardItem] = []
        self._max_history = 100
        self._last_content = ""
        self._monitoring = False
        self._initialized = False
        self._save_path = Path.home() / ".HEXA" / "clipboard.json"

    async def initialize(self) -> None:
        if self._initialized:
            return
        await self._load_history()
        self._initialized = True
        logger.info("Clipboard Manager initialized")

    async def _load_history(self) -> None:
        try:
            if self._save_path.exists():
                with open(self._save_path, "r") as f:
                    data = json.load(f)
                    self._history = [
                        ClipboardItem(**item) for item in data.get("history", [])
                    ]
        except Exception:
            self._history = []

    async def _save_history(self) -> None:
        try:
            self._save_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._save_path, "w") as f:
                json.dump({
                    "history": [item.to_dict() for item in self._history[-self._max_history:]]
                }, f, indent=2)
        except Exception as e:
            logger.warning(f"Save clipboard error: {e}")

    async def copy(
        self,
        content: str,
        content_type: Optional[str] = None,
        source_app: str = "",
        tags: Optional[list[str]] = None,
    ) -> ClipboardItem:
        """Copy content to clipboard and track it."""
        item = ClipboardItem(
            content=content,
            content_type=content_type or self._detect_type(content),
            source_app=source_app,
            timestamp=datetime.now().isoformat(),
            tags=tags or [],
            preview=content[:200],
        )

        # Avoid duplicates
        if self._history and self._history[-1].content == content:
            return self._history[-1]

        self._history.append(item)

        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history // 2:]

        await self._save_history()
        return item

    async def paste(self) -> Optional[str]:
        """Get the last clipboard content."""
        try:
            import win32clipboard
            win32clipboard.OpenClipboard()
            try:
                content = win32clipboard.GetClipboardData()
                return content if isinstance(content, str) else str(content)
            finally:
                win32clipboard.CloseClipboard()
        except Exception:
            if self._history:
                return self._history[-1].content
            return None

    async def get_history(self, limit: int = 50) -> list[ClipboardItem]:
        return list(reversed(self._history[-limit:]))

    async def search(self, query: str) -> list[ClipboardItem]:
        query_lower = query.lower()
        return [
            item for item in reversed(self._history)
            if query_lower in item.content.lower()
        ][:20]

    async def pin(self, index: int) -> bool:
        if 0 <= index < len(self._history):
            self._history[index].is_pinned = True
            await self._save_history()
            return True
        return False

    async def unpin(self, index: int) -> bool:
        if 0 <= index < len(self._history):
            self._history[index].is_pinned = False
            await self._save_history()
            return True
        return False

    async def get_pinned(self) -> list[ClipboardItem]:
        return [item for item in self._history if item.is_pinned]

    async def clear(self, keep_pinned: bool = True) -> int:
        count = len(self._history)
        if keep_pinned:
            self._history = [item for item in self._history if item.is_pinned]
        else:
            self._history.clear()
        await self._save_history()
        return count - len(self._history)

    def _detect_type(self, content: str) -> str:
        content_stripped = content.strip()
        if content_stripped.startswith(("http://", "https://")):
            return "url"
        if any(content_stripped.endswith(ext) for ext in [".py", ".js", ".ts", ".java", ".c", ".cpp", ".go", ".rs"]):
            return "code"
        if any(kw in content_stripped for kw in ["def ", "class ", "import ", "function ", "const ", "let "]):
            return "code"
        if content_stripped.startswith(("{", "[", "<")):
            return "code"
        return "text"

    def get_status(self) -> dict:
        return {
            "initialized": self._initialized,
            "history_size": len(self._history),
            "pinned_count": sum(1 for i in self._history if i.is_pinned),
            "max_history": self._max_history,
        }
