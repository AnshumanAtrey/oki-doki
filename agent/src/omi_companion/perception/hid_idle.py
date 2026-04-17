"""HID idle detection.

Polls seconds-since-last-HID-event from CGEventSource. Emits IDLE when the user
has been idle for >5 min, and ACTIVE when they return.
"""
import asyncio

from loguru import logger

from ..events import EventKind, emit

POLL_INTERVAL_S = 30
IDLE_THRESHOLD_S = 5 * 60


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


async def hid_loop() -> None:
    last_state: str | None = None
    while True:
        try:
            await asyncio.sleep(POLL_INTERVAL_S)
            s = await asyncio.to_thread(_idle_seconds)
            if s < 0:
                continue
            state = "idle" if s >= IDLE_THRESHOLD_S else "active"
            if state != last_state:
                last_state = state
                if state == "idle":
                    await emit(EventKind.IDLE, seconds=int(s))
                else:
                    await emit(EventKind.ACTIVE)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("hid_loop error")
