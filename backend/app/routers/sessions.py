from __future__ import annotations

import json
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse
from sqlmodel import select

from app.catalog.topics import get_topic
from app.db.database import get_db_session
from app.db.models import Error as DBError
from app.db.models import Message as DBMessage
from app.db.models import NewWord as DBNewWord
from app.db.models import Session as DBSession
from app.schemas import (
    ErrorSchema,
    MessageSchema,
    NewWordSchema,
    RadarScoresSchema,
    SessionDetail,
    SessionInfo,
    TopicSchema,
)

router = APIRouter()


def _topic_title(topic_id: str) -> str | None:
    topic = get_topic(topic_id)
    return topic.title_ru if topic else None


def _parse_radar(radar_json: str | None) -> RadarScoresSchema | None:
    if not radar_json:
        return None
    try:
        data = json.loads(radar_json)
        return RadarScoresSchema(**data)
    except (json.JSONDecodeError, TypeError):
        return None


def _session_info(session: DBSession) -> SessionInfo:
    return SessionInfo(
        id=session.id,
        topic_id=session.topic_id,
        topic_title_ru=_topic_title(session.topic_id),
        mode=session.mode,
        character=session.character,
        created_at=session.created_at,
        duration_sec=session.duration_sec,
        radar_json=session.radar_json,
        radar=_parse_radar(session.radar_json),
        comment=session.comment,
        ended_at=session.ended_at,
    )


@router.get("/sessions", response_model=list[SessionInfo])
async def list_sessions(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[SessionInfo]:
    with get_db_session() as db:
        sessions = db.exec(
            select(DBSession).order_by(DBSession.created_at.desc()).limit(limit)
        ).all()
        return [_session_info(s) for s in sessions]


@router.get("/sessions/{session_id}", response_model=SessionDetail)
async def get_session_detail(session_id: str) -> SessionDetail:
    with get_db_session() as db:
        session = db.exec(select(DBSession).where(DBSession.id == session_id)).first()
        if session is None:
            return JSONResponse(status_code=404, content={"detail": "Session not found"})

        messages = db.exec(
            select(DBMessage)
            .where(DBMessage.session_id == session_id)
            .order_by(DBMessage.created_at)
        ).all()

        errors = db.exec(
            select(DBError).where(DBError.session_id == session_id)
        ).all()

        new_words = db.exec(
            select(DBNewWord).where(DBNewWord.session_id == session_id)
        ).all()

        topic = get_topic(session.topic_id)
        topic_schema = TopicSchema(**asdict(topic)) if topic else None

        return SessionDetail(
            session=_session_info(session),
            topic=topic_schema,
            messages=[MessageSchema(role=m.role, content=m.content, created_at=m.created_at) for m in messages],
            errors=[ErrorSchema(type=e.type, original=e.original, correction=e.correction, note=e.note) for e in errors],
            new_words=[NewWordSchema(word=w.word, translation=w.translation) for w in new_words],
        )
