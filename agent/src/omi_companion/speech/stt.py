"""Local speech-to-text via faster-whisper.

Lazy-loaded — the model isn't downloaded until the first SPEECH event triggers
transcription. This keeps the daemon starting fast; users who only use the
hotkey path may never hit it.
"""
import asyncio
import io
import wave

from loguru import logger

_model = None


def _load_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel  # type: ignore
        logger.info("loading whisper (small.en) — one-time download")
        _model = WhisperModel("small.en", device="auto", compute_type="auto")
    return _model


def _pcm_to_wav(pcm: bytes, sample_rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm)
    return buf.getvalue()


async def transcribe(pcm: bytes, sample_rate: int) -> str:
    try:
        model = await asyncio.to_thread(_load_model)
        wav = _pcm_to_wav(pcm, sample_rate)
        segments, _info = await asyncio.to_thread(
            model.transcribe, io.BytesIO(wav), language="en", beam_size=1, vad_filter=True
        )
        return " ".join(s.text.strip() for s in segments).strip()
    except Exception:
        logger.exception("transcribe failed")
        return ""
