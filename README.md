# Elites v1 — Desktop Companion Creature

A small animal creature (panda / turtle / … — pick one) that sits on top of your
laptop screen. Two servos for hands, a round LED screen for animated eyes, and
a Python daemon on your Mac that sees / hears / watches what you do and responds
through the laptop speaker.

Sold to parents and friends as a gift for loved ones — the parent/friend gets a
dashboard of the recipient's daily food, screen time, mood check-ins, and any
skin/bruise photos they ask the creature about.

## Monorepo layout

```
elites-summerhacks/
├── agent/            Python daemon — runs on the recipient's Mac
│   └── src/omi_companion/{perception, brain, speech, hardware, storage}
├── firmware/         ESP32 PlatformIO project — drives LED eyes + 2 servos
├── web/              Next.js 15 app — landing page + parent dashboard
├── shared/           Supabase SQL schema + RLS policies
└── resources/        Research (frontier ideas, Omi architecture, etc.)
```

## Phased plan

1. **Phase 0** — Supabase project + schema, ESP32 blinks hardcoded.
2. **Phase 1** — Hotkey → camera frame → Gemini 3.1 → TTS speaks → eyes animate. *Demo-able core.*
3. **Phase 2** — Passive sensors (screen time, HID idle, camera sampler), rule-based triggers.
4. **Phase 3** — Parent dashboard with meals / activity / check-ins.
5. **Phase 4** — Persona switcher, ElevenLabs voices, BLE instead of USB.

## Runtime model (borrowed from Omi)

Tiered AI — the LLM is **not** always running:

```
Tier 0  Always-on, free       CoreAudio, ScreenCaptureKit sampling, HID idle
Tier 1  On-device heuristics  Silero/WebRTC VAD, frame-diff, face detect, app→category
Tier 2  Streaming STT         Local faster-whisper (only when VAD fires)
Tier 3  Big LLM (Gemini 3.1)  Only on discrete triggers (hotkey, cron, rule-match)
```

See `agent/src/omi_companion/brain/scheduler.py` for the event-bus loop,
`rules.py` for the routing table, and `budget.py` for the per-hour rate limit.

## Getting started

```bash
# Agent
cd agent && uv sync && uv run python -m omi_companion

# Firmware (ESP32)
cd firmware && pio run -t upload

# Web
cd web && pnpm install && pnpm dev
```

Each sub-project has its own README.
