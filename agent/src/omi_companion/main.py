import asyncio
import signal
import sys
from pathlib import Path

from loguru import logger

from . import observability
from .config import settings
from .brain.conversation import conversation_loop
from .brain.cron import cron_loop
from .brain.scheduler import scheduler_loop
from .hardware.serial_link import get_hardware
from .perception.hid_idle import hid_loop
from .perception.hotkey import hotkey_loop
from .perception.mic import mic_loop
from .perception.screen import screen_loop
from .speech.tts import get_tts
from .storage.sqlite import init_db
from .storage.supabase_sync import sync_loop

LOG_FILE = Path.home() / "Library" / "Logs" / "OkiDoki.log"


def _configure_logging() -> None:
    logger.remove()
    logger.add(sys.stderr, level=settings.log_level)
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        logger.add(LOG_FILE, level="DEBUG", rotation="10 MB", retention="7 days",
                   enqueue=True, backtrace=False, diagnose=False)
        logger.info("log file · {}", LOG_FILE)
    except Exception:
        logger.exception("could not attach file log")


async def _prewarm() -> None:
    """One throwaway Gemini ping so the first user trigger doesn't eat 3-4s of
    TLS + cold-pool latency. Errors here are non-fatal."""
    if not settings.google_api_key:
        logger.info("prewarm · no GOOGLE_API_KEY, skipping")
        return
    try:
        from .brain.context import build_context
        from .brain.gemini import generate_response
        from .events import Event, EventKind
        ev = Event(kind=EventKind.TICK_15M, payload={"prewarm": True})
        ctx = await build_context(ev)
        resp = await generate_response(ctx, cheap=True)
        logger.info("prewarm · gemini OK · sample mood={}", resp.mood)
    except Exception:
        logger.exception("prewarm · gemini failed (non-fatal)")


async def _run() -> None:
    _configure_logging()
    observability.mark_started()
    logger.info("oki-doki agent starting · user={} · animal={}", settings.user_id, settings.animal)

    await init_db()
    hw = await get_hardware()
    tts = get_tts()

    # Fire pre-warm in the background — don't block startup on it
    asyncio.create_task(_prewarm(), name="prewarm")

    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    for s in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(s, stop.set)

    tasks = [
        # passive camera_loop deliberately not spawned — it conflicted with
        # grab_frame_now (two VideoCapture(0) at once on macOS). HOTKEY and
        # MEAL_LOG trigger on-demand grabs via grab_frame_now, which now
        # fully owns the camera.
        asyncio.create_task(mic_loop(), name="mic"),
        asyncio.create_task(screen_loop(), name="screen"),
        asyncio.create_task(hid_loop(), name="hid"),
        asyncio.create_task(hotkey_loop(), name="hotkey"),
        asyncio.create_task(cron_loop(), name="cron"),
        asyncio.create_task(conversation_loop(), name="passive-capture"),
        asyncio.create_task(scheduler_loop(hw, tts), name="scheduler"),
        asyncio.create_task(sync_loop(), name="supabase-sync"),
        asyncio.create_task(observability.snapshot_loop(), name="snapshot"),
    ]

    await stop.wait()
    logger.info("shutdown requested")
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await hw.close()
    logger.info("bye")


def run() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    run()
