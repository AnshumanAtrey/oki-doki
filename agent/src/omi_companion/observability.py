"""Lightweight observability.

Writes a JSON snapshot of the agent's live state to /tmp/oki_status.json every
few seconds so you can `cat` it from another terminal during a demo and see
what's happening without tailing logs.

No HTTP server, no extra dependency — just a flat JSON file that turns into a
live kill-switch dashboard via `watch -n1 'cat /tmp/oki_status.json | jq'`.
"""
from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from threading import RLock
from typing import Any

from loguru import logger

STATUS_PATH = Path("/tmp/oki_status.json")
SNAPSHOT_INTERVAL_S = 3.0

_lock = RLock()
_state: dict[str, Any] = {
    "started_at": None,
    "last_event": None,
    "last_event_at": None,
    "last_route": None,
    "last_mood": "neutral",
    "last_intensity": 0.0,
    "last_text": None,
    "budget_remaining": None,
    "events_total": 0,
    "llm_calls": 0,
    "errors": 0,
}


def mark_started() -> None:
    with _lock:
        _state["started_at"] = time.time()


def note_event(kind: str, route: str) -> None:
    with _lock:
        _state["last_event"] = kind
        _state["last_event_at"] = time.time()
        _state["last_route"] = route
        _state["events_total"] += 1


def note_response(mood: str, intensity: float, text: str) -> None:
    with _lock:
        _state["last_mood"] = mood
        _state["last_intensity"] = intensity
        _state["last_text"] = text[:200]
        _state["llm_calls"] += 1


def note_error() -> None:
    with _lock:
        _state["errors"] += 1


def set_budget_remaining(n: int) -> None:
    with _lock:
        _state["budget_remaining"] = n


async def snapshot_loop() -> None:
    """Periodically flush `_state` to disk. Cheap — ~0.5 ms per tick."""
    logger.info("observability · writing snapshots to {}", STATUS_PATH)
    while True:
        try:
            await asyncio.sleep(SNAPSHOT_INTERVAL_S)
            with _lock:
                payload = dict(_state)
            payload["written_at"] = time.time()
            STATUS_PATH.write_text(json.dumps(payload, indent=2, default=str))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("snapshot write failed")
