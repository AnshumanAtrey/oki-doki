from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


def now() -> datetime:
    return datetime.now(timezone.utc)


class Meal(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    user_id: str
    photo_path: str | None = None
    calories: int | None = None
    sugar_g: float | None = None
    items: list[str] = Field(default_factory=list)
    logged_at: datetime = Field(default_factory=now)


class Observation(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    user_id: str
    kind: Literal["bruise", "mood", "screen_alert", "posture", "face_seen", "other"]
    content: str
    metadata: dict = Field(default_factory=dict)
    captured_at: datetime = Field(default_factory=now)


class CheckIn(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    user_id: str
    prompt: str
    response: str | None = None
    mood: str | None = None
    created_at: datetime = Field(default_factory=now)


class ActivityRow(BaseModel):
    user_id: str
    app_name: str
    window_title: str | None = None
    category: str | None = None
    duration_s: int
    bucket_hour: datetime


class Memory(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    user_id: str
    content: str
    tags: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=now)


class Message(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    user_id: str
    role: Literal["user", "assistant"]
    content: str
    modality: Literal["text", "voice", "vision"] = "text"
    created_at: datetime = Field(default_factory=now)


Mood = Literal[
    "neutral", "happy", "loving", "excited", "surprised",
    "curious", "sleepy", "sad", "angry", "shy", "thinking", "dancing",
]


MemoryType = Literal[
    "profile", "condition", "medication", "preference",
    "event", "observation", "cycle", "other",
]
Importance = Literal["permanent", "recurring", "episodic"]


class TypedMemory(BaseModel):
    content: str
    memory_type: MemoryType = "other"
    importance: Importance = "episodic"
    tags: list[str] = Field(default_factory=list)


class LLMResponse(BaseModel):
    text: str
    mood: Mood = "neutral"
    intensity: float = 1.0           # 0..1, scales flipper amplitude/speed/repeats
    new_memory: str | None = None
    new_memories: list[TypedMemory] = Field(default_factory=list)
    profile_update: dict | None = None


class MealAnalysis(BaseModel):
    items: list[str] = Field(default_factory=list)
    calories: int = 0
    sugar_g: float = 0.0
    confidence: Literal["high", "medium", "low"] = "low"


class MealLLMResponse(BaseModel):
    text: str
    mood: Mood = "happy"
    intensity: float = 0.8
    meal: MealAnalysis
    new_memory: str | None = None
    new_memories: list[TypedMemory] = Field(default_factory=list)
    profile_update: dict | None = None


class ConversationSummaryResponse(BaseModel):
    title: str                                       # short headline, 3-6 words
    overview: str                                    # 1-2 sentences
    memories: list[str] = Field(default_factory=list)       # legacy free-form list
    typed_memories: list[TypedMemory] = Field(default_factory=list)
    profile_update: dict | None = None
    text: str | None = None                          # optional spoken comment from the turtle
    mood: Mood = "thinking"
    intensity: float = 0.3


class MedicationInfo(BaseModel):
    name: str
    dose: str | None = None
    schedule: str | None = None


class MedicalReportAnalysis(BaseModel):
    title: str                                       # short: "Cardiology follow-up 2026-04-17"
    report_type: str | None = None                   # cardiology | lab | radiology | etc.
    report_date: str | None = None                   # ISO-ish date if visible
    doctor: str | None = None
    key_findings: list[str] = Field(default_factory=list)
    medications: list[MedicationInfo] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    follow_up: str | None = None
    severity: Literal["info", "low", "medium", "high", "urgent"] = "info"
    full_text_ocr: str | None = None


class MedicalReportResponse(BaseModel):
    text: str
    mood: Mood = "thinking"
    intensity: float = 0.4
    report: MedicalReportAnalysis
    typed_memories: list[TypedMemory] = Field(default_factory=list)
    profile_update: dict | None = None


class DoctorSummaryResponse(BaseModel):
    # Plain-language 1-pager suitable for the user to email/show a doctor.
    summary_markdown: str
    key_talking_points: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    text: str = "I put together a summary you can share with your doctor."
    mood: Mood = "thinking"
    intensity: float = 0.4
