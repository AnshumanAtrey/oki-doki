"""Local offline-first SQLite buffer.

Everything is written here first, marked synced=0. `supabase_sync.py` pushes
rows to Supabase and flips synced=1. Mirrors the Omi/GRDB pattern.
"""
import json
import re

import aiosqlite
from loguru import logger

_NORM_RE = re.compile(r"[^a-z0-9 ]+")


def _normalize_content(s: str) -> str:
    """Lowercase + collapse non-alphanumerics to spaces for dedup comparison."""
    return _NORM_RE.sub(" ", (s or "").lower()).strip()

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
    memory_type TEXT DEFAULT 'other',
    importance TEXT DEFAULT 'episodic',
    valid_from TEXT,
    valid_until TEXT,
    embedding_json TEXT,          -- Gemini embedding as JSON array of floats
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
    title TEXT,
    content TEXT,
    severity TEXT DEFAULT 'info',
    metadata_json TEXT,
    metadata_photo_path TEXT,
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


async def save_memory(
    user_id: str,
    content: str,
    tags: list[str] | None = None,
    memory_type: str = "other",
    importance: str = "episodic",
    valid_from: str | None = None,
    valid_until: str | None = None,
    dedup: bool = True,
) -> str:
    """Save a memory locally with a Gemini embedding attached. If `dedup=True`
    (default) and an existing memory for this user normalizes to the same
    content, return that memory's id instead of inserting a duplicate — this
    prevents the same fact showing up twice when multiple extraction paths
    (typed_memories + legacy new_memory + conversation summary) all fire.
    """
    import uuid

    from ..brain.embeddings import embed

    norm = _normalize_content(content)
    if dedup and norm:
        async with aiosqlite.connect(settings.db_path) as db:
            # Bounded scan — recent 500 rows per user is plenty at hackathon scale.
            cur = await db.execute(
                "SELECT id, content FROM memories WHERE user_id=? "
                "ORDER BY created_at DESC LIMIT 500",
                (user_id,),
            )
            for (existing_id, existing_content) in await cur.fetchall():
                if _normalize_content(existing_content) == norm:
                    logger.debug("memory dedup · reusing {} for {!r}",
                                 existing_id, content[:60])
                    return existing_id

    mem_id = str(uuid.uuid4())
    vec = await embed(content)
    embedding_json = json.dumps(vec) if vec else None

    async with aiosqlite.connect(settings.db_path) as db:
        await db.execute(
            "INSERT INTO memories(id,user_id,content,tags_json,memory_type,"
            "importance,valid_from,valid_until,embedding_json) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (mem_id, user_id, content, json.dumps(tags or []),
             memory_type, importance, valid_from, valid_until, embedding_json),
        )
        await db.commit()
    return mem_id


async def save_observation(
    user_id: str,
    kind: str,
    title: str | None,
    content: str | None,
    severity: str = "info",
    metadata: dict | None = None,
    photo_path: str | None = None,
) -> str:
    import uuid
    obs_id = str(uuid.uuid4())
    async with aiosqlite.connect(settings.db_path) as db:
        await db.execute(
            "INSERT INTO observations(id,user_id,kind,title,content,severity,"
            "metadata_json,metadata_photo_path,captured_at) "
            "VALUES (?,?,?,?,?,?,?,?,datetime('now'))",
            (obs_id, user_id, kind, title, content, severity,
             json.dumps(metadata or {}), photo_path),
        )
        await db.commit()
    return obs_id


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
    """Recency fallback — used when Supabase is unreachable / embeddings absent."""
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT content FROM memories WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
            (user_id, k),
        )
        rows = await cur.fetchall()
    return [r[0] for r in rows]


def _supabase_client():
    if not (settings.supabase_url and settings.supabase_service_role_key):
        return None
    try:
        from supabase import create_client  # type: ignore
        return create_client(settings.supabase_url, settings.supabase_service_role_key)
    except Exception:
        return None


