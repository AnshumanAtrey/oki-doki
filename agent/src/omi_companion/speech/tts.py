"""Text-to-speech. Default is pyttsx3 (macOS NSSpeechSynthesizer — free, offline).
If ELEVENLABS_API_KEY is set, swap in an ElevenLabs adapter for better voices.
"""
from __future__ import annotations

import asyncio
from typing import Protocol

from loguru import logger

from ..config import settings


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
            self.engine.setProperty("rate", int(180 * rate))
            self.engine.say(text)
            self.engine.runAndWait()

        await asyncio.to_thread(_speak)


class ElevenLabsTTS:
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def speak(self, text: str, voice: str = "system", rate: float = 1.0) -> None:
        # TODO: stream PCM from ElevenLabs -> macOS audio out (sounddevice)
        logger.info("🗣 (elevenlabs/{}): {}", voice, text)


def get_tts() -> TTS:
    if settings.elevenlabs_api_key:
        return ElevenLabsTTS(settings.elevenlabs_api_key)
    return Pyttsx3TTS()
