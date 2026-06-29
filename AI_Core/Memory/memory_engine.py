"""
HEXA OS - Memory Engine
==========================
Multi-layered memory system with embedding-based retrieval.
Manages conversation history, long-term memory, episodic memory,
user preferences, and semantic search via vector embeddings.
"""

import json
import hashlib
import asyncio
from pathlib import Path
from typing import Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class MemoryCategory(Enum):
    CONVERSATION = "conversation"
    LONG_TERM = "long_term"
    EPISODIC = "episodic"
    SEMANTIC = "semantic"
    PROCEDURAL = "procedural"
    USER_PREFERENCE = "user_preference"
    PROJECT = "project"
    LEARNING = "learning"


class MemoryImportance(Enum):
    TRIVIAL = 0.1
    LOW = 0.3
    MEDIUM = 0.5
    HIGH = 0.7
    CRITICAL = 0.9


@dataclass
class Memory:
    """Represents a single memory entry."""
    id: Optional[int] = None
    category: MemoryCategory = MemoryCategory.LONG_TERM
    content: str = ""
    summary: Optional[str] = None
    importance: float = 0.5
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    metadata: dict = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    embedding: Optional[list[float]] = None

    @property
    def memory_hash(self) -> str:
        """Generate a unique hash for deduplication."""
        content = f"{self.category.value}:{self.content}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    @property
    def is_expired(self) -> bool:
        """Check if memory has expired."""
        if self.expires_at is None:
            return False
        return datetime.now() > self.expires_at

    def decay_score(self) -> float:
        """Calculate relevance score with time decay."""
        days_since_access = (datetime.now() - self.last_accessed).days if self.last_accessed else 999
        time_decay = 1.0 / (1.0 + days_since_access * 0.01)
        access_boost = min(self.access_count * 0.05, 0.3)
        return self.importance * time_decay + access_boost

    def to_dict(self) -> dict:
        """Serialize memory to dictionary."""
        return {
            "id": self.id,
            "category": self.category.value,
            "content": self.content,
            "summary": self.summary,
            "importance": self.importance,
            "access_count": self.access_count,
            "last_accessed": self.last_accessed.isoformat() if self.last_accessed else None,
            "created_at": self.created_at.isoformat(),
            "tags": self.tags,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Memory":
        """Deserialize memory from dictionary."""
        return cls(
            id=data.get("id"),
            category=MemoryCategory(data.get("category", "long_term")),
            content=data.get("content", ""),
            summary=data.get("summary"),
            importance=data.get("importance", 0.5),
            access_count=data.get("access_count", 0),
            last_accessed=datetime.fromisoformat(data["last_accessed"]) if data.get("last_accessed") else None,
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(),
            tags=data.get("tags", []),
            metadata=data.get("metadata", {}),
        )


@dataclass
class ConversationTurn:
    """A single turn in a conversation."""
    role: str  # user, assistant, system
    content: str
    intent: Optional[str] = None
    emotion: Optional[str] = None
    tokens_used: int = 0
    model_used: Optional[str] = None
    latency_ms: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)


