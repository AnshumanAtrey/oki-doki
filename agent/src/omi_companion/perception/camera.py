"""Camera sampler + latest-frame slot.

Background loop grabs a frame every ~7 s, perceptual-hashes it, and emits a
FRAME event only when it meaningfully differs from the previous frame.
Separately, the most recent JPEG-encoded frame is held in a single-slot cache
so `get_latest_jpeg()` can fetch it synchronously for vision-LLM calls.
"""
import asyncio
import hashlib
import threading
from typing import Optional

import cv2
import numpy as np
from loguru import logger

from ..events import EventKind, emit

SAMPLE_INTERVAL_S = 7.0
DOWNSCALE = 64
JPEG_QUALITY = 78           # ~500 KB at 1280×720

_latest_jpeg: Optional[bytes] = None
_latest_lock = threading.Lock()


def _phash(frame: np.ndarray) -> str:
    small = cv2.resize(frame, (DOWNSCALE, DOWNSCALE))
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    bits = (gray > gray.mean()).astype(np.uint8).flatten()
    return hashlib.sha1(bits.tobytes()).hexdigest()


def _encode_jpeg(frame: np.ndarray) -> bytes | None:
    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), JPEG_QUALITY])
    return buf.tobytes() if ok else None


def get_latest_jpeg() -> bytes | None:
    """Return the most recent camera frame as JPEG bytes, or None if none yet."""
    with _latest_lock:
        return _latest_jpeg


def _store_latest(jpeg: bytes) -> None:
    global _latest_jpeg
    with _latest_lock:
        _latest_jpeg = jpeg


async def grab_frame_now() -> bytes | None:
    """Force-grab a single fresh frame, JPEG-encode, update the slot, return it.

    Used by the scheduler on HOTKEY so the vision call always has current data
    instead of whatever the sampler last saved.
    """
    cap = await asyncio.to_thread(cv2.VideoCapture, 0)
    if not cap or not cap.isOpened():
        return get_latest_jpeg()
    try:
        # camera warmup — first read is often black
        for _ in range(3):
            await asyncio.to_thread(cap.read)
        ok, frame = await asyncio.to_thread(cap.read)
        if not ok or frame is None:
            return get_latest_jpeg()
        jpeg = _encode_jpeg(frame)
        if jpeg:
            _store_latest(jpeg)
        return jpeg
    finally:
        await asyncio.to_thread(cap.release)


async def camera_loop() -> None:
    cap: Optional[cv2.VideoCapture] = None
    try:
        cap = await asyncio.to_thread(cv2.VideoCapture, 0)
        if not cap or not cap.isOpened():
            logger.warning("camera unavailable — skipping camera_loop")
            return
        last_hash: Optional[str] = None
        while True:
            await asyncio.sleep(SAMPLE_INTERVAL_S)
            ok, frame = await asyncio.to_thread(cap.read)
            if not ok or frame is None:
                continue
            jpeg = _encode_jpeg(frame)
            if jpeg:
                _store_latest(jpeg)
            h = _phash(frame)
            if last_hash is None or h != last_hash:
                last_hash = h
                await emit(EventKind.FRAME, hash=h, w=frame.shape[1], h=frame.shape[0])
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("camera_loop crashed")
    finally:
        if cap is not None:
            await asyncio.to_thread(cap.release)
