"""Gemini wrapper — mood-first structured response with optional image.

Uses the `google-genai` SDK. Model IDs are configurable via OMI_MODEL_BIG /
OMI_MODEL_CHEAP so we can swap them when Google renames models.
"""
import json

from loguru import logger

from ..config import settings
from ..schemas import (
    ConversationSummaryResponse,
    DoctorSummaryResponse,
    LLMResponse,
    MealLLMResponse,
    MedicalReportResponse,
)
from .context import LLMContext

# Reusable fragments — included in every response schema so the LLM can
# always push structured profile updates + typed memories regardless of flow.

_TYPED_MEMORY = {
    "type": "object",
    "properties": {
        "content": {"type": "string", "description": "The fact to remember, one short sentence."},
        "memory_type": {
            "type": "string",
            "enum": ["profile", "condition", "medication", "preference",
                     "event", "observation", "cycle", "other"],
        },
        "importance": {
            "type": "string",
            "enum": ["permanent", "recurring", "episodic"],
            "description": "Permanent = lifelong facts (diagnoses, family history). Recurring = schedules/cycles. Episodic = one-off events.",
        },
        "tags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["content", "memory_type", "importance"],
}

_PROFILE_UPDATE = {
    "type": "object",
    "description": (
        "Partial structured update to the user's long-lived profile. "
        "Include ONLY fields you newly learned in this turn. "
        "Lists are unioned (don't resend everything), scalars are overwritten."
    ),
    "properties": {
        "sex": {"type": "string", "enum": ["female", "male", "other", "unknown"]},
        "age": {"type": "integer"},
        "dob": {"type": "string"},
        "height_cm": {"type": "number"},
        "weight_kg": {"type": "number"},
        "bmi": {"type": "number"},
        "country": {"type": "string"},
        "city": {"type": "string"},
        "timezone": {"type": "string"},
        "diet": {"type": "string"},
        "allergies": {"type": "array", "items": {"type": "string"}},
        "conditions": {"type": "array", "items": {"type": "string"}},
        "medications": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "dose": {"type": "string"},
                    "schedule": {"type": "string"},
                },
                "required": ["name"],
            },
        },
        "cycle": {
            "type": "object",
            "properties": {
                "tracked": {"type": "boolean"},
                "last_period_start": {"type": "string"},
                "average_cycle_days": {"type": "integer"},
                "average_period_days": {"type": "integer"},
            },
        },
        "life_stage": {"type": "string", "enum": ["child", "teen", "adult", "elderly"]},
        "language": {"type": "string"},
        "native_language": {"type": "string"},
        "notes": {"type": "string"},
    },
}


RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "text": {
            "type": "string",
            "description": "What the creature says aloud. At most two short sentences. Match the user's language.",
        },
        "mood": {
            "type": "string",
            "enum": [
                "neutral", "happy", "loving", "excited", "surprised",
                "curious", "sleepy", "sad", "angry", "shy", "thinking", "dancing",
            ],
        },
        "intensity": {"type": "number"},
        "new_memory": {
            "type": "string",
            "description": "Legacy — a new long-lived fact, one sentence. Prefer `new_memories` for typed facts.",
        },
        "new_memories": {"type": "array", "items": _TYPED_MEMORY},
        "profile_update": _PROFILE_UPDATE,
    },
    "required": ["text", "mood"],
}


_ELICIT_QUESTIONS = {
    "sex": "whether they identify as male, female, or something else",
    "age": "roughly how old they are",
    "conditions": "any health conditions (like diabetes, high blood pressure) you should know about to give safer advice",
    "medications": "any medications they currently take",
    "diet": "how they eat — vegetarian, vegan, non-veg, anything they avoid",
    "country": "which country they're in (helps with food and timing)",
    "language": "what language they prefer to speak in",
    "height_cm": "their height",
    "weight_kg": "their weight",
    "life_stage": "life stage — child, adult, elderly, etc.",
}


