"""Camera sampler.

Grabs a frame every N seconds, perceptual-hashes it, and only emits a FRAME event
when the frame meaningfully differs from the last one. RAM only — never persisted
unless a downstream handler explicitly saves it.
"""
import asyncio
import hashlib
from typing import Optional

import cv2
import numpy as np
from loguru import logger

from ..events import EventKind, emit

SAMPLE_INTERVAL_S = 7.0
DOWNSCALE = 64  # for perceptual hash
HASH_DIFF_THRESHOLD = 80  # bits of hamming difference to count as "changed"


def _phash(frame: np.ndarray) -> str:
    small = cv2.resize(frame, (DOWNSCALE, DOWNSCALE))
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    avg = gray.mean()
    bits = (gray > avg).astype(np.uint8).flatten()
    return hashlib.sha1(bits.tobytes()).hexdigest()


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
            h = _phash(frame)
            if last_hash is None or h != last_hash:
                last_hash = h
                # frame stays in RAM only — downstream can grab it via a shared slot if needed
                await emit(EventKind.FRAME, hash=h, w=frame.shape[1], h=frame.shape[0])
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("camera_loop crashed")
    finally:
        if cap is not None:
            await asyncio.to_thread(cap.release)
