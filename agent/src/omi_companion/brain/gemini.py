"""Gemini 3.1 wrapper — returns a structured LLMResponse.

Uses the google-genai SDK. Model IDs can be overridden via env if Google renames
them. The system prompt comes from personas; the user message is assembled from
the event + memories + recent messages.
"""
import json

from loguru import logger

from ..config import settings
from ..schemas import LLMResponse
from .context import LLMContext

BIG_MODEL = "gemini-3.1-pro"
CHEAP_MODEL = "gemini-3.1-flash"

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "text": {"type": "string", "description": "Spoken reply, ≤2 sentences"},
        "eye": {"type": "string", "enum": ["neutral", "happy", "sad", "sleepy", "curious", "surprised"]},
        "wave": {"type": "boolean"},
        "new_memory": {"type": "string", "description": "Optional new fact to remember about the user"},
    },
    "required": ["text", "eye", "wave"],
}


def _format_user_message(ctx: LLMContext) -> str:
    parts: list[str] = []
    if ctx.memories:
        parts.append("What you remember about them:\n" + "\n".join(f"- {m}" for m in ctx.memories))
    if ctx.messages:
        convo = "\n".join(f"{r}: {c}" for r, c in ctx.messages)
        parts.append("Recent conversation:\n" + convo)
    parts.append(f"Current event: {ctx.event.kind.value}")
    if ctx.event.payload:
        safe = {k: v for k, v in ctx.event.payload.items() if k not in ("pcm", "frame")}
        if safe:
            parts.append("Event data: " + json.dumps(safe, default=str))
    return "\n\n".join(parts)


async def generate_response(ctx: LLMContext, cheap: bool = False) -> LLMResponse:
    if not settings.google_api_key:
        logger.warning("GOOGLE_API_KEY not set — returning stub response")
        return LLMResponse(text=f"({ctx.persona.name} would speak here)", eye="curious", wave=False)

    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore
    except Exception:
        logger.exception("google-genai SDK not installed")
        return LLMResponse(text="…", eye="neutral")

    client = genai.Client(api_key=settings.google_api_key)
    model = CHEAP_MODEL if cheap else BIG_MODEL

    try:
        resp = await client.aio.models.generate_content(
            model=model,
            config=types.GenerateContentConfig(
                system_instruction=ctx.persona.system_prompt,
                response_mime_type="application/json",
                response_schema=RESPONSE_SCHEMA,
                temperature=0.8,
                max_output_tokens=200,
            ),
            contents=_format_user_message(ctx),
        )
        data = json.loads(resp.text)
        return LLMResponse(**data)
    except Exception:
        logger.exception("gemini call failed")
        return LLMResponse(text="…", eye="neutral")