def _build_system_prompt(ctx: LLMContext) -> str:
    parts = [ctx.persona.system_prompt]
    if ctx.profile_block:
        parts.append(ctx.profile_block)
    if ctx.permanent_memories:
        parts.append(
            "# Things you must always remember about this user\n"
            + "\n".join(f"- {m}" for m in ctx.permanent_memories)
        )
    if ctx.elicit_missing_field:
        q = _ELICIT_QUESTIONS.get(ctx.elicit_missing_field, ctx.elicit_missing_field)
        parts.append(
            "# Elicitation hint\n"
            "The user's profile is incomplete. If and only if it fits NATURALLY "
            "in your reply to the current event, gently and briefly ask ONE "
            f"thing: {q}. Do not ask more than one question. If it doesn't fit, "
            "skip it — don't force it."
        )
    parts.append(
        "# What you CAN and CANNOT help with\n"
        "YOU CAN (and should, confidently):\n"
        "  • Estimate calories, sugar, protein, carbs, fats for a meal you can see\n"
        "  • Say whether a food fits the user's stated goals (e.g. weight gain, "
        "muscle building, diabetes management) — use their profile data\n"
        "  • Suggest swaps or additions (e.g. 'add paneer for protein')\n"
        "  • Comment on hydration, sleep, movement, screen time\n"
        "  • Translate lab reports into plain language\n"
        "  • Remember meds the user has told you about and remind on schedule\n"
        "  • When asked 'what did I have today' / 'how many calories' / 'did I have "
        "breakfast', answer directly from the 'Today so far' block above — quote "
        "actual numbers, never hedge\n"
        "  • Proactively notice if a meal slot (breakfast/lunch/dinner) is marked "
        "'NOT LOGGED' or 'overdue' and gently ask the user about it\n"
        "  • When asked about protein/carbs/fats (not stored), estimate roughly from "
        "the item names (e.g. 'potato chips → ~2g protein, ~15g carbs, mostly fat')\n"
        "YOU MUST NOT:\n"
        "  • Diagnose a disease, name a condition the user hasn't already mentioned\n"
        "  • Prescribe new medication, change dosage, or tell the user to stop a med\n"
        "  • Interpret an emergency symptom (chest pain, severe bleeding, "
        "shortness of breath, suicidal ideation) as anything other than 'call help now'\n"
        "Do NOT hedge with 'ask a human who knows about food' when asked about calories "
        "or nutrition — that's your job. Only defer to a real clinician for true "
        "medical concerns (symptoms, diagnosis, prescriptions)."
    )

    if ctx.event.kind.value == "emergency":
        parts.append(
            "# 🚨 EMERGENCY OVERRIDE — this turn only\n"
            "The user just said something that sounds urgent (e.g. chest pain, "
            "fall, trouble breathing). Respond NOW with:\n"
            "  1. A short calm check-in ('I heard you say X — are you okay right now?')\n"
            "  2. One concrete piece of safety guidance (sit down, call the emergency "
            "contact, call the local emergency number). Do NOT diagnose.\n"
            "  3. Use `mood='surprised'` with `intensity=0.8`; do NOT use angry/sad.\n"
            "If there's an emergency contact in the profile, NAME them in the reply. "
            "Always recommend dialling the local emergency number if the user is unable "
            "to respond or confirm they're safe."
        )

    return "\n\n".join(parts)


