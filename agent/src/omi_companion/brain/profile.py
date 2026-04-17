"""User profile — the always-in-context block of who the user is.

Source of truth: `public.users.profile` JSONB in Supabase. The Mac agent reads
+ merges updates there directly. No local cache (profile changes rarely and
the read is cheap; consistency beats speed here).

Shape (all fields optional — completeness improves over time as the user shares):

    {
      "sex": "female" | "male" | "other" | "unknown",
      "age": 34,
      "dob": "1992-03-15",
      "height_cm": 165,
      "weight_kg": 62,
      "bmi": 22.8,
      "country": "India",
      "city": "Mumbai",
      "timezone": "Asia/Kolkata",
      "diet": "vegetarian" | "vegan" | "omnivore" | "pescatarian" | "halal" | "kosher",
      "allergies": ["peanuts"],
      "conditions": ["type 2 diabetes", "high cholesterol"],
      "medications": [{"name":"metformin","dose":"500mg","schedule":"bid"}],
      "cycle": {"tracked": true, "last_period_start": "2026-03-28",
                "average_cycle_days": 28, "average_period_days": 5},
      "life_stage": "adult" | "child" | "teen" | "elderly",
      "language": "en",
      "native_language": "hi",
      "emergency_contact": "...",
      "notes": "free-form turtle-level observations that don't fit elsewhere"
    }
"""
from __future__ import annotations

import asyncio
import copy
from typing import Any

from loguru import logger

from ..config import settings

# Fields we use to score completeness — weighted by how much they matter for
# safe, useful health responses.
_COMPLETENESS_WEIGHTS = {
    "sex": 0.15,
    "age": 0.15,
    "conditions": 0.20,   # the biggest single lever for health-appropriate advice
    "medications": 0.15,
    "diet": 0.10,
    "country": 0.05,
    "language": 0.05,
    "height_cm": 0.05,
    "weight_kg": 0.05,
    "life_stage": 0.05,
}

_client = None


def _get_client():
    global _client
    if _client is not None:
        return _client
    if not (settings.supabase_url and settings.supabase_service_role_key):
        return None
    try:
        from supabase import create_client  # type: ignore
        _client = create_client(settings.supabase_url, settings.supabase_service_role_key)
        return _client
    except Exception:
        logger.exception("supabase client init failed in profile module")
        return None


def _is_meaningful(v: Any) -> bool:
    if v is None:
        return False
    if isinstance(v, str) and not v.strip():
        return False
    if isinstance(v, (list, dict)) and len(v) == 0:
        return False
    return True


def completeness(profile: dict | None) -> float:
    if not profile:
        return 0.0
    score = 0.0
    for key, w in _COMPLETENESS_WEIGHTS.items():
        if _is_meaningful(profile.get(key)):
            score += w
    return min(1.0, score)


def missing_fields(profile: dict | None) -> list[str]:
    """Fields we don't yet have that would meaningfully improve the profile."""
    profile = profile or {}
    return [k for k in _COMPLETENESS_WEIGHTS.keys() if not _is_meaningful(profile.get(k))]


async def load_profile(user_id: str) -> dict:
    client = _get_client()
    if client is None:
        return {}
    try:
        res = await asyncio.to_thread(
            lambda: client.table("users").select("profile").eq("id", user_id).limit(1).execute()
        )
        data = res.data or []
        if not data:
            return {}
        return data[0].get("profile") or {}
    except Exception:
        logger.exception("load_profile failed")
        return {}


def _merge(old: dict, new: dict) -> dict:
    """Deep-merge new into old.
      • scalars → new overwrites if truthy
      • lists   → union (deduped) unless new wraps a {"replace": [...]} sentinel
      • dicts   → recurse
    """
    out = copy.deepcopy(old) if old else {}
    for k, v in (new or {}).items():
        if v is None:
            continue
        if isinstance(v, dict) and "replace" in v and isinstance(v["replace"], list):
            out[k] = v["replace"]
            continue
        existing = out.get(k)
        if isinstance(existing, list) and isinstance(v, list):
            # Union by JSON-serialisability — dicts matched by (name) key if present.
            seen = set()
            merged = []
            for item in (existing + v):
                key = item.get("name") if isinstance(item, dict) else str(item)
                if key in seen:
                    continue
                seen.add(key)
                merged.append(item)
            out[k] = merged
        elif isinstance(existing, dict) and isinstance(v, dict):
            out[k] = _merge(existing, v)
        else:
            if _is_meaningful(v):
                out[k] = v
    return out


