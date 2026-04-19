"""VAD-gated microphone capture.

Tier-0: always listens. Tier-1: WebRTC VAD classifies 30ms frames; when speech is
detected for ~300ms continuously we start buffering until silence returns, then
emit a SPEECH event carrying the raw PCM so the speech/stt.py module can
transcribe it locally via faster-whisper.

Mute toggle: `mic_muted` is a threading.Event that callers (hotkey handler) can
set to suspend capture without tearing down the audio stream. While set, VAD is
skipped and no SPEECH events are emitted — useful during demos when you want
Oki quiet during off-camera chatter.
"""
import asyncio
import threading
from collections import deque

import numpy as np
from loguru import logger

from ..events import EventKind, emit
from ..speech.tts import is_speaking

mic_muted = threading.Event()


def toggle_mute() -> bool:
    """Flip the mute state. Returns True if now muted."""
    if mic_muted.is_set():
        mic_muted.clear()
        logger.info("🎙  mic UNMUTED")
        return False
    mic_muted.set()
    logger.info("🔇 mic MUTED (press the mute hotkey again to unmute)")
    return True

SAMPLE_RATE = 16000
FRAME_MS = 30
FRAME_SAMPLES = SAMPLE_RATE * FRAME_MS // 1000
SPEECH_START_FRAMES = 10   # ~300ms of voiced frames to open gate
SILENCE_END_FRAMES = 25    # ~750ms of silence to close gate
MAX_UTTERANCE_S = 15


async def mic_loop() -> None:
    try:
        import sounddevice as sd
        import webrtcvad
    except Exception:
        logger.warning("sounddevice / webrtcvad not installed — skipping mic_loop")
        return

    vad = webrtcvad.Vad(2)  # 0-3; 2 is a good default
    loop = asyncio.get_running_loop()
    q: asyncio.Queue[bytes] = asyncio.Queue(maxsize=50)

    def _callback(indata, frames, time, status):  # noqa: ANN001
        if status:
            logger.debug("mic status: {}", status)
        pcm16 = (indata[:, 0] * 32767).astype(np.int16).tobytes()
        # put_nowait runs ON the event loop (via call_soon_threadsafe), so
        # wrap it in a closure that catches QueueFull — otherwise the
        # exception fires inside the loop's callback handler and spams
        # stderr whenever the consumer is slower than the mic stream.
        def _push():
            try:
                q.put_nowait(pcm16)
            except asyncio.QueueFull:
                try:
                    q.get_nowait()      # drop oldest, keep fresh audio
                    q.put_nowait(pcm16)
                except Exception:
                    pass
        loop.call_soon_threadsafe(_push)

    try:
        stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32",
            blocksize=FRAME_SAMPLES, callback=_callback,
        )
    except Exception:
        logger.exception("could not open mic")
        return

    with stream:
        voiced = 0
        silent = 0
        buf: deque[bytes] = deque(maxlen=SAMPLE_RATE * MAX_UTTERANCE_S // FRAME_SAMPLES)
        capturing = False
        while True:
            try:
                chunk = await q.get()
            except asyncio.CancelledError:
                raise
            # Drop frames while muted — user toggled mic off via hotkey
            if mic_muted.is_set():
                voiced = silent = 0
                buf.clear()
                capturing = False
                continue
            # Drop any audio captured while Oki itself is speaking, otherwise
            # VAD fires on its own voice and loops back.
            if is_speaking.is_set():
                voiced = silent = 0
                buf.clear()
                capturing = False
                continue
            is_speech = vad.is_speech(chunk, SAMPLE_RATE)

            if capturing:
                buf.append(chunk)
                if is_speech:
                    silent = 0
                else:
                    silent += 1
                if silent >= SILENCE_END_FRAMES or len(buf) >= buf.maxlen:
                    pcm = b"".join(buf)
                    buf.clear()
                    capturing = False
                    voiced = silent = 0
                    await emit(EventKind.SPEECH, pcm=pcm, sample_rate=SAMPLE_RATE)
            else:
                if is_speech:
                    voiced += 1
                    buf.append(chunk)
                    if voiced >= SPEECH_START_FRAMES:
                        capturing = True
                else:
                    voiced = 0
                    buf.clear()
