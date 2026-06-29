"""
HEXA OS - Database Schema & Manager
========================================
SQLite-based persistent storage for memory, tasks, logs, and state.
"""

import sqlite3
import asyncio
from pathlib import Path
from typing import Optional, Any
from datetime import datetime
from contextlib import contextmanager
from loguru import logger


SCHEMA_VERSION = 1

SCHEMA_SQL = """
-- ============================================
-- HEXA OS Database Schema v1
-- ============================================

-- Core memory storage
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL CHECK(category IN (
        'conversation', 'long_term', 'episodic', 'semantic',
        'procedural', 'user_preference', 'project', 'learning'
    )),
    content TEXT NOT NULL,
    summary TEXT,
    embedding BLOB,
    importance REAL DEFAULT 0.5,
    access_count INTEGER DEFAULT 0,
    last_accessed TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP,
    metadata TEXT,
    tags TEXT
);

CREATE INDEX IF NOT EXISTS idx_memories_category ON memories(category);
CREATE INDEX IF NOT EXISTS idx_memories_importance ON memories(importance DESC);
CREATE INDEX IF NOT EXISTS idx_memories_created ON memories(created_at DESC);

-- Conversation history
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    intent TEXT,
    emotion TEXT,
    tokens_used INTEGER DEFAULT 0,
    model_used TEXT,
    latency_ms REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata TEXT
);

CREATE INDEX IF NOT EXISTS idx_conversations_session ON conversations(session_id);
CREATE INDEX IF NOT EXISTS idx_conversations_created ON conversations(created_at DESC);

-- Task queue and history
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN (
        'pending', 'queued', 'running', 'completed', 'failed', 'cancelled'
    )),
    priority INTEGER DEFAULT 5 CHECK(priority BETWEEN 1 AND 10),
    agent_type TEXT,
    scheduled_at TIMESTAMP,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    result TEXT,
    error TEXT,
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    parent_task_id INTEGER REFERENCES tasks(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata TEXT
);

CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_scheduled ON tasks(scheduled_at);
CREATE INDEX IF NOT EXISTS idx_tasks_priority ON tasks(priority DESC);

-- Agent state tracking
CREATE TABLE IF NOT EXISTS agents (
    id TEXT PRIMARY KEY,
    agent_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'idle' CHECK(status IN (
        'idle', 'active', 'blocked', 'error', 'offline'
    )),
    current_task_id INTEGER REFERENCES tasks(id),
    total_tasks_completed INTEGER DEFAULT 0,
    total_errors INTEGER DEFAULT 0,
    last_active TIMESTAMP,
    configuration TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- System events and audit log
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    severity TEXT DEFAULT 'info' CHECK(severity IN (
        'debug', 'info', 'warning', 'error', 'critical'
    )),
    source TEXT NOT NULL,
    message TEXT NOT NULL,
    data TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_severity ON events(severity);
CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at DESC);

-- Plugin registry
CREATE TABLE IF NOT EXISTS plugins (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    version TEXT NOT NULL,
    description TEXT,
    author TEXT,
    status TEXT DEFAULT 'disabled' CHECK(status IN (
        'enabled', 'disabled', 'error', 'uninstalled'
    )),
    permissions TEXT,
    configuration TEXT,
    installed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_loaded TIMESTAMP
);

-- Automation rules
CREATE TABLE IF NOT EXISTS automation_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    trigger_type TEXT NOT NULL CHECK(trigger_type IN (
        'event', 'schedule', 'condition', 'voice', 'manual'
    )),
    trigger_config TEXT NOT NULL,
    actions TEXT NOT NULL,
    enabled INTEGER DEFAULT 1,
    last_triggered TIMESTAMP,
    trigger_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata TEXT
);

-- Knowledge graph nodes
CREATE TABLE IF NOT EXISTS knowledge_nodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    node_type TEXT NOT NULL,
    label TEXT NOT NULL,
    properties TEXT,
    embedding BLOB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS knowledge_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER REFERENCES knowledge_nodes(id),
    target_id INTEGER REFERENCES knowledge_nodes(id),
    relationship TEXT NOT NULL,
    weight REAL DEFAULT 1.0,
    properties TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- System state snapshots
CREATE TABLE IF NOT EXISTS system_state (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    state_type TEXT NOT NULL,
    data TEXT NOT NULL,
    captured_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_system_state_type ON system_state(state_type);

-- User preferences learned over time
CREATE TABLE IF NOT EXISTS user_preferences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL UNIQUE,
    value TEXT NOT NULL,
    confidence REAL DEFAULT 0.5,
    source TEXT DEFAULT 'observed',
    learned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_reinforced TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Notification history
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    severity TEXT DEFAULT 'info',
    source TEXT,
    read INTEGER DEFAULT 0,
    dismissed INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Schema versioning
CREATE TABLE IF NOT EXISTS schema_info (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    description TEXT
);
"""


