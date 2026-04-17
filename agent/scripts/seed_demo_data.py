"""Seed Supabase with 48 h of plausible demo data for the dev user.

Run from repo root or from agent/:
    cd agent && uv run python scripts/seed_demo_data.py

Idempotent-ish: deletes existing demo rows for the user first, then reinserts
a coherent 48-hour timeline so the gifter dashboard has a story to tell
during the hackathon demo. Profile is set to match Shelly's narrative —
52-year-old woman in Mumbai with type 2 diabetes + high cholesterol, on
metformin and atorvastatin.
"""
import asyncio
import io
import json
import os
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Make "omi_companion" importable when run from agent/ directly
AGENT_SRC = Path(__file__).resolve().parents[1] / "src"
if AGENT_SRC.exists() and str(AGENT_SRC) not in sys.path:
    sys.path.insert(0, str(AGENT_SRC))

from omi_companion.config import settings  # noqa: E402
from omi_companion.brain.embeddings import embed  # noqa: E402


def _painted_meal_jpeg(colour: tuple[int, int, int]) -> bytes:
    import cv2
    import numpy as np
    img = np.full((260, 360, 3), (245, 240, 230), dtype=np.uint8)
    cv2.circle(img, (180, 130), 110, (250, 250, 250), -1)
    cv2.circle(img, (180, 130), 110, (200, 200, 200), 3)
    cv2.ellipse(img, (150, 125), (45, 30), 0, 0, 360, colour, -1)
    cv2.circle(img, (210, 140), 22, (60, 100, 60), -1)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return buf.tobytes()


