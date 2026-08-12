from __future__ import annotations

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