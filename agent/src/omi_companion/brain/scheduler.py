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
import time

from loguru import logger

from .. import observability
from ..config import settings
from ..events import Event, EventKind, get_bus
from ..hardware.serial_link import Hardware
from ..perception.camera import get_latest_jpeg, grab_frame_now
from ..schemas import Message
from ..speech.stt import transcribe
from ..speech.tts import TTS
from ..storage.sqlite import (
    checkins_since,
    log_event, meals_since, observations_since,
    save_meal, save_memory, save_message, save_observation,
)
from ..storage.supabase_storage import upload_photo
from . import conversation as conversation_tracker
from . import profile as profile_mod
from .budget import Budget
from .context import build_context
from .gemini import (
    generate_conversation_summary,
    generate_doctor_summary,
    generate_meal_response,
    generate_medical_report_response,
    generate_response,
)
from .rules import Route, decide

WAKE_PHRASES = (
    # canonical
    "hey oki", "oki doki", "oki-doki",
    # Whisper small.en commonly mis-hears "Oki" as one of these — accept them
    # all. Better to match a few false-positives than miss the user's wake.
    "hey okie", "hey okee", "hey okay", "hey ok ", "hey oak",
    "hey ogi", "hey hockey", "hey loki", "hey oakley",
    "okie doki", "okie dokie", "okey dokey", "okay dokey",
    # legacy personas still valid — keeps old muscle memory working
    "hey shelly", "hey turtle", "hey bao", "hey panda",
)

# Phrases that should NEVER be treated as casual conversation. Kept tight so
# we don't false-positive on "I've fallen behind at work" or similar.
EMERGENCY_PHRASES = (
    "chest pain", "heart attack", "i'm having a stroke", "having a stroke",
    "can't breathe", "cannot breathe",
    "i fell", "i've fallen", "i have fallen",
    "call 911", "call an ambulance", "call emergency",
    "passing out", "about to faint", "going to faint",
    "severe pain",
)


_I_FELL_SAFE_SUFFIXES = (
    "behind", "asleep", "for", "in love",
    "short", "silent", "out of touch",
)


def _detect_emergency(text: str) -> bool:
    """Match alarm phrases, but avoid the obvious idiomatic false-positives
    that would otherwise fire on 'I fell behind on work' / 'I fell asleep'."""
    if not text:
        return False
    lower = text.lower()
    for phrase in EMERGENCY_PHRASES:
        if phrase not in lower:
            continue
        if phrase == "i fell":
            # Look at what follows "i fell" — if it matches a known idiom,
            # treat as non-emergency.
            idx = lower.find("i fell")
            tail = lower[idx + len("i fell"):].lstrip()
            if any(tail.startswith(s) for s in _I_FELL_SAFE_SUFFIXES):
                continue
        return True
    return False


# Phrase → event kind for the voice-intent router. Order matters: we check
# MEAL first so "look at this food" beats a generic "look at this" fallback.
_VOICE_INTENT_ROUTES: tuple[tuple[tuple[str, ...], EventKind], ...] = (
    # Meal / food / drink — the Red Bull demo lives here
    ((
        "having this", "eating this", "drinking this",
        "having a", "having my", "having some",
        "i'm having", "i am having",                       # natural phrasing
        "what i'm having", "what i am having",
        "what i'm eating", "what i am eating",
        "what i'm drinking", "what i am drinking",
        "in my hand", "in my hands",                       # "see what's in my hand"
        "into my hand", "into my hands",
        "my hand to know", "my hands to know",
        "look at my hand", "look at my hands",
        "my snack", "my drink", "my meal", "my food",
        "is this good", "is this healthy", "is this ok", "is this okay",
        "is this bad for me", "should i eat", "should i drink",
        "check this food", "check this meal", "check this drink",
        "log this meal", "log this food", "log my meal", "log my food",
        "what am i eating", "what am i drinking", "what am i having",
        "how many calories", "how much sugar",
    ), EventKind.MEAL_LOG),
    # Paper / printed medical report in front of the camera
    ((
        "check this report", "read this report", "scan this report",
        "this is my report", "my lab report", "my blood test",
        "my prescription", "scan my report", "read my prescription",
    ), EventKind.MEDICAL_REPORT_LOG),
    # 1-page health summary to /tmp + clipboard
    ((
        "doctor summary", "summary for the doctor", "summary for my doctor",
        "health summary", "prepare a summary", "make a summary",
        "what should i tell the doctor", "what should i tell my doctor",
    ), EventKind.DOCTOR_SUMMARY),
    # Generic "use your eyes" — grabs a frame and does context-aware reply.
    # Put LAST so more specific intents above win first.
    ((
        "can you see", "do you see", "what do you see",
        "look at me", "look at this", "look at that",
        "look into", "see into",                            # "see into my hand"
        "do you have a camera", "do you have eyes",
        "open the camera", "open your camera", "use the camera",
        "use your camera", "turn on the camera", "turn on your camera",
        "check me out", "see me", "see this", "see what",
    ), EventKind.HOTKEY),
)