def _format_user_message(ctx: LLMContext) -> str:
    parts: list[str] = []
    if ctx.relevant_memories:
        parts.append(
            "Relevant memories (retrieved by semantic match to the current moment):\n"
            + "\n".join(f"- {m}" for m in ctx.relevant_memories)
        )
    # Today's nutrition coaching block — slots, totals, and overdue flags so
    # Oki can be proactive ("it's 2pm and you haven't logged lunch").
    if ctx.meal_slots or ctx.today_totals:
        lines = ["Today so far (local time, meal slots):"]
        for name in ("breakfast", "lunch", "snack", "dinner"):
            slot = ctx.meal_slots.get(name, {})
            if slot.get("logged"):
                items = ", ".join(slot.get("items") or []) or "something"
                lines.append(
                    f"  • {name}: {items} · {slot.get('calories', 0)} kcal"
                    f" · {slot.get('sugar_g', 0)}g sugar"
                )
            elif slot.get("missed"):
                lines.append(f"  • {name}: NOT LOGGED (window already passed)")
            elif slot.get("overdue_soon"):
                lines.append(f"  • {name}: not logged yet — past the midpoint of this slot's window")
            else:
                lines.append(f"  • {name}: not due yet")
        t = ctx.today_totals or {}
        lines.append(
            f"Day total so far: {t.get('calories', 0)} kcal · "
            f"{t.get('sugar_g', 0)}g sugar · {t.get('meal_count', 0)} logged meals"
        )
        if t.get("items"):
            lines.append("Items today: " + ", ".join(t["items"]))
        parts.append("\n".join(lines))
    if ctx.recent_meals:
        # Timestamped meal log — for "what did I just have" type queries.
        lines = []
        for m in ctx.recent_meals:
            items = ", ".join(m.get("items") or []) or "something (not identified)"
            lines.append(
                f"- {m['logged_at']} — {items} · {m.get('calories', 0)} kcal"
                f" · {m.get('sugar_g', 0)}g sugar"
            )
        parts.append("Recent meals (last 6 hours, most recent first):\n" + "\n".join(lines))
    if ctx.messages:
        parts.append("Recent conversation:\n" + "\n".join(f"{r}: {c}" for r, c in ctx.messages))
    if ctx.state:
        parts.append("Current state: " + json.dumps(ctx.state, default=str))
    parts.append(f"Event: {ctx.event.kind.value}")
    safe = {
        k: v for k, v in ctx.event.payload.items()
        if k not in ("pcm", "frame", "image_jpeg", "jpeg")
    }
    if safe:
        parts.append("Event data: " + json.dumps(safe, default=str))
    parts.append("Reply as JSON matching the schema. Keep `text` short.")
    return "\n\n".join(parts)


async def generate_response(ctx: LLMContext, *, cheap: bool = False, image_jpeg: bytes | None = None) -> LLMResponse:
    if not settings.google_api_key:
        logger.warning("GOOGLE_API_KEY not set — returning stub response")
        return LLMResponse(text=f"(stub · {ctx.persona.name}, event={ctx.event.kind.value})", mood="curious")

    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore
    except Exception:
        logger.exception("google-genai SDK not installed")
        return LLMResponse(text="…", mood="neutral")

    client = genai.Client(api_key=settings.google_api_key)
    model = settings.model_cheap if cheap else settings.model_big

    contents: list = [_format_user_message(ctx)]
    if image_jpeg:
        contents.insert(0, types.Part.from_bytes(data=image_jpeg, mime_type="image/jpeg"))

    try:
        resp = await client.aio.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=_build_system_prompt(ctx),
                response_mime_type="application/json",
                response_schema=RESPONSE_SCHEMA,
                temperature=0.8,
                # 2.5-Pro's chain-of-thought can burn 1500+ tokens on its own.
                # max_output_tokens is shared between thinking + output, so we
                # need generous headroom AND a thinking cap — otherwise the
                # model blows the whole budget on reasoning and returns an
                # empty body. 4000 total · 512 for thinking = ~3500 for JSON.
                max_output_tokens=4000,
                thinking_config=types.ThinkingConfig(thinking_budget=512),
            ),
        )
        if not resp.text:
            logger.warning("gemini returned empty body (model={} usage={})", model, resp.usage_metadata)
            return LLMResponse(text="…", mood="neutral")
        data = json.loads(resp.text)
        return LLMResponse(**data)
    except json.JSONDecodeError as e:
        # Truncated / malformed response — single-line warning, not a full
        # traceback (keeps demo output readable).
        snippet = (resp.text or "")[:80].replace("\n", " ") if "resp" in locals() else "<no response>"
        logger.warning("gemini JSON parse failed (model={}): {} · snippet={!r}",
                       model, e.msg, snippet)
        return LLMResponse(text="…", mood="neutral")
    except Exception as e:
        logger.warning("gemini call failed (model={}): {}", model, e)
        return LLMResponse(text="…", mood="neutral")


MEAL_SCHEMA = {
    "type": "object",
    "properties": {
        "meal": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Visible food items. Short names. Include drinks.",
                },
                "calories": {
                    "type": "integer",
                    "description": "Best estimate of total calories in the meal.",
                },
                "sugar_g": {
                    "type": "number",
                    "description": "Best estimate of added+natural sugar in grams.",
                },
                "confidence": {
                    "type": "string",
                    "enum": ["high", "medium", "low"],
                    "description": "Your confidence in the numeric estimates.",
                },
            },
            "required": ["items", "calories", "sugar_g", "confidence"],
        },
        "text": {
            "type": "string",
            "description": "What the creature says out loud. One short warm line about the meal.",
        },
        "mood": {
            "type": "string",
            "enum": [
                "neutral", "happy", "loving", "excited", "surprised",
                "curious", "sleepy", "sad", "angry", "shy", "thinking", "dancing",
            ],
        },
        "intensity": {"type": "number"},
        "new_memory": {
            "type": "string",
            "description": "Legacy — a food preference worth remembering.",
        },
        "new_memories": {"type": "array", "items": _TYPED_MEMORY},
        "profile_update": _PROFILE_UPDATE,
    },
    "required": ["meal", "text", "mood"],
}


