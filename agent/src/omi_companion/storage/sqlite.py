"""Local offline-first SQLite buffer.

Everything is written here first, marked synced=0. `supabase_sync.py` pushes
rows to Supabase and flips synced=1. Mirrors the Omi/GRDB pattern.
"""
import json

import aiosqlite
from loguru import logger

from ..config import settings
from ..events import Event
from ..schemas import Message

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    route TEXT,
    payload_json TEXT,
    at TEXT NOT NULL,
    synced INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    modality TEXT,
    created_at TEXT NOT NULL,
    synced INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    content TEXT NOT NULL,
    tags_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    synced INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS meals (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    photo_path TEXT,
    calories INTEGER,
    sugar_g REAL,
    items_json TEXT,
    logged_at TEXT NOT NULL,
    synced INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS observations (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    content TEXT,
    metadata_json TEXT,
    captured_at TEXT NOT NULL,
    synced INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_events_synced ON events(synced);
CREATE INDEX IF NOT EXISTS ix_messages_synced ON messages(synced);
"""


async def init_db() -> None:
    async with aiosqlite.connect(settings.db_path) as db:
        await db.executescript(_SCHEMA)
        await db.commit()
    logger.info("sqlite ready · {}", settings.db_path)


async def log_event(ev: Event, route: str) -> None:
    # Drop raw PCM / frame bytes from payload before persisting.
    safe_payload = {k: v for k, v in ev.payload.items() if k not in ("pcm", "frame")}
    async with aiosqlite.connect(settings.db_path) as db:
        await db.execute(
            "INSERT INTO events(kind, route, payload_json, at) VALUES (?,?,?,?)",
            (ev.kind.value, route, json.dumps(safe_payload, default=str), ev.at.isoformat()),
        )
        await db.commit()


async def save_message(m: Message) -> None:
    async with aiosqlite.connect(settings.db_path) as db:
        await db.execute(
            "INSERT OR REPLACE INTO messages(id,user_id,role,content,modality,created_at) VALUES (?,?,?,?,?,?)",
            (str(m.id), m.user_id, m.role, m.content, m.modality, m.created_at.isoformat()),
        )
        await db.commit()


async def save_memory(user_id: str, content: str, tags: list[str] | None = None) -> None:
    import uuid
    async with aiosqlite.connect(settings.db_path) as db:
        await db.execute(
            "INSERT INTO memories(id,user_id,content,tags_json) VALUES (?,?,?,?)",
            (str(uuid.uuid4()), user_id, content, json.dumps(tags or [])),
        )
        await db.commit()


async def recent_memories(user_id: str, k: int = 5) -> list[str]:
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT content FROM memories WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
            (user_id, k),
        )
        rows = await cur.fetchall()
    return [r[0] for r in rows]


async def recent_messages(user_id: str, k: int = 6) -> list[tuple[str, str]]:
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT role,content FROM messages WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
            (user_id, k),
        )
        rows = await cur.fetchall()
    return [(r[0], r[1]) for r in reversed(rows)]
