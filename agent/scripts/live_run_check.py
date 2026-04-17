"""Full daemon live-run check — validates the scheduler pipeline end-to-end
with the real bus, real scheduler, real Gemini, real Supabase — but skipping
the real mic/screen/camera so we get a deterministic result instead of
competing with whatever the room happens to be doing.

The mic + camera paths are smoke-tested separately (`demo_setup.sh` verifies
they import and start cleanly, and the boot smoke in our earlier tests shows
all workers come up without error).

Run from agent/:
    uv run python scripts/live_run_check.py
"""
import asyncio
import contextlib
import json
import sys
import time
from pathlib import Path

AGENT_SRC = Path(__file__).resolve().parents[1] / "src"
if AGENT_SRC.exists() and str(AGENT_SRC) not in sys.path:
    sys.path.insert(0, str(AGENT_SRC))

from loguru import logger  # noqa: E402

from omi_companion import observability as obs_mod  # noqa: E402
from omi_companion.config import settings  # noqa: E402
from omi_companion.events import Event, EventKind, get_bus  # noqa: E402


def _snap() -> dict:
    with obs_mod._lock:
        return dict(obs_mod._state)


async def _inject_events() -> None:
    bus = get_bus()

    await bus.put(Event(kind=EventKind.HOTKEY, payload={}))
    print("  → injected HOTKEY")
    await asyncio.sleep(16)

    await bus.put(Event(kind=EventKind.MEAL_LOG, payload={}))
    print("  → injected MEAL_LOG")
    await asyncio.sleep(20)

    # SPEECH with pre-set `text` → _preprocess's text-enrichment block will
    # detect the emergency phrase and mutate kind to EMERGENCY.
    await bus.put(Event(kind=EventKind.SPEECH, payload={
        "text": "ow, I fell down the stairs",
        "duration_s": 2.5,
        "wake_matched": False,
    }))
    print("  → injected SPEECH (emergency-flavoured)")
    await asyncio.sleep(25)

    await bus.put(Event(kind=EventKind.CONVERSATION_ENDED, payload={
        "transcript": (
            "I was thinking I'd start walking after dinner again. Just around "
            "the block. Maybe 20 minutes. I'll try from tomorrow."
        ),
        "utterance_count": 3,
        "total_speech_s": 70.0,
    }))
    print("  → injected CONVERSATION_ENDED")
    await asyncio.sleep(25)