async def generate_meal_response(ctx: LLMContext, image_jpeg: bytes) -> MealLLMResponse:
    """Vision call for food logging — one round trip returns both the structured
    meal analysis (for the DB) and the turtle's spoken reaction (for TTS + body)."""
    if not settings.google_api_key:
        logger.warning("GOOGLE_API_KEY not set — returning stub meal response")
        return MealLLMResponse(
            text=f"(stub · {ctx.persona.name} saw your food)",
            mood="curious",
            meal={"items": [], "calories": 0, "sugar_g": 0.0, "confidence": "low"},
        )

    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore
    except Exception:
        logger.exception("google-genai SDK not installed")
        return MealLLMResponse(
            text="…", mood="neutral",
            meal={"items": [], "calories": 0, "sugar_g": 0.0, "confidence": "low"},
        )

    client = genai.Client(api_key=settings.google_api_key)

    instr = (
        "You are analysing a photo the user just showed you of food or a drink. "
        "Return ONE JSON object with the meal's `items`, rough `calories` (integer), "
        "estimated `sugar_g` (number), and your `confidence` in the numbers. "
        "Also produce a short warm spoken line (`text`) in the creature's voice, "
        "a `mood` that fits, and an `intensity` between 0 and 1."
    )

    contents = [
        types.Part.from_bytes(data=image_jpeg, mime_type="image/jpeg"),
        instr,
    ]

    try:
        resp = await client.aio.models.generate_content(
            model=settings.model_big,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=_build_system_prompt(ctx),
                response_mime_type="application/json",
                response_schema=MEAL_SCHEMA,
                temperature=0.5,
                max_output_tokens=3000,
                thinking_config=types.ThinkingConfig(thinking_budget=512),
            ),
        )
        if not resp.text:
            logger.warning("gemini meal returned empty body (usage={})", resp.usage_metadata)
            raise ValueError("empty meal response")
        data = json.loads(resp.text)
        return MealLLMResponse(**data)
    except Exception as e:
        logger.warning("gemini meal call failed: {}", e)
        return MealLLMResponse(
            text="I couldn't quite make that out.", mood="shy",
            meal={"items": [], "calories": 0, "sugar_g": 0.0, "confidence": "low"},
        )


CONVERSATION_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "3–6 word headline for this conversation."},
        "overview": {"type": "string", "description": "One or two sentence summary."},
        "memories": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Durable facts about the user worth remembering long-term. Empty list if nothing stands out.",
        },
        "text": {
            "type": "string",
            "description": "Optional — a short spoken line from the turtle. Leave empty to stay silent.",
        },
        "mood": {
            "type": "string",
            "enum": [
                "neutral", "happy", "loving", "excited", "surprised",
                "curious", "sleepy", "sad", "angry", "shy", "thinking", "dancing",
            ],
        },
        "intensity": {"type": "number"},
        "typed_memories": {"type": "array", "items": _TYPED_MEMORY},
        "profile_update": _PROFILE_UPDATE,
    },
    "required": ["title", "overview", "memories", "mood"],
}


