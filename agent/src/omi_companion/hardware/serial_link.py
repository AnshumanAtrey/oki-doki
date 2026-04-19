"""JSON-over-USB to the ESP32.

Protocol: one JSON object per line, LF-terminated, UTF-8, 115200 baud.
Example: {"eye":"happy","wave":true}

If OMI_SERIAL_PORT is unset or cannot be opened, falls back to MockHardware which
prints commands to stdout — useful for day-1 development without the PCB wired.
"""
from __future__ import annotations

import asyncio
import json
from typing import Protocol

from loguru import logger

from ..config import settings


class Hardware(Protocol):
    async def send(self, cmd: dict) -> None: ...
    async def close(self) -> None: ...


class MockHardware:
    async def send(self, cmd: dict) -> None:
        logger.info("🪵  [mock-hw] {}", cmd)

    async def close(self) -> None:
        pass


class SerialHardware:
    def __init__(self, port: str, baud: int = 115200):
        self.port = port
        self.baud = baud
        self._writer: asyncio.StreamWriter | None = None
        self._dropped_once: bool = False  # quiet further "dropping" log spam

    async def connect(self) -> None:
        import serial_asyncio  # type: ignore
        _, writer = await serial_asyncio.open_serial_connection(url=self.port, baudrate=self.baud)
        self._writer = writer
        logger.info("serial open · {}", self.port)

    async def send(self, cmd: dict) -> None:
        if self._writer is None:
            if not self._dropped_once:
                logger.warning("serial offline — dropping hardware commands silently until restart")
                self._dropped_once = True
            return
        line = (json.dumps(cmd) + "\n").encode("utf-8")
        try:
            self._writer.write(line)
            await self._writer.drain()
        except Exception as e:
            # USB unplug / ESP32 reset — tear down so future sends are silent
            # no-ops instead of crashing the whole agent. The rest of Oki (voice,
            # memory, Supabase, vision) keeps working; only the animation is
            # skipped until the user restarts.
            logger.warning("serial write failed ({}) — disabling hardware for this session", e)
            try:
                self._writer.close()
            except Exception:
                pass
            self._writer = None

    async def close(self) -> None:
        if self._writer is not None:
            try:
                self._writer.close()
                await self._writer.wait_closed()
            except Exception:
                pass
            self._writer = None


async def get_hardware() -> Hardware:
    if not settings.serial_port:
        logger.info("no OMI_SERIAL_PORT set — using MockHardware")
        return MockHardware()
    try:
        hw = SerialHardware(settings.serial_port)
        await hw.connect()
        return hw
    except Exception:
        logger.exception("could not open serial port {} — falling back to MockHardware", settings.serial_port)
        return MockHardware()
