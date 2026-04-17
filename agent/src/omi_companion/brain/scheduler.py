"""Event-bus consumer — the creature's brain loop.

Pipeline for each event:
  0. preprocess — transcribe SPEECH audio, detect wake phrase; grab camera
     frame on HOTKEY
  1. rules.decide → SKIP | LOG | CHEAP_LLM | BIG_LLM
  2. non-LLM routes write to SQLite and return
  3. LLM routes are budgeted per hour
  4. build_context → persona + memories + messages + sensor snapshot
  5. gemini.generate_response → LLMResponse {text, mood, intensity, new_memory}
  6. speak (TTS) + send {"mood":..., "intensity":...} to hardware
"""
import asyncio

from loguru import logger

from .. import observability
from ..config import settings
from ..events import Event, EventKind, get_bus
from ..hardware.serial_link import Hardware
from ..perception.camera import get_latest_jpeg, grab_frame_now
from ..schemas import Message
from ..speech.stt import transcribe
from ..speech.tts import TTS
from ..storage.sqlite import log_event, save_meal, save_memory, save_message
from ..storage.supabase_storage import upload_photo
from .budget import Budget
from .context import build_context
from .gemini import generate_meal_response, generate_response
from .rules import Route, decide

WAKE_PHRASES = ("hey bao", "hey panda", "hey shelly", "hey turtle", "hey oki")


async def _preprocess(ev: Event) -> bytes | None:
    """Enrich events before routing. Returns an optional JPEG for vision calls."""
    # SPEECH → transcribe locally, check wake phrase
    if ev.kind == EventKind.SPEECH and "pcm" in ev.payload:
        pcm = ev.payload["pcm"]
        sr = ev.payload.get("sample_rate", 16000)
        try:
            text = await transcribe(pcm, sr)
        except Exception:
            logger.exception("stt failed")
            text = ""
        ev.payload["text"] = text
        lower = text.lower()
        ev.payload["wake_matched"] = any(w in lower for w in WAKE_PHRASES)
        # free raw audio once transcribed — don't keep it around
        ev.payload.pop("pcm", None)
        logger.debug("heard: {!r} (wake={})", text, ev.payload["wake_matched"])

    # HOTKEY / MEAL_LOG → capture a fresh frame so the vision call sees current state
    if ev.kind in (EventKind.HOTKEY, EventKind.MEAL_LOG):
        jpeg = await grab_frame_now()
        return jpeg

    # Vision routes can also use the most recent background frame
    if ev.kind in (EventKind.MEAL_MAYBE, EventKind.POSTURE_SLUMP):
        return get_latest_jpeg()

    return None


async def _handle_meal(ev: Event, hw: Hardware, tts: TTS, image_jpeg: bytes | None) -> None:
    """Specialised meal-logging path: vision → structured meal + turtle reaction,
    upload photo to storage, insert meals row (sync_loop pushes it to cloud)."""
    if image_jpeg is None:
        logger.warning("MEAL_LOG fired but no camera frame available")
        await tts.speak("I couldn't see a camera.", voice="system", rate=0.9)
        return

    ctx = await build_context(ev)
    resp = await generate_meal_response(ctx, image_jpeg=image_jpeg)

    # Upload photo (async, cloud), then save meal row referencing the storage key
    photo_path = await upload_photo(settings.user_id, image_jpeg)
    meal_id = await save_meal(
        settings.user_id,
        photo_path=photo_path,
        items=resp.meal.items,
        calories=resp.meal.calories,
        sugar_g=resp.meal.sugar_g,
    )

    # Also save the spoken line as an assistant message so context carries forward
    await save_message(Message(user_id=settings.user_id, role="assistant", content=resp.text))
    if resp.new_memory:
        await save_memory(settings.user_id, resp.new_memory)

    intensity = max(0.0, min(1.0, resp.intensity))
    observability.note_response(resp.mood, intensity, resp.text)

    logger.info(
        "🍽  meal logged · {} kcal · sugar {}g · items={} · meal_id={}",
        resp.meal.calories, resp.meal.sugar_g, resp.meal.items, meal_id,
    )

    await tts.speak(resp.text, voice=ctx.persona.voice_id, rate=ctx.persona.speaking_rate)
    await hw.send({"mood": resp.mood, "intensity": intensity})


async def _handle(ev: Event, hw: Hardware, tts: TTS, budget: Budget) -> None:
    image_jpeg = await _preprocess(ev)

    route = decide(ev)
    await log_event(ev, route.value)
    observability.note_event(ev.kind.value, route.value)

    if route in (Route.SKIP, Route.LOG):
        return

    if not budget.allow():
        observability.set_budget_remaining(budget.remaining())
        logger.info("budget exhausted; skipping {}", ev.kind.value)
        return

    # Specialised path — different schema, different persistence
    if ev.kind == EventKind.MEAL_LOG:
        await _handle_meal(ev, hw, tts, image_jpeg)
        budget.consume()
        observability.set_budget_remaining(budget.remaining())
        return

    ctx = await build_context(ev)
    resp = await generate_response(ctx, cheap=(route == Route.CHEAP_LLM), image_jpeg=image_jpeg)
    budget.consume()

    # Log & remember
    await save_message(Message(user_id=settings.user_id, role="assistant", content=resp.text))
    if resp.new_memory:
        await save_memory(settings.user_id, resp.new_memory)

    # Safety clamp on demo-sensitive moods
    intensity = max(0.0, min(1.0, resp.intensity))
    if resp.mood == "angry":
        intensity = min(intensity, 0.6)

    observability.note_response(resp.mood, intensity, resp.text)
    observability.set_budget_remaining(budget.remaining())

    # Speak + animate
    await tts.speak(resp.text, voice=ctx.persona.voice_id, rate=ctx.persona.speaking_rate)
    await hw.send({"mood": resp.mood, "intensity": intensity})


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
            observability.note_error()
            logger.exception("scheduler error")