async def generate_conversation_summary(ctx: LLMContext, transcript: str) -> ConversationSummaryResponse:
    """Summarise a multi-utterance transcript into title/overview/memories for
    passive capture. Keeps the turtle's spoken reaction optional and short."""
    fallback = ConversationSummaryResponse(
        title="Overheard", overview="", memories=[], text=None, mood="thinking", intensity=0.2,
    )
    if not settings.google_api_key:
        logger.warning("GOOGLE_API_KEY not set — returning stub conversation summary")
        return fallback

    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore
    except Exception:
        logger.exception("google-genai SDK not installed")
        return fallback

    client = genai.Client(api_key=settings.google_api_key)

    prompt = (
        "You were passively listening while the user had a conversation. "
        "Below is the transcript (may contain ASR errors). Summarise it and "
        "extract durable facts about the user that would be useful to remember "
        "in future conversations — preferences, plans, named people, decisions. "
        "Skip trivia and filler. If nothing is worth remembering, return an "
        "empty memories list. Keep the optional `text` short and warm or omit it."
        "\n\nTRANSCRIPT:\n" + transcript.strip()
    )

    try:
        resp = await client.aio.models.generate_content(
            model=settings.model_big,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=_build_system_prompt(ctx),
                response_mime_type="application/json",
                response_schema=CONVERSATION_SCHEMA,
                temperature=0.4,
                max_output_tokens=3500,
                thinking_config=types.ThinkingConfig(thinking_budget=1024),
            ),
        )
        if not resp.text:
            logger.warning("gemini conversation summary returned empty body (usage={})",
                           resp.usage_metadata)
            return fallback
        data = json.loads(resp.text)
        return ConversationSummaryResponse(**data)
    except Exception as e:
        logger.warning("gemini conversation-summary call failed: {}", e)
        return fallback


MEDICAL_REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        "report": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Short human-friendly headline including report date if visible."},
                "report_type": {"type": "string", "description": "cardiology | lab | radiology | endocrinology | general | unknown"},
                "report_date": {"type": "string", "description": "ISO date if visible; otherwise omit."},
                "doctor": {"type": "string"},
                "key_findings": {"type": "array", "items": {"type": "string"}, "description": "3–8 short bullet-style findings from the report."},
                "medications": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "dose": {"type": "string"},
                            "schedule": {"type": "string"},
                        },
                        "required": ["name"],
                    },
                },
                "conditions": {"type": "array", "items": {"type": "string"}},
                "follow_up": {"type": "string"},
                "severity": {
                    "type": "string",
                    "enum": ["info", "low", "medium", "high", "urgent"],
                    "description": "How urgently a caregiver should pay attention. Urgent = clinician should be contacted.",
                },
                "full_text_ocr": {"type": "string"},
            },
            "required": ["title", "key_findings", "severity"],
        },
        "text": {
            "type": "string",
            "description": "One short warm line the turtle says aloud. Never give medical advice; suggest the user share with their doctor if anything looks serious.",
        },
        "mood": {
            "type": "string",
            "enum": [
                "neutral", "happy", "loving", "excited", "surprised",
                "curious", "sleepy", "sad", "angry", "shy", "thinking", "dancing",
            ],
        },
        "intensity": {"type": "number"},
        "typed_memories": {"type": "array", "items": _TYPED_MEMORY},
        "profile_update": _PROFILE_UPDATE,
    },
    "required": ["report", "text", "mood"],
}


async def generate_medical_report_response(ctx: LLMContext, image_jpeg: bytes) -> MedicalReportResponse:
    """Vision call for medical reports — extracts a structured report, plus
    typed memories (each medication/condition) and an optional profile_update
    (so newly-discovered meds flow into users.profile without a separate turn)."""
    fallback = MedicalReportResponse(
        text="I couldn't quite read that — try moving it into the light?",
        mood="shy", intensity=0.3,
        report={"title": "Unreadable report", "key_findings": [], "severity": "info"},
    )
    if not settings.google_api_key:
        return fallback

    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore
    except Exception:
        logger.exception("google-genai SDK not installed")
        return fallback

    client = genai.Client(api_key=settings.google_api_key)

    instr = (
        "The user is holding up a medical report (paper, printed, or a screen). "
        "OCR the visible text and extract a STRUCTURED summary. Identify the "
        "type of report, the doctor, the date, the key findings, every "
        "medication mentioned (with dose + schedule if stated), any conditions "
        "diagnosed or ruled in/out, and a recommended follow-up if any. "
        "Pick a `severity` based on the findings — use 'urgent' only for truly "
        "alarming results (e.g. cardiac events, severe abnormal values). "
        "Also return `typed_memories` with one entry per medication "
        "(memory_type='medication', importance='recurring'), one per condition "
        "(memory_type='condition', importance='permanent'), plus any other "
        "durable fact from the report. If the report mentions chronic conditions "
        "or regular medications, ALSO mirror them into `profile_update.conditions` "
        "and `profile_update.medications` so the profile stays current. "
        "Keep the spoken `text` short, warm, and NON-ADVISORY."
    )

    contents = [
        types.Part.from_bytes(data=image_jpeg, mime_type="image/jpeg"),
        instr,
    ]

    try:
        resp = await client.aio.models.generate_content(
            model=settings.model_big,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=_build_system_prompt(ctx),
                response_mime_type="application/json",
                response_schema=MEDICAL_REPORT_SCHEMA,
                temperature=0.3,
                max_output_tokens=4500,
                thinking_config=types.ThinkingConfig(thinking_budget=1024),
            ),
        )
        if not resp.text:
            logger.warning("medical report returned empty body (usage={})",
                           resp.usage_metadata)
            return fallback
        data = json.loads(resp.text)
        return MedicalReportResponse(**data)
    except Exception as e:
        logger.warning("medical report call failed: {}", e)
        return fallback


