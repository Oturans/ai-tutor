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
    session_id: str | None = None


class StartSessionResponse(BaseModel):
    session_id: str
    starter: str
    topic: TopicSchema


class SessionInfo(BaseModel):
    id: str
    topic_id: str
    topic_title_ru: str | None = None
    mode: str
    character: str
    created_at: datetime
    duration_sec: int
    radar_json: str | None = None
    radar: RadarScoresSchema | None = None
    comment: str | None = None
    ended_at: datetime | None = None


class MessageSchema(BaseModel):
    role: str
    content: str
    created_at: datetime


class ErrorSchema(BaseModel):
    type: str
    original: str
    correction: str
    note: str


class NewWordSchema(BaseModel):
    word: str
    translation: str


class SessionDetail(BaseModel):
    session: SessionInfo
    topic: TopicSchema | None = None
    messages: list[MessageSchema]
    errors: list[ErrorSchema] = []
    new_words: list[NewWordSchema] = []


class WrapUpResponse(BaseModel):
    session_id: str
    reply: str


class EndSessionRequest(BaseModel):
    session_id: str


class RadarScoresSchema(BaseModel):
    vocabulary: int
    grammar: int
    fluency: int
    comprehension: int


class EvaluationResultSchema(BaseModel):
    radar: RadarScoresSchema
    errors: list[ErrorSchema] = []
    new_words: list[NewWordSchema] = []
    comment: str = ""


class ProgressPoint(BaseModel):
    date: datetime
    overall: int


class StatsSummary(BaseModel):
    total_sessions: int
    total_minutes: int
    avg_overall: int | None = None
    avg_duration_sec: int | None = None
    last_session_at: datetime | None = None
    avg_radar: RadarScoresSchema | None = None
    progress: list[ProgressPoint] = []
