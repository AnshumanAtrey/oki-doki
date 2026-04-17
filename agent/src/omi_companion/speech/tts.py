"""Text-to-speech.

Default is pyttsx3 (macOS NSSpeechSynthesizer — free, offline).
If ELEVENLABS_API_KEY is set, swap in an ElevenLabs adapter for better voices.

`is_speaking` is a module-level threading.Event that tts.speak() holds while
audio is actually playing. mic_loop polls this and drops frames while set, so
the turtle doesn't transcribe its own voice and self-trigger.
"""
from __future__ import annotations

import asyncio
import threading
from typing import Protocol

from loguru import logger

from ..config import settings

is_speaking = threading.Event()


class TTS(Protocol):
    async def speak(self, text: str, voice: str = "system", rate: float = 1.0) -> None: ...


class Pyttsx3TTS:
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
            try:
                self.engine.setProperty("rate", int(180 * rate))
                self.engine.say(text)
                self.engine.runAndWait()
            finally:
                pass

        is_speaking.set()
        try:
            await asyncio.to_thread(_speak)
        finally:
            # small tail so the mic doesn't catch the last phoneme
            await asyncio.sleep(0.25)
            is_speaking.clear()


class ElevenLabsTTS:
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def speak(self, text: str, voice: str = "system", rate: float = 1.0) -> None:
        # TODO: stream PCM from ElevenLabs → macOS audio out (sounddevice)
        logger.info("🗣 (elevenlabs/{}): {}", voice, text)
        is_speaking.set()
        try:
            await asyncio.sleep(max(0.5, len(text) * 0.05))
        finally:
            is_speaking.clear()


def get_tts() -> TTS:
    if settings.elevenlabs_api_key:
        return ElevenLabsTTS(settings.elevenlabs_api_key)
    return Pyttsx3TTS()
