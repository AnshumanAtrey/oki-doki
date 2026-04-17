"""Passive conversation capture — the Omi-style ambient memory feature.

Every transcribed utterance is added to a rolling buffer. When the buffer has
accumulated at least `MIN_SPEECH_S` of actual speech and then sees `SILENCE_END_S`
of no new utterances, we consider the conversation ended and emit a
`CONVERSATION_ENDED` event carrying the full transcript. The scheduler picks
that up and calls Gemini for summary + memory extraction.
"""
import asyncio
import time
from dataclasses import dataclass, field

from loguru import logger

from ..events import EventKind, emit

MIN_SPEECH_S = 60.0            # need this much total speech to treat as a conversation
SILENCE_END_S = 30.0           # this much trailing silence ends it
MAX_BUFFER_AGE_S = 20 * 60     # hard cap — one conversation can't span >20 min
POLL_INTERVAL_S = 5.0


@dataclass
class _Utterance:
    at: float
    text: str
    duration_s: float


@dataclass
class _Buffer:
    utterances: list[_Utterance] = field(default_factory=list)
    total_speech_s: float = 0.0
    last_at: float = 0.0
    started_at: float = 0.0

    def reset(self) -> None:
        self.utterances = []
        self.total_speech_s = 0.0
        self.last_at = 0.0
        self.started_at = 0.0

    def is_empty(self) -> bool:
        return not self.utterances


_buf = _Buffer()


def add_utterance(text: str, duration_s: float) -> None:
    """Called from scheduler._preprocess after each successful transcription."""
    if not text or duration_s <= 0:
        return
    now = time.monotonic()
    if _buf.is_empty():
        _buf.started_at = now
    _buf.utterances.append(_Utterance(at=now, text=text, duration_s=duration_s))
    _buf.total_speech_s += duration_s
    _buf.last_at = now


def _check_ended(now: float) -> list[_Utterance] | None:
    if _buf.is_empty():
        return None
    silent_for = now - _buf.last_at
    age = now - _buf.started_at

    if _buf.total_speech_s >= MIN_SPEECH_S and silent_for >= SILENCE_END_S:
        utts = list(_buf.utterances)
        _buf.reset()
        return utts
    if age > MAX_BUFFER_AGE_S:
        # Hard cap — drop rather than hold stale state indefinitely
        logger.debug("conversation buffer aged out; dropping ({}s total speech)", _buf.total_speech_s)
        _buf.reset()
    return None


async def conversation_loop() -> None:
    logger.info("passive conversation capture · min {}s speech, {}s silence", MIN_SPEECH_S, SILENCE_END_S)
    while True:
        try:
            await asyncio.sleep(POLL_INTERVAL_S)
            ended = _check_ended(time.monotonic())
            if not ended:
                continue
            transcript = "\n".join(u.text for u in ended).strip()
            total_s = sum(u.duration_s for u in ended)
            logger.info("conversation ended · {:.0f}s speech · {} utterances", total_s, len(ended))
            await emit(
                EventKind.CONVERSATION_ENDED,
                transcript=transcript,
                utterance_count=len(ended),
                total_speech_s=total_s,
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("conversation_loop error")
