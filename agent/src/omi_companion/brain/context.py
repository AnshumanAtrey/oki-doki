"""Builds the LLM context — persona + user profile + retrieved memories +
recent messages + live sensor snapshot.

Three kinds of memory get injected each call:

  1. User profile (structured JSONB on users.profile) — always. Carries
     sex, age, conditions, medications, cycle, diet etc. Rendered as a
     markdown block and appended to the persona's system prompt.

  2. Permanent memories (importance='permanent') — always. Long-lived facts
     that aren't structured profile fields (e.g. family history, allergies
     beyond what's in the diet field).

  3. Query-relevant memories — top-K via pgvector cosine similarity on a
     query string derived from the current event. Falls back to recency
     if embeddings / Supabase are unavailable.
"""
from dataclasses import dataclass, field
from typing import Any

from ..config import settings
from ..events import Event, EventKind
from ..storage.sqlite import (
    permanent_memories,
    recent_meals,
    recent_messages,
    relevant_memories,
    today_meal_slots,
    today_nutrition_totals,
    today_screen_summary,
    last_observations,
)
from . import personas
from . import profile as profile_mod


@dataclass
class LLMContext:
    persona: personas.Persona
    event: Event
    profile: dict[str, Any]
    profile_block: str
    permanent_memories: list[str]
    relevant_memories: list[str]
    messages: list[tuple[str, str]]
    state: dict
    recent_meals: list[dict] = field(default_factory=list)
    meal_slots: dict = field(default_factory=dict)
    today_totals: dict = field(default_factory=dict)
    profile_completeness: float = 0.0
    elicit_missing_field: str | None = None


def _derive_query_text(ev: Event) -> str:
    """Pick the best text to use as a retrieval query for this event."""
    p = ev.payload
    # Transcribed utterance — user's own words are the ideal query
    if p.get("text"):
        return str(p["text"])
    # Food/medical/conversation payloads
    if p.get("transcript"):
        return str(p["transcript"])
    if p.get("items"):
        return "food meal " + " ".join(p["items"])
    # Named-event fallbacks
    fallback = {
        EventKind.MORNING: "morning greeting routine health",
        EventKind.DAILY_SUMMARY: "day summary health meals activity",
        EventKind.HOTKEY: "what the user is doing right now",
        EventKind.MEAL_LOG: "food nutrition meal",
        EventKind.CHECK_IN: "how the user is feeling right now",
        EventKind.ACTIVE: "welcome back after a break",
    }
    return fallback.get(ev.kind, ev.kind.value.replace("_", " "))


_PRIORITY_MISSING = ["sex", "age", "conditions", "diet", "medications", "country"]


def _pick_elicit_target(missing: list[str]) -> str | None:
    for f in _PRIORITY_MISSING:
        if f in missing:
            return f
    return missing[0] if missing else None


async def build_context(ev: Event) -> LLMContext:
    persona = personas.get(settings.animal)

    profile = await profile_mod.load_profile(settings.user_id)
    profile_block = profile_mod.render_profile_block(profile)
    completeness = profile_mod.completeness(profile)
    missing = profile_mod.missing_fields(profile)
    elicit_target = _pick_elicit_target(missing) if completeness < 0.5 else None

    perms = await permanent_memories(settings.user_id)
    query = _derive_query_text(ev)
    rel = await relevant_memories(settings.user_id, query, k=5)
    msgs = await recent_messages(settings.user_id, k=6)
    screen = await today_screen_summary()
    obs = await last_observations(settings.user_id, k=3)
    meals = await recent_meals(settings.user_id, hours=6, k=5)
    now_hour = ev.at.astimezone().hour
    slots = await today_meal_slots(settings.user_id, now_hour)
    totals = await today_nutrition_totals(settings.user_id)

    state = {
        "hour_local": ev.at.astimezone().hour,
        "weekday": ev.at.weekday(),
        "screen_minutes_today": screen,
        "recent_observations": obs,
    }
    return LLMContext(
        persona=persona,
        event=ev,
        profile=profile,
        profile_block=profile_block,
        permanent_memories=perms,
        relevant_memories=rel,
        messages=msgs,
        state=state,
        recent_meals=meals,
        meal_slots=slots,
        today_totals=totals,
        profile_completeness=completeness,
        elicit_missing_field=elicit_target,
    )