class HEXADatabase:
    """Async-compatible database manager for HEXA OS."""

    def __init__(self, db_path: str = "Database/HEXA.db") -> None:
        db_path_obj = Path(db_path)
        if not db_path_obj.is_absolute():
            db_path_obj = Path(__file__).parent.parent.absolute() / db_path_obj
        self.db_path = db_path_obj
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection: Optional[sqlite3.Connection] = None
        self._lock = asyncio.Lock()

    def connect(self) -> None:
        """Establish database connection."""
        if self._connection:
            return

        self._connection = sqlite3.connect(
            str(self.db_path),
            check_same_thread=False,
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA synchronous=NORMAL")
        self._connection.execute("PRAGMA foreign_keys=ON")
        self._connection.execute("PRAGMA cache_size=-8000")
        logger.info(f"Database connected: {self.db_path}")

    def initialize(self) -> None:
        """Create schema if it doesn't exist."""
        if not self._connection:
            self.connect()

        self._connection.executescript(SCHEMA_SQL)
        self._connection.execute(
            "INSERT OR IGNORE INTO schema_info (version, description) VALUES (?, ?)",
            (SCHEMA_VERSION, "Initial schema"),
        )
        self._connection.commit()
        logger.info(f"Database initialized (schema v{SCHEMA_VERSION})")

    @contextmanager
    def transaction(self):
        """Context manager for database transactions."""
        if not self._connection:
            self.connect()
        cursor = self._connection.cursor()
        try:
            yield cursor
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

    def execute(self, query: str, params: tuple = ()) -> sqlite3.Cursor:
        """Execute a query within a transaction."""
        with self.transaction() as cursor:
            return cursor.execute(query, params)

    def executemany(self, query: str, params_list: list) -> sqlite3.Cursor:
        """Execute a query with many parameter sets."""
        with self.transaction() as cursor:
            return cursor.executemany(query, params_list)

    def fetch_one(self, query: str, params: tuple = ()) -> Optional[sqlite3.Row]:
        """Fetch a single row."""
        cursor = self.execute(query, params)
        return cursor.fetchone()

    def fetch_all(self, query: str, params: tuple = ()) -> list[sqlite3.Row]:
        """Fetch all matching rows."""
        cursor = self.execute(query, params)
        return cursor.fetchall()

    def close(self) -> None:
        """Close the database connection."""
        if self._connection:
            self._connection.close()
            self._connection = None
            logger.info("Database connection closed")

    def backup(self, backup_path: str) -> None:
        """Create a database backup."""
        if not self._connection:
            raise RuntimeError("Database not connected")
        backup_conn = sqlite3.connect(backup_path)
        self._connection.backup(backup_conn)
        backup_conn.close()
        logger.info(f"Database backed up to {backup_path}")

    def get_stats(self) -> dict:
        """Get database statistics."""
        stats = {}
        tables = [
            "memories", "conversations", "tasks", "agents",
            "events", "plugins", "automation_rules",
            "knowledge_nodes", "knowledge_edges",
        ]
        for table in tables:
            try:
                cursor = self.execute(f"SELECT COUNT(*) FROM {table}")
                stats[table] = cursor.fetchone()[0]
            except sqlite3.OperationalError:
                stats[table] = 0
        return stats
