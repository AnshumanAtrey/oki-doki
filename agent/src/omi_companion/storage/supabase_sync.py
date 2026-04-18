"""Background pusher — syncs local rows (synced=0) to Supabase and marks them synced=1.

Every tick:
  • Fetch up to N unsynced rows from each table
  • Batch upsert to Supabase
  • Mark rows as synced locally
Fail-open: if Supabase is unreachable, we keep trying. Nothing is lost.
"""
import asyncio
import json

import aiosqlite
from loguru import logger

from ..config import settings

SYNC_INTERVAL_S = 20
BATCH = 50


def _client():
    if not (settings.supabase_url and settings.supabase_service_role_key):
        return None
    try:
        from supabase import create_client  # type: ignore
        return create_client(settings.supabase_url, settings.supabase_service_role_key)
    except Exception:
        logger.exception("supabase client init failed")
        return None


async def _push_table(db: aiosqlite.Connection, client, table: str, select: str, mapper) -> int:
    cur = await db.execute(f"SELECT {select} FROM {table} WHERE synced=0 LIMIT ?", (BATCH,))
    rows = await cur.fetchall()
    if not rows:
        return 0
    payload = [mapper(r) for r in rows]
    try:
        await asyncio.to_thread(lambda: client.table(table).upsert(payload).execute())
    except Exception:
        logger.exception("supabase upsert to {} failed", table)
        return 0
    ids = tuple(r[0] for r in rows)
    placeholders = ",".join("?" * len(ids))
    await db.execute(f"UPDATE {table} SET synced=1 WHERE id IN ({placeholders})", ids)
    await db.commit()
    return len(rows)


async def sync_loop() -> None:
    client = _client()
    if client is None:
        logger.warning("supabase not configured — sync_loop idle")
        while True:
            await asyncio.sleep(3600)

    while True:
        try:
            await asyncio.sleep(SYNC_INTERVAL_S)
            async with aiosqlite.connect(settings.db_path) as db:
                n = 0
                n += await _push_table(
                    db, client, "messages", "id,user_id,role,content,modality,created_at",
                    lambda r: dict(id=r[0], user_id=r[1], role=r[2], content=r[3], modality=r[4], created_at=r[5]),
                )
                n += await _push_table(
                    db, client, "memories",
                    "id,user_id,content,tags_json,memory_type,importance,"
                    "valid_from,valid_until,embedding_json,created_at",
                    lambda r: dict(
                        id=r[0], user_id=r[1], content=r[2],
                        tags=json.loads(r[3] or "[]"),
                        memory_type=r[4], importance=r[5],
                        valid_from=r[6], valid_until=r[7],
                        embedding=(json.loads(r[8]) if r[8] else None),
                        created_at=r[9],
                    ),
                )
                n += await _push_table(
                    db, client, "meals", "id,user_id,photo_path,calories,sugar_g,items_json,logged_at",
                    lambda r: dict(id=r[0], user_id=r[1], photo_path=r[2], calories=r[3], sugar_g=r[4],
                                   items=json.loads(r[5] or "[]"), logged_at=r[6]),
                )
                n += await _push_table(
                    db, client, "observations",
                    "id,user_id,kind,title,content,severity,metadata_json,"
                    "metadata_photo_path,captured_at",
                    lambda r: dict(
                        id=r[0], user_id=r[1], kind=r[2],
                        title=r[3], content=r[4], severity=r[5],
                        metadata=json.loads(r[6] or "{}"),
                        metadata_photo_path=r[7],
                        captured_at=r[8],
                    ),
                )
                if n:
                    logger.info("☁  synced {} row(s) to Supabase", n)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("sync_loop error")