async def _force_sync() -> int:
    import aiosqlite
    from supabase import create_client

    c = create_client(settings.supabase_url, settings.supabase_service_role_key)
    uid = settings.user_id

    async def push(table: str, select: str, mapper) -> int:
        async with aiosqlite.connect(settings.db_path) as db:
            cur = await db.execute(
                f"SELECT {select} FROM {table} WHERE synced=0 AND user_id=?", (uid,),
            )
            rows = await cur.fetchall()
            if not rows:
                return 0
            payload = [mapper(r) for r in rows]
            try:
                c.table(table).upsert(payload).execute()
            except Exception as e:
                print(f"    (sync {table} failed: {str(e)[:120]})")
                return 0
            ids = tuple(r[0] for r in rows)
            ph = ",".join("?" * len(ids))
            await db.execute(f"UPDATE {table} SET synced=1 WHERE id IN ({ph})", ids)
            await db.commit()
            return len(rows)

    n = 0
    n += await push(
        "messages", "id,user_id,role,content,modality,created_at",
        lambda r: dict(id=r[0], user_id=r[1], role=r[2], content=r[3],
                       modality=r[4], created_at=r[5]),
    )
    n += await push(
        "memories",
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
    n += await push(
        "meals", "id,user_id,photo_path,calories,sugar_g,items_json,logged_at",
        lambda r: dict(id=r[0], user_id=r[1], photo_path=r[2],
                       calories=r[3], sugar_g=r[4],
                       items=json.loads(r[5] or "[]"), logged_at=r[6]),
    )
    n += await push(
        "observations",
        "id,user_id,kind,title,content,severity,metadata_json,"
        "metadata_photo_path,captured_at",
        lambda r: dict(id=r[0], user_id=r[1], kind=r[2], title=r[3],
                       content=r[4], severity=r[5],
                       metadata=json.loads(r[6] or "{}"),
                       metadata_photo_path=r[7], captured_at=r[8]),
    )
    return n


async def _supabase_deltas(started_at: float) -> dict:
    from datetime import datetime, timezone
    from supabase import create_client

    c = create_client(settings.supabase_url, settings.supabase_service_role_key)
    uid = settings.user_id
    since = datetime.fromtimestamp(started_at, tz=timezone.utc).isoformat()

    def cnt(table: str, time_col: str) -> int:
        res = (c.table(table).select("id", count="exact")
               .eq("user_id", uid).gte(time_col, since).execute())
        return res.count or 0

    return {
        "messages":     cnt("messages",     "created_at"),
        "memories":     cnt("memories",     "created_at"),
        "observations": cnt("observations", "captured_at"),
        "meals":        cnt("meals",        "logged_at"),
    }


async def main() -> int:
    # Synthetic meal image for MEAL_LOG; we monkey-patch grab_frame_now
    # so no real camera permission is needed.
    import cv2
    import numpy as np
    img = np.full((240, 360, 3), (240, 235, 225), dtype=np.uint8)
    cv2.circle(img, (180, 120), 90, (250, 250, 250), -1)
    cv2.ellipse(img, (170, 110), (40, 28), 0, 0, 360, (40, 180, 40), -1)
    cv2.circle(img, (210, 135), 20, (200, 60, 60), -1)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 82])
    synthetic_jpeg = buf.tobytes()
    print(f"prepared synthetic meal jpeg: {len(synthetic_jpeg)} bytes")

    from omi_companion.perception import camera as cam_mod
    from omi_companion.brain import scheduler as sch

    async def _fake_grab():
        return synthetic_jpeg

    cam_mod.grab_frame_now = _fake_grab   # type: ignore
    sch.grab_frame_now = _fake_grab       # type: ignore

    # Manually bring up the subset of workers we want to exercise. Skip
    # mic_loop / screen_loop / hotkey_loop / camera_loop / hid_loop so they
    # don't push real-world events onto the bus in parallel with our test.
    started_at = time.time()
    print(f"\n=== spawning scheduler + support workers at {started_at:.0f} ===\n")

    from omi_companion.brain.conversation import conversation_loop
    from omi_companion.brain.scheduler import scheduler_loop
    from omi_companion.hardware.serial_link import get_hardware
    from omi_companion.speech.tts import get_tts
    from omi_companion.storage.sqlite import init_db
    from omi_companion.main import _configure_logging

    _configure_logging()
    obs_mod.mark_started()
    await init_db()
    hw = await get_hardware()
    tts = get_tts()

    tasks = [
        asyncio.create_task(scheduler_loop(hw, tts), name="scheduler"),
        asyncio.create_task(conversation_loop(),     name="passive"),
        asyncio.create_task(obs_mod.snapshot_loop(), name="snapshot"),
    ]

    # Let the scheduler start its bus.get() (first-iteration cost is tiny).
    await asyncio.sleep(2)

    snap0 = _snap()
    print("✓ workers running")
    print(f"  started_at={snap0.get('started_at'):.0f}  "
          f"events_total={snap0.get('events_total')}  "
          f"llm_calls={snap0.get('llm_calls')}")

    print("\n=== injecting events through the real event bus ===\n")
    await _inject_events()

    snap1 = _snap()
    print("\n=== observability state after burst ===")
    for k, v in snap1.items():
        if k in ("started_at", "last_event_at"):
            continue
        sv = v
        if isinstance(sv, str) and len(sv) > 160:
            sv = sv[:157] + "..."
        print(f"  {k}: {sv}")

    print("\n=== force-syncing to Supabase ===")
    synced = await _force_sync()
    print(f"  synced {synced} row(s)")

    deltas = await _supabase_deltas(started_at)
    print("\n=== Supabase rows created during this run ===")
    for t, n in deltas.items():
        print(f"  {t}: +{n}")

    print("\n=== shutting down workers ===")
    for t in tasks:
        t.cancel()
    with contextlib.suppress(Exception):
        await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), timeout=5)
    await hw.close()
    print("✓ clean shutdown")

    errors = snap1.get("errors", 0)
    events_total = snap1.get("events_total", 0)
    llm_calls = snap1.get("llm_calls", 0)
    total_rows = sum(deltas.values())
    emergency_hit = deltas.get("observations", 0) >= 1  # emergency writes an urgent observation

    print("\n=== verdict ===")
    print(f"  events_total           = {events_total} (expected ≥ 4)")
    print(f"  llm_calls              = {llm_calls} (expected ≥ 4)")
    print(f"  errors                 = {errors} (expected 0)")
    print(f"  new Supabase rows      = {total_rows} (expected ≥ 6)")
    print(f"  emergency observation  = {'yes' if emergency_hit else 'no'} (expected yes)")

    ok = (events_total >= 4 and llm_calls >= 4 and errors == 0
          and total_rows >= 6 and emergency_hit)
    print("\n" + ("🎯 all green — daemon pipeline runs end-to-end"
                  if ok else "❌ something's off — see above"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