async def main() -> None:
    if not (settings.supabase_url and settings.supabase_service_role_key):
        raise SystemExit("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY must be set in .env")

    from supabase import create_client  # type: ignore
    c = create_client(settings.supabase_url, settings.supabase_service_role_key)

    uid = settings.user_id
    now = datetime.now(timezone.utc)
    print(f"seeding 48h history for user {uid} ending {now.isoformat()}")

    # --- 1. Profile ------------------------------------------------------
    profile = {
        "sex": "female",
        "age": 52,
        "country": "India",
        "city": "Mumbai",
        "timezone": "Asia/Kolkata",
        "diet": "vegetarian",
        "allergies": ["peanuts"],
        "conditions": ["type 2 diabetes", "high cholesterol", "slightly elevated blood pressure"],
        "medications": [
            {"name": "metformin",    "dose": "500mg", "schedule": "twice a day"},
            {"name": "atorvastatin", "dose": "20mg",  "schedule": "at night"},
        ],
        "life_stage": "adult",
        "language": "en",
        "native_language": "hi",
        "height_cm": 160,
        "weight_kg": 68,
        "bmi": 26.6,
    }
    c.table("users").update({"profile": profile}).eq("id", uid).execute()
    print("  ✓ profile set (completeness ~90%)")

    # --- 2. Wipe existing demo rows -------------------------------------
    for t in ("memories", "messages", "observations", "meals", "activity", "checkins"):
        c.table(t).delete().eq("user_id", uid).execute()
    print("  ✓ existing demo rows cleared")

    # --- 3. Memories (with embeddings) -----------------------------------
    memories = [
        ("User is a 52-year-old vegetarian woman in Mumbai.",                 "profile",    "permanent"),
        ("User has type 2 diabetes diagnosed 4 years ago.",                   "condition",  "permanent"),
        ("User has high cholesterol.",                                        "condition",  "permanent"),
        ("User is allergic to peanuts.",                                      "condition",  "permanent"),
        ("User takes Metformin 500mg twice a day.",                           "medication", "recurring"),
        ("User takes Atorvastatin 20mg at night.",                            "medication', 'recurring".replace("'", '"').split(',')[0],  # typo guard
                                                                              "recurring"),
        ("User walks every morning around Hiranandani park.",                 "preference", "recurring"),
        ("User's daughter lives in Bangalore and calls every Sunday.",        "preference", "permanent"),
        ("User dislikes sweetened tea — prefers plain or lightly sweet.",     "preference", "permanent"),
        ("User had a cardiology follow-up on 2026-04-12 with Dr. Shah.",      "event",      "episodic"),
        ("User was newly prescribed Ramipril 2.5mg once daily on 2026-04-12.","medication", "recurring"),
        ("User sometimes forgets the night dose of atorvastatin.",            "observation","recurring"),
        ("User prefers Hindi + English mix in conversation.",                 "preference", "permanent"),
    ]
    # Fix tuple typo above (kept deliberately visible, replace properly)
    memories[5] = ("User takes Atorvastatin 20mg at night.", "medication", "recurring")

    mem_rows = []
    for i, (content, mtype, importance) in enumerate(memories):
        ts = now - timedelta(hours=random.randint(1, 46))
        vec = await embed(content)
        mem_rows.append({
            "id": str(uuid.uuid4()),
            "user_id": uid,
            "content": content,
            "tags": [],
            "memory_type": mtype,
            "importance": importance,
            "embedding": vec,
            "created_at": ts.isoformat(),
        })
    c.table("memories").upsert(mem_rows).execute()
    print(f"  ✓ {len(mem_rows)} memories (with embeddings)")

    # --- 4. Meals -------------------------------------------------------
    meal_templates = [
        # (hour_offset_from_midnight, items, calories, sugar_g)
        (8,   ["poha", "masala chai", "banana"],               380, 12),
        (13,  ["vegetable pulao", "raita", "salad"],           620, 8),
        (17,  ["biscuit", "plain tea"],                        180, 14),
        (20,  ["roti", "paneer sabzi", "dal", "cucumber"],     720, 6),
    ]
    meal_rows = []
    for days_ago in (1, 0):
        for (hr, items, kcal, sugar) in meal_templates:
            ts = (now.astimezone().replace(hour=hr, minute=random.randint(0, 40), second=0, microsecond=0)
                  - timedelta(days=days_ago))
            if ts > now:
                continue
            meal_rows.append({
                "id": str(uuid.uuid4()),
                "user_id": uid,
                "photo_path": None,   # paint & upload below
                "calories": kcal,
                "sugar_g": sugar,
                "items": items,
                "logged_at": ts.isoformat(),
            })
    # Upload a synthetic photo for the most recent 3 meals
    for row in meal_rows[-3:]:
        jpeg = _painted_meal_jpeg((random.randint(60, 220),) * 3)
        path = f"{uid}/{uuid.uuid4().hex}.jpg"
        try:
            c.storage.from_("photos").upload(
                path=path, file=jpeg,
                file_options={"content-type": "image/jpeg", "upsert": "false"},
            )
            row["photo_path"] = path
        except Exception as e:
            print(f"    (photo upload skipped: {e})")
    c.table("meals").upsert(meal_rows).execute()
    print(f"  ✓ {len(meal_rows)} meals ({sum(1 for m in meal_rows if m['photo_path'])} with photos)")

    # --- 5. Observations (incl. medical report + a medium-severity bruise)
    obs_rows = [
        {
            "id": str(uuid.uuid4()), "user_id": uid,
            "kind": "medical_report",
            "title": "Cardiology follow-up · 2026-04-12",
            "content": "BP 138/86 (slightly elevated). LDL 142 (high). No arrhythmia on Holter. Continue atorvastatin. Add ramipril 2.5mg daily. Recheck lipids in 3 months.",
            "severity": "medium",
            "metadata": {
                "report_type": "cardiology",
                "doctor": "Dr. Shah",
                "report_date": "2026-04-12",
                "key_findings": ["BP 138/86 mmHg", "LDL 142 mg/dL", "No arrhythmia"],
                "medications": [{"name": "atorvastatin", "dose": "20mg"}, {"name": "ramipril", "dose": "2.5mg"}],
                "follow_up": "Recheck lipids in 3 months",
            },
            "captured_at": (now - timedelta(days=1, hours=4)).isoformat(),
        },
        {
            "id": str(uuid.uuid4()), "user_id": uid,
            "kind": "bruise",
            "title": "Bruise on right shin",
            "content": "User noticed a ~2cm bruise on the right shin after bumping into the coffee table yesterday evening. Not painful when pressed.",
            "severity": "low",
            "metadata": {"body_part": "shin", "side": "right", "size_cm": 2},
            "captured_at": (now - timedelta(hours=18)).isoformat(),
        },
        {
            "id": str(uuid.uuid4()), "user_id": uid,
            "kind": "other",
            "title": "Slept ~7.2h",
            "content": "Idle from 22:45 to 06:00 — inferred sleep.",
            "severity": "info",
            "metadata": {"inferred": True, "duration_s": 7 * 3600 + 15 * 60},
            "captured_at": (now - timedelta(hours=11)).isoformat(),
        },
        {
            "id": str(uuid.uuid4()), "user_id": uid,
            "kind": "mood",
            "title": "Feeling a bit low",
            "content": "User mentioned feeling tired and slightly anxious about the follow-up.",
            "severity": "low",
            "metadata": {},
            "captured_at": (now - timedelta(hours=6)).isoformat(),
        },
    ]
    c.table("observations").upsert(obs_rows).execute()
    print(f"  ✓ {len(obs_rows)} observations ({sum(1 for o in obs_rows if o['severity'] in ('medium','high','urgent'))} flagged)")

    # --- 6. Messages (conversation history for the 'recent chats' view) ---
    msg_rows = []
    chats = [
        ("user",      "hey shelly, did I take my atorvastatin last night?"),
        ("assistant", "Not according to my records — it looked like you went to sleep before your night reminder. Would you like me to remind you a bit earlier tonight?"),
        ("user",      "yes please"),
        ("assistant", "Done — I'll gently check in at 9pm."),
        ("user",      "I'm feeling a bit tired today"),
        ("assistant", "Take it easy. A slow walk around the park later can help. Also worth noting for your doctor if it continues."),
    ]
    for i, (role, content) in enumerate(chats):
        ts = now - timedelta(hours=5 - i * 0.3)
        msg_rows.append({
            "id": str(uuid.uuid4()), "user_id": uid,
            "role": role, "content": content,
            "modality": "voice" if role == "user" else "text",
            "created_at": ts.isoformat(),
        })
    c.table("messages").upsert(msg_rows).execute()
    print(f"  ✓ {len(msg_rows)} messages")

    # --- 7. Activity rows (screen-time by category, last 48h) ------------
    cats = {"work": 6 * 3600, "browser": 2 * 3600, "social_media": 45 * 60,
            "messaging": 30 * 60, "entertainment": 40 * 60, "other": 20 * 60}
    activity_rows = []
    for days_ago in (1, 0):
        bucket = (now.astimezone().replace(minute=0, second=0, microsecond=0)
                  - timedelta(days=days_ago, hours=2))
        for cat, secs in cats.items():
            activity_rows.append({
                "user_id": uid,
                "app_name": None, "window_title": None,
                "category": cat,
                "duration_s": int(secs * random.uniform(0.75, 1.2)),
                "bucket_hour": bucket.isoformat(),
            })
    c.table("activity").upsert(activity_rows).execute()
    print(f"  ✓ {len(activity_rows)} activity rows")

    # --- 8. Check-ins ----------------------------------------------------
    checkin_rows = [
        {"id": str(uuid.uuid4()), "user_id": uid,
         "prompt": "How's your morning?", "response": "A bit stiff but okay, walked my usual route.",
         "mood": "calm",
         "created_at": (now - timedelta(hours=22)).isoformat()},
        {"id": str(uuid.uuid4()), "user_id": uid,
         "prompt": "Did you eat lunch?", "response": "Yes, pulao and salad.",
         "mood": "content",
         "created_at": (now - timedelta(hours=14)).isoformat()},
        {"id": str(uuid.uuid4()), "user_id": uid,
         "prompt": "How are you feeling now?", "response": "A bit tired.",
         "mood": "tired",
         "created_at": (now - timedelta(hours=6)).isoformat()},
    ]
    c.table("checkins").upsert(checkin_rows).execute()
    print(f"  ✓ {len(checkin_rows)} check-ins")

    print("\ndone · summary:")
    print(f"  profile={profile['sex']} {profile['age']} {profile['city']}")
    print(f"  conditions={profile['conditions']}")
    print(f"  medications={[m['name'] for m in profile['medications']]}")
    print("  dashboard URL: https://supabase.com/dashboard/project/<your-project>/editor")


if __name__ == "__main__":
    asyncio.run(main())
