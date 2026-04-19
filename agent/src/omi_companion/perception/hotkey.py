"""Global hotkeys → events.

Bindings (macOS):
  ⌘⌃⇧O → HOTKEY               (general reactive prompt — camera + context)
  ⌘⌃⇧F → MEAL_LOG             (food logging — photo → Gemini → meals row)
  ⌘⌃⇧R → MEDICAL_REPORT_LOG   (hold up a report — Gemini OCRs & remembers)
  ⌘⌃⇧D → DOCTOR_SUMMARY       (1-page health summary to /tmp + clipboard)
  ⌘⌃⇧M → TOGGLE MIC           (mute/unmute — silences Oki without quitting)

Notes:
  Cmd+Ctrl+Shift+letter is reliably free on macOS — avoids clashes with
  system shortcuts (⌘⇧Space is emoji/input-source, ⌘⌃F is full-screen in
  many apps, etc.).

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

    def _toggle_mute_handler():
        # Lazy import so hotkey_loop can start even if mic deps missing.
        from .mic import toggle_mute
        toggle_mute()

    bindings = {
        "<cmd>+<ctrl>+<shift>+o": _fire(EventKind.HOTKEY),
        "<cmd>+<ctrl>+<shift>+f": _fire(EventKind.MEAL_LOG),
        "<cmd>+<ctrl>+<shift>+r": _fire(EventKind.MEDICAL_REPORT_LOG),
        "<cmd>+<ctrl>+<shift>+d": _fire(EventKind.DOCTOR_SUMMARY),
        "<cmd>+<ctrl>+<shift>+m": _toggle_mute_handler,
    }
    listener = keyboard.GlobalHotKeys(bindings)
    listener.start()
    logger.info("hotkey listening · {}", ", ".join(bindings.keys()))

    try:
        await stop.wait()
    except asyncio.CancelledError:
        listener.stop()
        raise
