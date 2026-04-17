"""Active-app sampler.

Every 30s, checks the frontmost app on macOS via Quartz CGWindowList. Emits
APP_SWITCH when the app changes; periodically emits APP_DURATION when the user
has spent a threshold amount of time in one category.
"""
import asyncio
import time
from datetime import datetime, timezone

from loguru import logger

from ..events import EventKind, emit

SAMPLE_INTERVAL_S = 30

CATEGORY_MAP = {
    # social_media
    "Twitter": "social_media", "X": "social_media", "Instagram": "social_media",
    "TikTok": "social_media", "Reddit": "social_media",
    # work
    "Xcode": "work", "Visual Studio Code": "work", "Cursor": "work",
    "iTerm2": "work", "Terminal": "work", "Ghostty": "work", "Zed": "work",
    "Figma": "work", "Notion": "work", "Slack": "work",
    # entertainment
    "YouTube": "entertainment", "Netflix": "entertainment",
    "Spotify": "entertainment", "Apple TV": "entertainment",
    # messaging
    "Messages": "messaging", "WhatsApp": "messaging", "Telegram": "messaging",
    # browser (generic, overridden by window title heuristics later)
    "Safari": "browser", "Google Chrome": "browser", "Arc": "browser",
    "Brave Browser": "browser", "Firefox": "browser",
}

NUDGE_THRESHOLD_S = 45 * 60  # 45 min continuous in a non-work category


def _frontmost_app() -> str | None:
    try:
        from AppKit import NSWorkspace  # pyobjc
    except Exception:
        return None
    ws = NSWorkspace.sharedWorkspace()
    app = ws.frontmostApplication()
    return app.localizedName() if app else None


async def screen_loop() -> None:
    current: str | None = None
    current_since: float = time.monotonic()
    last_nudge_at: dict[str, float] = {}

    while True:
        try:
            await asyncio.sleep(SAMPLE_INTERVAL_S)
            app = await asyncio.to_thread(_frontmost_app)
            if app is None:
                continue
            now = time.monotonic()
            category = CATEGORY_MAP.get(app, "other")

            if app != current:
                if current is not None:
                    # Category of the app we're leaving — that's the time bucket
                    # we just filled. Include it so today_screen_summary can
                    # aggregate without re-mapping app→category downstream.
                    prev_category = CATEGORY_MAP.get(current, "other")
                    await emit(
                        EventKind.APP_SWITCH,
                        from_app=current, to=app,
                        category=prev_category,
                        duration_s=int(now - current_since),
                    )
                current = app
                current_since = now

            dur = int(now - current_since)
            if category in ("social_media", "entertainment") and dur >= NUDGE_THRESHOLD_S:
                key = f"{app}:{category}"
                last = last_nudge_at.get(key, 0)
                if now - last > 20 * 60:  # don't nudge more than once per 20 min
                    last_nudge_at[key] = now
                    await emit(
                        EventKind.APP_DURATION,
                        app=app, category=category, duration_s=dur,
                        at_hour=datetime.now(timezone.utc).hour,
                    )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("screen_loop error")