def _route_voice_intent(lower_text: str) -> EventKind | None:
    """Map a wake-triggered transcript onto a camera-aware event kind.
    Returns None if the utterance is just regular chat."""
    for phrases, kind in _VOICE_INTENT_ROUTES:
        if any(p in lower_text for p in phrases):
            return kind
    return None

# Conversation window: after any reply, the mic is "hot" for this many seconds —
# any SPEECH event inside this window auto-matches wake and routes to BIG_LLM,
# so multi-turn conversation doesn't need "Hey Shelly" every turn.
CONVERSATION_WINDOW_S = 60.0
_conv_open_until: float = 0.0


def _open_conversation_window() -> None:
    global _conv_open_until
    _conv_open_until = time.monotonic() + CONVERSATION_WINDOW_S


def _conversation_is_open() -> bool:
    return time.monotonic() < _conv_open_until


async def _preprocess(ev: Event) -> bytes | None:
    """Enrich events before routing. Returns an optional JPEG for vision calls."""
    # SPEECH → transcribe locally if raw audio present. If the payload
    # already carries a `text` field (e.g. from a test harness or a future
    # pre-transcriber worker), we skip Whisper and just run the text-based
    # enrichment below.
    if ev.kind == EventKind.SPEECH and "pcm" in ev.payload:
        pcm = ev.payload["pcm"]
        sr = ev.payload.get("sample_rate", 16000)
        # 16-bit PCM mono → duration in seconds (used by passive capture tracker)
        ev.payload["duration_s"] = max(0.0, len(pcm) / max(sr, 1) / 2)
        try:
            text = await transcribe(pcm, sr)
        except Exception:
            logger.exception("stt failed")
            text = ""
        ev.payload["text"] = text
        # free raw audio once transcribed — don't keep it around
        ev.payload.pop("pcm", None)

    # Text-based enrichment: fires for ANY SPEECH event that has a `text`
    # field, regardless of whether it came from Whisper or was pre-set.
    if ev.kind == EventKind.SPEECH and ev.payload.get("text") is not None:
        text = str(ev.payload["text"])

        # Self-echo guard — if what Whisper heard is something we ourselves
        # said in the last ~30s, neutralise the event. We clear the text and
        # force wake_matched=False so the rules engine / voice router both
        # treat it as silence. Handles the case where speaker + bluetooth
        # latency pushes TTS audio past the is_speaking mic-mute window.
        from ..speech.tts import looks_like_self_echo
        if looks_like_self_echo(text):
            logger.info("🔇 self-echo dropped: {!r}", text)
            ev.payload["text"] = ""
            ev.payload["wake_matched"] = False
            ev.payload["in_conversation_window"] = False
            return None

        # Empty / trivially-short utterance guard — mic VAD sometimes emits a
        # SPEECH event with '' or 1-2 stray words, and the conversation
        # window alone would route them to BIG_LLM. Drop them silently.
        stripped = text.strip()
        if len(stripped) < 4 or len(stripped.split()) < 2:
            logger.debug("🔇 empty/trivial speech dropped: {!r}", text)
            ev.payload["text"] = ""
            ev.payload["wake_matched"] = False
            ev.payload["in_conversation_window"] = False
            return None

        lower = text.lower()
        wake_hit = any(w in lower for w in WAKE_PHRASES)
        within_window = _conversation_is_open()
        ev.payload["wake_matched"] = wake_hit or within_window
        ev.payload["in_conversation_window"] = within_window
        # Print at INFO when wake-matched so you can see what Whisper heard
        # during the demo without having to flip to DEBUG globally.
        if wake_hit or within_window:
            logger.info("🎙  heard: {!r} (wake={} window={})", text, wake_hit, within_window)
        else:
            logger.debug("heard: {!r} (wake={} window={})", text, wake_hit, within_window)
        # Feed the passive capture tracker so it can summarise ambient chatter
        # on its own once the conversation naturally ends.
        if text:
            duration = float(ev.payload.get("duration_s") or 0.0)
            if duration > 0:
                conversation_tracker.add_utterance(text, duration)

        # Emergency detection — promote this event to an urgent path.
        # Mutating ev.kind in place is safe: we haven't called rules.decide yet.
        if _detect_emergency(text):
            logger.warning("🚨 emergency phrase detected: {!r}", text)
            ev.kind = EventKind.EMERGENCY
            ev.payload["detected_text"] = text

        # Voice-intent router — when the wake phrase fires (or we're mid-
        # conversation), let the transcript itself pick the camera-based
        # path. Strips the need to press a hotkey for the demo flows.
        elif ev.payload.get("wake_matched"):
            routed = _route_voice_intent(lower)
            if routed is not None:
                logger.info("🎙  voice → {} · {!r}", routed.value, text)
                ev.kind = routed
                ev.payload["detected_text"] = text

    # HOTKEY / MEAL_LOG / MEDICAL_REPORT_LOG → fresh frame for vision
    if ev.kind in (EventKind.HOTKEY, EventKind.MEAL_LOG, EventKind.MEDICAL_REPORT_LOG):
        jpeg = await grab_frame_now()
        return jpeg

    # Vision routes can also use the most recent background frame
    if ev.kind in (EventKind.MEAL_MAYBE, EventKind.POSTURE_SLUMP):
        return get_latest_jpeg()

    return None


