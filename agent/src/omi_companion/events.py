import asyncio
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EventKind(str, Enum):
    # user-initiated
    HOTKEY = "hotkey"
    MEAL_LOG = "meal_log"
    MEDICAL_REPORT_LOG = "medical_report_log"
    WAKE_PHRASE = "wake_phrase"
    EMERGENCY = "emergency"
    MED_REMINDER = "med_reminder"
    DOCTOR_SUMMARY = "doctor_summary"
    # perception state
    SPEECH = "speech"
    FRAME = "frame"
    FACE_APPEAR = "face_appear"
    FACE_GONE = "face_gone"
    IDLE = "idle"
    ACTIVE = "active"
    APP_SWITCH = "app_switch"
    APP_DURATION = "app_duration"
    # scheduled
    TICK_15M = "tick_15m"
    MORNING = "morning"
    DAILY_SUMMARY = "daily_summary"
    CHECK_IN = "check_in"                   # random proactive nudge while active
    CONVERSATION_ENDED = "conversation_ended"  # passive capture summary trigger
    # derived / rule-driven
    MEAL_MAYBE = "meal_maybe"
    DOOMSCROLL = "doomscroll"
    POSTURE_SLUMP = "posture_slump"


class Event(BaseModel):
    kind: EventKind
    at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    payload: dict[str, Any] = Field(default_factory=dict)


_bus: asyncio.Queue[Event] | None = None


def get_bus() -> asyncio.Queue[Event]:
    global _bus
    if _bus is None:
        _bus = asyncio.Queue(maxsize=1000)
    return _bus


async def emit(kind: EventKind, **payload: Any) -> None:
    await get_bus().put(Event(kind=kind, payload=payload))