class MemoryEngine:
    """Multi-layered memory system for HEXA OS.

    Manages:
    - Conversation memory (short-term, per-session)
    - Long-term memory (persistent, importance-weighted)
    - Episodic memory (events and experiences)
    - Semantic memory (facts and knowledge)
    - Procedural memory (how-to knowledge)
    - User preferences (learned behaviors)
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self.conversations: dict[str, list[ConversationTurn]] = {}
        self.long_term_cache: dict[int, Memory] = {}
        self._embedding_model = None
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize memory engine and load recent memories."""
        if self._initialized:
            return

        if self.db:
            self.db.connect()
            self.db.initialize()
            try:
                # Load recent conversations into memory to avoid losing them on crash
                rows = self.db.fetch_all(
                    "SELECT * FROM conversations ORDER BY created_at ASC LIMIT 1000"
                )
                for row in rows:
                    sess_id = row["session_id"]
                    if sess_id not in self.conversations:
                        self.conversations[sess_id] = []
                    self.conversations[sess_id].append(ConversationTurn(
                        role=row["role"],
                        content=row["content"],
                        intent=row["intent"],
                        emotion=row["emotion"],
                        tokens_used=row["tokens_used"],
                        model_used=row["model_used"],
                        latency_ms=row["latency_ms"],
                        timestamp=datetime.fromisoformat(row["created_at"]) if isinstance(row["created_at"], str) else datetime.now(),
                    ))
            except Exception as e:
                logger.error(f"Failed to load conversations from db: {e}")

        await self._load_embedding_model()
        await self._load_recent_memories()
        self._initialized = True
        logger.info("Memory Engine initialized")

    async def _load_embedding_model(self) -> None:
        """Load the sentence transformer model for embeddings."""
        try:
            from sentence_transformers import SentenceTransformer
            model_name = self.config.ai.embedding_model if self.config else "all-MiniLM-L6-v2"
            self._embedding_model = SentenceTransformer(model_name)
            logger.info(f"Embedding model loaded: {model_name}")
        except ImportError:
            logger.warning("sentence-transformers not available, embeddings disabled")
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")

    async def _load_recent_memories(self) -> None:
        """Preload recent important memories into cache."""
        if not self.db:
            return
        try:
            rows = self.db.fetch_all(
                """SELECT * FROM memories
                   WHERE category != 'conversation'
                   ORDER BY importance DESC, updated_at DESC
                   LIMIT 100"""
            )
            for row in rows:
                embedding = None
                if row["embedding"]:
                    try:
                        embedding = json.loads(row["embedding"].decode("utf-8") if isinstance(row["embedding"], bytes) else row["embedding"])
                    except Exception:
                        pass
                memory = Memory(
                    id=row["id"],
                    category=MemoryCategory(row["category"]),
                    content=row["content"],
                    summary=row["summary"],
                    importance=row["importance"],
                    access_count=row["access_count"],
                    last_accessed=datetime.fromisoformat(row["last_accessed"]) if row["last_accessed"] else None,
                    created_at=datetime.fromisoformat(row["created_at"]),
                    tags=json.loads(row["tags"]) if row["tags"] else [],
                    metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                    embedding=embedding,
                )
                self.long_term_cache[memory.id] = memory
            logger.info(f"Loaded {len(self.long_term_cache)} memories into cache")
        except Exception as e:
            logger.error(f"Failed to load memories: {e}")

    # â”€â”€ Conversation Memory â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def start_session(self, session_id: str) -> None:
        """Start a new conversation session."""
        self.conversations[session_id] = []
        logger.debug(f"New conversation session: {session_id}")

    def add_conversation_turn(
        self,
        session_id: str,
        role: str,
        content: str,
        intent: Optional[str] = None,
        emotion: Optional[str] = None,
        tokens_used: int = 0,
        model_used: Optional[str] = None,
        latency_ms: float = 0.0,
    ) -> ConversationTurn:
        """Add a turn to the current conversation."""
        turn = ConversationTurn(
            role=role,
            content=content,
            intent=intent,
            emotion=emotion,
            tokens_used=tokens_used,
            model_used=model_used,
            latency_ms=latency_ms,
        )

        if session_id not in self.conversations:
            self.conversations[session_id] = []
        self.conversations[session_id].append(turn)

        if self.db:
            self.db.execute(
                """INSERT INTO conversations (session_id, role, content, intent, emotion, tokens_used, model_used, latency_ms)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (session_id, role, content, intent, emotion, tokens_used, model_used, latency_ms),
            )

        return turn

    def get_conversation_context(
        self, session_id: str, max_turns: int = 20
    ) -> list[ConversationTurn]:
        """Get recent conversation context."""
        turns = self.conversations.get(session_id, [])
        return turns[-max_turns:]

    def get_conversation_summary(self, session_id: str) -> str:
        """Generate a summary of the current conversation."""
        turns = self.conversations.get(session_id, [])
        if not turns:
            return "No conversation history."

        user_msgs = [t.content for t in turns if t.role == "user"]
        assistant_msgs = [t.content for t in turns if t.role == "assistant"]

        summary_parts = [f"Conversation with {len(turns)} turns."]
        if user_msgs:
            summary_parts.append(f"User topics: {'; '.join(user_msgs[-3:])}")
        return " ".join(summary_parts)

    async def persist_conversation(self, session_id: str) -> None:
        """Persist important conversation segments to long-term memory."""
        turns = self.conversations.get(session_id, [])
        if not turns or not self.db:
            return

        # Extract key moments
        key_turns = [t for t in turns if t.intent or t.emotion]
        if not key_turns and len(turns) > 10:
            key_turns = turns[::3]  # Sample every 3rd turn

        for turn in key_turns[:10]:
            importance = 0.3
            if turn.intent:
                importance += 0.2
            if turn.emotion:
                importance += 0.1

            await self.store_memory(
                category=MemoryCategory.CONVERSATION,
                content=turn.content,
                importance=min(importance, 1.0),
                metadata={"role": turn.role, "intent": turn.intent, "emotion": turn.emotion},
            )

    # â”€â”€ Long-Term Memory â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def store_memory(
        self,
        content: str,
        category: MemoryCategory = MemoryCategory.LONG_TERM,
        importance: float = 0.5,
        tags: Optional[list[str]] = None,
        metadata: Optional[dict] = None,
        summary: Optional[str] = None,
        ttl_days: Optional[int] = None,
    ) -> Optional[int]:
        """Store a memory in long-term storage."""
        embedding = None
        if self._embedding_model:
            embedding = self._embedding_model.encode(content).tolist()

        memory = Memory(
            category=category,
            content=content,
            summary=summary,
            importance=importance,
            tags=tags or [],
            metadata=metadata or {},
            embedding=embedding,
        )

        if ttl_days:
            memory.expires_at = datetime.now() + timedelta(days=ttl_days)

        if self.db:
            cursor = self.db.execute(
                """INSERT INTO memories (category, content, summary, embedding, importance, tags, metadata, expires_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    category.value,
                    content,
                    summary,
                    json.dumps(embedding).encode("utf-8") if embedding else None,
                    importance,
                    json.dumps(tags or []),
                    json.dumps(metadata or {}),
                    memory.expires_at.isoformat() if memory.expires_at else None,
                ),
            )
            memory.id = cursor.lastrowid
            self.long_term_cache[memory.id] = memory
            logger.debug(f"Stored memory [{category.value}]: {content[:80]}...")
            return memory.id
        return None

    async def recall(
        self,
        query: str,
        category: Optional[MemoryCategory] = None,
        top_k: int = 10,
        min_importance: float = 0.0,
        use_embedding: bool = True,
    ) -> list[Memory]:
        """Recall memories relevant to a query."""
        if self.db:
            query_clause = "WHERE 1=1"
            params = []

            if category:
                query_clause += " AND category = ?"
                params.append(category.value)

            if min_importance > 0:
                query_clause += " AND importance >= ?"
                params.append(min_importance)

            rows = self.db.fetch_all(
                f"SELECT * FROM memories {query_clause} ORDER BY updated_at DESC LIMIT 500",
                tuple(params),
            )

            memories = []
            for row in rows:
                m = Memory(
                    id=row["id"],
                    category=MemoryCategory(row["category"]),
                    content=row["content"],
                    summary=row["summary"],
                    importance=row["importance"],
                    access_count=row["access_count"],
                    last_accessed=datetime.fromisoformat(row["last_accessed"]) if row["last_accessed"] else None,
                    created_at=datetime.fromisoformat(row["created_at"]),
                    tags=json.loads(row["tags"]) if row["tags"] else [],
                    metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                )
                memories.append(m)

            # Score and rank
            if use_embedding and self._embedding_model and memories:
                query_embedding = self._embedding_model.encode(query).tolist()
                for m in memories:
                    if m.id in self.long_term_cache and self.long_term_cache[m.id].embedding:
                        sim = self._cosine_similarity(query_embedding, self.long_term_cache[m.id].embedding)
                    else:
                        sim = self._text_similarity(query, m.content)
                    m._score = sim * m.decay_score()
                memories.sort(key=lambda x: getattr(x, "_score", 0), reverse=True)
            else:
                for m in memories:
                    m._score = m.decay_score()
                memories.sort(key=lambda x: getattr(x, "_score", 0), reverse=True)

            # Update access counts
            for m in memories[:top_k]:
                if self.db:
                    self.db.execute(
                        "UPDATE memories SET access_count = access_count + 1, last_accessed = CURRENT_TIMESTAMP WHERE id = ?",
                        (m.id,),
                    )
                m.access_count += 1
                m.last_accessed = datetime.now()

            return memories[:top_k]

        return []

    # â”€â”€ User Preferences â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def learn_preference(self, key: str, value: str, confidence: float = 0.5) -> None:
        """Learn or reinforce a user preference."""
        if self.db:
            existing = self.db.fetch_one(
                "SELECT id, confidence FROM user_preferences WHERE key = ?", (key,)
            )
            if existing:
                new_confidence = min(confidence * 0.5 + existing["confidence"] * 0.5, 1.0)
                self.db.execute(
                    "UPDATE user_preferences SET value = ?, confidence = ?, last_reinforced = CURRENT_TIMESTAMP WHERE key = ?",
                    (value, new_confidence, key),
                )
            else:
                self.db.execute(
                    "INSERT INTO user_preferences (key, value, confidence) VALUES (?, ?, ?)",
                    (key, value, confidence),
                )
            logger.debug(f"Learned preference: {key} = {value} (conf={confidence:.2f})")

    async def get_preference(self, key: str) -> Optional[str]:
        """Retrieve a learned user preference."""
        if self.db:
            row = self.db.fetch_one(
                "SELECT value FROM user_preferences WHERE key = ? ORDER BY confidence DESC LIMIT 1",
                (key,),
            )
            return row["value"] if row else None
        return None

    async def get_all_preferences(self) -> dict[str, str]:
        """Get all learned user preferences."""
        if self.db:
            rows = self.db.fetch_all(
                "SELECT key, value, confidence FROM user_preferences ORDER BY confidence DESC"
            )
            return {row["key"]: row["value"] for row in rows}
        return {}

    # â”€â”€ Memory Management â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def forget(self, memory_id: int) -> bool:
        """Delete a specific memory."""
        if self.db:
            self.db.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            self.long_term_cache.pop(memory_id, None)
            return True
        return False

    async def cleanup_expired(self) -> int:
        """Remove expired memories and return count removed."""
        if self.db:
            cursor = self.db.execute(
                "DELETE FROM memories WHERE expires_at IS NOT NULL AND expires_at < CURRENT_TIMESTAMP"
            )
            count = cursor.rowcount
            if count > 0:
                logger.info(f"Cleaned up {count} expired memories")
            return count
        return 0

    async def get_stats(self) -> dict:
        """Get memory system statistics."""
        stats = {"total_memories": 0, "by_category": {}, "cache_size": len(self.long_term_cache)}
        if self.db:
            rows = self.db.fetch_all(
                "SELECT category, COUNT(*) as cnt FROM memories GROUP BY category"
            )
            for row in rows:
                stats["by_category"][row["category"]] = row["cnt"]
                stats["total_memories"] += row["cnt"]
        return stats

    # â”€â”€ Utility Methods â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        """Compute cosine similarity between two vectors."""
        dot_product = sum(x * y for x, y in zip(a, b))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot_product / (norm_a * norm_b)

    @staticmethod
    def _text_similarity(text1: str, text2: str) -> float:
        """Simple text similarity based on word overlap."""
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        if not words1 or not words2:
            return 0.0
        intersection = words1 & words2
        union = words1 | words2
        return len(intersection) / len(union)