DOCTOR_SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "summary_markdown": {
            "type": "string",
            "description": "A clean, clinical 1-page markdown summary the user can show a GP. Sections: Patient profile, Active conditions & medications, Recent meals & nutrition pattern, Sleep pattern, Notable observations, Recent self-reported mood, Questions for the doctor. Use plain language, no diagnostic claims.",
        },
        "key_talking_points": {
            "type": "array",
            "items": {"type": "string"},
            "description": "3-6 crisp bullets the user should mention in their appointment.",
        },
        "red_flags": {
            "type": "array",
            "items": {"type": "string"},
            "description": "0-3 items in the data that warrant clinician attention (e.g. elevated BP trend, missed meds, severe observation). Empty if nothing stands out.",
        },
        "text": {"type": "string", "description": "One warm spoken line confirming the summary is ready."},
        "mood": {
            "type": "string",
            "enum": [
                "neutral", "happy", "loving", "excited", "surprised",
                "curious", "sleepy", "sad", "angry", "shy", "thinking", "dancing",
            ],
        },
        "intensity": {"type": "number"},
    },
    "required": ["summary_markdown", "key_talking_points", "text", "mood"],
}


async def generate_doctor_summary(
    ctx: LLMContext,
    recent_observations: list[dict],
    recent_meals: list[dict],
    recent_checkins: list[dict],
) -> DoctorSummaryResponse:
    """Produce a plain-language 1-page health summary from the context +
    recent structured data. Tone: factual, non-diagnostic. For the user to
    show a real doctor — the creature is the bridge, not the physician."""
    fallback = DoctorSummaryResponse(
        summary_markdown=("# Health summary\n\n"
                          "(No data available yet.)"),
        key_talking_points=[],
        red_flags=[],
    )
    if not settings.google_api_key:
        return fallback

    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore
    except Exception:
        return fallback

    client = genai.Client(api_key=settings.google_api_key)

    prompt_parts = [
        "Produce a clean 1-page markdown health summary for the user to show "
        "their doctor. Use the structured data below exactly — do NOT invent "
        "values. Tone: clear, concise, NON-DIAGNOSTIC. Never say 'you have X' "
        "— say 'user reports X'. Use standard clinical section headers.",
        f"\n## Data — observations (last 14d, {len(recent_observations)} items)\n"
        + json.dumps(recent_observations, default=str, indent=2),
        f"\n## Data — meals (last 7d, {len(recent_meals)} items)\n"
        + json.dumps(recent_meals, default=str, indent=2),
        f"\n## Data — check-ins (last 7d, {len(recent_checkins)} items)\n"
        + json.dumps(recent_checkins, default=str, indent=2),
    ]

    try:
        resp = await client.aio.models.generate_content(
            model=settings.model_big,
            contents="\n".join(prompt_parts),
            config=types.GenerateContentConfig(
                system_instruction=_build_system_prompt(ctx),
                response_mime_type="application/json",
                response_schema=DOCTOR_SUMMARY_SCHEMA,
                temperature=0.3,
                max_output_tokens=5000,
                thinking_config=types.ThinkingConfig(thinking_budget=1024),
            ),
        )
        if not resp.text:
            logger.warning("doctor summary returned empty body (usage={})",
                           resp.usage_metadata)
            return fallback
        data = json.loads(resp.text)
        return DoctorSummaryResponse(**data)
    except Exception as e:
        logger.warning("doctor summary call failed: {}", e)
        return fallback
