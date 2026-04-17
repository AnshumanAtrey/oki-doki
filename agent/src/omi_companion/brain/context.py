"""Builds the LLM context object — persona, recent memories, recent messages, and sensor state."""
from dataclasses import dataclass

from ..config import settings
from ..events import Event
from ..storage.sqlite import recent_memories, recent_messages
from . import personas


@dataclass
class LLMContext:
    persona: personas.Persona
    event: Event
    memories: list[str]
    messages: list[tuple[str, str]]  # (role, content)
    state: dict


async def build_context(ev: Event) -> LLMContext:
    persona = personas.get(settings.animal)
    mems = await recent_memories(settings.user_id, k=5)
    msgs = await recent_messages(settings.user_id, k=6)
    state = {
        "hour": ev.at.hour,
        "weekday": ev.at.weekday(),
    }
    return LLMContext(persona=persona, event=ev, memories=mems, messages=msgs, state=state)
