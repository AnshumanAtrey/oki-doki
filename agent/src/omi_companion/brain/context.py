"""Builds the LLM context — persona + memories + messages + live sensor snapshot.

The snapshot is the difference between an AI that feels generic and one that feels
present. It tells the model what's happening RIGHT NOW so replies land naturally.
"""
from dataclasses import dataclass

from ..config import settings
from ..events import Event
from ..storage.sqlite import (
    last_observations,
    recent_memories,
    recent_messages,
    today_screen_summary,
)
from . import personas


@dataclass
class LLMContext:
    persona: personas.Persona
    event: Event
    memories: list[str]
    messages: list[tuple[str, str]]
    state: dict


async def build_context(ev: Event) -> LLMContext:
    persona = personas.get(settings.animal)
    mems = await recent_memories(settings.user_id, k=5)
    msgs = await recent_messages(settings.user_id, k=6)
    screen = await today_screen_summary()
    obs = await last_observations(settings.user_id, k=3)

    state = {
        "hour_local": ev.at.astimezone().hour,
        "weekday": ev.at.weekday(),
        "screen_minutes_today": screen,
        "recent_observations": obs,
    }
    return LLMContext(persona=persona, event=ev, memories=mems, messages=msgs, state=state)
