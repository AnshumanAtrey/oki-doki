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


class LLMResponse(BaseModel):
    text: str
    eye: Literal["neutral", "happy", "sad", "sleepy", "curious", "surprised"] = "neutral"
    wave: bool = False
    new_memory: str | None = None
