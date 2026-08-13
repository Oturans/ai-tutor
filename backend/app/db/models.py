from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, TypeDecorator
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_aware(dt: datetime | None) -> datetime | None:
    """SQLite strips tzinfo on read; reattach UTC so arithmetic stays consistent."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class UTCDateTime(TypeDecorator):
    """DateTime column that always returns timezone-aware values.

    SQLite stores datetimes without timezone info; this decorator ensures
    that values read back from the database carry UTC tzinfo so that
    arithmetic with other aware datetimes works correctly.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class Session(SQLModel, table=True):
    id: str = Field(primary_key=True)
    topic_id: str
    mode: str
    character: str
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_type=UTCDateTime,
    )
    duration_sec: int = 0
    radar_json: str | None = None
    comment: str | None = None
    ended_at: datetime | None = Field(default=None, sa_type=UTCDateTime)


class Message(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(foreign_key="session.id")
    role: str
    content: str
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_type=UTCDateTime,
    )


class Error(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(foreign_key="session.id")
    type: str
    original: str
    correction: str
    note: str


class NewWord(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(foreign_key="session.id")
    word: str
    translation: str
