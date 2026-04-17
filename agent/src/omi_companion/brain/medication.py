"""Medication schedule parsing + reminder fan-out.

User medications live in `profile.medications`:
    [{"name": "metformin", "dose": "500mg", "schedule": "twice a day"}, ...]

`schedule` is free-form text that Gemini extracts from the user's own words or
from OCR'd medical reports. This module converts those strings to explicit
hours-of-day slots and — combined with cron_loop — emits MED_REMINDER events
at each slot, once per day, per medication.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class MedReminder:
    name: str
    dose: str
    hour: int
    key: str                  # idempotency key — 'YYYY-MM-DD:name:hour'


# --- Schedule string parsing ---------------------------------------------

_FREQUENCY_MAP = [
    # (trigger_substrings, slot_hours)
    (("qid", "four times", "four times a day"),              (9, 13, 17, 21)),
    (("tid", "three times", "thrice daily", "every 8 hours"),(9, 15, 21)),
    (("bid", "twice a day", "twice daily", "two times"),     (9, 21)),
    (("qd", "once daily", "od", "once a day", "daily",
      "everyday", "every day", "each day"),                  (9,)),
]

_TIME_OF_DAY_HOURS = {
    "morning":   9,
    "breakfast": 9,
    "noon":      13,
    "lunch":     13,
    "afternoon": 15,
    "evening":   20,
    "dinner":    20,
    "night":     21,
    "bedtime":   21,
    "before bed": 21,
    "at bed":    21,
}


def _explicit_hours(text: str) -> list[int]:
    """Pick out 'at 8am', '9pm', '21:00' style mentions."""
    out: list[int] = []
    # e.g. "at 8am", "9 pm", "10:30 am"
    for m in re.finditer(r"(?:at\s+)?(\d{1,2})(?::\d{2})?\s*(am|pm)\b", text):
        h = int(m.group(1))
        sfx = m.group(2)
        if sfx == "pm" and h < 12:
            h += 12
        if sfx == "am" and h == 12:
            h = 0
        if 0 <= h <= 23:
            out.append(h)
    # e.g. "21:00" or "9:00" in 24h
    for m in re.finditer(r"\b(\d{1,2}):(\d{2})\b", text):
        h = int(m.group(1))
        if 0 <= h <= 23:
            out.append(h)
    return out


def parse_schedule(text: str | None) -> list[int]:
    """Return a sorted, deduped list of hours-of-day (0-23) when this med
    should be taken. Empty list = unparseable. Caller may default to [9]."""
    if not text:
        return []
    t = text.lower()

    # Standard frequency codes win first
    for triggers, slots in _FREQUENCY_MAP:
        if any(tr in t for tr in triggers):
            return list(slots)

    # Otherwise union time-of-day + explicit hour mentions
    hours: set[int] = set()
    for phrase, h in _TIME_OF_DAY_HOURS.items():
        if phrase in t:
            hours.add(h)
    for h in _explicit_hours(t):
        hours.add(h)

    return sorted(hours)


# --- Reminder fan-out ----------------------------------------------------

def reminders_for(
    profile: dict,
    now: datetime,
    fired_today: set[str],
    hour_window: int = 0,
) -> list[MedReminder]:
    """Return the list of MedReminder entries that SHOULD fire right now.

    `fired_today` holds idempotency keys we've already emitted; callers must
    add the returned keys to it after firing. `hour_window` lets you match
    e.g. h in {H-1, H, H+1} if your cron tick cadence isn't hourly — keep at
    0 for exact-hour match (cron runs every 15 min so we hit each hour 4×).
    """
    out: list[MedReminder] = []
    date_key = now.strftime("%Y-%m-%d")
    meds = profile.get("medications") or []
    for med in meds:
        if not isinstance(med, dict):
            continue
        name = (med.get("name") or "").strip()
        if not name:
            continue
        dose = med.get("dose") or ""
        hours = parse_schedule(med.get("schedule")) or [9]  # default morning
        for h in hours:
            if abs(now.hour - h) > hour_window:
                continue
            key = f"{date_key}:{name.lower()}:{h:02d}"
            if key in fired_today:
                continue
            out.append(MedReminder(name=name, dose=dose, hour=h, key=key))
    return out
