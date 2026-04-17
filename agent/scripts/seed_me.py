"""Interactive seed — fill the profile with YOUR data for demo practice.

Asks you each profile field (skip with Enter); writes everything to Supabase
users.profile. Safe to re-run — merges with existing profile.

Run from agent/:
    uv run python scripts/seed_me.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

AGENT_SRC = Path(__file__).resolve().parents[1] / "src"
if AGENT_SRC.exists() and str(AGENT_SRC) not in sys.path:
    sys.path.insert(0, str(AGENT_SRC))

from omi_companion.brain import profile as profile_mod  # noqa: E402
from omi_companion.config import settings  # noqa: E402


def ask(prompt: str, default: str = "") -> str:
    hint = f" [{default}]" if default else ""
    out = input(f"  {prompt}{hint}: ").strip()
    return out or default


def ask_int(prompt: str, default: int | None = None) -> int | None:
    raw = ask(prompt, str(default) if default is not None else "")
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        print("    (not a number — skipped)")
        return default


def ask_float(prompt: str, default: float | None = None) -> float | None:
    raw = ask(prompt, str(default) if default is not None else "")
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        print("    (not a number — skipped)")
        return default


def ask_list(prompt: str) -> list[str]:
    raw = ask(prompt + " (comma-separated)")
    return [x.strip() for x in raw.split(",") if x.strip()] if raw else []


def ask_choice(prompt: str, options: list[str], default: str = "") -> str:
    opts = "/".join(options)
    raw = ask(f"{prompt} ({opts})", default)
    if raw and raw not in options:
        print(f"    (not one of {opts} — kept as-is)")
    return raw


def ask_meds() -> list[dict]:
    print("  medications (enter one at a time; blank name to stop)")
    out: list[dict] = []
    while True:
        name = ask("    • name")
        if not name:
            break
        dose = ask("      dose (e.g. 500mg)")
        sched = ask("      schedule (e.g. twice a day, at night, 9am)")
        out.append({k: v for k, v in {"name": name, "dose": dose, "schedule": sched}.items() if v})
    return out


async def main() -> None:
    print("\n=== seeding your personal profile ===")
    print("Leave any field blank to skip. You can re-run to add more later.\n")

    current = await profile_mod.load_profile(settings.user_id)
    if current:
        print("(you already have some profile data — new values will merge in)")
        for k, v in current.items():
            print(f"  · {k}: {v}")
        print()

    update: dict = {}

    name = ask("Your display name (e.g. Anshuman)", current.get("display_name", ""))
    if name:
        update["display_name"] = name

    sex = ask_choice("Sex", ["female", "male", "other", "unknown"], current.get("sex", ""))
    if sex:
        update["sex"] = sex

    age = ask_int("Age", current.get("age"))
    if age:
        update["age"] = age

    city = ask("City", current.get("city", ""))
    if city:
        update["city"] = city

    country = ask("Country", current.get("country", ""))
    if country:
        update["country"] = country

    tz = ask("Timezone (e.g. Asia/Kolkata)", current.get("timezone", "Asia/Kolkata"))
    if tz:
        update["timezone"] = tz

    height = ask_int("Height (cm)", current.get("height_cm"))
    if height:
        update["height_cm"] = height

    weight = ask_float("Weight (kg)", current.get("weight_kg"))
    if weight:
        update["weight_kg"] = weight

    if height and weight:
        bmi = round(weight / ((height / 100) ** 2), 1)
        update["bmi"] = bmi
        print(f"    (BMI computed: {bmi})")

    diet = ask_choice(
        "Diet",
        ["omnivore", "vegetarian", "vegan", "pescatarian", "halal", "kosher"],
        current.get("diet", ""),
    )
    if diet:
        update["diet"] = diet

    allergies = ask_list("Allergies")
    if allergies:
        update["allergies"] = allergies

    conditions = ask_list("Health conditions (e.g. type 2 diabetes, high cholesterol)")
    if conditions:
        update["conditions"] = conditions

    meds = ask_meds()
    if meds:
        update["medications"] = meds

    lang = ask("Preferred language code (e.g. en)", current.get("language", "en"))
    if lang:
        update["language"] = lang

    native = ask("Native language code (optional)", current.get("native_language", ""))
    if native:
        update["native_language"] = native

    life_stage = ask_choice(
        "Life stage",
        ["child", "teen", "adult", "elderly"],
        current.get("life_stage", "adult"),
    )
    if life_stage:
        update["life_stage"] = life_stage

    notes = ask("Free-form notes (anything you want Shelly to always remember)",
                current.get("notes", ""))
    if notes:
        update["notes"] = notes

    if not update:
        print("\n(no new data — profile unchanged)")
        return

    print("\n=== writing to profile ===")
    merged = await profile_mod.merge_profile(settings.user_id, update)
    comp = profile_mod.completeness(merged)
    print(f"profile updated · completeness now {comp:.0%}")
    print("keys present:", ", ".join(sorted(merged.keys())))

    print("\nnext:")
    print("  ./demo_setup.sh          # re-verify everything is green")
    print("  uv run python -m omi_companion     # start the agent")
    print("  press ⌘⇧Space and say 'what do you know about me?'")


if __name__ == "__main__":
    asyncio.run(main())
