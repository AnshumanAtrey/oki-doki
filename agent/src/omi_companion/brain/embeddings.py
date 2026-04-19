"""Gemini text embeddings for memory semantic retrieval.

Model: `gemini-embedding-001` — 768-d / 1536-d / 3072-d (configurable via output
dimensionality). We use 1536 to match the Supabase `vector(1536)` column.

Embeddings are generated synchronously during save_memory (fire-and-forget in
async terms — we await, but the call is fast enough that blocking the
scheduler briefly is fine).
"""
from __future__ import annotations

import asyncio
from typing import Optional

from loguru import logger

from ..config import settings

EMBED_MODEL = "gemini-embedding-001"
EMBED_DIMS = 1536


async def embed(text: str) -> Optional[list[float]]:
    if not text or not text.strip():
        return None
    if not settings.google_api_key:
        return None
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore
    except Exception:
        logger.exception("google-genai SDK not installed")
        return None

    client = genai.Client(api_key=settings.google_api_key)
    try:
        resp = await client.aio.models.embed_content(
            model=EMBED_MODEL,
            contents=text,
            config=types.EmbedContentConfig(
                task_type="SEMANTIC_SIMILARITY",
                output_dimensionality=EMBED_DIMS,
            ),
        )
        # Response shape: resp.embeddings is a list of ContentEmbedding objects
        if resp.embeddings:
            return list(resp.embeddings[0].values)
    except Exception:
        logger.exception("embed call failed (model={})", EMBED_MODEL)
    return None


async def embed_batch(texts: list[str]) -> list[Optional[list[float]]]:
    """Lazy batcher — runs sequentially. Gemini's embed supports batches but
    at our current scale (1-N per minute) sequential is fine."""
    out: list[Optional[list[float]]] = []
    for t in texts:
        out.append(await embed(t))
        await asyncio.sleep(0)
    return out