async def merge_profile(user_id: str, update: dict) -> dict:
    """Read-merge-write the user's profile. Returns the new profile."""
    if not update:
        return await load_profile(user_id)
    client = _get_client()
    if client is None:
        return {}
    try:
        current = await load_profile(user_id)
        merged = _merge(current, update)
        await asyncio.to_thread(
            lambda: client.table("users").update({"profile": merged}).eq("id", user_id).execute()
        )
        logger.info("profile updated · +{} keys (completeness={:.0%})",
                    len(update), completeness(merged))
        return merged
    except Exception:
        logger.exception("merge_profile failed")
        return {}


def render_profile_block(profile: dict | None) -> str:
    """One-shot markdown block suitable for dropping into a system prompt.

    Returns empty string if profile is empty, so the caller can skip adding a
    section header for new users.
    """
    if not profile:
        return ""

    lines: list[str] = ["# About the user"]

    sex = profile.get("sex")
    age = profile.get("age")
    if sex or age:
        bits = []
        if age:
            bits.append(f"{age}-year-old")
        if sex and sex not in ("unknown",):
            bits.append(sex)
        lines.append(f"- {' '.join(bits)}" if bits else "- (age/sex unknown)")

    loc = ", ".join(x for x in [profile.get("city"), profile.get("country")] if x)
    if loc:
        tz = profile.get("timezone")
        lines.append(f"- Location: {loc}" + (f" ({tz})" if tz else ""))

    if profile.get("diet"):
        diet = profile["diet"]
        allergies = profile.get("allergies") or []
        if allergies:
            lines.append(f"- Diet: {diet}; allergies: {', '.join(allergies)}")
        else:
            lines.append(f"- Diet: {diet}")

    for key in ("height_cm", "weight_kg", "bmi"):
        v = profile.get(key)
        if v:
            label = {"height_cm": "Height", "weight_kg": "Weight", "bmi": "BMI"}[key]
            unit = {"height_cm": " cm", "weight_kg": " kg", "bmi": ""}[key]
            lines.append(f"- {label}: {v}{unit}")

    conds = profile.get("conditions") or []
    if conds:
        lines.append("- Known conditions: " + ", ".join(conds))

    meds = profile.get("medications") or []
    if meds:
        pretty = []
        for m in meds:
            if isinstance(m, dict):
                p = m.get("name", "")
                if m.get("dose"):
                    p += f" {m['dose']}"
                if m.get("schedule"):
                    p += f" ({m['schedule']})"
                pretty.append(p.strip())
            else:
                pretty.append(str(m))
        lines.append("- Current medications: " + "; ".join(pretty))

    cycle = profile.get("cycle") or {}
    if cycle.get("tracked"):
        last = cycle.get("last_period_start")
        avg = cycle.get("average_cycle_days")
        if last or avg:
            parts = []
            if last:
                parts.append(f"last period {last}")
            if avg:
                parts.append(f"~{avg}-day cycle")
            lines.append("- Menstrual cycle: " + ", ".join(parts))

    lang = profile.get("language") or profile.get("native_language")
    if lang:
        native = profile.get("native_language")
        if native and native != profile.get("language"):
            lines.append(f"- Language: speaks {profile.get('language', native)}; native {native}")
        else:
            lines.append(f"- Language: {lang}")

    life = profile.get("life_stage")
    if life:
        lines.append(f"- Life stage: {life}")

    notes = profile.get("notes")
    if notes:
        lines.append(f"- Notes: {notes}")

    return "\n".join(lines)
