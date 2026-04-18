"""Text-to-speech.

Default is pyttsx3 (macOS NSSpeechSynthesizer — free, offline).
If ELEVENLABS_API_KEY is set, swap in an ElevenLabs adapter for better voices.

`is_speaking` is a module-level threading.Event that tts.speak() holds while
audio is actually playing. mic_loop polls this and drops frames while set, so
the monkey doesn't transcribe its own voice and self-trigger.

`recent_tts` is a rolling buffer of things we just said — the scheduler uses
it to reject inbound SPEECH events whose transcript matches a recent TTS line
(belt-and-suspenders on top of is_speaking, handles the case where speaker
latency + bluetooth lag push audio past the is_speaking window).
"""
from __future__ import annotations

import asyncio
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
from typing import Protocol

from loguru import logger

from ..config import settings

is_speaking = threading.Event()

# (text_lower, spoken_at) — most-recent N items. Scheduler polls this.
_recent_tts_lock = threading.Lock()
_recent_tts: deque[tuple[str, float]] = deque(maxlen=12)

_RECENT_WINDOW_S = 30.0   # how long to remember a spoken line
_MIN_OVERLAP_WORDS = 4    # shorter overlaps might be legit coincidence


def _normalize(s: str) -> str:
    return " ".join("".join(c for c in s.lower() if c.isalnum() or c.isspace()).split())


def remember_spoken(text: str) -> None:
    """Called by tts.speak() — records what we just said."""
    norm = _normalize(text)
    if not norm:
        return
    with _recent_tts_lock:
        _recent_tts.append((norm, time.time()))


def looks_like_self_echo(heard_text: str) -> bool:
    """True if `heard_text` looks like it came back from our own speakers.
    We consider it an echo if ≥ _MIN_OVERLAP_WORDS consecutive words of the
    heard phrase appear inside anything we said in the last 30s."""
    norm = _normalize(heard_text)
    if not norm:
        return False
    heard_words = norm.split()
    if len(heard_words) < _MIN_OVERLAP_WORDS:
        return False
    now = time.time()
    with _recent_tts_lock:
        for spoken, ts in _recent_tts:
            if now - ts > _RECENT_WINDOW_S:
                continue
            # quick check: any 4-word run of heard that appears verbatim in spoken
            for i in range(len(heard_words) - _MIN_OVERLAP_WORDS + 1):
                ngram = " ".join(heard_words[i:i + _MIN_OVERLAP_WORDS])
                if ngram in spoken:
                    return True
    return False


class TTS(Protocol):
    async def speak(self, text: str, voice: str = "system", rate: float = 1.0) -> None: ...


class SayCommandTTS:
    """macOS TTS via the built-in `say` binary.

    Nicer than pyttsx3 because we get real voice selection, rate control,
    and embedded TUNE commands for pitch (e.g. `[[pbas 55]]` for cuter voice).
    """

    def __init__(self, default_voice: str = "Kathy", pitch_base: int = 55) -> None:
        self.default_voice = default_voice
        self.pitch_base = pitch_base  # 40-65; 50 is normal, 55-58 is subtly cuter
        logger.info("TTS · macOS say · default voice={} pitch_base={}",
                    default_voice, pitch_base)

    async def speak(self, text: str, voice: str = "system", rate: float = 1.0) -> None:
        if not text:
            return
        logger.info("🗣  {}", text)

        # Persona may pass voice="system" (legacy) — fall through to default.
        v = voice if voice and voice != "system" else self.default_voice
        wpm = max(80, min(360, int(180 * rate)))
        tuned = f"[[pbas {self.pitch_base}]] {text}"

        def _say():
            try:
                subprocess.run(
                    ["say", "-v", v, "-r", str(wpm), tuned],
                    check=False,
                    capture_output=True,
                    timeout=30,
                )
            except Exception as e:
                logger.warning("say failed: {}", e)

        is_speaking.set()
        remember_spoken(text)
        try:
            await asyncio.to_thread(_say)
        finally:
            # Tail covers speaker + bluetooth latency after `say` exits.
            await asyncio.sleep(1.2)
            is_speaking.clear()


class Pyttsx3TTS:
    """Fallback for non-macOS systems or when `say` isn't on PATH."""

    def __init__(self) -> None:
        try:
            import pyttsx3  # type: ignore
            self.engine = pyttsx3.init()
        except Exception:
            self.engine = None
            logger.warning("pyttsx3 unavailable — TTS will be logged only")

    async def speak(self, text: str, voice: str = "system", rate: float = 1.0) -> None:
        if not text:
            return
        logger.info("🗣  {}", text)
        if self.engine is None:
            return
        def _speak():
            self.engine.setProperty("rate", int(180 * rate))
            self.engine.say(text)
            self.engine.runAndWait()
        is_speaking.set()
        remember_spoken(text)
        try:
            await asyncio.to_thread(_speak)
        finally:
            await asyncio.sleep(1.2)
            is_speaking.clear()


def get_tts() -> TTS:
    # Prefer macOS `say` when available — gives us voice + pitch control.
    # Kathy = cheerful American female (installed by default); pitch 55 adds a
    # subtle cuteness boost without chipmunk territory. Override at runtime by
    # changing the persona's voice_id.
    if sys.platform == "darwin" and shutil.which("say"):
        return SayCommandTTS(default_voice="Kathy", pitch_base=55)

    if settings.elevenlabs_api_key:
        logger.warning(
            "ELEVENLABS_API_KEY is set but the ElevenLabs adapter is disabled — "
            "falling back to pyttsx3 (local, free). Clear the key to silence this."
        )
    return Pyttsx3TTS()
