"""HID idle detection.

Polls seconds-since-last-HID-event from CGEventSource every 30 s. Emits IDLE
when the user has been idle for >5 min and ACTIVE when they return — the
ACTIVE payload includes `was_idle_seconds` so rules.py can trigger a
welcome-back reaction only after meaningful absences.

Also does a simple sleep heuristic: if an idle spans ≥4 h and either started
in the evening (>=21) or ended in the morning (<=10), we log a sleep
observation to Supabase. It's not polysomnography but it's the right signal
for Healthtech ("how sleep quality connects to...").
"""
import asyncio
import time
from datetime import datetime, timezone

from loguru import logger

from ..config import settings
from ..events import EventKind, emit

POLL_INTERVAL_S = 30
IDLE_THRESHOLD_S = 5 * 60
SLEEP_MIN_DURATION_S = 4 * 3600
SLEEP_EVENING_HOUR = 21      # idle starting at/after 21:00 local
SLEEP_MORNING_HOUR = 10      # idle ending at/before 10:00 local


def _idle_seconds() -> float:
    try:
        from Quartz import (  # type: ignore
            CGEventSourceSecondsSinceLastEventType,
            kCGAnyInputEventType,
            kCGEventSourceStateCombinedSessionState,
        )
    except Exception:
        return -1.0
    return float(CGEventSourceSecondsSinceLastEventType(
        kCGEventSourceStateCombinedSessionState, kCGAnyInputEventType
    ))


# Exposed for other modules (cron check-ins) — returns True if user has
# interacted with the keyboard/mouse within the last ~2 minutes.
def is_user_active(within_s: float = 120.0) -> bool:
    s = _idle_seconds()
    return 0 <= s <= within_s


async def _maybe_log_sleep(idle_started_wall: datetime, duration_s: int) -> None:
    """If this idle window looks like sleep, write an observation."""
    if duration_s < SLEEP_MIN_DURATION_S:
        return
    end_wall = datetime.now().astimezone()
    start_hour = idle_started_wall.hour
    end_hour = end_wall.hour
    looks_like_sleep = (
        start_hour >= SLEEP_EVENING_HOUR
        or end_hour <= SLEEP_MORNING_HOUR
    )
    if not looks_like_sleep:
        return
    try:
        from ..storage.sqlite import save_observation
        hrs = duration_s / 3600
        await save_observation(
            settings.user_id,
            kind="other",
            title=f"Slept ~{hrs:.1f}h",
            content=(f"Idle from {idle_started_wall.strftime('%H:%M')} "
                     f"to {end_wall.strftime('%H:%M')} — inferred sleep."),
            severity="info",
            metadata={
                "inferred": True,
                "duration_s": duration_s,
                "started_at": idle_started_wall.isoformat(),
                "ended_at": end_wall.isoformat(),
            },
        )
        logger.info("😴 sleep observation · {:.1f}h (inferred)", hrs)
    except Exception:
        logger.exception("sleep observation write failed")


async def hid_loop() -> None:
    last_state: str | None = None
    idle_since_mono: float | None = None
    idle_since_wall: datetime | None = None
    while True:
        try:
            await asyncio.sleep(POLL_INTERVAL_S)
            s = await asyncio.to_thread(_idle_seconds)
            if s < 0:
                continue
            state = "idle" if s >= IDLE_THRESHOLD_S else "active"
            if state != last_state:
                if state == "idle":
                    idle_since_mono = time.monotonic()
                    idle_since_wall = datetime.now().astimezone()
                    await emit(EventKind.IDLE, seconds=int(s))
                else:
                    was_idle = 0
                    if idle_since_mono is not None:
                        was_idle = int(time.monotonic() - idle_since_mono)
                    if idle_since_wall is not None and was_idle > 0:
                        await _maybe_log_sleep(idle_since_wall, was_idle)
                    idle_since_mono = None
                    idle_since_wall = None
                    await emit(EventKind.ACTIVE, was_idle_seconds=was_idle)
                last_state = state
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("hid_loop error")
