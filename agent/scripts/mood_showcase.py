"""Quick mood showcase for the monkey — cycles through the 6 most visually
distinct moods so you can verify all eye + arm animations on demo day.

Each mood plays for 5 s. Total runtime ~35 s.

Run from agent/:
    uv run python scripts/mood_showcase.py
"""
import asyncio
import sys
from pathlib import Path

AGENT_SRC = Path(__file__).resolve().parents[1] / "src"
if AGENT_SRC.exists() and str(AGENT_SRC) not in sys.path:
    sys.path.insert(0, str(AGENT_SRC))

from omi_companion.config import settings  # noqa: E402
from omi_companion.hardware.serial_link import SerialHardware  # noqa: E402


# 6 moods chosen for maximum eye-shape contrast + coverage of the heart icon
SHOWCASE = [
    ("neutral",   "baseline — round eyes with pupils, arms still"),
    ("happy",     "curved arc ^^ eyes, both arms wave up/down 2×"),
    ("loving",    "arc eyes + TINY HEART between them, gentle wave 3×"),
    ("surprised", "OVERSIZED eyes with tiny dot pupils, hard stretch"),
    ("sad",       "drooping half-eyes with a tear drop"),
    ("sleepy",    "thin horizontal slit eyes, arms still"),
]


async def main() -> None:
    port = settings.serial_port or "/dev/cu.usbserial-0001"
    hw = SerialHardware(port)
    await hw.connect()
    await asyncio.sleep(1)  # let the ESP32 settle post-connect

    print(f"\n=== cycling through {len(SHOWCASE)} moods · 5 s each ===\n")
    for i, (mood, cue) in enumerate(SHOWCASE, 1):
        print(f"  [{i}/{len(SHOWCASE)}]  → {mood:10}  ·  {cue}")
        await hw.send({"mood": mood, "intensity": 0.9})
        await asyncio.sleep(5)

    print("\n→ back to neutral (rest)")
    await hw.send({"mood": "neutral", "intensity": 0.5})
    await asyncio.sleep(1)
    await hw.close()
    print("\ndone — all eye shapes exercised!")


if __name__ == "__main__":
    asyncio.run(main())