async def relevant_memories(user_id: str, query_text: str, k: int = 5) -> list[str]:
    """Semantic retrieval — embeds the query and returns top-K memories by
    cosine similarity via the Supabase `match_memories` RPC. Falls back to
    recency if anything goes wrong (offline, rate-limited, etc.)."""
    import asyncio as _asyncio
    from ..brain.embeddings import embed

    query_text = (query_text or "").strip()
    if not query_text:
        return await recent_memories(user_id, k=k)

    vec = await embed(query_text)
    client = _supabase_client()
    if vec is None or client is None:
        return await recent_memories(user_id, k=k)

    try:
        res = await _asyncio.to_thread(
            lambda: client.rpc("match_memories", {
                "_user_id": user_id,
                "_query_vec": vec,
                "_k": k,
            }).execute()
        )
        rows = res.data or []
        return [r["content"] for r in rows if r.get("content")]
    except Exception:
        logger.exception("relevant_memories RPC failed — falling back to recency")
        return await recent_memories(user_id, k=k)


async def permanent_memories(user_id: str) -> list[str]:
    """Always-in-context memories (importance='permanent'). Comes from cloud
    so profile changes made on a different device are reflected immediately."""
    import asyncio as _asyncio
    client = _supabase_client()
    if client is None:
        # Local fallback
        async with aiosqlite.connect(settings.db_path) as db:
            cur = await db.execute(
                "SELECT content FROM memories WHERE user_id=? AND importance='permanent' "
                "ORDER BY created_at DESC",
                (user_id,),
            )
            rows = await cur.fetchall()
        return [r[0] for r in rows]
    try:
        res = await _asyncio.to_thread(
            lambda: client.rpc("get_permanent_memories", {"_user_id": user_id}).execute()
        )
        return [r["content"] for r in (res.data or []) if r.get("content")]
    except Exception:
        logger.exception("permanent_memories RPC failed")
        return []


async def recent_messages(user_id: str, k: int = 6) -> list[tuple[str, str]]:
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT role,content FROM messages WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
            (user_id, k),
        )
        rows = await cur.fetchall()
    return [(r[0], r[1]) for r in reversed(rows)]


async def today_screen_summary() -> dict[str, int]:
    """Minutes per category over the last 24 h.

    Aggregates APP_SWITCH events (one per app-exit, carrying the duration spent
    in the previous app + that app's category). APP_DURATION events are
    deliberately skipped: they fire only on the 45-min nudge threshold and are
    a strict subset of APP_SWITCH durations, so including them would double-count.
    """
    import json as _json
    out: dict[str, int] = {}
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT payload_json FROM events WHERE kind='app_switch' "
            "AND at >= datetime('now','-1 day')"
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


async def recent_meals(user_id: str, hours: int = 6, k: int = 5) -> list[dict]:
    """Meals logged in the last `hours` — lets the LLM answer
    'what did I just have' without relying on semantic memory alone."""
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT logged_at, items_json, calories, sugar_g "
            "FROM meals WHERE user_id=? "
            "AND logged_at >= datetime('now', ?) "
            "ORDER BY logged_at DESC LIMIT ?",
            (user_id, f"-{hours} hours", k),
        )
        rows = await cur.fetchall()
    import json as _json
    return [
        {
            "logged_at": r[0],
            "items": _json.loads(r[1] or "[]"),
            "calories": r[2],
            "sugar_g": r[3],
        }
        for r in rows
    ]


# Meal-slot windows in local clock hours. A meal is assigned to whichever slot
# its hour falls into; if nothing is logged in a slot by the end of its window
# (and the window has passed), the slot is flagged as "missed".
_MEAL_SLOTS: tuple[tuple[str, int, int], ...] = (
    ("breakfast", 6, 11),
    ("lunch",     11, 15),
    ("snack",     15, 18),
    ("dinner",    18, 22),
)