async def _persist_typed_memories_and_profile(resp) -> int:
    """Shared helper: every response type can return `typed_memories` and/or
    `profile_update`. Apply both here so the call sites stay small."""
    saved = 0
    typed = getattr(resp, "new_memories", None) or getattr(resp, "typed_memories", None) or []
    for m in typed:
        # `m` may be a TypedMemory or a plain dict depending on which response
        # class we're looking at.
        if hasattr(m, "content"):
            content = m.content
            mt, imp = m.memory_type, m.importance
            tags = m.tags
        elif isinstance(m, dict):
            content = (m.get("content") or "").strip()
            mt = m.get("memory_type", "other")
            imp = m.get("importance", "episodic")
            tags = m.get("tags") or []
        else:
            continue
        if not content:
            continue
        await save_memory(settings.user_id, content, tags=tags,
                          memory_type=mt, importance=imp)
        saved += 1

    # Legacy single new_memory → treat as episodic event
    legacy_single = getattr(resp, "new_memory", None)
    if legacy_single and legacy_single.strip():
        await save_memory(settings.user_id, legacy_single.strip(),
                          memory_type="event", importance="episodic")
        saved += 1

    update = getattr(resp, "profile_update", None)
    if update:
        await profile_mod.merge_profile(settings.user_id, update)
    return saved


async def _handle_doctor_summary(ev: Event, hw: Hardware, tts: TTS) -> None:
    """Generate a 1-page markdown health summary, write to /tmp + clipboard,
    and do a short audible confirmation. Non-diagnostic — this is the bridge
    between the ambient companion and a real clinician."""
    import subprocess
    from pathlib import Path

    ctx = await build_context(ev)
    observations = await observations_since(settings.user_id, days=14)
    meals = await meals_since(settings.user_id, days=7)
    checkins = await checkins_since(settings.user_id, days=7)

    summary = await generate_doctor_summary(ctx, observations, meals, checkins)

    # Write to disk
    out_path = Path("/tmp/oki_doctor_summary.md")
    content = summary.summary_markdown
    if summary.red_flags:
        content += "\n\n## Red flags flagged by assistant\n" + "\n".join(f"- {r}" for r in summary.red_flags)
    if summary.key_talking_points:
        content += "\n\n## Key talking points for your appointment\n" + "\n".join(f"- {p}" for p in summary.key_talking_points)
    out_path.write_text(content)

    # Copy to clipboard on macOS (best-effort, non-fatal if pbcopy missing)
    try:
        subprocess.run(["pbcopy"], input=content.encode("utf-8"), check=False, timeout=3)
    except Exception:
        logger.debug("pbcopy not available; skipping clipboard")

    intensity = max(0.0, min(1.0, summary.intensity))
    observability.note_response(summary.mood, intensity, summary.text)
    logger.info(
        "📄 doctor summary · {} chars · {} red flag(s) · written to {}",
        len(content), len(summary.red_flags), out_path,
    )
    await save_message(Message(
        user_id=settings.user_id, role="assistant",
        content=f"Generated doctor summary ({len(content)} chars)",
    ))

    await tts.speak(summary.text, voice=ctx.persona.voice_id, rate=ctx.persona.speaking_rate)
    await hw.send({"mood": summary.mood, "intensity": intensity})
    _open_conversation_window()


