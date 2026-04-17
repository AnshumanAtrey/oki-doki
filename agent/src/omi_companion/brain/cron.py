"""Scheduled emitters: 15-min tick, morning greeting, end-of-day summary,
randomized proactive check-ins, and medication reminders driven by
profile.medications."""
import asyncio
import random
import time
from datetime import datetime

from loguru import logger

from ..config import settings
from ..events import EventKind, emit
from ..perception.hid_idle import is_user_active
from . import medication
from . import profile as profile_mod

TICK_INTERVAL_S = 15 * 60            # coarse outer tick

# Proactive check-ins — random cadence so the user doesn't learn a rhythm
CHECK_IN_MIN_S = 30 * 60             # 30 min
CHECK_IN_MAX_S = 90 * 60             # 90 min
CHECK_IN_DAILY_CAP = 5
CHECK_IN_HOURS = range(9, 22)        # 09:00 – 21:59 local


def _next_check_in_delay() -> float:
    return random.uniform(CHECK_IN_MIN_S, CHECK_IN_MAX_S)


async def cron_loop() -> None:
    last_morning_date: str | None = None
    last_summary_date: str | None = None
    check_in_counts: dict[str, int] = {}
    next_check_in_at = time.monotonic() + _next_check_in_delay()

    # Idempotency set for medication reminders — keys like "YYYY-MM-DD:metformin:09"
    med_fired: set[str] = set()
    last_med_date: str | None = None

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

            # Medication reminders — profile-driven, once per slot per day.
            # Reset idempotency set at date rollover.
            if last_med_date != date_key:
                med_fired.clear()
                last_med_date = date_key
            try:
                profile = await profile_mod.load_profile(settings.user_id)
                due = medication.reminders_for(profile, now, med_fired, hour_window=0)
                for rem in due:
                    await emit(
                        EventKind.MED_REMINDER,
                        name=rem.name, dose=rem.dose, hour=rem.hour,
                    )
                    med_fired.add(rem.key)
                    logger.info("💊 med reminder · {} {} (h={:02d})",
                                rem.name, rem.dose, rem.hour)
            except Exception:
                logger.exception("med reminder check failed")

            # Randomised proactive check-in
            if time.monotonic() >= next_check_in_at:
                in_hours = now.hour in CHECK_IN_HOURS
                under_cap = check_in_counts.get(date_key, 0) < CHECK_IN_DAILY_CAP
                active = is_user_active(within_s=120)
                if in_hours and under_cap and active:
                    check_in_counts[date_key] = check_in_counts.get(date_key, 0) + 1
                    await emit(EventKind.CHECK_IN, hour=now.hour,
                               idx=check_in_counts[date_key])
                    logger.info("check-in fired · {}/{}", check_in_counts[date_key], CHECK_IN_DAILY_CAP)
                next_check_in_at = time.monotonic() + _next_check_in_delay()

        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("cron_loop error")
