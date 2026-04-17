"""Global hotkeys → events.

Bindings (macOS):
  ⌘⇧Space → HOTKEY     (general reactive prompt — camera + context)
  ⌘⌃F     → MEAL_LOG   (food logging — photo → Gemini → meals row)

Notes:
  ⌘F is the system Find shortcut and ⌘⇧F is "Find in Files" in many
  editors — we use ⌘⌃F (Cmd+Ctrl+F) for meal logging to avoid conflicts.

pynput needs Accessibility permission for the host terminal
(System Settings → Privacy & Security → Accessibility).
"""
import asyncio

from loguru import logger

from ..events import EventKind, emit


async def hotkey_loop() -> None:
    try:
        from pynput import keyboard  # type: ignore
    except Exception:
        logger.warning("pynput not installed — skipping hotkey_loop")
        return

    loop = asyncio.get_running_loop()
    stop = asyncio.Event()

    def _fire(kind: EventKind):
        def _handler():
            logger.info("🔔 hotkey · {}", kind.value)
            asyncio.run_coroutine_threadsafe(emit(kind), loop)
        return _handler

    bindings = {
        "<cmd>+<shift>+<space>": _fire(EventKind.HOTKEY),
        "<cmd>+<ctrl>+f":        _fire(EventKind.MEAL_LOG),
    }
    listener = keyboard.GlobalHotKeys(bindings)
    listener.start()
    logger.info("hotkey listening · {}", ", ".join(bindings.keys()))

    try:
        await stop.wait()
    except asyncio.CancelledError:
        listener.stop()
        raise