async def today_meal_slots(user_id: str, now_hour: int) -> dict:
    """Group today's meals into breakfast/lunch/snack/dinner slots.
    `now_hour` is the current local hour (0-23) used to decide which slots
    have passed without anything logged."""
    import json as _json
    async with aiosqlite.connect(settings.db_path) as db:
        # SQLite "date('now', 'localtime')" — today in local TZ
        cur = await db.execute(
            "SELECT logged_at, items_json, calories, sugar_g FROM meals "
            "WHERE user_id=? AND date(logged_at, 'localtime') = date('now', 'localtime') "
            "ORDER BY logged_at ASC",
            (user_id,),
        )
        rows = await cur.fetchall()

    def _hour_of(ts: str) -> int:
        # logged_at is UTC ISO; for slotting we want local hour. Simplest:
        # use SQLite-derived datetime, re-parse, shift to local.
        from datetime import datetime, timezone
        try:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone().hour
        except Exception:
            return 12

    slots: dict[str, dict] = {
        name: {"name": name, "start": s, "end": e, "logged": False,
               "items": [], "calories": 0, "sugar_g": 0.0, "times": []}
        for name, s, e in _MEAL_SLOTS
    }
    for ts, items_json, cal, sug in rows:
        h = _hour_of(ts)
        for name, s, e in _MEAL_SLOTS:
            if s <= h < e:
                slot = slots[name]
                slot["logged"] = True
                slot["items"].extend(_json.loads(items_json or "[]"))
                slot["calories"] += int(cal or 0)
                slot["sugar_g"] += float(sug or 0)
                slot["times"].append(ts)
                break

    for name, s, e in _MEAL_SLOTS:
        slots[name]["missed"] = (not slots[name]["logged"]) and (now_hour >= e)
        slots[name]["overdue_soon"] = (
            not slots[name]["logged"]
            and s <= now_hour < e
            and now_hour >= s + (e - s) // 2   # past the midpoint of the window
        )
    return slots


async def today_nutrition_totals(user_id: str) -> dict:
    """Sum today's meals. Returns calories, sugar_g, and item list."""
    import json as _json
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT items_json, calories, sugar_g FROM meals "
            "WHERE user_id=? AND date(logged_at, 'localtime') = date('now', 'localtime')",
            (user_id,),
        )
        rows = await cur.fetchall()
    items: list[str] = []
    cal = 0
    sug = 0.0
    for items_json, c, s in rows:
        items.extend(_json.loads(items_json or "[]"))
        cal += int(c or 0)
        sug += float(s or 0)
    return {"calories": cal, "sugar_g": round(sug, 1), "items": items, "meal_count": len(rows)}


# --- Structured pulls for the doctor summary --------------------------------

async def observations_since(user_id: str, days: int = 14) -> list[dict]:
    """Returns rich dicts (for JSON serialisation into an LLM prompt)."""
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT kind,title,content,severity,metadata_json,captured_at "
            "FROM observations WHERE user_id=? "
            "AND captured_at >= datetime('now', ?) "
            "ORDER BY captured_at DESC",
            (user_id, f"-{days} days"),
        )
        rows = await cur.fetchall()
    return [
        {
            "kind": r[0], "title": r[1], "content": r[2],
            "severity": r[3],
            "metadata": json.loads(r[4] or "{}"),
            "captured_at": r[5],
        }
        for r in rows
    ]


async def meals_since(user_id: str, days: int = 7) -> list[dict]:
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT photo_path,calories,sugar_g,items_json,logged_at "
            "FROM meals WHERE user_id=? "
            "AND logged_at >= datetime('now', ?) "
            "ORDER BY logged_at DESC",
            (user_id, f"-{days} days"),
        )
        rows = await cur.fetchall()
    return [
        {
            "items": json.loads(r[3] or "[]"),
            "calories": r[1], "sugar_g": r[2],
            "photo_path": r[0],
            "logged_at": r[4],
        }
        for r in rows
    ]


async def checkins_since(user_id: str, days: int = 7) -> list[dict]:
    """Returns assistant messages logged within the window as lightweight
    pseudo-check-ins (we don't have a separate check_ins table wired to
    local SQLite yet; assistant messages are the best proxy)."""
    async with aiosqlite.connect(settings.db_path) as db:
        cur = await db.execute(
            "SELECT role,content,created_at FROM messages "
            "WHERE user_id=? AND created_at >= datetime('now', ?) "
            "ORDER BY created_at DESC LIMIT 30",
            (user_id, f"-{days} days"),
        )
        rows = await cur.fetchall()
    return [{"role": r[0], "content": r[1], "created_at": r[2]} for r in rows]
