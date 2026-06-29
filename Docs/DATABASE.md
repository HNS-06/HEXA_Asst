# HEXA OS - Database Schema

## Overview

HEXA OS uses SQLite for persistent storage. The database file is located at `Database/HEXA.db`.

## Tables

### memories
Stores all types of memories (conversation, long-term, episodic, etc.)

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| category | TEXT | Memory category |
| content | TEXT | Memory content |
| summary | TEXT | Optional summary |
| embedding | BLOB | Vector embedding |
| importance | REAL | Importance score (0-1) |
| access_count | INTEGER | Number of times accessed |
| last_accessed | TIMESTAMP | Last access time |
| created_at | TIMESTAMP | Creation time |
| expires_at | TIMESTAMP | Expiration time |
| metadata | TEXT | JSON metadata |
| tags | TEXT | JSON tags array |

### conversations
Stores conversation history.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| session_id | TEXT | Session identifier |
| role | TEXT | user/assistant/system |
| content | TEXT | Message content |
| intent | TEXT | Detected intent |
| emotion | TEXT | Detected emotion |
| tokens_used | INTEGER | Token count |
| model_used | TEXT | LLM model used |
| latency_ms | FLOAT | Response latency |
| created_at | TIMESTAMP | Message time |

### tasks
Task queue and history.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| name | TEXT | Task name |
| description | TEXT | Task description |
| status | TEXT | pending/running/completed/failed |
| priority | INTEGER | 1-10 (1=highest) |
| agent_type | TEXT | Assigned agent |
| scheduled_at | TIMESTAMP | Scheduled time |
| started_at | TIMESTAMP | Start time |
| completed_at | TIMESTAMP | Completion time |
| result | TEXT | Task result |
| error | TEXT | Error message |

### agents
Agent state tracking.

| Column | Type | Description |
|--------|------|-------------|
| id | TEXT | Agent identifier |
| agent_type | TEXT | Agent type |
| status | TEXT | idle/active/blocked/error |
| current_task_id | INTEGER | Current task |
| total_tasks_completed | INTEGER | Task count |
| total_errors | INTEGER | Error count |
| last_active | TIMESTAMP | Last activity |

### events
Audit and event log.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| event_type | TEXT | Event type |
| severity | TEXT | debug/info/warning/error |
| source | TEXT | Event source |
| message | TEXT | Event message |
| data | TEXT | JSON event data |
| created_at | TIMESTAMP | Event time |

### plugins
Plugin registry.

| Column | Type | Description |
|--------|------|-------------|
| id | TEXT | Plugin identifier |
| name | TEXT | Plugin name |
| version | TEXT | Version string |
| status | TEXT | enabled/disabled/error |
| permissions | TEXT | JSON permissions |
| configuration | TEXT | JSON config |

### automation_rules
Event-driven automation rules.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| name | TEXT | Rule name |
| trigger_type | TEXT | event/schedule/condition |
| trigger_config | TEXT | JSON trigger config |
| actions | TEXT | JSON actions array |
| enabled | INTEGER | 0/1 enabled flag |
| trigger_count | INTEGER | Times triggered |

### knowledge_nodes
Knowledge graph nodes.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| node_type | TEXT | Node type |
| label | TEXT | Node label |
| properties | TEXT | JSON properties |
| embedding | BLOB | Vector embedding |

### knowledge_edges
Knowledge graph relationships.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| source_id | INTEGER | Source node ID |
| target_id | INTEGER | Target node ID |
| relationship | TEXT | Relationship type |
| weight | REAL | Relationship weight |

### user_preferences
Learned user preferences.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| key | TEXT | Preference key |
| value | TEXT | Preference value |
| confidence | REAL | Confidence score |
| source | TEXT | Learning source |

### notifications
Notification history.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| title | TEXT | Notification title |
| message | TEXT | Notification message |
| severity | TEXT | Info/warning/error |
| source | TEXT | Notification source |
| read | INTEGER | 0/1 read flag |