async def _handle_emergency(ev: Event, hw: Hardware, tts: TTS) -> None:
    """Respond urgently and record a high-severity observation so the gifter
    sees it on top of the 'attention needed' feed immediately."""
    ctx = await build_context(ev)
    resp = await generate_response(ctx, cheap=False, image_jpeg=None)

    # Force urgent presentation even if model drifted
    intensity = max(0.6, min(1.0, resp.intensity))
    mood = resp.mood if resp.mood in ("surprised", "curious", "shy") else "surprised"

    detected = ev.payload.get("detected_text") or ev.payload.get("text") or ""
    await save_observation(
        settings.user_id,
        kind="emergency",
        title="Possible emergency",
        content=f"Detected in speech: {detected!r}\nAssistant reply: {resp.text}",
        severity="urgent",
        metadata={"phrases": [p for p in EMERGENCY_PHRASES if p in detected.lower()]},
    )
    await save_message(Message(user_id=settings.user_id, role="assistant", content=resp.text))
    await _persist_typed_memories_and_profile(resp)

    observability.note_response(mood, intensity, resp.text)
    logger.warning("🚨 emergency handled · detected={!r} · reply={!r}", detected, resp.text[:80])

    await tts.speak(resp.text, voice=ctx.persona.voice_id, rate=ctx.persona.speaking_rate)
    await hw.send({"mood": mood, "intensity": intensity})
    _open_conversation_window()


async def _handle_medical_report(ev: Event, hw: Hardware, tts: TTS, image_jpeg: bytes | None) -> None:
    """Capture a medical report: photo → Gemini extracts structured report +
    typed memories (meds, conditions) + profile_update. One observation row
    gets written with severity + photo path so the gifter sees it surfaced
    under 'Attention needed' when severity ≥ high."""
    if image_jpeg is None:
        await tts.speak("I couldn't see the report.", voice="system", rate=0.9)
        return

    ctx = await build_context(ev)
    resp = await generate_medical_report_response(ctx, image_jpeg=image_jpeg)

    photo_path = await upload_photo(settings.user_id, image_jpeg)

    r = resp.report
    metadata = {
        "report_type": r.report_type,
        "report_date": r.report_date,
        "doctor": r.doctor,
        "key_findings": r.key_findings,
        "medications": [m.model_dump() for m in r.medications],
        "conditions": r.conditions,
        "follow_up": r.follow_up,
    }
    obs_id = await save_observation(
        settings.user_id,
        kind="medical_report",
        title=r.title,
        content=r.full_text_ocr or "\n".join(r.key_findings),
        severity=r.severity,
        metadata=metadata,
        photo_path=photo_path,
    )

    saved = await _persist_typed_memories_and_profile(resp)

    await save_message(Message(
        user_id=settings.user_id, role="assistant",
        content=f"{r.title}\n\n" + "\n".join(f"- {f}" for f in r.key_findings),
    ))

    intensity = max(0.0, min(1.0, resp.intensity))
    observability.note_response(resp.mood, intensity, resp.text)

    logger.info(
        "🩺 medical report captured · {!r} · severity={} · {} memor{}",
        r.title, r.severity, saved, "y" if saved == 1 else "ies",
    )

    if resp.text:
        await tts.speak(resp.text, voice=ctx.persona.voice_id, rate=ctx.persona.speaking_rate)
    await hw.send({"mood": resp.mood, "intensity": intensity})
    _open_conversation_window()


