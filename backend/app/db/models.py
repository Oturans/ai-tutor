from __future__ import annotations

from datetime import datetime

from sqlmodel import Field, SQLModel


class Session(SQLModel, table=True):
    id: str = Field(primary_key=True)
    topic_id: str
    mode: str
    character: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    duration_sec: int = 0


class Message(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(foreign_key="session.id")
    role: str
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)