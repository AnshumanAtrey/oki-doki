"""Gemini wrapper — mood-first structured response with optional image.

Uses the `google-genai` SDK. Model IDs are configurable via OMI_MODEL_BIG /
OMI_MODEL_CHEAP so we can swap them when Google renames models.
"""
import json

from loguru import logger

from ..config import settings
from ..schemas import LLMResponse, MealLLMResponse
from .context import LLMContext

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
            "description": "Emotional state. Drives both eye shape and flipper motion on the device.",
        },
        "intensity": {
            "type": "number",
            "description": "0..1 — how strong the body language should be. Default 1.0. Use lower for gentle, higher for bold.",
        },
        "new_memory": {
            "type": "string",
            "description": "Optional — a new long-lived fact about the user worth remembering (one short sentence).",
        },
    },
    "required": ["text", "mood"],
}


def _format_user_message(ctx: LLMContext) -> str:
    parts: list[str] = []
    if ctx.memories:
        parts.append("What you remember about them:\n" + "\n".join(f"- {m}" for m in ctx.memories))
    if ctx.messages:
        parts.append("Recent conversation:\n" + "\n".join(f"{r}: {c}" for r, c in ctx.messages))
    if ctx.state:
        parts.append("Current state: " + json.dumps(ctx.state, default=str))
    parts.append(f"Event: {ctx.event.kind.value}")
    safe = {k: v for k, v in ctx.event.payload.items() if k not in ("pcm", "frame", "image_jpeg")}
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
                system_instruction=ctx.persona.system_prompt,
                response_mime_type="application/json",
                response_schema=RESPONSE_SCHEMA,
                temperature=0.8,
                # 2.5 models spend ~120-290 tokens on internal reasoning before
                # emitting the JSON body; leave generous headroom.
                max_output_tokens=800,
            ),
        )
        data = json.loads(resp.text)
        return LLMResponse(**data)
    except Exception:
        logger.exception("gemini call failed (model={})", model)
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
            "description": "Optional — a food preference or pattern worth remembering.",
        },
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
                system_instruction=ctx.persona.system_prompt,
                response_mime_type="application/json",
                response_schema=MEAL_SCHEMA,
                temperature=0.5,
                max_output_tokens=1000,
            ),
        )
        data = json.loads(resp.text)
        return MealLLMResponse(**data)
    except Exception:
        logger.exception("gemini meal call failed")
        return MealLLMResponse(
            text="I couldn't quite make that out.", mood="shy",
            meal={"items": [], "calories": 0, "sugar_g": 0.0, "confidence": "low"},
        )