async def _handle_conversation_ended(ev: Event, hw: Hardware, tts: TTS) -> None:
    """Ambient-memory path — summarise a captured transcript and save extracted
    facts. The turtle may optionally comment aloud; stays silent otherwise."""
    transcript = (ev.payload.get("transcript") or "").strip()
    if not transcript:
        return

    ctx = await build_context(ev)
    summary = await generate_conversation_summary(ctx, transcript)

    # Typed memories + profile updates (the new, richer path)
    saved = await _persist_typed_memories_and_profile(summary)
    # Legacy free-form memories list (kept for backward compatibility with
    # the existing schema field — still useful for ASR-heavy summaries).
    for mem in summary.memories:
        if mem and mem.strip():
            await save_memory(settings.user_id, mem.strip(),
                              memory_type="event", importance="episodic")
            saved += 1

    # Archive the summary as an assistant message too (useful for RAG later)
    summary_blob = f"{summary.title}\n\n{summary.overview}"
    await save_message(Message(user_id=settings.user_id, role="assistant",
                               content=summary_blob, modality="voice"))

    logger.info(
        "🧠 conversation captured · {!r} · {} memor{}",
        summary.title, saved, "y" if saved == 1 else "ies",
    )

    intensity = max(0.0, min(1.0, summary.intensity))
    observability.note_response(summary.mood, intensity, summary.text or summary.title)

    # Optional soft spoken acknowledgement — many users find "I saved that" creepy,
    # so keep it short and only if the model returned one.
    if summary.text:
        await tts.speak(summary.text, voice=ctx.persona.voice_id, rate=ctx.persona.speaking_rate)
    await hw.send({"mood": summary.mood, "intensity": intensity})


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
    saved = await _persist_typed_memories_and_profile(resp)

    intensity = max(0.0, min(1.0, resp.intensity))
    observability.note_response(resp.mood, intensity, resp.text)

    logger.info(
        "🍽  meal logged · {} kcal · sugar {}g · items={} · meal_id={} · +{} memor{}",
        resp.meal.calories, resp.meal.sugar_g, resp.meal.items, meal_id,
        saved, "y" if saved == 1 else "ies",
    )

    await tts.speak(resp.text, voice=ctx.persona.voice_id, rate=ctx.persona.speaking_rate)
    await hw.send({"mood": resp.mood, "intensity": intensity})
    _open_conversation_window()


async def _handle(ev: Event, hw: Hardware, tts: TTS, budget: Budget) -> None:
    image_jpeg = await _preprocess(ev)

    route = decide(ev)
    await log_event(ev, route.value)
    observability.note_event(ev.kind.value, route.value)

    if route in (Route.SKIP, Route.LOG):
        return

    # Emergencies bypass the per-hour budget — we always respond to urgent speech
    is_emergency = ev.kind == EventKind.EMERGENCY
    if not is_emergency and not budget.allow():
        observability.set_budget_remaining(budget.remaining())
        logger.info("budget exhausted; skipping {}", ev.kind.value)
        return

    # Specialised paths — different schemas, different persistence
    if ev.kind == EventKind.DOCTOR_SUMMARY:
        await _handle_doctor_summary(ev, hw, tts)
        budget.consume()
        observability.set_budget_remaining(budget.remaining())
        return

    if ev.kind == EventKind.EMERGENCY:
        await _handle_emergency(ev, hw, tts)
        budget.consume()
        observability.set_budget_remaining(budget.remaining())
        return

    if ev.kind == EventKind.MEAL_LOG:
        await _handle_meal(ev, hw, tts, image_jpeg)
        budget.consume()
        observability.set_budget_remaining(budget.remaining())
        return

    if ev.kind == EventKind.MEDICAL_REPORT_LOG:
        await _handle_medical_report(ev, hw, tts, image_jpeg)
        budget.consume()
        observability.set_budget_remaining(budget.remaining())
        return

    if ev.kind == EventKind.CONVERSATION_ENDED:
        await _handle_conversation_ended(ev, hw, tts)
        budget.consume()
        observability.set_budget_remaining(budget.remaining())
        return

    ctx = await build_context(ev)
    resp = await generate_response(ctx, cheap=(route == Route.CHEAP_LLM), image_jpeg=image_jpeg)
    budget.consume()

    # Log & remember
    await save_message(Message(user_id=settings.user_id, role="assistant", content=resp.text))
    await _persist_typed_memories_and_profile(resp)

    # Safety clamp on demo-sensitive moods
    intensity = max(0.0, min(1.0, resp.intensity))
    if resp.mood == "angry":
        intensity = min(intensity, 0.6)

    observability.note_response(resp.mood, intensity, resp.text)
    observability.set_budget_remaining(budget.remaining())

    # Speak + animate
    await tts.speak(resp.text, voice=ctx.persona.voice_id, rate=ctx.persona.speaking_rate)
    await hw.send({"mood": resp.mood, "intensity": intensity})

    _open_conversation_window()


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
