"""Scheduled emitters: 15-min tick, morning greeting, end-of-day summary."""
import asyncio
from datetime import datetime

from loguru import logger

from ..events import EventKind, emit

TICK_INTERVAL_S = 15 * 60


async def cron_loop() -> None:
    last_morning_date: str | None = None
    last_summary_date: str | None = None
    while True:
        try:
            await asyncio.sleep(TICK_INTERVAL_S)
            now = datetime.now()
            date_key = now.strftime("%Y-%m-%d")

            await emit(EventKind.TICK_15M, at=now.isoformat())

            if last_morning_date != date_key and 6 <= now.hour <= 10:
                last_morning_date = date_key
                await emit(EventKind.MORNING, hour=now.hour)

            if last_summary_date != date_key and now.hour >= 21:
                last_summary_date = date_key
                await emit(EventKind.DAILY_SUMMARY, date=date_key)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("cron_loop error")
