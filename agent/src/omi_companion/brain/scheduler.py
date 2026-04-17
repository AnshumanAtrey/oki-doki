"""The event-bus consumer — the creature's brain loop.

For every incoming event:
  1. rules.decide() picks SKIP / LOG / CHEAP_LLM / BIG_LLM
  2. non-LLM routes just write to SQLite and continue
  3. LLM routes are budgeted (max N per hour)
  4. build_context() gathers memories + messages + state
  5. gemini.generate_response() returns structured LLMResponse
  6. we speak it (TTS) and animate the hardware (serial)
"""
import asyncio

from loguru import logger

from ..config import settings
from ..events import Event, get_bus
from ..hardware.serial_link import Hardware
from ..schemas import Message
from ..speech.tts import TTS
from ..storage.sqlite import log_event, save_memory, save_message
from .budget import Budget
from .context import build_context
from .gemini import generate_response
from .rules import Route, decide


async def _handle(ev: Event, hw: Hardware, tts: TTS, budget: Budget) -> None:
    route = decide(ev)
    await log_event(ev, route.value)

    if route in (Route.SKIP, Route.LOG):
        return

    if not budget.allow():
        logger.info("budget exhausted; skipping {}", ev.kind.value)
        return

    ctx = await build_context(ev)
    resp = await generate_response(ctx, cheap=(route == Route.CHEAP_LLM))
    budget.consume()

    await save_message(Message(user_id=settings.user_id, role="assistant", content=resp.text))
    if resp.new_memory:
        await save_memory(settings.user_id, resp.new_memory)

    await tts.speak(resp.text, voice=ctx.persona.voice_id, rate=ctx.persona.speaking_rate)
    await hw.send({"eye": resp.eye, "wave": resp.wave})


async def scheduler_loop(hw: Hardware, tts: TTS) -> None:
    bus = get_bus()
    budget = Budget(settings.llm_budget_per_hour)
    logger.info("scheduler running · budget={}/hr", settings.llm_budget_per_hour)
    while True:
        try:
            ev = await bus.get()
            await _handle(ev, hw, tts, budget)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("scheduler error")
