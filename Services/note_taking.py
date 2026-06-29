"""
HEXA OS - Note Taking Engine
================================
Rich note management with markdown, tags,
search, categories, and file export.
"""

import json
import re
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class Note:
    """A note entry."""
    id: str = ""
    title: str = ""
    content: str = ""
    category: str = "general"
    tags: list[str] = field(default_factory=list)
    is_pinned: bool = False
    is_archived: bool = False
    created_at: str = ""
    updated_at: str = ""
    word_count: int = 0

    def to_dict(self) -> dict:
        return {
            "id": self.id, "title": self.title, "content": self.content[:5000],
            "category": self.category, "tags": self.tags,
            "is_pinned": self.is_pinned, "is_archived": self.is_archived,
            "created_at": self.created_at, "updated_at": self.updated_at,
            "word_count": self.word_count,
        }


class NoteTakingEngine:
    """Rich note management engine.

    Capabilities:
    - Create, read, update, delete notes
    - Markdown support
    - Tags and categories
    - Full-text search
    - Pin important notes
    - Archive notes
    - Export to file
    - Word count and stats
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._notes: dict[str, Note] = {}
        self._save_dir = Path.home() / ".HEXA" / "notes"
        self._counter = 0
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._save_dir.mkdir(parents=True, exist_ok=True)
        await self._load_notes()
        self._initialized = True
        logger.info(f"Note Taking Engine initialized ({len(self._notes)} notes)")

    async def _load_notes(self) -> None:
        notes_file = self._save_dir / "notes.json"
        try:
            if notes_file.exists():
                with open(notes_file, "r") as f:
                    data = json.load(f)
                    for n in data.get("notes", []):
                        note = Note(**n)
                        self._notes[note.id] = note
                        self._counter = max(self._counter, int(note.id.split("_")[-1]) + 1)
        except Exception:
            self._notes = {}

    async def _save_notes(self) -> None:
        notes_file = self._save_dir / "notes.json"
        try:
            with open(notes_file, "w") as f:
                json.dump({"notes": [n.to_dict() for n in self._notes.values()]}, f, indent=2)
        except Exception as e:
            logger.warning(f"Save notes error: {e}")

    async def create(
        self,
        title: str,
        content: str = "",
        category: str = "general",
        tags: Optional[list[str]] = None,
    ) -> Note:
        """Create a new note."""
        self._counter += 1
        note = Note(
            id=f"note_{self._counter}",
            title=title,
            content=content,
            category=category,
            tags=tags or [],
            created_at=datetime.now().isoformat(),
            updated_at=datetime.now().isoformat(),
            word_count=len(content.split()),
        )
        self._notes[note.id] = note
        await self._save_notes()
        return note

    async def get(self, note_id: str) -> Optional[Note]:
        return self._notes.get(note_id)

    async def update(
        self,
        note_id: str,
        title: Optional[str] = None,
        content: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[list[str]] = None,
    ) -> bool:
        note = self._notes.get(note_id)
        if not note:
            return False
        if title is not None:
            note.title = title
        if content is not None:
            note.content = content
            note.word_count = len(content.split())
        if category is not None:
            note.category = category
        if tags is not None:
            note.tags = tags
        note.updated_at = datetime.now().isoformat()
        await self._save_notes()
        return True

    async def delete(self, note_id: str) -> bool:
        if note_id in self._notes:
            del self._notes[note_id]
            await self._save_notes()
            return True
        return False

    async def search(self, query: str) -> list[Note]:
        """Search notes by title and content."""
        query_lower = query.lower()
        results = []
        for note in self._notes.values():
            if note.is_archived:
                continue
            if (query_lower in note.title.lower() or
                    query_lower in note.content.lower() or
                    any(query_lower in tag.lower() for tag in note.tags)):
                results.append(note)
        return sorted(results, key=lambda n: n.updated_at, reverse=True)[:20]

    async def list_notes(
        self,
        category: Optional[str] = None,
        tag: Optional[str] = None,
        include_archived: bool = False,
    ) -> list[Note]:
        """List notes with optional filters."""
        notes = [
            n for n in self._notes.values()
            if (include_archived or not n.is_archived)
            and (category is None or n.category == category)
            and (tag is None or tag in n.tags)
        ]
        # Pinned first, then by date
        return sorted(notes, key=lambda n: (not n.is_pinned, n.updated_at), reverse=False)

    async def pin(self, note_id: str) -> bool:
        note = self._notes.get(note_id)
        if note:
            note.is_pinned = not note.is_pinned
            await self._save_notes()
            return True
        return False

    async def archive(self, note_id: str) -> bool:
        note = self._notes.get(note_id)
        if note:
            note.is_archived = True
            await self._save_notes()
            return True
        return False

    async def export_markdown(self, note_id: str) -> Optional[str]:
        """Export note as markdown file."""
        note = self._notes.get(note_id)
        if not note:
            return None
        md = f"# {note.title}\n\n"
        if note.tags:
            md += f"Tags: {', '.join(note.tags)}\n\n"
        md += note.content
        export_path = self._save_dir / f"{note_id}.md"
        with open(export_path, "w") as f:
            f.write(md)
        return str(export_path)

    async def get_stats(self) -> dict:
        notes = [n for n in self._notes.values() if not n.is_archived]
        total_words = sum(n.word_count for n in notes)
        categories = {}
        for n in notes:
            categories[n.category] = categories.get(n.category, 0) + 1
        return {
            "total_notes": len(notes),
            "total_words": total_words,
            "archived": len(self._notes) - len(notes),
            "categories": categories,
            "pinned": sum(1 for n in notes if n.is_pinned),
        }

    def get_status(self) -> dict:
        return {"initialized": self._initialized, "total_notes": len(self._notes)}
