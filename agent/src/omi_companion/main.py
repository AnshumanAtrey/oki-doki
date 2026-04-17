import asyncio
import signal
import sys

from loguru import logger

from .config import settings
from .brain.cron import cron_loop
from .brain.scheduler import scheduler_loop
from .hardware.serial_link import get_hardware
from .perception.camera import camera_loop
from .perception.hid_idle import hid_loop
from .perception.mic import mic_loop
from .perception.screen import screen_loop
from .speech.tts import get_tts
from .storage.sqlite import init_db
from .storage.supabase_sync import sync_loop


async def _run() -> None:
    logger.remove()
    logger.add(sys.stderr, level=settings.log_level)
    logger.info("omi-companion starting · user={} · animal={}", settings.user_id, settings.animal)

    await init_db()
    hw = await get_hardware()
    tts = get_tts()

    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    for s in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(s, stop.set)

    tasks = [
        asyncio.create_task(camera_loop(), name="camera"),
        asyncio.create_task(mic_loop(), name="mic"),
        asyncio.create_task(screen_loop(), name="screen"),
        asyncio.create_task(hid_loop(), name="hid"),
        asyncio.create_task(cron_loop(), name="cron"),
        asyncio.create_task(scheduler_loop(hw, tts), name="scheduler"),
        asyncio.create_task(sync_loop(), name="supabase-sync"),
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
