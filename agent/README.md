# Agent (Python daemon)

Runs on the recipient's Mac. Watches sensors, routes events through a rule-based
scheduler, and only calls the big LLM (Gemini 3.1) when a trigger fires.

## Run

```bash
uv sync
cp .env.example .env && $EDITOR .env
uv run python -m omi_companion
```

If no `OMI_SERIAL_PORT` is set, `hardware/mock.py` prints every command it would
send — you can develop without the ESP32 plugged in.

## Layout

```
src/omi_companion/
├── main.py               asyncio entry — spawns perception + scheduler tasks
├── config.py             Pydantic settings loaded from .env
├── events.py             Event types + asyncio.Queue bus
├── schemas.py            Pydantic domain models (Meal, Observation, Memory, ...)
├── perception/
│   ├── camera.py         OpenCV frame sampler (~0.1 fps, RAM only)
│   ├── mic.py            VAD-gated mic capture
│   ├── screen.py         CGWindowList active-app sampler
│   └── hid_idle.py       macOS HID idle detection
├── brain/
│   ├── scheduler.py      Consumes event bus; routes through rules + budget
│   ├── rules.py          Decision table: SKIP / LOG / CHEAP_LLM / BIG_LLM
│   ├── budget.py         Per-hour token bucket
│   ├── context.py        Builds LLM context (memories + messages + state)
│   ├── gemini.py         google-genai wrapper
│   ├── personas.py       Panda / Turtle prompts, voices, eye animations
│   └── cron.py           15-min tick + daily summary emitter
├── speech/
│   ├── stt.py            faster-whisper local transcription
│   └── tts.py            pyttsx3 (free) + ElevenLabs adapter
├── hardware/
│   ├── serial_link.py    JSON-over-USB to ESP32
│   └── mock.py           Prints commands to stdout
└── storage/
    ├── sqlite.py         Local offline-first buffer (aiosqlite)
    └── supabase_sync.py  Background pusher to cloud
```

## Next steps

- [ ] Fill Gemini/Supabase keys in `.env`
- [ ] Grant Terminal / iTerm camera, mic, screen-recording, accessibility in System Settings
- [ ] Flash the ESP32 firmware under `../firmware/`
- [ ] Wire `cmd+shift+space` hotkey to emit a `HOTKEY` event (TODO)
