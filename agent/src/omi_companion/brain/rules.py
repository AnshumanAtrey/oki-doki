"""The routing table.

Most events do NOT go to the LLM. That's what makes "always-on AI" economically
possible. Tune these thresholds; this is where the creature's personality lives.
"""
from enum import Enum

from ..events import Event, EventKind


class Route(str, Enum):
    SKIP = "skip"          # no-op
    LOG = "log"            # write to SQLite only
    CHEAP_LLM = "cheap"    # Gemini Flash, short response
    BIG_LLM = "big"        # Gemini 3.1 Pro, multimodal context


def decide(ev: Event) -> Route:
    k = ev.kind
    p = ev.payload

    # --- Safety — emergencies always take priority and always respond ---
    if k == EventKind.EMERGENCY:
        return Route.BIG_LLM

    # --- User-initiated: always respond ---
    if k in (EventKind.HOTKEY, EventKind.WAKE_PHRASE,
             EventKind.MEAL_LOG, EventKind.MEDICAL_REPORT_LOG,
             EventKind.DOCTOR_SUMMARY):
        return Route.BIG_LLM

    # --- Scheduled medication reminder ---
    if k == EventKind.MED_REMINDER:
        return Route.CHEAP_LLM

    # --- Scheduled ---
    if k == EventKind.DAILY_SUMMARY:
        return Route.BIG_LLM
    if k == EventKind.MORNING:
        return Route.CHEAP_LLM
    if k == EventKind.TICK_15M:
        # background; do not speak on its own. It exists so the scheduler can
        # check for derived conditions (posture timeout, missed meal, etc.)
        return Route.SKIP

    # --- App usage nudges ---
    if k == EventKind.APP_DURATION:
        dur = p.get("duration_s", 0)
        hour = p.get("at_hour", 12)
        cat = p.get("category", "other")
        # late-night doomscroll gets louder
        if cat == "social_media" and (hour >= 22 or hour <= 2) and dur >= 30 * 60:
            return Route.CHEAP_LLM
        if cat in ("social_media", "entertainment") and dur >= 60 * 60:
            return Route.CHEAP_LLM
        return Route.LOG

    # --- Speech ---
    if k == EventKind.SPEECH:
        # If STT result was labelled as addressed-to-creature, route big
        if p.get("wake_matched"):
            return Route.BIG_LLM
        # Otherwise just log the transcript
        return Route.LOG

    # --- Camera ---
    if k == EventKind.FRAME:
        # default: log only. Vision-LLM only fires via HOTKEY or MEAL_MAYBE.
        return Route.LOG
    if k == EventKind.MEAL_MAYBE:
        return Route.BIG_LLM
    if k == EventKind.POSTURE_SLUMP:
        return Route.CHEAP_LLM

    # --- Welcome-back after long absence ---
    if k == EventKind.ACTIVE:
        was_idle = p.get("was_idle_seconds", 0)
        if was_idle >= 600:          # 10+ min away = worth greeting
            return Route.CHEAP_LLM
        return Route.LOG

    # --- Presence ---
    if k in (EventKind.FACE_APPEAR, EventKind.FACE_GONE,
             EventKind.IDLE, EventKind.APP_SWITCH):
        return Route.LOG

    # --- Proactive check-ins (only fired by cron when user is active) ---
    if k == EventKind.CHECK_IN:
        return Route.CHEAP_LLM

    # --- Passive conversation summary (ambient capture) ---
    if k == EventKind.CONVERSATION_ENDED:
        return Route.BIG_LLM

    return Route.SKIP
