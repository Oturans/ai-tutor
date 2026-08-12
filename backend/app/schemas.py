from __future__ import annotations

from datetime import datetime
from enum import Enum
from pydantic import BaseModel


class MessageRole(str, Enum):
    user = "user"
    assistant = "assistant"


class DialogTextRequest(BaseModel):
    session_id: str
    text: str


class DialogTextResponse(BaseModel):
    session_id: str
    reply: str


class DialogVoiceResponse(BaseModel):
    session_id: str
    user_transcript: str
    reply_text: str
    audio_base64: str
    error: str | None = None


class HealthResponse(BaseModel):
    status: str


class TopicSchema(BaseModel):
    id: str
    mode: str
    title_ru: str
    title_en: str
    description_ru: str
    character: str
    target_grammar: str | None = None


class StartSessionRequest(BaseModel):
    topic_id: str


class StartSessionResponse(BaseModel):
    session_id: str
    starter: str
    topic: TopicSchema


class SessionInfo(BaseModel):
    id: str
    topic_id: str
    mode: str
    character: str
    created_at: datetime
    duration_sec: int


class MessageSchema(BaseModel):
    role: str
    content: str
    created_at: datetime


class SessionDetail(BaseModel):
    session: SessionInfo
    topic: TopicSchema | None = None
    messages: list[MessageSchema]


class WrapUpResponse(BaseModel):
    session_id: str
    reply: str