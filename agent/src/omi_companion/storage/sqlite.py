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


async def save_meal(
    user_id: str,
    photo_path: str | None,
    items: list[str],
    calories: int,
    sugar_g: float,
) -> str:
    import uuid
    meal_id = str(uuid.uuid4())
    async with aiosqlite.connect(settings.db_path) as db:
        await db.execute(
            "INSERT INTO meals(id,user_id,photo_path,calories,sugar_g,items_json,logged_at) "
            "VALUES (?,?,?,?,?,?,datetime('now'))",
            (meal_id, user_id, photo_path, calories, sugar_g, json.dumps(items)),
        )
        await db.commit()
    return meal_id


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


async def today_screen_summary() -> dict[str, int]:
    """Minutes per category from APP_DURATION events logged in the last 24h."""
    import json as _json
    out: dict[str, int] = {}
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT payload_json FROM events WHERE kind='app_duration' AND at >= datetime('now','-1 day')"
        )
        for (raw,) in await cur.fetchall():
            try:
                p = _json.loads(raw or "{}")
                cat = p.get("category") or "other"
                out[cat] = out.get(cat, 0) + int(p.get("duration_s", 0)) // 60
            except Exception:
                continue
    return out


async def last_observations(user_id: str, k: int = 3) -> list[str]:
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT kind,content FROM observations WHERE user_id=? ORDER BY captured_at DESC LIMIT ?",
            (user_id, k),
        )
        rows = await cur.fetchall()
    return [f"{r[0]}: {r[1]}" for r in rows if r[1]]
