"""Wipe all state for the dev user so the next run feels like first install.

Clears:
  • Local SQLite (~/Library/Application Support/OmiCompanion/local.db) — deleted
  • Supabase tables: memories, messages, meals, observations, activity, checkins
  • Supabase users.profile → {} (preserves the user row so FKs still work)
  • Supabase storage/photos/{user_id}/*

Run from agent/:
    uv run python scripts/reset_clean.py
"""
import asyncio
import sys
from pathlib import Path

AGENT_SRC = Path(__file__).resolve().parents[1] / "src"
if AGENT_SRC.exists() and str(AGENT_SRC) not in sys.path:
    sys.path.insert(0, str(AGENT_SRC))

from omi_companion.config import settings  # noqa: E402


async def main() -> None:
    if not (settings.supabase_url and settings.supabase_service_role_key):
        raise SystemExit("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY must be set")

    from supabase import create_client  # type: ignore
    c = create_client(settings.supabase_url, settings.supabase_service_role_key)
    uid = settings.user_id

    # --- Supabase tables ------------------------------------------------
    for t in ("memories", "messages", "meals", "observations", "activity", "checkins"):
        try:
            c.table(t).delete().eq("user_id", uid).execute()
            print(f"  ✓ cleared {t}")
        except Exception as e:
            print(f"  ✗ {t}: {e}")

    # --- Profile reset --------------------------------------------------
    c.table("users").update({"profile": {}}).eq("id", uid).execute()
    print("  ✓ profile reset to {}")

    # --- Storage bucket -------------------------------------------------
    try:
        files = c.storage.from_("photos").list(uid)
        if files:
            paths = [f"{uid}/{f['name']}" for f in files]
            c.storage.from_("photos").remove(paths)
            print(f"  ✓ removed {len(paths)} photo(s) from storage")
        else:
            print("  ✓ photos bucket already empty for this user")
    except Exception as e:
        print(f"  ✗ storage: {e}")

    # --- Local SQLite ---------------------------------------------------
    db_path = settings.db_path
    if db_path.exists():
        for suffix in ("", "-shm", "-wal"):
            f = Path(str(db_path) + suffix)
            if f.exists():
                f.unlink()
                print(f"  ✓ removed {f}")
    else:
        print("  ✓ local sqlite already gone")

    print("\ndone — agent will recreate schema on next boot.")


if __name__ == "__main__":
    asyncio.run(main())
