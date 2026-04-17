#!/usr/bin/env bash
# demo_setup.sh — one-command pre-flight before a live demo.
# Run from agent/:  ./demo_setup.sh
#
# What it does:
#   1. Verifies .env loads cleanly and all required keys are set
#   2. Pings Supabase (table read) and Gemini (tiny completion)
#   3. Pre-downloads faster-whisper small.en so the mic path is instant
#   4. Prints the hotkey map + an "all green" summary
#
# Exits non-zero on any blocker so a CI / pre-demo script can gate on it.

set -e
cd "$(dirname "$0")"

GREEN="\033[32m"; RED="\033[31m"; YELLOW="\033[33m"; RESET="\033[0m"
green()  { printf "${GREEN}✓${RESET}  %s\n" "$*"; }
red()    { printf "${RED}✗${RESET}  %s\n" "$*"; }
yellow() { printf "${YELLOW}•${RESET}  %s\n" "$*"; }

echo "▶ oki-doki · demo pre-flight"
echo

# --- .env ---------------------------------------------------------------
if [[ ! -f .env ]]; then
    red ".env missing — cp .env.example .env and fill in"
    exit 1
fi
set -a; . ./.env; set +a

for key in GOOGLE_API_KEY SUPABASE_URL SUPABASE_SERVICE_ROLE_KEY; do
    if [[ -z "${!key}" ]]; then
        red "$key not set in .env"
        exit 1
    fi
done
green ".env loaded · user=$OMI_USER_ID animal=$OMI_ANIMAL"

# --- Supabase + Gemini liveness checks + Whisper pre-download ----------
uv run python <<'PYEOF'
import asyncio, sys, time
from omi_companion.config import settings

async def main():
    ok = True

    # Supabase ping
    try:
        from supabase import create_client
        c = create_client(settings.supabase_url, settings.supabase_service_role_key)
        res = c.table("users").select("id,profile").eq("id", settings.user_id).execute()
        if not res.data:
            print("✗  dev user not present in Supabase — run scripts/seed_demo_data.py")
            ok = False
        else:
            comp = len(res.data[0].get("profile") or {})
            print(f"✓  Supabase reachable · user has {comp} profile keys")
    except Exception as e:
        print(f"✗  Supabase ping failed: {e}")
        ok = False

    # Gemini ping
    try:
        from omi_companion.brain.gemini import generate_response
        from omi_companion.brain.context import build_context
        from omi_companion.events import Event, EventKind
        t0 = time.time()
        ev = Event(kind=EventKind.TICK_15M, payload={"prewarm": True})
        ctx = await build_context(ev)
        resp = await generate_response(ctx, cheap=True)
        dt = time.time() - t0
        print(f"✓  Gemini reachable · {dt:.1f}s · mood={resp.mood}")
    except Exception as e:
        print(f"✗  Gemini ping failed: {e}")
        ok = False

    # Embedding ping
    try:
        from omi_companion.brain.embeddings import embed
        v = await embed("hello")
        if v and len(v) == 1536:
            print("✓  Gemini embeddings OK · 1536-d")
        else:
            print("✗  Gemini embeddings returned unexpected shape")
            ok = False
    except Exception as e:
        print(f"✗  embed failed: {e}")
        ok = False

    # Whisper pre-download (idempotent — downloads once, cached after)
    try:
        print("•  pre-loading Whisper small.en (first run may take ~60s)...")
        from omi_companion.speech.stt import _load_model
        t0 = time.time()
        _load_model()
        print(f"✓  Whisper loaded · {time.time() - t0:.1f}s")
    except Exception as e:
        print(f"•  Whisper preload skipped ({e}) — fine if you're not using voice")

    sys.exit(0 if ok else 2)

asyncio.run(main())
PYEOF

# --- Optional serial check -----------------------------------------------
if [[ -n "$OMI_SERIAL_PORT" ]]; then
    if [[ -e "$OMI_SERIAL_PORT" ]]; then
        green "serial port present · $OMI_SERIAL_PORT"
    else
        red "serial port NOT present · $OMI_SERIAL_PORT (unplug/replug the ESP32 or clear OMI_SERIAL_PORT)"
    fi
else
    yellow "no OMI_SERIAL_PORT set — agent will use MockHardware (fine for practice demos)"
fi

echo
green "ready. launch the agent with:  uv run python -m omi_companion"
echo
echo "hotkeys:"
echo "  ⌘⇧Space → general vision + chat"
echo "  ⌘⌃F     → meal logging"
echo "  ⌘⌃R     → medical report capture"
echo "  ⌘⌃D     → doctor summary (saves to /tmp/oki_doctor_summary.md + clipboard)"
echo
echo "live state:  watch -n1 'cat /tmp/oki_status.json | jq .'"
echo "log tail:    tail -f ~/Library/Logs/OkiDoki.log"
