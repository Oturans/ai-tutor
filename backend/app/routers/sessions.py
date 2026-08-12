from __future__ import annotations

from dataclasses import asdict
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlmodel import select

from app.catalog.topics import get_topic
from app.db.database import get_db_session
from app.db.models import Message as DBMessage
from app.db.models import Session as DBSession
from app.schemas import MessageSchema, SessionDetail, SessionInfo, TopicSchema

router = APIRouter()


@router.get("/sessions", response_model=list[SessionInfo])
async def list_sessions(limit: int = 50) -> list[SessionInfo]:
    with get_db_session() as db:
        sessions = db.exec(
            select(DBSession).order_by(DBSession.created_at.desc()).limit(limit)
        ).all()
        return [SessionInfo(
            id=s.id,
            topic_id=s.topic_id,
            mode=s.mode,
            character=s.character,
            created_at=s.created_at,
            duration_sec=s.duration_sec,
        ) for s in sessions]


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

        topic = get_topic(session.topic_id)
        topic_schema = TopicSchema(**asdict(topic)) if topic else None

        return SessionDetail(
            session=SessionInfo(
                id=session.id,
                topic_id=session.topic_id,
                mode=session.mode,
                character=session.character,
                created_at=session.created_at,
                duration_sec=session.duration_sec,
            ),
            topic=topic_schema,
            messages=[MessageSchema(role=m.role, content=m.content, created_at=m.created_at) for m in messages],
        )