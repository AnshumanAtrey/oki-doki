"""Supabase Storage — upload photos to the `photos` bucket.

Path scheme: `{user_id}/{uuid}.jpg` — matches the storage RLS hint in rls.sql so
the loved-one can read/write their own, and a paired parent can read via the
is_paired_parent() helper.
"""
import asyncio
import uuid

from loguru import logger

from ..config import settings

_BUCKET = "photos"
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
        logger.exception("supabase client init failed")
        return None


async def upload_photo(user_id: str, jpeg_bytes: bytes) -> str | None:
    """Upload JPEG to the photos bucket, return the storage key or None on failure."""
    client = _get_client()
    if client is None:
        logger.warning("supabase not configured — photo kept local only")
        return None
    path = f"{user_id}/{uuid.uuid4().hex}.jpg"

    def _do_upload():
        client.storage.from_(_BUCKET).upload(
            path=path,
            file=jpeg_bytes,
            file_options={"content-type": "image/jpeg", "upsert": "false"},
        )

    try:
        await asyncio.to_thread(_do_upload)
        logger.info("photo uploaded · {}", path)
        return path
    except Exception:
        logger.exception("photo upload failed")
        return None
